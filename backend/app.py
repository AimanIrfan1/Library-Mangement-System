import json
import os
import secrets
from datetime import date, timedelta
from functools import wraps

import psycopg2
import redis
from flask import Flask, jsonify, request
from psycopg2.extras import RealDictCursor

app = Flask(__name__)
cache = redis.Redis(host=os.getenv("REDIS_HOST", "redis"), port=6379, decode_responses=True)

ADMIN_USER = os.getenv("ADMIN_USER", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "library123")
LOAN_DAYS = 14
FINE_PER_DAY = 10
SESSION_SECONDS = 3600

SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id SERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    author TEXT NOT NULL,
    category TEXT NOT NULL,
    copies INTEGER NOT NULL CHECK (copies > 0)
);
CREATE TABLE IF NOT EXISTS members (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    roll_no TEXT NOT NULL UNIQUE,
    department TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS loans (
    id SERIAL PRIMARY KEY,
    book_id INTEGER NOT NULL REFERENCES books(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    issued_on DATE NOT NULL,
    due_on DATE NOT NULL,
    returned_on DATE,
    fine INTEGER NOT NULL DEFAULT 0
);
"""

SAMPLE_BOOKS = [
    ("Software Engineering", "Ian Sommerville", "Software Engineering", 4),
    ("Clean Code", "Robert C. Martin", "Programming", 3),
    ("Introduction to Algorithms", "Thomas H. Cormen", "Programming", 2),
    ("Database System Concepts", "Abraham Silberschatz", "Database", 3),
    ("Computer Networking", "James Kurose", "Networks", 2),
    ("The DevOps Handbook", "Gene Kim", "DevOps", 2),
]
SAMPLE_MEMBERS = [
    ("Ayesha Khan", "SE-001", "Software Engineering"),
    ("Sara Ahmed", "CS-014", "Computer Science"),
    ("Hina Ali", "SE-022", "Software Engineering"),
]


def calculate_fine(due_on, returned_on):
    return max((returned_on - due_on).days, 0) * FINE_PER_DAY


def query(sql, params=(), one=False):
    """Run one SQL statement in its own transaction and return the rows."""
    conn = get_db()
    try:
        with conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, params)
            if cur.description is None:
                return None
            return cur.fetchone() if one else cur.fetchall()
    finally:
        conn.close()


def get_db():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "db"),
        dbname=os.getenv("DB_NAME", "library"),
        user=os.getenv("DB_USER", "admin"),
        password=os.getenv("DB_PASSWORD", "admin123"),
    )


def init_db():
    """Create tables and add sample data the first time."""
    conn = get_db()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(1)")
            cur.execute(SCHEMA)
            cur.execute("SELECT COUNT(*) FROM books")
            if cur.fetchone()[0]:
                return
            cur.executemany(
                "INSERT INTO books (title, author, category, copies) VALUES (%s, %s, %s, %s)", SAMPLE_BOOKS)
            cur.executemany(
                "INSERT INTO members (name, roll_no, department) VALUES (%s, %s, %s)", SAMPLE_MEMBERS)
            today = date.today()
            for book_id, member_id, days_ago in [(2, 1, 20), (4, 2, 3)]:
                issued = today - timedelta(days=days_ago)
                cur.execute(
                    "INSERT INTO loans (book_id, member_id, issued_on, due_on) VALUES (%s, %s, %s, %s)",
                    (book_id, member_id, issued, issued + timedelta(days=LOAN_DAYS)))
    finally:
        conn.close()


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        token = request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        if not token or not cache.get(f"session:{token}"):
            return jsonify(error="Please log in"), 401
        return view(*args, **kwargs)
    return wrapper


def body():
    return request.get_json(silent=True) or {}


def required(data, *fields):
    values = [str(data.get(f, "")).strip() for f in fields]
    return values if all(values) else None


def clear_stats():
    cache.delete("stats")


@app.get("/api/ping")
def ping():
    return jsonify(message="pong")


@app.get("/api/health")
def health():
    query("SELECT 1")
    cache.ping()
    return jsonify(status="ok", database="connected", redis="connected")


@app.post("/api/login")
def login():
    data = body()
    if data.get("username") != ADMIN_USER or data.get("password") != ADMIN_PASSWORD:
        return jsonify(error="Wrong username or password"), 401
    token = secrets.token_hex(24)
    cache.setex(f"session:{token}", SESSION_SECONDS, ADMIN_USER)
    return jsonify(token=token)


@app.post("/api/logout")
@login_required
def logout():
    token = request.headers["Authorization"].removeprefix("Bearer ").strip()
    cache.delete(f"session:{token}")
    return jsonify(message="Logged out")


@app.get("/api/stats")
@login_required
def stats():
    saved = cache.get("stats")
    if saved:
        return jsonify(json.loads(saved))
    totals = query("""
        SELECT (SELECT COUNT(*) FROM books) AS titles,
               (SELECT COALESCE(SUM(copies), 0) FROM books) AS copies,
               (SELECT COUNT(*) FROM members) AS members,
               (SELECT COUNT(*) FROM loans WHERE returned_on IS NULL) AS issued,
               (SELECT COUNT(*) FROM loans WHERE returned_on IS NULL AND due_on < %s) AS overdue,
               (SELECT COALESCE(SUM(fine), 0) FROM loans) AS fines
    """, (date.today(),), one=True)
    totals["categories"] = query(
        "SELECT category, SUM(copies) AS copies FROM books GROUP BY category ORDER BY copies DESC, category")
    cache.setex("stats", 30, json.dumps(totals))
    return jsonify(totals)


@app.get("/api/books")
@login_required
def list_books():
    search = f"%{request.args.get('q', '').strip()}%"
    return jsonify(query("""
        SELECT b.*, b.copies - COUNT(l.id) AS available
        FROM books b LEFT JOIN loans l ON l.book_id = b.id AND l.returned_on IS NULL
        WHERE b.title ILIKE %s OR b.author ILIKE %s OR b.category ILIKE %s
        GROUP BY b.id ORDER BY b.title
    """, (search, search, search)))


@app.post("/api/books")
@login_required
def add_book():
    data = body()
    values = required(data, "title", "author", "category", "copies")
    if not values or not values[3].isdecimal() or not 0 < int(values[3]) <= 1000:
        return jsonify(error="Fill all fields; copies must be 1 to 1000"), 400
    query("INSERT INTO books (title, author, category, copies) VALUES (%s, %s, %s, %s)", values)
    clear_stats()
    return jsonify(message="Book added"), 201


@app.delete("/api/books/<int:book_id>")
@login_required
def delete_book(book_id):
    try:
        query("DELETE FROM books WHERE id = %s", (book_id,))
    except psycopg2.errors.ForeignKeyViolation:
        return jsonify(error="This book has issue history and cannot be deleted"), 400
    clear_stats()
    return jsonify(message="Book deleted")


@app.get("/api/members")
@login_required
def list_members():
    return jsonify(query("SELECT * FROM members ORDER BY name"))


@app.post("/api/members")
@login_required
def add_member():
    values = required(body(), "name", "roll_no", "department")
    if not values:
        return jsonify(error="Fill all fields"), 400
    try:
        query("INSERT INTO members (name, roll_no, department) VALUES (%s, %s, %s)", values)
    except psycopg2.errors.UniqueViolation:
        return jsonify(error="This roll number already exists"), 400
    clear_stats()
    return jsonify(message="Member added"), 201


@app.get("/api/loans")
@login_required
def list_loans():
    rows = query("""
        SELECT l.*, b.title, m.name, m.roll_no
        FROM loans l JOIN books b ON b.id = l.book_id JOIN members m ON m.id = l.member_id
        ORDER BY l.returned_on IS NOT NULL, l.due_on
    """)
    today = date.today()
    for row in rows:
        if row["returned_on"]:
            row["status"] = "Returned"
        else:
            row["status"] = "Overdue" if row["due_on"] < today else "Issued"
            row["fine"] = calculate_fine(row["due_on"], today)
        for key in ("issued_on", "due_on", "returned_on"):
            row[key] = row[key].isoformat() if row[key] else None
    return jsonify(rows)


@app.post("/api/loans")
@login_required
def issue_book():
    values = required(body(), "book_id", "member_id")
    if not values or not all(v.isdecimal() for v in values):
        return jsonify(error="Select a book and a member"), 400
    book_id, member_id = map(int, values)
    days = str(body().get("days") or LOAN_DAYS)
    if not days.isdecimal() or not 1 <= int(days) <= LOAN_DAYS:
        return jsonify(error=f"Days must be 1 to {LOAN_DAYS}"), 400
    try:
        issued_on = date.fromisoformat(body().get("issued_on") or date.today().isoformat())
    except ValueError:
        return jsonify(error="Invalid issue date"), 400
    if issued_on > date.today():
        return jsonify(error="Issue date cannot be in the future"), 400
    conn = get_db()
    try:
        with conn, conn.cursor() as cur:
            # lock the book row so the last copy cannot be issued twice
            cur.execute("SELECT copies FROM books WHERE id = %s FOR UPDATE", (book_id,))
            book = cur.fetchone()
            cur.execute("SELECT 1 FROM members WHERE id = %s", (member_id,))
            if not book or not cur.fetchone():
                return jsonify(error="Book or member not found"), 404
            cur.execute("SELECT COUNT(*) FROM loans WHERE book_id = %s AND returned_on IS NULL", (book_id,))
            if cur.fetchone()[0] >= book[0]:
                return jsonify(error="No copy of this book is available"), 400
            cur.execute(
                "INSERT INTO loans (book_id, member_id, issued_on, due_on) VALUES (%s, %s, %s, %s)",
                (book_id, member_id, issued_on, issued_on + timedelta(days=int(days))))
    finally:
        conn.close()
    clear_stats()
    return jsonify(message="Book issued"), 201


@app.post("/api/loans/<int:loan_id>/return")
@login_required
def return_book(loan_id):
    loan = query("SELECT due_on FROM loans WHERE id = %s AND returned_on IS NULL", (loan_id,), one=True)
    if not loan:
        return jsonify(error="Loan not found or already returned"), 404
    today = date.today()
    fine = calculate_fine(loan["due_on"], today)
    query("UPDATE loans SET returned_on = %s, fine = %s WHERE id = %s", (today, fine, loan_id))
    clear_stats()
    return jsonify(message=f"Book returned. Fine: Rs {fine}")

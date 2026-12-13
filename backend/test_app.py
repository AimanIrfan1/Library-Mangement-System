import unittest
from datetime import date

from app import app, calculate_fine


class AppTest(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_ping(self):
        self.assertEqual(self.client.get("/api/ping").status_code, 200)

    def test_wrong_password_rejected(self):
        res = self.client.post("/api/login", json={"username": "admin", "password": "wrong"})
        self.assertEqual(res.status_code, 401)

    def test_books_need_login(self):
        self.assertEqual(self.client.get("/api/books").status_code, 401)

    def test_no_fine_on_time(self):
        self.assertEqual(calculate_fine(date(2026, 1, 10), date(2026, 1, 8)), 0)

    def test_late_fine(self):
        self.assertEqual(calculate_fine(date(2026, 1, 10), date(2026, 1, 15)), 50)


if __name__ == "__main__":
    unittest.main()

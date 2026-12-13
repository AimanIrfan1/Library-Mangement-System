def on_starting(server):
    from app import init_db
    init_db()

import sqlite3

from app.api import handle
from tests.support import AppTest


class EmailCaseTest(AppTest):
    USER = {"email": "Dan@Example.com", "name": "Dan", "password": "long enough"}

    def test_sign_in_ignores_case(self):
        handle(self.conn, "POST /register", None, self.USER)
        for email in ("dan@example.com", "DAN@example.COM"):
            self.assertEqual(handle(self.conn, "POST /sign-in", None, {**self.USER, "email": email})[0], 200)

    def test_second_account_with_other_case_is_refused(self):
        handle(self.conn, "POST /register", None, self.USER)
        self.assertEqual(handle(self.conn, "POST /register", None, {**self.USER, "email": "dan@example.com"})[0], 400)
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("INSERT INTO users (email, name, password_hash) VALUES ('DAN@example.com', 'x', 'x')")

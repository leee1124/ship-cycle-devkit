from app import db
from app.api import handle
from app.users import _hash
from tests.support import AppTest


class EmailCaseTest(AppTest):
    USER = {"email": "Dan@Example.com", "name": "Dan", "password": "long enough"}

    def sign_in(self, email, password="long enough"):
        return handle(self.conn, "POST /sign-in", None, {"email": email, "password": password})

    def existing(self, email, password):
        return self.conn.execute("INSERT INTO users (email, name, password_hash) VALUES (?, 'x', ?)",
                                 (email, _hash(password, b"salt"))).lastrowid

    def migrate_again(self):
        self.conn.execute("DELETE FROM applied WHERE name = '004_email_case.sql'")
        db.migrate(self.conn)

    def test_sign_in_ignores_case(self):
        handle(self.conn, "POST /register", None, self.USER)
        self.assertEqual([self.sign_in(e)[0] for e in ("dan@example.com", " DAN@example.COM")], [200, 200])

    def test_second_account_with_other_case_is_refused(self):
        handle(self.conn, "POST /register", None, self.USER)
        self.assertEqual(handle(self.conn, "POST /register", None, {**self.USER, "email": "dan@example.com"})[0], 400)

    def test_existing_accounts_sign_in_with_any_case(self):
        eve = self.existing("Eve@Example.com", "long enough")
        self.migrate_again()
        self.assertEqual([self.sign_in(e)[1] for e in ("eve@example.com", "Eve@Example.com")], [{"user_id": eve}] * 2)

    def test_existing_accounts_that_differ_only_in_case_both_sign_in(self):
        lower, upper = self.existing("kim@example.com", "password one"), self.existing("Kim@example.com", "password two")
        self.migrate_again()
        self.assertEqual(self.sign_in("kim@example.com", "password one")[1], {"user_id": lower})
        self.assertEqual(self.sign_in("Kim@example.com", "password two")[1], {"user_id": upper})

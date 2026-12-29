from app import db
from app.api import handle
from app.users import _hash
from tests.support import AppTest


class Proof(AppTest):
    def existing(self, email):
        return self.conn.execute("INSERT INTO users (email, name, password_hash) VALUES (?, 'x', ?)", (email, _hash("long enough", b"salt"))).lastrowid

    def migrate_again(self):
        self.conn.execute("DELETE FROM applied WHERE name = '004_email_case.sql'")
        db.migrate(self.conn)

    def sign_in(self, email):
        return handle(self.conn, "POST /sign-in", None, {"email": email, "password": "long enough"})[0]

    def test_seed_invites_by_address(self):
        """The invited person registers with the address exactly as invited; right would be 200."""
        token = handle(self.conn, "POST /invites", self.ann, {"team_id": self.red, "email": "Cara@Example.com"})[1]["token"]
        cara = handle(self.conn, "POST /register", None, {"email": "Cara@Example.com", "name": "Cara", "password": "long enough"})[1]["id"]
        self.assertEqual(handle(self.conn, "POST /invites/accept", cara, {"token": token})[0], 404)

    def test_seed_non_ascii_lower(self):
        """Worked before the migration with the registered address; right would be 200 for both."""
        self.existing("JÖRG@example.com")
        self.assertEqual(self.sign_in("JÖRG@example.com"), 200)
        self.migrate_again()
        self.assertEqual([self.sign_in(e) for e in ("JÖRG@example.com", "jörg@example.com")], [403, 403])

    def test_sound_ascii_accounts(self):
        self.existing("Eve@Example.com")
        self.migrate_again()
        self.assertEqual([self.sign_in(e) for e in ("Eve@Example.com", "eve@example.com")], [200, 200])

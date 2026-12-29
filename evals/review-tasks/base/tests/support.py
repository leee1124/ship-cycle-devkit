"""A migrated in-memory database with two users, two teams and a staff account."""
import unittest

from app import db


class AppTest(unittest.TestCase):
    def setUp(self):
        self.conn = db.connect()
        self.addCleanup(self.conn.close)
        db.migrate(self.conn)
        self.ann, self.bob, self.staff = (self.user(n, r) for n, r in (("ann", "customer"), ("bob", "customer"), ("sue", "staff")))
        self.red, self.blue = (self.team(n, u) for n, u in (("red", self.ann), ("blue", self.bob)))

    def user(self, name, role):
        return self.conn.execute("INSERT INTO users (email, name, password_hash, role) VALUES (?, ?, 'x', ?)",
                                 (f"{name}@example.com", name, role)).lastrowid

    def team(self, name, admin):
        team_id = self.conn.execute("INSERT INTO teams (name) VALUES (?)", (name,)).lastrowid
        self.conn.execute("INSERT INTO members VALUES (?, ?, 'admin')", (team_id, admin))
        return team_id

    def order(self, user_id, created_at="2026-03-10T09:00:00Z", status="paid", title="mug", qty=1, unit_cents=500):
        order_id = self.conn.execute("INSERT INTO orders (user_id, status, total_cents, created_at) VALUES (?, ?, ?, ?)",
                                     (user_id, status, qty * unit_cents, created_at)).lastrowid
        self.conn.execute("INSERT INTO order_items (order_id, title, qty, unit_cents) VALUES (?, ?, ?, ?)",
                          (order_id, title, qty, unit_cents))
        return order_id

    def project(self, team_id, notes="two doors"):
        return self.conn.execute("INSERT INTO projects (team_id, created_by, name, notes) VALUES (?, ?, 'Shed', ?)",
                                 (team_id, self.ann, notes)).lastrowid

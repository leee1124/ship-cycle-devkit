CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE, name TEXT NOT NULL, password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'customer');
CREATE TABLE teams (id INTEGER PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE members (team_id INTEGER NOT NULL REFERENCES teams(id), user_id INTEGER NOT NULL REFERENCES users(id),
                      role TEXT NOT NULL, PRIMARY KEY (team_id, user_id));
CREATE TABLE projects (id INTEGER PRIMARY KEY, team_id INTEGER NOT NULL REFERENCES teams(id),
                       created_by INTEGER NOT NULL REFERENCES users(id), name TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '');
CREATE TABLE invites (id INTEGER PRIMARY KEY, team_id INTEGER NOT NULL REFERENCES teams(id), email TEXT NOT NULL,
                      token TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL, revoked_at TEXT);

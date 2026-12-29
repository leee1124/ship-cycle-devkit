CREATE TABLE shares (token TEXT PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id),
                     created_by INTEGER NOT NULL REFERENCES users(id), expires_at TEXT NOT NULL);

ALTER TABLE projects ADD COLUMN notes_saved_at TEXT;
CREATE TABLE note_history (id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id), notes TEXT NOT NULL,
                           replaced_by INTEGER NOT NULL REFERENCES users(id), replaced_at TEXT NOT NULL);
CREATE INDEX note_history_project ON note_history(project_id, id);

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    phone         TEXT,
    password_hash TEXT NOT NULL,
    created_at    DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS processes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    slug        TEXT NOT NULL UNIQUE,
    name        TEXT NOT NULL,
    description TEXT,
    category    TEXT DEFAULT 'Other',
    source      TEXT DEFAULT 'curated',          -- 'curated' | 'ai'
    created_by  INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS process_steps (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    process_id  INTEGER NOT NULL REFERENCES processes(id) ON DELETE CASCADE,
    step_number INTEGER NOT NULL,
    step_name   TEXT NOT NULL,
    description TEXT,
    UNIQUE (process_id, step_number)
);

CREATE TABLE IF NOT EXISTS process_requirements (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    process_id    INTEGER NOT NULL REFERENCES processes(id) ON DELETE CASCADE,
    document_name TEXT NOT NULL,
    description   TEXT,
    is_required   INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS user_processes (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    process_id   INTEGER NOT NULL REFERENCES processes(id) ON DELETE CASCADE,
    progress     INTEGER DEFAULT 0,
    status       TEXT DEFAULT 'In Progress',      -- 'In Progress' | 'Completed'
    started_at   DATETIME DEFAULT CURRENT_TIMESTAMP,
    completed_at DATETIME,
    UNIQUE (user_id, process_id)
);

CREATE TABLE IF NOT EXISTS process_tracking (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_process_id INTEGER NOT NULL REFERENCES user_processes(id) ON DELETE CASCADE,
    step_number     INTEGER NOT NULL,
    step_name       TEXT NOT NULL,
    status          TEXT DEFAULT 'Pending',       -- 'Pending' | 'Completed'
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_process_id, step_number)
);

-- The vault: one file per user per document type, reusable across processes.
CREATE TABLE IF NOT EXISTS vault_documents (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    document_type TEXT NOT NULL,
    original_name TEXT NOT NULL,
    stored_name   TEXT NOT NULL,                  -- file name on disk (inside the user's folder)
    mime_type     TEXT,
    size_bytes    INTEGER,
    uploaded_at   DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, document_type)
);

CREATE TABLE IF NOT EXISTS document_checks (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id   INTEGER NOT NULL REFERENCES vault_documents(id) ON DELETE CASCADE,
    status        TEXT DEFAULT 'Pending',         -- Verified | Needs Attention | Unreadable | Pending
    method        TEXT DEFAULT 'basic',           -- 'ai' | 'basic'
    extracted_name TEXT,
    summary       TEXT,
    issues        TEXT,                           -- JSON list of strings
    guidance      TEXT,                           -- JSON list of strings
    checked_at    DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_user_processes_user ON user_processes(user_id);
CREATE INDEX IF NOT EXISTS idx_tracking_up ON process_tracking(user_process_id);
CREATE INDEX IF NOT EXISTS idx_checks_doc ON document_checks(document_id);

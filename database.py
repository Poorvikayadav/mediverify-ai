"""SQLite helpers and table definitions."""
import secrets
import sqlite3
import string
from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    phone TEXT DEFAULT '',
    role TEXT NOT NULL DEFAULT 'patient',
    family_code TEXT UNIQUE,
    patient_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS medicines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    strength TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS medicine_schedules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    medicine_id INTEGER NOT NULL REFERENCES medicines(id) ON DELETE CASCADE,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    reminder_time TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reminder_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    schedule_id INTEGER REFERENCES medicine_schedules(id) ON DELETE SET NULL,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    medicine_name TEXT NOT NULL,
    due_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    acknowledged_at TEXT,
    UNIQUE (schedule_id, due_at)
);
CREATE TABLE IF NOT EXISTS scan_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    reminder_id INTEGER REFERENCES reminder_history(id) ON DELETE SET NULL,
    image_file TEXT NOT NULL,
    predicted_name TEXT,
    confidence REAL,
    imprint_text TEXT DEFAULT '',
    prescribed_name TEXT DEFAULT '',
    result TEXT NOT NULL,
    message TEXT NOT NULL,
    scanned_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
"""

def make_family_code(conn):
    letters = string.ascii_uppercase + string.digits
    while True:
        code = "MV-" + "".join(secrets.choice(letters) for _ in range(6))
        if not conn.execute("SELECT 1 FROM users WHERE family_code=?", (code,)).fetchone():
            return code

def connect(path):
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def get_db():
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db

def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()

def init_db(app):
    conn = connect(app.config["DATABASE"])
    conn.executescript(SCHEMA)
    columns = [row[1] for row in conn.execute("PRAGMA table_info(users)")]
    if "role" not in columns:
        conn.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'patient'")
    if "family_code" not in columns:
        conn.execute("ALTER TABLE users ADD COLUMN family_code TEXT")
    if "patient_id" not in columns:
        conn.execute("ALTER TABLE users ADD COLUMN patient_id INTEGER REFERENCES users(id)")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_family_code ON users(family_code)")
    patients = conn.execute("SELECT id FROM users WHERE role='patient' AND (family_code IS NULL OR family_code='')").fetchall()
    for patient in patients:
        conn.execute("UPDATE users SET family_code=? WHERE id=?", (make_family_code(conn), patient["id"]))
    conn.commit()
    conn.close()
    app.teardown_appcontext(close_db)
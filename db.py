"""Tiny SQLite helper layer (no ORM, no extra dependency)."""
import json
import os
import re
import sqlite3

from flask import current_app, g


def get_db():
    if "db" not in g:
        path = current_app.config["DATABASE"]
        os.makedirs(os.path.dirname(path), exist_ok=True)
        g.db = sqlite3.connect(path)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql, args=(), one=False):
    cur = get_db().execute(sql, args)
    rows = cur.fetchall()
    cur.close()
    return (rows[0] if rows else None) if one else rows


def execute(sql, args=()):
    """Run a write statement, commit, return lastrowid."""
    db = get_db()
    cur = db.execute(sql, args)
    db.commit()
    return cur.lastrowid


def init_db():
    schema = os.path.join(os.path.dirname(os.path.abspath(__file__)), "schema.sql")
    with open(schema, encoding="utf-8") as f:
        get_db().executescript(f.read())
    get_db().commit()


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "process"


def save_process(data, source="curated", created_by=None):
    """Insert a process with its steps + requirements. Returns process id."""
    db = get_db()
    base = slugify(data["name"])
    slug, n = base, 2
    while db.execute("SELECT 1 FROM processes WHERE slug = ?", (slug,)).fetchone():
        slug, n = f"{base}-{n}", n + 1
    cur = db.execute(
        "INSERT INTO processes (slug, name, description, category, source, created_by) VALUES (?,?,?,?,?,?)",
        (slug, data["name"], data.get("description", ""), data.get("category", "Other"), source, created_by),
    )
    pid = cur.lastrowid
    for i, s in enumerate(data["steps"], start=1):
        db.execute(
            "INSERT INTO process_steps (process_id, step_number, step_name, description) VALUES (?,?,?,?)",
            (pid, i, s["name"], s.get("description", "")),
        )
    for r in data["documents"]:
        db.execute(
            "INSERT INTO process_requirements (process_id, document_name, description, is_required) VALUES (?,?,?,?)",
            (pid, r["name"], r.get("description", ""), 1 if r.get("required", True) else 0),
        )
    db.commit()
    return pid


def loads_list(text):
    try:
        v = json.loads(text or "[]")
        return v if isinstance(v, list) else []
    except (TypeError, ValueError):
        return []

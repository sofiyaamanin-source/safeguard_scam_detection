"""Safeguard database API.

SQLite remains available for local/offline use. If SAFEGUARD_DATABASE_URL is
configured, all normal operations use Supabase PostgreSQL's private schema.
The app does NOT automatically migrate or upload personal data from SQLite.
"""
from urllib.parse import quote
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import os
import sqlite3
import tomllib

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "data" / "safeguard.db"
LEGACY_DB_PATH = ROOT / "data" / "scamshield.db"
SCHEMA = "safeguard_private"  # fixed identifier, never supplied by users



def _postgres_url():
    """Read Supabase credentials and construct a safe connection URL."""

    secrets_path = ROOT / ".streamlit" / "secrets.toml"

    if secrets_path.exists():
        with secrets_path.open("rb") as file:
            config = tomllib.load(file)

        host = str(config.get("SAFEGUARD_DB_HOST", "")).strip()
        user = str(config.get("SAFEGUARD_DB_USER", "")).strip()
        password = str(config.get("SAFEGUARD_DB_PASSWORD", ""))

        if host and user and password:
            encoded_user = quote(user, safe="")
            encoded_password = quote(password, safe="")

            return (
                f"postgresql://{encoded_user}:{encoded_password}"
                f"@{host}:5432/postgres"
            )

        old_url = str(config.get("SAFEGUARD_DATABASE_URL", "")).strip()
        if old_url:
            return old_url

    return os.environ.get("SAFEGUARD_DATABASE_URL", "").strip()


def backend(db_path=None):
    """Allow explicit db_path only in local SQLite tests/tools."""
    return "postgresql" if db_path is None and _postgres_url() else "sqlite"


def _pg_connect():
    from psycopg import connect
    from psycopg.rows import dict_row
    url = _postgres_url()
    if not url:
        raise RuntimeError("Supabase connection is not configured")
    # Session pooler is supported with standard Psycopg prepared queries.
    return connect(url, sslmode="require", connect_timeout=10, row_factory=dict_row)


def migrate_legacy_database():
    """Copy old local SQLite file on first use, without touching the original."""
    if DB_PATH.exists() or not LEGACY_DB_PATH.exists():
        return False
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(str(LEGACY_DB_PATH), timeout=15)) as old_db:
        with closing(sqlite3.connect(str(DB_PATH), timeout=15)) as new_db:
            old_db.backup(new_db)
    return True


def _sqlite_connect(db_path=None):
    path = Path(db_path) if db_path is not None else DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(path), timeout=10)
    db.row_factory = sqlite3.Row
    return db


def initialize_database(db_path=None):
    if backend(db_path) == "postgresql":
        # Supabase tables were created explicitly in the SQL Editor.
        # Do not create or alter tables on every Streamlit page rerun.
        return
    if db_path is None:
        migrate_legacy_database()
    with closing(_sqlite_connect(db_path)) as db:
        with db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS admins (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    password_salt BLOB NOT NULL,
                    password_hash BLOB NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS analyses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    message_text TEXT NOT NULL,
                    normalized_text TEXT,
                    prediction TEXT NOT NULL CHECK (prediction IN ('spam', 'ham')),
                    model_probability REAL CHECK (
                        model_probability IS NULL OR
                        (model_probability >= 0 AND model_probability <= 1)
                    ),
                    model_version TEXT NOT NULL,
                    analyzed_at TEXT NOT NULL
                )
            """)
            db.execute("""CREATE INDEX IF NOT EXISTS idx_analyses_analyzed_at
                          ON analyses(analyzed_at)""")


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_admin(username, db_path=None):
    if backend(db_path) == "postgresql":
        with _pg_connect() as db:
            return db.execute("""SELECT id, username, password_salt, password_hash
                                FROM safeguard_private.admins WHERE username = %s""",
                              (username,)).fetchone()
    with closing(_sqlite_connect(db_path)) as db:
        row = db.execute("""SELECT id, username, password_salt, password_hash
                            FROM admins WHERE username = ?""", (username,)).fetchone()
        return dict(row) if row else None


def upsert_admin(username, salt, password_hash, reset=False, db_path=None):
    """Only call from trusted CLI, never a public registration page."""
    if backend(db_path) == "postgresql":
        with _pg_connect() as db:
            if reset:
                row = db.execute("""UPDATE safeguard_private.admins
                                    SET password_salt=%s, password_hash=%s
                                    WHERE username=%s RETURNING id""",
                                 (salt, password_hash, username)).fetchone()
                return row is not None
            db.execute("""INSERT INTO safeguard_private.admins
                          (username, password_salt, password_hash)
                          VALUES (%s, %s, %s)""", (username, salt, password_hash))
            return True
    with closing(_sqlite_connect(db_path)) as db:
        with db:
            if reset:
                cursor = db.execute("""UPDATE admins SET password_salt=?, password_hash=?
                                       WHERE username=?""", (salt, password_hash, username))
                return cursor.rowcount == 1
            db.execute("""INSERT INTO admins
                       (username, password_salt, password_hash, created_at)
                       VALUES (?, ?, ?, ?)""", (username, salt, password_hash, utc_now()))
            return True


def save_analysis(message_text, prediction, model_version,
                  normalized_text=None, model_probability=None, db_path=None):
    """Only for completed real ML inferences (currently NOT called by UI).

    model_probability is the model's estimated probability for the predicted
    class, NOT a calibrated risk probability.
    """
    if not isinstance(message_text, str) or not message_text.strip():
        raise ValueError("message_text must be non-empty")
    if prediction not in ("spam", "ham"):
        raise ValueError("prediction must be 'spam' or 'ham'")
    if not isinstance(model_version, str) or not model_version.strip():
        raise ValueError("model_version must be non-empty")
    if (model_probability is not None and
        (not isinstance(model_probability, (int, float)) or not 0 <= model_probability <= 1)):
        raise ValueError("model_probability must be between 0 and 1")

    if backend(db_path) == "postgresql":
        with _pg_connect() as db:
            row = db.execute("""INSERT INTO safeguard_private.analyses
                                (message_text, normalized_text, prediction,
                                 model_probability, model_version)
                                VALUES (%s, %s, %s, %s, %s) RETURNING id""",
                             (message_text, normalized_text, prediction,
                              model_probability, model_version)).fetchone()
            return row["id"]
    with closing(_sqlite_connect(db_path)) as db:
        with db:
            cur = db.execute("""INSERT INTO analyses
                (message_text, normalized_text, prediction, model_probability,
                 model_version, analyzed_at) VALUES (?, ?, ?, ?, ?, ?)""",
                (message_text, normalized_text, prediction, model_probability,
                 model_version, utc_now()))
            return cur.lastrowid


def count_analyses(db_path=None):
    if backend(db_path) == "postgresql":
        with _pg_connect() as db:
            return db.execute("SELECT COUNT(*) AS n FROM safeguard_private.analyses").fetchone()["n"]
    with closing(_sqlite_connect(db_path)) as db:
        return db.execute("SELECT COUNT(*) FROM analyses").fetchone()[0]


def list_analyses(limit=200, db_path=None):
    limit = min(max(int(limit), 1), 1000)
    if backend(db_path) == "postgresql":
        with _pg_connect() as db:
            return db.execute("""SELECT id, analyzed_at, prediction,
                                model_probability, model_version, message_text,
                                normalized_text FROM safeguard_private.analyses
                                ORDER BY id DESC LIMIT %s""", (limit,)).fetchall()
    with closing(_sqlite_connect(db_path)) as db:
        rows = db.execute("""SELECT id, analyzed_at, prediction,
                            model_probability, model_version, message_text,
                            normalized_text FROM analyses
                            ORDER BY id DESC LIMIT ?""", (limit,)).fetchall()
        return [dict(row) for row in rows]


def delete_analysis(record_id, db_path=None):
    record_id = int(record_id)
    if backend(db_path) == "postgresql":
        with _pg_connect() as db:
            row = db.execute("""DELETE FROM safeguard_private.analyses
                                WHERE id = %s RETURNING id""", (record_id,)).fetchone()
            return row is not None
    with closing(_sqlite_connect(db_path)) as db:
        with db:
            cur = db.execute("DELETE FROM analyses WHERE id=?", (record_id,))
            return cur.rowcount == 1

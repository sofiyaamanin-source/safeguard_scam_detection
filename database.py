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
            # --- Step 19: user accounts, per-user scans and stored reports ---
            db.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT NOT NULL UNIQUE,
                    display_name TEXT NOT NULL,
                    auth_provider TEXT NOT NULL CHECK (auth_provider IN ('password', 'google')),
                    password_salt BLOB,
                    password_hash BLOB,
                    created_at TEXT NOT NULL,
                    last_login_at TEXT
                )
            """)
            columns = [r["name"] for r in db.execute("PRAGMA table_info(analyses)")]
            if "user_id" not in columns:
                db.execute("""ALTER TABLE analyses ADD COLUMN user_id INTEGER
                              REFERENCES users(id) ON DELETE SET NULL""")
            db.execute("""CREATE INDEX IF NOT EXISTS idx_analyses_user
                          ON analyses(user_id)""")
            db.execute("""
                CREATE TABLE IF NOT EXISTS reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    report_type TEXT NOT NULL CHECK (report_type IN
                        ('user_result', 'admin_summary', 'history_log_image')),
                    created_by_role TEXT NOT NULL CHECK (created_by_role IN ('user', 'admin')),
                    created_by_name TEXT NOT NULL,
                    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                    analysis_id INTEGER REFERENCES analyses(id) ON DELETE SET NULL,
                    title TEXT NOT NULL,
                    summary TEXT,
                    file_name TEXT NOT NULL,
                    mime_type TEXT NOT NULL,
                    content BLOB NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)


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
                  normalized_text=None, model_probability=None, user_id=None,
                  db_path=None):
    """Save one completed Model C inference, linked to the signed-in user.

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
                                 model_probability, model_version, user_id)
                                VALUES (%s, %s, %s, %s, %s, %s) RETURNING id""",
                             (message_text, normalized_text, prediction,
                              model_probability, model_version, user_id)).fetchone()
            return row["id"]
    with closing(_sqlite_connect(db_path)) as db:
        with db:
            cur = db.execute("""INSERT INTO analyses
                (message_text, normalized_text, prediction, model_probability,
                 model_version, analyzed_at, user_id) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (message_text, normalized_text, prediction, model_probability,
                 model_version, utc_now(), user_id))
            return cur.lastrowid


def count_analyses(db_path=None):
    if backend(db_path) == "postgresql":
        with _pg_connect() as db:
            return db.execute("SELECT COUNT(*) AS n FROM safeguard_private.analyses").fetchone()["n"]
    with closing(_sqlite_connect(db_path)) as db:
        return db.execute("SELECT COUNT(*) FROM analyses").fetchone()[0]


def list_analyses(limit=200, user_id=None, db_path=None):
    """Most recent analyses with the owner's email/name (admin history log)."""
    limit = min(max(int(limit), 1), 5000)
    cols = """a.id, a.analyzed_at, a.user_id, u.email AS user_email,
              u.display_name AS user_name, a.prediction, a.model_probability,
              a.model_version, a.message_text, a.normalized_text"""
    if backend(db_path) == "postgresql":
        where = "WHERE a.user_id = %s" if user_id is not None else ""
        params = ((user_id,) if user_id is not None else ()) + (limit,)
        with _pg_connect() as db:
            return db.execute(f"""SELECT {cols} FROM {SCHEMA}.analyses a
                                 LEFT JOIN {SCHEMA}.users u ON u.id = a.user_id
                                 {where} ORDER BY a.id DESC LIMIT %s""", params).fetchall()
    where = "WHERE a.user_id = ?" if user_id is not None else ""
    params = ((user_id,) if user_id is not None else ()) + (limit,)
    with closing(_sqlite_connect(db_path)) as db:
        rows = db.execute(f"""SELECT {cols} FROM analyses a
                             LEFT JOIN users u ON u.id = a.user_id
                             {where} ORDER BY a.id DESC LIMIT ?""", params).fetchall()
        return [dict(row) for row in rows]


def delete_analysis(record_id, db_path=None):
    """Administrator delete. Also removes user reports made from this scan."""
    return _delete_analysis(int(record_id), None, db_path)


def delete_user_analysis(record_id, user_id, db_path=None):
    """A user erasing their OWN message. The user_id condition stops anyone
    deleting another person's record."""
    return _delete_analysis(int(record_id), int(user_id), db_path)


def _delete_analysis(record_id, user_id, db_path):
    # Reports made from this scan are deleted first (they contain the message),
    # then the scan itself. With user_id set, both only happen for the owner.
    if backend(db_path) == "postgresql":
        owner = "AND user_id = %s" if user_id is not None else ""
        params = (record_id,) + ((user_id,) if user_id is not None else ())
        with _pg_connect() as db:
            db.execute(f"""DELETE FROM {SCHEMA}.reports
                           WHERE report_type = 'user_result' AND analysis_id IN
                                 (SELECT id FROM {SCHEMA}.analyses WHERE id = %s {owner})""",
                       params)
            row = db.execute(f"""DELETE FROM {SCHEMA}.analyses
                                WHERE id = %s {owner} RETURNING id""", params).fetchone()
            return row is not None
    owner = "AND user_id = ?" if user_id is not None else ""
    params = (record_id,) + ((user_id,) if user_id is not None else ())
    with closing(_sqlite_connect(db_path)) as db:
        with db:
            db.execute(f"""DELETE FROM reports WHERE report_type = 'user_result' AND
                           analysis_id IN (SELECT id FROM analyses WHERE id = ? {owner})""",
                       params)
            cur = db.execute(f"DELETE FROM analyses WHERE id=? {owner}", params)
            return cur.rowcount == 1


# ---------------------------------------------------------------------------
# Step 19: user accounts
# ---------------------------------------------------------------------------

USER_COLS = """id, email, display_name, auth_provider, password_salt,
               password_hash, created_at, last_login_at"""


def get_user_by_email(email, db_path=None):
    email = (email or "").strip().lower()
    if backend(db_path) == "postgresql":
        with _pg_connect() as db:
            return db.execute(f"SELECT {USER_COLS} FROM {SCHEMA}.users WHERE email = %s",
                              (email,)).fetchone()
    with closing(_sqlite_connect(db_path)) as db:
        row = db.execute(f"SELECT {USER_COLS} FROM users WHERE email = ?", (email,)).fetchone()
        return dict(row) if row else None


def create_user(email, display_name, auth_provider, password_salt=None,
                password_hash=None, db_path=None):
    email = email.strip().lower()
    if backend(db_path) == "postgresql":
        with _pg_connect() as db:
            return db.execute(f"""INSERT INTO {SCHEMA}.users
                                 (email, display_name, auth_provider, password_salt,
                                  password_hash, last_login_at)
                                 VALUES (%s, %s, %s, %s, %s, now()) RETURNING id""",
                              (email, display_name, auth_provider, password_salt,
                               password_hash)).fetchone()["id"]
    with closing(_sqlite_connect(db_path)) as db:
        with db:
            now = utc_now()
            return db.execute("""INSERT INTO users (email, display_name, auth_provider,
                                 password_salt, password_hash, created_at, last_login_at)
                                 VALUES (?, ?, ?, ?, ?, ?, ?)""",
                              (email, display_name, auth_provider, password_salt,
                               password_hash, now, now)).lastrowid


def touch_user_login(user_id, db_path=None):
    if backend(db_path) == "postgresql":
        with _pg_connect() as db:
            db.execute(f"UPDATE {SCHEMA}.users SET last_login_at = now() WHERE id = %s",
                       (user_id,))
        return
    with closing(_sqlite_connect(db_path)) as db:
        with db:
            db.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (utc_now(), user_id))


def list_users(db_path=None):
    sql = """SELECT u.id, u.email, u.display_name, u.auth_provider, u.created_at,
                    u.last_login_at, COUNT(a.id) AS scans,
                    SUM(CASE WHEN a.prediction = 'spam' THEN 1 ELSE 0 END) AS flagged_spam
             FROM {s}users u LEFT JOIN {s}analyses a ON a.user_id = u.id
             GROUP BY u.id, u.email, u.display_name, u.auth_provider, u.created_at,
                      u.last_login_at
             ORDER BY u.id"""
    if backend(db_path) == "postgresql":
        with _pg_connect() as db:
            return db.execute(sql.format(s=SCHEMA + ".")).fetchall()
    with closing(_sqlite_connect(db_path)) as db:
        return [dict(r) for r in db.execute(sql.format(s=""))]


# ---------------------------------------------------------------------------
# Step 19: reports stored inside the database (PDF / PNG / JPEG bytes)
# ---------------------------------------------------------------------------

def save_report(report_type, created_by_role, created_by_name, title, file_name,
                mime_type, content, summary=None, user_id=None, analysis_id=None,
                db_path=None):
    params = (report_type, created_by_role, created_by_name, user_id, analysis_id,
              title, summary, file_name, mime_type, bytes(content))
    if backend(db_path) == "postgresql":
        with _pg_connect() as db:
            return db.execute(f"""INSERT INTO {SCHEMA}.reports
                (report_type, created_by_role, created_by_name, user_id, analysis_id,
                 title, summary, file_name, mime_type, content)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
                params).fetchone()["id"]
    with closing(_sqlite_connect(db_path)) as db:
        with db:
            return db.execute("""INSERT INTO reports
                (report_type, created_by_role, created_by_name, user_id, analysis_id,
                 title, summary, file_name, mime_type, content, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                params + (utc_now(),)).lastrowid


def list_reports(user_id=None, db_path=None):
    """Report metadata (without file bytes). user_id limits to one user's reports."""
    cols = """id, created_at, report_type, created_by_role, created_by_name, user_id,
              analysis_id, title, summary, file_name, mime_type"""
    if backend(db_path) == "postgresql":
        where = "WHERE user_id = %s" if user_id is not None else ""
        with _pg_connect() as db:
            return db.execute(f"SELECT {cols} FROM {SCHEMA}.reports {where} ORDER BY id DESC",
                              (user_id,) if user_id is not None else ()).fetchall()
    where = "WHERE user_id = ?" if user_id is not None else ""
    with closing(_sqlite_connect(db_path)) as db:
        return [dict(r) for r in db.execute(
            f"SELECT {cols} FROM reports {where} ORDER BY id DESC",
            (user_id,) if user_id is not None else ())]


def get_report_content(report_id, db_path=None):
    if backend(db_path) == "postgresql":
        with _pg_connect() as db:
            row = db.execute(f"SELECT content FROM {SCHEMA}.reports WHERE id = %s",
                             (int(report_id),)).fetchone()
    else:
        with closing(_sqlite_connect(db_path)) as db:
            row = db.execute("SELECT content FROM reports WHERE id = ?",
                             (int(report_id),)).fetchone()
    return bytes(row["content"]) if row else None


def delete_report(report_id, db_path=None):
    if backend(db_path) == "postgresql":
        with _pg_connect() as db:
            return db.execute(f"DELETE FROM {SCHEMA}.reports WHERE id = %s RETURNING id",
                              (int(report_id),)).fetchone() is not None
    with closing(_sqlite_connect(db_path)) as db:
        with db:
            return db.execute("DELETE FROM reports WHERE id = ?",
                              (int(report_id),)).rowcount == 1


def missing_tables(db_path=None):
    """Names of Safeguard tables/columns that the current database still lacks."""
    if backend(db_path) != "postgresql":
        return []
    with _pg_connect() as db:
        row = db.execute(f"""SELECT to_regclass('{SCHEMA}.users') AS users,
                                    to_regclass('{SCHEMA}.reports') AS reports,
                                    EXISTS (SELECT 1 FROM information_schema.columns
                                            WHERE table_schema = '{SCHEMA}'
                                              AND table_name = 'analyses'
                                              AND column_name = 'user_id') AS user_id""").fetchone()
    missing = [name for name in ("users", "reports") if row[name] is None]
    if not row["user_id"]:
        missing.append("analyses.user_id")
    return missing

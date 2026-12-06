"""Step 21: database tables for retraining the model.

training_data   new labelled messages added by administrators
emoji_mappings  new emoji rules (picture emoji -> word, or disguised letter)
model_versions  every trained model (gzip JSON), metrics and which one is active

Supabase: create them once with Safeguard_Supabase_Migration_Step21_Retraining.sql.
Local SQLite: created automatically by init_ml_tables().
"""

import gzip
import json
from contextlib import closing

from database import SCHEMA, _pg_connect, _sqlite_connect, backend, utc_now

SQLITE_TABLES = [
    """CREATE TABLE IF NOT EXISTS training_data (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        dataset_name TEXT NOT NULL,
        message TEXT NOT NULL,
        label TEXT NOT NULL CHECK (label IN ('spam', 'ham')),
        language TEXT,
        source TEXT NOT NULL CHECK (source IN ('upload', 'manual', 'user_scan')),
        analysis_id INTEGER,
        added_by TEXT NOT NULL,
        added_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS emoji_mappings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        emoji TEXT NOT NULL UNIQUE,
        kind TEXT NOT NULL CHECK (kind IN ('concept', 'letter')),
        replacement TEXT NOT NULL,
        added_by TEXT NOT NULL,
        added_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS model_versions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        version TEXT NOT NULL UNIQUE,
        created_by TEXT NOT NULL,
        created_at TEXT NOT NULL,
        notes TEXT,
        base_rows INTEGER NOT NULL,
        new_rows INTEGER NOT NULL,
        metrics TEXT NOT NULL,
        model_gz BLOB NOT NULL,
        is_active INTEGER NOT NULL DEFAULT 0,
        activated_at TEXT)""",
]


def init_ml_tables(db_path=None):
    if backend(db_path) == "postgresql":
        return
    with closing(_sqlite_connect(db_path)) as db:
        with db:
            for sql in SQLITE_TABLES:
                db.execute(sql)


def _q(sql_pg, sql_lite, params=(), fetch=None, db_path=None):
    """Run one statement on whichever backend is active.
    fetch: None, 'one', 'all' or 'id' (inserted id)."""
    if backend(db_path) == "postgresql":
        with _pg_connect() as db:
            if fetch == "id":
                return db.execute(sql_pg + " RETURNING id", params).fetchone()["id"]
            cur = db.execute(sql_pg, params)
            if fetch == "one":
                return cur.fetchone()
            if fetch == "all":
                return cur.fetchall()
            return cur.rowcount
    init_ml_tables(db_path)
    with closing(_sqlite_connect(db_path)) as db:
        with db:
            cur = db.execute(sql_lite, params)
            if fetch == "id":
                return cur.lastrowid
            if fetch == "one":
                row = cur.fetchone()
                return dict(row) if row else None
            if fetch == "all":
                return [dict(r) for r in cur.fetchall()]
            return cur.rowcount


def _both(sql):
    """Same SQL for both backends: %s placeholders and schema prefix for Postgres."""
    return sql.replace("{s}", SCHEMA + "."), sql.replace("{s}", "").replace("%s", "?")


# ---------------------------------------------------------------- training data

def add_training_rows(rows, dataset_name, source, added_by, db_path=None):
    """rows: list of dicts with message, label, optional language / analysis_id."""
    pg, lite = _both("""INSERT INTO {s}training_data
        (dataset_name, message, label, language, source, analysis_id, added_by, added_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""")
    now = utc_now()
    params = [(dataset_name, r["message"], r["label"], r.get("language") or None, source,
               r.get("analysis_id"), added_by, now) for r in rows]
    if backend(db_path) == "postgresql":
        with _pg_connect() as db:
            with db.cursor() as cur:
                cur.executemany(pg, params)
        return len(params)
    init_ml_tables(db_path)
    with closing(_sqlite_connect(db_path)) as db:
        with db:
            db.executemany(lite, params)
    return len(params)


def list_training_rows(db_path=None):
    pg, lite = _both("""SELECT id, dataset_name, message, label, language, source,
                               analysis_id, added_by, added_at
                        FROM {s}training_data ORDER BY id""")
    return _q(pg, lite, fetch="all", db_path=db_path)


def list_training_datasets(db_path=None):
    pg, lite = _both("""SELECT dataset_name, source, COUNT(*) AS rows_total,
                               SUM(CASE WHEN label = 'spam' THEN 1 ELSE 0 END) AS spam,
                               SUM(CASE WHEN label = 'ham' THEN 1 ELSE 0 END) AS ham,
                               MIN(added_by) AS added_by, MAX(added_at) AS added_at
                        FROM {s}training_data GROUP BY dataset_name, source
                        ORDER BY MAX(added_at) DESC""")
    return _q(pg, lite, fetch="all", db_path=db_path)


def delete_training_dataset(dataset_name, db_path=None):
    pg, lite = _both("DELETE FROM {s}training_data WHERE dataset_name = %s")
    return _q(pg, lite, (dataset_name,), db_path=db_path)


# ---------------------------------------------------------------- emoji rules

def list_emoji_mappings(db_path=None):
    pg, lite = _both("""SELECT id, emoji, kind, replacement, added_by, added_at
                        FROM {s}emoji_mappings ORDER BY id""")
    return _q(pg, lite, fetch="all", db_path=db_path)


def add_emoji_mapping(emoji, kind, replacement, added_by, db_path=None):
    pg, lite = _both("""INSERT INTO {s}emoji_mappings (emoji, kind, replacement, added_by, added_at)
                        VALUES (%s, %s, %s, %s, %s)""")
    return _q(pg, lite, (emoji, kind, replacement, added_by, utc_now()), fetch="id",
              db_path=db_path)


def delete_emoji_mapping(mapping_id, db_path=None):
    pg, lite = _both("DELETE FROM {s}emoji_mappings WHERE id = %s")
    return _q(pg, lite, (int(mapping_id),), db_path=db_path)


# ---------------------------------------------------------------- model versions

def save_model_version(version, created_by, notes, base_rows, new_rows, metrics, model_dict,
                       db_path=None):
    blob = gzip.compress(json.dumps(model_dict).encode("utf-8"))
    pg, lite = _both("""INSERT INTO {s}model_versions
        (version, created_by, created_at, notes, base_rows, new_rows, metrics, model_gz, is_active)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""")
    active = False if backend(db_path) == "postgresql" else 0
    return _q(pg, lite, (version, created_by, utc_now(), notes, base_rows, new_rows,
                         json.dumps(metrics), blob, active), fetch="id", db_path=db_path)


def list_model_versions(db_path=None):
    pg, lite = _both("""SELECT id, version, created_by, created_at, notes, base_rows, new_rows,
                               metrics, is_active, activated_at
                        FROM {s}model_versions ORDER BY id DESC""")
    rows = _q(pg, lite, fetch="all", db_path=db_path) or []
    for r in rows:
        r["metrics"] = json.loads(r["metrics"]) if isinstance(r["metrics"], str) else r["metrics"]
        r["is_active"] = bool(r["is_active"])
    return rows


def get_model_json(version_id, db_path=None):
    pg, lite = _both("SELECT model_gz FROM {s}model_versions WHERE id = %s")
    row = _q(pg, lite, (int(version_id),), fetch="one", db_path=db_path)
    return json.loads(gzip.decompress(bytes(row["model_gz"])).decode("utf-8")) if row else None


def get_active_model(db_path=None):
    """(version, model_dict) of the deployed retrained model, or None to use the original."""
    pg, lite = _both("""SELECT id, version FROM {s}model_versions
                        WHERE is_active = %s ORDER BY activated_at DESC LIMIT 1""")
    flag = True if backend(db_path) == "postgresql" else 1
    row = _q(pg, lite, (flag,), fetch="one", db_path=db_path)
    if not row:
        return None
    return row["version"], get_model_json(row["id"], db_path=db_path)


def set_active_model(version_id, db_path=None):
    """version_id None = go back to the original Model C file."""
    off, on = ((False, True) if backend(db_path) == "postgresql" else (0, 1))
    if backend(db_path) == "postgresql":
        with _pg_connect() as db:
            db.execute(f"UPDATE {SCHEMA}.model_versions SET is_active = %s", (off,))
            if version_id is not None:
                db.execute(f"""UPDATE {SCHEMA}.model_versions SET is_active = %s,
                               activated_at = now() WHERE id = %s""", (on, int(version_id)))
        return
    init_ml_tables(db_path)
    with closing(_sqlite_connect(db_path)) as db:
        with db:
            db.execute("UPDATE model_versions SET is_active = 0")
            if version_id is not None:
                db.execute("""UPDATE model_versions SET is_active = 1, activated_at = ?
                              WHERE id = ?""", (utc_now(), int(version_id)))


def ml_tables_missing(db_path=None):
    if backend(db_path) != "postgresql":
        return []
    with _pg_connect() as db:
        row = db.execute(f"""SELECT to_regclass('{SCHEMA}.training_data') AS training_data,
                                    to_regclass('{SCHEMA}.emoji_mappings') AS emoji_mappings,
                                    to_regclass('{SCHEMA}.model_versions') AS model_versions"""
                         ).fetchone()
    return [k for k, v in row.items() if v is None]

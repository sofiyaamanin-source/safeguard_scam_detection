"""Create/reset admin in chosen database.

Run: python setup_admin.py --remote-only
(Without --remote-only it can intentionally manage a local SQLite account.)
"""
import getpass
import sqlite3
import sys

from auth import register_admin
from database import backend, initialize_database


def main():
    initialize_database()
    remote = backend() == "postgresql"
    if "--remote-only" in sys.argv and not remote:
        print("Supabase is not configured. No account created.")
        print("Create .streamlit/secrets.toml with SAFEGUARD_DATABASE_URL first.")
        return
    print("Safeguard administrator setup")
    print("Destination:", "SUPABASE POSTGRESQL" if remote else "LOCAL SQLITE")
    print("Existing accounts in the other database are not automatically copied.")
    reset = "--reset" in sys.argv
    if reset:
        print("MODE: password reset for an existing username")
    username = input("Admin username: ").strip()
    password = getpass.getpass("Admin password (at least 12 characters): ")
    again = getpass.getpass("Confirm password: ")
    if password != again:
        print("Passwords do not match. Nothing changed.")
        return
    try:
        updated = register_admin(username, password, reset=reset)
    except (sqlite3.IntegrityError, _pg_unique_violation()):
        print("Username already exists. Choose another or run with --reset.")
        return
    except ValueError as error:
        print("Error:", error)
        return
    if updated:
        print("Administrator account saved in", "Supabase." if remote else "SQLite.")
    else:
        print("Account not found; no password reset performed.")


def _pg_unique_violation():
    try:
        from psycopg.errors import UniqueViolation
        return UniqueViolation
    except ImportError:
        return type("UnavailableUniqueViolation", (Exception,), {})


if __name__ == "__main__":
    main()

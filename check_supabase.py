"""Safe connectivity check: prints database status, not credentials."""
from database import backend, initialize_database


def main():
    chosen = backend()
    print("Safeguard database backend:", chosen)
    if chosen != "postgresql":
        print("Supabase is not configured. Check .streamlit/secrets.toml")
        return
    try:
        from database import _pg_connect
        with _pg_connect() as db:
            rows = db.execute("""SELECT
                    to_regclass('safeguard_private.admins') AS admins,
                    to_regclass('safeguard_private.analyses') AS analyses""").fetchone()
            if rows["admins"] is None or rows["analyses"] is None:
                print("Connected, but required Safeguard tables are missing.")
                return
            n_admin = db.execute(
                "SELECT COUNT(*) AS n FROM safeguard_private.admins").fetchone()["n"]
            n_analyses = db.execute(
                "SELECT COUNT(*) AS n FROM safeguard_private.analyses").fetchone()["n"]
        print("SUCCESS: Connected to Supabase PostgreSQL over SSL.")
        print("Required tables: FOUND")
        print("Administrator records:", n_admin)
        print("Analysis records:", n_analyses)
        from database import missing_tables
        missing = missing_tables()
        if missing:
            print("Step 19 tables: MISSING ->", ", ".join(missing))
            print("Run Safeguard_Supabase_Migration_Step19_Users_Reports.sql in the SQL Editor.")
        else:
            with _pg_connect() as db:
                n_users = db.execute("SELECT COUNT(*) AS n FROM safeguard_private.users").fetchone()["n"]
                n_reports = db.execute("SELECT COUNT(*) AS n FROM safeguard_private.reports").fetchone()["n"]
            print("Step 19 tables (users, reports, analyses.user_id): FOUND")
            print("User accounts:", n_users)
            print("Stored reports:", n_reports)
    
    except Exception as exc:
        error = str(exc).lower()

        print("FAILED to connect.")
        print("Error type:", type(exc).__name__)

        if "password authentication failed" in error:
            print("Diagnosis: Database password or credentials rejected.")

        elif "tenant or user not found" in error:
            print("Diagnosis: Incorrect pooler hostname or username.")

        elif "circuit breaker" in error:
            print("Diagnosis: Pooler temporarily blocked new connections.")

        elif "could not translate host" in error or "getaddrinfo" in error or "name or service not known" in error:
            print("Diagnosis: Hostname or DNS problem.")

        elif "timeout" in error or "timed out" in error:
            print("Diagnosis: Network connection timed out.")

        elif "connection refused" in error:
            print("Diagnosis: Server refused the connection.")

        elif "ssl" in error or "certificate" in error:
            print("Diagnosis: SSL/TLS connection problem.")

        else:
            print("Diagnosis: Unclassified connection error.")

        print("No connection credentials displayed.")



if __name__ == "__main__":
    main()

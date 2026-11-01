SAFEGUARD — NEXT STEP: CONNECT SUPABASE TO STREAMLIT

Prerequisite: you have already run Safeguard_Supabase_Schema.sql in SQL Editor.

1. Stop Streamlit (Ctrl + C). Back up your current project folder.
2. Copy all updated Python files into your existing FYP_Streamlit folder.
   Keep your existing .venv and data folders. Do NOT delete safeguard.db.
3. Run in your activated virtual environment:
      python -m pip install -r requirements.txt
4. In Supabase Dashboard, click CONNECT (green button), choose Session pooler.
   Use the exact connection string shown there (usually port 5432).
   DO NOT use the project URL containing https://...supabase.co.
   Direct database hostname may require IPv6; Session pooler supports IPv4.
5. Under FYP_Streamlit/.streamlit, create secrets.toml.
   Copy .streamlit/secrets.toml.example to secrets.toml and replace the string
   with your connection string (including your password). If password includes
   special URL characters, percent-encode them. Never upload or share this file.
6. Verify connection in VS Code terminal:
      python check_supabase.py
   Expected: SUCCESS, Required tables FOUND; zero records initially.
   Do NOT send screenshots displaying database URL, passwords or secrets.
7. Create a new admin record in Supabase (your existing local SQLite login is
   NOT automatically copied to Supabase):
      python setup_admin.py --remote-only
   You may use the same admin username and password as before.
8. Run app:
      python -m streamlit run app.py
   Log in, open Analysis History (0 records expected); test logging out.
9. This project is NOT READY FOR PUBLIC HOSTING yet: login rate limits,
   database privileges, privacy policy and data retention need to be completed.
   Safeguard UI does NOT yet write any analysis records until real ML integration.

TO RETURN TO LOCAL SQLITE:
- Stop Streamlit.
- Move .streamlit/secrets.toml to a safe filename OUTSIDE .streamlit.
- Restart app. Existing local safeguard.db remains intact.

COMMUNITY CLOUD LATER:
- Add same top-level SAFEGUARD_DATABASE_URL under Community Cloud Secrets.
- Never commit secrets.toml, .env, SQLite files, or passwords to GitHub.
- The database URL is a SERVER-SIDE secret; don't expose in UI.

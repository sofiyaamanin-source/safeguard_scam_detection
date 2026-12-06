"""Local demo admin credential helpers. No plaintext passwords are stored."""

import hashlib
import hmac
import os
from database import get_admin, upsert_admin


def password_digest(password, salt):
    return hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32
    )


def register_admin(username, password, *, reset=False, db_path=None):
    if not username or not username.strip():
        raise ValueError("Please enter a username")
    if len(password) < 12:
        raise ValueError("Password must contain at least 12 characters")
    salt = os.urandom(16)
    digest = password_digest(password, salt)
    return upsert_admin(username.strip(), salt, digest,
                        reset=reset, db_path=db_path)


def verify_admin(username, password, db_path=None):
    admin = get_admin(username.strip(), db_path=db_path)
    if admin is None:
        return False
    actual = password_digest(password, admin["password_salt"])
    return hmac.compare_digest(actual, admin["password_hash"])


# ---------------------------------------------------------------------------
# Step 19: public user accounts (email + password). Google accounts are
# verified by Google itself, so no password is stored for them.
# ---------------------------------------------------------------------------
import re
from database import create_user, get_user_by_email, touch_user_login

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def register_user(email, display_name, password, confirm_password, db_path=None):
    email = (email or "").strip().lower()
    display_name = (display_name or "").strip()
    if not EMAIL_PATTERN.match(email):
        raise ValueError("Please enter a valid email address.")
    if not display_name:
        raise ValueError("Please enter your name.")
    if len(password) < 8:
        raise ValueError("Password must contain at least 8 characters.")
    if password != confirm_password:
        raise ValueError("The two passwords do not match.")
    existing = get_user_by_email(email, db_path=db_path)
    if existing is not None:
        if existing["auth_provider"] == "google":
            raise ValueError("This email is registered with Google. Use 'Sign in with Google'.")
        raise ValueError("An account with this email already exists. Please log in.")
    salt = os.urandom(16)
    user_id = create_user(email, display_name, "password", salt,
                          password_digest(password, salt), db_path=db_path)
    return {"id": user_id, "email": email, "display_name": display_name,
            "auth_provider": "password"}


def verify_user(email, password, db_path=None):
    """Return the user dict if the email/password is correct, otherwise None."""
    user = get_user_by_email(email, db_path=db_path)
    if user is None or user["auth_provider"] != "password" or not user["password_salt"]:
        password_digest(password, os.urandom(16))  # similar timing for unknown emails
        return None
    actual = password_digest(password, bytes(user["password_salt"]))
    if not hmac.compare_digest(actual, bytes(user["password_hash"])):
        return None
    touch_user_login(user["id"], db_path=db_path)
    return {k: user[k] for k in ("id", "email", "display_name", "auth_provider")}


def get_or_create_google_user(email, display_name, db_path=None):
    """Called after Google has confirmed who the person is (st.login)."""
    email = (email or "").strip().lower()
    if not EMAIL_PATTERN.match(email):
        raise ValueError("Google did not return a valid email address.")
    user = get_user_by_email(email, db_path=db_path)
    if user is None:
        name = (display_name or email.split("@")[0]).strip()
        user_id = create_user(email, name, "google", db_path=db_path)
        return {"id": user_id, "email": email, "display_name": name, "auth_provider": "google"}
    touch_user_login(user["id"], db_path=db_path)
    return {k: user[k] for k in ("id", "email", "display_name", "auth_provider")}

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

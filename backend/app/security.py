"""Password hashing (PBKDF2) and JWT tokens."""
import hashlib
import hmac
import os
import secrets
import time

import jwt

SECRET = os.getenv("JWT_SECRET") or secrets.token_hex(32)
TOKEN_SECONDS = 8 * 60 * 60
ITERATIONS = 600_000


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), ITERATIONS)
    return f"{salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt = stored.split("$")[0]
    return hmac.compare_digest(hash_password(password, salt), stored)


def create_token(user_id: int) -> str:
    payload = {"sub": str(user_id), "exp": int(time.time()) + TOKEN_SECONDS}
    return jwt.encode(payload, SECRET, algorithm="HS256")


def read_token(token: str) -> int:
    return int(jwt.decode(token, SECRET, algorithms=["HS256"])["sub"])

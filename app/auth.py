"""Single-user password authentication, session state and CSRF tokens.

Passwords are stored as scrypt hashes (stdlib only, no extra dependency) and
compared in constant time. The session is a signed cookie managed by Starlette's
SessionMiddleware; the application stores no server-side session table.
"""

from __future__ import annotations

import getpass
import hashlib
import hmac
import secrets
import sys

from starlette.requests import Request

SCRYPT_N = 16384
SCRYPT_R = 8
SCRYPT_P = 1
KEY_LENGTH = 32

SESSION_KEY = "authenticated"
CSRF_KEY = "csrf_token"


def hash_password(password: str, *, salt: bytes | None = None) -> str:
    """Return a self-describing scrypt hash: scrypt$n$r$p$salt$key."""
    if not password:
        raise ValueError("Password must not be empty.")
    salt = salt or secrets.token_bytes(16)
    key = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=KEY_LENGTH,
    )
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${salt.hex()}${key.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    """Constant-time check of a password against a stored hash."""
    try:
        scheme, n, r, p, salt_hex, key_hex = encoded.split("$")
        if scheme != "scrypt":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(key_hex)
        key = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(expected),
        )
    except (ValueError, MemoryError):
        return False
    return hmac.compare_digest(key, expected)


def is_authenticated(request: Request) -> bool:
    return request.session.get(SESSION_KEY) is True


def sign_in(request: Request) -> None:
    request.session.clear()
    request.session[SESSION_KEY] = True
    request.session[CSRF_KEY] = secrets.token_urlsafe(32)


def sign_out(request: Request) -> None:
    request.session.clear()


def csrf_token(request: Request) -> str:
    """Return the session's CSRF token, creating it on first use."""
    token = request.session.get(CSRF_KEY)
    if not isinstance(token, str) or len(token) < 16:
        token = secrets.token_urlsafe(32)
        request.session[CSRF_KEY] = token
    return token


def verify_csrf(request: Request, submitted: str | None) -> bool:
    expected = request.session.get(CSRF_KEY)
    if not isinstance(expected, str) or not submitted:
        return False
    return hmac.compare_digest(expected, submitted)


def verify_csrf_header(request: Request) -> bool:
    """CSRF check for JSON fetches, which send the token in a header."""
    return verify_csrf(request, request.headers.get("x-csrf-token"))


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] != ["hash"]:
        print(
            "usage: python -m app.auth hash\n"
            "Prints an APP_PASSWORD_HASH value; the password is read from the terminal.",
            file=sys.stderr,
        )
        return 2
    password = getpass.getpass("Password: ")
    if password != getpass.getpass("Repeat password: "):
        print("Passwords do not match.", file=sys.stderr)
        return 1
    print(hash_password(password))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

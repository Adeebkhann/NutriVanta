"""Sign-in for the demo. An account is a username and a password; it holds the secret that opens that person's own profile and
dietitian records (the same HttpOnly cookie the app already uses). Passwords are stored only as scrypt hashes. This is a
demonstration: use made-up details, not real health information."""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import sqlite3
import time
from contextlib import closing
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[1] / "var" / "accounts.sqlite3"
USERNAME = re.compile(r"^[a-z0-9][a-z0-9_.-]{2,29}$")
MIN_PASSWORD = 8
WINDOW, ATTEMPTS = 60.0, 6  # failed sign-ins allowed per username per minute


class Refused(ValueError):
    pass


class AccountStore:
    def __init__(self, path: Path = DB_PATH):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.failures: dict[str, list[float]] = {}
        with closing(self._open()) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS account (username TEXT PRIMARY KEY, name TEXT NOT NULL, salt BLOB NOT NULL, "
                       "hash BLOB NOT NULL, token TEXT NOT NULL, created REAL NOT NULL)")

    def _open(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    @staticmethod
    def _hash(password: str, salt: bytes) -> bytes:
        return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)

    @staticmethod
    def clean_username(text: str) -> str:
        name = (text or "").strip().lower()
        if not USERNAME.match(name):
            raise Refused("Choose a username of 3 to 30 letters, numbers, dots, dashes or underscores.")
        return name

    def register(self, username: str, password: str, name: str = "") -> tuple[str, str]:
        user = self.clean_username(username)
        if len(password) < MIN_PASSWORD or len(password) > 128:
            raise Refused(f"Choose a password of {MIN_PASSWORD} to 128 characters.")
        salt, token = secrets.token_bytes(16), secrets.token_urlsafe(32)
        try:
            with closing(self._open()) as db, db:
                db.execute("INSERT INTO account VALUES (?, ?, ?, ?, ?, ?)",
                           (user, " ".join(name.split())[:60], salt, self._hash(password, salt), token, time.time()))
        except sqlite3.IntegrityError:
            raise Refused("That username is already taken.") from None
        return user, token

    def login(self, username: str, password: str) -> tuple[str, str, str]:
        user = (username or "").strip().lower()
        now = time.time()
        recent = [t for t in self.failures.get(user, []) if now - t < WINDOW]
        if len(recent) >= ATTEMPTS:
            raise Refused("Too many attempts. Wait a minute and try again.")
        with closing(self._open()) as db:
            row = db.execute("SELECT name, salt, hash, token FROM account WHERE username = ?", (user,)).fetchone()
        # The same work is done whether or not the username exists, so the answer does not reveal which one was wrong.
        salt = row[1] if row else b"\0" * 16
        ok = hmac.compare_digest(self._hash(password or "", salt), row[2] if row else b"\0" * 32) and row is not None
        if not ok:
            self.failures[user] = [*recent, now]
            raise Refused("That username and password do not match.")
        self.failures.pop(user, None)
        return user, row[0], row[3]

    def who(self, token: str | None) -> tuple[str, str] | None:
        if not token:
            return None
        with closing(self._open()) as db:
            row = db.execute("SELECT username, name FROM account WHERE token = ?", (token,)).fetchone()
        return (row[0], row[1]) if row else None

    def rebind(self, old: str | None, new: str) -> None:
        """A saved profile gets a fresh secret; the account that held the old one follows it."""
        if old and old != new:
            with closing(self._open()) as db, db:
                db.execute("UPDATE account SET token = ? WHERE token = ?", (new, old))

"""Hashing, tokens, origin checks, lockout policy."""
from __future__ import annotations
import hashlib, hmac, os, secrets, time

ITER = 120_000
LOCK_AFTER = 5          # failed attempts
LOCK_SECONDS = 300      # 5 min, doubles each time up to 1 h


def hash_secret(secret: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", secret.encode(), salt, ITER)
    return salt.hex() + "$" + dk.hex()


def verify_secret(secret: str, stored: str | None) -> bool:
    if not stored or "$" not in stored:
        return False
    salt, dk = stored.split("$", 1)
    try:
        calc = hashlib.pbkdf2_hmac("sha256", secret.encode(), bytes.fromhex(salt), ITER).hex()
    except ValueError:
        return False
    return hmac.compare_digest(calc, dk)


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(tok: str) -> str:
    return hashlib.sha256(tok.encode()).hexdigest()


def new_code(n=6) -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(secrets.choice(alphabet) for _ in range(n))


def lock_duration(strikes: int) -> int:
    return min(3600, LOCK_SECONDS * (2 ** max(0, strikes - 1)))


def host_ok(host_header: str, allowed: set[str], port: int) -> bool:
    """Reject DNS-rebinding: Host must be an IP literal, localhost, *.local, or in the allow-list."""
    h = (host_header or "").strip().lower()
    if h.startswith("["):
        return True  # IPv6 literal
    name = h.rsplit(":", 1)[0] if ":" in h else h
    if not name:
        return False
    if name == "localhost" or name.endswith(".local") or name in allowed:
        return True
    if any(x.startswith(".") and name.endswith(x) for x in allowed):   # ".trycloudflare.com" allows every subdomain
        return True
    parts = name.split(".")
    return len(parts) == 4 and all(p.isdigit() and int(p) < 256 for p in parts)


def origin_ok(origin: str | None, host_header: str) -> bool:
    """For state-changing requests: Origin (if present) must equal Host."""
    if not origin:
        return True
    try:
        o = origin.split("://", 1)[1].rstrip("/").lower()
    except IndexError:
        return False
    return o == (host_header or "").lower()


class RateLimiter:
    """Tiny in-memory sliding-window limiter."""
    def __init__(self):
        self.hits: dict[str, list[float]] = {}

    def allow(self, key: str, limit: int, window: float) -> bool:
        now = time.time()
        q = [t for t in self.hits.get(key, []) if now - t < window]
        if len(q) >= limit:
            self.hits[key] = q
            return False
        q.append(now)
        self.hits[key] = q
        if len(self.hits) > 5000:
            self.hits = {k: v for k, v in self.hits.items() if v and now - v[-1] < window}
        return True

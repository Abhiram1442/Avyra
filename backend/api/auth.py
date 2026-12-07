"""Local API token: created once, stored outside the project, compared in constant time."""

import hmac
import os
import secrets
from pathlib import Path


def token_path() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(base) / "AVYRA" / "api_token.txt"


def load_or_create_token(path: Path | None = None) -> str:
    path = path or token_path()
    if path.exists():
        token = path.read_text(encoding="utf-8").strip()
        if token:
            return token
    path.parent.mkdir(parents=True, exist_ok=True)
    token = secrets.token_urlsafe(32)
    path.write_text(token, encoding="utf-8")
    return token


def tokens_match(supplied: str | None, expected: str) -> bool:
    if not supplied:
        return False
    return hmac.compare_digest(supplied.encode("utf-8"), expected.encode("utf-8"))
"""Path checks: canonicalize, enforce the workspace boundary, deny credentials."""

from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import Path

# Filename patterns that are denied even inside the workspace.
CREDENTIAL_PATTERNS = (
    ".env",
    ".env.*",
    "*.pem",
    "*.key",
    "id_rsa*",
    "id_ed25519*",
    "credentials*",
    "secrets*",
)


@dataclass(frozen=True)
class PathDecision:
    allowed: bool
    reason: str
    resolved: str


def check_path(raw_path: str, workspace: str) -> PathDecision:
    # Resolve first: this follows symlinks and removes '..' segments.
    resolved = Path(raw_path).resolve()
    root = Path(workspace).resolve()

    if not resolved.is_relative_to(root):
        return PathDecision(False, "Path is outside the approved workspace.", str(resolved))

    name = resolved.name.lower()
    for pattern in CREDENTIAL_PATTERNS:
        if fnmatch(name, pattern):
            return PathDecision(False, "Credential-like file; access denied.", str(resolved))

    return PathDecision(True, "Path is inside the approved workspace.", str(resolved))
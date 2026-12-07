"""Splits shell commands into an executable and arguments for policy matching.

Anything that could run more than one thing is flagged as compound.
Compound commands are never auto-allowed in V1.
"""

import re
import shlex
from dataclasses import dataclass

# Characters or sequences that can chain, redirect, or expand commands.
# '%' and '^' are included because cmd.exe expands and escapes with them.
_COMPOUND_PATTERN = re.compile(r"[;&|<>`%^\r\n]|\$\(")


@dataclass(frozen=True)
class ParsedCommand:
    raw: str
    executable: str | None
    args: tuple[str, ...]
    compound: bool
    parse_error: bool = False


def parse_command(raw: str) -> ParsedCommand:
    if _COMPOUND_PATTERN.search(raw):
        return ParsedCommand(raw=raw, executable=None, args=(), compound=True)

    try:
        tokens = shlex.split(raw, posix=False)
    except ValueError:
        # Unbalanced quotes and similar problems are treated as unparseable.
        return ParsedCommand(raw=raw, executable=None, args=(), compound=False, parse_error=True)

    tokens = [_strip_quotes(token) for token in tokens]
    if not tokens:
        return ParsedCommand(raw=raw, executable=None, args=(), compound=False, parse_error=True)

    return ParsedCommand(
        raw=raw,
        executable=tokens[0].lower(),
        args=tuple(tokens[1:]),
        compound=False,
    )


def _strip_quotes(token: str) -> str:
    if len(token) >= 2 and token[0] == token[-1] and token[0] in "\"'":
        return token[1:-1]
    return token
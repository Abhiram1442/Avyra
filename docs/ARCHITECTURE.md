# AVYRA V1 — Architecture (DRAFT, verify in M0)

## Purpose
AVYRA is a local approval and supervision layer for AI coding agents.
V1 integrates Claude Code only. Agents execute; AVYRA supervises; the user controls.

## Components
1. Claude Code hook script (`backend/agents/claude_code_hook.py`)
   - Invoked by Claude Code's PreToolUse hook. Reads JSON from stdin.
   - Forwards the normalized request to the local service over 127.0.0.1.
   - Prints a `permissionDecision` JSON object (allow / deny / ask) to stdout.
   - If the service is unreachable, times out, or errors: returns `ask`.
2. Local service (FastAPI, `backend/main.py`)
   - Binds to 127.0.0.1 only.
   - Endpoints under `/api/v1` (events, approvals, policies, activity, system, health).
   - WebSocket for live dashboard updates.
3. Normalizer (`backend/agents/`)
   - Converts Claude Code payloads into the common AVYRA event schema (Pydantic, versioned).
4. Policy engine (`backend/engine/`)
   - Deterministic rules: hard-deny → mandatory-ask → explicit allow → risk analysis → default ask.
   - Command parsing via tokenization (no substring matching).
   - Path canonicalization and workspace boundary checks.
5. Approval flow
   - allow / deny: returned to the hook immediately.
   - ask: request stored as pending; hook waits (bounded timeout) for a dashboard decision.
   - Timeout or expiry resolves to ask/deny per policy, never to allow.
6. Audit store (SQLite via SQLAlchemy, migrations via Alembic)
   - Requests, decisions, reasons, policy version, timestamps, correlation ID.
7. Dashboard (React + TypeScript + Tailwind, built to static files, served by the service)
8. Background runner
   - Starts the service at Windows login via Task Scheduler.
   - Status and pause commands exposed on the CLI and the dashboard.

## Decision flow
Claude Code → PreToolUse hook → avyra-hook → service
→ normalize → policy → risk → decision record
→ (allow | deny | ask→dashboard→decision)
→ hook returns decision JSON → Claude Code proceeds or stops.

## Failure behavior
| Failure | Result |
|---|---|
| Service not running | Hook returns ask |
| Hook timeout | Native prompt (ask) |
| Policy engine error | ask (fail closed) |
| Database write fails | Decision not returned as allow; ask |
| Emergency pause active | All non-deny requests become ask |

## Out of scope for V1
Codex, Kiro, Antigravity adapters; Android; remote relay; KYZO integration;
Tauri packaging; web extension.

## Reuse boundary (for later KYZO use)
`engine/`, the event schemas, and the audit interface must not import from
`api/` or `agents/`. This keeps a future `avyra-core` package extractable.

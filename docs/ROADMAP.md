# AVYRA V1 — Roadmap

## M0 — Discovery and technical validation (1–2 days)
- Record Windows, Python, Node, Git, Claude Code versions.
- Test PreToolUse hook end to end with a harmless command.
- Finalize INTEGRATION_MATRIX.md with verified behavior.
- Exit: four docs finalized; hook behavior verified.

## M1 — Core engine
- Repo structure, pyproject, linting, pytest.
- Pydantic event and decision schemas (versioned).
- Policy engine, command parser, path canonicalization.
- SQLite schema + Alembic migration; audit writer.
- Unit and security tests (see tests list below).
- Exit: test harness submits sample events and gets correct allow/ask/deny.

## M2 — Claude Code adapter
- Hook script; normalizer; `/api/v1/events` and decision endpoints.
- Test: allow, ask, deny, timeout, service down, malformed input.
- Exit: real Claude Code session where a safe command runs automatically
  and a risky command waits for approval.

## M3 — Dashboard
- Command Center, Approval Center, Activity timeline, basic Policy Studio
  (rule view/edit + "test this command" box), agent status.
- WebSocket live updates; token auth.
- Exit: dashboard reflects backend state and supports approve/reject.

## M4 — Background service and emergency pause
- Startup at login (Task Scheduler); status and stop commands.
- Emergency pause from dashboard and CLI.
- Recovery: pending requests survive restart and resolve safely.
- Exit: service survives reboot; pause blocks all automatic allows.

## M5 — Hardening and release
- Run full security test list.
- README, setup guide, security limitations, `.env.example`.
- Packaging: installer or zip with install script.
- Publish to GitHub.
- Exit: a new user can install and run AVYRA from the README.

## Required test list (M1–M5)
Explicit allow rules; hard-deny precedence; unknown action escalation;
workspace boundaries; path traversal and symlinks; command argument parsing;
secret redaction; expired approvals; duplicate requests; replay attacks;
unauthorized dashboard requests; adapter disconnects; policy engine failures;
service offline; audit record consistency.

# AVYRA V1 — Security Model (DRAFT, verify in M0)

## Trust boundaries
- Agent-provided content (commands, file paths, arguments, descriptions) is untrusted data.
  It is never treated as a policy instruction.
- The local user is trusted. The local service is the authority for decisions.
- Other local processes are not fully trusted: the dashboard and service API require a token.

## Controls
1. Network binding: service listens on 127.0.0.1 only.
2. Authentication: random token generated on first run, stored in Windows
   Credential Manager (`keyring`). Required on all API and WebSocket calls.
3. Origin checks: state-changing browser requests must come from the dashboard origin.
4. Input validation: all incoming payloads validated by Pydantic models; unknown fields rejected.
5. Command handling: tokenized parsing; executable allowlist; no shell-string execution by AVYRA.
6. Paths: canonicalized with resolved symlinks; must be inside an approved workspace;
   traversal attempts denied.
7. Secret handling: `.env`, key files, and credential paths denied by default.
   Environment variables and tokens redacted from logs and audit records.
8. Approval binding: each decision is bound to one immutable request ID with an expiry.
   Duplicate and replayed decisions are rejected.
9. Audit: append-only table; decisions record policy ID and version.
   Full file contents are not stored.
10. Fail-closed: any evaluation or storage failure yields ask, never allow.
11. Emergency pause: a system flag that converts all automatic allows to ask.
12. No silent escalation: an unsupported or monitor-only capability never becomes enforcement.

## Limits of V1 (state these in the README)
- Enforcement depends on Claude Code's hook behavior for the installed version.
- If a user runs Claude Code with permissions bypassed, hooks may not be consulted.
  AVYRA reports this as a capability limitation.
- Single user, single machine. No multi-user access control.
- Local attackers with the user's OS account can read the token. This is the same trust level as the user's own files.
- Policy rules are a starting point, not a guarantee against all dangerous commands.

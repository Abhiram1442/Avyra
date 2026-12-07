# AVYRA V1 — Integration Matrix (DRAFT, verify in M0)

| Agent | V1 status | Mechanism | Can allow | Can deny | Can ask | Verified version |
|---|---|---|---|---|---|---|
| Claude Code | In scope | PreToolUse command hook | Yes (documented) | Yes (documented) | Yes (documented) | TBD in M0 |
| Codex | Later | TBD | — | — | — | — |
| Kiro | Later | TBD | — | — | — | — |
| Antigravity | Later | TBD | — | — | — | — |

## Claude Code notes (from documentation review; confirm in M0)
- PreToolUse hook output field: `hookSpecificOutput.permissionDecision` with values `allow`, `deny`, `ask`.
- `allow` skips the interactive prompt, but enterprise deny rules still apply.
- Hook receives tool name and input on stdin.
- Some community reports describe additional values (`defer`, `updatedInput`) that
  are not in the published reference. Do not rely on them until tested on the installed version.
- Docs state that hooks run in terminal, IDE, and desktop sessions. Confirm which surfaces you use.

## M0 test checklist
- [ ] Hook fires for Bash, Edit, and Write tools
- [ ] `allow` skips prompt
- [ ] `deny` blocks and returns reason to Claude
- [ ] `ask` shows native prompt
- [ ] Hook timeout behavior measured and documented
- [ ] Non-zero exit / malformed output behavior documented
- [ ] Behavior recorded for the exact Claude Code version

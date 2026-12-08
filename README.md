# AVYRA

AVYRA is a local approval layer for AI coding agents. It runs on your Windows machine and checks each action an agent wants to take. Safe, read-only actions run automatically. Risky or unknown actions wait for your decision in a local dashboard. Prohibited actions are blocked. Every decision is recorded in a local audit log.

**Status:** V1 is in development. The policy engine, API, dashboard, and background service are tested. The Claude Code integration has been tested only with simulated events. See [Limits](#limits).

## What V1 includes

- A policy engine with three tiers: always denied, always asks, and allowed by narrow rules. Anything unmatched asks.
- Command analysis that flags chained, piped, and redirected shell commands. These are never auto-allowed.
- Path checks for the workspace boundary, symlinks, traversal, and credential files.
- A local service bound to 127.0.0.1, protected by a token.
- An SQLite audit log stored outside the project folder.
- A web dashboard with Command Center, Approvals, Activity, and Policy pages.
- A background service that starts at sign-in.
- A Claude Code PreToolUse hook script that waits for your decision and falls back to "ask" on any error.

V1 does not include Codex, Kiro, Antigravity, Android, remote approval, Tauri packaging, or browser or editor extensions.

## Requirements

- Windows 10 or 11
- Python 3.12 or newer (developed on 3.14)
- Node.js 20 or newer (developed on 26)
- Git

## Setup

Clone the repository and create the environment:

```powershell
git clone https://github.com/Abhiram1442/Avyra.git
cd Avyra
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create the database and run the tests:

```powershell
alembic upgrade head
pytest -q
```

Build the dashboard:

```powershell
cd dashboard
npm install
npm run build
cd ..
```

Install the background service. It starts at sign-in with no window:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install_service.ps1
```

Open http://127.0.0.1:8765 in your browser and paste your token. The token is in `%LOCALAPPDATA%\AVYRA\api_token.txt`.

To remove the service:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\uninstall_service.ps1
```

The install script expects the virtual environment at `.venv` inside the project folder. If you move the project, uninstall and reinstall the service from the new location.

## Where data lives

- Database: `%LOCALAPPDATA%\AVYRA\avyra.db`
- API token: `%LOCALAPPDATA%\AVYRA\api_token.txt`
- Service log: `%LOCALAPPDATA%\AVYRA\service.log`

These files live outside the project and are never committed. Don't share your token.

## Policy

Rules are in `config/default_policy.yaml`. Checks run in order: always-denied rules first, then always-asks rules, then narrow allow rules. If nothing matches, the request asks you. Restart the service after editing the file.

Every decision records the rule ID and the policy version, so you can see why it happened.

## Security model

The full description is in `docs/SECURITY_MODEL.md`. In short: the service listens on localhost only, every API call except the health check requires the token, any error produces "ask" instead of "allow," approvals expire after 60 seconds, and secrets are redacted before they're stored.

## Limits

Read these before relying on AVYRA.

- **The Claude Code integration is verified only with simulated events.** The hook's input and output format follows Claude Code's documentation. A live test against Claude Code has not been run, so treat the integration as unverified until it is.
- **Claude Code consults the hook only when it's registered** in `.claude/settings.json` and the session isn't running with permissions bypassed. In a bypassed session, AVYRA may never see the actions.
- **The policy is a starting point, not a guarantee.** Allow rules match a command prefix, so extra arguments after the matched prefix are also allowed.
- **Allow rules for `npm test`, `npm run build`, and `pytest` trust the project's own scripts.** A test script can run any command. Use AVYRA only on projects you trust.
- **Single user, single machine, Windows only.**
- **AVYRA protects against other programs and network access, not against your own Windows account.** Anything running as your user can read the token and database.

## Testing

`pytest -q` runs the unit and integration tests. `scripts/simulate_events.py` sends sample requests to a running service and checks each decision against the expected result.

## License

To be decided.
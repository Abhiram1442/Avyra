# AVYRA V1 — Repository Layout (DRAFT)

avyra/
├── backend/
│   ├── main.py
│   ├── api/
│   │   ├── routes/          # agents, events, approvals, policies, activity, system, health
│   │   ├── websocket/
│   │   └── middleware/      # auth token, origin checks
│   ├── agents/
│   │   ├── base.py
│   │   └── claude_code.py
│   ├── agents/claude_code_hook.py   # hook entry point
│   ├── engine/
│   │   ├── policy_engine.py
│   │   ├── risk_analyzer.py
│   │   ├── command_analyzer.py
│   │   └── decision_engine.py
│   ├── approvals/
│   │   ├── gateway.py
│   │   └── validator.py
│   ├── database/            # SQLAlchemy models, Alembic migrations
│   ├── security/            # token store, redaction, path utils
│   └── config/default_policy.yaml
├── dashboard/
│   └── src/                 # React + TypeScript + Tailwind
├── shared/
│   └── schemas/             # event and decision schemas (JSON Schema export)
├── tests/
│   ├── unit/
│   ├── integration/
│   └── security/
├── docs/                    # the four V1 docs
├── scripts/                 # install, startup task, status
├── .env.example
├── README.md
└── pyproject.toml

## Required files to create in M1
- pyproject.toml (Python 3.12+, dependencies pinned)
- .env.example (no secrets; documents configuration keys)
- .gitignore (state.db, token files, .env, node_modules, dist)
- config/default_policy.yaml (starting rules from the policy table)
- README.md (setup, limits, security notes)

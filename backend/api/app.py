"""AVYRA local API factory. Nothing here runs at import time except definitions."""

from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, status
from sqlalchemy.orm import Session

from backend.api.auth import load_or_create_token, tokens_match
from backend.database.models import ApprovalRequest, SystemSetting
from backend.database.session import default_db_path, init_db, make_engine, session_factory
from backend.engine.policy import load_policy
from backend.engine.policy_engine import ActionRequest, evaluate
from backend.schemas import DecisionOut, EventIn
from backend.security.redaction import redact

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_POLICY_PATH = PROJECT_ROOT / "config" / "default_policy.yaml"

ACTION_BY_TOOL = {
    "Bash": "shell",
    "Read": "file_read",
    "Write": "file_write",
    "Edit": "file_write",
    "MultiEdit": "file_write",
    "NotebookEdit": "file_write",
}


def create_app(db_path: Path | None = None, token: str | None = None,
               policy_path: Path | None = None) -> FastAPI:
    engine = make_engine(db_path or default_db_path())
    init_db(engine)
    make_session = session_factory(engine)
    expected_token = token or load_or_create_token()
    policy = load_policy(policy_path or DEFAULT_POLICY_PATH)

    app = FastAPI(title="AVYRA", version="0.1.0")

    def get_session():
        session = make_session()
        try:
            yield session
        finally:
            session.close()

    def require_token(x_avyra_token: str | None = Header(default=None)) -> None:
        if not tokens_match(x_avyra_token, expected_token):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                                detail="Missing or invalid token.")

    def is_paused(session: Session) -> bool:
        setting = session.get(SystemSetting, "paused")
        return setting is not None and setting.value == "true"

    @app.get("/api/v1/health")
    def health():
        return {"status": "ok"}

    @app.post("/api/v1/events", response_model=DecisionOut,
              dependencies=[Depends(require_token)])
    def receive_event(event: EventIn, session: Session = Depends(get_session)):
        if session.get(ApprovalRequest, event.request_id) is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                                detail="This request_id was already processed.")

        request = _to_action(event)
        try:
            decision = evaluate(request, policy, paused=is_paused(session))
        except Exception:
            decision = DecisionOut(decision="ask", reason="Evaluation failed; asking for review.",
                                   policy_id="default-ask", policy_version=policy.version,
                                   source="system")

        session.add(ApprovalRequest(
            id=event.request_id,
            event_id=event.event_id,
            agent=event.agent,
            session_id=event.session_id,
            tool_name=event.tool_name,
            workspace=event.workspace,
            summary=_summarize(request),
            decision=decision.decision,
            decision_reason=decision.reason,
            policy_id=decision.policy_id,
            policy_version=decision.policy_version,
            decision_source=decision.source,
            status={"allow": "auto_allowed", "deny": "auto_denied", "ask": "pending"}[decision.decision],
            created_at=datetime.now(timezone.utc).replace(tzinfo=None),
        ))
        session.commit()
        return decision

    return app


def _to_action(event: EventIn) -> ActionRequest:
    action = ACTION_BY_TOOL.get(event.tool_name, "unknown")
    tool_input = event.tool_input
    if action == "shell":
        return ActionRequest(action="shell", workspace=event.workspace,
                             command=str(tool_input.get("command", "")))
    if action.startswith("file_"):
        path = tool_input.get("file_path") or tool_input.get("path")
        return ActionRequest(action=action, workspace=event.workspace,
                             path=str(path) if path else None)
    # Unknown tools are never allowed. With no matching rule they fall to ask.
    return ActionRequest(action="unknown", workspace=event.workspace)


def _summarize(request: ActionRequest) -> str:
    text = request.command or request.path or request.action
    return redact(text)[:500]
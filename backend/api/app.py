"""AVYRA local API factory. Definitions only; nothing runs at import time."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.api.auth import load_or_create_token, tokens_match
from backend.database.models import ActivityLog, ApprovalDecision, ApprovalRequest, SystemSetting
from backend.database.session import default_db_path, init_db, make_engine, session_factory
from backend.engine.policy import load_policy
from backend.engine.policy_engine import ActionRequest, evaluate
from backend.schemas import DecisionOut, EventIn
from backend.security.redaction import redact

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_POLICY_PATH = PROJECT_ROOT / "config" / "default_policy.yaml"
# How long a request waits for your decision. Matches the hook's wait limit.
APPROVAL_WINDOW_SECONDS = 60

ACTION_BY_TOOL = {
    "Bash": "shell",
    "Read": "file_read",
    "Write": "file_write",
    "Edit": "file_write",
    "MultiEdit": "file_write",
    "NotebookEdit": "file_write",
}


class DecisionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    outcome: Literal["approved", "rejected"]


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def create_app(db_path: Path | None = None, token: str | None = None,
               policy_path: Path | None = None) -> FastAPI:
    engine = make_engine(db_path or default_db_path())
    init_db(engine)
    make_session = session_factory(engine)
    expected_token = token or load_or_create_token()
    policy = load_policy(policy_path or DEFAULT_POLICY_PATH)

    app = FastAPI(title="AVYRA", version="0.2.0")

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

    def set_paused(session: Session, value: bool) -> None:
        text = "true" if value else "false"
        setting = session.get(SystemSetting, "paused")
        if setting is None:
            session.add(SystemSetting(key="paused", value=text, updated_at=utcnow()))
        else:
            setting.value = text
            setting.updated_at = utcnow()
        log(session, "system", "Automation paused." if value else "Automation resumed.")
        session.commit()

    def log(session: Session, kind: str, message: str, request_id: str | None = None) -> None:
        session.add(ActivityLog(kind=kind, message=redact(message)[:500], request_id=request_id))

    def serialize(row: ApprovalRequest) -> dict:
        return {
            "id": row.id,
            "agent": row.agent,
            "session_id": row.session_id,
            "tool_name": row.tool_name,
            "workspace": row.workspace,
            "summary": row.summary,
            "decision": row.decision,
            "decision_reason": row.decision_reason,
            "policy_id": row.policy_id,
            "policy_version": row.policy_version,
            "status": row.status,
            "created_at": row.created_at.isoformat(),
            "resolved_at": row.resolved_at.isoformat() if row.resolved_at else None,
        }

    @app.get("/api/v1/health")
    def health():
        return {"status": "ok"}

    @app.post("/api/v1/events", response_model=DecisionOut, dependencies=[Depends(require_token)])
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
            created_at=utcnow(),
            expires_at=utcnow() + timedelta(seconds=APPROVAL_WINDOW_SECONDS) if decision.decision == "ask" else None,
        ))
        session.flush()  # the request row must exist before the log row references it
        log(session, "decision", f"{decision.decision}: {_summarize(request)} ({decision.policy_id})",
            event.request_id)
        session.commit()
        return decision

    @app.get("/api/v1/approvals", dependencies=[Depends(require_token)])
    def list_approvals(state: str | None = Query(default=None, alias="status"),
                       session: Session = Depends(get_session)):
        query = select(ApprovalRequest).order_by(ApprovalRequest.created_at.desc()).limit(100)
        if state is not None:
            query = query.where(ApprovalRequest.status == state)
        return [serialize(row) for row in session.scalars(query)]

    @app.get("/api/v1/approvals/{request_id}", dependencies=[Depends(require_token)])
    def get_approval(request_id: str, session: Session = Depends(get_session)):
        row = session.get(ApprovalRequest, request_id)
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found.")
        return serialize(row)

    @app.post("/api/v1/approvals/{request_id}/decision", dependencies=[Depends(require_token)])
    def decide_approval(request_id: str, body: DecisionIn, session: Session = Depends(get_session)):
        row = session.get(ApprovalRequest, request_id)
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found.")
        now = utcnow()
        if row.status == "pending" and row.expires_at is not None and now > row.expires_at:
            row.status = "expired"
            row.resolved_at = now
            log(session, "system", "Request expired before a decision was made.", request_id)
            session.commit()
        if row.status != "pending":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                                detail="This request has already been resolved.")
        session.add(ApprovalDecision(request_id=request_id, outcome=body.outcome,
                                     actor="user", created_at=now))
        row.status = body.outcome
        row.resolved_at = now
        log(session, "manual", f"You {body.outcome} this request: {row.summary}", request_id)
        session.commit()
        return serialize(row)

    @app.get("/api/v1/activity", dependencies=[Depends(require_token)])
    def list_activity(limit: int = Query(default=50, ge=1, le=200),
                      session: Session = Depends(get_session)):
        rows = session.scalars(select(ActivityLog).order_by(ActivityLog.id.desc()).limit(limit))
        return [
            {
                "id": row.id,
                "created_at": row.created_at.isoformat(),
                "kind": row.kind,
                "message": row.message,
                "request_id": row.request_id,
            }
            for row in rows
        ]

    @app.get("/api/v1/policy", dependencies=[Depends(require_token)])
    def get_policy():
        return {
            "version": policy.version,
            "rules": [
                {
                    "id": rule.id,
                    "tier": rule.tier,
                    "action": rule.action,
                    "match": rule.match,
                    "decision": rule.decision,
                    "reason": rule.reason,
                }
                for rule in policy.rules
            ],
        }

    @app.get("/api/v1/system/status", dependencies=[Depends(require_token)])
    def system_status(session: Session = Depends(get_session)):
        return {"paused": is_paused(session)}

    @app.post("/api/v1/system/pause", dependencies=[Depends(require_token)])
    def pause(session: Session = Depends(get_session)):
        set_paused(session, True)
        return {"paused": True}

    @app.post("/api/v1/system/resume", dependencies=[Depends(require_token)])
    def resume(session: Session = Depends(get_session)):
        set_paused(session, False)
        return {"paused": False}

    dist = PROJECT_ROOT / "dashboard" / "dist"
    if dist.exists():
        # Serve the built dashboard from the same address as the API.
        # API routes are registered above, so they take priority over this mount.
        from fastapi.staticfiles import StaticFiles
        app.mount("/", StaticFiles(directory=dist, html=True), name="dashboard")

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
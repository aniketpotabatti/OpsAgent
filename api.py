"""OpsAgent HTTP and AG-UI endpoints. Bind to loopback until identity is deployed."""
import json
import logging
import os
import secrets
import uuid
from typing import Any, Literal
from dotenv import load_dotenv
load_dotenv()

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from agent.models import Alert, IncidentPatch
from agent.ops_agent import run_ops_agent
from agent.service import Service
from agent.store import ConflictError

logger = logging.getLogger(__name__)
app = FastAPI(title="OpsAgent", version="0.2.0")

def service():
    # Deferred initialization permits isolated test stores and avoids import-time DB writes.
    if not hasattr(app.state, "service"):
        app.state.service = Service()
    return app.state.service

def authorize(authorization: str | None = Header(default=None)):
    token = os.getenv("OPSAGENT_API_TOKEN")
    if token and not secrets.compare_digest(authorization or "", f"Bearer {token}"):
        raise HTTPException(status_code=401, detail="Unauthorized")

class Command(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation: Literal["refresh", "ingest", "samples", "update", "chat"] = "refresh"
    revision: int | None = Field(default=None, ge=0)
    alerts: list[Alert] = Field(default_factory=list, max_length=100)
    incident_id: str | None = None
    patch: IncidentPatch = Field(default_factory=IncidentPatch)
    text: str = Field(default="", max_length=4000)

def execute(command):
    try:
        return service().execute(command)
    except ConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError:
        raise HTTPException(422, "Invalid command or alert data") from None

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/state", dependencies=[Depends(authorize)])
def state():
    return service().snapshot()

@app.get("/settings", dependencies=[Depends(authorize)])
def settings():
    provider = os.getenv("LLM_PROVIDER", "openai")
    key_names = {"openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY", "gemini": "GEMINI_API_KEY"}
    key = os.getenv(key_names.get(provider, ""), "")
    if provider == "gemini":
        key = key or os.getenv("GOOGLE_API_KEY", "")
    return {"provider": provider, "configured": bool(key), "storage": "sqlite",
            "mode": "llm-assisted" if key else "rules"}

@app.post("/commands", dependencies=[Depends(authorize)])
def commands(command: Command):
    return execute(command.model_dump(exclude_none=True))

@app.post("/analyze", dependencies=[Depends(authorize)])
def analyze(alert: Alert):
    return run_ops_agent(alert.model_dump(exclude_none=True))

class RunInput(BaseModel):
    thread_id: str = Field(alias="threadId")
    run_id: str = Field(alias="runId")
    forwarded_props: Command = Field(default_factory=Command, alias="forwardedProps")
    # Client snapshots are never authoritative for database mutations.
    state: dict[str, Any] = Field(default_factory=dict)
    messages: list[dict] = Field(default_factory=list, max_length=500)

@app.post("/agent", dependencies=[Depends(authorize)])
def agent_run(body: RunInput):
    def events():
        def event(kind, **data):
            return "data: " + json.dumps({"type": kind, **data}) + "\n\n"
        yield event("RUN_STARTED", threadId=body.thread_id, runId=body.run_id)
        try:
            snapshot = execute(body.forwarded_props.model_dump(exclude_none=True))
            yield event("STATE_SNAPSHOT", snapshot=snapshot)
            if body.forwarded_props.operation != "refresh":
                message_id = str(uuid.uuid4())
                yield event("TEXT_MESSAGE_START", messageId=message_id, role="assistant")
                yield event("TEXT_MESSAGE_CONTENT", messageId=message_id, delta=snapshot["agent_message"])
                yield event("TEXT_MESSAGE_END", messageId=message_id)
            yield event("RUN_FINISHED", threadId=body.thread_id, runId=body.run_id)
        except HTTPException as exc:
            yield event("STATE_SNAPSHOT", snapshot=service().snapshot())
            yield event("RUN_ERROR", message=str(exc.detail), code=str(exc.status_code))
        except Exception:
            logger.exception("Agent run failed")
            yield event("RUN_ERROR", message="Agent run failed. Check backend logs.", code="INTERNAL_ERROR")
    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

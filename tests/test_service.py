import pytest
from fastapi.testclient import TestClient
from agent.models import Alert
from agent.ops_agent import run_ops_agent, run_batch
from agent.service import Service
from agent.store import Store, ConflictError
from tools.runbook_matching import match_runbooks
from tools.triage_classification import triage_alert
from api import app

@pytest.fixture
def service(tmp_path):
    return Service(Store(tmp_path / "board.db"))

def ingest(service, **overrides):
    alert = {"id": "cpu-1", "title": "High CPU", "description": "Kubernetes node CPU exceeds 95%", "severity": "critical", **overrides}
    return service.execute({"operation": "ingest", "revision": service.snapshot()["revision"], "alerts": [alert]})

def test_alert_validation_and_label_precedence():
    with pytest.raises(ValueError):
        Alert(title="", description="bad")
    assert triage_alert({"title": "CPU", "labels": {"severity": "high"}})["triage"]["severity"] == "high"
    assert triage_alert({"title": "Database pool exhausted", "source": "prometheus"})["triage"]["category"] == "database"

def test_unknown_alert_does_not_match_by_severity_only():
    assert match_runbooks({"title": "Unrecognized issue", "triage": {"severity": "high", "category": "unknown"}}) == []
    result = run_ops_agent({"title": "Unrecognized issue", "description": "Unrecognized issue"})
    assert result["selected_runbook"] is None
    assert "unverified" in result["summary"]["summary"]

def test_batch_handles_all_alerts_and_isolates_failure():
    results = run_batch([
        {"title": "Breach", "description": "Security breach", "severity": "critical"},
        {"title": "CPU", "description": "High CPU", "severity": "high"},
        {"title": "", "description": "invalid"},
    ])
    assert len(results) == 3
    assert results[0]["triage"]["needs_escalation"]
    assert results[0]["escalation"] == {"required": True, "reason": "Critical severity", "notified": False}
    assert results[1]["actions"]
    assert "error" in results[2] and "incident_id" not in results[2]

def test_redelivery_preserves_status_and_persists(service):
    board = ingest(service)
    incident_id = board["incidents"][0]["id"]
    service.execute({"operation": "update", "revision": board["revision"], "incident_id": incident_id, "patch": {"status": "resolved", "note": "Checked metrics"}})
    board = ingest(service, description="Updated description for same source event")
    assert len(board["incidents"]) == 1
    assert board["incidents"][0]["status"] == "resolved"
    assert Service(Store(service.store.path)).snapshot() == board

def test_steps_are_per_incident_and_chat_changes_state(service):
    board = ingest(service, severity="low")
    first = board["incidents"][0]["id"]
    board = ingest(service, id="cpu-2")
    board = service.execute({"operation": "update", "revision": board["revision"], "incident_id": first, "patch": {"step": 0, "completed": True}})
    assert board["incidents"][0]["completed_steps"] == [0]
    assert board["incidents"][1]["completed_steps"] == []
    board = service.execute({"operation": "chat", "revision": board["revision"], "text": "resolve low severity"})
    assert board["incidents"][0]["status"] == "resolved"
    assert board["incidents"][1]["status"] == "open"
    assert board["agent_message"] == "Resolved 1 low-severity incidents."

def test_invalid_step_rolls_back(service):
    before = ingest(service)
    with pytest.raises(ValueError):
        service.execute({"operation": "update", "revision": before["revision"], "incident_id": before["incidents"][0]["id"], "patch": {"step": 999, "completed": True}})
    assert service.snapshot() == before

def test_stale_writes_are_rejected(service):
    board = ingest(service)
    with pytest.raises(ConflictError):
        service.execute({"operation": "chat", "revision": board["revision"] - 1, "text": "acknowledge all"})

def test_sqlite_cas_across_connections(service):
    a, b = Store(service.store.path), Store(service.store.path)
    old = a.read()
    a.save(old, 0)
    with pytest.raises(ConflictError):
        b.save(old, 0)

def test_api_auth_validation_and_agui(service, monkeypatch):
    app.state.service = service
    monkeypatch.setenv("OPSAGENT_API_TOKEN", "test-token")
    with TestClient(app) as client:
        assert client.get("/state").status_code == 401
        headers = {"Authorization": "Bearer test-token"}
        assert client.post("/analyze", headers=headers, json={"title": ""}).status_code == 422
        payload = {"threadId": "test", "runId": "run-1", "forwardedProps": {"operation": "samples", "revision": 0}, "state": {"incidents": [{"id": "forged"}]}, "messages": []}
        response = client.post("/agent", headers=headers, json=payload)
        assert response.status_code == 200
        assert '"type": "RUN_FINISHED"' in response.text
        assert '"type": "STATE_SNAPSHOT"' in response.text
        board = client.get("/state", headers=headers).json()
        assert len(board["incidents"]) == 5
        assert not any(i["id"] == "forged" for i in board["incidents"])
        # Replay cannot duplicate changes; current snapshot accompanies conflict.
        replay = client.post("/agent", headers=headers, json=payload)
        assert '"code": "409"' in replay.text
        assert client.get("/state", headers=headers).json() == board
    del app.state.service

def test_valid_structured_llm_result_is_used(monkeypatch):
    from agent.models import LLMClassification, LLMSummary
    class Model:
        def with_structured_output(self, schema):
            self.schema = schema
            return self
        def invoke(self, messages):
            if self.schema is LLMClassification:
                return LLMClassification(severity="low", category="infrastructure", summary="CPU load needs investigation")
            return LLMSummary(summary="Observed CPU load; investigation pending.")
    monkeypatch.setattr("agent.ops_agent.get_llm", lambda: Model())
    result = run_ops_agent({"title": "High CPU", "description": "High CPU", "severity": "critical"})
    assert result["triage"]["severity"] == "critical"
    assert result["triage"]["mode"] == "llm"
    assert result["summary"]["summary"] == "Observed CPU load; investigation pending."

def test_provider_failure_is_safe_and_falls_back(monkeypatch):
    class BrokenModel:
        def with_structured_output(self, schema):
            return self
        def invoke(self, messages):
            raise ValueError("malformed response containing secret-test-key")
    monkeypatch.setattr("agent.ops_agent.get_llm", lambda: BrokenModel())
    result = run_ops_agent({"title": "High CPU", "description": "High CPU", "severity": "high"})
    assert result["triage"]["mode"] == "rules"
    assert result["summary"]["mode"] == "rules"
    assert result["selected_runbook"]["runbook_id"] == "rb-001"
    assert "secret-test-key" not in str(result)

def test_chat_never_claims_notification_and_unknown_target_rolls_back(service):
    board = ingest(service)
    incident_id = board["incidents"][0]["id"]
    board = service.execute({"operation": "chat", "revision": board["revision"], "text": "escalate selected", "incident_id": incident_id})
    assert "no external notification sent" in board["agent_message"]
    with pytest.raises(LookupError):
        service.execute({"operation": "update", "revision": board["revision"], "incident_id": "missing", "patch": {"status": "resolved"}})
    assert service.snapshot() == board

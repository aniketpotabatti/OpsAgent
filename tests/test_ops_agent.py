from agent.ops_agent import selection_node, action_node

def test_selection_node_picks_highest_score(monkeypatch):
    monkeypatch.setattr("agent.ops_agent.get_runbook_by_id", lambda ident: {"runbook_id": ident})
    result = selection_node({"runbooks": [
        {"runbook_id": "low", "relevance_score": 0.2},
        {"runbook_id": "high", "relevance_score": 0.9},
    ]})
    assert result["selected_runbook"]["runbook_id"] == "high"
    assert result["error"] is None

def test_selection_node_no_runbooks():
    result = selection_node({"runbooks": []})
    assert result["selected_runbook"] is None
    assert result["error"] == "No runbooks found"

def test_action_node_generates_pending_actions_with_stable_id():
    state = {"alert": {"id": "event-1", "source": "test"}, "selected_runbook": {
        "runbook_id": "rb-001", "steps": [
            {"step": 1, "action": "Inspect", "command": "read-only-command"},
            {"step": 2, "action": "Ask owner", "command": ""},
        ]}}
    result = action_node(state)
    assert len(result["actions"]) == 2
    assert all(action["status"] == "pending" for action in result["actions"])
    assert result["incident_id"] == action_node(state)["incident_id"]

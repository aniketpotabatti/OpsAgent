"""Legacy updater adapter. Incident persistence is owned by agent.service."""
from tools.incident_updater import update_incident as persist_update

def update_incident(incident_id, updates):
    patch = dict(updates)
    if "notes" in patch:
        patch["note"] = patch.pop("notes")
    if patch.get("status") == "escalated":
        patch.pop("status")
        patch["escalate"] = True
    elif patch.get("status") == "triaged":
        patch["status"] = "acknowledged"
    return persist_update({"id": incident_id, **patch})

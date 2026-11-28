"""Compatibility adapter; matches only runbooks present in the catalog."""
from tools.runbook_matching import match_runbooks

def match_runbook(incident_data):
    matches = match_runbooks({**incident_data, "triage": incident_data})
    best = matches[0] if matches else {}
    return {"incident_id": incident_data.get("id"), "runbook_id": best.get("runbook_id"),
            "runbook": best or None, "status": "matched" if best else "unmatched"}

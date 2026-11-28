"""Compatibility adapter for the canonical classifier."""
from agent.ops_agent import ingest_node, triage_node

def classify_incident(incident_data):
    alert = {**incident_data, "title": incident_data.get("title") or "Incoming alert"}
    result = triage_node(ingest_node({"alert": alert}))
    return {**result["triage"], "incident_id": incident_data.get("id", "unknown")}

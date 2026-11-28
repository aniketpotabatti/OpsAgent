"""Compatibility summary from recorded incident state."""
def summarize_incident(incident_data):
    return {"incident_id": incident_data.get("id"), "summary": incident_data.get("summary") or
            f"{incident_data.get('title', 'Incident')}: {incident_data.get('status', 'open')}. Cause unverified."}

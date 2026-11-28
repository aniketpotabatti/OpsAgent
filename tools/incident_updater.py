"""Compatibility facade over the persistent application service."""
def update_incident(incident_data):
    from agent.service import Service
    service = Service()
    board = service.snapshot()
    patch = {key: incident_data[key] for key in ("status", "note", "step", "completed", "escalate") if key in incident_data}
    return service.execute({"operation": "update", "revision": board["revision"], "incident_id": incident_data["id"], "patch": patch})

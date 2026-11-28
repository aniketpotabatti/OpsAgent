"""Application commands. Both REST and CopilotKit execute the same operations."""
import re
import threading
from agent.models import Alert, IncidentPatch, now
from agent.ops_agent import run_batch, enrich
from agent.models import LLMSummary
from agent.store import Store, ConflictError

SAMPLES = [
    {"id": "sample-cpu", "title": "High CPU on api node", "description": "Kubernetes CPU usage above 94% for 15 minutes", "source": "sample", "severity": "critical"},
    {"id": "sample-db", "title": "Database connection pool exhausted", "description": "PostgreSQL connection pool exhausted; requests time out", "source": "sample", "severity": "high"},
    {"id": "sample-oom", "title": "Pod OOM kills", "description": "Kubernetes container memory limit exceeded, OOM killed", "source": "sample", "severity": "high"},
    {"id": "sample-errors", "title": "Application 5xx error rate", "description": "HTTP application 5xx errors increased after deployment", "source": "sample", "severity": "medium"},
    {"id": "sample-cert", "title": "TLS certificate expiring", "description": "TLS certificate expires in 3 days", "source": "sample", "severity": "low"},
]

class Service:
    def __init__(self, store=None):
        self.store = store or Store()
        self.lock = threading.RLock()

    def snapshot(self):
        return self.store.read()

    def execute(self, command):
        # Serializes commands in this process; SQLite CAS protects against other processes.
        with self.lock:
            board = self.store.read()
            op = command.get("operation", "refresh")
            if op == "refresh":
                return board
            if command.get("revision") != board["revision"]:
                raise ConflictError("Board changed. Refresh and retry.")
            expected = board["revision"]
            if op in {"ingest", "samples"}:
                raw = SAMPLES if op == "samples" else command.get("alerts", [])
                if not isinstance(raw, list) or not 1 <= len(raw) <= 100:
                    raise ValueError("Provide between 1 and 100 alerts")
                alerts = [Alert.model_validate(item).model_dump(exclude_none=True) for item in raw]
                results = run_batch(alerts)
                added, failures = 0, 0
                existing = {i["id"] for i in board["incidents"]}
                for result in results:
                    if not result.get("incident_id"):
                        failures += 1
                        continue
                    if result["incident_id"] in existing:
                        continue
                    alert, triage = result["alert"], result["triage"]
                    rb = result.get("selected_runbook")
                    stamp = now()
                    incident = {
                        "id": result["incident_id"], "title": alert["title"], "description": alert["description"],
                        "source": alert["source"], "severity": triage["severity"], "category": triage["category"],
                        "status": "open", "timestamp": alert.get("timestamp") or stamp, "created_at": stamp, "updated_at": stamp,
                        "alert_payload": alert,
                        "runbook_id": rb["runbook_id"] if rb else None, "completed_steps": [], "notes": [],
                        "escalated": triage["needs_escalation"], "triage_summary": triage["summary"],
                        "summary": result["summary"]["summary"], "mode": triage["mode"],
                        "warnings": result.get("warnings", []),
                        "timeline": [{"timestamp": stamp, "event": "triaged", "details": triage["summary"]}],
                    }
                    board["incidents"].append(incident)
                    existing.add(incident["id"])
                    added += 1
                    board["thoughts"].append(f"{incident['id']}: {incident['severity']} / {incident['category']}; {incident['mode']} triage.")
                    if incident["escalated"]:
                        board["thoughts"].append(f"{incident['id']}: flagged for escalation; no external notification sent.")
                board["agent_message"] = f"Added {added} incidents; {failures} failed; {len(results) - added - failures} duplicates skipped."
            elif op == "update":
                self.update(board, command.get("incident_id"), IncidentPatch.model_validate(command.get("patch", {})))
                board["agent_message"] = "Incident updated."
            elif op == "chat":
                board["agent_message"] = self.chat(board, command.get("text", ""), command.get("incident_id"))
            else:
                raise ValueError("Unknown operation")
            board["thoughts"] = board["thoughts"][-200:]
            return self.store.save(board, expected)

    def update(self, board, incident_id, patch):
        incident = next((i for i in board["incidents"] if i["id"] == incident_id), None)
        if incident is None:
            raise LookupError("Incident not found")
        if patch.step is not None:
            rb = board["runbooks"].get(incident["runbook_id"])
            if not rb or patch.step >= len(rb["steps"]) or patch.completed is None:
                raise ValueError("Provide a valid runbook step and completion value")
            done = set(incident["completed_steps"])
            done.add(patch.step) if patch.completed else done.discard(patch.step)
            incident["completed_steps"] = sorted(done)
        if patch.status:
            incident["status"] = patch.status
        if patch.note:
            incident["notes"].append({"timestamp": now(), "text": patch.note})
        if patch.escalate:
            incident["escalated"] = True
        incident["updated_at"] = now()
        details = patch.model_dump(exclude_none=True, exclude_defaults=True)
        incident["timeline"].append({"timestamp": now(), "event": "engineer_update", "details": details})
        incident["summary"] = (f"{incident['title']}: {incident['severity']} severity; status {incident['status']}. "
                               f"{len(incident['completed_steps'])} runbook steps marked complete by engineer; "
                               f"{len(incident['notes'])} notes. Cause remains unverified.")
        board["thoughts"].append(f"{incident_id}: recorded engineer update.")

    def chat(self, board, text, active_id):
        if not isinstance(text, str) or not 1 <= len(text.strip()) <= 4000:
            raise ValueError("Message must contain 1 to 4000 characters")
        lower = text.strip().lower()
        if lower in {"summarize", "summary", "status"}:
            incidents = board["incidents"]
            return (f"{len(incidents)} incidents: {sum(i['status'] == 'open' for i in incidents)} open, "
                    f"{sum(i['status'] == 'resolved' for i in incidents)} resolved, "
                    f"{sum(i['severity'] == 'critical' and i['status'] != 'resolved' for i in incidents)} active critical.")
        if lower in {"resolve low severity", "resolve all low", "resolve all low-severity incidents", "resolve all low severity", "resolve all low-severity incidents, they're noise"}:
            targets = [i for i in board["incidents"] if i["severity"] == "low" and i["status"] != "resolved"]
            for incident in targets:
                self.update(board, incident["id"], IncidentPatch(status="resolved"))
            return f"Resolved {len(targets)} low-severity incidents."
        if lower == "acknowledge all":
            targets = [i for i in board["incidents"] if i["status"] == "open"]
            for incident in targets:
                self.update(board, incident["id"], IncidentPatch(status="acknowledged"))
            return f"Acknowledged {len(targets)} open incidents."
        match = re.fullmatch(r"(acknowledge|resolve|escalate)\s+(INC-[a-f0-9]+|selected)", text.strip(), re.I)
        if match:
            verb, target = match.groups()
            incident_id = active_id if target.lower() == "selected" else target.upper()
            patch = IncidentPatch(escalate=True) if verb.lower() == "escalate" else IncidentPatch(status="resolved" if verb.lower() == "resolve" else "acknowledged")
            self.update(board, incident_id, patch)
            return f"Updated {incident_id}." + (" Flagged for escalation; no external notification sent." if patch.escalate else "")
        if lower in {"summarize selected", "summary selected"}:
            incident = next((i for i in board["incidents"] if i["id"] == active_id), None)
            return incident["summary"] if incident else "Select an incident first."
        if lower not in {"help", "commands"}:
            selected = next((i for i in board["incidents"] if i["id"] == active_id), None)
            response = enrich({}, LLMSummary, "Answer the engineer's question using the supplied recorded incident state. "
                              "You have no tools and cannot perform mutations or notify anyone. "
                              "For requested changes, explain the supported explicit commands: resolve/acknowledge/escalate selected or an incident ID.",
                              {"question": text, "active_incident_id": active_id,
                               "incidents": board["incidents"][-50:],
                               "selected_incident": selected,
                               "selected_runbook": board["runbooks"].get(selected["runbook_id"]) if selected else None})
            if response:
                return response.summary
        return ("Supported commands: summarize; summarize selected; resolve low severity; acknowledge all; "
                "acknowledge/resolve/escalate selected (or an incident ID). Chat mutations use explicit commands.")


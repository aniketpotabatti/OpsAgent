"""Deterministic matching against the versioned runbook catalog."""
from dataclasses import dataclass, asdict
from pathlib import Path
import json
import re

@dataclass
class Runbook:
    id: str
    title: str
    category: str
    severity: str
    tags: list[str]
    description: str
    steps: list[dict]
    prerequisites: list[str]
    estimated_duration_minutes: int
    last_updated: str

CATALOG = Path(__file__).resolve().parents[1] / "agent" / "data" / "runbooks.json"
RUNBOOKS = [Runbook(**item) for item in json.loads(CATALOG.read_text(encoding="utf-8"))]

def extract_tags(text):
    tags = {tag for rb in RUNBOOKS for tag in rb.tags}
    return [tag for tag in tags if re.search(r"(?<!\w)" + re.escape(tag) + r"(?!\w)", text.lower())]

def calculate_relevance_score(runbook, alert_category, alert_severity, alert_tags, alert_text):
    overlap = set(runbook.tags) & set(alert_tags)
    if not overlap:
        return 0.0
    score = 0.5 * len(overlap) / len(runbook.tags)
    score += 0.3 if runbook.category == alert_category else 0
    score += 0.1 if runbook.severity == alert_severity else 0
    score += min(0.1, 0.03 * len(overlap))
    return round(score, 3)

def match_runbooks(alert, max_results=3):
    triage = alert.get("triage", {})
    text = f"{alert.get('title', '')} {alert.get('description', '')}".lower()
    tags = extract_tags(text)
    matches = []
    for rb in RUNBOOKS:
        score = calculate_relevance_score(rb, triage.get("category", ""), triage.get("severity", ""), tags, text)
        if score > 0:
            item = asdict(rb)
            item["runbook_id"] = item.pop("id")
            matches.append({**item, "relevance_score": score})
    return sorted(matches, key=lambda item: item["relevance_score"], reverse=True)[:max_results]

def get_runbook_by_id(runbook_id):
    for rb in RUNBOOKS:
        if rb.id == runbook_id:
            item = asdict(rb)
            item["runbook_id"] = item.pop("id")
            return item
    return None

def add_runbook(runbook_data):
    rb = Runbook(**runbook_data)
    if any(existing.id == rb.id for existing in RUNBOOKS):
        raise ValueError("Duplicate runbook ID")
    RUNBOOKS.append(rb)
    return rb

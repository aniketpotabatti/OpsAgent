import json
from pathlib import Path
from tools.runbook_matching import RUNBOOKS, match_runbooks
from tools.triage_classification import triage_alert
from agent.models import Alert

def test_catalog_and_labeled_alert_regressions():
    assert len(RUNBOOKS) >= 15
    assert len({rb.id for rb in RUNBOOKS}) == len(RUNBOOKS)
    assert all(len(rb.steps) >= 4 for rb in RUNBOOKS)
    corpus = json.loads(Path("agent/data/alerts.json").read_text(encoding="utf-8-sig"))
    assert len(corpus) >= 20
    for case in corpus:
        alert = Alert.model_validate(case["alert"]).model_dump(exclude_none=True)
        matches = match_runbooks(triage_alert(alert))
        assert matches and matches[0]["runbook_id"] == case["expected_runbook"], case["alert"]["title"]

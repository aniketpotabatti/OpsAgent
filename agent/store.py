"""SQLite board snapshots with compare-and-swap writes; suitable for one local team."""
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from tools.runbook_matching import RUNBOOKS

class ConflictError(Exception):
    pass

def empty_board():
    return {"revision": 0, "incidents": [], "runbooks": {
        rb.id: {"title": rb.title, "steps": [s["action"] + ("\n" + s["command"] if s.get("command") else "") for s in rb.steps]}
        for rb in RUNBOOKS}, "thoughts": [], "agent_message": "Ready. Submit an alert or load sample alerts."}

class Store:
    def __init__(self, path=None):
        self.path = str(path or os.getenv("OPSAGENT_DB", ".runtime/opsagent.sqlite3"))
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS board (id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL, payload TEXT NOT NULL)")
            db.execute("INSERT OR IGNORE INTO board VALUES (1, 0, ?)", (json.dumps(empty_board()),))

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        try:
            with db:
                yield db
        finally:
            db.close()

    def read(self):
        with self.connect() as db:
            return json.loads(db.execute("SELECT payload FROM board WHERE id=1").fetchone()[0])

    def save(self, board, expected):
        board = {**board, "revision": expected + 1}
        with self.connect() as db:
            changed = db.execute("UPDATE board SET revision=?, payload=? WHERE id=1 AND revision=?",
                                 (board["revision"], json.dumps(board), expected)).rowcount
            if not changed:
                raise ConflictError("Board changed in another session. Refresh and retry.")
        return board


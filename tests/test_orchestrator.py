import json
from pathlib import Path
import pipeline.orchestrator as orch


def _mk_queue(tmp_path):
    q = [{"orid": "FAKE0001", "title": "T", "arxiv_id": "1", "score": 10,
          "feasibility": "cpu", "claims": [{"id": 1, "text": "t", "anchor": "s"}], "code_url": None}]
    (tmp_path / "queue.json").write_text(json.dumps(q))
    return tmp_path / "queue.json"


def test_happy_path_reaches_publish(tmp_path, monkeypatch):
    outputs = {
        "ingest": {"status": "ok", "claims": [{"feasibility": "cpu-full"}]},
        "plan": {"status": "ok"},
        "reproduce": {"status": "ok"},
        "logbook": {"status": "ok"},
        "audit": {"status": "ok", "decision": "publish", "predicted_points": 2},
    }
    monkeypatch.setattr(orch, "run_phase", lambda phase, *a, **k: outputs[phase])
    monkeypatch.setattr(orch, "build_and_publish", lambda ws, username, dry_run=False: "https://hf.co/spaces/u/repro-t")
    orch.main(["--queue", str(_mk_queue(tmp_path)), "--root", str(tmp_path),
               "--max-papers", "1", "--dry-run-select"])
    state = json.loads((tmp_path / "workspace/FAKE0001/state.json").read_text())
    assert state["phase"] == "done"


def test_failed_ingest_skips_paper(tmp_path, monkeypatch):
    monkeypatch.setattr(orch, "run_phase",
                        lambda phase, *a, **k: {"status": "failed", "reason": "no paper"})
    orch.main(["--queue", str(_mk_queue(tmp_path)), "--root", str(tmp_path),
               "--max-papers", "1", "--dry-run-select"])
    state = json.loads((tmp_path / "workspace/FAKE0001/state.json").read_text())
    assert state["phase"] == "skipped" and "no paper" in state["reason"]


def test_daily_publish_cap(tmp_path, monkeypatch):
    fs = {"published_today": {}, "spend_usd": 0, "published_orids": []}
    import datetime
    today = datetime.date.today().isoformat()
    fs["published_today"][today] = 15
    (tmp_path / "factory_state.json").write_text(json.dumps(fs))
    assert orch.can_publish_today(tmp_path) is False

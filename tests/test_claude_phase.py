import json
import sys
from pathlib import Path
from pipeline.claude_phase import run_phase

GOOD = {"status": "failed", "reason": "stub"}


def make_stub(tmp_path, payload, outfile="paper_brief.json"):
    stub = tmp_path / "stub.py"
    stub.write_text(f"import json,pathlib;pathlib.Path({outfile!r}).write_text(json.dumps({payload!r}))")
    return [sys.executable, str(stub)]


def test_run_phase_happy(tmp_path):
    res = run_phase("ingest", tmp_path, "m", 60, claude_cmd=make_stub(tmp_path, GOOD))
    assert res["status"] == "failed" and res["reason"] == "stub"


def test_run_phase_missing_output_fails(tmp_path):
    res = run_phase("ingest", tmp_path, "m", 60, claude_cmd=[sys.executable, "-c", "pass"])
    assert res["status"] == "failed" and "output" in res["reason"]

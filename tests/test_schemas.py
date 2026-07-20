from pipeline.schemas import validate_phase_output


def test_valid_ingest_passes():
    ok = {
        "status": "ok",
        "orid": "X",
        "title": "T",
        "arxiv_id": "1",
        "paper_source": "arxiv-html",
        "code": {"url": None, "cloned": False, "entry_points": [], "language": "python"},
        "claims": [{"id": 1, "text": "t", "paper_evidence": {}, "feasibility": "cpu-full",
                    "toy_reduction": None, "blocker": None, "notes": ""}]
    }
    assert validate_phase_output("ingest", ok) == []


def test_missing_field_and_bad_enum_reported():
    bad = {"status": "ok", "claims": [{"id": 1, "feasibility": "impossible"}]}
    probs = validate_phase_output("ingest", bad)
    assert any("orid" in p for p in probs) and any("feasibility" in p for p in probs)


def test_failed_status_needs_only_reason():
    assert validate_phase_output("ingest", {"status": "failed", "reason": "all blocked"}) == []


def test_plan_valid():
    ok = {"status": "ok", "claims": [{"id": 1, "approach": "official-code", "scripts": ["run.py"],
                                       "success_criterion": {"metric": "acc", "paper_value": 95}}]}
    assert validate_phase_output("plan", ok) == []


def test_reproduce_valid():
    ok = {"status": "ok", "claims": [{"id": 1, "outcome": "verified", "runs": [
        {"exit_code": 0, "metrics": {"acc": 95}}]}]}
    assert validate_phase_output("reproduce", ok) == []


def test_logbook_valid():
    ok = {"status": "ok", "title": "Test", "executive_summary": "Summary",
          "claims": [{"id": 1, "page_title": "Claim 1", "sections": {
              "claim": "C", "setup": "S", "results": "R", "verdict": "V"}}],
          "conclusion": {"para_contribution": "", "para_method": "",
                         "para_findings": "", "rerun_instructions": ""}}
    assert validate_phase_output("logbook", ok) == []


def test_audit_valid():
    ok = {"status": "ok", "decision": "publish", "per_claim": [
        {"id": 1, "predicted_verdict": "verified", "points": 2}]}
    assert validate_phase_output("audit", ok) == []


def test_audit_invalid_decision():
    bad = {"status": "ok", "decision": "invalid", "per_claim": []}
    assert len(validate_phase_output("audit", bad)) > 0

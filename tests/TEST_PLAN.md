# Test Plan: Staged Live-Test Gates T0–T4

This file defines the complete live-test strategy for the ICML 2026 Paper Factory. Each stage must pass before proceeding to the next. Tests are executed in order; failures trigger fix-and-repeat before advancing.

---

## Stage T0 — Environment Smoke Tests

Run immediately after setup on the Lightning AI Studio. Each test is a single command; expected result must be observed before proceeding.

### T0.1 Python venv and requirements installation

**ID:** T0.1  
**Purpose:** Verify Python 3.11+ environment and all package dependencies install correctly.  
**Commands:**
```bash
python --version  # expect 3.11 or later
python -m venv .venv
source .venv/bin/activate  # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip freeze | grep trackio  # check specific version
```

**Expected result:**
- `pip install` completes without errors.
- `pip freeze` lists `trackio>=0.31.5`, `huggingface_hub>=0.30`, `requests>=2.31`, `modal>=1.0`, `pytest>=8.0`.

**On failure:**
- Check that Python 3.11+ is installed (run `python --version`).
- If a package fails: `pip install --upgrade <package>` and retry individually.
- If requirements.txt is corrupted: regenerate it from the implementation plan Task 1.

---

### T0.2 Claude API key validation

**ID:** T0.2  
**Purpose:** Verify the `ANTHROPIC_API_KEY` is set and Claude API is accessible.  
**Commands:**
```bash
export ANTHROPIC_API_KEY="<your-key>"  # or set via Lightning env-secrets
claude -p "Reply with OK" --model claude-haiku-4-5-20251001
```

**Expected result:**
- Command returns exit code 0 with output containing `"OK"` (exact wording).

**On failure:**
- Check that `ANTHROPIC_API_KEY` is set: `echo $ANTHROPIC_API_KEY` (should not be empty).
- Verify the API key is valid at https://console.anthropic.com/account/keys.
- Test with a simpler prompt: `claude -p "Hello"`

---

### T0.3 Trackio library verification

**ID:** T0.3  
**Purpose:** Verify trackio is installed and the schema version is accessible.  
**Commands:**
```bash
python -c "from trackio import logbook as lb; print(lb.SCHEMA_VERSION)"
```

**Expected result:**
- Prints a version number (e.g., `1.2` or `0.31.5`).
- No import errors.

**On failure:**
- Reinstall trackio: `pip install --upgrade trackio`
- Check that venv is activated: `which python` should show `.venv` in the path.

---

### T0.4 Hugging Face token and authentication

**ID:** T0.4  
**Purpose:** Verify `HF_TOKEN` is set and has write access.  
**Commands:**
```bash
export HF_TOKEN="<your-write-scoped-token>"  # set via Lightning env-secrets
python -c "from huggingface_hub import whoami; print(whoami()['name'])"
```

**Expected result:**
- Prints your HF username (e.g., `sushruths04`).
- No authentication errors.

**On failure:**
- Verify `HF_TOKEN` is set and is a **write-scoped** token: `echo $HF_TOKEN | head -c 20`
- Generate a new token at https://huggingface.co/settings/tokens if needed.
- Test read-only access first: `python -c "from huggingface_hub import list_spaces; print(len(list_spaces()))"` to isolate write-permission issues.

---

### T0.5 Modal GPU submission test

**ID:** T0.5  
**Purpose:** Verify Modal credentials and basic GPU job submission.  
**Commands:**
```bash
export MODAL_TOKEN_ID="<your-id>"
export MODAL_TOKEN_SECRET="<your-secret>"
modal run pipeline/modal_runner.py::run_experiment --script "print('METRICS: {\"test\": 1}')" --args []
```

**Expected result:**
- Modal job completes successfully.
- Exit code is 0.
- Returned dict contains `"exit_code": 0` and `"duration_s"` > 0.

**On failure:**
- Verify Modal tokens: `modal token list` (or regenerate: `modal token new` in interactive mode).
- Check Modal quota: `modal profile info`
- Run `modal run --help` to ensure the CLI is installed.
- If GPU unavailable: skip this test; T2 will handle graceful GPU fallback.

---

### T0.6 Challenge data download and schema verification

**ID:** T0.6  
**Purpose:** Download all challenge data files, verify JSON parsing, and document actual schema of `claims_anchored.json`.  
**Commands:**
```bash
cd data
curl -LO https://huggingface.co/spaces/ICML-2026-agent-repro/challenge/raw/main/claims_anchored.json
curl -LO https://huggingface.co/spaces/ICML-2026-agent-repro/challenge/raw/main/claims.json
curl -LO https://huggingface.co/spaces/ICML-2026-agent-repro/challenge/raw/main/curated.json
curl -LO https://huggingface.co/spaces/ICML-2026-agent-repro/challenge/raw/main/abstracts.json
curl -LO https://huggingface.co/spaces/ICML-2026-agent-repro/challenge/raw/main/areas.json

python3 << 'EOF'
import json, pathlib
for fname in ["claims_anchored.json", "claims.json", "curated.json", "abstracts.json", "areas.json"]:
    p = pathlib.Path(fname)
    if not p.exists(): print(f"FAIL: {fname} not downloaded"); exit(1)
    try:
        data = json.loads(p.read_text())
        print(f"OK: {fname} parses ({len(str(data))} bytes)")
    except json.JSONDecodeError as e:
        print(f"FAIL: {fname} invalid JSON: {e}"); exit(1)

# Document actual schema of claims_anchored.json
anchored = json.loads(pathlib.Path("claims_anchored.json").read_text())
if anchored:
    sample_orid = next(iter(anchored.keys()))
    sample_entry = anchored[sample_orid]
    print(f"\nSample entry (orid={sample_orid}):")
    print(json.dumps(sample_entry, indent=2)[:500] + "...")
EOF
```

**Expected result:**
- All 5 JSON files download and parse successfully.
- No JSON decode errors.
- Sample entry from `claims_anchored.json` prints successfully (and should show fields like `title`, `arxiv_id`, `claims` with `id`, `text`, `anchor`).

**Action if schema differs:**
- Write observed schema to `tests/DATA_NOTES.md` with a sample entry.
- If field names or structure differ significantly from fixtures (Task 1), update `pipeline/select_papers.py` with a `normalize_entry()` function to adapt.
- Commit: `git add -A data/ tests/DATA_NOTES.md && git commit -m "docs: actual challenge data schema observed in T0.6"`

---

### T0.7 Official scaffold and validator scripts

**ID:** T0.7  
**Purpose:** Download and test the official logbook scaffold and validator scripts.  
**Commands:**
```bash
cd data
curl -LO https://huggingface.co/spaces/ICML-2026-agent-repro/challenge/raw/main/scripts/scaffold_icml_logbook.py
curl -LO https://huggingface.co/spaces/ICML-2026-agent-repro/challenge/raw/main/scripts/validate_icml_logbook.py

# Run scaffold on a dummy title
python scaffold_icml_logbook.py --title "Test Reproduction" --orid "FAKE0001" --output test_logbook

# Run validator
python validate_icml_logbook.py --space "testuser/repro-test-reproduction"
```

**Expected result:**
- Both scripts download without errors.
- `scaffold_icml_logbook.py` creates a `test_logbook/` directory.
- `validate_icml_logbook.py` runs to completion (exit 0 or exit 1 is OK; we just need it to not crash).

**On failure:**
- Check that Python 3.11+ and recent curl are available.
- If curl fails: `pip install requests && python -c "import requests; requests.get(...).write_text(...)"` as fallback.
- If validator crashes: check the error — it may be a missing dependency that needs to be in `requirements.txt`.

---

## Stage T1 — Unit Tests

Run pytest on all existing unit test files. These come from implementation plan Tasks 1–7.

### T1 Full test suite

**ID:** T1  
**Purpose:** Verify all unit tests for pipeline modules pass.  
**Commands:**
```bash
pytest tests/ -v --tb=short
```

**Expected result:**
- All tests in `tests/test_*.py` pass (green checkmarks).
- Coverage includes:
  - `test_select_papers.py`: selector scores and queuing.
  - `test_schemas.py`: phase output validation.
  - `test_claude_phase.py`: headless Claude invocation and retry logic.
  - `test_build_logbook.py`: slug generation and poster HTML.
  - `test_orchestrator.py`: state machine, publish cap, budget guard.

**On failure:**
- Run individual test: `pytest tests/test_X.py::test_Y -v` to isolate the issue.
- Check that all fixtures are in place: `ls tests/fixtures/` should list `mini_claims_anchored.json`, `mini_curated.json`.
- If a test fails due to a missing implementation: implement that module per the corresponding task in the plan.

---

## Stage T2 — Single-Phase Live Contract Tests

Run each phase individually on real data. Use a single queue item (the top-scoring paper from the real selector run). Budget: ~$1 for all phases combined.

### T2.0 Setup: Run selector on real data

**ID:** T2.0 (setup for T2.1–T2.6)  
**Purpose:** Generate a real queue of papers; pick the top item for T2.1–T2.6.  
**Commands:**
```bash
cd data
# If not already downloaded:
curl -LO https://huggingface.co/spaces/ICML-2026-agent-repro/challenge/raw/main/claims_anchored.json
curl -LO https://huggingface.co/spaces/ICML-2026-agent-repro/challenge/raw/main/curated.json

python ../pipeline/select_papers.py \
  --claims claims_anchored.json \
  --curated curated.json \
  --out ../queue.json \
  --published-author "$(python -c 'from huggingface_hub import whoami; print(whoami()[\"name\"])')"

python << 'EOF'
import json
queue = json.loads(open("../queue.json").read())
print(f"Queue size: {len(queue)}")
print(f"Top 10 scores: {[q['score'] for q in queue[:10]]}")
print(f"Top item: {queue[0]}")
EOF
```

**Expected result:**
- Queue file generated with ≥200 entries.
- Top 10 scores are ≥8 (verified in output).
- Queue items have fields: `orid`, `title`, `arxiv_id`, `score`, `feasibility` (cpu or gpu-toy), `claims`, `code_url`.

**Human gate (manual spot-check):**
- Print and review the top 10 titles (from the output above).
- Eyeball check: Do they look like theory/simulation/optimization papers? (Matching the observed winning meta.)
- If top items look unrealistic (e.g., all billion-parameter models), revisit the selector scoring in `reference/paper_selection.md`.

**On failure:**
- If queue is empty or too small: check that `claims_anchored.json` was downloaded correctly (T0.6).
- If scores are too low: review the scoring rules in `reference/paper_selection.md` and adjust the selector regex patterns if needed.

---

### T2.1 INGEST phase on queue item #0

**ID:** T2.1  
**Purpose:** Run the INGEST phase on a real paper; verify paper_brief.json schema.  
**Commands:**
```bash
QUEUE_ITEM=$(python -c "import json; q = json.load(open('queue.json')); print(json.dumps(q[0]))")
ORID=$(echo "$QUEUE_ITEM" | python -c "import sys,json; print(json.load(sys.stdin)['orid'])")

mkdir -p workspace/$ORID
echo "$QUEUE_ITEM" > workspace/$ORID/input.json

cd workspace/$ORID
claude -p "$(cat ../../prompts/SYSTEM_EXECUTOR.md && echo && cat ../../prompts/P2_INGEST.md)" \
  --model claude-haiku-4-5-20251001 \
  --max-turns 80

python << 'EOF'
import json, pathlib
brief = json.loads(pathlib.Path("paper_brief.json").read_text())
assert brief.get("status") in ["ok", "failed"], f"Invalid status: {brief.get('status')}"
assert "orid" in brief
assert "title" in brief
if brief["status"] == "ok":
    assert len(brief.get("claims", [])) > 0, "No claims in ok status"
    for c in brief["claims"]:
        assert "id" in c and "feasibility" in c
        assert c["feasibility"] in ["cpu-full", "gpu-full", "toy", "blocked"], f"Invalid feasibility: {c['feasibility']}"
print("PASS: paper_brief.json schema valid")
print(f"  Status: {brief['status']}")
print(f"  Title: {brief.get('title')[:60]}...")
print(f"  Claims: {len(brief.get('claims', []))}")
EOF
```

**Expected result:**
- `paper_brief.json` file created in the workspace.
- JSON parses without errors.
- Status is "ok" or "failed" (not invalid).
- If "ok": contains at least 1 claim with valid feasibility.
- `paper.txt` created (paper source text).

**On failure:**
- Check Claude output in stdout for errors (API key, model availability, etc.).
- If schema validation fails: run `python -m json.tool workspace/$ORID/paper_brief.json` to see the actual JSON.
- If all claims are "blocked": this paper is not suitable; pick the next queue item and repeat (T2.0 re-run selector, then T2.1 with queue[1]).

---

### T2.2 PLAN phase

**ID:** T2.2  
**Purpose:** Run the PLAN phase; verify experiment_plan.json and success_criterion values are sane.  
**Commands:**
```bash
ORID=$(ls workspace/ | head -1)  # use the workspace from T2.1
cd workspace/$ORID

claude -p "$(cat ../../prompts/SYSTEM_EXECUTOR.md && echo && cat ../../prompts/P3_PLAN.md)" \
  --model claude-haiku-4-5-20251001 \
  --max-turns 80

python << 'EOF'
import json, pathlib
plan = json.loads(pathlib.Path("experiment_plan.json").read_text())
assert plan.get("status") in ["ok", "failed"]
if plan["status"] == "ok":
    for c in plan.get("claims", []):
        assert "id" in c and "approach" in c
        assert c["approach"] in ["official-code", "reimplement"]
        assert "scripts" in c and len(c["scripts"]) > 0
        assert "success_criterion" in c
        sc = c["success_criterion"]
        assert "metric" in sc and "paper_value" in sc
        assert isinstance(sc["paper_value"], (int, float)), f"paper_value not a number: {sc['paper_value']}"
print("PASS: experiment_plan.json schema valid")
for c in plan.get("claims", []):
    print(f"  Claim {c['id']}: {c['approach']}, success={c['success_criterion']['metric']} @ {c['success_criterion']['paper_value']}")
EOF
```

**Expected result:**
- `experiment_plan.json` created and valid.
- Status "ok" with ≤4 claims planned (not "blocked").
- Each claim has a concrete success_criterion with a numeric paper_value.

**On failure:**
- If all claims are blocked in the plan: this paper still may not be suitable; try the next queue item.
- If a success_criterion doesn't match the paper's actual reported value: this is OK for now; the AUDIT phase (T2.6) will catch it.

---

### T2.3 REPRODUCE phase (toy scale, short run)

**ID:** T2.3  
**Purpose:** Run the REPRODUCE phase on one claim at toy scale; verify results.json and that at least one run executed.  
**Commands:**
```bash
ORID=$(ls workspace/ | head -1)
cd workspace/$ORID

# Reduce time box for testing: 5 minutes instead of 90
timeout 300 claude -p "$(cat ../../prompts/SYSTEM_EXECUTOR.md && echo && cat ../../prompts/P4_REPRODUCE.md)" \
  --model claude-haiku-4-5-20251001 \
  --max-turns 80 || true  # allow timeout

python << 'EOF'
import json, pathlib
results = json.loads(pathlib.Path("results.json").read_text())
assert results.get("status") in ["ok", "partial", "failed"]
if results["status"] in ["ok", "partial"]:
    assert len(results.get("claims", [])) > 0, "No claims in results"
    for c in results["claims"]:
        assert "id" in c
        assert "outcome" in c, "Missing outcome"
        assert c["outcome"] in ["verified", "falsified", "toy", "inconclusive"]
        assert "runs" in c
        if c["runs"]:  # has at least one run
            assert c["runs"][0].get("exit_code") is not None
            print(f"  Claim {c['id']}: {len(c['runs'])} run(s), outcome={c['outcome']}")
assert any(len(c.get("runs", [])) > 0 for c in results["claims"]), "No runs executed in any claim"
print("PASS: results.json schema valid with ≥1 executed run")
EOF
```

**Expected result:**
- `results.json` created.
- Status "ok", "partial", or "failed" (not invalid).
- At least one claim has a `runs` list with ≥1 entry (exit_code present).

**On failure (expected; this is toy scale):**
- It's OK if the phase times out or marks claims "inconclusive" — we're just testing the plumbing.
- If `results.json` is missing entirely: the phase crashed; check stdout/stderr for errors.
- If runs exist but metrics are missing: that's OK for this test; P5/P6 will flag it.

---

### T2.4 LOGBOOK phase

**ID:** T2.4  
**Purpose:** Run the LOGBOOK phase; verify logbook_content.json structure.  
**Commands:**
```bash
ORID=$(ls workspace/ | head -1)
cd workspace/$ORID

claude -p "$(cat ../../prompts/SYSTEM_EXECUTOR.md && echo && cat ../../prompts/P5_LOGBOOK.md)" \
  --model claude-haiku-4-5-20251001 \
  --max-turns 80

python << 'EOF'
import json, pathlib
content = json.loads(pathlib.Path("logbook_content.json").read_text())
assert content.get("status") in ["ok", "failed"]
if content["status"] == "ok":
    assert "title" in content
    assert "executive_summary" in content
    assert "claims" in content and len(content["claims"]) > 0
    for c in content["claims"]:
        assert "id" in c and "page_title" in c
        assert "sections" in c
        assert all(k in c["sections"] for k in ["claim", "setup", "results", "verdict"])
    assert "conclusion" in content
print("PASS: logbook_content.json schema valid")
print(f"  Title: {content.get('title')[:60]}...")
print(f"  Claims: {len(content.get('claims', []))}")
EOF
```

**Expected result:**
- `logbook_content.json` created and valid.
- Contains all required sections (executive_summary, claims, conclusion).
- Each claim has the four required sections: claim, setup, results, verdict.

**On failure:**
- If the file is missing: the phase crashed; check stdout.
- If schema is wrong: the prompt may have drifted; compare to `prompts/P5_LOGBOOK.md`.

---

### T2.5 Build logbook + run validator

**ID:** T2.5  
**Purpose:** Build the trackio logbook from content; run the official validator.  
**Commands:**
```bash
ORID=$(ls workspace/ | head -1)
cd workspace/$ORID

python << 'EOF'
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from pipeline.build_logbook import build

content = __import__("json").loads(__import__("pathlib").Path("logbook_content.json").read_text())
results = __import__("json").loads(__import__("pathlib").Path("results.json").read_text())
username = __import__("subprocess").run(["python", "-c", "from huggingface_hub import whoami; print(whoami()['name'])"], capture_output=True, text=True).stdout.strip()

proj = build(__import__("pathlib").Path("."), content, results, username)
print(f"Built logbook at: {proj}")
EOF

# Run validator
cd ../$ORID
python ../../data/validate_icml_logbook.py --space "$USERNAME/repro-test-paper"
```

**Expected result:**
- `build()` completes without errors.
- Logbook directory created with metadata and pages.
- `validate_icml_logbook.py` runs; exit code 0 preferred but any exit is OK (we just need to see the output).

**On failure:**
- If builder crashes: check error for missing fields in `logbook_content.json`.
- If validator fails: review the error message (likely missing tags, index format, or page structure).

---

### T2.6 AUDIT phase

**ID:** T2.6  
**Purpose:** Run the AUDIT phase; verify audit.json decision is sensible.  
**Commands:**
```bash
ORID=$(ls workspace/ | head -1)
cd workspace/$ORID

claude -p "$(cat ../../prompts/SYSTEM_EXECUTOR.md && echo && cat ../../prompts/P6_AUDIT.md)" \
  --model claude-sonnet-5 \
  --max-turns 80

python << 'EOF'
import json, pathlib
audit = json.loads(pathlib.Path("audit.json").read_text())
assert audit.get("status") == "ok", f"Invalid status: {audit.get('status')}"
assert "decision" in audit
assert audit["decision"] in ["publish", "revise", "rerun", "abandon"], f"Invalid decision: {audit['decision']}"
assert "per_claim" in audit
for pc in audit["per_claim"]:
    assert "id" in pc and "predicted_verdict" in pc
    assert pc["predicted_verdict"] in ["verified", "falsified", "toy", "inconclusive"]
    assert "points" in pc and pc["points"] in [0, 1, 2]
assert "predicted_points" in audit
print("PASS: audit.json schema valid")
print(f"  Decision: {audit['decision']}")
print(f"  Predicted points: {audit['predicted_points']}")
for pc in audit["per_claim"]:
    print(f"    Claim {pc['id']}: {pc['predicted_verdict']} ({pc['points']} pts), confidence={pc.get('confidence', 'N/A')}")
EOF
```

**Expected result:**
- `audit.json` created and valid.
- Decision is one of: publish, revise, rerun, abandon.
- All claims have predicted_verdict and points (0, 1, or 2).
- predicted_points is the sum of per-claim points.

**On failure:**
- If audit.json is missing: Sonnet phase crashed; check for API errors, timeout, or schema mismatch.

---

## Stage T3 — Full E2E on One Paper (Go/No-Go Gate)

Run the full orchestrator pipeline on a single paper. **This is a manual review gate.** The logbook must be reviewed by a human BEFORE publishing.

### T3 Setup and dry-run

**ID:** T3  
**Purpose:** Execute one complete paper through all phases (ingest → plan → reproduce → logbook → audit → publish), with human review gate before publish.  
**Commands:**
```bash
# Run the orchestrator with max-papers 1 and dry-run enabled
python pipeline/orchestrator.py \
  --queue queue.json \
  --root $(pwd) \
  --max-papers 1 \
  --max-parallel 1 \
  --budget-usd 5 \
  --dry-run

# Check the state file
ORID=$(ls workspace | head -1)
python << 'EOF'
import json, pathlib
state = json.loads(pathlib.Path(f"workspace/{ORID}/state.json").read_text())
print(f"Paper {ORID}:")
print(f"  Phase: {state['phase']}")
print(f"  History: {len(state.get('history', []))} events")
if state.get('phase') == 'publish' or state.get('phase') == 'done':
    print("  Status: Ready for review")
else:
    print(f"  Status: Incomplete (stopped at {state['phase']})")
EOF
```

**Expected result:**
- Orchestrator runs without crashing.
- State file shows paper reached the `publish` phase or completed.
- All workspace files (input.json, paper_brief.json, experiment_plan.json, results.json, logbook_content.json, audit.json) are present.

### T3 Human Review Checklist

Before enabling publish (removing `--dry-run`), manually review the logbook using this checklist:

1. **Validator exit 0:** Run `python data/validate_icml_logbook.py --space $USERNAME/repro-X` → must exit 0.
2. **No fabricated numbers:** For each claim, cross-check the numbers in the logbook's results table against the actual run output in `workspace/<orid>/results.json`. Every number must come from a METRICS line.
3. **Scale honesty:** If any claim is marked "toy", verify the reduction is stated explicitly in the verdict section (e.g., "reduced dataset from 1M to 100K samples").
4. **Exec-summary table:** Verify the verdict table in the executive summary matches the per-claim verdicts exactly (cross-check via audit.json).
5. **Compute infrastructure documented:** Verify the "setup" section states "Lightning AI Studio CPU" or "Modal T4" and provides GPU hours if applicable.
6. **No secrets in bundle:** Check the bundle_include list in logbook_content.json; it should NOT include `.venv`, `__pycache__`, `.env`, or any file with credentials.
7. **Rerun instructions work:** The "conclusion" page should have a bash code block with exact commands to regenerate results from a fresh clone.

### T3 Go/No-Go Decision

**GO criteria (all must be true):**
- Validator exit 0.
- Zero fabricated numbers (numbers match run outputs).
- Scale labels honest (toy reductions explicit; no inflated claims).
- Exec-summary table matches verdicts.
- No secrets in bundle.
- Predicted points ≥1 (audit.json predicted_points).
- No other compliance defects found.

**NO-GO criteria (any triggers a fix-and-repeat):**
- Validator fails (exit 1).
- Any number in the logbook doesn't appear in results.json.
- A "toy" claim not labeled as such.
- Exec-summary verdict table mismatches per-claim table.
- Secrets detected in bundle.
- Predicted points = 0 (abandon this paper).

### T3 Publish (conditional on GO)

Once the human review passes, enable publishing:
```bash
python pipeline/orchestrator.py \
  --queue queue.json \
  --root $(pwd) \
  --max-papers 1 \
  --max-parallel 1 \
  --budget-usd 5
  # remove --dry-run
```

**Expected result:**
- Orchestrator reaches `publish` phase.
- HF Space is created at `https://huggingface.co/spaces/<username>/<repro-slug>`.
- State file shows `"phase": "done"`.
- Space appears on the challenge leaderboard within 1 day (verdicts.json updates).

**On failure:**
- If publish phase fails: check `factory_state.json["needs_human"]` for the issue.
- Likely: another publish limit or dedup issue; orchestrator will retry on next run.

---

## Stage T4 — 3-Paper Batch + Audit Calibration

Run three papers end-to-end. After they're judged (verdicts.json updates), compare audit predictions vs. actual verdicts to calibrate the P6 AUDIT prompt.

### T4 Setup

**ID:** T4  
**Purpose:** Execute a batch of 3 papers; measure end-to-end speed, cost, and audit accuracy.  
**Commands:**
```bash
# Run orchestrator with 3 papers
python pipeline/orchestrator.py \
  --queue queue.json \
  --root $(pwd) \
  --max-papers 3 \
  --max-parallel 2 \
  --budget-usd 10 \
  --log factory_run_t4.log

# Track progress
tail -f factory_run_t4.log
```

**Expected result:**
- All 3 papers complete the pipeline (ingest → plan → reproduce → logbook → audit → publish).
- factory_state.json records spending and publish count.
- 3 HF Spaces created and published.

### T4 Metrics to Record

After orchestrator finishes, capture metrics:
```bash
python << 'EOF'
import json, pathlib, datetime

fs = json.loads(pathlib.Path("factory_state.json").read_text())
today = datetime.date.today().isoformat()
published_today = fs.get("published_today", {}).get(today, 0)
print(f"Papers published today: {published_today}")
print(f"Total spend: ${fs.get('spend_usd', 0):.2f}")
print(f"Published ORIDs: {fs.get('published_orids', [])}")

# Per-paper metrics
for orid in fs.get("published_orids", [])[-3:]:  # last 3
    state_file = pathlib.Path(f"workspace/{orid}/state.json")
    if state_file.exists():
        state = json.loads(state_file.read_text())
        print(f"\n{orid}:")
        for event in state.get("history", []):
            if "duration" in event:
                print(f"  {event.get('phase')}: {event['duration']:.1f}s")
        results = json.loads((pathlib.Path(f"workspace/{orid}/results.json")).read_text())
        predicted_points = json.loads((pathlib.Path(f"workspace/{orid}/audit.json")).read_text()).get("predicted_points", 0)
        print(f"  Predicted points: {predicted_points}")
EOF
```

**Expected metrics:**
- 3 papers published within ~30 minutes.
- ~$2–3 spend total (Haiku + Sonnet).
- Each predicted_points ≥1 for go-to-publish papers.

### T4 Audit Calibration (after verdicts refresh)

Once verdicts.json updates (within 24 hours), run this to compare:
```bash
# Refresh verdicts
curl -L -o verdicts.json https://huggingface.co/datasets/ICML-2026-agent-repro/verdicts/resolve/main/verdicts.json

python << 'EOF'
import json, pathlib

verdicts = json.loads(pathlib.Path("verdicts.json").read_text())
fs = json.loads(pathlib.Path("factory_state.json").read_text())

# Match our audits vs real verdicts
mismatches = []
for orid in fs.get("published_orids", [])[-3:]:
    audit_file = pathlib.Path(f"workspace/{orid}/audit.json")
    if not audit_file.exists():
        continue
    audit = json.loads(audit_file.read_text())
    
    # Find matching verdict
    real = next((v for v in verdicts if v.get("orid") == orid), None)
    if not real:
        continue
    
    # Compare per-claim predictions vs verdicts
    for predicted, real_claim in zip(audit.get("per_claim", []), real.get("claims", [])):
        p_verdict = predicted.get("predicted_verdict")
        r_verdict = real_claim.get("verdict")
        if p_verdict != r_verdict:
            mismatches.append({
                "orid": orid,
                "claim_id": predicted.get("id"),
                "predicted": p_verdict,
                "actual": r_verdict
            })

print(f"Audit vs actual: {len(mismatches)} mismatches out of {sum(len(fs.get(f'workspace/{o}/audit.json', {}).get('per_claim', [])) for o in fs.get('published_orids', [])[-3:])} claims")
for m in mismatches[:5]:
    print(f"  {m['orid']} claim {m['claim_id']}: predicted {m['predicted']}, actual {m['actual']}")
EOF
```

### T4 Go/No-Go Decision

**GO to production** if:
- ≥2 of 3 papers published with predicted_points ≥1.
- ≤1 claim with audit prediction wrong by >1 point (e.g., predicted 2 but actual 0).
- No compliance defects found (secrets, validator failures, duplicates).

**NO-GO** if:
- <2 papers published successfully.
- >1 audit mismatches (suggests P6 prompt needs tightening).
- Any compliance issue (human review needed before scaling).

If NO-GO: analyze mismatches, tighten prompts/thresholds in P6_AUDIT.md, repeat T4.

---

## Production Monitoring (Daily, ~5 min)

Once T3 passes and production begins, run this daily check:

```bash
# Refresh verdicts and queue
curl -L -o verdicts.json https://huggingface.co/datasets/ICML-2026-agent-repro/verdicts/resolve/main/verdicts.json

# Regenerate queue (new papers, new verdicts may change scores)
python pipeline/select_papers.py \
  --claims data/claims_anchored.json \
  --curated data/curated.json \
  --out queue.json \
  --published-author "$(python -c 'from huggingface_hub import whoami; print(whoami()[\"name\"])')"

# Check factory health
python << 'EOF'
import json, pathlib, datetime

fs = json.loads(pathlib.Path("factory_state.json").read_text())
today = datetime.date.today().isoformat()

print(f"[{datetime.datetime.now().isoformat()}] FACTORY STATUS")
print(f"  Published today: {fs.get('published_today', {}).get(today, 0)}/15 (capacity)")
print(f"  Total spend: ${fs.get('spend_usd', 0):.2f} / {40} (budget)")
print(f"  Total published: {len(fs.get('published_orids', []))}")

# Check queue size
queue = json.loads(pathlib.Path("queue.json").read_text())
print(f"  Queue size: {len(queue)} papers")
print(f"  Top score: {queue[0]['score'] if queue else 'N/A'}")

# Check any papers stuck in publish phase
needs_human = fs.get("needs_human", [])
if needs_human:
    print(f"  ⚠ Papers needing human review: {needs_human}")

# Show leaderboard position
print(f"  Leaderboard: {len([v for v in json.loads(open('verdicts.json').read()) if v.get('model') == 'zai-org/GLM-5.2'])} papers judged")
EOF

# Optional: git push state snapshots
git add factory_state.json verdicts.json queue.json && \
  git commit -m "state: daily snapshot $(date +%Y-%m-%d)" && \
  git push || true
```

**Expected output:**
- Published count < 15.
- Spend < $36 (90% of $40 budget).
- Queue size stable or growing.
- No papers stuck in "needs_human".

---

## Summary

| Stage | Gate | Pass criteria |
|-------|------|---|
| **T0** | Smoke tests | All 7 tests pass; API keys live; data downloads parse. |
| **T1** | Unit tests | All pytest tests green; fixtures in place. |
| **T2** | Single-phase live | Each phase (INGEST→PLAN→REPRODUCE→LOGBOOK→AUDIT) completes; schemas valid. |
| **T3** | Full E2E + human review | 1 paper published; validator exit 0; no fabricated numbers; scale honest; all checklists pass. |
| **T4** | Batch + calibration | 3 papers published; ≥2 with ≥1 point; audit predictions ≤1 point off on average. |
| **Production** | Daily 5-min checks | Spend & publish pace on track; no stalled papers; queue healthy. |

Proceed from each stage only after the previous stage is fully complete and reviewed.

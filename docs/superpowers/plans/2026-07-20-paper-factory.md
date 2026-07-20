# Paper Factory Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the pipeline that autonomously reproduces ICML 2026 papers and publishes scoring trackio logbooks, per `docs/superpowers/specs/2026-07-20-repro-agent-design.md`.

**Architecture:** Deterministic Python orchestrator + per-paper state machine; LLM phases run as headless `claude -p` calls with JSON contracts (prompts in `prompts/`); trackio logbook building and publishing are pure Python.

**Tech Stack:** Python 3.11+, `trackio` (latest), `huggingface_hub`, `requests`, `pytest`, `modal`, Claude Code CLI.

## Global Constraints

- All execution remote (Lightning Studio host + Modal GPU); nothing depends on Windows paths.
- Space names start `repro-`; tags `icml2026-repro` + `paper-<orid>`; one logbook per paper; ≤20 publishes/day (self-cap 15).
- Executor model `claude-haiku-4-5-20251001` for P2–P5, `claude-sonnet-5` for P6.
- Every phase output validated against its schema before the state machine advances.
- No fabricated numbers anywhere; validator (`validate_icml_logbook.py`) exit 0 is a hard publish gate.
- Budget guard: stop admitting new papers when `factory_state.json.spend_usd ≥ 0.9 × budget`.

---

### Task 1: Repo scaffold + fixture paper

**Files:**
- Create: `requirements.txt`, `pipeline/__init__.py`, `tests/__init__.py`, `tests/fixtures/mini_claims_anchored.json`, `tests/fixtures/mini_curated.json`, `.gitignore`

**Interfaces:**
- Produces: fixture data used by all later tests. Fixture orid `FAKE0001` is the canonical test paper.

- [ ] **Step 1: Write `requirements.txt`**

```
trackio>=0.31.5
huggingface_hub>=0.30
requests>=2.31
modal>=1.0
pytest>=8.0
```

- [ ] **Step 2: Write `.gitignore`**

```
.venv/
__pycache__/
workspace/
*.log
factory_state.json
queue.json
data/
```

- [ ] **Step 3: Write fixtures**

`tests/fixtures/mini_claims_anchored.json` (shape mirrors the real file: dict orid → entry):

```json
{
  "FAKE0001": {
    "title": "Convergence of Toy Gradient Descent on Quadratics",
    "arxiv_id": "2601.00001",
    "claims": [
      {"id": 1, "text": "We prove gradient descent converges linearly on strongly convex quadratics; numerical experiments on synthetic data confirm the rate.", "anchor": "Sec 4, Fig 1"}
    ]
  },
  "FAKE0002": {
    "title": "Billion-Parameter Frontier Pretraining with Proprietary Data",
    "arxiv_id": "2601.00002",
    "claims": [
      {"id": 1, "text": "Our 70B model pretrained on our internal dataset with human evaluation outperforms GPT-4.", "anchor": "Sec 5"}
    ]
  }
}
```

`tests/fixtures/mini_curated.json`:

```json
[{"orid": "FAKE0001", "alphaxiv": "2601.00001"}]
```

- [ ] **Step 4: Create empty `pipeline/__init__.py`, `tests/__init__.py`; commit**

```bash
git add -A && git commit -m "chore: scaffold repo with fixtures"
```

---

### Task 2: Paper selector

**Files:**
- Create: `pipeline/select_papers.py`
- Test: `tests/test_select_papers.py`

**Interfaces:**
- Produces: `score_paper(entry: dict, curated_orids: set[str], code_url: str | None) -> tuple[int, str]` returning `(score, feasibility)` with feasibility ∈ `{"cpu","gpu-toy","skip"}`; `build_queue(claims: dict, curated: list, published_orids: set[str]) -> list[dict]` returning queue entries `{orid,title,arxiv_id,score,feasibility,claims,code_url}` sorted by score desc; CLI `python pipeline/select_papers.py --claims <path> --curated <path> --out queue.json [--published-author <hf_user>]`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_select_papers.py
import json, pathlib
from pipeline.select_papers import score_paper, build_queue

FIX = pathlib.Path(__file__).parent / "fixtures"
CLAIMS = json.loads((FIX / "mini_claims_anchored.json").read_text())
CURATED = json.loads((FIX / "mini_curated.json").read_text())

def test_theory_paper_scores_high_cpu():
    score, feas = score_paper(CLAIMS["FAKE0001"], {"FAKE0001"}, None)
    assert score >= 8 and feas == "cpu"

def test_frontier_paper_skipped():
    score, feas = score_paper(CLAIMS["FAKE0002"], set(), None)
    assert feas == "skip"

def test_build_queue_orders_and_excludes():
    q = build_queue(CLAIMS, CURATED, published_orids=set())
    assert [e["orid"] for e in q] == ["FAKE0001"]          # FAKE0002 skipped
    assert build_queue(CLAIMS, CURATED, {"FAKE0001"}) == [] # already published
```

- [ ] **Step 2: Run to verify fail** — `pytest tests/test_select_papers.py -v` → FAIL (module not found)

- [ ] **Step 3: Implement `pipeline/select_papers.py`**

Implement exactly the signal table in `reference/paper_selection.md` (copy the regex lists verbatim from that file — it is the source of truth). Core skeleton:

```python
import argparse, json, re, sys
import requests

POS = [(5, r"theorem|we prove|proof|lemma|closed-form|regret bound|convergence rate|sample complexity"),
       (4, r"synthetic (data|experiments)|simulation|numerical experiments|toy example"),
       (3, r"\bMNIST\b|CIFAR-10|CIFAR-100|\bUCI\b|tabular|two-moons|\biris\b"),
       (2, r"sklearn|scikit-learn|linear regression|logistic regression|random forest|kernel|bandit|\bMDP\b|gridworld"),
       (1, r"ablation|scaling law")]
NEG = [(-10, r"proprietary|closed-source|GPT-4|GPT-5|Claude|Gemini API|human evaluation|user study|annotator"),
       (-8, r"\d+B parameters|billion-parameter|pretrain(ing)? from scratch|foundation model training"),
       (-8, r"ImageNet(-21k)? (full )?training|LAION|proprietary dataset|internal dataset|will be released|upon acceptance"),
       (-6, r"RLHF|preference data collection|robot|hardware|wet-lab|clinical"),
       (-4, r"(A100|H100|TPU).{0,40}(days|weeks)")]
GPU_HINT = r"train|epoch|fine-tun|neural|transformer|diffusion"

def score_paper(entry, curated_orids=frozenset(), code_url=None):
    text = " ".join(c["text"] for c in entry["claims"]) + " " + entry.get("title", "")
    score, hard_skip = 0, False
    for pts, pat in POS:
        if re.search(pat, text, re.I): score += pts
    for pts, pat in NEG:
        if re.search(pat, text, re.I):
            score += pts
            if pts <= -8: hard_skip = True
    if entry.get("arxiv_id"): score += 3
    if code_url: score += 3
    if len(entry["claims"]) <= 5: score += 2
    elif len(entry["claims"]) > 6: score -= 3
    if hard_skip or score < 0: return score, "skip"
    if score >= 8 and not re.search(GPU_HINT, text, re.I): return score, "cpu"
    if score >= 8: return score, "gpu-toy"
    return score, "skip"

def published_orids_for(author):
    r = requests.get(f"https://huggingface.co/api/spaces?author={author}&limit=200", timeout=30)
    out = set()
    for s in r.json():
        for t in s.get("tags", []):
            if t.startswith("paper-"): out.add(t[len("paper-"):])
    return out

def build_queue(claims, curated, published_orids):
    cur = {c["orid"] for c in curated}
    q = []
    for orid, entry in claims.items():
        if orid in published_orids: continue
        score, feas = score_paper(entry, cur, entry.get("code_url"))
        if orid in cur: score += 3
        if feas == "skip": continue
        q.append({"orid": orid, "title": entry["title"], "arxiv_id": entry.get("arxiv_id"),
                  "score": score, "feasibility": feas, "claims": entry["claims"],
                  "code_url": entry.get("code_url")})
    return sorted(q, key=lambda e: -e["score"])
```

Add the `argparse` CLI in `if __name__ == "__main__":` (load files, call `published_orids_for` when `--published-author` given, dump `queue.json`).
NOTE: the REAL `claims_anchored.json` shape must be verified on first download (T0 test) — adapt the loader (one small `normalize_entry()` function) there, not the scorer.

- [ ] **Step 4: Run tests** — `pytest tests/test_select_papers.py -v` → 3 PASS

- [ ] **Step 5: Commit** — `git add -A && git commit -m "feat: paper selector with meta heuristics"`

---

### Task 3: Phase schemas + validation

**Files:**
- Create: `pipeline/schemas.py`
- Test: `tests/test_schemas.py`

**Interfaces:**
- Produces: `validate_phase_output(phase: str, data: dict) -> list[str]` (empty list = valid; else human-readable problems). Phases: `"ingest","plan","reproduce","logbook","audit"`. Used by Task 4's runner and orchestrator.

- [ ] **Step 1: Failing tests**

```python
# tests/test_schemas.py
from pipeline.schemas import validate_phase_output

def test_valid_ingest_passes():
    ok = {"status": "ok", "orid": "X", "title": "T", "arxiv_id": "1", "paper_source": "arxiv-html",
          "code": {"url": None, "cloned": False, "entry_points": [], "language": "python"},
          "claims": [{"id": 1, "text": "t", "paper_evidence": {}, "feasibility": "cpu-full",
                       "toy_reduction": None, "blocker": None, "notes": ""}]}
    assert validate_phase_output("ingest", ok) == []

def test_missing_field_and_bad_enum_reported():
    bad = {"status": "ok", "claims": [{"id": 1, "feasibility": "impossible"}]}
    probs = validate_phase_output("ingest", bad)
    assert any("orid" in p for p in probs) and any("feasibility" in p for p in probs)

def test_failed_status_needs_only_reason():
    assert validate_phase_output("ingest", {"status": "failed", "reason": "all blocked"}) == []
```

- [ ] **Step 2: Run** → FAIL

- [ ] **Step 3: Implement** — hand-rolled checker (no jsonschema dep): a dict `REQUIRED = {phase: {field: type}}` + per-phase enum checks (`feasibility` ∈ {cpu-full,gpu-full,toy,blocked}; `outcome` ∈ {verified,falsified,toy,inconclusive}; `decision` ∈ {publish,revise,rerun,abandon}; audit `per_claim[].points` ∈ {0,1,2}). `status=="failed"` short-circuits: only `reason` required. Return problem strings, never raise.

- [ ] **Step 4: Run** → PASS  — **Step 5: Commit** `git commit -am "feat: phase output validation"`

---

### Task 4: Claude phase runner

**Files:**
- Create: `pipeline/claude_phase.py`
- Test: `tests/test_claude_phase.py`

**Interfaces:**
- Consumes: `validate_phase_output` (Task 3).
- Produces: `run_phase(phase: str, workspace: Path, model: str, timeout_s: int, claude_cmd: list[str] | None = None) -> dict` — builds the prompt from `prompts/SYSTEM_EXECUTOR.md` + `prompts/P{n}_{NAME}.md`, invokes Claude Code headless in `workspace`, then loads + validates the phase's output file. On invalid output: ONE retry with the problems appended to the prompt; then returns `{"status":"failed","reason":...}`. Constant `PHASE_FILES = {"ingest": ("P2_INGEST.md", "paper_brief.json"), "plan": ("P3_PLAN.md", "experiment_plan.json"), "reproduce": ("P4_REPRODUCE.md", "results.json"), "logbook": ("P5_LOGBOOK.md", "logbook_content.json"), "audit": ("P6_AUDIT.md", "audit.json")}`.

- [ ] **Step 1: Failing tests** (fake the CLI with a stub script — no API cost)

```python
# tests/test_claude_phase.py
import json, sys
from pathlib import Path
from pipeline.claude_phase import run_phase

GOOD = {"status": "failed", "reason": "stub"}   # valid per schema (failed+reason)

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
```

- [ ] **Step 2: Run** → FAIL

- [ ] **Step 3: Implement**

```python
# pipeline/claude_phase.py
import json, subprocess
from pathlib import Path
from pipeline.schemas import validate_phase_output

ROOT = Path(__file__).resolve().parent.parent
PHASE_FILES = {"ingest": ("P2_INGEST.md", "paper_brief.json"),
               "plan": ("P3_PLAN.md", "experiment_plan.json"),
               "reproduce": ("P4_REPRODUCE.md", "results.json"),
               "logbook": ("P5_LOGBOOK.md", "logbook_content.json"),
               "audit": ("P6_AUDIT.md", "audit.json")}

def _default_cmd(prompt, model):
    return ["claude", "-p", prompt, "--model", model,
            "--allowedTools", "Bash,Read,Write,Edit,Glob,Grep,WebFetch",
            "--max-turns", "80"]

def run_phase(phase, workspace, model, timeout_s, claude_cmd=None):
    prompt_file, out_file = PHASE_FILES[phase]
    workspace = Path(workspace)
    base = (ROOT / "prompts" / "SYSTEM_EXECUTOR.md").read_text(encoding="utf-8") + "\n\n" + \
           (ROOT / "prompts" / prompt_file).read_text(encoding="utf-8")
    extra = ""
    for _attempt in range(2):
        cmd = claude_cmd or _default_cmd(base + extra, model)
        try:
            subprocess.run(cmd, cwd=workspace, timeout=timeout_s,
                           capture_output=True, text=True)
        except subprocess.TimeoutExpired:
            pass  # phase may still have written incremental output
        out_path = workspace / out_file
        if not out_path.exists():
            extra = "\n\nPREVIOUS ATTEMPT WROTE NO OUTPUT FILE. You MUST write " + out_file
            continue
        try:
            data = json.loads(out_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            extra = f"\n\nPREVIOUS OUTPUT WAS INVALID JSON ({e}). Rewrite {out_file} as valid JSON."
            continue
        problems = validate_phase_output(phase, data)
        if not problems:
            return data
        extra = "\n\nPREVIOUS OUTPUT FAILED VALIDATION:\n- " + "\n- ".join(problems)
    return {"status": "failed", "reason": f"no valid {out_file} output after retry"}
```

- [ ] **Step 4: Run** → PASS  — **Step 5: Commit** `git commit -am "feat: headless claude phase runner"`

---

### Task 5: Logbook builder

**Files:**
- Create: `pipeline/build_logbook.py`
- Test: `tests/test_build_logbook.py`

**Interfaces:**
- Consumes: `logbook_content.json` schema (see `prompts/P5_LOGBOOK.md`), trackio API per `reference/trackio_api.md`, format rules per `reference/logbook_format.md`.
- Produces: `repro_slug(title: str) -> str`; `build(workspace: Path, content: dict, results: dict, username: str) -> Path` (returns trackio project dir, ready to validate/publish); `make_poster_html(poster: dict) -> str`.

- [ ] **Step 1: Failing tests**

```python
# tests/test_build_logbook.py
from pipeline.build_logbook import repro_slug, make_poster_html

def test_repro_slug_rules():
    s = repro_slug("Reproduction: Convergence of Toy GD (v2)!")
    assert s.startswith("repro-") and len(s) <= 96
    assert s == "repro-convergence-of-toy-gd-v2"

def test_poster_html_contains_headline():
    h = make_poster_html({"headline": "2/3 verified", "bullets": ["a"], "figure_artifact": None})
    assert "2/3 verified" in h and "<html" not in h.lower()  # fragment, builder wraps it
```

- [ ] **Step 2: Run** → FAIL

- [ ] **Step 3: Implement.** `repro_slug`: strip leading `Reproduction:`, lowercase, `re.sub(r"[^a-z0-9]+","-")`, strip hyphens, prefix `repro-`, cap 96. `make_poster_html`: simple `<div>` fragment with headline `<h1>`, bullet `<ul>`, optional `<img>`. `build()` (integration-tested in Task 8, not unit-tested):

```python
def build(workspace, content, results, username):
    from trackio import logbook as lb
    import os, shutil
    os.chdir(workspace)
    slug = repro_slug(content["title"])
    space_id = f"{username}/{slug}"
    proj = lb.create_logbook(title=f"Reproduction: {content['title']}", space_id=space_id)
    meta = lb.read_metadata(proj)
    meta["tags"] = ["icml2026-repro", f"paper-{content['orid']}"]
    meta["space_id"] = space_id
    if results.get("arxiv_id") or content.get("arxiv_id"):
        meta["paper"] = {"arxiv_id": content.get("arxiv_id") or results.get("arxiv_id")}
    lb.write_metadata(proj, meta)

    # executive summary: pinned markdown + pinned poster figure (validator requirements)
    es = lb.ensure_page(proj, "Executive summary")
    lb.add_markdown_cell(proj, es, content["executive_summary"], title="Executive summary")
    lb.set_cell_pinned(proj, lb.last_cell_id(proj, es), page=es)
    poster_path = Path(proj) / "poster_embed.html"
    poster_path.write_text(make_poster_html(content["poster"]), encoding="utf-8")
    lb.add_figure_cell(proj, es, raw="poster_embed.html", title="Poster")
    lb.set_cell_pinned(proj, lb.last_cell_id(proj, es), page=es)

    for claim in content["claims"]:
        slug_c = lb.ensure_page(proj, f"Claim {claim['id']}: {claim['page_title']}")
        sec = claim["sections"]
        lb.add_markdown_cell(proj, slug_c, sec["claim"], title="Claim")
        lb.add_markdown_cell(proj, slug_c, sec["setup"], title="Setup")
        r = next(c for c in results["claims"] if c["id"] == claim["id"])
        for i in claim.get("run_indices", []):
            run = r["runs"][i]
            lb.add_run_cell(proj, slug_c, command=run["command"], output=json.dumps(run["metrics"]),
                            exit_code=run["exit_code"], duration_s=run["duration_s"],
                            code_paths=[s for s in [run.get("script")] if s])
        lb.add_markdown_cell(proj, slug_c, sec["results"], title="Results")
        for art in claim.get("artifact_paths", []):
            p = Path(art)
            if p.exists() and p.suffix in {".png", ".jpg", ".svg"}:
                lb.add_figure_cell(proj, slug_c, image=p, title=p.name)
        lb.add_markdown_cell(proj, slug_c, sec["verdict"], title="Verdict")

    con = lb.ensure_page(proj, "Conclusion")
    c = content["conclusion"]
    lb.add_markdown_cell(proj, con, "\n\n".join([c["para_contribution"], c["para_method"],
                          c["para_findings"], "## Rerun\n" + c["rerun_instructions"]]), title="Conclusion")
    bundle = make_bundle(workspace, c["bundle_include"])   # zip excluding venv/caches/hidden
    lb.add_path_artifact_cell(proj, con, path=str(bundle), size=bundle.stat().st_size,
                              artifact_type="bundle", title="Reproduction bundle")
    lb.write_site_files(proj)
    return Path(proj)
```

Also implement `make_bundle(workspace, includes) -> Path` (`shutil.make_archive` of the include dirs into `bundle/repro_bundle.zip`, skipping `.venv`, `__pycache__`, dotfiles). Index page: trackio generates the index/TOC from pages; AFTER `write_site_files`, post-process the index page markdown to ensure the heading is `# Reproduction: <title>`, insert `content["index_extra"]` + paper link `https://huggingface.co/papers/<arxiv_id>` (or the OpenReview URL when no arXiv id) — then run the official validator; if the TOC check fails, fix ordering by page creation order (exec-summary first, claims in id order, conclusion last — the creation order above already guarantees this).

- [ ] **Step 4: Run unit tests** → PASS  — **Step 5: Commit** `git commit -am "feat: deterministic logbook builder"`

---

### Task 6: Modal runner

**Files:**
- Create: `pipeline/modal_runner.py` — copy the app/function verbatim from `reference/compute_remote.md`.
- Test: none locally (needs Modal account). Verified in T0 smoke test (see `tests/TEST_PLAN.md`).

- [ ] **Step 1: Write file from reference**  — **Step 2: Commit** `git commit -am "feat: modal gpu runner"`

---

### Task 7: Orchestrator + publish guard

**Files:**
- Create: `pipeline/orchestrator.py`
- Test: `tests/test_orchestrator.py`

**Interfaces:**
- Consumes: `build_queue`/CLI output `queue.json` (Task 2), `run_phase` (Task 4), `build` (Task 5).
- Produces: CLI `python pipeline/orchestrator.py --queue queue.json --max-papers N --max-parallel 2 --budget-usd 40 [--dry-run] [--dry-run-select] [--root PATH]` (`--dry-run` skips the actual publish; `--dry-run-select` skips the HF published-orids lookup, used by tests; `--root` defaults to CWD). Per-paper `workspace/<orid>/state.json`: `{"phase": "ingest|plan|reproduce|logbook|audit|publish|done|skipped", "history": [...], "reason": null}`. Global `factory_state.json`: `{"published_today": {"2026-07-21": 3}, "spend_usd": 0.0, "published_orids": [...]}`.

- [ ] **Step 1: Failing tests** (drive the state machine with monkeypatched `run_phase`/`build`/`publish`)

```python
# tests/test_orchestrator.py
import json
from pathlib import Path
import pipeline.orchestrator as orch

def _mk_queue(tmp_path):
    q = [{"orid": "FAKE0001", "title": "T", "arxiv_id": "1", "score": 10,
          "feasibility": "cpu", "claims": [{"id": 1, "text": "t", "anchor": "s"}], "code_url": None}]
    (tmp_path / "queue.json").write_text(json.dumps(q))
    return tmp_path / "queue.json"

def test_happy_path_reaches_publish(tmp_path, monkeypatch):
    outputs = {"ingest": {"status": "ok", "claims": [{"feasibility": "cpu-full"}]},
               "plan": {"status": "ok"}, "reproduce": {"status": "ok"},
               "logbook": {"status": "ok"},
               "audit": {"status": "ok", "decision": "publish", "predicted_points": 2}}
    monkeypatch.setattr(orch, "run_phase", lambda phase, *a, **k: outputs[phase])
    monkeypatch.setattr(orch, "build_and_publish", lambda ws, username: "https://hf.co/spaces/u/repro-t")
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
```

- [ ] **Step 2: Run** → FAIL

- [ ] **Step 3: Implement.** State machine per paper (sequential phases; `--max-parallel` via `concurrent.futures.ThreadPoolExecutor`, papers independent). Key logic:

```python
PHASE_ORDER = ["ingest", "plan", "reproduce", "logbook", "audit", "publish"]
MODELS = {"audit": "claude-sonnet-5"}          # default others: claude-haiku-4-5-20251001
TIMEOUTS = {"ingest": 900, "plan": 900, "reproduce": 5400, "logbook": 900, "audit": 600}

def process_paper(entry, root, username, dry_run):
    ws = root / "workspace" / entry["orid"]; ws.mkdir(parents=True, exist_ok=True)
    (ws / "input.json").write_text(json.dumps(entry))
    state = load_state(ws)
    while state["phase"] not in ("done", "skipped"):
        phase = state["phase"]
        if phase == "publish":
            if not can_publish_today(root): return          # try again next cycle
            url = build_and_publish(ws, username) if not dry_run else "dry-run"
            record_publish(root, entry["orid"]); advance(state, ws, "done"); break
        out = run_phase(phase, ws, MODELS.get(phase, DEFAULT_MODEL), TIMEOUTS[phase])
        if out.get("status") == "failed":
            skip(state, ws, out.get("reason", phase + " failed")); break
        if phase == "audit":
            d = out["decision"]
            if d == "abandon": skip(state, ws, "audit: predicted 0 points"); break
            if d == "revise" and not state.get("revised"):
                state["revised"] = True; state["phase"] = "logbook"; save_state(ws, state); continue
            if d == "rerun" and not state.get("rerun"):
                state["rerun"] = True; state["phase"] = "reproduce"; save_state(ws, state); continue
        advance(state, ws, PHASE_ORDER[PHASE_ORDER.index(phase) + 1])
```

`build_and_publish(ws, username)`: load `logbook_content.json` + `results.json`, call `build_logbook.build`, run official `validate_icml_logbook.py` as subprocess (exit 0 required, else raise → paper stays in `publish` phase, flagged in `factory_state.json["needs_human"]`), check dedup (orid ∉ `published_orids` AND HF API shows no existing space of ours with tag `paper-<orid>`; if exists → `trackio logbook sync` instead), then `lb.publish(space_id, hf_token=os.environ["HF_TOKEN"])`, retry 3× with 30s backoff. `can_publish_today`: count < 15. Revise/rerun each allowed once (audit loop guard). Budget: `--budget-usd`, estimate $0.60/paper Haiku + $0.25 audit; stop admitting new papers at 90%. After each paper: `git add -A workspace/<orid>/state.json factory_state.json && git commit -m "state: <orid> <phase>" && git push` (best-effort, never fatal).

- [ ] **Step 4: Run** → PASS  — **Step 5: Commit** `git commit -am "feat: orchestrator state machine with publish guard"`

---

### Task 8: Live integration (T0–T3 of tests/TEST_PLAN.md)

No new code — execute the staged live tests in `tests/TEST_PLAN.md` **in order** (env smoke, real-data selector run, single-phase live contract checks, one full E2E paper with human review). Fix whatever they surface; commit fixes individually. Do not proceed to batch production until T3's go/no-go passes.

---

## Self-review notes

- Spec coverage: selector✓ orchestrator✓ prompts (pre-written in `prompts/`)✓ healing (P4 table + orchestrator caps)✓ builder✓ judge-sim (P6 + audit branch)✓ compute adapters (Task 6 + reference)✓ remote deploy (reference/compute_remote.md, executed in T0)✓ budget/rate/dedup guards (Task 7)✓.
- The real `claims_anchored.json` field names may differ from fixtures — Task 2 note + T1 test handle normalization explicitly.
- Type consistency: `run_phase(phase, workspace, model, timeout_s)` used identically in Tasks 4/7; `build(workspace, content, results, username)` in Tasks 5/7 via `build_and_publish` wrapper.

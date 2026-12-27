<p align="center"><img src="../docs/banner.svg" alt="Paper Factory" width="100%"></p>

<p align="center"><img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python"> <img src="https://img.shields.io/badge/Modal-1B1B1B?style=for-the-badge" alt="Modal"> <img src="https://img.shields.io/badge/Claude-D97757?style=for-the-badge&logo=anthropic&logoColor=white" alt="Claude"></p>

## At a glance

```mermaid
flowchart LR
n0["Pick a paper"] --> n1["Ingest claims"]
n1["Ingest claims"] --> n2["Run experiments"]
n2["Run experiments"] --> n3["Build logbook"]
n3["Build logbook"] --> n4["Audit before publishing"]
classDef s fill:#eef2ff,stroke:#6366f1,stroke-width:2px,color:#111827
class n0,n1,n2,n3,n4 s
```

Planned design. The pipeline is not implemented yet.

This is a plan package to autonomously reproduce ICML 2026 papers and publish verified logbooks to win the HuggingFace challenge (https://huggingface.co/spaces/ICML-2026-agent-repro/challenge). Built 2026-07-20. Deadline: 2026-08-02 (~13 days).

**Status:** Planning complete. Pipeline NOT yet implemented. Next action: execute Tasks 1–7 in the implementation plan using Test-Driven Development.

---

## Read This First (in order)

1. **[PLAN.md](../PLAN.md)** — Strategy, schedule to Aug 2, budget, risks, rules of honor. (5 min read)

2. **[Design Spec](../docs/superpowers/specs/2026-07-20-repro-agent-design.md)** — The full design document. System architecture, component descriptions, self-healing policy, remote deployment. (10 min)

3. **[Implementation Plan](../docs/superpowers/plans/2026-07-20-paper-factory.md)** — BUILD THIS, task by task. 7 tasks with failing tests, implementation guidance, and checkpoints. Use superpowers:subagent-driven-development or superpowers:executing-plans. (Follow during dev)

4. **[Test Plan](../tests/TEST_PLAN.md)** — Staged live-test gates T0–T4. Environment smoke tests, unit tests, single-phase contract tests, full E2E with human review, 3-paper batch with audit calibration. Run after each task. (Reference during testing)

5. **Reference Material** (ground truth; do not edit casually):
   - `reference/logbook_format.md` — Official logbook structure, validation rules, metadata template.
   - `reference/judge_rubric.md` — Verdict scoring (verified/falsified/toy/inconclusive = 2/2/1/0 pts); observed defects and toy downgrades.
   - `reference/paper_selection.md` — Winning meta and scoring heuristics (theory/simulation papers; copy the Σ signals table).
   - `reference/trackio_api.md` — Trackio Python API (signatures verified on v0.31.5).
   - `reference/compute_remote.md` — Remote topology, Lightning AI Studio setup, Modal GPU jobs, cost budget.

6. **Prompts** (runtime; consumed by pipeline/claude_phase.py; do not edit casually):
   - `prompts/SYSTEM_EXECUTOR.md` — Prepend to every phase call.
   - `prompts/P2_INGEST.md` … `prompts/P6_AUDIT.md` — Phase-specific instructions.

---

## Quickstart for the Executor Agent

This is the **exact ordered sequence** to implement and run the factory:

### 1. Clone and setup on Lightning AI Studio (15 min)

```bash
# SSH into Lightning AI Studio (or new Studio terminal)
git clone <GITHUB_REPO_URL> factory && cd factory
python -m venv .venv
source .venv/bin/activate  # Linux/Mac; Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
curl -fsSL https://claude.ai/install.sh | bash  # Claude Code CLI

# Set secrets (use Lightning env-secrets UI, never commit these)
export ANTHROPIC_API_KEY="<your-key>"
export HF_TOKEN="<your-write-scoped-token>"
export MODAL_TOKEN_ID="<id>"
export MODAL_TOKEN_SECRET="<secret>"

# Verify setup (run tests/TEST_PLAN.md Stage T0)
pytest tests/ -v  # verify no crashes; Stage T0.1–T0.7 manual verification
```

### 2. Implement Tasks 1–7 (TDD; ~8–12 hours dev work)

Follow `docs/superpowers/plans/2026-07-20-paper-factory.md` **task by task**:

- **Task 1:** Repo scaffold + fixtures
- **Task 2:** Paper selector (`score_paper`, `build_queue`, CLI)
- **Task 3:** Phase schemas validation
- **Task 4:** Claude phase runner (headless)
- **Task 5:** Logbook builder (deterministic, trackio integration)
- **Task 6:** Modal runner (copy from reference)
- **Task 7:** Orchestrator + publish guard (state machine, budget/rate caps)

For each task: write failing tests first, implement, run tests to green, commit.

### 3. Run Test Plan Stages T0–T4 (sequential gates)

```bash
# T0: Environment smoke tests — follow tests/TEST_PLAN.md Stage T0 (T0.1–T0.7),
# running each listed command manually and checking its expected result

# T1: Unit tests (pytest)
pytest tests/ -v

# T2: Single-phase live contract tests (real paper, ~$1)
# Run each test T2.0–T2.6 in order; fix failures before advancing

# T3: Full E2E on one paper (go/no-go gate with human review)
python pipeline/orchestrator.py --queue queue.json --root $(pwd) --max-papers 1 --dry-run
# Review logbook manually (validator, no fabricated numbers, scale honest, etc.)
# If PASS: remove --dry-run and publish

# T4: 3-paper batch + audit calibration (compare predicted vs actual verdicts)
python pipeline/orchestrator.py --queue queue.json --root $(pwd) --max-papers 3 --max-parallel 2 --budget-usd 10
# Wait for verdicts.json update (~24h); compare audit predictions
```

### 4. Production: Loop the orchestrator in tmux

```bash
# One-time: create tmux session
tmux new -s factory -d

# Start the orchestrator (runs continuously, processes queue in parallel)
tmux send-keys -t factory "cd ~/factory && python pipeline/orchestrator.py --queue queue.json --max-parallel 2 --budget-usd 40 --max-papers 60" Enter

# Reattach anytime to check progress
tmux attach -t factory

# Detach: Ctrl-b d
```

### 5. Daily production monitoring (5 min)

```bash
# Refresh verdicts and queue; check factory health — run the commands in
# "Daily Production Loop for Human Owner" below (also in tests/TEST_PLAN.md "Production monitoring")
```

---

## Secrets (never commit; set as env on Lightning)

| Secret | Source | Used for |
|--------|--------|----------|
| `ANTHROPIC_API_KEY` | https://console.anthropic.com/account/keys | Claude Code CLI (Haiku 4.5 + Sonnet 5) |
| `HF_TOKEN` | https://huggingface.co/settings/tokens (write scope) | Publish logbook Spaces |
| `MODAL_TOKEN_ID` / `MODAL_TOKEN_SECRET` | `modal token new` (interactive) | GPU job submission |

Set these on Lightning AI Studio using the env-secrets UI (NOT in code, NOT in `.env`).

---

## Hard Rules (mandatory; violations = disqualification or 0 points)

- **Never fabricate numbers.** Every result must come from an observed run output (METRICS line, not guessed).
- **One logbook per paper.** If a paper already has a published logbook under your username, UPDATE it (trackio sync), never create a second.
- **Honest toy labels.** If anything is reduced (model size, data size, seeds), state it explicitly in the claim pages and self-label `toy`.
- **Validator exit 0 before publish.** Run `python data/validate_icml_logbook.py --space <username>/<repro-slug>` → must exit 0.
- **No secrets in bundles.** Reproduction bundle must NOT contain `.venv`, `__pycache__`, `.env`, credentials, or API keys.
- **≤15 publishes per day** (self-cap; 20 is the HF limit). Track in `factory_state.json["published_today"]`.
- **Dedup guard.** Before publishing, check no duplicate spaces for the same paper exist under your username (query HF API).
- **≤40 USD budget.** Orchestrator enforces a hard cap; halts new papers at 90% spent.

---

## Daily Production Loop for Human Owner (5 minutes)

Run this every morning:

```bash
# 1. Refresh verdicts and requeue
curl -L -o verdicts.json https://huggingface.co/datasets/ICML-2026-agent-repro/verdicts/resolve/main/verdicts.json
python pipeline/select_papers.py --claims data/claims_anchored.json --curated data/curated.json --out queue.json

# 2. Check factory state
python << 'EOF'
import json, datetime
fs = json.loads(open("factory_state.json").read())
today = datetime.date.today().isoformat()
print(f"Published today: {fs.get('published_today', {}).get(today, 0)}/15")
print(f"Spend: ${fs.get('spend_usd', 0):.2f} / 40")
print(f"Queue size: {len(json.load(open('queue.json')))}")
if fs.get("needs_human"):
    print(f"⚠ Needs review: {fs['needs_human']}")
EOF

# 3. Check leaderboard rank (open in browser)
# https://huggingface.co/spaces/ICML-2026-agent-repro/challenge → leaderboard tab

# 4. Git push state snapshots
git add factory_state.json verdicts.json queue.json && \
  git commit -m "state: daily snapshot $(date +%Y-%m-%d)" && \
  git push || true

# 5. If tmux session crashed, restart:
# tmux attach -t factory || (tmux new -s factory -d && tmux send-keys -t factory "cd ~/factory && python pipeline/orchestrator.py ..." Enter)
```

**Go/no-go:** If published < 10 or spend > $36 or queue < 100 → investigate; scale budget/parallel workers or pick cheaper papers.

---

## Files and Directories

```
.
├── README.md (this file)
├── PLAN.md (master strategy, schedule, budget, risks)
├── requirements.txt
├── .gitignore
├── pipeline/
│   ├── __init__.py
│   ├── select_papers.py (Task 2: paper selection heuristics)
│   ├── schemas.py (Task 3: phase output validation)
│   ├── claude_phase.py (Task 4: headless Claude runner)
│   ├── build_logbook.py (Task 5: trackio logbook builder)
│   ├── modal_runner.py (Task 6: GPU job submission)
│   └── orchestrator.py (Task 7: state machine + publish guard)
├── prompts/
│   ├── SYSTEM_EXECUTOR.md (prepend to all phases)
│   ├── P2_INGEST.md
│   ├── P3_PLAN.md
│   ├── P4_REPRODUCE.md
│   ├── P5_LOGBOOK.md
│   └── P6_AUDIT.md
├── reference/ (ground truth; read-only)
│   ├── logbook_format.md
│   ├── judge_rubric.md
│   ├── paper_selection.md
│   ├── trackio_api.md
│   └── compute_remote.md
├── docs/superpowers/
│   ├── specs/2026-07-20-repro-agent-design.md (strategy & architecture)
│   └── plans/2026-07-20-paper-factory.md (implementation tasks)
├── tests/
│   ├── __init__.py
│   ├── TEST_PLAN.md (staged live gates T0–T4)
│   ├── fixtures/
│   │   ├── mini_claims_anchored.json
│   │   └── mini_curated.json
│   ├── test_select_papers.py
│   ├── test_schemas.py
│   ├── test_claude_phase.py
│   ├── test_build_logbook.py
│   ├── test_orchestrator.py
│   └── DATA_NOTES.md (actual challenge data schema, written in T0.6)
├── workspace/ (per-paper state; created at runtime)
│   └── <orid>/
│       ├── input.json (queue entry)
│       ├── state.json (phase machine state)
│       ├── paper_brief.json (P2 output)
│       ├── experiment_plan.json (P3 output)
│       ├── results.json (P4 output)
│       ├── logbook_content.json (P5 output)
│       ├── audit.json (P6 output)
│       ├── paper.txt (raw paper text from INGEST)
│       ├── official_code/ (git clone, if available)
│       ├── exp/ (experiment scripts)
│       ├── out/ (results artifacts)
│       └── heal_log.json (P4 self-healing events)
├── data/ (challenge data files; downloaded in T0.6)
│   ├── claims_anchored.json
│   ├── claims.json
│   ├── curated.json
│   ├── abstracts.json
│   ├── areas.json
│   ├── validate_icml_logbook.py (official validator)
│   └── scaffold_icml_logbook.py (official scaffold)
├── queue.json (ranked paper queue; output of select_papers.py)
└── factory_state.json (global orchestrator state)
   ├── published_today: {date: count, ...}
   ├── spend_usd: float
   ├── published_orids: [...]
   └── needs_human: [...] (papers stuck in publish)
```

---

## FAQ

**Q: Can I run this on my PC instead of Lightning AI Studio?**  
A: No. Remote-only by design. The user's Windows PC is never used; everything runs on Lightning AI Studio + Modal.

**Q: What if a paper's official code is broken?**  
A: P4 REPRODUCE phase has a self-healing table: try ≤3 patches, then reimplement from scratch per the P3 plan spec. Falls back to toy scale if full scale times out.

**Q: How honest should "toy" labels be?**  
A: Extremely. If you reduced model size, data size, or seeds, say so explicitly. The judge gives 1 point for an honest toy; 0 points for an inflated claim they downgrade. Honesty wins.

**Q: What if the budget is exceeded?**  
A: Orchestrator halts new paper admissions at 90% budget. Currently planned for ~40 papers; if spend is higher, reduce budget or target cheaper (CPU-only) papers.

**Q: Can I modify the prompts?**  
A: Only during development (debug a phase). After T3 passes, treat prompts as frozen ground truth (they're pre-tuned for Haiku/Sonnet). Changes risk defects.

**Q: How are papers selected?**  
A: Pure Python heuristics in `pipeline/select_papers.py` (no LLM). Signal table from `reference/paper_selection.md`. Re-run daily; queue excludes papers you've already published.

---

## Competition Links

- **Challenge:** https://huggingface.co/spaces/ICML-2026-agent-repro/challenge
- **Leaderboard:** https://huggingface.co/spaces/ICML-2026-agent-repro/challenge#leaderboard
- **Verdicts (judged):** https://huggingface.co/datasets/ICML-2026-agent-repro/verdicts
- **Challenge data:** https://huggingface.co/spaces/ICML-2026-agent-repro/challenge/raw/main/

---

## Credits & Acknowledgments

- **Plan & Strategy:** Claude Fable 5 (2026-07-20)
- **Executor:** Claude Code headless (Haiku 4.5 for phases P2–P5, Sonnet 5 for audit P6)
- **Infrastructure:** Lightning AI Studio (host), Modal (GPU), HuggingFace (logbook Spaces + verdicts)
- **References:** ICML 2026 challenge FAQs, observed winning meta, trackio API docs

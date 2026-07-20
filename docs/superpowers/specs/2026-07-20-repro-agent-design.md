# Design: ICML 2026 Reproduction "Paper Factory" Agent

**Date:** 2026-07-20
**Status:** Approved by user
**Goal:** Win the ICML 2026 agent-repro challenge (https://huggingface.co/spaces/ICML-2026-agent-repro/challenge) by maximizing verified-claim points across many papers, using an autonomous, self-healing pipeline that runs entirely on remote compute.

## Constraints (user-confirmed)

- **Planner:** Claude Fable 5 (this plan). **Executor:** Claude Code headless (`claude -p`) with a small API model (Haiku 4.5 default; Sonnet for the audit phase).
- **Compute:** Remote only — Lightning AI Studio (persistent CPU + free GPU hours) hosts the factory; Modal (free monthly credits) runs GPU jobs. The user's Windows PC is not used for execution.
- **Source of truth:** A GitHub repo (user will provide URL). Everything (state, code, plans) lives there.
- **Budget:** HF free account, ~$20–50 total API spend. GPU credit slots in the competition org are closed to newcomers — assume zero sponsored compute.
- **Strategy:** Volume-first with a quality gate: target 30–60 CPU-reproducible papers at "verified" quality, matching the observed winning meta (leader `neonforestmist`: ~47 logbooks in 3 days, mostly theory/simulation papers).
- **Deadline:** Challenge ends **2026-08-02**. ~13 days remain.

## Competition facts (verified 2026-07-20)

- Submit **Trackio logbooks** published as HF Spaces; tags `icml2026-repro` + `paper-<openreview-id>`; space name must start `repro-`.
- Judge: LLM **zai-org/GLM-5.2** reads logbooks per claim. Points: verified/falsified = 2, toy = 1, inconclusive = 0. Max = 2 × claims. Verdicts published at `https://huggingface.co/datasets/ICML-2026-agent-repro/verdicts/resolve/main/verdicts.json`.
- One canonical logbook per (user, paper); update, never duplicate. 20 spaces/day publish limit.
- Final placements confirmed by **human organizer review of logbooks**, not points alone → quality gate is mandatory.
- Challenge data: `claims_anchored.json` (4,578 papers with pre-anchored claims), `claims.json` (6,768), `curated.json` (247 arXiv-backed incl. award papers), `abstracts.json`, `index.json` — all at `https://huggingface.co/spaces/ICML-2026-agent-repro/challenge/raw/main/<file>`.
- Official helper scripts: `scripts/scaffold_icml_logbook.py`, `scripts/validate_icml_logbook.py` (same base URL).
- Observed failure causes (from 44 judged logbooks): unreleased benchmarks/models (7×), no GPU budget (3×), proprietary APIs, missing official code. Toy causes: reduced model/dataset scale, single seed, no baselines.

## Architecture: deterministic orchestrator + phase-scoped LLM calls

The LLM is never trusted with control flow, state, or publishing. A Python orchestrator owns a per-paper state machine; each LLM call handles exactly one phase with a strict prompt and JSON output contract.

```
queue.json → [per paper: workspace/<orid>/state.json]
SELECT (pure python) → INGEST (LLM) → PLAN (LLM) → REPRODUCE (LLM loop + watchdog)
  → LOGBOOK (LLM content, python builder) → VALIDATE (official script, hard gate)
  → AUDIT (LLM judge-sim) → PUBLISH (python, rate-limited) → DONE
Any phase can end in SKIPPED(reason) — the factory moves to the next paper.
```

### Components

1. **Selector** (`pipeline/select_papers.py`, no LLM): scores all anchored papers for remote-CPU reproducibility. Signals: claim-text keywords (+: theorem/regret/convergence/synthetic/closed-form/simulation; −: billion-scale/proprietary API/human eval/unreleased data), arXiv→GitHub code availability, curated/award status. Emits ranked `queue.json`. Re-run daily; excludes papers we already have a space for.
2. **Orchestrator** (`pipeline/orchestrator.py`): loops the queue with 2–3 papers in flight; invokes `claude -p` with the phase prompt + phase input files; enforces watchdog timeouts (90 min CPU / 2 GPU-h per paper), API budget caps, ≤20 publishes/day, dedup guard.
3. **Phase prompts** (`prompts/*.md`): system prompt + 6 phase prompts, each with an explicit JSON output schema, allowed tools, and stop conditions. Written so Haiku-class models cannot drift.
4. **Self-healing policy** (encoded in prompts + orchestrator): error classification table; ≤3 debug retries per distinct error; fallback ladder official-code → minimal reimplementation → toy scale → conclude-with-evidence; strict time boxes. Every fallback is *logged honestly* in the logbook (judges reward honest falsification/toy over inflated claims).
5. **Logbook builder** (`pipeline/build_logbook.py`): deterministic wrapper around `trackio.logbook` (API verified locally on v0.31.5) that emits the exact structure `validate_icml_logbook.py` requires: index `# Reproduction: <title>` + paper link, pages `executive-summary` → `claim-1..N` → `conclusion`, pinned exec-summary markdown + pinned poster figure cell, artifact bundle cell in conclusion, correct tags/metadata.
6. **Judge simulator** (`prompts/P6_AUDIT.md`, Sonnet): predicts the GLM-5.2 verdict per claim using the real rubric + observed failure modes; predicted 0-point claims get one improvement cycle or an honest reframe before publishing.
7. **Compute adapters** (`pipeline/compute.py`): local-to-studio subprocess for CPU; Modal function submit for GPU; artifacts pulled back into the workspace for logbook attachment.

### Remote deployment

- A Lightning AI Studio (free tier) is the always-on host: clone the GitHub repo, install Python deps + Claude Code, set secrets (`ANTHROPIC_API_KEY`, `HF_TOKEN`, Modal token), run `orchestrator.py` under `tmux`/`nohup`.
- Modal runs anything needing a GPU (toy-scale DL claims): `modal run pipeline/modal_runner.py --script <exp.py>`.
- State and outputs are committed/pushed to GitHub periodically so any machine (or the user) can inspect or resume.

### Error handling

- Orchestrator: every phase writes `state.json` transitions atomically; crashes resume at the last completed phase. LLM output failing schema validation → 1 reformat retry → phase marked failed → paper skipped with reason.
- Experiments: stdout/stderr + exit codes captured via `trackio logbook run`; failures feed the healing table; nothing retries unboundedly.
- Publishing: validate script must exit 0; publish failures retry 3× with backoff; daily quota tracked in `factory_state.json`.

### Testing

Staged test plan (tests/TEST_PLAN.md): T0 environment smoke tests → T1 unit tests per pipeline module (fixture mini-paper, no LLM) → T2 single-phase LLM contract tests → T3 one full E2E paper (cheapest queue item) manually reviewed → T4 three-paper batch with audit-gate accuracy check → then production. Go/no-go gates between stages.

## Success criteria

- ≥30 published logbooks passing the official validator by 2026-07-30.
- ≥60% of published claims scored ≥1 point by the real judge.
- Zero disqualification risks: no duplicate spaces, no fabricated results, honest scale labels, secrets never uploaded.

## Out of scope

- OpenResearch harness track (may be added later for the side prize; independent).
- Team recruitment (rules allow teams of 3; user decides separately).

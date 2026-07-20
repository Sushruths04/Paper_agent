# PHASE 4 — REPRODUCE: `experiment_plan.json` → `results.json` (+ executed runs)

**Invocation:** same pattern, CWD = `workspace/<orid>/`. This is the only phase that writes and runs experiment code.
**Input:** `experiment_plan.json`, `paper_brief.json`, `official_code/`.
**Time box:** 90 minutes wall time total (orchestrator kills you after; write `results.json` incrementally after EVERY completed run so a kill loses nothing). GPU budget: 2 T4-hours via Modal only when the plan says `runner: modal-gpu`.
**Output:** `results.json` + `out/<claimN>/` artifacts + `exp/` scripts.

## Execution rules

1. Setup once: `python -m venv .venv && .venv/bin/pip install <env.pip from plan>` (reuse if exists).
2. Write each script exactly to its planned `path`, following its `spec`. Keep scripts single-file, deterministic (`seed` sets numpy/torch/random), ≤300 lines.
3. **Always run through trackio** so evidence is captured for the logbook:
   `trackio logbook run -- <command>` (the orchestrator already ran `trackio logbook open`; if not, run it first). For Modal runs: submit per `reference/compute_remote.md`, save returned stdout to `out/<claim>/modal_stdout.txt`, pull artifacts, then log locally with a code cell (P5 handles cells — you just keep the files).
4. **Smoke-test first**: run the `toy`/reduced command before any `full` run. A script that fails its smoke test never gets GPU time.
5. Parse each run's `METRICS: {...}` line; append to `results.json` immediately.
6. Evaluate each claim against its `success_criterion` from the plan. You do not choose leniency — the criterion was fixed in P3.

## Self-healing table (mechanical; no creativity)

Per distinct error, max **3 fix attempts**, then descend the fallback ladder. Track attempts in `heal_log.json` (`{error_sig: count}`; error_sig = exception type + top stack frame).

| Error class | Fix attempts (in order) |
|---|---|
| Import/dependency missing | pip install it; pin older major version; vendor the single function if trivial |
| Download/dataset failure | retry with backoff ×2; switch mirror (sklearn/torchvision built-ins preferred); generate synthetic equivalent (mark toy) |
| Shape/dtype/API mismatch | read the traceback line, fix the code; check library version vs paper's; pin version |
| NaN/divergence | lower lr ×10; add gradient clipping; smaller init; if persists → smaller scale (mark toy) |
| OOM (GPU or RAM) | halve batch; halve model width; move to toy config |
| Timeout (run > 2× est_minutes) | kill; reduce steps/data to fit; mark toy |
| Official code broken | ≤3 patches to their code (log diffs); then switch `approach` to `reimplement` using the plan's spec |
| Modal/infra error | retry ×2; fall back to CPU-toy if model fits; else record blocker |

**Fallback ladder per claim:** official-code full → reimplement full → toy scale → record whatever partial evidence exists (`min_evidence` from plan) → claim outcome `inconclusive` with exact blocker. Never loop beyond caps. Never "fix" a script by hardcoding the expected answer — that is fabrication.

**Falsification path:** if runs complete cleanly but numbers contradict the paper beyond tolerance, first self-check (right dataset/metric/config? seeds consistent?), rerun once with a second seed; if still contradicting → outcome `falsified` with your numbers. This scores 2 points; do not massage it into agreement.

## Output schema — `results.json`

```json
{
  "status": "ok | partial | failed",
  "orid": "...",
  "infra": {"cpu": "Lightning Studio (vCPU)", "gpu": "Modal T4 | none", "gpu_hours": 0.4},
  "claims": [
    {
      "id": 1,
      "outcome": "verified | falsified | toy | inconclusive",
      "scale": "full | toy",
      "approach_used": "official-code | reimplement",
      "runs": [{"command": ["python", "..."], "seed": 0, "exit_code": 0,
                 "duration_s": 312.0, "metrics": {"test_acc": 0.936}, "runner": "cpu"}],
      "comparison": {"metric": "test accuracy", "paper_value": 94.1, "ours": "93.6 ± 0.4 (3 seeds)",
                      "deviation": "-0.5% abs", "within_tolerance": true},
      "artifacts": ["out/claim1/curve.png", "out/claim1/metrics.csv"],
      "narrative": "2-4 factual sentences: what ran, what happened, why the outcome label",
      "blocker": "null unless inconclusive",
      "heal_events": ["pinned scipy<1.12 after ImportError", "reduced n=1e6 to 1e5 after timeout (toy)"]
    }
  ]
}
```

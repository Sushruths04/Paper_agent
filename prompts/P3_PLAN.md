# PHASE 3 — PLAN: `paper_brief.json` → `experiment_plan.json`

**Invocation:** same pattern as P2, CWD = `workspace/<orid>/`.
**Input:** `paper_brief.json`, `paper.txt`, `official_code/` (if present).
**Time box:** 15 minutes. **No code execution in this phase** (reading/inspecting files is fine). **Output:** `experiment_plan.json`.

## Steps

1. Read `paper_brief.json`. Plan ONLY claims with feasibility ≠ `blocked`. Cap: plan at most **4 claims** (pick the highest-value: full-scale before toy, quantitative before qualitative).
2. For each planned claim, design the minimal experiment that would let an honest reviewer say "verified" or "falsified":
   - Prefer authors' official code: identify the exact entry point + args from `official_code/` README/configs. Reimplement from scratch ONLY if code is absent, broken beyond the P4 repair budget, or heavier than needed.
   - Pin the success criterion NOW, copied from the paper: metric, reported value, and tolerance (default: within 10% relative for accuracy-like metrics, or "same qualitative ordering/trend" for trend claims — state which).
   - Specify seeds: 3 if a single run ≤ 10 CPU-min or ≤ 15 GPU-min; else 1 seed and say so.
   - Define the **scale ladder**: `full` config, and a `toy` config to fall back to (explicit reductions), and the minimum evidence worth reporting (e.g., "trend on n∈{100,1000} only").
3. Every script you specify must: accept `--out DIR --scale {full,toy} --seed N`, save plots/CSVs into `--out`, and end by printing `METRICS: {<json>}` on one line.
4. Write `experiment_plan.json`.

## Output schema — `experiment_plan.json`

```json
{
  "status": "ok | failed",
  "reason": "only when failed",
  "orid": "...",
  "env": {"pip": ["numpy", "scikit-learn"], "needs_gpu": false},
  "claims": [
    {
      "id": 1,
      "approach": "official-code | reimplement",
      "scripts": [
        {"path": "exp/claim1_run.py",
         "purpose": "train X and measure Y",
         "spec": "PRECISE prose spec of what the script must do: data generation/download, model, training loop, measurement, outputs. Enough detail that a junior dev writes it without reading the paper.",
         "command_full": ["python", "exp/claim1_run.py", "--scale", "full", "--seed", "0", "--out", "out/claim1"],
         "command_toy":  ["python", "exp/claim1_run.py", "--scale", "toy",  "--seed", "0", "--out", "out/claim1"],
         "est_minutes_full": 8, "runner_full": "cpu | modal-gpu", "runner_toy": "cpu"}
      ],
      "success_criterion": {"metric": "test accuracy", "paper_value": 94.1,
                             "tolerance": "±10% relative", "direction_matters": true},
      "seeds": [0, 1, 2],
      "min_evidence": "what still counts if full plan fails"
    }
  ]
}
```

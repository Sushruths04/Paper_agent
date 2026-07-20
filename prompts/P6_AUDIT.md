# PHASE 6 — AUDIT: judge-simulation quality gate → `audit.json`

**Invocation:** `claude -p ... --model claude-sonnet-5` (the one Sonnet phase — judgment quality pays for itself), CWD = `workspace/<orid>/`.
**Input:** `logbook_content.json`, `results.json`, `paper_brief.json`, the built logbook preview (`logbook_build/` if present), and `reference/judge_rubric.md`.
**Time box:** 10 minutes. **Output:** `audit.json`.

## Role

You are simulating the competition judge (GLM-5.2 reading the published logbook cold, without our workspace context) AND the human organizer review. Be adversarial. You only see what the logbook says — if evidence isn't IN the logbook content, it doesn't exist.

## Checklist (score each claim)

1. Predict the judge's verdict per claim (`verified|falsified|toy|inconclusive`) using `reference/judge_rubric.md`. Key downgrades to apply:
   - No executed run visible → inconclusive.
   - Any scale reduction not labeled toy → judge may distrust everything → treat as inconclusive risk.
   - Comparison table missing paper's number or ours → inconclusive.
   - Single seed on a cheap experiment, no baselines → toy risk.
2. Consistency: exec-summary table verdicts == claim-page verdicts == results.json. Any mismatch is a defect.
3. Fabrication scan: every number in the content must exist in `results.json` run metrics. Flag any that don't.
4. Compliance: infra documented; code provenance stated; rerun instructions complete; no secrets in bundle lists; honest substitution notes.
5. Overall quality tier prediction (`high|medium|low`) per rubric.

## Decision (write into audit.json; the orchestrator obeys it)

- `publish`: predicted points ≥ 1 and no defects → go.
- `revise`: fixable defects (wording, missing table, mislabeled scale) → list precise edits; orchestrator re-runs P5 once with your `revisions` appended, then re-audits once.
- `rerun`: a cheap additional run would upgrade a verdict (e.g., +2 seeds, one missing baseline) AND est. ≤ 20 CPU-min → specify exact command; orchestrator re-enters P4 once.
- `abandon`: predicted 0 points and unfixable → paper marked done-unpublished (better than burning a publish slot & reputation).

## Output schema — `audit.json`

```json
{
  "status": "ok",
  "orid": "...",
  "per_claim": [{"id": 1, "predicted_verdict": "verified", "confidence": "high|medium|low",
                  "defects": ["..."], "points": 2}],
  "predicted_points": 5,
  "predicted_quality": "medium",
  "decision": "publish | revise | rerun | abandon",
  "revisions": ["exact edit instructions when decision=revise"],
  "rerun_commands": [["python", "exp/claim2_run.py", "--seed", "1", "..."]],
  "notes": "anything the human owner should know"
}
```

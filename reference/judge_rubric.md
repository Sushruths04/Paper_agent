# Judge Rubric & Observed Verdict Data (mirror this in the AUDIT phase)

**Judge:** LLM `zai-org/GLM-5.2` reads the published logbook per claim. Human organizers re-review top-ranked logbooks before awarding prizes.

## Scoring

| Verdict | Points | Judge's bar |
|---|---|---|
| `verified` | 2 | Full-scale reproduction with evidence matching the paper's claim |
| `falsified` | 2 | Full-scale attempt with evidence CONTRADICTING the claim (equally valuable!) |
| `toy` | 1 | Honest reproduction at reduced scale (smaller model/data/seeds) |
| `inconclusive` | 0 | No usable evidence, blocked, or table-audit-only |

Verdict entry shape (from `ICML-2026-agent-repro/verdicts` dataset):
```json
{"space_id": "...", "orid": "...", "sha": "...", "model": "zai-org/GLM-5.2",
 "claims": [{"claim": "...", "verdict": "verified|falsified|toy|inconclusive", "evidence": "..."}],
 "overall": "...", "quality": "low|medium|high"}
```

## Empirical verdict distribution (44 logbooks judged as of 2026-07-17)

inconclusive 38.6%, toy 25.0%, verified 22.7%, falsified 4.5%.
Quality tiers: high = full-scale native experiments w/ independent verification (5); medium = partial scale or mixed original+audit evidence (21); low = toy-only, table audits, or no experiments (18).

## Observed causes of 0-point (inconclusive) verdicts — AVOID SELECTING SUCH PAPERS

1. Unreleased benchmark data or models (7 mentions) — most common killer.
2. No GPU training budget for required scale (3 mentions).
3. Proprietary/paid APIs required (e.g., a specific closed frontier model).
4. Authors' official code/checkpoints unavailable (5+ papers).
5. "Table audit only" — reading the paper's tables without running anything.

## Observed causes of toy (1-point) downgrades — anticipate & mitigate

- Model drastically smaller than paper's (e.g., 235K vs 1B+ params).
- Tiny/synthetic dataset substitute (50 samples vs 1M+).
- Single seed / low statistical power → run ≥3 seeds when cheap.
- Missing SOTA baseline comparisons.

## Rules the audit must enforce before publish

1. Every claim page has ≥1 actual executed run (run cell with exit code 0) — never publish table-audit-only pages as anything but `inconclusive`.
2. Numbers table: paper's reported value vs ours, same metric, same units, deviation stated.
3. Scale honesty: if anything was reduced, the claim page and executive summary SAY SO and self-label `toy` — an honest toy (1 pt) beats an inflated claim the judge downgrades to inconclusive (0 pts) and that poisons human review.
4. Falsification is a first-class outcome: if our correct-methodology numbers contradict the paper, write it up rigorously as `falsified` (2 pts).
5. Executive summary verdict table must match per-claim verdicts exactly (judge cross-checks).
6. Compute infrastructure documented (GPU type, provider, hours) — required by rules.
7. Bundle present, rerun instructions work, no secrets/caches in artifacts.

# PHASE 5 — LOGBOOK: `results.json` → `logbook_content.json`

**Invocation:** same pattern, CWD = `workspace/<orid>/`.
**Input:** `results.json`, `paper_brief.json`, `experiment_plan.json`.
**Time box:** 15 minutes. **You write PROSE CONTENT ONLY** — the deterministic builder (`pipeline/build_logbook.py`) turns your JSON into the actual trackio logbook, poster, tags, pins, and bundle. You never call trackio or publish.
**Output:** `logbook_content.json`.

## Writing rules

- Outcome first, everywhere. First sentence of the executive summary states the headline result ("Verified 2 of 3 claims at paper scale; claim 3 reproduced at toy scale.").
- Every number you write must appear in `results.json`. No new numbers, no adjectives inflating outcomes.
- State scale reductions and substitutions plainly (see `reference/judge_rubric.md` — honesty converts to points).
- Markdown; tables for paper-vs-ours comparisons; reference artifact files by their `out/...` paths (builder rewrites them to bucket URLs).
- Tone: a careful lab notebook, not marketing.

## Output schema — `logbook_content.json`

```json
{
  "status": "ok | failed",
  "orid": "...",
  "title": "<paper title exactly as in paper_brief>",
  "index_extra": "1-3 sentence orientation paragraph under the heading + assets table rows [[\"Reproduction bundle\", \"bundle\"], [\"Claim 1 figure\", \"out/claim1/curve.png\"]]",
  "executive_summary": "3-5 sentences, outcome first. Then a markdown scope table: | Claim | Verdict | Scale | Compute | Wall time | — one row per claim, verdicts matching results.json exactly.",
  "poster": {"headline": "≤12 words stating the overall outcome",
              "bullets": ["claim 1: verified — 93.6% vs 94.1% reported", "..."],
              "figure_artifact": "out/claim1/curve.png or null"},
  "claims": [
    {
      "id": 1,
      "page_title": "Claim 1: <short claim label>",
      "sections": {
        "claim": "quote/paraphrase + paper section/table reference",
        "setup": "env, hardware (exact: e.g. 'Modal T4, 0.4 GPU-h'), data, code provenance (official repo URL @ commit, or 'reimplemented per Section 4')",
        "results": "prose + markdown table: metric | paper | ours | deviation; mention seeds",
        "verdict": "one paragraph: verified/falsified/toy/inconclusive and precisely why; for toy list every reduction; for inconclusive the exact blocker"
      },
      "run_indices": [0, 1, 2],
      "artifact_paths": ["out/claim1/curve.png"]
    }
  ],
  "conclusion": {
    "para_contribution": "what the paper claims/contributes",
    "para_method": "how we attempted reproduction (code provenance, infra, scales)",
    "para_findings": "what we found, per-claim verdicts, caveats",
    "rerun_instructions": "fenced bash block: exact commands from a fresh clone to regenerate every result",
    "bundle_include": ["exp/", "out/", "requirements.txt"],
    "bundle_exclude_note": "no venvs, caches, tokens"
  }
}
```

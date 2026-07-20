# PHASE 2 — INGEST: paper → `paper_brief.json`

**Invocation:** `claude -p "$(cat prompts/SYSTEM_EXECUTOR.md prompts/P2_INGEST.md)" --model claude-haiku-4-5-20251001` with CWD = `workspace/<orid>/`.
**Input:** `input.json` in CWD — `{orid, title, arxiv_id, score, feasibility, claims:[{id,text,anchor}], code_url}`.
**Time box:** 15 minutes. **Output:** `paper_brief.json` (schema at bottom).

## Steps

1. Read `input.json`.
2. Fetch the paper text, first source that works (≤2 attempts each, then next):
   a. `https://arxiv.org/abs/<arxiv_id>` → follow to HTML version `https://arxiv.org/html/<arxiv_id>` (best: sectioned text).
   b. `https://huggingface.co/papers/<arxiv_id>`.
   c. PDF: `https://arxiv.org/pdf/<arxiv_id>` → extract text with `python -c "import pypdf; ..."`.
   d. All fail → OpenReview: `https://openreview.net/forum?id=<orid>`.
   Save raw text to `paper.txt` (keep ≤ 200KB; drop references section).
3. If `code_url` is null, look for official code: search paper text for `github.com/...`; check `https://arxiv.org/abs/<arxiv_id>` page links; check `https://paperswithcode.com/paper/` + arxiv id. If found: `git clone --depth 1 <url> official_code/` (≤3 min; on failure record url anyway with `"cloned": false`).
4. For each claim in `input.json`: locate the supporting section/table/figure in `paper.txt` (the `anchor` field helps). Extract: the exact quantitative statement (metric, value, dataset, model, scale), the experimental recipe (algorithm, hyperparameters, baselines), and what resources it needs.
5. Classify each claim's feasibility for OUR infra (CPU studio + ≤2h T4; see `reference/compute_remote.md`):
   - `cpu-full`: reproducible at PAPER scale on CPU (theory sims, small tabular/synthetic experiments).
   - `gpu-full`: paper scale fits in ≤2 T4-hours.
   - `toy`: only a reduced-scale version fits — specify the reduction (e.g., "2-layer MLP on CIFAR-10 subset instead of ResNet-50 on ImageNet").
   - `blocked`: needs unreleased data/models/proprietary APIs/human studies — give the exact blocker. (If a needed proprietary MODEL is replaceable by an open one per FAQ, prefer `toy`/`*-full` + note the substitution in `notes`.)
6. Write `paper_brief.json`. If ≥1 claim is not `blocked`, `"status": "ok"`; else `"status": "failed", "reason": "all claims blocked: <details>"`.

## Output schema — `paper_brief.json`

```json
{
  "status": "ok | failed",
  "reason": "only when failed",
  "orid": "...", "title": "...", "arxiv_id": "...",
  "paper_source": "arxiv-html | arxiv-pdf | hf-papers | openreview",
  "code": {"url": "... | null", "cloned": true, "entry_points": ["train.py"], "language": "python"},
  "claims": [
    {
      "id": 1,
      "text": "claim as anchored",
      "paper_evidence": {"section": "5.2", "table_or_fig": "Table 2",
                          "metric": "test accuracy", "reported_value": "94.1%",
                          "setup": "ResNet-18, CIFAR-10, 200 epochs, lr 0.1, 3 seeds"},
      "feasibility": "cpu-full | gpu-full | toy | blocked",
      "toy_reduction": "null or explicit reduction description",
      "blocker": "null or exact missing resource",
      "notes": "substitutions, ambiguities"
    }
  ]
}
```

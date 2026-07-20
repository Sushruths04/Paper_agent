# Paper Selection Heuristics (SELECT phase — pure Python, no LLM)

**Data sources** (download fresh each run):
```
BASE=https://huggingface.co/spaces/ICML-2026-agent-repro/challenge/raw/main
curl -LO $BASE/claims_anchored.json   # 4,578 papers w/ claims anchored to paper sections — PRIMARY
curl -LO $BASE/claims.json            # 6,768 papers, auto-extracted claims — fallback
curl -LO $BASE/curated.json           # 247 arXiv-backed papers: {"orid","alphaxiv","award"?}
curl -LO $BASE/abstracts.json         # abstracts keyed by orid
curl -LO $BASE/areas.json             # research-area buckets
```
Judged verdicts (to study & to avoid re-fighting lost battles):
`https://huggingface.co/datasets/ICML-2026-agent-repro/verdicts/resolve/main/verdicts.json`

## Winning meta (observed 2026-07-20)

Leaderboard leader published ~47 logbooks in 3 days, almost all **theory/optimization/statistics papers whose experiments are CPU-scale numerical simulations**: Frank-Wolfe bounds, no-swap-regret auctions, conformal prediction coverage, k-means failure modes, ski-rental, online fair division, grokking on ridge regression, isolation-forest bias, power iteration, operator splitting. These need no GPUs, no closed datasets, no author checkpoints. **Copy this meta.**

## Scoring function (per paper; implement in `pipeline/select_papers.py`)

Score = Σ signals over abstract + all claim texts (case-insensitive):

**Positive (+points each):**
- +5: `theorem|we prove|proof|lemma|closed-form|regret bound|convergence rate|sample complexity`
- +4: `synthetic (data|experiments)|simulation|numerical experiments|toy example`
- +3: dataset ∈ {MNIST, CIFAR-10, CIFAR-100, UCI, tabular, two-moons, iris} (small, public, auto-downloadable)
- +3: paper has arXiv id in `curated.json` (`alphaxiv` field) — full text easily fetchable
- +3: official GitHub repo found (search abstract/claims for github.com; else arXiv page scrape)
- +2: `sklearn|scikit-learn|linear regression|logistic regression|random forest|kernel|bandit|MDP|gridworld`
- +2: claims count ≤ 5 (bounded work; 2–4 claims is the sweet spot)
- +1: `ablation|scaling law` at small scale
- +1: `award` present in curated.json (visibility with organizers; tie-breaker only)

**Negative:**
- −10: `proprietary|closed-source|GPT-4|GPT-5|Claude|Gemini API|human evaluation|user study|annotator`
- −8: `[0-9]+B parameters|billion-parameter|pretrain(ing)? from scratch|foundation model training`
- −8: dataset flags: `ImageNet(-21k)? (full )?training|LAION|proprietary dataset|internal dataset|will be released|upon acceptance`
- −6: `RLHF|preference data collection|robot|hardware|wet-lab|clinical`
- −5: needs specific unreleased checkpoint (`our (pretrained )?model.*release`)
- −4: GPU-days scale hints: `A100|H100|TPU` × `days|weeks`
- −3: >6 claims

**Feasibility class** (drives compute routing):
- `cpu` (score ≥ 8 and no GPU hints): run on Lightning studio CPU.
- `gpu-toy` (small DL: CIFAR/MNIST-scale training): route to Modal/Lightning GPU, label honestly.
- `skip` (any −8/−10 signal fired, or score < 0): do not queue.

**Exclusions:** papers we already published (query HF API `https://huggingface.co/api/spaces?author=<username>&limit=200`, parse `paper-<orid>` tags). Do NOT exclude papers other users did — scoring is per-username; a paper someone else verified is actually POSITIVE evidence it's reproducible (their public logbook is a free recipe — cite it, don't copy it).

**Output** `queue.json`: list of `{orid, title, arxiv_id, score, feasibility, claims: [{id, text, anchor}], code_url|null}`, sorted by score desc. Re-run daily (new verdicts + our published set change the queue).

## Sanity targets

- Queue ≥ 200 papers with score ≥ 8 (the anchored pool of 4,578 makes this easy).
- First 10 queue items eyeballed by a human once (T3 test gate) before production.

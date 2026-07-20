# Required Logbook Format (from official `scripts/validate_icml_logbook.py`)

Download the official scripts and ALWAYS validate before publishing:

```
curl -LO https://huggingface.co/spaces/ICML-2026-agent-repro/challenge/raw/main/scripts/scaffold_icml_logbook.py
curl -LO https://huggingface.co/spaces/ICML-2026-agent-repro/challenge/raw/main/scripts/validate_icml_logbook.py
python validate_icml_logbook.py --space <username>/<repro-slug>   # exit 0 required to publish
```

## Hard validation rules (exit 1 if violated)

1. **Metadata tags** must include `"icml2026-repro"` AND at least one `"paper-<openreview-id>"`.
2. **Space slug** must start with `repro-` and must NOT resemble a raw OpenReview id (8–12 alphanumerics). Pattern used by scaffold: `repro-<slugified-title>` (lowercase, non-alphanumerics → hyphens, max 96 chars).
3. **Index page**: heading exactly `# Reproduction: <paper title>` (case-insensitive match) and a link to `huggingface.co/papers/...` or `openreview.net/...`.
4. **Table of contents** on index must list `#/<slug>` links matching sidebar pages EXACTLY, non-empty, ordered: first `executive-summary`, middle pages matching `claim-\d+`, last `conclusion`.
5. **executive-summary page**: must contain a **pinned markdown cell titled "Executive summary"** AND a **pinned figure cell referencing `poster_embed.html`**.
6. **conclusion page**: must include an **artifact-type cell** (the reproduction bundle).
7. Warning (not fatal): logbook should contain HF URLs, GitHub repos, or artifact cells somewhere.

## Metadata template

```python
meta = lb.read_metadata(proj)
meta["tags"] = ["icml2026-repro", f"paper-{orid}"]
meta["paper"] = {"arxiv_id": arxiv_id}          # when known
meta["space_id"] = f"{username}/{repro_slug}"
lb.write_metadata(proj, meta)
```

## Content template (what the judge + organizers want; from PROMPT.md, FAQ, and top logbooks)

- **Index**: paper link + assets table (bundle, key artifacts).
- **Executive summary**: 3–5 sentences, OUTCOME FIRST ("We verified 3/4 claims at full scale…"), then a scope table: GPU hours, wall time, feasibility per claim; plus the pinned poster figure.
- **Claim pages** (`claim-1` … `claim-N`), each with:
  - The claim quoted/paraphrased with paper section reference (use `claims_anchored.json` anchors).
  - Setup: environment, hardware (document ALL compute infrastructure used — required), data, code provenance (prefer authors' official code — required).
  - Runs: use `trackio logbook run` so command/output/exit-code/duration are captured.
  - Results: paper's number vs. reproduced number in a table + deviation; figures where useful.
  - Verdict sentence: verified / falsified / toy (state scale reductions explicitly) / inconclusive (state exact blocker).
- **Conclusion**: 3-paragraph summary (paper contribution → methodology → findings), rerun instructions, and the reproduction-bundle artifact cell (scripts, configs, metrics, logs, plots; EXCLUDE venvs, caches, secrets).
- Log concluded work, not every command — "signal, not noise".
- If substituting a proprietary model/API with an open one: document which replaced which, why comparable, expected effect (explicitly allowed by FAQ).

## Publish flow (deterministic; done by `pipeline/build_logbook.py`, not by the LLM)

```python
proj = lb.create_logbook(title=f"Reproduction: {paper_title}", space_id=f"{username}/{slug}")
# ... pages + cells ...
lb.write_site_files(proj)
# subprocess: python validate_icml_logbook.py  → must exit 0
url = lb.publish(space_id=f"{username}/{slug}", hf_token=os.environ["HF_TOKEN"])
```

Limits: **max 20 Space publishes per day**; **one logbook per paper per username** — if a logbook already exists for that paper, UPDATE it (`trackio logbook sync`), never create a second.

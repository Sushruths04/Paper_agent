# Trackio Logbook API Cheat Sheet (verified on trackio 0.31.5, 2026-07-20)

Install: `pip install --upgrade trackio` (competition requires latest).
Import: `from trackio import logbook as lb`

All functions take `proj: Path` = the project directory returned by `create_logbook` (or found via `lb.find_project_dir()` / `lb.require_project_dir()` from CWD).

## Python API (exact signatures, introspected — do not guess others)

```python
lb.create_logbook(title: str | None = None, space_id: str | None = None, emoji: str = "🎯") -> Path
lb.ensure_page(proj, title_or_slug: str, status: str | None = None) -> str   # returns page slug
lb.add_markdown_cell(proj, page_slug: str, body: str, title: str | None = None) -> None
lb.add_code_cell(proj, page_slug: str, output: str, title: str | None = None,
                 code_paths: list[str] | None = None, code_text: str | None = None,
                 language: str | None = None) -> None
lb.add_run_cell(proj, page_slug: str, command: list[str], output: str, exit_code: int,
                duration_s: float, code_paths: list[str], title: str | None = None,
                artifact_note: str | None = None) -> None
lb.run_and_log(proj, command: list[str], page: str | None = None, title: str | None = None,
               capture_artifacts: bool = True) -> int   # runs the command AND logs it; returns exit code
lb.add_artifact_cell(proj, page_slug: str, qualified_name: str, size: int | None = None,
                     title: str | None = None, artifact_type: str | None = None) -> None
lb.add_path_artifact_cell(proj, page_slug: str, path: str, size: int,
                          artifact_type: str | None = None, title: str | None = None) -> None
lb.add_figure_cell(proj, page_slug: str, html: str | None = None, raw: str | None = None,
                   title: str | None = None, image: str | Path | None = None) -> None
lb.add_dashboard_cell(proj, page_slug: str, project: str, space_id: str | None = None,
                      title: str | None = None) -> None
lb.set_cell_pinned(proj, cell_id: str, *, pinned: bool = True, page: str | None = None) -> dict
lb.set_page_status(proj, slug: str, status: str) -> None
lb.last_cell_id(proj, page: str | None = None) -> str | None
lb.read_metadata(proj) -> dict
lb.write_metadata(proj, metadata: dict) -> None
lb.write_site_files(proj) -> dict        # finalize static site files; call before publish
lb.build_manifest(proj) -> dict
lb.publish(space_id: str | None = None, hf_token: str | None = None, private: bool = False) -> str
lb.list_pages(proj); lb.read_logbook(...); lb.read_page_outline(...)
```

Cell types: `{'code', 'markdown', 'figure', 'dashboard', 'artifact'}`

## CLI (equivalent; useful inside REPRODUCE phase)

```
trackio logbook open                  # start/attach logbook in this directory
trackio logbook page <name>           # create/select page, make it default target
trackio logbook run -- <cmd ...>      # run command; auto-log command, scripts, output, exit code
trackio logbook cell ...              # append a typed cell
trackio logbook read ...              # agent-friendly read of pages/cells
trackio logbook pin ...               # pin/unpin a cell (surfaces on intro)
trackio logbook serve                 # local preview
trackio logbook publish               # publish to static HF Space (enables auto-sync)
trackio logbook sync                  # push local edits after first publish
```

`trackio logbook run` auto-captures generated artifacts (`.pt`, `.safetensors`, `.parquet`, images, …) — prefer it over bare `python script.py` for every experiment execution.

## Auth

`HF_TOKEN` env var (write-scoped token) must be set for `publish`/`sync`. Never commit or upload the token.

## Gotchas

- Windows console: set `PYTHONIOENCODING=utf-8` (default emoji `🎯` breaks cp1252 printing).
- First `publish` creates the Space and converts artifacts to Bucket URLs; later edits use `sync`.
- Space naming/metadata rules are in `reference/logbook_format.md` — the validator enforces them.

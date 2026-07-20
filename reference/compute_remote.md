# Remote Compute & Deployment (nothing runs on the user's PC)

## Topology

```
GitHub repo (source of truth: code, prompts, state snapshots)
   │  clone/push
Lightning AI Studio (free tier) ── always-on host
   ├─ runs pipeline/orchestrator.py under tmux
   ├─ runs Claude Code headless (`claude -p`) for LLM phases
   ├─ runs CPU experiments directly (feasibility class `cpu`)
   └─ submits GPU jobs to Modal (feasibility class `gpu-toy`)
Modal (free ~$30/month credits) ── ephemeral GPU jobs (T4/A10G), artifacts pulled back
Hugging Face Hub ── published logbook Spaces (outputs)
```

## Lightning AI Studio setup (one-time, ~15 min)

1. Sign in at lightning.ai → New Studio (CPU, free tier; studio persists files between sessions).
2. In the studio terminal:
   ```bash
   git clone <GITHUB_REPO_URL> factory && cd factory
   python -m venv .venv && source .venv/bin/activate
   pip install --upgrade trackio huggingface_hub modal requests
   curl -fsSL https://claude.ai/install.sh | bash        # Claude Code CLI
   ```
3. Secrets — use Lightning's env-secrets UI (never commit):
   - `ANTHROPIC_API_KEY` (executor model)
   - `HF_TOKEN` (WRITE-scoped HF token)
   - `MODAL_TOKEN_ID` / `MODAL_TOKEN_SECRET` (`modal token new` once, interactive)
4. Model config for cost control: executor phases run `claude -p --model claude-haiku-4-5-20251001`; AUDIT phase runs `--model claude-sonnet-5`.
5. Start: `tmux new -s factory` → `python pipeline/orchestrator.py --max-parallel 2` → detach (`Ctrl-b d`). Reattach anytime with `tmux attach -t factory`.
6. Keep-alive: free studios sleep after inactivity; restart is fine — the orchestrator resumes from `workspace/*/state.json`. Optionally `git push` state snapshots hourly (orchestrator does this) so any new studio can resume.

## Modal GPU jobs (`pipeline/modal_runner.py`)

```python
import modal
app = modal.App("icml-repro")
image = (modal.Image.debian_slim()
         .pip_install("torch", "torchvision", "numpy", "scikit-learn", "matplotlib", "pandas"))

@app.function(image=image, gpu="T4", timeout=7200,
              volumes={"/artifacts": modal.Volume.from_name("repro-artifacts", create_if_missing=True)})
def run_experiment(script: str, args: list[str]) -> dict:
    import subprocess, pathlib, time
    pathlib.Path("/tmp/exp.py").write_text(script)
    t0 = time.time()
    p = subprocess.run(["python", "/tmp/exp.py", *args, "--out", "/artifacts"],
                       capture_output=True, text=True, timeout=7000)
    return {"exit_code": p.returncode, "stdout": p.stdout[-20000:],
            "stderr": p.stderr[-20000:], "duration_s": time.time() - t0}
```
Invoke from orchestrator: `modal run pipeline/modal_runner.py::run_experiment --script ... --args ...`, then `modal volume get repro-artifacts <path>` to pull artifacts for the logbook. GPU budget cap: **2 GPU-hours per paper**, tracked in `factory_state.json`; prefer T4 (cheapest); one paper's GPU work at a time.

Experiment scripts must accept `--out DIR` for artifacts and `--scale {full,toy}` where relevant, and print final metrics as a single JSON line prefixed `METRICS: ` (the orchestrator and logbook builder parse this).

## Fallbacks

- Modal credits exhausted → Lightning free GPU hours (switch adapter), else demote paper to `cpu`-only claims or `toy` via smaller config.
- Lightning studio unavailable → any Linux box with the same setup works; state resumes from GitHub.

## Cost budget (fits $20–50)

| Item | Est. |
|---|---|
| Haiku 4.5 phases (INGEST/PLAN/REPRODUCE/LOGBOOK), ~40 papers | ~$12–25 |
| Sonnet AUDIT, 1–2 calls/paper | ~$6–12 |
| Modal GPU | $0 (free credits) |
| Lightning studio | $0 (free tier) |
| HF hosting | $0 (static Spaces) |
Orchestrator enforces `--budget-usd` hard cap via API usage tracking; halts new papers at 90% budget.

import json
import subprocess
from pathlib import Path
from pipeline.schemas import validate_phase_output

ROOT = Path(__file__).resolve().parent.parent

PHASE_FILES = {
    "ingest": ("P2_INGEST.md", "paper_brief.json"),
    "plan": ("P3_PLAN.md", "experiment_plan.json"),
    "reproduce": ("P4_REPRODUCE.md", "results.json"),
    "logbook": ("P5_LOGBOOK.md", "logbook_content.json"),
    "audit": ("P6_AUDIT.md", "audit.json"),
}


def _default_cmd(prompt, model):
    return [
        "claude", "-p", prompt,
        "--model", model,
        "--allowedTools", "Bash,Read,Write,Edit,Glob,Grep,WebFetch",
        "--max-turns", "80",
    ]


def run_phase(phase, workspace, model, timeout_s, claude_cmd=None):
    prompt_file, out_file = PHASE_FILES[phase]
    workspace = Path(workspace)

    base = (
        (ROOT / "prompts" / "SYSTEM_EXECUTOR.md").read_text(encoding="utf-8")
        + "\n\n"
        + (ROOT / "prompts" / prompt_file).read_text(encoding="utf-8")
    )

    extra = ""
    for _attempt in range(2):
        cmd = claude_cmd or _default_cmd(base + extra, model)
        try:
            subprocess.run(
                cmd, cwd=workspace, timeout=timeout_s,
                capture_output=True, text=True,
            )
        except subprocess.TimeoutExpired:
            pass

        out_path = workspace / out_file
        if not out_path.exists():
            extra = "\n\nPREVIOUS ATTEMPT WROTE NO OUTPUT FILE. You MUST write " + out_file
            continue

        try:
            data = json.loads(out_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            extra = f"\n\nPREVIOUS OUTPUT WAS INVALID JSON ({e}). Rewrite {out_file} as valid JSON."
            continue

        problems = validate_phase_output(phase, data)
        if not problems:
            return data

        extra = "\n\nPREVIOUS OUTPUT FAILED VALIDATION:\n- " + "\n- ".join(problems)

    return {"status": "failed", "reason": f"no valid {out_file} output after retry"}

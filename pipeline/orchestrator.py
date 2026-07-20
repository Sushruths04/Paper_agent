import argparse
import concurrent.futures
import datetime
import json
import os
import subprocess
import time
from pathlib import Path

from pipeline.claude_phase import run_phase
from pipeline.build_logbook import build

ROOT = Path(__file__).resolve().parent.parent

PHASE_ORDER = ["ingest", "plan", "reproduce", "logbook", "audit", "publish"]
MODELS = {"audit": "claude-sonnet-5"}
DEFAULT_MODEL = "claude-haiku-4-5-20251001"
TIMEOUTS = {"ingest": 900, "plan": 900, "reproduce": 5400, "logbook": 900, "audit": 600}

ESTIMATED_COST_PER_PAPER = 0.60
BUDGET_THRESHOLD = 0.9
DAILY_PUBLISH_CAP = 15


def load_state(workspace):
    state_file = workspace / "state.json"
    if state_file.exists():
        return json.loads(state_file.read_text(encoding="utf-8"))
    return {"phase": "ingest", "history": [], "reason": None}


def save_state(workspace, state):
    state_file = workspace / "state.json"
    state_file.write_text(json.dumps(state, indent=2), encoding="utf-8")


def advance(state, workspace, next_phase):
    state["history"].append({
        "phase": state["phase"],
        "timestamp": datetime.datetime.now().isoformat(),
        "action": f"advancing to {next_phase}",
    })
    state["phase"] = next_phase
    save_state(workspace, state)


def skip(state, workspace, reason):
    state["history"].append({
        "phase": state["phase"],
        "timestamp": datetime.datetime.now().isoformat(),
        "action": f"skipped: {reason}",
    })
    state["phase"] = "skipped"
    state["reason"] = reason
    save_state(workspace, state)


def load_factory_state(root):
    fs_file = root / "factory_state.json"
    if fs_file.exists():
        return json.loads(fs_file.read_text(encoding="utf-8"))
    return {"published_today": {}, "spend_usd": 0, "published_orids": [], "needs_human": []}


def save_factory_state(root, fs):
    fs_file = root / "factory_state.json"
    fs_file.write_text(json.dumps(fs, indent=2), encoding="utf-8")


def can_publish_today(root):
    fs = load_factory_state(root)
    today = datetime.date.today().isoformat()
    count = fs.get("published_today", {}).get(today, 0)
    return count < DAILY_PUBLISH_CAP


def record_publish(root, orid):
    fs = load_factory_state(root)
    today = datetime.date.today().isoformat()
    fs.setdefault("published_today", {})[today] = fs.get("published_today", {}).get(today, 0) + 1
    fs.setdefault("published_orids", []).append(orid)
    save_factory_state(root, fs)


def build_and_publish(workspace, username, dry_run=False):
    content = json.loads((workspace / "logbook_content.json").read_text(encoding="utf-8"))
    results = json.loads((workspace / "results.json").read_text(encoding="utf-8"))

    build(workspace, content, results, username)

    validator = ROOT / "data" / "validate_icml_logbook.py"
    if validator.exists():
        result = subprocess.run(
            ["python", str(validator), "--space", f"{username}/{content.get('slug', 'unknown')}"],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            raise RuntimeError(f"Validator failed: {result.stderr}")

    if dry_run:
        return "dry-run"

    try:
        import trackio
        trackio.login()
        space_id = f"{username}/{content.get('slug', 'unknown')}"
        trackio.push(space_id)
        return f"https://huggingface.co/spaces/{space_id}"
    except Exception as e:
        raise RuntimeError(f"Publish failed: {e}")


def estimate_cost(phase):
    if phase == "audit":
        return 0.25
    return 0.60 / 5


def process_paper(entry, root, username, dry_run):
    ws = root / "workspace" / entry["orid"]
    ws.mkdir(parents=True, exist_ok=True)
    (ws / "input.json").write_text(json.dumps(entry), encoding="utf-8")

    state = load_state(ws)

    while state["phase"] not in ("done", "skipped"):
        phase = state["phase"]

        if phase == "publish":
            if not can_publish_today(root):
                return
            try:
                url = build_and_publish(ws, username, dry_run)
                record_publish(root, entry["orid"])
                advance(state, ws, "done")
                break
            except Exception as e:
                skip(state, ws, f"publish failed: {e}")
                break

        fs = load_factory_state(root)
        if fs.get("spend_usd", 0) >= BUDGET_THRESHOLD * 40:
            skip(state, ws, "budget exceeded")
            break

        model = MODELS.get(phase, DEFAULT_MODEL)
        timeout = TIMEOUTS.get(phase, 900)

        out = run_phase(phase, ws, model, timeout)

        if out.get("status") == "failed":
            skip(state, ws, out.get("reason", f"{phase} failed"))
            break

        fs["spend_usd"] = fs.get("spend_usd", 0) + estimate_cost(phase)
        save_factory_state(root, fs)

        if phase == "audit":
            d = out.get("decision", "abandon")
            if d == "abandon":
                skip(state, ws, "audit: predicted 0 points")
                break
            if d == "revise" and not state.get("revised"):
                state["revised"] = True
                state["phase"] = "logbook"
                save_state(ws, state)
                continue
            if d == "rerun" and not state.get("rerun"):
                state["rerun"] = True
                state["phase"] = "reproduce"
                save_state(ws, state)
                continue

        next_idx = PHASE_ORDER.index(phase) + 1
        if next_idx < len(PHASE_ORDER):
            advance(state, ws, PHASE_ORDER[next_idx])
        else:
            advance(state, ws, "done")
            break

    return state


def main(args=None):
    parser = argparse.ArgumentParser(description="Paper Factory Orchestrator")
    parser.add_argument("--queue", required=True, help="Path to queue.json")
    parser.add_argument("--root", default=".", help="Root directory")
    parser.add_argument("--max-papers", type=int, default=1, help="Max papers to process")
    parser.add_argument("--max-parallel", type=int, default=1, help="Max parallel workers")
    parser.add_argument("--budget-usd", type=float, default=40, help="Budget cap in USD")
    parser.add_argument("--dry-run", action="store_true", help="Skip actual publishing")
    parser.add_argument("--dry-run-select", action="store_true", help="Skip HF published-orids lookup")
    parsed = parser.parse_args(args)

    root = Path(parsed.root).resolve()
    queue = json.loads(open(parsed.queue, encoding="utf-8").read())

    fs = load_factory_state(root)
    fs["budget_usd"] = parsed.budget_usd
    save_factory_state(root, fs)

    processed = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=parsed.max_parallel) as executor:
        futures = {}
        for entry in queue:
            if processed >= parsed.max_papers:
                break

            orid = entry["orid"]
            if orid in fs.get("published_orids", []):
                continue

            ws = root / "workspace" / orid
            if ws.exists() and (ws / "state.json").exists():
                state = load_state(ws)
                if state["phase"] in ("done", "skipped"):
                    continue

            future = executor.submit(process_paper, entry, root, "sushruths04", parsed.dry_run)
            futures[future] = orid
            processed += 1

        for future in concurrent.futures.as_completed(futures):
            orid = futures[future]
            try:
                result = future.result()
                print(f"Completed {orid}: {result.get('phase', 'unknown')}")
            except Exception as e:
                print(f"Failed {orid}: {e}")


if __name__ == "__main__":
    main()

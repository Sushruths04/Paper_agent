def validate_phase_output(phase, data):
    if not isinstance(data, dict):
        return [f"Expected dict, got {type(data).__name__}"]

    if data.get("status") == "failed":
        return [] if data.get("reason") else ["Failed status requires 'reason' field"]

    if phase == "ingest":
        return _validate_ingest(data)
    elif phase == "plan":
        return _validate_plan(data)
    elif phase == "reproduce":
        return _validate_reproduce(data)
    elif phase == "logbook":
        return _validate_logbook(data)
    elif phase == "audit":
        return _validate_audit(data)
    return [f"Unknown phase: {phase}"]


def _validate_ingest(data):
    problems = []
    required = {"orid": str, "title": str}
    for field, typ in required.items():
        if field not in data:
            problems.append(f"Missing required field: {field}")
        elif not isinstance(data[field], typ):
            problems.append(f"Field '{field}' must be {typ.__name__}")

    if "claims" in data and isinstance(data["claims"], list):
        for i, claim in enumerate(data["claims"]):
            if "id" not in claim:
                problems.append(f"Claim {i}: missing 'id'")
            if "feasibility" not in claim:
                problems.append(f"Claim {i}: missing 'feasibility'")
            elif claim["feasibility"] not in ["cpu-full", "gpu-full", "toy", "blocked"]:
                problems.append(f"Claim {i}: invalid feasibility '{claim['feasibility']}'")
    return problems


def _validate_plan(data):
    problems = []
    if "claims" in data and isinstance(data["claims"], list):
        for i, claim in enumerate(data["claims"]):
            if "id" not in claim:
                problems.append(f"Claim {i}: missing 'id'")
            if "approach" not in claim:
                problems.append(f"Claim {i}: missing 'approach'")
            elif claim["approach"] not in ["official-code", "reimplement"]:
                problems.append(f"Claim {i}: invalid approach '{claim['approach']}'")
            if "scripts" not in claim or not isinstance(claim.get("scripts"), list):
                problems.append(f"Claim {i}: missing or invalid 'scripts'")
    return problems


def _validate_reproduce(data):
    problems = []
    if "claims" in data and isinstance(data["claims"], list):
        for i, claim in enumerate(data["claims"]):
            if "id" not in claim:
                problems.append(f"Claim {i}: missing 'id'")
            if "outcome" not in claim:
                problems.append(f"Claim {i}: missing 'outcome'")
            elif claim["outcome"] not in ["verified", "falsified", "toy", "inconclusive"]:
                problems.append(f"Claim {i}: invalid outcome '{claim['outcome']}'")
            if "runs" not in claim or not isinstance(claim.get("runs"), list):
                problems.append(f"Claim {i}: missing or invalid 'runs'")
    return problems


def _validate_logbook(data):
    problems = []
    required = ["title", "executive_summary", "claims", "conclusion"]
    for field in required:
        if field not in data:
            problems.append(f"Missing required field: {field}")

    if "claims" in data and isinstance(data["claims"], list):
        for i, claim in enumerate(data["claims"]):
            if "id" not in claim:
                problems.append(f"Claim {i}: missing 'id'")
            if "sections" not in claim:
                problems.append(f"Claim {i}: missing 'sections'")
            else:
                for section in ["claim", "setup", "results", "verdict"]:
                    if section not in claim["sections"]:
                        problems.append(f"Claim {i}: missing section '{section}'")
    return problems


def _validate_audit(data):
    problems = []
    if "decision" not in data:
        problems.append("Missing 'decision' field")
    elif data["decision"] not in ["publish", "revise", "rerun", "abandon"]:
        problems.append(f"Invalid decision: {data['decision']}")

    if "per_claim" in data and isinstance(data["per_claim"], list):
        for i, claim in enumerate(data["per_claim"]):
            if "id" not in claim:
                problems.append(f"Per-claim {i}: missing 'id'")
            if "predicted_verdict" not in claim:
                problems.append(f"Per-claim {i}: missing 'predicted_verdict'")
            elif claim["predicted_verdict"] not in ["verified", "falsified", "toy", "inconclusive"]:
                problems.append(f"Per-claim {i}: invalid predicted_verdict")
            if "points" not in claim:
                problems.append(f"Per-claim {i}: missing 'points'")
            elif claim["points"] not in [0, 1, 2]:
                problems.append(f"Per-claim {i}: invalid points {claim['points']}")
    return problems

import argparse
import json
import re
import sys
import requests

POS = [(5, r"theorem|we prove|proof|lemma|closed-form|regret bound|convergence rate|sample complexity"),
       (4, r"synthetic (data|experiments)|simulation|numerical experiments|toy example"),
       (3, r"\bMNIST\b|CIFAR-10|CIFAR-100|\bUCI\b|tabular|two-moons|\biris\b"),
       (2, r"sklearn|scikit-learn|linear regression|logistic regression|random forest|kernel|bandit|\bMDP\b|gridworld"),
       (1, r"ablation|scaling law")]

NEG = [(-10, r"proprietary|closed-source|GPT-4|GPT-5|Claude|Gemini API|human evaluation|user study|annotator"),
       (-8, r"\d+B parameters|billion-parameter|pretrain(ing)? from scratch|foundation model training"),
       (-8, r"ImageNet(-21k)? (full )?training|LAION|proprietary dataset|internal dataset|will be released|upon acceptance"),
       (-6, r"RLHF|preference data collection|robot|hardware|wet-lab|clinical"),
       (-4, r"(A100|H100|TPU).{0,40}(days|weeks)")]

GPU_HINT = r"train|epoch|fine-tun|neural|transformer|diffusion"


def score_paper(entry, curated_orids=frozenset(), code_url=None):
    text = " ".join(c["text"] for c in entry["claims"]) + " " + entry.get("title", "")
    score, hard_skip = 0, False

    for pts, pat in POS:
        if re.search(pat, text, re.I):
            score += pts

    for pts, pat in NEG:
        if re.search(pat, text, re.I):
            score += pts
            if pts <= -8:
                hard_skip = True

    if entry.get("arxiv_id"):
        score += 3
    if code_url:
        score += 3
    if len(entry["claims"]) <= 5:
        score += 2
    elif len(entry["claims"]) > 6:
        score -= 3

    if hard_skip or score < 0:
        return score, "skip"
    if score >= 8 and not re.search(GPU_HINT, text, re.I):
        return score, "cpu"
    if score >= 8:
        return score, "gpu-toy"
    return score, "skip"


def published_orids_for(author):
    r = requests.get(
        f"https://huggingface.co/api/spaces?author={author}&limit=200",
        timeout=30,
    )
    out = set()
    for s in r.json():
        for t in s.get("tags", []):
            if t.startswith("paper-"):
                out.add(t[len("paper-"):])
    return out


def build_queue(claims, curated, published_orids):
    cur = {c["orid"] for c in curated}
    q = []
    for orid, entry in claims.items():
        if orid in published_orids:
            continue
        score, feas = score_paper(entry, cur, entry.get("code_url"))
        if orid in cur:
            score += 3
        if feas == "skip":
            continue
        q.append({
            "orid": orid,
            "title": entry["title"],
            "arxiv_id": entry.get("arxiv_id"),
            "score": score,
            "feasibility": feas,
            "claims": entry["claims"],
            "code_url": entry.get("code_url"),
        })
    return sorted(q, key=lambda e: -e["score"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Paper selector")
    parser.add_argument("--claims", required=True, help="Path to claims_anchored.json")
    parser.add_argument("--curated", required=True, help="Path to curated.json")
    parser.add_argument("--out", required=True, help="Output queue.json path")
    parser.add_argument("--published-author", help="HF username to check existing papers")
    args = parser.parse_args()

    claims = json.loads(open(args.claims, encoding="utf-8").read())
    curated = json.loads(open(args.curated, encoding="utf-8").read())

    if args.published_author:
        published = published_orids_for(args.published_author)
        print(f"Found {len(published)} published papers for {args.published_author}")
    else:
        published = set()

    queue = build_queue(claims, curated, published)
    open(args.out, "w", encoding="utf-8").write(json.dumps(queue, indent=2))
    print(f"Queue written: {len(queue)} papers to {args.out}")

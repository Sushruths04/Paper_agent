import json
import pathlib
from pipeline.select_papers import score_paper, build_queue

FIX = pathlib.Path(__file__).parent / "fixtures"
CLAIMS = json.loads((FIX / "mini_claims_anchored.json").read_text())
CURATED = json.loads((FIX / "mini_curated.json").read_text())


def test_theory_paper_scores_high_cpu():
    score, feas = score_paper(CLAIMS["FAKE0001"], {"FAKE0001"}, None)
    assert score >= 8 and feas == "cpu"


def test_frontier_paper_skipped():
    score, feas = score_paper(CLAIMS["FAKE0002"], set(), None)
    assert feas == "skip"


def test_build_queue_orders_and_excludes():
    q = build_queue(CLAIMS, CURATED, published_orids=set())
    assert [e["orid"] for e in q] == ["FAKE0001"]
    assert build_queue(CLAIMS, CURATED, {"FAKE0001"}) == []

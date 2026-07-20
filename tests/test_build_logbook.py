from pipeline.build_logbook import repro_slug, make_poster_html


def test_repro_slug_rules():
    s = repro_slug("Reproduction: Convergence of Toy GD (v2)!")
    assert s.startswith("repro-") and len(s) <= 96
    assert s == "repro-convergence-of-toy-gd-v2"


def test_poster_html_contains_headline():
    h = make_poster_html({"headline": "2/3 verified", "bullets": ["a"], "figure_artifact": None})
    assert "2/3 verified" in h and "<html" not in h.lower()

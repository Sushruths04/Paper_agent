import json
import os
import re
import shutil
from pathlib import Path


def repro_slug(title):
    slug = re.sub(r"^Reproduction:\s*", "", title)
    slug = slug.lower()
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    slug = slug.strip("-")
    slug = "repro-" + slug
    if len(slug) > 96:
        slug = slug[:96].rstrip("-")
    return slug


def make_poster_html(poster):
    headline = poster.get("headline", "")
    bullets = poster.get("bullets", [])
    figure_artifact = poster.get("figure_artifact")

    html = f"<h1>{headline}</h1>\n<ul>\n"
    for b in bullets:
        html += f"  <li>{b}</li>\n"
    html += "</ul>\n"
    if figure_artifact:
        html += f'<img src="{figure_artifact}">\n'
    return html


def make_bundle(workspace, includes):
    workspace = Path(workspace)
    bundle_dir = workspace / "bundle"
    bundle_dir.mkdir(exist_ok=True)

    temp_dir = workspace / "_bundle_temp"
    if temp_dir.exists():
        shutil.rmtree(temp_dir)
    temp_dir.mkdir()

    for item in includes:
        src = workspace / item
        if src.exists():
            if src.is_dir():
                shutil.copytree(src, temp_dir / item, ignore=shutil.ignore_patterns(
                    ".venv", "__pycache__", ".git", ".env", "*.pyc"
                ))
            else:
                shutil.copy2(src, temp_dir / item)

    archive_path = bundle_dir / "repro_bundle.zip"
    shutil.make_archive(str(bundle_dir / "repro_bundle"), "zip", temp_dir)
    shutil.rmtree(temp_dir)
    return archive_path


def build(workspace, content, results, username):
    import trackio

    workspace = Path(workspace)
    os.chdir(workspace)

    slug = repro_slug(content["title"])
    space_id = f"{username}/{slug}"

    project = trackio.init_project(
        name=slug,
        metadata={
            "tags": ["icml2026-repro", f"paper-{content.get('orid', 'unknown')}"],
            "space_id": space_id,
            "title": f"Reproduction: {content['title']}",
        },
    )

    if results.get("arxiv_id") or content.get("arxiv_id"):
        arxiv_id = content.get("arxiv_id") or results.get("arxiv_id")
        project.metadata["paper"] = {"arxiv_id": arxiv_id}

    project.add_markdown("Executive summary", content["executive_summary"])

    poster_html = make_poster_html(content.get("poster", {}))
    poster_path = workspace / "poster_embed.html"
    poster_path.write_text(poster_html, encoding="utf-8")
    project.add_file("poster_embed.html", poster_html, title="Poster")

    for claim in content.get("claims", []):
        claim_title = claim.get("page_title", f"Claim {claim['id']}")
        sections = claim.get("sections", {})

        project.add_markdown(f"{claim_title} - Claim", sections.get("claim", ""))
        project.add_markdown(f"{claim_title} - Setup", sections.get("setup", ""))

        r = next((c for c in results.get("claims", []) if c["id"] == claim["id"]), None)
        if r:
            for run in r.get("runs", []):
                project.add_code(
                    f"{claim_title} - Run {run.get('script', 'unknown')}",
                    f"Exit code: {run.get('exit_code')}\n\n{json.dumps(run.get('metrics', {}), indent=2)}",
                )

        project.add_markdown(f"{claim_title} - Results", sections.get("results", ""))
        project.add_markdown(f"{claim_title} - Verdict", sections.get("verdict", ""))

    conclusion = content.get("conclusion", {})
    conclusion_text = "\n\n".join([
        conclusion.get("para_contribution", ""),
        conclusion.get("para_method", ""),
        conclusion.get("para_findings", ""),
        "## Rerun\n" + conclusion.get("rerun_instructions", ""),
    ])
    project.add_markdown("Conclusion", conclusion_text)

    bundle_path = make_bundle(workspace, conclusion.get("bundle_include", []))
    project.add_file(
        "repro_bundle.zip",
        bundle_path.read_bytes(),
        title="Reproduction bundle",
    )

    return workspace

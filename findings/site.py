"""Build the static site in `site/` from `data/findings.json` and the reports in `docs/`."""
from __future__ import annotations

import hashlib
import json
import re
import shutil

from .api import ROOT

SRC = ROOT / "findings" / "web"
OUT = ROOT / "site"
REPO = "https://github.com/aih/Crowther-vii-v-ix"

# (slug, Markdown source, PDF name, label in the site's navigation)
REPORTS = [
    ("report", "docs/report.md", "report.pdf", "Findings and purposes"),
    ("2000d-7", "docs/abrogation-2000d-7.md", "abrogation-2000d-7.pdf", "State immunity (§ 2000d-7)"),
    ("title-ix-901", "docs/title-ix-901.md", "title-ix-901.pdf", "Title IX, § 901"),
]


def route(slug: str) -> str:
    return "#/report" if slug == "report" else "#/report/" + slug


def _links(html: str) -> str:
    """Point links between the reports at the site's routes, and links into the repository at GitHub."""
    by_file = {src.split("/")[-1]: route(slug) for slug, src, _, _ in REPORTS}

    def fix(m: re.Match) -> str:
        href = m.group(1)
        name = href.split("/")[-1]
        if name in by_file and (not href.startswith("http") or href.startswith(REPO)):
            return f'href="{by_file[name]}"'
        if href.startswith(("http", "#", "mailto:")):
            return m.group(0)
        path = href.lstrip("./")
        kind = "tree" if path.endswith("/") else "blob"
        return f'href="{REPO}/{kind}/main/docs/{path}"'

    return re.sub(r'href="([^"]+)"', fix, html)


def report_html(src: str) -> str:
    import markdown
    return _links(markdown.markdown((ROOT / src).read_text(), extensions=["tables"]))


def build() -> None:
    data = json.loads((ROOT / "data" / "findings.json").read_text())
    OUT.mkdir(exist_ok=True)
    for f in SRC.iterdir():
        if f.is_file():
            shutil.copy(f, OUT / f.name)
    (OUT / "data.js").write_text("window.FINDINGS = " + json.dumps(data, ensure_ascii=False) + ";\n")
    (OUT / ".nojekyll").write_text("")
    reports = {}
    for slug, src, pdf, label in REPORTS:
        if (ROOT / src).exists():
            reports[slug] = {"html": report_html(src), "pdf": pdf, "label": label, "route": route(slug)}
    (OUT / "report.js").write_text("window.REPORTS = " + json.dumps(reports, ensure_ascii=False) + ";\n")
    stamp_assets()


def stamp_assets() -> None:
    """Add a content hash to each stylesheet and script `index.html` loads, so a browser
    holding an older copy fetches the new one after a deploy."""
    index = OUT / "index.html"
    text = index.read_text()
    for name in ("style.css", "data.js", "report.js", "app.js"):
        digest = hashlib.sha256((OUT / name).read_bytes()).hexdigest()[:10]
        text = re.sub(rf'(href|src)="{re.escape(name)}"', rf'\1="{name}?v={digest}"', text)
    index.write_text(text)

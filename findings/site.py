"""Build the static site in `site/` from `data/findings.json`."""
from __future__ import annotations

import json
import shutil

from .api import ROOT

SRC = ROOT / "findings" / "web"
OUT = ROOT / "site"


def build() -> None:
    data = json.loads((ROOT / "data" / "findings.json").read_text())
    OUT.mkdir(exist_ok=True)
    for f in SRC.iterdir():
        if f.is_file():
            shutil.copy(f, OUT / f.name)
    (OUT / "data.js").write_text("window.FINDINGS = " + json.dumps(data, ensure_ascii=False) + ";\n")
    (OUT / ".nojekyll").write_text("")
    report = ROOT / "docs" / "report.md"
    if report.exists():
        import markdown
        html = markdown.markdown(report.read_text(), extensions=["tables"])
        (OUT / "report.js").write_text("window.REPORT_HTML = " + json.dumps(html, ensure_ascii=False) + ";\n")

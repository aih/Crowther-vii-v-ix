"""Print each report in `docs/` to a PDF in `site/` with headless Chromium (Playwright).

The page is the report's HTML with the site's stylesheet, so the PDF matches the site's print
view. `FINDINGS_CHROMIUM` names a Chromium binary to use instead of Playwright's own.
"""
from __future__ import annotations

import base64
import html
import os
import re
import sys

from .site import OUT, REPORTS, ROOT, SRC, report_html


def inline_images(body: str) -> str:
    """Replace each local `<img src>` with a data URI: a page set by `set_content` cannot read files."""
    def data(m: re.Match) -> str:
        f = OUT / m.group(2)
        if not f.is_file():
            return m.group(0)
        return f'{m.group(1)}data:image/png;base64,{base64.b64encode(f.read_bytes()).decode()}"'
    return re.sub(r'(<img[^>]*?src=")([^":]+\.png)"', data, body)


def page(title: str, body: str) -> str:
    css = (SRC / "style.css").read_text()
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{html.escape(title)}</title>'
            f'<style>{css}</style></head><body><main><div class="report">{body}</div></main></body></html>')


def build() -> None:
    from playwright.sync_api import sync_playwright
    exe = os.environ.get("FINDINGS_CHROMIUM") or None
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=exe)
        tab = browser.new_page()
        for slug, src, pdf, label in REPORTS:
            if not (ROOT / src).exists():
                continue
            body = inline_images(report_html(src))
            first = (ROOT / src).read_text().splitlines()[0].lstrip("# ").strip()
            tab.set_content(page(first, body), wait_until="load")
            tab.emulate_media(media="print")
            tab.pdf(path=str(OUT / pdf), format="Letter", print_background=True,
                    margin={"top": "0.75in", "bottom": "0.75in", "left": "0.8in", "right": "0.8in"},
                    display_header_footer=True, header_template="<span></span>",
                    footer_template='<div style="font-size:8pt;width:100%;text-align:center;color:#555">'
                                    '<span class="pageNumber"></span> / <span class="totalPages"></span></div>')
            print(f"site/{pdf}", file=sys.stderr)
        browser.close()

"""`python3 -m findings run|merge|site|pdf|all`"""
from __future__ import annotations

import argparse
import sys

from .api import Client


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="findings")
    ap.add_argument("command", choices=["run", "merge", "site", "pdf", "all"])
    ap.add_argument("--offline", action="store_true", help="read only from data/cache")
    a = ap.parse_args(argv)
    if a.command in ("run", "all"):
        from .pipeline import run
        c = Client(offline=a.offline or None)
        d = run(c)
        print(f"{len(d['sections'])} Code sections, {len(d['laws'])} laws, {len(d['statements'])} statements, "
              f"{len(d['links'])} links; {c.fetched} fetched, {c.hits} from cache", file=sys.stderr)
        for line in d["log"]:
            print("  " + line, file=sys.stderr)
    if a.command in ("merge", "all"):
        from .review import merge
        merge()
    if a.command in ("site", "all"):
        from .site import build
        build()
    if a.command == "pdf":
        from .pdf import build as pdf
        pdf()

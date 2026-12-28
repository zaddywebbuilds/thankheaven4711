#!/usr/bin/env python3
"""
Fail if any page links to an internal URL that does not exist.

The post generator invents plausible-looking paths (/photos.html, /the-condo.html,
/blog/<something-that-sounds-right>.html). Those 404 silently and waste every
visitor who clicks them, so the daily workflow runs this before it commits.

    python scripts/check_links.py          # report and exit 1 on breakage
    python scripts/check_links.py --warn   # report only, always exit 0
"""

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent

# Paths served by the host rather than present as files.
ALLOW = {"/", "/blog/", "/sitemap.xml", "/robots.txt", "/CNAME"}
SKIP_PREFIXES = ("/assets/", "/chatbot/", "/preview/")


def pages():
    return sorted(REPO_ROOT.glob("*.html")) + sorted(REPO_ROOT.glob("blog/*.html"))


def main():
    warn_only = "--warn" in sys.argv

    known = {"/" + p.relative_to(REPO_ROOT).as_posix() for p in pages()} | ALLOW

    broken = {}
    for p in pages():
        text = p.read_text(encoding="utf-8")
        rel = p.relative_to(REPO_ROOT).as_posix()

        for href in sorted(set(re.findall(r'href="(/[^"#?]*)"', text))):
            if href in known or href.startswith(SKIP_PREFIXES):
                continue
            if (REPO_ROOT / href.lstrip("/")).exists():
                continue
            broken.setdefault(href, []).append(rel)

        # in-page anchors must exist on the page that uses them
        ids = set(re.findall(r'\bid="([^"]+)"', text))
        for frag in sorted(set(re.findall(r'href="#([^"]+)"', text))):
            if frag and frag not in ids:
                broken.setdefault("#" + frag, []).append(rel)

    if not broken:
        print(f"check_links: {len(pages())} pages, no broken internal links")
        return 0

    print(f"check_links: {len(broken)} broken target(s)\n")
    for href, where in sorted(broken.items(), key=lambda kv: -len(kv[1])):
        print(f"  {href}")
        for w in where[:6]:
            print(f"      {w}")
        if len(where) > 6:
            print(f"      ... and {len(where) - 6} more")
    return 0 if warn_only else 1


if __name__ == "__main__":
    sys.exit(main())

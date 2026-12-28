#!/usr/bin/env python3
"""
Rebuild sitemap.xml from the HTML actually present in the repo.

The old flow appended one <url> per generated post, and the daily workflow never
committed the file, so the sitemap drifted badly behind the blog. This rebuilds
the whole thing every run, so it cannot drift.

    python scripts/build_sitemap.py
"""

import re
import subprocess
from datetime import date, timezone, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
BASE_URL = "https://thankheaven4711maui.com"

# Pages that must never be indexed.
EXCLUDE = {
    "checkout.html",        # mock checkout, demo only
    "404.html",
}
EXCLUDE_PREFIXES = ("preview/", "google")   # preview builds, search-console verification

# priority + changefreq by path. First match wins.
RULES = [
    (r"^$",                                    "1.0", "weekly"),
    (r"^booking\.html$",                       "0.9", "weekly"),
    (r"^west-maui-oceanfront-condo-rental\.html$", "0.9", "weekly"),
    (r"^maui-sands-seaside-unit-711\.html$",   "0.8", "monthly"),
    (r"^honokowai-vacation-rental\.html$",     "0.8", "monthly"),
    (r"^(rooms|views|property|gallery)\.html$", "0.7", "monthly"),
    (r"^guide\.html$",                         "0.7", "monthly"),
    (r"^blog/$",                               "0.8", "daily"),
    (r"^blog/.+\.html$",                       "0.6", "monthly"),
]
DEFAULT = ("0.5", "monthly")


def rule_for(rel: str):
    for pattern, prio, freq in RULES:
        if re.match(pattern, rel):
            return prio, freq
    return DEFAULT


def git_lastmod(path: Path) -> str:
    """Last commit date for a file, falling back to mtime then today."""
    try:
        out = subprocess.run(
            ["git", "log", "-1", "--format=%cs", "--", str(path.relative_to(REPO_ROOT))],
            cwd=REPO_ROOT, capture_output=True, text=True, timeout=20,
        )
        stamp = out.stdout.strip()
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", stamp):
            return stamp
    except Exception:
        pass
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).date().isoformat()
    except Exception:
        return date.today().isoformat()


def collect():
    """Yield (loc, rel) for every indexable page."""
    pages = sorted(REPO_ROOT.glob("*.html")) + sorted(REPO_ROOT.glob("blog/*.html"))
    for p in pages:
        rel = p.relative_to(REPO_ROOT).as_posix()
        if rel in EXCLUDE or rel.startswith(EXCLUDE_PREFIXES):
            continue
        if rel == "index.html":
            yield f"{BASE_URL}/", "", p
        elif rel == "blog/index.html":
            yield f"{BASE_URL}/blog/", "blog/", p
        else:
            yield f"{BASE_URL}/{rel}", rel, p


def main():
    entries = []
    for loc, rel, path in collect():
        prio, freq = rule_for(rel)
        entries.append((loc, freq, prio, git_lastmod(path)))

    # money pages first, then the blog, so the important URLs lead the file
    entries.sort(key=lambda e: (-float(e[2]), e[0]))

    body = "\n".join(
        "  <url>\n"
        f"    <loc>{loc}</loc>\n"
        f"    <changefreq>{freq}</changefreq>\n"
        f"    <priority>{prio}</priority>\n"
        f"    <lastmod>{mod}</lastmod>\n"
        "  </url>"
        for loc, freq, prio, mod in entries
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{body}\n"
        "</urlset>\n"
    )
    (REPO_ROOT / "sitemap.xml").write_text(xml, encoding="utf-8")
    print(f"sitemap.xml rebuilt with {len(entries)} URLs")


if __name__ == "__main__":
    main()

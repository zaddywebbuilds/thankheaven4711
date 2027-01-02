#!/usr/bin/env python3
"""
Rewrite every photo count on the site from gallery.html's own <figure> entries.

The filter pills, the hero sentence and the per-room card labels were all
hardcoded and had drifted apart from the gallery well before any photos were
culled (the Grounds pill said 37 against 35 figures, Rainbows 26 against 24).
Deriving them means they cannot drift again.

    python scripts/sync_photo_counts.py
"""

import collections
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent

# which gallery categories make up each page's headline count
PAGE_GROUPS = {
    "rooms.html":    ["living", "bedroom", "kitchen", "bathroom", "lanai"],
    "views.html":    ["water", "rainbows", "sailboats", "evening", "local"],
    "property.html": ["grounds", "walkway", "birds", "geckos", "aerial"],
}


def counts():
    html = (REPO_ROOT / "gallery.html").read_text(encoding="utf-8")
    cats = re.findall(r'<figure class="gi"[^>]*data-cat="([^"]*)"', html)
    return collections.Counter(cats), len(cats)


def main():
    cat, total = counts()
    changed = []

    # --- gallery.html: pills, hero sentence, "All N photographs" link ---
    p = REPO_ROOT / "gallery.html"
    t = orig = p.read_text(encoding="utf-8")

    def pill(m):
        c = m.group("cat")
        n = total if c == "all" else cat.get(c, 0)
        return "%s<i>%d</i>" % (m.group("head"), n)

    t = re.sub(r'(?P<head><button class="gf[^"]*" data-cat="(?P<cat>[a-z]+)" type="button">[^<]*)<i>\d+</i>',
               pill, t)
    t = re.sub(r"\b\d+ pictures from the owner", "%d pictures from the owner" % total, t)
    t = re.sub(r"\b\d+ photographs (of Unit 711|from the owner)", lambda m: "%d photographs %s" % (total, m.group(1)), t)
    t = re.sub(r"All \d+ photographs", "All %d photographs" % total, t)
    t = re.sub(r'(<span id="gn">)\d+(</span>)', r"\g<1>%d\g<2>" % total, t)
    if t != orig:
        p.write_text(t, encoding="utf-8"); changed.append("gallery.html")

    # --- every page: card labels keyed to a gallery anchor ---
    for p in sorted(REPO_ROOT.glob("*.html")):
        t = orig = p.read_text(encoding="utf-8")

        def card(m):
            n = cat.get(m.group("cat"), 0)
            return "%s%d photographs</div>" % (m.group("head"), n)

        t = re.sub(
            r'(?P<head>href="/gallery\.html#(?P<cat>[a-z]+)"(?:(?!</a>).){0,400}?<div class="ccard__s">)'
            r'\d+ photographs</div>',
            card, t, flags=re.S)

        # totals quoted in prose and section counts
        t = re.sub(r"\b\d+( original)? photographs\b(?=[^<]*(?:archive|in all)?)",
                   lambda m: m.group(0), t)   # no-op guard, kept for clarity
        t = re.sub(r"\b\d+ original photographs", "%d original photographs" % total, t)

        grp = PAGE_GROUPS.get(p.name)
        if grp:
            n = sum(cat.get(c, 0) for c in grp)
            t = re.sub(r"\b\d+ original room photographs", "%d original room photographs" % n, t)

        # cards that link to another page of the site rather than a gallery anchor
        def pagecard(m):
            n = sum(cat.get(c, 0) for c in PAGE_GROUPS[m.group("page") + ".html"])
            return "%s%d photographs</div>" % (m.group("head"), n)

        t = re.sub(
            r'(?P<head>href="/(?P<page>rooms|views|property)\.html"'
            r'(?:(?!</a>).){0,400}?<div class="ccard__s">)\d+ photographs</div>',
            pagecard, t, flags=re.S)

        # any remaining bare total in prose
        t = re.sub(r"All \d+ photographs", "All %d photographs" % total, t)

        if t != orig:
            p.write_text(t, encoding="utf-8"); changed.append(p.name)

    print("gallery figures: %d" % total)
    for c in sorted(cat): print("   %-10s %d" % (c, cat[c]))
    for name, g in PAGE_GROUPS.items():
        print("   %-14s page total %d" % (name, sum(cat.get(c, 0) for c in g)))
    print("updated:", ", ".join(sorted(set(changed))) or "nothing")
    return 0


if __name__ == "__main__":
    sys.exit(main())

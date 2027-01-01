#!/usr/bin/env python3
"""
Fail on factual claims about the property that we know are wrong.

The generator has invented the same few things more than once. A prompt rule
stops it recurring in new posts, but a prompt is advice and the model sometimes
ignores it, so this checks the published output as well.

    python scripts/check_claims.py          # report and exit 1 on a hit
    python scripts/check_claims.py --warn   # report only, always exit 0
"""

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent

# (pattern, why it is wrong). Patterns are matched case-insensitively against
# the page text with tags stripped.
BANNED = [
    (r"\bseventh[- ]floor\b",
     "Maui Sands Seaside is a two-storey low-rise. 711 is the unit name, not a floor."),
    (r"\b7th[- ]floor\b",
     "Maui Sands Seaside is a two-storey low-rise. 711 is the unit name, not a floor."),
    (r"(?<!lifeguard )(?<!resort )(?<!control )(?<!water )(?<!cell )\b(high[- ]rise|tower)\b",
     "The complex is a low-rise; do not describe it as a tower or high-rise."),
    (r"\bunit 711\b[^.]{0,60}\b(floor|storey|story)\s*(seven|7)\b",
     "711 is not a floor number."),
    # --- owner corrections, Jan 1 2027 ---
    (r"\b(sleeps|sleep)\s+(four|4)\b|\bfour guests\b|\bmaximum occupancy is four\b",
     "Maximum occupancy is TWO. The unit is a couples retreat."),
    (r"\b(unit 711|our condo|the condo|our unit|our building)\b[^.]{0,80}\b(in|at)\s+(Kihei|South Kihei|South Maui|Wailea|Makena)\b",
     "The unit is in Honokowai, Lahaina, West Maui. It is not in or near the south side."),
    (r"\b(Kihei|South Maui|Makena|Wailea|Kamaole)\b[^.]{0,60}\b(walking distance|a short drive|minutes? away)\b[^.]{0,60}\b(of|from) (the|our) (condo|unit|lanai|lawn|property|building)\b|\b(off|from) (the|our) (lawn|lanai|condo|unit)\b[^.]{0,50}\b(Kihei|South Maui|Makena|Wailea|Kamaole)\b[^.]{0,30}\b(a short drive|walking distance|minutes)\b",
     "The south side is about an hour away, not a short drive."),
    (r"\bturtles?\b[^.]{0,60}\bhaul out\b[^.]{0,40}\blawn\b|\bhaul out on the lawn\b",
     "Turtles graze the reef and sometimes rest on the sand; they do not haul out on the lawn."),
    (r"\brocky\s+(shore|shoreline|lava)\b[^.]{0,60}\b(711|Maui Sands|our condo|the lawn)\b"
     r"|\b(711|Maui Sands|below the property|near the condo|off the lawn)\b[^.]{0,60}\brocky\s+(shore|shoreline)\b",
     "The beach in front of the property is sandy with a walking path, not rocky."),
    (r"\b(4711|47-11)\s+S\.?\s*Kihei\b",
     "Wrong address. The property is 3559 Lower Honoapiilani Rd, Lahaina, HI 96761."),
    (r"\b96767\b",
     "Wrong ZIP. The property is in 96761."),
    (r"\bKihei\b[^.]{0,40}\b(our|the) (condo|unit|property|rental)\b",
     "The property is in Honokowai, West Maui, not Kihei."),
    (r"\b(711|Maui Sands|our (condo|unit|lanai)|the lanai)\b[^.]{0,80}\b\d{2,3}\s*feet above the (waterline|water)\b",
     "Do not claim a height above the water for the unit; it is one level up."),
]


def pages():
    return sorted(REPO_ROOT.glob("*.html")) + sorted(REPO_ROOT.glob("blog/*.html"))


def main():
    warn_only = "--warn" in sys.argv
    found = []

    for p in pages():
        raw = p.read_text(encoding="utf-8")
        text = re.sub(r"<[^>]+>", " ", raw)
        for pattern, why in BANNED:
            for m in re.finditer(pattern, text, re.I):
                start = max(0, m.start() - 60)
                snippet = " ".join(text[start:m.end() + 60].split())
                found.append((p.relative_to(REPO_ROOT).as_posix(), why, snippet))

    if not found:
        print(f"check_claims: {len(pages())} pages, no known-false claims")
        return 0

    print(f"check_claims: {len(found)} hit(s)\n")
    for path, why, snippet in found:
        print(f"  {path}\n      {why}\n      ...{snippet}...")
    return 0 if warn_only else 1


if __name__ == "__main__":
    sys.exit(main())

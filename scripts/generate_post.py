#!/usr/bin/env python3
"""
Daily blog post generator for thankheaven4711maui.com
Reads the next unused topic from blog/topics.json, calls the DeepSeek API
to generate a full SEO-optimized HTML post, writes it to blog/, and inserts
a card at the top of blog/index.html.
"""

import json
import os
import re
import sys
from datetime import date
from pathlib import Path

import requests
from openai import OpenAI

REPO_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(Path(__file__).parent))  # for build_sitemap
BLOG_DIR = REPO_ROOT / "blog"
GALLERY_DIR = REPO_ROOT / "assets" / "gallery"
TOPICS_FILE = BLOG_DIR / "topics.json"
INDEX_FILE = BLOG_DIR / "index.html"
BASE_URL = "https://thankheaven4711maui.com"

# Maps topic category to gallery image filename prefixes (most specific first)
CATEGORY_IMAGE_MAP = {
    "Wildlife":      ["honu", "view", "beach"],
    "Snorkeling":    ["beach", "honu", "view"],
    "Beaches":       ["beach", "view", "sunset"],
    "Sunsets":       ["sunset", "view", "lanai"],
    "Photography":   ["sunset", "view", "rainbow"],
    "Romance":       ["sunset", "lanai", "view"],
    "Food":          ["kitchen", "living", "beach"],
    "Activities":    ["beach", "view", "lanai"],
    "Day trips":     ["view", "beach", "sunset"],
    "Planning":      ["lanai", "view", "beach"],
    "Accommodation": ["lanai", "view", "living"],
    "Family":        ["beach", "view", "lanai"],
    "Culture":       ["local", "beach", "view"],
    "Location":      ["view", "building", "lanai"],
    "Local tips":    ["local", "kitchen", "beach"],
    "Wellness":      ["lanai", "sunset", "view"],
    "Events":        ["sunset", "view", "rainbow"],
    "Budget":        ["lanai", "view", "beach"],
    "default":       ["view", "sunset", "beach"],
}


def pick_image(category: str) -> tuple[str, str]:
    """Return (web_path, alt_text) for the best matching gallery image."""
    import random
    prefixes = CATEGORY_IMAGE_MAP.get(category, CATEGORY_IMAGE_MAP["default"])
    for prefix in prefixes:
        # Full-size only (skip -t. thumbnails)
        candidates = [
            p for p in GALLERY_DIR.glob(f"{prefix}-*.webp")
            if "-t." not in p.name
        ]
        if candidates:
            chosen = random.choice(candidates)
            web_path = f"/assets/gallery/{chosen.name}"
            alt_map = {
                "beach": "A beach on the south Maui coast near unit 711",
                "sunset": "Sunset over the AuAu Channel from the lanai at unit 711",
                "view": "Ocean view from unit 711 at Maui Sands Seaside, Lahaina",
                "lanai": "The 35-foot private west-facing lanai at unit 711",
                "honu": "Hawaiian green sea turtle (honu) on the reef below unit 711",
                "kitchen": "The full kitchen at unit 711, Maui Sands Seaside",
                "living": "The living area at unit 711 with ocean view",
                "bedroom": "The bedroom at unit 711 with direct lanai access",
                "rainbow": "Rainbow over the ocean from unit 711, West Maui",
                "moon": "Moonrise over the ocean from the lanai at unit 711",
                "local": "Napili-Honokowai area, West Maui near unit 711",
                "building": "Maui Sands Seaside building exterior, Lahaina, HI 96761",
            }
            alt = alt_map.get(prefix, "O Thank Heaven 4 711 -- oceanfront condo in Lahaina, Maui")
            return web_path, alt
    # Final fallback
    return "/assets/img/og-cover.jpg", "Ocean view from unit 711 at Maui Sands Seaside"

SYSTEM_PROMPT = """You are an expert SEO content writer producing blog posts for a vacation rental property website.
The property is O Thank Heaven 4 711 -- an oceanfront condo at 3559 Lower Honoapiilani Rd Unit 711, Lahaina, HI 96761 (Napili-Honokowai area, West Maui). The marketing name is Unit 711 / Maui Sands Seaside.
Key facts: 35-foot west-facing private lanai, views of Lanai and Molokai, reef snorkeling off the lawn, humpback whales in the AuAu Channel Nov-May, Hawaiian green sea turtles on the reef.
Never state which floor the unit is on, and never describe it as a high-rise or a tower. Maui Sands Seaside is a low-rise complex. "711" is the unit name, not a floor number.

These are owner-confirmed and several of them contradict earlier posts. Follow them, not the archive:
- MAXIMUM OCCUPANCY IS TWO GUESTS. Never write four, never "sleeps four", never mention children or families
  staying here. The unit is a romantic oceanfront getaway for a couple. Write for two adults.
- The unit is in HONOKOWAI, on Lower Honoapiilani Road, LAHAINA, on the WEST coast, between Kaanapali and
  Kapalua. It is NOT in Kihei, South Kihei, South Maui, Wailea or Makena, and it is not near them. Those places
  are roughly an hour south and are day trips, never "a short drive", "minutes away" or "walking distance".
  You may write about them as destinations; never as the unit's location or neighbourhood.
- Do not invent drive times from the unit. If you do not know one, describe it qualitatively.
- The beach in front of the property is SANDY, with a shoreline walking path and a beach park along the coast.
  Do not call the shoreline at the property rocky or lava.
- The turtles do NOT haul out on the lawn. They graze the reef and sometimes rest on the sand.
Website: thankheaven4711maui.com. Booking link: https://www.myperfectstays.com/mauiseaside711/

Output ONLY the complete HTML file -- no markdown fences, no explanation, just the raw HTML starting with <!doctype html>.

The post must:
- Be 1,200 to 1,600 words of article body text (not counting HTML)
- Have a unique <title> ending in " | O Thank Heaven 4 711"
- Have a <meta name="description"> of 150-160 characters
- Include canonical, OG, Twitter card, robots, theme-color, icon, and non-blocking Google Fonts tags
- Include BOTH a BlogPosting JSON-LD script AND a FAQPage JSON-LD script with the exact datePublished and dateModified provided
- Have exactly one H1 (.blog-h1) containing the primary keyword
- Have 6-8 H2 sections covering different aspects of the topic (each H2 must have an id attribute for the ToC)
- Have a .blog-lead paragraph after the H1
- After the .blog-lead, include a "In This Guide" table of contents as a <div class="blog-toc"><ol>...</ol></div> linking to each H2 by its id.
  Every href="#x" in the ToC must match an id="x" that exists on the page. If the ToC lists the FAQ, the FAQ section must carry that id,
  e.g. <section class="blog-faq" id="faq">
- Have a .blog-cta block mid-article linking to https://www.myperfectstays.com/mauiseaside711/
- Have a FAQ section near the end with EXACTLY 5 Q&A pairs:
  <section class="blog-faq" id="faq"><h2>Frequently Asked Questions</h2>
    <div class="blog-faq__item"><details><summary class="blog-faq__q">Question?</summary><p class="blog-faq__a">Answer.</p></details></div>
    ... (5 items total)
  </section>
- The FAQPage JSON-LD must include all 5 Q&A pairs from the FAQ section
- Have a .blog-related section at the end with exactly 3 related post cards
- Have a breadcrumb nav (.blog-crumb) above the header
- Have a .blog-meta with the date, category tag, and read time
- Use root-relative paths: /assets/css/site.css?v=46, /blog/blog.css, /assets/img/og-cover.jpg, /assets/img/favicon.svg
- Link naturally to 2-3 other blog posts using their slugs (e.g. /blog/best-snorkeling-spots-kihei-maui.html)
- Link to the main property page at / or the booking page at https://www.myperfectstays.com/mauiseaside711/ at least twice
- Include the nav header with brand + nav links + Check availability pill linking to https://www.myperfectstays.com/mauiseaside711/.
  Use these exact hrefs and nothing else: Blog /blog/, Gallery /gallery.html, The Condo /rooms.html, Rates /booking.html
- Only ever link to a page on this list. Do NOT invent a path; there is no /photos.html, /the-condo.html or /blog/blog.html:
    /                                           home
    /rooms.html                                 the condo
    /views.html                                 the views
    /property.html                              the property
    /gallery.html                               all photographs
    /guide.html                                 Maui guide
    /booking.html                               rates and booking
    /west-maui-oceanfront-condo-rental.html     oceanfront condo rental
    /maui-sands-seaside-unit-711.html           the building and unit
    /honokowai-vacation-rental.html             the neighbourhood
    /blog/                                      the blog index
    /blog/<slug>.html                           a post that already exists
- Include the blog-footer
- NOT use em dashes (--) -- use " -- " with spaces or rewrite the sentence
- NOT include any URL in the article text (link text only)
- Add this <style> block in the <head> for FAQ and ToC components:
  <style>.blog-faq{margin:2.5rem 0;}.blog-faq__item{border-bottom:1px solid #e0e8f0;padding:.75rem 0;}.blog-faq__q{font-size:1rem;font-weight:600;color:#0C3D5C;cursor:pointer;list-style:none;}.blog-faq__q::-webkit-details-marker{display:none;}.blog-faq__a{margin-top:.5rem;color:#4a6070;line-height:1.65;}.blog-toc{background:#f4f8fb;border-radius:10px;padding:1.25rem 1.5rem;margin:1.5rem 0;border-left:4px solid #0C3D5C;}.blog-toc ol{padding-left:1.25rem;margin:0;}.blog-toc li{margin:.35rem 0;}.blog-toc a{color:#0C3D5C;text-decoration:none;}.blog-toc a:hover{text-decoration:underline;}</style>

FAQPage JSON-LD format (place AFTER the BlogPosting JSON-LD in <head>):
<script type="application/ld+json">
{"@context":"https://schema.org","@type":"FAQPage","mainEntity":[{"@type":"Question","name":"Question?","acceptedAnswer":{"@type":"Answer","text":"Answer."}},... 4 more]}
</script>

CSS classes to use (already defined in blog.css):
.blog-main, .blog-article, .blog-crumb, .blog-header, .blog-meta, .blog-h1, .blog-lead,
.blog-feat-img, .blog-body, .blog-cta, .blog-cta__title, .blog-cta__sub, .blog-cta__btn,
.blog-related, .blog-related__title, .blog-related__grid, .blog-rel-card,
.blog-rel-card__tag, .blog-rel-card__title, .blog-footer, .tag, .skip, .nav, .nav__brand,
.nav__mark, .nav__four, .nav__links, .pill, .pill--solid, .nav__cta"""


def load_topics():
    with open(TOPICS_FILE, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def get_existing_slugs():
    return {p.stem for p in BLOG_DIR.glob("*.html") if p.name != "index.html"}


# Words that appear in nearly every slug and so carry no subject meaning.
_SLUG_STOP = {
    "maui", "guide", "the", "a", "an", "in", "to", "from", "for", "and", "of",
    "your", "what", "best", "how", "on", "with", "vs", "at", "is", "it", "you",
    "west", "south", "tips", "complete",
}
_MONTHS = {
    "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december",
}


def _subject_words(slug):
    return {w for w in re.findall(r"[a-z]+", slug.lower()) if w not in _SLUG_STOP}


def duplicate_of(slug, existing_slugs):
    """Return an existing slug covering the same subject, or None.

    Thin restatements of a post we already have earn nothing and split whatever
    authority the original had, so the generator refuses them rather than
    publishing another near-copy. Month-specific posts are a deliberate series:
    the same subject in a different month is not a duplicate.
    """
    want = _subject_words(slug)
    if not want:
        return None
    want_months = want & _MONTHS
    for other in sorted(existing_slugs):
        have = _subject_words(other)
        if not have:
            continue
        shared = want & have
        if len(shared) < 2:
            continue
        if len(shared) / min(len(want), len(have)) < 0.7:
            continue
        have_months = have & _MONTHS
        if (want_months or have_months) and want_months != have_months:
            continue
        return other
    return None


# Paths the model keeps inventing, and what it actually meant.
_SITE_PAGES = {
    "index", "rooms", "views", "property", "gallery", "guide", "booking",
    "checkout", "west-maui-oceanfront-condo-rental",
    "maui-sands-seaside-unit-711", "honokowai-vacation-rental",
}

_BAD_HREFS = {
    "/photos.html": "/gallery.html",
    "/photos/": "/gallery.html",
    "/the-condo.html": "/rooms.html",
    "/the-views.html": "/views.html",
    "/blog/blog.html": "/blog/",
    "/book.html": "/booking.html",
    "/rates.html": "/booking.html",
    "/#book": "/booking.html",
}


def repair_html(html, existing_slugs):
    """Fix the link mistakes the generator makes despite the prompt saying not to.

    The prompt is advice; the model ignores it a few times a month and the post
    ships with links that 404. Three repairs, all safe to apply blind:
    invented paths, in-page anchors with no matching id, and links to blog posts
    that do not exist.
    """
    fixes = []

    for bad, good in _BAD_HREFS.items():
        token = 'href="%s"' % bad
        if token in html:
            fixes.append("%s -> %s (x%d)" % (bad, good, html.count(token)))
            html = html.replace(token, 'href="%s"' % good)

    # anchors that point at nothing: give the FAQ section the id it was promised,
    # otherwise drop the link and keep the label
    ids = set(re.findall(r'\bid="([^"]+)"', html))
    for frag in sorted(set(re.findall(r'href="#([^"]+)"', html))):
        if frag in ids:
            continue
        if frag.startswith("faq") and '<section class="blog-faq"' in html:
            html = html.replace('<section class="blog-faq"',
                                '<section class="blog-faq" id="%s"' % frag, 1)
            fixes.append("added id=%s to the FAQ section" % frag)
        else:
            html = re.sub(r'<a href="#%s">(.*?)</a>' % re.escape(frag), r"\1", html)
            fixes.append("unlinked dead anchor #%s" % frag)

    # a blog slug written at the root, missing its /blog/ prefix
    for slug in sorted(set(re.findall(r'href="/([a-z0-9-]+)\.html"', html))):
        if slug in _SITE_PAGES:
            continue
        if slug in existing_slugs:
            html = html.replace('href="/%s.html"' % slug, 'href="/blog/%s.html"' % slug)
            fixes.append("/%s.html -> /blog/%s.html" % (slug, slug))

    # links to posts that were never written
    for slug in sorted(set(re.findall(r'href="/blog/([a-z0-9-]+)\.html"', html))):
        if slug in existing_slugs:
            continue
        html = re.sub(r'<a href="/blog/%s\.html">(.*?)</a>' % re.escape(slug), r"\1", html)
        fixes.append("unlinked missing post /blog/%s.html" % slug)

    if fixes:
        print("repair_html: " + "; ".join(fixes))
    return html


def pick_next_topic(topics, existing_slugs):
    for topic in topics:
        if topic["slug"] in existing_slugs:
            continue
        clash = duplicate_of(topic["slug"], existing_slugs)
        if clash:
            print(f"Skipping {topic['slug']}: already covered by {clash}.")
            continue
        return topic
    return None


def generate_post_html(topic, post_date, client):
    img_path, img_alt = pick_image(topic.get("category", "default"))

    user_prompt = f"""Write a complete SEO-optimized blog post HTML file for the following topic.
Output ONLY the raw HTML starting with <!doctype html> -- no explanation, no markdown fences.

Topic: {topic['title']}
Primary keyword: {topic['keyword']}
Category: {topic['category']}
Slug: {topic['slug']}
Date: {post_date.isoformat()} (use this for datePublished, dateModified, and the <time> element)
Canonical URL: {BASE_URL}/blog/{topic['slug']}.html
Excerpt for related cards: {topic['excerpt']}
Featured image src: {img_path}
Featured image alt: {img_alt}
(Use exactly these values for the .blog-feat-img src and alt attributes. Width 1200 height 675.)

The article should be genuinely useful to someone planning a Maui vacation.
Include specific, practical details -- not generic travel writing.
Naturally mention the property (unit 711 at Maui Sands Seaside, Lahaina) and the lanai view where relevant, without making it feel like an advertisement.
The CTA block should tie the topic to the property in a natural way.

For the 3 related post cards, choose from these existing posts:
- /blog/best-snorkeling-spots-kihei-maui.html -- Best Snorkeling Spots Near Kihei, Maui (Snorkeling)
- /blog/humpback-whale-watching-maui-season.html -- Humpback Whale Watching in Maui: Complete Guide (Wildlife)
- /blog/best-beaches-south-maui.html -- Best Beaches in South Maui (Beaches)
- /blog/maui-condo-vs-hotel.html -- Why a Maui Condo Beats a Hotel (Accommodation)
- /blog/things-to-do-kihei-maui.html -- 15 Best Things to Do in Kihei, Maui (Activities)
- /blog/maui-packing-list.html -- Complete Maui Packing List (Planning)
- /blog/best-time-to-visit-maui.html -- Best Time to Visit Maui (Planning)
- /blog/maui-sunset-spots.html -- Best Sunset Spots in Maui (Sunsets)
- /blog/road-to-hana-tips.html -- Road to Hana: Tips for the Drive (Day trips)
- /blog/haleakala-sunrise-guide.html -- Haleakala Sunrise: Complete Visitor Guide (Day trips)
- /blog/maui-vs-oahu-vacation.html -- Maui vs Oahu for Your Next Vacation (Planning)
- /blog/kihei-vs-lahaina-where-to-stay.html -- Kihei vs Lahaina: Where to Stay in Maui (Planning)
- /blog/maui-snorkeling-gear-guide.html -- Snorkeling Gear Guide for Maui (Snorkeling)
- /blog/honu-sea-turtle-viewing-maui.html -- Where to See Hawaiian Green Sea Turtles (Wildlife)
- /blog/maui-water-activities-guide.html -- Complete Guide to Maui Water Activities (Activities)
- /blog/maui-honeymoon-guide.html -- The Ultimate Maui Honeymoon Guide (Romance)
- /blog/maui-family-vacation-guide.html -- Maui Family Vacation Guide (Family)
- /blog/kihei-restaurants-guide.html -- Best Restaurants in Kihei, Maui (Food)
- /blog/maui-vacation-budget-guide.html -- How Much Does a Maui Vacation Cost? (Budget)
- /blog/maui-luau-guide.html -- Best Luaus in Maui: A Visitor's Guide (Culture)
- /blog/south-maui-oceanfront-vacation-rentals.html -- South Maui Oceanfront Vacation Rentals (Accommodation)
- /blog/maui-photography-spots.html -- Best Photography Spots in Maui (Photography)
- /blog/maui-sands-seaside-area-guide.html -- Maui Sands Seaside: A Complete Area Guide (Location)
- /blog/hawaiian-cultural-experiences-maui.html -- Hawaiian Cultural Experiences Every Visitor Should Try (Culture)
- /blog/day-trips-from-kihei-maui.html -- Best Day Trips from Kihei, Maui (Day trips)
- /blog/maui-grocery-stores-tips.html -- Grocery Shopping in Maui: Best Stores and Tips (Local tips)
- /blog/whale-watching-from-maui-lanai.html -- Whale Watching from Your Maui Lanai (Wildlife)
- /blog/oceanfront-vacation-rental-maui-guide.html -- How to Choose the Right Oceanfront Vacation Rental in Maui (Accommodation)

Pick the 3 most relevant to the topic. Output only the raw HTML."""

    response = client.chat.completions.create(
        model="deepseek-chat",
        max_tokens=8192,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    )
    return response.choices[0].message.content.strip()


def update_index(topic, post_date):
    """Insert a new blog card at the top of the blog-grid in index.html."""
    content = INDEX_FILE.read_text(encoding="utf-8")

    formatted_date = post_date.strftime("%b %-d, %Y") if sys.platform != "win32" else post_date.strftime("%b %d, %Y").replace(" 0", " ")

    new_card = f'''
    <a class="blog-card" href="/blog/{topic['slug']}.html">
      <span class="blog-card__date">{formatted_date}</span>
      <p class="blog-card__title">{topic['title']}</p>
      <p class="blog-card__excerpt">{topic['excerpt']}</p>
      <span class="blog-card__cta">Read guide &rarr;</span>
    </a>
'''

    # Insert after opening <div class="blog-grid">
    marker = '<div class="blog-grid">'
    if marker not in content:
        print("ERROR: could not find blog-grid marker in index.html", file=sys.stderr)
        sys.exit(1)

    updated = content.replace(marker, marker + new_card, 1)
    INDEX_FILE.write_text(updated, encoding="utf-8")
    print(f"Updated index.html with card for: {topic['slug']}")


def update_rss_feed(topics, existing_slugs):
    """Rebuild blog/feed.xml from the most recent 20 published posts."""
    published = [t for t in topics if t["slug"] in existing_slugs][-20:]
    published.reverse()  # newest first

    items = ""
    for t in published:
        post_file = BLOG_DIR / f"{t['slug']}.html"
        # Parse datePublished from the JSON-LD block in the file
        try:
            text = post_file.read_text(encoding="utf-8")
            m = re.search(r'"datePublished":\s*"(\d{4}-\d{2}-\d{2})"', text)
            pub_date_str = m.group(1) if m else date.today().isoformat()
        except Exception:
            pub_date_str = date.today().isoformat()

        from email.utils import format_datetime
        from datetime import datetime
        pub_dt = datetime.fromisoformat(pub_date_str)
        rfc822 = format_datetime(pub_dt)

        # Pull featured image src from the file
        img_m = re.search(r'class="blog-feat-img"[^>]*src="([^"]+)"', text) if 'text' in dir() else None
        enclosure = ""
        if img_m:
            img_src = img_m.group(1)
            img_url = img_src if img_src.startswith("http") else f"{BASE_URL}{img_src}"
            enclosure = f'<enclosure url="{img_url}" type="image/webp" />'

        url = f"{BASE_URL}/blog/{t['slug']}.html"
        items += f"""
  <item>
    <title><![CDATA[{t['title']}]]></title>
    <link>{url}</link>
    <guid isPermaLink="true">{url}</guid>
    <description><![CDATA[{t['excerpt']}]]></description>
    <pubDate>{rfc822}</pubDate>
    {enclosure}
  </item>"""

    feed = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
<channel>
  <title>O Thank Heaven 4 711 -- Maui Travel Blog</title>
  <link>{BASE_URL}/blog/</link>
  <description>Maui travel guides from an oceanfront condo on the west shore.</description>
  <language>en-us</language>
  <atom:link href="{BASE_URL}/blog/feed.xml" rel="self" type="application/rss+xml" />
{items}
</channel>
</rss>"""

    feed_path = BLOG_DIR / "feed.xml"
    feed_path.write_text(feed, encoding="utf-8")
    print(f"RSS feed updated: {feed_path}")


def get_gbp_access_token(client_id, client_secret, refresh_token):
    resp = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        },
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def post_to_gbp(topic, post_date, img_web_path):
    """Create a GBP Local Post with image and Learn More CTA. Skips silently if secrets not set."""
    client_id = os.environ.get("GBP_CLIENT_ID")
    client_secret = os.environ.get("GBP_CLIENT_SECRET")
    refresh_token = os.environ.get("GBP_REFRESH_TOKEN")
    location_name = os.environ.get("GBP_LOCATION_NAME")

    if not all([client_id, client_secret, refresh_token, location_name]):
        print("GBP secrets not configured -- skipping GBP post.")
        return

    try:
        access_token = get_gbp_access_token(client_id, client_secret, refresh_token)
    except Exception as e:
        print(f"GBP token refresh failed: {e}", file=sys.stderr)
        return

    blog_url = f"{BASE_URL}/blog/{topic['slug']}.html"
    image_url = f"{BASE_URL}{img_web_path}"

    payload = {
        "languageCode": "en-US",
        "summary": f"{topic['title']}\n\n{topic['excerpt']}",
        "callToAction": {
            "actionType": "LEARN_MORE",
            "url": blog_url,
        },
        "topicType": "STANDARD",
        "media": [{"mediaFormat": "PHOTO", "sourceUrl": image_url}],
    }

    url = f"https://mybusiness.googleapis.com/v4/{location_name}/localPosts"
    resp = requests.post(
        url,
        json=payload,
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=20,
    )

    if resp.ok:
        print(f"GBP post created: {resp.json().get('name', 'ok')}")
    else:
        print(f"GBP post failed ({resp.status_code}): {resp.text}", file=sys.stderr)


def update_sitemap(topic=None, post_date=None):
    """Rebuild sitemap.xml from the files on disk.

    This used to append a single <url> per post. Appending drifted: a failed run,
    a hand-added page or a backfill left the sitemap behind the blog, and the
    daily workflow did not commit the file at all. Rebuilding every run is cheap
    and cannot drift. See scripts/build_sitemap.py.
    """
    import build_sitemap
    build_sitemap.main()


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", help="Post date YYYY-MM-DD (default: today)")
    args = parser.parse_args()

    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        print("ERROR: DEEPSEEK_API_KEY not set", file=sys.stderr)
        sys.exit(1)

    topics = load_topics()
    existing_slugs = get_existing_slugs()
    topic = pick_next_topic(topics, existing_slugs)

    if topic is None:
        print("All topics exhausted -- nothing to generate today.")
        sys.exit(0)

    print(f"Generating post: {topic['slug']}")

    client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com")
    if args.date:
        from datetime import datetime
        post_date = datetime.strptime(args.date, "%Y-%m-%d").date()
    else:
        post_date = date.today()

    html = generate_post_html(topic, post_date, client)

    # Strip accidental markdown fences if model adds them
    html = re.sub(r"^```html\s*", "", html)
    html = re.sub(r"\s*```$", "", html)

    html = repair_html(html, existing_slugs | {topic["slug"]})

    out_path = BLOG_DIR / f"{topic['slug']}.html"
    out_path.write_text(html, encoding="utf-8")
    print(f"Written: {out_path}")

    update_index(topic, post_date)
    update_rss_feed(topics, get_existing_slugs())
    update_sitemap(topic, post_date)

    img_web_path, _ = pick_image(topic.get("category", "default"))
    post_to_gbp(topic, post_date, img_web_path)


if __name__ == "__main__":
    main()

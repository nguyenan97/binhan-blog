"""Attach YouTube video IDs to blog posts. Stdlib only, no API key.

Reads the channel's public RSS feed (latest ~15 uploads) or a TSV file of
"<id>\t<title>" lines (e.g. from yt-dlp --flat-playlist, to backfill older videos),
matches each video to a post by title (Vietnamese or English, exact after
normalisation, else close match or one title containing the other), else by
publish time (RSS only: within 3 hours of exactly one post's scheduled time), and merges the result into data/videos.json:
  {"S13": {"id": "_75ryVzRM2I", "format": "Short"}, ...}
Existing entries are never removed. Runs locally and in the Pages workflow.

Usage (from blog/):
  python tools/fetch_videos.py                 # RSS
  python tools/fetch_videos.py --tsv list.tsv  # backfill
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

BLOG = Path(__file__).resolve().parents[1]
VIDEOS = BLOG / "data" / "videos.json"
CHANNEL_ID = "UCXUyom6kVnEfD8vbl2JYAlA"
FEED = f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL_ID}"
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}


def norm(text: str) -> str:
    return "".join(ch for ch in text.lower() if ch.isalnum())


def post_titles() -> tuple[dict[str, tuple[str, str]], dict[str, datetime]]:
    """normalised title -> (video code, format), from both languages; code -> scheduled time."""
    out, dates = {}, {}
    for path in (BLOG / "content").rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        fm = re.match(r"\+\+\+\n(.*?)\n\+\+\+", text, re.S)
        if not fm:
            continue
        fields = dict(re.findall(r'^(\w+) = "(.*)"$', fm.group(1), re.M))
        if "video_code" in fields and "title" in fields:
            title = fields["title"].replace('\\"', '"')
            out[norm(title)] = (fields["video_code"], fields.get("format", ""))
            d = re.search(r"^date = (\S+)$", fm.group(1), re.M)
            if d:
                dates[fields["video_code"]] = datetime.fromisoformat(d.group(1))
    return out, dates


def from_rss() -> list[tuple[str, str, datetime | None]]:
    req = urllib.request.Request(FEED, headers={"User-Agent": "blog-video-sync/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        root = ET.fromstring(resp.read())
    rows = []
    for e in root.findall("a:entry", NS):
        pub = e.findtext("a:published", namespaces=NS)
        rows.append((e.findtext("yt:videoId", namespaces=NS), e.findtext("a:title", namespaces=NS) or "",
                     datetime.fromisoformat(pub) if pub else None))
    return rows


def from_tsv(path: Path) -> list[tuple[str, str, datetime | None]]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if "\t" in line:
            vid, title = line.split("\t", 1)
            rows.append((vid.strip(), title.strip(), None))
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tsv", type=Path, help="id<TAB>title file instead of the RSS feed")
    args = ap.parse_args()
    titles, dates = post_titles()
    if not titles:
        print("no posts found; run sync_posts.py first", file=sys.stderr)
        return 1
    feed = from_tsv(args.tsv) if args.tsv else from_rss()
    videos = json.loads(VIDEOS.read_text(encoding="utf-8")) if VIDEOS.exists() else {}
    keys = list(titles)
    added = 0
    known_ids = {v.get("id") for v in videos.values()}
    formats = {code: fmt for code, fmt in titles.values()}
    code_of = {v.get("id"): c for c, v in videos.items()}
    for vid, title, published in feed:
        if vid in known_ids:
            code = code_of[vid]
            planned = dates.get(code)
            if published and planned and not videos[code].get("published") and abs((published - planned).total_seconds()) > 3600:
                # Went public off schedule (the feed lists public videos only): the post takes the real date.
                videos[code]["published"] = published.astimezone(planned.tzinfo).isoformat(timespec="seconds")
                added += 1
                print(f"{code:>4} off schedule: {videos[code]['published']}")
            continue
        key = norm(title)
        hit = titles.get(key)
        if not hit:
            close = difflib.get_close_matches(key, keys, n=1, cutoff=0.85)
            hit = titles[close[0]] if close else None
        if not hit and len(key) >= 15:
            inside = [k for k in keys if len(k) >= 15 and (k in key or key in k)]
            hit = titles[inside[0]] if len(inside) == 1 else None
        if not hit and published:
            near = [c for c, d in dates.items() if abs((d - published).total_seconds()) <= 3 * 3600]
            hit = (near[0], formats.get(near[0], "")) if len(near) == 1 else None
        if not hit:
            print(f"no post for {vid} {title!r}")
            continue
        code, fmt = hit
        if videos.get(code, {}).get("id") != vid:
            videos[code] = {"id": vid, "format": fmt}
            planned = dates.get(code)
            if published and planned and abs((published - planned).total_seconds()) > 3600:
                videos[code]["published"] = published.astimezone(planned.tzinfo).isoformat(timespec="seconds")
                print(f"{code:>4} off schedule: {videos[code]['published']}")
            added += 1
            print(f"{code:>4} -> {vid}  {title}")
    VIDEOS.parent.mkdir(parents=True, exist_ok=True)
    ordered = dict(sorted(videos.items(), key=lambda kv: (kv[0][0], int(kv[0][1:]))))
    VIDEOS.write_text(json.dumps(ordered, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{added} new or changed, {len(videos)} known")
    return 0


if __name__ == "__main__":
    sys.exit(main())

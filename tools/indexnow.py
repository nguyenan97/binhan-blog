"""Báo cho Bing/IndexNow những trang vừa đổi, để ChatGPT search (dùng chỉ mục Bing) và Bing
thấy bài mới sớm. Chạy trong GitHub Actions sau khi deploy.

Đọc sitemap trên site thật, chọn trang có lastmod trong N giờ gần đây (mặc định 3), gửi một
lần lên api.indexnow.org. Key là file <key>.txt công khai trong static/ (IndexNow yêu cầu vậy,
không phải bí mật). Stdlib only.

    python tools/indexnow.py https://nguyenan97.github.io/binhan-blog/ [--hours 3] [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

STATIC = Path(__file__).resolve().parent.parent / "static"
NS = re.compile(r"<loc>(.*?)</loc>(?:\s*<lastmod>(.*?)</lastmod>)?", re.S)


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "binhan-blog-indexnow"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8")


def pages(sitemap_url: str) -> list[tuple[str, datetime | None]]:
    xml = fetch(sitemap_url)
    out = []
    for loc, lastmod in NS.findall(xml):
        if "<sitemapindex" in xml:
            out += pages(loc)
            continue
        when = datetime.fromisoformat(lastmod.replace("Z", "+00:00")) if lastmod else None
        out.append((loc, when))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base")
    ap.add_argument("--hours", type=float, default=3)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    base = a.base.rstrip("/") + "/"
    keys = [p for p in STATIC.glob("*.txt") if re.fullmatch(r"[0-9a-f]{32}", p.stem)]
    if len(keys) != 1:
        print("indexnow: expected one key file in static/", file=sys.stderr)
        return 1
    key = keys[0].stem
    since = datetime.now(timezone.utc) - timedelta(hours=a.hours)
    urls = sorted({u for u, t in pages(base + "sitemap.xml") if t and t >= since})
    print(f"indexnow: {len(urls)} changed page(s) since {since:%Y-%m-%d %H:%M} UTC")
    for u in urls:
        print("  " + u)
    if not urls or a.dry_run:
        return 0
    body = json.dumps({"host": urlparse(base).netloc, "key": key,
                       "keyLocation": f"{base}{key}.txt", "urlList": urls[:10000]}).encode()
    req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body,
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print(f"indexnow: HTTP {r.status}")
    except urllib.error.HTTPError as e:  # 202 = accepted, 422/403 = key or URL problem
        print(f"indexnow: HTTP {e.code} {e.read()[:200]!r}")
        return 0 if e.code in (200, 202) else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

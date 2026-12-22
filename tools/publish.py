"""Regenerate blog posts and push them, so GitHub Actions publishes the site.

Called at the end of `run.py <dossier> en` (after G4) and by `run.py <dossier> blog`.
Never fails the video pipeline: every problem is printed as WARN and the exit code is 0
unless --strict is given.

Steps:
  1. tools/sync_posts.py   posts from the dossiers (both languages)
  2. tools/sync_passages.py one page per Handbook section, linked to the videos that read it
  3. tools/fetch_videos.py YouTube IDs from the channel RSS (network; skipped on error)
  4. if blog/ is a git repo with a remote: commit data/ and the posts whose video is public on
     YouTube, then push. Other posts stay local (untracked) or are taken down, so the public
     repo never shows a script before its video is out; a later run pushes them. A video past
     its planned time and still not public is printed as "TRỄ LỊCH".

Usage (any folder):  python tools/publish.py [--no-push] [--strict]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

BLOG = Path(__file__).resolve().parents[1]
TOOLS = BLOG / "tools"
CHANNEL = "https://www.youtube.com/@binhan.khacky"


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=BLOG, text=True, encoding="utf-8", errors="replace",
                          capture_output=True, **kw)


def post_fields(path: Path) -> tuple[str, datetime | None]:
    """(video code or "", date) from a page's front matter."""
    fm = re.match(r"\+\+\+\n(.*?)\n\+\+\+", path.read_text(encoding="utf-8"), re.S)
    head = fm.group(1) if fm else ""
    code = re.search(r'^video_code = "(\w+)"', head, re.M)
    date = re.search(r"^date = (\S+)$", head, re.M)
    return code.group(1) if code else "", datetime.fromisoformat(date.group(1)) if date else None


def public_codes() -> set[str]:
    """Videos seen public on YouTube (videos.json is filled from the channel's public lists only)."""
    return {c for c, v in json.loads((BLOG / "data" / "videos.json").read_text(encoding="utf-8")).items() if v.get("id")}


def released(path: Path, now: datetime, public: set[str]) -> bool:
    """A page is due when its date has passed; a post also needs its video to be public on YouTube."""
    code, date = post_fields(path)
    return (not date or date <= now) and (not code or code in public)


def overdue(now: datetime, public: set[str]) -> dict[str, datetime]:
    """Videos whose planned time passed over an hour ago but that are not public."""
    found = {}
    for path in (BLOG / "content" / "vi").rglob("*.md"):
        code, date = post_fields(path)
        if code and code not in public and date and (now - date).total_seconds() > 3600:
            found[code] = date
    return found


def list_channel(py: Path) -> bool:
    """Second look when a due video is missing from RSS (lag, or older than its 15 entries): list the channel."""
    rows = []
    for tab in ("videos", "shorts"):
        r = run([str(py), "-X", "utf8", "-m", "yt_dlp", "--flat-playlist", "--print", "%(id)s\t%(title)s", f"{CHANNEL}/{tab}"])
        if r.returncode:
            return False
        rows += r.stdout.splitlines()
    with tempfile.TemporaryDirectory() as tmp:
        tsv = Path(tmp) / "channel.tsv"
        tsv.write_text("\n".join(rows), encoding="utf-8")
        return run([sys.executable, "-X", "utf8", str(TOOLS / "fetch_videos.py"), "--tsv", str(tsv)]).returncode == 0


def stage() -> list[str]:
    """Stage data/, released posts, and deletions. Return staged paths."""
    now, public = datetime.now(timezone.utc), public_codes()
    run(["git", "add", "-A", "data"])
    run(["git", "add", "-u", "content"])  # edits and deletions of tracked pages
    live_codes = set()
    for path in (BLOG / "content").rglob("*.md"):
        if released(path, now, public):
            run(["git", "add", str(path.relative_to(BLOG))])
            m = re.search(r'^video_code = "(\w+)"', path.read_text(encoding="utf-8"), re.M)
            if m:
                live_codes.add(m.group(1))
        else:
            run(["git", "rm", "--cached", "-q", "--ignore-unmatch", str(path.relative_to(BLOG))])
    # Long readings (tools/articles/<code>.md) go public only once their video is out.
    for path in (TOOLS / "articles").glob("*.md"):
        rel = str(path.relative_to(BLOG))
        if path.stem in live_codes:
            run(["git", "add", rel])
        else:
            run(["git", "rm", "--cached", "-q", "--ignore-unmatch", rel])
    return run(["git", "diff", "--cached", "--name-only"]).stdout.split()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-push", action="store_true")
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args()
    problems = 0
    print(f"== blog publish {datetime.now():%Y-%m-%d %H:%M}", flush=True)

    sync = run([sys.executable, "-X", "utf8", str(TOOLS / "sync_posts.py")])
    print("blog: " + (sync.stdout.strip().splitlines() or ["(no output)"])[-1])
    for line in sync.stdout.splitlines():
        if line.startswith(("SKIP", "WARN", "STALE")):
            print("blog: " + line)
    if sync.returncode:
        problems += 1
        print("WARN blog: sync_posts báo lỗi, xem dòng SKIP/WARN ở trên")

    passages = run([sys.executable, "-X", "utf8", str(TOOLS / "sync_passages.py")])
    print("blog: " + (passages.stdout.strip().splitlines() or ["(no output)"])[-1])
    for line in passages.stdout.splitlines():
        if line.startswith(("untranslated", "EM DASH", "STALE")):
            print("blog: " + line)
    if passages.returncode:
        problems += 1
        print("WARN blog: sync_passages báo lỗi")

    fetch = run([sys.executable, "-X", "utf8", str(TOOLS / "fetch_videos.py")])
    if fetch.returncode:
        print("WARN blog: không đọc được RSS kênh, giữ ID video cũ")
    else:
        print("blog: " + (fetch.stdout.strip().splitlines() or ["(no output)"])[-1])
        if "off schedule" in fetch.stdout:  # a video went out on another day than planned: re-date its post now
            run([sys.executable, "-X", "utf8", str(TOOLS / "sync_posts.py")])

    ytpy = Path(os.environ.get("BINHAN_YTDLP_PY", r"D:/Projects/nguyenan97/.venv-ytresearch/Scripts/python.exe"))
    late = overdue(datetime.now(timezone.utc), public_codes())
    if late and ytpy.exists() and list_channel(ytpy):
        late = overdue(datetime.now(timezone.utc), public_codes())
    for code, date in sorted(late.items()):
        print(f"TRỄ LỊCH {code}: lịch ghi {date:%d/%m %H:%M} nhưng video chưa công khai; bài viết tự chờ tới khi video công khai")

    # Thời lượng video cho VideoObject.duration: cần yt-dlp (venv research), không có thì bỏ qua.
    if ytpy.exists():
        dur = run([str(ytpy), "-X", "utf8", str(TOOLS / "fetch_durations.py")])
        print("blog: " + ((dur.stdout.strip().splitlines() or ["(no output)"])[-1] if not dur.returncode else "WARN không lấy được thời lượng video"))

    if args.no_push:
        return 1 if problems and args.strict else 0
    if not (BLOG / ".git").exists() or not run(["git", "remote"]).stdout.strip():
        print("blog: chưa có repo GitHub cho blog, bỏ qua push")
        return 1 if problems and args.strict else 0

    changed = stage()
    if not changed:
        print("blog: không có bài mới tới giờ đăng")
        return 1 if problems and args.strict else 0
    msg = f"Cập nhật {len(changed)} file bài viết/video"
    commit = run(["git", "commit", "-m", msg])
    if commit.returncode:
        print("WARN blog: commit lỗi\n" + commit.stderr.strip())
        return 1 if args.strict else 0
    pull = run(["git", "pull", "--rebase", "--autostash", "-X", "theirs"])  # Actions may have pushed data/
    if pull.returncode:
        print("WARN blog: pull lỗi, chưa push\n" + pull.stderr.strip())
        return 1 if args.strict else 0
    push = run(["git", "push"])
    if push.returncode:
        print("WARN blog: push lỗi, chạy lại sau: git -C blog push\n" + push.stderr.strip())
        return 1 if args.strict else 0
    print(f"blog: đã push ({msg}); GitHub Actions sẽ build và đăng")
    return 1 if problems and args.strict else 0


if __name__ == "__main__":
    sys.exit(main())

"""Regenerate blog posts and push them, so GitHub Actions publishes the site.

Called at the end of `run.py <dossier> en` (after G4) and by `run.py <dossier> blog`.
Never fails the video pipeline: every problem is printed as WARN and the exit code is 0
unless --strict is given.

Steps:
  1. tools/sync_posts.py   posts from the dossiers (both languages)
  2. tools/sync_passages.py one page per Handbook section, linked to the videos that read it
  3. tools/fetch_videos.py YouTube IDs from the channel RSS (network; skipped on error)
  4. if blog/ is a git repo with a remote: commit data/ and the posts whose video posting
     time has passed, then push. Posts dated in the future stay local (untracked), so the
     public repo never shows a script before its video is out; a later run pushes them.

Usage (any folder):  python tools/publish.py [--no-push] [--strict]
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
from datetime import datetime, timezone
import sys
from pathlib import Path

BLOG = Path(__file__).resolve().parents[1]
TOOLS = BLOG / "tools"


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=BLOG, text=True, encoding="utf-8", errors="replace",
                          capture_output=True, **kw)


def released(path: Path, now: datetime) -> bool:
    """True for non-post pages and for posts whose date has passed."""
    fm = re.match(r"\+\+\+\n(.*?)\n\+\+\+", path.read_text(encoding="utf-8"), re.S)
    m = re.search(r"^date = (\S+)$", fm.group(1), re.M) if fm else None
    return not m or datetime.fromisoformat(m.group(1)) <= now


def stage() -> list[str]:
    """Stage data/, released posts, and deletions. Return staged paths."""
    now = datetime.now(timezone.utc)
    run(["git", "add", "-A", "data"])
    run(["git", "add", "-u", "content"])  # edits and deletions of tracked pages
    live_codes = set()
    for path in (BLOG / "content").rglob("*.md"):
        if released(path, now):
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
        if "public early" in fetch.stdout:  # a video went out before its planned time: re-date its post now
            run([sys.executable, "-X", "utf8", str(TOOLS / "sync_posts.py")])

    # Thời lượng video cho VideoObject.duration: cần yt-dlp (venv research), không có thì bỏ qua.
    ytpy = Path(os.environ.get("BINHAN_YTDLP_PY", r"D:/Projects/nguyenan97/.venv-ytresearch/Scripts/python.exe"))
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

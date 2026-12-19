"""Fill "duration" (seconds) in data/videos.json for videos that lack it, from YouTube via yt-dlp.

Needs yt_dlp, so publish.py runs it with the research venv (BINHAN_YTDLP_PY, default
D:/Projects/nguyenan97/.venv-ytresearch). No API key. Only touches entries without a duration,
so each video is looked up once. Used for VideoObject.duration in the page schema.
"""
import json
import sys
from pathlib import Path

import yt_dlp

VIDEOS = Path(__file__).resolve().parents[1] / "data" / "videos.json"


def main() -> int:
    videos = json.loads(VIDEOS.read_text(encoding="utf-8"))
    todo = [c for c, v in videos.items() if v.get("id") and not v.get("duration")]
    filled, failed = [], []
    with yt_dlp.YoutubeDL({"quiet": True, "skip_download": True, "no_warnings": True}) as ydl:
        for code in todo:
            vid = videos[code]["id"]
            try:
                info = ydl.extract_info(f"https://www.youtube.com/watch?v={vid}", download=False, process=False)
                dur = int(info.get("duration") or 0)
            except Exception as e:  # private, removed, network
                failed.append(f"{code}:{str(e)[:60]}")
                continue
            if dur > 0:
                videos[code]["duration"] = dur
                filled.append(f"{code}={dur}s")
    if filled:
        VIDEOS.write_text(json.dumps(videos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"durations: filled {len(filled)} {' '.join(filled)}; failed {len(failed)} {' '.join(failed)}; missing before {len(todo)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

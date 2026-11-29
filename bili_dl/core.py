"""Core logic: resolve a Bilibili link to an episode list, then download episodes with yt-dlp."""
from __future__ import annotations

import json
import os
import re
import threading
from dataclasses import dataclass, asdict
from typing import Callable, Iterable

from yt_dlp import YoutubeDL

try:
    import imageio_ffmpeg

    FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:  # fall back to an ffmpeg on PATH
    FFMPEG = None

URL_RE = re.compile(r"https?://[^\s\"'<>，。]+")
BV_RE = re.compile(r"\b(BV[0-9A-Za-z]{10})\b")
AV_RE = re.compile(r"\bav(\d+)\b", re.I)
STATE_RE = re.compile(r"window\.__INITIAL_STATE__\s*=\s*(\{.*?\});\s*\(function", re.S)
ILLEGAL = re.compile(r'[\\/:*?"<>|\r\n\t]')


@dataclass
class Episode:
    index: int
    title: str
    url: str
    duration: int = 0


@dataclass
class VideoInfo:
    title: str
    bvid: str
    kind: str  # "pages" (多P) | "season" (合集) | "single"
    episodes: list[Episode]

    def to_dict(self) -> dict:
        return {**asdict(self), "episodes": [asdict(e) for e in self.episodes]}


def normalize_input(text: str) -> str:
    """Accept a URL, a BV/av id, or Bilibili's '分享' text, and return a video URL."""
    text = text.strip()
    m = URL_RE.search(text)
    if m:
        return m.group(0)
    m = BV_RE.search(text)
    if m:
        return f"https://www.bilibili.com/video/{m.group(1)}/"
    m = AV_RE.search(text)
    if m:
        return f"https://www.bilibili.com/video/av{m.group(1)}/"
    raise ValueError("没有识别到 B 站链接或 BV 号")


def safe_filename(name: str, limit: int = 150) -> str:
    name = ILLEGAL.sub("_", name).strip().rstrip(".")
    return name[:limit] or "video"


def _ydl_opts(cookies_browser: str | None = None) -> dict:
    opts = {"quiet": True, "no_warnings": True, "noprogress": True}
    if cookies_browser:
        opts["cookiesfrombrowser"] = (cookies_browser,)
    return opts


def get_info(text: str, cookies_browser: str | None = None) -> VideoInfo:
    """List every episode (分P, or 合集 episodes) behind a link."""
    url = normalize_input(text)
    with YoutubeDL(_ydl_opts(cookies_browser)) as ydl:
        resp = ydl.urlopen(url)  # also follows b23.tv short links
        final_url = resp.url
        html = resp.read().decode("utf-8", "replace")

    m = STATE_RE.search(html)
    if m:
        video = json.loads(m.group(1)).get("videoData") or {}
        bvid = video.get("bvid") or ""
        pages = video.get("pages") or []
        season = video.get("ugc_season") or {}
        base = f"https://www.bilibili.com/video/{bvid}/"
        if len(pages) > 1:
            eps = [Episode(p["page"], p.get("part") or f"P{p['page']}", f"{base}?p={p['page']}",
                           int(p.get("duration") or 0)) for p in pages]
            return VideoInfo(video.get("title", bvid), bvid, "pages", eps)
        season_eps = [ep for sec in season.get("sections", []) for ep in sec.get("episodes", [])]
        if len(season_eps) > 1:
            eps = [Episode(i, ep.get("title") or ep["bvid"], f"https://www.bilibili.com/video/{ep['bvid']}/",
                           int((ep.get("arc") or {}).get("duration") or 0))
                   for i, ep in enumerate(season_eps, 1)]
            return VideoInfo(season.get("title") or video.get("title", bvid), bvid, "season", eps)
        if bvid:
            return VideoInfo(video.get("title", bvid), bvid, "single",
                             [Episode(1, video.get("title", bvid), base, int(video.get("duration") or 0))])

    # Fallback: let yt-dlp work it out (titles may be generic).
    with YoutubeDL({**_ydl_opts(cookies_browser), "extract_flat": "in_playlist"}) as ydl:
        info = ydl.extract_info(final_url, download=False)
    entries = info.get("entries")
    if entries:
        eps = [Episode(i, e.get("title") or f"P{i}", e.get("url") or e.get("webpage_url"))
               for i, e in enumerate(entries, 1)]
        return VideoInfo(info.get("title") or "", info.get("id") or "", "pages", eps)
    return VideoInfo(info.get("title") or "", info.get("id") or "", "single",
                     [Episode(1, info.get("title") or "video", final_url, int(info.get("duration") or 0))])


def parse_selection(spec: str, total: int) -> list[int]:
    """'6-33', '1,3,5-8', 'all' -> sorted 1-based indexes."""
    spec = (spec or "all").replace("，", ",").replace(" ", "")
    if spec.lower() in ("", "all", "*"):
        return list(range(1, total + 1))
    picked: set[int] = set()
    for part in spec.split(","):
        if "-" in part:
            a, b = part.split("-", 1)
            picked.update(range(int(a or 1), int(b or total) + 1))
        elif part:
            picked.add(int(part))
    return sorted(i for i in picked if 1 <= i <= total)


class Cancelled(Exception):
    pass


def download(
    episodes: Iterable[Episode],
    folder: str,
    quality: int = 1080,
    cookies_browser: str | None = None,
    number_prefix: bool = True,
    on_event: Callable[[dict], None] | None = None,
    cancel: threading.Event | None = None,
) -> list[dict]:
    """Download episodes one by one into `folder`. Returns one result dict per episode."""
    os.makedirs(folder, exist_ok=True)
    emit = on_event or (lambda e: None)
    results = []
    for ep in episodes:
        name = safe_filename(f"{ep.index:02d} - {ep.title}" if number_prefix else ep.title)
        state = {"index": ep.index, "title": ep.title, "file": name + ".mp4"}

        def hook(d, state=state):
            if cancel is not None and cancel.is_set():
                raise Cancelled()
            if d["status"] == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                emit({**state, "status": "downloading",
                      "downloaded": d.get("downloaded_bytes", 0), "total": total,
                      "speed": d.get("speed") or 0, "part": os.path.basename(d.get("filename", ""))})

        opts = {
            **_ydl_opts(cookies_browser),
            "format": f"bv*[height<={quality}]+ba/b[height<={quality}]/bv*+ba/b",
            "merge_output_format": "mp4",
            "outtmpl": os.path.join(folder, name.replace("%", "%%") + ".%(ext)s"),
            "retries": 10,
            "fragment_retries": 10,
            "continuedl": True,
            # Bilibili's CDN answers a plain full-file GET with HTTP 567; ranged (chunked) requests work.
            "http_chunk_size": 10 * 1024 * 1024,
            "noplaylist": True,
            "progress_hooks": [hook],
        }
        if FFMPEG:
            opts["ffmpeg_location"] = FFMPEG

        target = os.path.join(folder, name + ".mp4")
        if os.path.exists(target) and os.path.getsize(target) > 0:
            result = {**state, "status": "skipped", "message": "文件已存在"}
        else:
            emit({**state, "status": "starting"})
            try:
                with YoutubeDL(opts) as ydl:
                    ydl.download([ep.url])
                result = {**state, "status": "done", "size": os.path.getsize(target) if os.path.exists(target) else 0}
            except Cancelled:
                emit({**state, "status": "cancelled"})
                results.append({**state, "status": "cancelled"})
                break
            except Exception as e:  # keep going with the next episode
                msg = re.sub(r"\x1b\[[0-9;]*m", "", str(e)).strip()
                if cancel is not None and cancel.is_set():
                    results.append({**state, "status": "cancelled"})
                    emit(results[-1])
                    break
                result = {**state, "status": "error", "message": msg[-300:]}
        emit(result)
        results.append(result)
    return results

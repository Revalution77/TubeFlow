"""TubeFlow backend — YouTube video, Shorts, playlist, channel & audio downloader."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

import requests
import yt_dlp
from yt_dlp.utils import DownloadCancelled


IS_FROZEN = bool(getattr(sys, "frozen", False))
APP_DIR = Path(__file__).resolve().parent
BASE_DIR = APP_DIR.parent


def _resolve_resource_dir() -> Path:
    if IS_FROZEN:
        return Path(getattr(sys, "_MEIPASS", APP_DIR))
    return BASE_DIR


def _resolve_data_dir() -> Path:
    if not IS_FROZEN:
        return APP_DIR
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        if appdata:
            return Path(appdata) / "TubeFlow"
        return Path.home() / "AppData" / "Roaming" / "TubeFlow"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "TubeFlow"
    xdg_config = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg_config) if xdg_config else (Path.home() / ".config")
    return base / "TubeFlow"


RESOURCE_DIR = _resolve_resource_dir()
DATA_DIR = _resolve_data_dir()
ARCHIVE_PATH = DATA_DIR / "archive.txt"
SESSION_PATH = DATA_DIR / "session.json"


def _resolve_default_output_dir() -> Path:
    try:
        home = Path.home()
        if home and str(home):
            return home / "Downloads" / "TubeFlow"
    except Exception:
        pass
    return BASE_DIR / "downloads"


DEFAULT_OUTPUT_DIR = _resolve_default_output_dir()

SUBTITLE_LANG_MAP: dict[str, list[str]] = {
    "en": ["en", "en-US", "en-GB"],
    "en_pt": ["en", "en-US", "pt", "pt-BR"],
    "pt": ["pt", "pt-BR"],
    "es": ["es", "es-419", "es-ES"],
    "all": ["all"],
}


class DownloadPaused(DownloadCancelled):
    """Internal exception raised to pause while preserving .part files and session state."""


@dataclass
class PlaylistItem:
    index: int
    video_id: str
    title: str
    duration: Optional[int] = None
    uploader: str = ""
    url: str = ""


@dataclass
class VideoResolutionOption:
    height: int                    # Shorter dimension tier (e.g., 2160, 1440, 1080, 720, 480, 360)
    label: str                     # Base label e.g. "2160p (4K)", "1440p (2K)", "1080p", "720p"
    fps: Optional[int] = None
    filesize_bytes: Optional[int] = None  # Estimated combined video + best audio bytes


@dataclass
class MediaInspection:
    url: str
    is_playlist: bool
    title: str
    uploader: str = ""
    duration: Optional[int] = None
    thumbnail_url: Optional[str] = None
    items: list[PlaylistItem] = field(default_factory=list)
    media_type: str = "video"  # "video" | "short" | "live" | "playlist" | "channel"
    available_resolutions: list[VideoResolutionOption] = field(default_factory=list)


@dataclass
class DownloadConfig:
    urls: list[str]
    output_dir: str
    mode: str = "video_mp4"  # "video_mp4" | "audio_mp3" | "audio_m4a" | "audio_wav"
    video_quality: str = "1080"  # "best" | "2160" | "1080" | "720" | "480" | "360"
    audio_quality: str = "192"  # "320" | "192" | "128"
    organize_playlist_folder: bool = True
    skip_downloaded: bool = True
    download_subtitles: bool = False
    subtitle_lang: str = "en"  # "en" | "en_pt" | "pt" | "es" | "all"
    ignore_playlist: bool = False
    playlist_items: Optional[str] = None  # e.g. "1-3,5,8-10"
    archive_file: Optional[str] = None


@dataclass
class SessionState:
    status: str  # "running" | "paused" | "interrupted"
    config: DownloadConfig
    completed_ids: list[str] = field(default_factory=list)
    last_title: str = ""
    last_badge: str = ""
    last_ratio: float = 0.0
    part_files: list[str] = field(default_factory=list)
    updated_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "config": asdict(self.config),
            "completed_ids": list(self.completed_ids),
            "last_title": self.last_title,
            "last_badge": self.last_badge,
            "last_ratio": float(self.last_ratio),
            "part_files": list(self.part_files),
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Optional["SessionState"]:
        if not isinstance(data, dict):
            return None
        raw_cfg = data.get("config")
        if not isinstance(raw_cfg, dict):
            return None
        urls = [str(u) for u in (raw_cfg.get("urls") or []) if str(u).strip()]
        if not urls:
            return None
        cfg = DownloadConfig(
            urls=urls,
            output_dir=str(raw_cfg.get("output_dir") or DEFAULT_OUTPUT_DIR),
            mode=str(raw_cfg.get("mode") or "video_mp4"),
            video_quality=str(raw_cfg.get("video_quality") or "1080"),
            audio_quality=str(raw_cfg.get("audio_quality") or "192"),
            organize_playlist_folder=bool(raw_cfg.get("organize_playlist_folder", True)),
            skip_downloaded=bool(raw_cfg.get("skip_downloaded", True)),
            download_subtitles=bool(raw_cfg.get("download_subtitles", False)),
            subtitle_lang=str(raw_cfg.get("subtitle_lang") or "en"),
            ignore_playlist=bool(raw_cfg.get("ignore_playlist", False)),
            playlist_items=raw_cfg.get("playlist_items"),
            archive_file=raw_cfg.get("archive_file"),
        )
        return cls(
            status=str(data.get("status") or "running"),
            config=cfg,
            completed_ids=[str(i) for i in (data.get("completed_ids") or []) if i],
            last_title=str(data.get("last_title") or ""),
            last_badge=str(data.get("last_badge") or ""),
            last_ratio=float(data.get("last_ratio") or 0.0),
            part_files=[str(p) for p in (data.get("part_files") or []) if p],
            updated_at=str(data.get("updated_at") or ""),
        )


@dataclass
class DownloadSummary:
    completed: int = 0
    skipped: int = 0
    errors: int = 0
    cancelled: bool = False
    paused: bool = False
    interrupted: bool = False
    session: Optional[SessionState] = None


def save_session(session: SessionState, path: Optional[Path] = SESSION_PATH) -> None:
    """Atomically save session state to disk (safe against unexpected power loss)."""
    if path is None:
        return
    try:
        session.updated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = path.with_suffix(".json.tmp")
        payload = json.dumps(session.to_dict(), indent=2, ensure_ascii=False)
        with open(tmp_path, "w", encoding="utf-8") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, path)
    except Exception:
        pass


def load_session(path: Optional[Path] = SESSION_PATH) -> Optional[SessionState]:
    """Load a paused or interrupted download session if present."""
    if path is None or not path.is_file():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return SessionState.from_dict(raw)
    except Exception:
        return None


def cleanup_part_files(part_files: list[str]) -> int:
    """Delete temporary .part/.ytdl files from a cancelled download session."""
    removed = 0
    candidates: set[str] = set()
    for path in part_files:
        if not path:
            continue
        lower = path.lower()
        if lower.endswith(".part"):
            candidates.add(path)
            candidates.add(f"{path}.ytdl")
        elif lower.endswith(".ytdl"):
            candidates.add(path)

    for candidate in candidates:
        try:
            if os.path.isfile(candidate):
                os.remove(candidate)
                removed += 1
        except OSError:
            pass
    return removed


def clear_session(path: Optional[Path] = SESSION_PATH, cleanup_parts: bool = False) -> None:
    """Remove saved session state from disk (and optionally clean up .part files)."""
    if path is None:
        return
    if cleanup_parts:
        saved = load_session(path)
        if saved and saved.part_files:
            cleanup_part_files(saved.part_files)
    for target in (path, path.with_suffix(".json.tmp")):
        try:
            target.unlink(missing_ok=True)
        except OSError:
            pass


def get_yt_dlp_version() -> str:
    return getattr(yt_dlp.version, "__version__", "unknown")


def detect_ffmpeg_dir() -> Optional[str]:
    """Return the directory containing ffmpeg and ffprobe executables."""
    if IS_FROZEN:
        system_ffmpeg = shutil.which("ffmpeg")
        if system_ffmpeg:
            return os.path.dirname(system_ffmpeg)
        try:
            from static_ffmpeg import run as static_ffmpeg_run

            ffmpeg_root = DATA_DIR / "ffmpeg"
            ffmpeg_root.mkdir(parents=True, exist_ok=True)
            static_ffmpeg_run.LOCK_FILE = str(ffmpeg_root / "lock.file")
            platform_dir = ffmpeg_root / static_ffmpeg_run.get_platform_key()
            ffmpeg_exe, _ffprobe_exe = static_ffmpeg_run.get_or_fetch_platform_executables_else_raise(
                download_dir=str(platform_dir)
            )
            if ffmpeg_exe and os.path.isfile(ffmpeg_exe):
                return os.path.dirname(ffmpeg_exe)
        except Exception:
            pass
        return None

    try:
        from static_ffmpeg import run as static_ffmpeg_run

        ffmpeg_exe, _ffprobe_exe = static_ffmpeg_run.get_or_fetch_platform_executables_else_raise()
        if ffmpeg_exe and os.path.isfile(ffmpeg_exe):
            return os.path.dirname(ffmpeg_exe)
    except Exception:
        pass

    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return os.path.dirname(system_ffmpeg)
    return None


def detect_js_runtimes() -> dict[str, dict[str, str]]:
    """Detect available JavaScript runtimes for yt-dlp YouTube challenges."""
    runtimes: dict[str, dict[str, str]] = {}

    for name in ("deno", "node", "bun"):
        found = shutil.which(name)
        if found:
            runtimes[name] = {"path": found}

    if "node" not in runtimes and sys.platform == "win32":
        common_node = Path(r"C:\Program Files\nodejs\node.exe")
        if common_node.is_file():
            runtimes["node"] = {"path": str(common_node)}

    return runtimes


def normalize_urls(raw_text: str) -> list[str]:
    """Extract and normalize one or more pasted URLs (videos, Shorts, playlists, channels, live, music)."""
    urls: list[str] = []
    seen: set[str] = set()
    for line in raw_text.splitlines():
        for raw_token in line.split():
            token = raw_token.strip().strip("\"'`<>(),;")
            if not token:
                continue
            if not re.match(r"^https?://", token, re.IGNORECASE):
                if re.match(r"^(www\.|m\.|music\.|youtube\.com|youtu\.be)", token, re.IGNORECASE):
                    token = f"https://{token}"
                else:
                    continue
            if not re.match(r"^https?://[^\s/]+\.[^\s]+", token, re.IGNORECASE):
                continue
            if token not in seen:
                seen.add(token)
                urls.append(token)
    return urls


def format_playlist_items_spec(indices: list[int]) -> str:
    """Convert a list of 1-based indices [1,2,3,5,7,8] into '1-3,5,7-8'."""
    if not indices:
        return ""
    sorted_ids = sorted(set(indices))
    ranges: list[str] = []
    start = prev = sorted_ids[0]
    for num in sorted_ids[1:]:
        if num == prev + 1:
            prev = num
        else:
            ranges.append(f"{start}-{prev}" if start != prev else str(start))
            start = prev = num
    ranges.append(f"{start}-{prev}" if start != prev else str(start))
    return ",".join(ranges)


def format_duration(seconds: Optional[float | int]) -> str:
    if seconds is None:
        return "--:--"
    try:
        total = int(round(float(seconds)))
    except (TypeError, ValueError):
        return "--:--"
    if total < 0:
        return "--:--"
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def format_bytes(num_bytes: Optional[float | int]) -> str:
    if num_bytes is None:
        return "?"
    try:
        size = float(num_bytes)
    except (TypeError, ValueError):
        return "?"
    if size < 0:
        return "?"
    units = ("B", "KB", "MB", "GB", "TB")
    idx = 0
    while size >= 1024.0 and idx < len(units) - 1:
        size /= 1024.0
        idx += 1
    if idx == 0:
        return f"{int(size)} {units[idx]}"
    return f"{size:.1f} {units[idx]}"


def _pick_thumbnail(info: dict[str, Any]) -> Optional[str]:
    if info.get("thumbnail"):
        return str(info["thumbnail"])
    thumbs = info.get("thumbnails")
    if isinstance(thumbs, list) and thumbs:
        for item in reversed(thumbs):
            if isinstance(item, dict) and item.get("url"):
                return str(item["url"])
    return None


def fetch_thumbnail_bytes(url: str, timeout: int = 8) -> Optional[bytes]:
    if not url:
        return None
    try:
        resp = requests.get(url, timeout=timeout)
        resp.raise_for_status()
        return resp.content
    except Exception:
        return None


def _detect_media_type(url: str, info: dict[str, Any], is_playlist: bool) -> str:
    lower_url = url.lower()
    if is_playlist:
        if any(marker in lower_url for marker in ("/@", "/channel/", "/c/", "/user/")):
            return "channel"
        if info.get("extractor_key") == "YoutubeTab" and "list=" not in lower_url:
            return "channel"
        return "playlist"
    if "/shorts/" in lower_url:
        return "short"
    if info.get("is_live"):
        return "live"
    return "video"


def _positive_int(val: Any) -> Optional[int]:
    try:
        n = int(val)
        return n if n > 0 else None
    except (TypeError, ValueError):
        return None


def _estimate_stream_bytes(fmt: dict[str, Any], duration: Optional[float], bitrate_keys: tuple[str, ...]) -> Optional[int]:
    for key in ("filesize", "filesize_approx"):
        size = _positive_int(fmt.get(key))
        if size is not None:
            return size
    if duration and duration > 0:
        for bkey in bitrate_keys:
            try:
                kbps = float(fmt.get(bkey) or 0)
            except (TypeError, ValueError):
                kbps = 0.0
            if kbps > 0:
                return int(kbps * 1000.0 / 8.0 * duration)
    return None


def _resolution_base_label(res: int) -> str:
    if res >= 4320:
        return f"{res}p (8K)"
    if res >= 2160:
        return f"{res}p (4K)"
    if res >= 1440:
        return f"{res}p (2K)"
    return f"{res}p"


def format_resolution_option(opt: VideoResolutionOption) -> str:
    """Format a detected resolution tier cleanly for the Manual quality dropdown."""
    parts = [opt.label]
    if opt.fps and opt.fps > 0:
        parts.append(f"{opt.fps}fps")
    if opt.filesize_bytes and opt.filesize_bytes > 0:
        parts.append(f"~{format_bytes(opt.filesize_bytes)}")
    return " • ".join(parts)


def _extract_available_resolutions(info: dict[str, Any]) -> list[VideoResolutionOption]:
    """Extract sorted unique resolution tiers (highest first) from a video's formats list."""
    formats = info.get("formats") or []
    if not isinstance(formats, list) or not formats:
        return []

    try:
        duration: Optional[float] = float(info.get("duration") or 0) or None
    except (TypeError, ValueError):
        duration = None

    # Estimate largest audio-only stream so video-only streams reflect merged output size.
    best_audio_bytes: Optional[int] = None
    for fmt in formats:
        if not isinstance(fmt, dict):
            continue
        vcodec = fmt.get("vcodec")
        acodec = fmt.get("acodec")
        if acodec in (None, "none") or vcodec not in (None, "none"):
            continue
        a_bytes = _estimate_stream_bytes(fmt, duration, ("abr", "tbr"))
        if a_bytes is not None and (best_audio_bytes is None or a_bytes > best_audio_bytes):
            best_audio_bytes = a_bytes

    # Keep best candidate per resolution tier: prefer higher fps, then known filesize, then mp4/avc1.
    best_by_res: dict[int, tuple[tuple[int, int, int], VideoResolutionOption]] = {}
    for fmt in formats:
        if not isinstance(fmt, dict):
            continue
        vcodec = fmt.get("vcodec")
        if vcodec in (None, "none"):
            continue

        width = _positive_int(fmt.get("width"))
        height = _positive_int(fmt.get("height"))
        if width and height:
            res = min(width, height)
        elif height:
            res = height
        else:
            continue

        if res < 144:
            continue

        try:
            raw_fps = float(fmt.get("fps") or 0)
            fps: Optional[int] = int(round(raw_fps)) if raw_fps > 0 else None
        except (TypeError, ValueError):
            fps = None

        acodec = fmt.get("acodec")
        is_video_only = acodec in (None, "none")
        v_bytes = _estimate_stream_bytes(fmt, duration, ("vbr", "tbr"))
        if is_video_only and v_bytes is not None and best_audio_bytes is not None:
            combined_bytes: Optional[int] = v_bytes + best_audio_bytes
        else:
            combined_bytes = v_bytes

        ext = str(fmt.get("ext") or "").lower()
        vc_str = str(vcodec or "").lower()
        mp4_avc_pref = 2 if (ext == "mp4" and vc_str.startswith(("avc", "h264"))) else (1 if ext == "mp4" else 0)
        score = (fps or 0, 1 if combined_bytes is not None else 0, mp4_avc_pref)

        existing = best_by_res.get(res)
        if existing is None or score > existing[0]:
            opt = VideoResolutionOption(
                height=res,
                label=_resolution_base_label(res),
                fps=fps,
                filesize_bytes=combined_bytes,
            )
            best_by_res[res] = (score, opt)

    return [best_by_res[r][1] for r in sorted(best_by_res.keys(), reverse=True)]


def inspect_url(url: str, ignore_playlist: bool = False) -> MediaInspection:
    """Quickly inspect a YouTube video, Short, live stream, playlist, or channel without downloading."""
    js_runtimes = detect_js_runtimes()
    ydl_opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": "in_playlist",
        "noplaylist": ignore_playlist,
        "skip_download": True,
        "ignoreerrors": True,
        "color": "no_color",
    }
    if js_runtimes:
        ydl_opts["js_runtimes"] = js_runtimes

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)

    if not info:
        raise RuntimeError(
            "Could not retrieve info for this URL. Make sure the link is valid and public."
        )

    is_playlist = info.get("_type") == "playlist" or "entries" in info
    media_type = _detect_media_type(url, info, is_playlist)

    if is_playlist:
        raw_entries = list(info.get("entries") or [])
        items: list[PlaylistItem] = []
        first_thumb = _pick_thumbnail(info)

        for idx, entry in enumerate(raw_entries, start=1):
            if not isinstance(entry, dict):
                continue
            title = str(entry.get("title") or f"Video {idx}").strip()
            video_id = str(entry.get("id") or "")
            entry_url = str(entry.get("webpage_url") or entry.get("url") or "")
            if entry_url and not entry_url.startswith("http") and video_id:
                entry_url = f"https://www.youtube.com/watch?v={video_id}"
            if not first_thumb:
                first_thumb = _pick_thumbnail(entry)
            items.append(
                PlaylistItem(
                    index=idx,
                    video_id=video_id,
                    title=title,
                    duration=entry.get("duration"),
                    uploader=str(entry.get("uploader") or entry.get("channel") or ""),
                    url=entry_url,
                )
            )

        default_title = "Untitled Channel" if media_type == "channel" else "Untitled Playlist"
        return MediaInspection(
            url=url,
            is_playlist=True,
            title=str(info.get("title") or default_title),
            uploader=str(info.get("uploader") or info.get("channel") or ""),
            thumbnail_url=first_thumb,
            items=items,
            media_type=media_type,
        )

    return MediaInspection(
        url=url,
        is_playlist=False,
        title=str(info.get("title") or "Untitled Video"),
        uploader=str(info.get("uploader") or info.get("channel") or ""),
        duration=info.get("duration"),
        thumbnail_url=_pick_thumbnail(info),
        items=[],
        media_type=media_type,
        available_resolutions=_extract_available_resolutions(info),
    )


class _YtdlpLogger:
    """Forward relevant yt-dlp log messages to the UI event callback."""

    def __init__(self, emit: Callable[[str, dict[str, Any]], None], summary: DownloadSummary):
        self._emit = emit
        self._summary = summary

    def debug(self, msg: str) -> None:
        text = (msg or "").strip()
        if not text:
            return
        if "has already been recorded in the archive" in text:
            self._summary.skipped += 1
            clean = text.replace("[download] ", "")
            self._emit("log", {"level": "info", "message": f"Skipped (already downloaded): {clean}"})
        elif text.startswith("[download] Downloading item "):
            self._emit("log", {"level": "info", "message": text.replace("[download] ", "")})

    def info(self, msg: str) -> None:
        text = (msg or "").strip()
        if not text:
            return
        if "has already been recorded in the archive" in text:
            self._summary.skipped += 1
            clean = text.replace("[download] ", "")
            self._emit("log", {"level": "info", "message": f"Skipped (already downloaded): {clean}"})
        elif text.startswith("[download] Downloading playlist:"):
            playlist_name = text.split(":", 1)[1].strip()
            self._emit("log", {"level": "info", "message": f"Playlist detected: {playlist_name}"})

    def warning(self, msg: str) -> None:
        text = (msg or "").strip()
        if not text:
            return
        if "Deprecated Feature: Support for Python version" in text:
            return
        first_line = text.splitlines()[0].strip()
        if len(first_line) > 220:
            first_line = first_line[:217] + "..."
        self._emit("log", {"level": "warning", "message": f"Warning: {first_line}"})

    def error(self, msg: str) -> None:
        text = (msg or "").strip()
        if not text:
            return
        if "Download cancelled by user." in text or "Download paused by user." in text:
            return
        if "Deprecated Feature: Support for Python version" in text:
            return
        self._summary.errors += 1
        self._emit("log", {"level": "error", "message": f"Error: {text}"})


def build_ydl_options(
    config: DownloadConfig,
    ffmpeg_dir: Optional[str],
    js_runtimes: dict[str, dict[str, str]],
    progress_hook: Callable[[dict[str, Any]], None],
    postprocessor_hook: Callable[[dict[str, Any]], None],
    post_hook: Callable[[str], None],
    match_filter: Callable[[dict[str, Any]], Optional[str]],
    logger: _YtdlpLogger,
) -> dict[str, Any]:
    """Build the complete yt-dlp options dictionary for the requested download config."""
    os.makedirs(config.output_dir, exist_ok=True)

    if config.organize_playlist_folder:
        outtmpl = os.path.join(
            config.output_dir,
            "%(playlist_title|)s",
            "%(playlist_index&{:02d} - |)s%(title)s.%(ext)s",
        )
    else:
        outtmpl = os.path.join(config.output_dir, "%(title)s.%(ext)s")

    postprocessors: list[dict[str, Any]] = []
    opts: dict[str, Any] = {
        "outtmpl": outtmpl,
        "windowsfilenames": True,
        "trim_file_name": 180,
        "noplaylist": config.ignore_playlist,
        "continuedl": True,
        "retries": 5,
        "fragment_retries": 5,
        "concurrent_fragment_downloads": 4,
        "ignoreerrors": "only_download",
        "noprogress": True,
        "quiet": True,
        "color": "no_color",
        "logger": logger,
        "progress_hooks": [progress_hook],
        "postprocessor_hooks": [postprocessor_hook],
        "post_hooks": [post_hook],
        "match_filter": match_filter,
    }

    if ffmpeg_dir:
        opts["ffmpeg_location"] = ffmpeg_dir
    if js_runtimes:
        opts["js_runtimes"] = js_runtimes

    if config.skip_downloaded:
        archive = config.archive_file or str(ARCHIVE_PATH)
        os.makedirs(os.path.dirname(archive), exist_ok=True)
        opts["download_archive"] = archive

    if config.playlist_items and not config.ignore_playlist:
        opts["playlist_items"] = config.playlist_items

    if config.mode == "video_mp4":
        q = str(config.video_quality or "best").strip()
        opts["format"] = "bv*+ba/b"
        if q == "best" or not q.isdigit():
            opts["format_sort"] = ["res", "fps", "ext:mp4:m4a", "vcodec:h264"]
        else:
            target_res = int(q)
            opts["format_sort"] = [f"res:{target_res}", "fps", "ext:mp4:m4a", "vcodec:h264"]
        opts["merge_output_format"] = "mp4"

        if config.download_subtitles:
            opts["writesubtitles"] = True
            opts["writeautomaticsub"] = True
            opts["subtitleslangs"] = list(
                SUBTITLE_LANG_MAP.get(config.subtitle_lang, SUBTITLE_LANG_MAP["en"])
            )
            opts["subtitlesformat"] = "srt/best"
            postprocessors.append({"key": "FFmpegSubtitlesConvertor", "format": "srt"})

    elif config.mode == "audio_mp3":
        opts["format"] = "bestaudio/best"
        opts["writethumbnail"] = True
        postprocessors.extend(
            [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": config.audio_quality or "192",
                },
                {"key": "FFmpegMetadata", "add_metadata": True},
                {"key": "EmbedThumbnail"},
            ]
        )

    elif config.mode == "audio_m4a":
        opts["format"] = "bestaudio[ext=m4a]/bestaudio/best"
        opts["writethumbnail"] = True
        postprocessors.extend(
            [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "m4a",
                    "preferredquality": config.audio_quality or "192",
                },
                {"key": "FFmpegMetadata", "add_metadata": True},
                {"key": "EmbedThumbnail"},
            ]
        )

    elif config.mode == "audio_wav":
        opts["format"] = "bestaudio/best"
        # WAV containers do not support embedded thumbnails in yt-dlp/mutagen.
        postprocessors.append(
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "wav",
            }
        )

    if postprocessors:
        opts["postprocessors"] = postprocessors

    return opts


def run_download(
    config: DownloadConfig,
    cancel_event: threading.Event,
    emit: Callable[[str, dict[str, Any]], None],
    pause_event: Optional[threading.Event] = None,
    session: Optional[SessionState] = None,
    session_path: Optional[Path] = SESSION_PATH,
) -> DownloadSummary:
    """Execute download with pause/resume, crash recovery, and live progress events."""
    summary = DownloadSummary()
    ffmpeg_dir = detect_ffmpeg_dir()
    js_runtimes = detect_js_runtimes()

    if not ffmpeg_dir:
        emit(
            "log",
            {
                "level": "warning",
                "message": "FFmpeg not found: max MP4 quality or audio conversion may be limited.",
            },
        )

    if session is not None:
        active_session = SessionState(
            status="running",
            config=config,
            completed_ids=list(dict.fromkeys(session.completed_ids)),
            last_title=session.last_title,
            last_badge=session.last_badge,
            last_ratio=session.last_ratio,
            part_files=list(dict.fromkeys(session.part_files)),
        )
    else:
        active_session = SessionState(status="running", config=config)

    save_session(active_session, session_path)

    prior_completed_ids: set[str] = set(active_session.completed_ids)
    prior_part_files: set[str] = {
        os.path.normpath(p) for p in active_session.part_files if os.path.isfile(p)
    }
    skipped_session_ids: set[str] = set()
    completed_files: set[str] = set()
    announced_video_ids: set[str] = set()
    current_video_id: list[str] = [""]
    last_session_save: list[float] = [time.monotonic()]

    def _check_interrupt() -> None:
        if cancel_event.is_set():
            raise DownloadCancelled("Download cancelled by user.")
        if pause_event is not None and pause_event.is_set():
            raise DownloadPaused("Download paused by user.")

    def _item_header(info: dict[str, Any]) -> tuple[str, str]:
        title = str(info.get("title") or "Video")
        idx = info.get("playlist_index")
        total = info.get("n_entries") or info.get("playlist_count")
        prefix = ""
        if idx and total:
            prefix = f"Item {idx} of {total}"
        elif idx:
            prefix = f"Item {idx}"
        return title, prefix

    def match_filter(info: dict[str, Any], *, incomplete: bool = False) -> Optional[str]:
        _check_interrupt()
        vid = str(info.get("id") or "")
        if vid and vid in prior_completed_ids:
            if vid not in skipped_session_ids:
                skipped_session_ids.add(vid)
                summary.skipped += 1
                title = str(info.get("title") or vid)
                emit(
                    "log",
                    {"level": "info", "message": f"Skipped (completed before pause): {title}"},
                )
            return "Already completed in this session"
        return None

    def progress_hook(d: dict[str, Any]) -> None:
        _check_interrupt()
        status = d.get("status")
        info = d.get("info_dict") or {}
        vid = str(info.get("id") or "")
        if vid:
            current_video_id[0] = vid
        track_key = vid or str(info.get("title") or "")
        title, playlist_badge = _item_header(info)

        tmp_file = d.get("tmpfilename")
        if isinstance(tmp_file, str) and tmp_file.lower().endswith(".part"):
            if tmp_file not in active_session.part_files:
                active_session.part_files.append(tmp_file)

        if track_key and track_key not in announced_video_ids and status == "downloading":
            announced_video_ids.add(track_key)
            label = f"[{playlist_badge}] {title}" if playlist_badge else title
            resuming_part = bool(
                isinstance(tmp_file, str) and os.path.normpath(tmp_file) in prior_part_files
            )
            action = "Resuming" if resuming_part else "Downloading"
            emit("log", {"level": "info", "message": f"{action}: {label}"})

        if status == "downloading":
            downloaded = d.get("downloaded_bytes") or 0
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            ratio = min(max(downloaded / total, 0.0), 1.0) if total > 0 else 0.0
            speed = d.get("speed")
            eta = d.get("eta")

            active_session.last_title = title
            active_session.last_badge = playlist_badge
            active_session.last_ratio = ratio
            now = time.monotonic()
            if now - last_session_save[0] >= 2.0:
                last_session_save[0] = now
                save_session(active_session, session_path)

            vcodec = info.get("vcodec")
            acodec = info.get("acodec")
            if vcodec and vcodec != "none" and (not acodec or acodec == "none"):
                stream_label = "Video"
            elif acodec and acodec != "none" and (not vcodec or vcodec == "none"):
                stream_label = "Audio"
            else:
                stream_label = "Downloading"

            parts = [f"{stream_label}: {ratio * 100:.1f}%"]
            if total > 0:
                parts.append(f"{format_bytes(downloaded)} / {format_bytes(total)}")
            elif downloaded > 0:
                parts.append(format_bytes(downloaded))
            if speed:
                parts.append(f"{format_bytes(speed)}/s")
            if eta is not None:
                parts.append(f"ETA {format_duration(eta)}")

            emit(
                "progress",
                {
                    "mode": "determinate" if total > 0 else "indeterminate",
                    "ratio": ratio,
                    "title": title,
                    "badge": playlist_badge,
                    "detail": " • ".join(parts),
                },
            )

        elif status == "finished":
            active_session.last_title = title
            active_session.last_badge = playlist_badge
            active_session.last_ratio = 1.0
            emit(
                "progress",
                {
                    "mode": "indeterminate",
                    "ratio": 1.0,
                    "title": title,
                    "badge": playlist_badge,
                    "detail": "Stream finished. Processing...",
                },
            )

    def postprocessor_hook(d: dict[str, Any]) -> None:
        _check_interrupt()
        status = d.get("status")
        pp_name = str(d.get("postprocessor") or "")
        info = d.get("info_dict") or {}
        vid = str(info.get("id") or "")
        if vid:
            current_video_id[0] = vid
        title, playlist_badge = _item_header(info)

        if status == "started":
            action_map = {
                "Merger": "Merging video & audio with FFmpeg...",
                "FFmpegExtractAudio": "Converting audio with FFmpeg...",
                "FFmpegMetadata": "Writing metadata...",
                "EmbedThumbnail": "Embedding cover art...",
                "FFmpegSubtitlesConvertor": "Converting subtitles to SRT...",
            }
            detail = action_map.get(pp_name, f"Finalizing ({pp_name})...")
            emit(
                "progress",
                {
                    "mode": "indeterminate",
                    "ratio": 1.0,
                    "title": title,
                    "badge": playlist_badge,
                    "detail": detail,
                },
            )

    def post_hook(filepath: str) -> None:
        norm = os.path.normpath(filepath) if filepath else ""
        if norm and norm not in completed_files:
            completed_files.add(norm)
            summary.completed += 1
            vid = current_video_id[0]
            if vid and vid not in active_session.completed_ids:
                active_session.completed_ids.append(vid)
                prior_completed_ids.add(vid)
            active_session.part_files = [p for p in active_session.part_files if os.path.isfile(p)]
            save_session(active_session, session_path)
            file_name = os.path.basename(norm)
            emit("log", {"level": "success", "message": f"Saved: {file_name}"})
        _check_interrupt()

    logger = _YtdlpLogger(emit, summary)
    ydl_opts = build_ydl_options(
        config=config,
        ffmpeg_dir=ffmpeg_dir,
        js_runtimes=js_runtimes,
        progress_hook=progress_hook,
        postprocessor_hook=postprocessor_hook,
        post_hook=post_hook,
        match_filter=match_filter,
        logger=logger,
    )

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download(config.urls)
    except DownloadPaused:
        summary.paused = True
        active_session.status = "paused"
        active_session.part_files = [p for p in active_session.part_files if os.path.isfile(p)]
        save_session(active_session, session_path)
        summary.session = active_session
        emit(
            "log",
            {
                "level": "warning",
                "message": "Download paused. Progress saved to disk — click 'Resume Download' whenever you're ready.",
            },
        )
    except DownloadCancelled:
        summary.cancelled = True
        cleanup_part_files(active_session.part_files)
        clear_session(session_path, cleanup_parts=False)
        emit("log", {"level": "warning", "message": "Download cancelled by user."})
    except Exception as exc:
        summary.errors += 1
        emit("log", {"level": "error", "message": f"Download error: {exc}"})

    if not summary.paused and not summary.cancelled:
        remaining_parts = [p for p in active_session.part_files if os.path.isfile(p)]
        if summary.errors > 0 and remaining_parts:
            summary.interrupted = True
            active_session.status = "interrupted"
            active_session.part_files = remaining_parts
            save_session(active_session, session_path)
            summary.session = active_session
            emit(
                "log",
                {
                    "level": "warning",
                    "message": "Connection interrupted during download. Progress was saved so you can resume later.",
                },
            )
        else:
            clear_session(session_path, cleanup_parts=False)

    return summary


def update_yt_dlp(emit_line: Callable[[str], None]) -> tuple[bool, str]:
    """Update yt-dlp inside the current Python environment."""
    if IS_FROZEN:
        return (
            False,
            "This is a standalone TubeFlow build. Download the latest release from GitHub to get the newest yt-dlp version.",
        )

    cmd = [sys.executable, "-m", "pip", "install", "-U", "yt-dlp[default]"]
    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=creation_flags,
    )
    assert proc.stdout is not None
    last_lines: list[str] = []
    for line in proc.stdout:
        clean = line.strip()
        if clean:
            last_lines.append(clean)
            emit_line(clean)

    code = proc.wait()
    if code == 0:
        return True, "yt-dlp updated successfully! Restart TubeFlow if a newer version was installed."
    tail = last_lines[-1] if last_lines else f"Exit code {code}"
    return False, f"Could not update yt-dlp ({tail})."

"""TubeFlow — Modern dual-theme, multilingual YouTube video, Shorts, playlist, channel & audio downloader."""

from __future__ import annotations

import io
import json
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
import tkinter.font as tkfont
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Any, Optional

# Redirect None stdout/stderr to os.devnull BEFORE importing GUI libraries
# (in PyInstaller --windowed builds, stdout/stderr are None and print/write can fail).
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

import customtkinter as ctk
from PIL import Image, ImageDraw

from downloader import (
    ARCHIVE_PATH,
    COOKIE_SOURCES,
    DATA_DIR,
    DEFAULT_OUTPUT_DIR,
    IS_FROZEN,
    PLATFORM_DISPLAY_NAMES,
    PLATFORMS,
    RESOURCE_DIR,
    DownloadConfig,
    DownloadSummary,
    MediaInspection,
    SessionState,
    VideoResolutionOption,
    clear_session,
    detect_ffmpeg_dir,
    detect_js_runtimes,
    detect_url_platform,
    fetch_thumbnail_bytes,
    format_duration,
    format_playlist_items_spec,
    format_resolution_option,
    get_yt_dlp_version,
    inspect_url,
    load_session,
    normalize_urls,
    run_download,
    save_session,
    update_yt_dlp,
    validate_urls_for_platform,
)
from i18n import LANGUAGES, VALID_LANG_CODES, make_flag_image, tr
from icons import (
    make_brand_logo,
    make_dual_gradient_strip,
    make_icon,
    make_tiktok_chromatic_icon,
)


CONFIG_PATH = DATA_DIR / "config.json"
MAX_PREVIEW_ITEMS = 150

# Unified per-platform dual-mode palette matrix: (Light_hex, Dark_hex)
# Verified WCAG 2.1 contrast >= 4.5:1 across all 6 platforms x 2 modes.
PLATFORM_THEMES: dict[str, dict[str, tuple[str, str]]] = {
    "youtube": {
        "app_bg": ("#FAF6F6", "#0F0A0B"),
        "sidebar_bg": ("#FFFFFF", "#150E10"),
        "card_bg": ("#FFFFFF", "#1A1214"),
        "subtle_bg": ("#F4ECEC", "#24191C"),
        "hover_bg": ("#EDE0E0", "#2F2024"),
        "border": ("#E5D5D5", "#352428"),
        "input_border": ("#D4BCBC", "#4A3338"),
        "accent": ("#C81E1E", "#DC2626"),
        "accent_hover": ("#A31616", "#B91C1C"),
        "accent_soft": ("#FEE2E2", "#34151B"),
        "accent_soft_hover": ("#FECACA", "#471C24"),
        "accent_text": ("#991B1B", "#FCA5A5"),
        "on_accent": ("#FFFFFF", "#FFFFFF"),
        "text_primary": ("#181112", "#F9F2F3"),
        "text_secondary": ("#5C4648", "#C7B0B3"),
        "text_muted": ("#6B5355", "#A38B8E"),
        "switch_knob_off": ("#6B5355", "#A38B8E"),
        "accent_secondary": ("#C81E1E", "#DC2626"),
        "logo_bg": ("#C81E1E", "#DC2626"),
        "logo_bar": ("#FECACA", "#FECACA"),
    },
    "tiktok": {
        "app_bg": ("#F2F7F8", "#050507"),
        "sidebar_bg": ("#FFFFFF", "#0A0B0F"),
        "card_bg": ("#FFFFFF", "#101218"),
        "subtle_bg": ("#E7F1F2", "#181B24"),
        "hover_bg": ("#D7E8EA", "#222734"),
        "border": ("#CCE0E2", "#272D3C"),
        "input_border": ("#B2CFD2", "#384155"),
        "accent": ("#0F766E", "#25F4EE"),
        "accent_hover": ("#115E59", "#63F8F3"),
        "accent_soft": ("#CCFBF1", "#0C282B"),
        "accent_soft_hover": ("#99F6E4", "#13383C"),
        "accent_text": ("#0F5852", "#5EEAD4"),
        "on_accent": ("#FFFFFF", "#050A0B"),
        "text_primary": ("#0C181A", "#F2F9FA"),
        "text_secondary": ("#3D5A5E", "#A3B8BC"),
        "text_muted": ("#49696D", "#859A9E"),
        "switch_knob_off": ("#49696D", "#B8CFD3"),
        "accent_secondary": ("#E11D48", "#FE2C55"),
        "logo_bg": ("#0C1214", "#0C1214"),
        "logo_bar": ("#25F4EE", "#25F4EE"),
    },
    "x": {
        "app_bg": ("#F4F4F6", "#070709"),
        "sidebar_bg": ("#FFFFFF", "#0D0D10"),
        "card_bg": ("#FFFFFF", "#131316"),
        "subtle_bg": ("#ECECEF", "#1C1C21"),
        "hover_bg": ("#DFDFE5", "#27272E"),
        "border": ("#D4D4DC", "#2E2E36"),
        "input_border": ("#B8B8C4", "#43434E"),
        "accent": ("#111113", "#F4F4F5"),
        "accent_hover": ("#27272A", "#FFFFFF"),
        "accent_soft": ("#E4E4E7", "#24242A"),
        "accent_soft_hover": ("#D4D4D8", "#32323A"),
        "accent_text": ("#18181B", "#F4F4F5"),
        "on_accent": ("#FFFFFF", "#09090B"),
        "text_primary": ("#0F0F12", "#F4F4F6"),
        "text_secondary": ("#4A4A55", "#A9A9B5"),
        "text_muted": ("#5A5A66", "#8D8D99"),
        "switch_knob_off": ("#5A5A66", "#D4D4D8"),
        "accent_secondary": ("#111113", "#F4F4F5"),
        "logo_bg": ("#111113", "#F4F4F5"),
        "logo_bar": ("#A1A1AA", "#52525B"),
    },
    "instagram": {
        "app_bg": ("#FAF4F7", "#100A0F"),
        "sidebar_bg": ("#FFFFFF", "#160E15"),
        "card_bg": ("#FFFFFF", "#1C121A"),
        "subtle_bg": ("#F4E9EF", "#261924"),
        "hover_bg": ("#EBDAE3", "#332230"),
        "border": ("#E2CCD8", "#3A2537"),
        "input_border": ("#D0B2C3", "#50344C"),
        "accent": ("#BE185D", "#C91E63"),
        "accent_hover": ("#9D174D", "#A81852"),
        "accent_soft": ("#FCE7F3", "#38132A"),
        "accent_soft_hover": ("#FBCFE8", "#4B1A38"),
        "accent_text": ("#9D174D", "#F9A8D4"),
        "on_accent": ("#FFFFFF", "#FFFFFF"),
        "text_primary": ("#1A1016", "#FBF2F7"),
        "text_secondary": ("#5E4452", "#CBB0C0"),
        "text_muted": ("#6D5060", "#A88B9D"),
        "switch_knob_off": ("#6D5060", "#A88B9D"),
        "accent_secondary": ("#D97706", "#F59E0B"),
        "logo_bg": ("#BE185D", "#C91E63"),
        "logo_bar": ("#FBCFE8", "#FBCFE8"),
    },
    "reddit": {
        "app_bg": ("#FAF6F3", "#100B08"),
        "sidebar_bg": ("#FFFFFF", "#16100C"),
        "card_bg": ("#FFFFFF", "#1C1510"),
        "subtle_bg": ("#F4EBE5", "#261D16"),
        "hover_bg": ("#EBDDD3", "#34271E"),
        "border": ("#E4D2C5", "#3B2C21"),
        "input_border": ("#D3BAA8", "#503C2E"),
        "accent": ("#C2410C", "#FF5714"),
        "accent_hover": ("#9A3412", "#FF7640"),
        "accent_soft": ("#FFEDD5", "#381E10"),
        "accent_soft_hover": ("#FED7AA", "#4C2916"),
        "accent_text": ("#9A3412", "#FDBA74"),
        "on_accent": ("#FFFFFF", "#120905"),
        "text_primary": ("#1A120D", "#FBF4F0"),
        "text_secondary": ("#5E4739", "#CBB5A6"),
        "text_muted": ("#6D5242", "#A89182"),
        "switch_knob_off": ("#6D5242", "#D6C2B5"),
        "accent_secondary": ("#C2410C", "#FF5714"),
        "logo_bg": ("#C2410C", "#FF5714"),
        "logo_bar": ("#FED7AA", "#431407"),
    },
    "facebook": {
        "app_bg": ("#F3F6FB", "#090D14"),
        "sidebar_bg": ("#FFFFFF", "#0E141E"),
        "card_bg": ("#FFFFFF", "#131B29"),
        "subtle_bg": ("#E8EEF7", "#1B2537"),
        "hover_bg": ("#D9E3F2", "#25334B"),
        "border": ("#CCD8E8", "#293751"),
        "input_border": ("#B1C4DC", "#3B4E71"),
        "accent": ("#1664D4", "#2563EB"),
        "accent_hover": ("#1250AB", "#1D4ED8"),
        "accent_soft": ("#DBEAFE", "#132540"),
        "accent_soft_hover": ("#BFDBFE", "#1C355C"),
        "accent_text": ("#1E40AF", "#93C5FD"),
        "on_accent": ("#FFFFFF", "#FFFFFF"),
        "text_primary": ("#0D1522", "#F1F5FC"),
        "text_secondary": ("#3E506A", "#A4B6D0"),
        "text_muted": ("#4C607D", "#8397B5"),
        "switch_knob_off": ("#4C607D", "#8397B5"),
        "accent_secondary": ("#1664D4", "#2563EB"),
        "logo_bg": ("#1664D4", "#2563EB"),
        "logo_bar": ("#BFDBFE", "#BFDBFE"),
    },
}

SEMANTIC_THEME: dict[str, tuple[str, str]] = {
    "text_disabled": ("#7A8290", "#6B7280"),
    "skipped_text": ("#A16207", "#FACC15"),
    "success": ("#10B981", "#10B981"),
    "success_soft": ("#D1FAE5", "#0E2E25"),
    "success_soft_hover": ("#A7F3D0", "#143E31"),
    "success_text": ("#065F46", "#6EE7B7"),
    "warning": ("#D97706", "#F59E0B"),
    "warning_soft": ("#FEF3C7", "#2C200C"),
    "warning_soft_hover": ("#FDE68A", "#3F2D10"),
    "warning_text": ("#92400E", "#FCD34D"),
    "danger": ("#EF4444", "#EF4444"),
    "danger_soft": ("#FEE2E2", "#34151B"),
    "danger_soft_hover": ("#FECACA", "#4B1D25"),
    "danger_text": ("#991B1B", "#FCA5A5"),
    "neutral_btn_bg": ("#F1F5F9", "#1F222B"),
    "neutral_btn_hover": ("#FEE2E2", "#3A1C21"),
    "neutral_btn_text": ("#334155", "#CBD5E1"),
    "rose_soft": ("#FFE4E6", "#36101B"),
    "rose_text": ("#9F1239", "#FDA4AF"),
}

PLATFORM_GRADIENT_STRIPS: dict[str, tuple[tuple[str, str], tuple[str, str]]] = {
    "tiktok": (("#0F766E", "#25F4EE"), ("#E11D48", "#FE2C55")),
    "instagram": (("#BE185D", "#C91E63"), ("#D97706", "#F59E0B")),
}

LOG_TAG_COLORS: dict[str, dict[str, str]] = {
    "Light": {
        "timestamp": "#5B6472",
        "info": "#1E293B",
        "success": "#065F46",
        "warning": "#9A6700",
        "error": "#991B1B",
    },
    "Dark": {
        "timestamp": "#94A3B8",
        "info": "#E2E8F0",
        "success": "#6EE7B7",
        "warning": "#FCD34D",
        "error": "#FCA5A5",
    },
}

MODE_LABELS = {
    "MP4": "video_mp4",
    "MP3": "audio_mp3",
    "M4A": "audio_m4a",
    "WAV": "audio_wav",
}
MODE_TO_LABEL = {v: k for k, v in MODE_LABELS.items()}

MANUAL_CAP_KEYS = ["1080", "720", "480", "360"]

AUDIO_QUALITY_KEYS = ["320", "192", "128"]
AUDIO_QUALITY_STATIC = {"320": "320k", "192": "192k", "128": "128k"}

SUB_LANG_KEYS = ["en", "en_pt", "pt", "es", "all"]
SUB_LANG_STATIC = {"en": "EN", "en_pt": "EN+PT", "pt": "PT", "es": "ES"}

MEDIA_BADGE_KEYS: dict[str, str] = {
    "video": "media_video",
    "short": "media_short",
    "live": "media_live",
    "playlist": "media_playlist",
    "channel": "media_channel",
    "reel": "media_reel",
    "post": "media_post",
    "photo": "media_photo",
    "carousel": "media_carousel",
}

COOKIES_RECOMMENDED_PLATFORMS = {"instagram", "x", "facebook"}
COOKIE_BROWSER_LABELS = {
    "chrome": "Chrome",
    "edge": "Edge",
    "brave": "Brave",
    "firefox": "Firefox",
    "opera": "Opera",
}


def load_settings() -> dict[str, Any]:
    defaults: dict[str, Any] = {
        "output_dir": str(DEFAULT_OUTPUT_DIR),
        "mode": "video_mp4",
        "video_quality_mode": "best",
        "video_quality": "1080",
        "audio_quality": "192",
        "organize_playlist_folder": True,
        "skip_downloaded": True,
        "download_subtitles": False,
        "subtitle_lang": "en",
        "ignore_playlist": False,
        "ask_folder_each_time": False,
        "cookie_source": "none",
        "cookie_file": "",
        "appearance": "Dark",
        "language": "en",
    }
    saved: dict[str, Any] = {}
    if CONFIG_PATH.is_file():
        try:
            raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                saved = raw
                defaults.update(raw)
        except Exception:
            pass

    # Migrate legacy config.json that lacked video_quality_mode
    if "video_quality_mode" not in saved:
        legacy_q = str(saved.get("video_quality", "best"))
        if legacy_q == "best":
            defaults["video_quality_mode"] = "best"
            defaults["video_quality"] = "1080"
        elif legacy_q in MANUAL_CAP_KEYS:
            defaults["video_quality_mode"] = "manual"
            defaults["video_quality"] = legacy_q
        else:
            # e.g., legacy "2160" -> Best (Auto) automatically fetches 4K whenever a video supports it
            defaults["video_quality_mode"] = "best"
            defaults["video_quality"] = "1080"

    if defaults.get("mode") not in MODE_TO_LABEL:
        defaults["mode"] = "video_mp4"
    if defaults.get("video_quality_mode") not in ("best", "manual"):
        defaults["video_quality_mode"] = "best"
    if str(defaults.get("video_quality")) not in MANUAL_CAP_KEYS:
        defaults["video_quality"] = "1080"
    if str(defaults.get("audio_quality")) not in AUDIO_QUALITY_KEYS:
        defaults["audio_quality"] = "192"
    if defaults.get("subtitle_lang") not in SUB_LANG_KEYS:
        defaults["subtitle_lang"] = "en"
    if defaults.get("appearance") not in ("Dark", "Light"):
        defaults["appearance"] = "Dark"
    if defaults.get("language") not in VALID_LANG_CODES:
        defaults["language"] = "en"
    if str(defaults.get("cookie_source") or "none") not in COOKIE_SOURCES:
        defaults["cookie_source"] = "none"
    if not isinstance(defaults.get("cookie_file"), str):
        defaults["cookie_file"] = ""
    return defaults


def save_settings(settings: dict[str, Any]) -> None:
    try:
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(settings, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def _count_archive_entries() -> int:
    if not ARCHIVE_PATH.is_file():
        return 0
    try:
        return sum(1 for ln in ARCHIVE_PATH.read_text(encoding="utf-8").splitlines() if ln.strip())
    except Exception:
        return 0


def _safe_is_dir(path: Path) -> bool:
    try:
        return path.is_dir()
    except OSError:
        return False


def _resolve_initial_dir(path_str: str) -> str:
    """Return the nearest existing directory for the folder chooser dialog."""
    raw = (path_str or "").strip()
    candidate = Path(raw) if raw else DEFAULT_OUTPUT_DIR
    if _safe_is_dir(candidate):
        return str(candidate)
    for parent in candidate.parents:
        if _safe_is_dir(parent):
            return str(parent)
    return str(Path.home())


def _format_friendly_timestamp(raw: str) -> str:
    """Convert ISO timestamps like '2026-12-28T18:12:00' into '2026-12-28 18:12'."""
    s = (raw or "").strip()
    if not s:
        return ""
    # Replace ISO 'T' separator and drop trailing timezone/seconds cleanly
    if "T" in s:
        date_part, time_part = s.split("T", 1)
    elif " " in s:
        date_part, time_part = s.split(" ", 1)
    else:
        return s
    time_clean = time_part.rstrip("Z").split("+")[0].split(".")[0]
    parts = time_clean.split(":")
    if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
        return f"{date_part} {parts[0]}:{parts[1]}"
    return f"{date_part} {time_clean}" if time_clean else date_part


def _middle_ellipsize(text: str, max_chars: int = 34) -> str:
    """Middle-ellipsize long filesystem paths so drive and final folder stay visible."""
    s = text or ""
    if max_chars <= 5 or len(s) <= max_chars:
        return s
    # Keep a little more of the tail so the destination folder name is legible
    tail_len = max(10, int((max_chars - 3) * 0.56))
    head_len = max(4, (max_chars - 3) - tail_len)
    if head_len + 3 + tail_len >= len(s):
        return s
    return f"{s[:head_len]}...{s[-tail_len:]}"


def _make_rounded_thumbnail(
    img_bytes: bytes, size: tuple[int, int] = (148, 84), radius: int = 10
) -> Image.Image:
    pil_img = Image.open(io.BytesIO(img_bytes)).convert("RGBA")
    target_w, target_h = size
    src_w, src_h = pil_img.size
    if src_w > 0 and src_h > 0:
        scale = max(target_w / src_w, target_h / src_h)
        new_w, new_h = max(1, int(round(src_w * scale))), max(1, int(round(src_h * scale)))
        pil_img = pil_img.resize((new_w, new_h), Image.Resampling.LANCZOS)
        left = (new_w - target_w) // 2
        top = (new_h - target_h) // 2
        pil_img = pil_img.crop((left, top, left + target_w, top + target_h))
    mask = Image.new("L", size, 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle((0, 0, target_w, target_h), radius=radius, fill=255)
    rounded = Image.new("RGBA", size, (0, 0, 0, 0))
    rounded.paste(pil_img, (0, 0), mask)
    return rounded


def _is_descendant(widget: Any, ancestor: Any) -> bool:
    current = widget
    while current is not None:
        if current == ancestor:
            return True
        current = getattr(current, "master", None)
    return False


def _set_cursor_hand(widget: Any) -> None:
    try:
        widget.configure(cursor="hand2")
    except Exception:
        pass


class PillSegmentedButton(ctk.CTkSegmentedButton):
    """CTkSegmentedButton subclass supporting dynamic selected_text_color across themes."""

    def __init__(
        self, *args: Any, selected_text_color: str | tuple[str, str] = "#FFFFFF", **kwargs: Any
    ) -> None:
        self._selected_text_color = selected_text_color
        super().__init__(*args, **kwargs)
        self._refresh_button_text_colors()
        _set_cursor_hand(self)
        for btn in self._buttons_dict.values():
            _set_cursor_hand(btn)

    def _select_button_by_value(self, value: str) -> None:
        super()._select_button_by_value(value)
        if value in self._buttons_dict:
            self._buttons_dict[value].configure(text_color=self._selected_text_color)

    def _unselect_button_by_value(self, value: str) -> None:
        super()._unselect_button_by_value(value)
        if value in self._buttons_dict:
            self._buttons_dict[value].configure(text_color=self._sb_text_color)

    def _refresh_button_text_colors(self) -> None:
        for val, btn in self._buttons_dict.items():
            color = self._selected_text_color if val == self._current_value else self._sb_text_color
            btn.configure(text_color=color)
            _set_cursor_hand(btn)

    def configure(self, **kwargs: Any) -> Any:
        if "selected_text_color" in kwargs:
            self._selected_text_color = kwargs.pop("selected_text_color")
        result = super().configure(**kwargs)
        self._refresh_button_text_colors()
        return result


class SmartSwitch(ctk.CTkSwitch):
    """CTkSwitch subclass that renders separate high-contrast knob colors for ON and OFF."""

    def __init__(
        self,
        *args: Any,
        button_color_on: str | tuple[str, str] = "#FFFFFF",
        button_color_off: str | tuple[str, str] = "#A38B8E",
        **kwargs: Any,
    ) -> None:
        self._button_color_on = button_color_on
        self._button_color_off = button_color_off
        initial_color = button_color_off
        var = kwargs.get("variable")
        if var is not None:
            try:
                if bool(var.get()):
                    initial_color = button_color_on
            except Exception:
                pass
        kwargs.setdefault("button_color", initial_color)
        kwargs.setdefault("button_hover_color", initial_color)
        super().__init__(*args, **kwargs)
        _set_cursor_hand(self)

    def _draw(self, no_color_updates: bool = False) -> None:
        active_knob = self._button_color_on if self._check_state else self._button_color_off
        self._button_color = active_knob
        self._button_hover_color = active_knob
        super()._draw(no_color_updates=no_color_updates)

    def configure(self, require_redraw: bool = False, **kwargs: Any) -> Any:
        if "button_color_on" in kwargs:
            self._button_color_on = kwargs.pop("button_color_on")
            require_redraw = True
        if "button_color_off" in kwargs:
            self._button_color_off = kwargs.pop("button_color_off")
            require_redraw = True
        return super().configure(require_redraw=require_redraw, **kwargs)


class TubeFlowApp(ctk.CTk):
    def __init__(self) -> None:
        self.settings = load_settings()
        self._lang = str(self.settings.get("language", "en"))
        self._appearance_mode = str(self.settings.get("appearance", "Dark"))

        ctk.set_appearance_mode(self._appearance_mode)
        ctk.set_default_color_theme("blue")

        self._active_platform = "youtube"  # Always default to YouTube on launch
        self._current_status_tone = "accent"
        self._url_strip_width = 560
        self._url_strip_img: Optional[ctk.CTkImage] = None

        super().__init__()
        self.title(self._t("window_title"))
        self.configure(fg_color=self._theme()["app_bg"])
        self._icon_photo: Optional[tk.PhotoImage] = None
        self._apply_window_icon()

        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        win_w = min(980, max(860, screen_w - 72))
        win_h = min(720, max(620, screen_h - 80))
        pos_x = max(0, (screen_w - win_w) // 2)
        pos_y = max(0, (screen_h - win_h) // 2 - 12)
        self.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
        self.minsize(860, 620)

        # Runtime typography detection for crisp native Windows rendering
        try:
            avail_fonts = set(tkfont.families())
        except Exception:
            avail_fonts = set()
        self._heading_family = (
            "Segoe UI Variable Display"
            if "Segoe UI Variable Display" in avail_fonts
            else "Segoe UI"
        )
        self._body_family = (
            "Segoe UI Variable Text"
            if "Segoe UI Variable Text" in avail_fonts
            else "Segoe UI"
        )
        self._mono_family = "Cascadia Mono" if "Cascadia Mono" in avail_fonts else "Consolas"

        # Build crisp Pillow icons (static semantic + lazy per-platform cache)
        self._icons: dict[str, ctk.CTkImage] = {}
        self._platform_icon_cache: dict[str, dict[str, ctk.CTkImage]] = {}
        self._build_icons()

        # Pre-render crisp Pillow flag icons
        self._flag_images: dict[str, ctk.CTkImage] = {}
        for code, _short, _name in LANGUAGES:
            pil_flag = make_flag_image(code, size=(20, 14))
            self._flag_images[code] = ctk.CTkImage(
                light_image=pil_flag, dark_image=pil_flag, size=(20, 14)
            )
        self._lang_popup: Optional[ctk.CTkFrame] = None
        self._settings_lang_buttons: dict[str, ctk.CTkButton] = {}

        # Runtime state
        self._events: queue.Queue[tuple[str, dict[str, Any]]] = queue.Queue()
        self._cancel_event = threading.Event()
        self._pause_event = threading.Event()
        self._worker_thread: Optional[threading.Thread] = None
        self._active_task: str = ""  # "" | "download" | "inspect" | "update"
        self._busy = False
        self._progress_indeterminate = False
        self._is_idle_status = True
        self._env_info: Optional[dict[str, Any]] = None

        self._paused_session: Optional[SessionState] = None
        self._startup_session: Optional[SessionState] = None

        self._inspection: Optional[MediaInspection] = None
        self._last_thumb_bytes: Optional[bytes] = None
        self._inspected_url: str = ""
        self._playlist_vars: list[tuple[int, tk.BooleanVar]] = []
        self._playlist_check_widgets: list[tuple[str, ctk.CTkCheckBox]] = []
        self._playlist_filter_var = tk.StringVar(value="")
        self._preview_capped = False
        self._thumb_ctk_image: Optional[ctk.CTkImage] = None

        # URL placeholder state
        self._url_has_placeholder = False

        # Session statistics for Activity view & sidebar badge
        self._stat_completed = 0
        self._stat_skipped = 0
        self._stat_errors = 0
        self._unread_log_count = 0
        self._log_count = 0

        # Settings variables
        self._output_dir_var = tk.StringVar(value=self.settings["output_dir"])
        self._folder_entry_max_chars = 34
        self._output_dir_display_var = tk.StringVar(
            value=_middle_ellipsize(self.settings["output_dir"], self._folder_entry_max_chars)
        )
        self._output_dir_var.trace_add("write", lambda *_: self._refresh_folder_display())
        self._playlist_scroll: Optional[ctk.CTkScrollableFrame] = None
        self._ask_folder_var = tk.BooleanVar(value=bool(self.settings["ask_folder_each_time"]))
        self._organize_var = tk.BooleanVar(value=bool(self.settings["organize_playlist_folder"]))
        self._skip_var = tk.BooleanVar(value=bool(self.settings["skip_downloaded"]))
        self._subs_var = tk.BooleanVar(value=bool(self.settings["download_subtitles"]))
        self._ignore_playlist_var = tk.BooleanVar(value=bool(self.settings["ignore_playlist"]))

        self._current_mode = str(self.settings.get("mode", "video_mp4"))
        self._cookie_source = str(self.settings.get("cookie_source", "none"))
        self._cookie_file_var = tk.StringVar(value=str(self.settings.get("cookie_file", "")))
        self._cookie_source_label_var = tk.StringVar(value=self._cookie_source_to_label(self._cookie_source))
        self._platform_buttons: dict[str, ctk.CTkButton] = {}
        self._platform_indicators: dict[str, ctk.CTkFrame] = {}
        self._platform_cells: dict[str, ctk.CTkFrame] = {}
        self._warn_switch_target: Optional[str] = None
        self._video_quality_mode = str(self.settings.get("video_quality_mode", "best"))
        self._manual_cap_value = str(self.settings.get("video_quality", "1080"))
        self._active_manual_height = self._manual_cap_value
        self._custom_manual_height: Optional[str] = None
        self._detected_resolutions: list[VideoResolutionOption] = []
        self._manual_label_to_height: dict[str, str] = {}
        self._manual_dropdown_var = tk.StringVar(value="")

        self._audio_quality_value = str(self.settings.get("audio_quality", "192"))
        self._current_sub_lang = str(self.settings.get("subtitle_lang", "en"))
        self._sub_lang_label_var = tk.StringVar(value=self._sub_lang_to_label(self._current_sub_lang))
        self._current_view_key = "download"

        # Dynamic quality widget references (populated by _build_download_view / _render_quality_body)
        self._quality_body_mode: str = ""
        self.quality_mode_selector: Optional[PillSegmentedButton] = None
        self.manual_quality_menu: Optional[ctk.CTkOptionMenu] = None
        self.lbl_quality_hint: Optional[ctk.CTkLabel] = None
        self.btn_inspect_hint: Optional[ctk.CTkButton] = None
        self.audio_quality_selector: Optional[PillSegmentedButton] = None
        self.wav_note_pill: Optional[ctk.CTkLabel] = None
        self.filter_entry: Optional[ctk.CTkEntry] = None
        self.stat_cards: list[ctk.CTkFrame] = []

        self._build_ui()
        self._configure_log_tags()
        self._sync_platform_ui()
        self._sync_cookie_ui()
        self._set_url_placeholder(True)
        self._sync_quality_controls(force_rebuild=True)
        self._sync_subtitle_controls()
        self._sync_action_buttons()
        self._sync_settings_lang_buttons()
        self._refresh_archive_label()
        self._refresh_activity_stats()
        self._on_nav_change_key("download")
        self._apply_platform_theme()
        self._check_saved_session()
        self._check_environment_async()

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.bind("<Control-Return>", lambda _e: self._on_primary_download_click())
        self.bind("<Escape>", lambda _e: self._close_lang_popup())
        self.bind("<Button-1>", self._on_root_click, add="+")
        self.after(60, self._poll_events)

    # ------------------------------------------------------------------
    # Theme, Icons, Fonts & Window Icon helpers
    # ------------------------------------------------------------------
    def _theme(self) -> dict[str, tuple[str, str]]:
        return PLATFORM_THEMES[self._active_platform]

    def _media_badge_colors(self, media_type: str) -> tuple[str, tuple[str, str], tuple[str, str]]:
        t = self._theme()
        s = SEMANTIC_THEME
        key = MEDIA_BADGE_KEYS.get(media_type, "media_video")
        if media_type in ("short", "live", "reel"):
            if self._active_platform == "tiktok":
                return (key, s["rose_soft"], s["rose_text"])
            return (key, s["danger_soft"], s["danger_text"])
        if media_type in ("playlist", "photo"):
            return (key, s["success_soft"], s["success_text"])
        if media_type in ("channel", "carousel"):
            return (key, s["warning_soft"], s["warning_text"])
        return (key, t["accent_soft"], t["accent_text"])

    def _build_icons(self) -> None:
        s = SEMANTIC_THEME
        n_light, n_dark = s["neutral_btn_text"]
        w_light, w_dark = s["warning_text"]
        d_light, d_dark = s["danger_text"]
        dis_light, dis_dark = s["text_disabled"]
        ok_light, ok_dark = s["success_text"]
        t_sec_l, t_sec_d = ("#475569", "#9CA3AF")

        self._icons = {
            "pause": make_icon("pause", w_light, w_dark, 14),
            "pause_disabled": make_icon("pause", dis_light, dis_dark, 14),
            "stop_neutral": make_icon("stop", n_light, n_dark, 14),
            "stop_danger": make_icon("stop", d_light, d_dark, 14),
            "stop_disabled": make_icon("stop", dis_light, dis_dark, 14),
            "trash_danger": make_icon("trash", d_light, d_dark, 14),
            "alert": make_icon("alert", w_light, w_dark, 18),
            "cookie_success": make_icon("cookie", ok_light, ok_dark, 14),
            "sun": make_icon("sun", t_sec_l, t_sec_d, 14),
            "moon": make_icon("moon", t_sec_l, t_sec_d, 14),
            "image": make_icon("image", t_sec_l, t_sec_d, 14),
            "open_external": make_icon("open_external", "#0F172A", "#F4F4FA", 14),
            "copy": make_icon("copy", "#0F172A", "#F4F4FA", 14),
            "close": make_icon("close", t_sec_l, t_sec_d, 13),
            "chevron_down": make_icon("chevron_down", t_sec_l, t_sec_d, 13),
        }

    def _get_platform_icons(self, platform: str) -> dict[str, ctk.CTkImage]:
        cached = self._platform_icon_cache.get(platform)
        if cached is not None:
            return cached

        t = PLATFORM_THEMES[platform]
        p_l, p_d = t["text_primary"]
        s_l, s_d = t["text_secondary"]
        a_l, a_d = t["accent_text"]
        o_l, o_d = t["on_accent"]

        if platform == "tiktok":
            brand = make_brand_logo(
                36,
                bg_hex=t["logo_bg"],
                glyph_hex=("#F2F9FA", "#F2F9FA"),
                bar_hex=("#0F766E", "#25F4EE"),
                bar_end_hex=("#E11D48", "#FE2C55"),
                outline_hex=("#25F4EE", "#25F4EE"),
            )
        elif platform == "instagram":
            brand = make_brand_logo(
                36,
                bg_hex=t["logo_bg"],
                glyph_hex=t["on_accent"],
                bar_hex=("#FBCFE8", "#FBCFE8"),
                bar_end_hex=("#D97706", "#F59E0B"),
            )
        else:
            brand = make_brand_logo(
                36,
                bg_hex=t["logo_bg"],
                glyph_hex=t["on_accent"],
                bar_hex=t["logo_bar"],
            )

        icons: dict[str, ctk.CTkImage] = {
            "brand": brand,
            "nav_download_active": make_icon("download", a_l, a_d, 17),
            "nav_download_idle": make_icon("download", s_l, s_d, 17),
            "nav_activity_active": make_icon("activity", a_l, a_d, 17),
            "nav_activity_idle": make_icon("activity", s_l, s_d, 17),
            "nav_settings_active": make_icon("settings", a_l, a_d, 17),
            "nav_settings_idle": make_icon("settings", s_l, s_d, 17),
            "paste": make_icon("paste", p_l, p_d, 14),
            "trash": make_icon("trash", s_l, s_d, 14),
            "search": make_icon("search", a_l, a_d, 14),
            "search_muted": make_icon("search", s_l, s_d, 14),
            "folder": make_icon("folder", a_l, a_d, 14),
            "open_external": make_icon("open_external", p_l, p_d, 14),
            "copy": make_icon("copy", p_l, p_d, 14),
            "close": make_icon("close", s_l, s_d, 13),
            "download_cta": make_icon("download", o_l, o_d, 16),
            "play_cta": make_icon("play", o_l, o_d, 15),
            "refresh_cta": make_icon("refresh", o_l, o_d, 14),
            "refresh_muted": make_icon("refresh", s_l, s_d, 14),
            "sliders": make_icon("sliders", a_l, a_d, 14),
            "check": make_icon("check", a_l, a_d, 14),
            "link": make_icon("link", a_l, a_d, 14),
            "cookie": make_icon("cookie", a_l, a_d, 14),
            "cookie_muted": make_icon("cookie", s_l, s_d, 14),
        }
        for plat in PLATFORMS:
            if plat == "tiktok":
                icons[f"plat_{plat}_active"] = make_tiktok_chromatic_icon(14)
                icons[f"plat_{plat}_badge"] = make_tiktok_chromatic_icon(12)
            else:
                pt_l, pt_d = PLATFORM_THEMES[plat]["accent_text"]
                icons[f"plat_{plat}_active"] = make_icon(f"plat_{plat}", pt_l, pt_d, 14)
                icons[f"plat_{plat}_badge"] = make_icon(f"plat_{plat}", pt_l, pt_d, 12)
            icons[f"plat_{plat}_idle"] = make_icon(f"plat_{plat}", s_l, s_d, 14)

        self._platform_icon_cache[platform] = icons
        return icons

    def _font(
        self,
        size: int = 12,
        weight: str = "normal",
        mono: bool = False,
        heading: bool = False,
    ) -> ctk.CTkFont:
        if mono:
            fam = self._mono_family
        elif heading:
            fam = self._heading_family
        else:
            fam = self._body_family
        return ctk.CTkFont(family=fam, size=size, weight=weight)

    def _apply_window_icon(self) -> None:
        assets_dir = RESOURCE_DIR / "assets"
        try:
            if sys.platform == "win32":
                ico_path = assets_dir / "icon.ico"
                if ico_path.is_file():
                    self.iconbitmap(str(ico_path))
                    return
            png_path = assets_dir / "icon.png"
            if png_path.is_file():
                self._icon_photo = tk.PhotoImage(file=str(png_path))
                self.iconphoto(True, self._icon_photo)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # i18n helpers
    # ------------------------------------------------------------------
    def _t(self, key: str, **kwargs: Any) -> str:
        return tr(self._lang, key, **kwargs)

    def _lang_name(self, code: str) -> str:
        for c, _short, name in LANGUAGES:
            if c == code:
                return name
        return "English"

    def _theme_labels(self) -> list[str]:
        return [self._t("theme_dark"), self._t("theme_light")]

    def _theme_mode_to_label(self, mode: str) -> str:
        return self._t("theme_light") if mode == "Light" else self._t("theme_dark")

    def _quality_mode_labels(self) -> list[str]:
        return [self._t("qual_best_auto"), self._t("qual_manual")]

    def _quality_mode_to_label(self, mode: str) -> str:
        return self._t("qual_manual") if mode == "manual" else self._t("qual_best_auto")

    def _manual_cap_labels(self) -> dict[str, str]:
        return {
            self._t("cap_1080"): "1080",
            self._t("cap_720"): "720",
            self._t("cap_480"): "480",
            self._t("cap_360"): "360",
        }

    def _audio_quality_labels(self) -> dict[str, str]:
        return {"320k": "320", "192k": "192", "128k": "128"}

    def _audio_quality_to_label(self, value: str) -> str:
        return AUDIO_QUALITY_STATIC.get(value, "192k")

    def _sub_lang_labels(self) -> dict[str, str]:
        return {
            "EN": "en",
            "EN+PT": "en_pt",
            "PT": "pt",
            "ES": "es",
            self._t("sub_all"): "all",
        }

    def _sub_lang_to_label(self, value: str) -> str:
        if value == "all":
            return self._t("sub_all")
        return SUB_LANG_STATIC.get(value, "EN")

    def _cookie_source_labels(self) -> dict[str, str]:
        mapping: dict[str, str] = {self._t("cookie_none"): "none"}
        for key, lbl in COOKIE_BROWSER_LABELS.items():
            mapping[lbl] = key
        mapping[self._t("cookie_file")] = "file"
        return mapping

    def _cookie_source_to_label(self, value: str) -> str:
        if value == "none":
            return self._t("cookie_none")
        if value == "file":
            return self._t("cookie_file")
        return COOKIE_BROWSER_LABELS.get(value, self._t("cookie_none"))

    def _platform_placeholder(self) -> str:
        return self._t(f"ph_{self._active_platform}")

    def _get_effective_video_quality(self) -> str:
        if self._video_quality_mode == "best":
            return "best"
        if self._detected_resolutions:
            return str(self._active_manual_height or self._manual_cap_value)
        if self._custom_manual_height:
            return str(self._custom_manual_height)
        return str(self._manual_cap_value)

    # ------------------------------------------------------------------
    # URL placeholder helpers
    # ------------------------------------------------------------------
    def _set_url_placeholder(self, show: bool) -> None:
        t = self._theme()
        if show:
            self._url_has_placeholder = True
            self.url_textbox.delete("1.0", "end")
            self.url_textbox.insert("1.0", self._platform_placeholder())
            self.url_textbox.configure(text_color=t["text_muted"])
        elif not show and self._url_has_placeholder:
            self._url_has_placeholder = False
            self.url_textbox.delete("1.0", "end")
            self.url_textbox.configure(text_color=t["text_primary"])

    def _get_url_text(self) -> str:
        if self._url_has_placeholder:
            return ""
        return self.url_textbox.get("1.0", "end").strip()

    def _set_url_text(self, text: str) -> None:
        clean = text.strip()
        if not clean:
            self._set_url_placeholder(True)
            return
        self._url_has_placeholder = False
        self.url_textbox.configure(text_color=self._theme()["text_primary"])
        self.url_textbox.delete("1.0", "end")
        self.url_textbox.insert("1.0", clean)

    def _on_url_focus_in(self, _event: Optional[tk.Event] = None) -> None:
        self.url_textbox.configure(border_color=self._theme()["accent"])
        if self._url_has_placeholder:
            self._set_url_placeholder(False)

    def _on_url_focus_out(self, _event: Optional[tk.Event] = None) -> None:
        self.url_textbox.configure(border_color=self._theme()["input_border"])
        if not self._get_url_text():
            self._set_url_placeholder(True)

    def _on_url_content_changed(self, _event: Optional[tk.Event] = None) -> None:
        """Clear stale detections and validate pasted URLs against the selected platform."""
        if self._url_has_placeholder:
            self._hide_platform_warning()
            return
        urls = normalize_urls(self._get_url_text())
        if self._detected_resolutions:
            if len(urls) != 1 or urls[0] != self._inspected_url:
                self._detected_resolutions = []
                self._custom_manual_height = None
                self._sync_quality_controls()
        elif self._custom_manual_height and (len(urls) != 1 or urls[0] != self._inspected_url):
            self._custom_manual_height = None
            self._sync_quality_controls()
        self._validate_current_urls_ui()

    # ------------------------------------------------------------------
    # Shell Construction: Left Sidebar Rail + Main Stage
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=0, minsize=216)
        self.grid_columnconfigure(1, weight=0, minsize=1)
        self.grid_columnconfigure(2, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._build_sidebar()

        # Vertical hairline divider between sidebar and main content stage
        self.sidebar_divider = ctk.CTkFrame(
            self, width=1, corner_radius=0, fg_color=self._theme()["border"]
        )
        self.sidebar_divider.grid(row=0, column=1, sticky="ns")

        # Main stage container
        self.main_stage = ctk.CTkFrame(self, corner_radius=0, fg_color=self._theme()["app_bg"])
        self.main_stage.grid(row=0, column=2, sticky="nsew")
        self.main_stage.grid_columnconfigure(0, weight=1)
        self.main_stage.grid_rowconfigure(0, weight=1)

        self.view_download = ctk.CTkFrame(self.main_stage, fg_color="transparent")
        self.view_activity = ctk.CTkFrame(self.main_stage, fg_color="transparent")
        self.view_settings = ctk.CTkFrame(self.main_stage, fg_color="transparent")

        self._build_download_view()
        self._build_activity_view()
        self._build_settings_view()

    def _build_sidebar(self) -> None:
        t = self._theme()
        p_icons = self._get_platform_icons(self._active_platform)
        sb = ctk.CTkFrame(self, width=216, corner_radius=0, fg_color=t["sidebar_bg"])
        sb.grid(row=0, column=0, sticky="nsew")
        sb.grid_propagate(False)
        sb.grid_columnconfigure(0, weight=1)
        sb.grid_rowconfigure(2, weight=1)  # Spacer pushes bottom dock down
        self.sidebar_frame = sb

        # Brand lockup
        brand = ctk.CTkFrame(sb, fg_color="transparent")
        brand.grid(row=0, column=0, sticky="ew", padx=18, pady=(20, 18))
        brand.grid_columnconfigure(1, weight=1)

        self.brand_logo_lbl = ctk.CTkLabel(brand, text="", image=p_icons["brand"])
        self.brand_logo_lbl.grid(row=0, column=0, rowspan=2, sticky="w", padx=(0, 10))
        self.brand_title_lbl = ctk.CTkLabel(
            brand,
            text="TubeFlow",
            font=self._font(18, "bold", heading=True),
            text_color=t["text_primary"],
            anchor="w",
        )
        self.brand_title_lbl.grid(row=0, column=1, sticky="sw")
        self.lbl_brand_tagline = ctk.CTkLabel(
            brand,
            text=self._t("brand_tagline"),
            font=self._font(10),
            text_color=t["text_muted"],
            anchor="w",
        )
        self.lbl_brand_tagline.grid(row=1, column=1, sticky="nw")

        # Navigation stack
        nav_box = ctk.CTkFrame(sb, fg_color="transparent")
        nav_box.grid(row=1, column=0, sticky="ew", padx=12)
        nav_box.grid_columnconfigure(0, weight=1)

        self._nav_buttons: dict[str, ctk.CTkButton] = {}
        for idx, key in enumerate(("download", "activity", "settings")):
            btn = ctk.CTkButton(
                nav_box,
                text=f"  {self._t(f'nav_{key}')}",
                image=p_icons[f"nav_{key}_idle"],
                compound="left",
                anchor="w",
                height=40,
                corner_radius=12,
                fg_color="transparent",
                hover_color=t["hover_bg"],
                text_color=t["text_secondary"],
                font=self._font(13, "bold"),
                command=lambda k=key: self._on_nav_change_key(k),
            )
            btn.grid(row=idx, column=0, sticky="ew", pady=(0, 4))
            _set_cursor_hand(btn)
            self._nav_buttons[key] = btn

        # Unread / error badge overlaid on the right edge of the Activity nav row
        self.lbl_activity_badge = ctk.CTkLabel(
            nav_box,
            text="",
            height=18,
            corner_radius=9,
            fg_color=t["accent_soft"],
            text_color=t["accent_text"],
            font=self._font(10, "bold"),
            padx=6,
        )
        # Shown dynamically via place() when count > 0

        # Bottom utility dock
        dock = ctk.CTkFrame(sb, fg_color="transparent")
        dock.grid(row=3, column=0, sticky="ew", padx=12, pady=(8, 16))
        dock.grid_columnconfigure(0, weight=1)

        self.sidebar_dock_divider = ctk.CTkFrame(dock, height=1, fg_color=t["border"])
        self.sidebar_dock_divider.grid(row=0, column=0, sticky="ew", pady=(0, 12))

        # Engine status pill (clickable -> opens Settings)
        self.engine_pill = ctk.CTkFrame(
            dock,
            corner_radius=11,
            fg_color=t["subtle_bg"],
            border_width=1,
            border_color=t["border"],
        )
        self.engine_pill.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        self.engine_pill.grid_columnconfigure(1, weight=1)
        _set_cursor_hand(self.engine_pill)

        self.lbl_env_dot = ctk.CTkLabel(
            self.engine_pill,
            text="",
            width=8,
            height=8,
            corner_radius=4,
            fg_color=t["text_muted"],
        )
        self.lbl_env_dot.grid(row=0, column=0, padx=(10, 7), pady=9)

        self.lbl_env_status = ctk.CTkLabel(
            self.engine_pill,
            text=f"yt-dlp v{get_yt_dlp_version()}",
            font=self._font(10, "bold"),
            text_color=t["text_secondary"],
            anchor="w",
        )
        self.lbl_env_status.grid(row=0, column=1, sticky="ew", padx=(0, 8), pady=7)
        for w in (self.engine_pill, self.lbl_env_dot, self.lbl_env_status):
            _set_cursor_hand(w)
            w.bind("<Button-1>", lambda _e: self._on_nav_change_key("settings"))

        # Theme switcher
        self.sidebar_theme_selector = PillSegmentedButton(
            dock,
            values=self._theme_labels(),
            height=32,
            corner_radius=11,
            border_width=2,
            fg_color=t["subtle_bg"],
            selected_color=t["accent"],
            selected_hover_color=t["accent_hover"],
            unselected_color=t["subtle_bg"],
            unselected_hover_color=t["hover_bg"],
            text_color=t["text_secondary"],
            selected_text_color=t["on_accent"],
            font=self._font(11, "bold"),
            command=self._on_theme_change,
        )
        self.sidebar_theme_selector.set(self._theme_mode_to_label(self._appearance_mode))
        self.sidebar_theme_selector.grid(row=2, column=0, sticky="ew", pady=(0, 8))

        # Language switcher button
        self.btn_lang = ctk.CTkButton(
            dock,
            text=f"  {self._lang_name(self._lang)}",
            image=self._flag_images[self._lang],
            compound="left",
            anchor="w",
            height=34,
            corner_radius=11,
            fg_color=t["subtle_bg"],
            hover_color=t["hover_bg"],
            border_width=1,
            border_color=t["border"],
            text_color=t["text_primary"],
            font=self._font(11, "bold"),
            command=self._toggle_lang_popup,
        )
        self.btn_lang.grid(row=3, column=0, sticky="ew")
        _set_cursor_hand(self.btn_lang)

    # ------------------------------------------------------------------
    # Download View (Scrollable Canvas + Sticky Action & Progress Dock)
    # ------------------------------------------------------------------
    def _build_download_view(self) -> None:
        t = self._theme()
        s = SEMANTIC_THEME
        p_icons = self._get_platform_icons(self._active_platform)
        v = self.view_download
        v.grid_columnconfigure(0, weight=1)
        v.grid_rowconfigure(2, weight=1)

        # Row 0: Top Page Bar
        page_bar = ctk.CTkFrame(v, fg_color="transparent")
        page_bar.grid(row=0, column=0, sticky="ew", padx=22, pady=(12, 6))
        page_bar.grid_columnconfigure(0, weight=1)

        title_row = ctk.CTkFrame(page_bar, fg_color="transparent")
        title_row.grid(row=0, column=0, sticky="w")

        self.lbl_dl_heading = ctk.CTkLabel(
            title_row,
            text=self._t("nav_download"),
            font=self._font(22, "bold", heading=True),
            text_color=t["text_primary"],
            anchor="w",
        )
        self.lbl_dl_heading.grid(row=0, column=0, sticky="w")

        self.platform_badge_pill = ctk.CTkLabel(
            title_row,
            text=f" {PLATFORM_DISPLAY_NAMES[self._active_platform]}",
            image=p_icons[f"plat_{self._active_platform}_badge"],
            compound="left",
            corner_radius=8,
            fg_color=t["accent_soft"],
            text_color=t["accent_text"],
            font=self._font(11, "bold"),
            padx=9,
            pady=2,
        )
        self.platform_badge_pill.grid(row=0, column=1, sticky="w", padx=(10, 0), pady=(2, 0))

        self.lbl_dl_subtitle = ctk.CTkLabel(
            page_bar,
            text=self._t("download_subtitle"),
            font=self._font(12),
            text_color=t["text_secondary"],
            anchor="w",
        )
        self.lbl_dl_subtitle.grid(row=1, column=0, sticky="w", pady=(1, 0))

        self.btn_header_open_folder = ctk.CTkButton(
            page_bar,
            text=self._t("btn_open_folder_short"),
            image=p_icons["open_external"],
            compound="left",
            height=34,
            corner_radius=11,
            fg_color=t["card_bg"],
            hover_color=t["hover_bg"],
            border_width=1,
            border_color=t["border"],
            text_color=t["text_primary"],
            font=self._font(12, "bold"),
            command=self._open_folder,
        )
        self.btn_header_open_folder.grid(row=0, column=1, rowspan=2, sticky="e")
        _set_cursor_hand(self.btn_header_open_folder)

        # Row 1: Strict Top Platform Selector Bar with 2px active bottom indicator pill
        self.platform_bar = ctk.CTkFrame(
            v,
            corner_radius=13,
            border_width=1,
            border_color=t["border"],
            fg_color=t["card_bg"],
        )
        self.platform_bar.grid(row=1, column=0, sticky="ew", padx=22, pady=(0, 6))
        self._platform_buttons = {}
        self._platform_indicators = {}
        self._platform_cells = {}
        for idx, plat in enumerate(PLATFORMS):
            self.platform_bar.grid_columnconfigure(idx, weight=1, uniform="plat")
            cell = ctk.CTkFrame(self.platform_bar, fg_color="transparent")
            pad_l = 4 if idx == 0 else 2
            pad_r = 4 if idx == len(PLATFORMS) - 1 else 2
            cell.grid(row=0, column=idx, sticky="ew", padx=(pad_l, pad_r), pady=(4, 2))
            cell.grid_columnconfigure(0, weight=1)
            self._platform_cells[plat] = cell

            btn = ctk.CTkButton(
                cell,
                text=PLATFORM_DISPLAY_NAMES[plat],
                image=p_icons[f"plat_{plat}_idle"],
                compound="left",
                width=0,
                height=30,
                corner_radius=9,
                border_width=1,
                border_color=t["card_bg"],
                fg_color="transparent",
                hover_color=t["hover_bg"],
                text_color=t["text_secondary"],
                font=self._font(11, "bold"),
                command=lambda p=plat: self._on_platform_change(p),
            )
            btn.grid(row=0, column=0, sticky="ew")
            _set_cursor_hand(btn)
            self._platform_buttons[plat] = btn

            indicator = ctk.CTkFrame(
                cell,
                height=3,
                corner_radius=2,
                fg_color="transparent",
            )
            indicator.grid(row=1, column=0, sticky="ew", padx=20, pady=(2, 2))
            self._platform_indicators[plat] = indicator

        # Row 2: Scrollable Workspace Canvas
        self.dl_scroll = ctk.CTkScrollableFrame(
            v,
            corner_radius=0,
            fg_color=t["app_bg"],
            scrollbar_button_color=t["border"],
            scrollbar_button_hover_color=t["accent"],
        )
        self.dl_scroll.grid(row=2, column=0, sticky="nsew", padx=(14, 10), pady=(0, 4))
        self.dl_scroll.grid_columnconfigure(0, weight=1)

        canvas = self.dl_scroll

        # Row 0 (inside scroll): Recovery banner (hidden until needed)
        self.recovery_banner = ctk.CTkFrame(
            canvas,
            corner_radius=14,
            border_width=1,
            border_color=s["warning"],
            fg_color=s["warning_soft"],
            bg_color=t["app_bg"],
        )
        self.recovery_banner.grid_columnconfigure(1, weight=1)

        # Row 1 (inside scroll): Source Link Card with sleek inset top accent pill bar
        self.url_card = ctk.CTkFrame(
            canvas,
            corner_radius=16,
            border_width=1,
            border_color=t["border"],
            fg_color=t["card_bg"],
            bg_color=t["app_bg"],
        )
        self.url_card.grid(row=1, column=0, sticky="ew", padx=(8, 16), pady=(2, 7))
        self.url_card.grid_columnconfigure(0, weight=1)

        self.url_strip_host = ctk.CTkFrame(
            self.url_card,
            height=3,
            corner_radius=2,
            fg_color=t["accent"],
            bg_color=t["card_bg"],
        )
        self.url_strip_host.grid(row=0, column=0, sticky="ew", padx=18, pady=(8, 0))
        self.url_strip_host.grid_propagate(False)
        self.url_strip_host.grid_columnconfigure(0, weight=1)
        self.url_strip_grad_lbl = ctk.CTkLabel(
            self.url_strip_host,
            text="",
            height=3,
            corner_radius=0,
            fg_color="transparent",
        )
        self.url_strip_host.bind("<Configure>", self._on_url_strip_configure, add="+")

        url_top = ctk.CTkFrame(self.url_card, fg_color="transparent")
        url_top.grid(row=1, column=0, sticky="ew", padx=18, pady=(6, 5))
        url_top.grid_columnconfigure(1, weight=1)

        self.url_link_icon = ctk.CTkLabel(url_top, text="", image=p_icons["link"])
        self.url_link_icon.grid(row=0, column=0, sticky="w", padx=(0, 6))
        self.lbl_sec_link = ctk.CTkLabel(
            url_top,
            text=self._t("sec_youtube_link"),
            font=self._font(11, "bold"),
            text_color=t["text_muted"],
        )
        self.lbl_sec_link.grid(row=0, column=1, sticky="w")

        self.btn_paste = ctk.CTkButton(
            url_top,
            text=self._t("btn_paste"),
            image=p_icons["paste"],
            compound="left",
            width=78,
            height=28,
            corner_radius=10,
            fg_color=t["subtle_bg"],
            hover_color=t["hover_bg"],
            text_color=t["text_primary"],
            font=self._font(11, "bold"),
            command=self._paste_clipboard,
        )
        self.btn_paste.grid(row=0, column=2, padx=(0, 6))
        _set_cursor_hand(self.btn_paste)

        self.btn_clear_urls = ctk.CTkButton(
            url_top,
            text=self._t("btn_clear"),
            image=p_icons["trash"],
            compound="left",
            width=78,
            height=28,
            corner_radius=10,
            fg_color=t["subtle_bg"],
            hover_color=t["hover_bg"],
            text_color=t["text_secondary"],
            font=self._font(11, "bold"),
            command=self._clear_urls,
        )
        self.btn_clear_urls.grid(row=0, column=3)
        _set_cursor_hand(self.btn_clear_urls)

        self.url_textbox = ctk.CTkTextbox(
            self.url_card,
            height=54,
            corner_radius=12,
            border_width=1,
            border_color=t["input_border"],
            fg_color=t["subtle_bg"],
            text_color=t["text_primary"],
            font=self._font(13),
        )
        self.url_textbox.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 7))
        self.url_textbox.bind("<FocusIn>", self._on_url_focus_in, add="+")
        self.url_textbox.bind("<FocusOut>", self._on_url_focus_out, add="+")
        self.url_textbox.bind("<KeyRelease>", self._on_url_content_changed, add="+")
        self._bind_textbox_context_menu(self.url_textbox)

        # Inline strict platform mismatch warning bar (hidden until triggered)
        self.platform_warn_bar = ctk.CTkFrame(
            self.url_card,
            corner_radius=10,
            border_width=1,
            border_color=s["warning"],
            fg_color=s["warning_soft"],
        )
        self.platform_warn_bar.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(self.platform_warn_bar, text="", image=self._icons["alert"]).grid(
            row=0, column=0, sticky="w", padx=(10, 6), pady=6
        )
        self.lbl_platform_warn = ctk.CTkLabel(
            self.platform_warn_bar,
            text="",
            font=self._font(11, "bold"),
            text_color=s["warning_text"],
            anchor="w",
        )
        self.lbl_platform_warn.grid(row=0, column=1, sticky="ew", pady=6)

        self.btn_switch_platform = ctk.CTkButton(
            self.platform_warn_bar,
            text="",
            height=26,
            corner_radius=8,
            fg_color=t["accent"],
            hover_color=t["accent_hover"],
            text_color=t["on_accent"],
            font=self._font(11, "bold"),
            command=self._apply_suggested_platform,
        )
        _set_cursor_hand(self.btn_switch_platform)

        url_bottom = ctk.CTkFrame(self.url_card, fg_color="transparent")
        url_bottom.grid(row=4, column=0, sticky="ew", padx=18, pady=(0, 9))
        url_bottom.grid_columnconfigure(1, weight=1)

        self.btn_inspect = ctk.CTkButton(
            url_bottom,
            text=self._t("btn_preview"),
            image=p_icons["search"],
            compound="left",
            height=32,
            corner_radius=11,
            fg_color=t["accent_soft"],
            hover_color=t["accent_soft_hover"],
            text_color=t["accent_text"],
            font=self._font(12, "bold"),
            command=self._start_inspect,
        )
        self.btn_inspect.grid(row=0, column=0, sticky="w")
        _set_cursor_hand(self.btn_inspect)

        self.sw_ignore_playlist = SmartSwitch(
            url_bottom,
            text=self._t("sw_single_video"),
            variable=self._ignore_playlist_var,
            progress_color=t["accent"],
            fg_color=t["subtle_bg"],
            button_color_on=t["on_accent"],
            button_color_off=t["switch_knob_off"],
            text_color=t["text_secondary"],
            font=self._font(12),
            command=self._persist_settings,
        )
        self.sw_ignore_playlist.grid(row=0, column=2, sticky="e")

        # Row 2 (inside scroll): Smart Media Preview Card (hidden until inspected)
        self.preview_card = ctk.CTkFrame(
            canvas,
            corner_radius=16,
            border_width=1,
            border_color=t["accent_soft_hover"],
            fg_color=t["card_bg"],
            bg_color=t["app_bg"],
        )
        self.preview_card.grid_columnconfigure(0, weight=1)

        # Row 3 (inside scroll): Output Bento Row (2 equal columns)
        bento = ctk.CTkFrame(canvas, fg_color="transparent")
        bento.grid(row=3, column=0, sticky="ew", padx=(8, 16), pady=(0, 4))
        bento.grid_columnconfigure(0, weight=11, uniform="bento")
        bento.grid_columnconfigure(1, weight=10, uniform="bento")

        # Left Bento Card: Format & Smart Quality
        self.fmt_card = ctk.CTkFrame(
            bento,
            corner_radius=16,
            border_width=1,
            border_color=t["border"],
            fg_color=t["card_bg"],
            bg_color=t["app_bg"],
        )
        self.fmt_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.fmt_card.grid_columnconfigure(0, weight=1)

        self.lbl_sec_format = ctk.CTkLabel(
            self.fmt_card,
            text=self._t("sec_format"),
            font=self._font(11, "bold"),
            text_color=t["text_muted"],
        )
        self.lbl_sec_format.grid(row=0, column=0, sticky="w", padx=18, pady=(10, 4))

        self.mode_selector = PillSegmentedButton(
            self.fmt_card,
            values=list(MODE_LABELS.keys()),
            height=32,
            corner_radius=11,
            border_width=2,
            fg_color=t["subtle_bg"],
            selected_color=t["accent"],
            selected_hover_color=t["accent_hover"],
            unselected_color=t["subtle_bg"],
            unselected_hover_color=t["hover_bg"],
            text_color=t["text_primary"],
            selected_text_color=t["on_accent"],
            font=self._font(12, "bold"),
            command=self._on_mode_change,
        )
        self.mode_selector.set(MODE_TO_LABEL.get(self._current_mode, "MP4"))
        self.mode_selector.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 9))

        qual_header = ctk.CTkFrame(self.fmt_card, fg_color="transparent")
        qual_header.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 4))
        qual_header.grid_columnconfigure(0, weight=1)

        self.lbl_quality = ctk.CTkLabel(
            qual_header,
            text=self._t("sec_quality"),
            font=self._font(11, "bold"),
            text_color=t["text_muted"],
        )
        self.lbl_quality.grid(row=0, column=0, sticky="w")

        self.lbl_quality_tag = ctk.CTkLabel(
            qual_header,
            text="",
            corner_radius=8,
            fg_color=t["accent_soft"],
            text_color=t["accent_text"],
            font=self._font(10, "bold"),
            padx=8,
            pady=1,
        )
        self.lbl_quality_tag.grid(row=0, column=1, sticky="e")

        self.quality_body = ctk.CTkFrame(self.fmt_card, fg_color="transparent")
        self.quality_body.grid(row=3, column=0, sticky="ew", padx=18, pady=(0, 10))
        self.quality_body.grid_columnconfigure(0, weight=1)

        # Right Bento Card: Save Destination & Extras
        self.dest_card = ctk.CTkFrame(
            bento,
            corner_radius=16,
            border_width=1,
            border_color=t["border"],
            fg_color=t["card_bg"],
            bg_color=t["app_bg"],
        )
        self.dest_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        self.dest_card.grid_columnconfigure(0, weight=1)

        self.lbl_sec_save_to = ctk.CTkLabel(
            self.dest_card,
            text=self._t("sec_save_to"),
            font=self._font(11, "bold"),
            text_color=t["text_muted"],
        )
        self.lbl_sec_save_to.grid(row=0, column=0, sticky="w", padx=18, pady=(10, 4))

        folder_row = ctk.CTkFrame(self.dest_card, fg_color="transparent")
        folder_row.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 9))
        folder_row.grid_columnconfigure(0, weight=1)

        self.folder_entry = ctk.CTkEntry(
            folder_row,
            textvariable=self._output_dir_display_var,
            width=80,
            height=32,
            corner_radius=10,
            border_width=1,
            border_color=t["input_border"],
            fg_color=t["subtle_bg"],
            text_color=t["text_primary"],
            font=self._font(12),
            state="readonly",
        )
        self.folder_entry.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        try:
            _set_cursor_hand(self.folder_entry._entry)
        except Exception:
            pass
        self.folder_entry.bind(
            "<Button-1>", lambda _e: None if self._busy else self._choose_folder()
        )
        self.folder_entry.bind("<Configure>", self._on_folder_entry_configure, add="+")

        self.btn_choose_folder = ctk.CTkButton(
            folder_row,
            text=self._t("btn_choose_short"),
            image=p_icons["folder"],
            compound="left",
            width=88,
            height=32,
            corner_radius=10,
            fg_color=t["accent_soft"],
            hover_color=t["accent_soft_hover"],
            text_color=t["accent_text"],
            font=self._font(11, "bold"),
            command=self._choose_folder,
        )
        self.btn_choose_folder.grid(row=0, column=1)
        _set_cursor_hand(self.btn_choose_folder)

        self.dest_divider = ctk.CTkFrame(self.dest_card, height=1, fg_color=t["border"])
        self.dest_divider.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 8))

        toggles_box = ctk.CTkFrame(self.dest_card, fg_color="transparent")
        toggles_box.grid(row=3, column=0, sticky="ew", padx=18, pady=(0, 10))
        toggles_box.grid_columnconfigure(0, weight=1)

        self.sw_organize = SmartSwitch(
            toggles_box,
            text=self._t("sw_playlist_subfolder"),
            variable=self._organize_var,
            progress_color=t["accent"],
            fg_color=t["subtle_bg"],
            button_color_on=t["on_accent"],
            button_color_off=t["switch_knob_off"],
            text_color=t["text_primary"],
            font=self._font(12),
            command=self._persist_settings,
        )
        self.sw_organize.grid(row=0, column=0, sticky="w", pady=(0, 8))

        self.sub_row = ctk.CTkFrame(toggles_box, fg_color="transparent")
        self.sub_row.grid(row=1, column=0, sticky="ew")
        self.sub_row.grid_columnconfigure(0, weight=1)

        self.sw_subs = SmartSwitch(
            self.sub_row,
            text=self._t("sw_subtitles"),
            variable=self._subs_var,
            progress_color=t["accent"],
            fg_color=t["subtle_bg"],
            button_color_on=t["on_accent"],
            button_color_off=t["switch_knob_off"],
            text_color=t["text_primary"],
            font=self._font(12),
            command=self._on_subs_toggle,
        )
        self.sw_subs.grid(row=0, column=0, sticky="w")

        self.sub_lang_menu = ctk.CTkOptionMenu(
            self.sub_row,
            values=list(self._sub_lang_labels().keys()),
            variable=self._sub_lang_label_var,
            width=82,
            height=28,
            corner_radius=9,
            fg_color=t["subtle_bg"],
            button_color=t["accent_soft"],
            button_hover_color=t["accent_soft_hover"],
            text_color=t["text_primary"],
            text_color_disabled=s["text_disabled"],
            dropdown_fg_color=t["card_bg"],
            dropdown_hover_color=t["hover_bg"],
            dropdown_text_color=t["text_primary"],
            font=self._font(11, "bold"),
            dropdown_font=self._font(11),
            command=self._on_sub_lang_change,
        )
        self.sub_lang_menu.grid(row=0, column=1, sticky="e")
        _set_cursor_hand(self.sub_lang_menu)

        # Adaptive info box shown on non-YouTube platforms (replaces YT-only switches)
        self.platform_info_box = ctk.CTkFrame(toggles_box, fg_color="transparent")
        self.platform_info_box.grid_columnconfigure(0, weight=1)

        self.lbl_platform_tip = ctk.CTkLabel(
            self.platform_info_box,
            text="",
            font=self._font(11),
            text_color=t["text_secondary"],
            anchor="w",
            wraplength=220,
            justify="left",
        )
        self.lbl_platform_tip.grid(row=0, column=0, sticky="ew", pady=(0, 6))

        self.btn_cookies_pill = ctk.CTkButton(
            self.platform_info_box,
            text=self._t("cookies_pill_off"),
            image=p_icons["cookie_muted"],
            compound="left",
            height=26,
            corner_radius=9,
            fg_color=t["subtle_bg"],
            hover_color=t["hover_bg"],
            border_width=1,
            border_color=t["border"],
            text_color=t["text_secondary"],
            font=self._font(11, "bold"),
            command=lambda: self._on_nav_change_key("settings"),
        )
        _set_cursor_hand(self.btn_cookies_pill)

        # Row 3: Sticky Bottom Action & Progress Dock (always visible)
        self.dock_card = ctk.CTkFrame(
            v,
            corner_radius=16,
            border_width=1,
            border_color=t["border"],
            fg_color=t["card_bg"],
        )
        self.dock_card.grid(row=3, column=0, sticky="ew", padx=22, pady=(2, 10))
        self.dock_card.grid_columnconfigure(0, weight=1)

        status_top = ctk.CTkFrame(self.dock_card, fg_color="transparent")
        status_top.grid(row=0, column=0, sticky="ew", padx=18, pady=(10, 5))
        status_top.grid_columnconfigure(0, weight=1)

        self.lbl_progress_title = ctk.CTkLabel(
            status_top,
            text=self._t("status_ready"),
            font=self._font(13, "bold", heading=True),
            text_color=t["text_primary"],
            anchor="w",
        )
        self.lbl_progress_title.grid(row=0, column=0, sticky="ew", padx=(0, 10))

        self.lbl_progress_pct = ctk.CTkLabel(
            status_top,
            text=self._t("status_idle"),
            corner_radius=9,
            fg_color=t["accent_soft"],
            text_color=t["accent_text"],
            font=self._font(11, "bold"),
            padx=11,
            pady=2,
        )
        self.lbl_progress_pct.grid(row=0, column=1, sticky="e")

        self.progress_bar = ctk.CTkProgressBar(
            self.dock_card,
            height=7,
            corner_radius=4,
            fg_color=t["subtle_bg"],
            progress_color=t["subtle_bg"],
        )
        self.progress_bar.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 5))
        self.progress_bar.set(0.0)

        detail_row = ctk.CTkFrame(self.dock_card, fg_color="transparent")
        detail_row.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 8))
        detail_row.grid_columnconfigure(0, weight=1)

        self.lbl_progress_detail = ctk.CTkLabel(
            detail_row,
            text=self._t("detail_idle", platform=PLATFORM_DISPLAY_NAMES[self._active_platform]),
            font=self._font(11),
            text_color=t["text_secondary"],
            anchor="w",
        )
        self.lbl_progress_detail.grid(row=0, column=0, sticky="ew", padx=(0, 10))

        self.lbl_shortcut_hint = ctk.CTkLabel(
            detail_row,
            text=self._t("footer_shortcut"),
            font=self._font(10),
            text_color=t["text_muted"],
            anchor="e",
        )
        self.lbl_shortcut_hint.grid(row=0, column=1, sticky="e")

        btn_row = ctk.CTkFrame(self.dock_card, fg_color="transparent")
        btn_row.grid(row=3, column=0, sticky="ew", padx=18, pady=(0, 10))
        btn_row.grid_columnconfigure(0, weight=1)

        self.btn_download = ctk.CTkButton(
            btn_row,
            text=self._t("btn_download_now"),
            image=p_icons["download_cta"],
            compound="left",
            height=38,
            corner_radius=12,
            fg_color=t["accent"],
            hover_color=t["accent_hover"],
            text_color=t["on_accent"],
            text_color_disabled=t["on_accent"],
            font=self._font(14, "bold"),
            command=self._on_primary_download_click,
        )
        self.btn_download.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        _set_cursor_hand(self.btn_download)

        self.btn_pause = ctk.CTkButton(
            btn_row,
            text=self._t("btn_pause"),
            image=self._icons["pause_disabled"],
            compound="left",
            width=112,
            height=38,
            corner_radius=12,
            fg_color=t["subtle_bg"],
            hover_color=t["subtle_bg"],
            border_width=1,
            border_color=t["border"],
            text_color=s["warning_text"],
            text_color_disabled=s["text_disabled"],
            font=self._font(13, "bold"),
            state="disabled",
            command=self._pause_download,
        )
        self.btn_pause.grid(row=0, column=1, padx=(0, 10))
        _set_cursor_hand(self.btn_pause)

        self.btn_cancel = ctk.CTkButton(
            btn_row,
            text=self._t("btn_cancel"),
            image=self._icons["stop_disabled"],
            compound="left",
            width=112,
            height=38,
            corner_radius=12,
            fg_color=t["subtle_bg"],
            hover_color=t["subtle_bg"],
            border_width=1,
            border_color=t["border"],
            text_color=s["neutral_btn_text"],
            text_color_disabled=s["text_disabled"],
            font=self._font(13, "bold"),
            state="disabled",
            command=self._cancel_operation,
        )
        self.btn_cancel.grid(row=0, column=2)
        self._bind_cancel_hover()
        _set_cursor_hand(self.btn_cancel)

    # ------------------------------------------------------------------
    # Dynamic Smart Quality Control Body
    # ------------------------------------------------------------------
    def _clear_quality_body(self) -> None:
        for child in self.quality_body.winfo_children():
            child.destroy()
        self.quality_mode_selector = None
        self.manual_quality_menu = None
        self.lbl_quality_hint = None
        self.btn_inspect_hint = None
        self.audio_quality_selector = None
        self.wav_note_pill = None

    def _sync_quality_controls(self, force_rebuild: bool = False) -> None:
        t = self._theme()
        s = SEMANTIC_THEME
        p_icons = self._get_platform_icons(self._active_platform)
        if self._current_mode == "video_mp4":
            self.lbl_quality.configure(text=self._t("sec_quality"))
            desired_body = f"mp4_{self._video_quality_mode}"
            if force_rebuild or self._quality_body_mode != desired_body:
                self._clear_quality_body()
                self._quality_body_mode = desired_body

                self.quality_mode_selector = PillSegmentedButton(
                    self.quality_body,
                    values=self._quality_mode_labels(),
                    height=30,
                    corner_radius=11,
                    border_width=2,
                    fg_color=t["subtle_bg"],
                    selected_color=t["accent"],
                    selected_hover_color=t["accent_hover"],
                    unselected_color=t["subtle_bg"],
                    unselected_hover_color=t["hover_bg"],
                    text_color=t["text_primary"],
                    selected_text_color=t["on_accent"],
                    font=self._font(12, "bold"),
                    command=self._on_video_quality_mode_change,
                )
                self.quality_mode_selector.grid(row=0, column=0, sticky="ew")

                if self._video_quality_mode == "best":
                    self.lbl_quality_hint = ctk.CTkLabel(
                        self.quality_body,
                        text=self._t("qual_auto_hint"),
                        font=self._font(11),
                        text_color=t["text_secondary"],
                        anchor="w",
                        wraplength=240,
                        justify="left",
                    )
                    self.lbl_quality_hint.grid(row=1, column=0, sticky="ew", pady=(6, 0))
                else:
                    self.manual_quality_menu = ctk.CTkOptionMenu(
                        self.quality_body,
                        values=["1080p (Full HD)"],
                        variable=self._manual_dropdown_var,
                        height=30,
                        corner_radius=10,
                        fg_color=t["subtle_bg"],
                        button_color=t["accent_soft"],
                        button_hover_color=t["accent_soft_hover"],
                        text_color=t["text_primary"],
                        text_color_disabled=s["text_disabled"],
                        dropdown_fg_color=t["card_bg"],
                        dropdown_hover_color=t["hover_bg"],
                        dropdown_text_color=t["text_primary"],
                        font=self._font(12, "bold"),
                        dropdown_font=self._font(12),
                        command=self._on_manual_resolution_selected,
                    )
                    self.manual_quality_menu.grid(row=1, column=0, sticky="ew", pady=(6, 0))
                    _set_cursor_hand(self.manual_quality_menu)

                    self.btn_inspect_hint = ctk.CTkButton(
                        self.quality_body,
                        text=self._t("qual_inspect_hint"),
                        image=p_icons["search"],
                        compound="left",
                        height=22,
                        anchor="w",
                        fg_color="transparent",
                        hover_color=t["subtle_bg"],
                        text_color=t["accent_text"],
                        font=self._font(10, "bold"),
                        command=self._start_inspect,
                    )
                    _set_cursor_hand(self.btn_inspect_hint)

            # Update selector labels & state
            if self.quality_mode_selector is not None:
                self.quality_mode_selector.configure(
                    values=self._quality_mode_labels(),
                    state="disabled" if self._busy else "normal",
                )
                self.quality_mode_selector.set(
                    self._quality_mode_to_label(self._video_quality_mode)
                )

            if self._video_quality_mode == "best":
                self.lbl_quality_tag.configure(
                    text=self._t("qual_tag_auto"),
                    fg_color=t["accent_soft"],
                    text_color=t["accent_text"],
                )
                if self.lbl_quality_hint is not None:
                    self.lbl_quality_hint.configure(
                        text=self._t("qual_auto_hint"),
                        text_color=t["text_secondary"],
                    )
            else:
                self._populate_manual_dropdown()

        elif self._current_mode in ("audio_mp3", "audio_m4a"):
            self.lbl_quality.configure(text=self._t("sec_bitrate"))
            self.lbl_quality_tag.configure(
                text=MODE_TO_LABEL.get(self._current_mode, "MP3"),
                fg_color=t["accent_soft"],
                text_color=t["accent_text"],
            )
            if force_rebuild or self._quality_body_mode != "audio":
                self._clear_quality_body()
                self._quality_body_mode = "audio"
                self.audio_quality_selector = PillSegmentedButton(
                    self.quality_body,
                    values=list(self._audio_quality_labels().keys()),
                    height=30,
                    corner_radius=11,
                    border_width=2,
                    fg_color=t["subtle_bg"],
                    selected_color=t["accent"],
                    selected_hover_color=t["accent_hover"],
                    unselected_color=t["subtle_bg"],
                    unselected_hover_color=t["hover_bg"],
                    text_color=t["text_primary"],
                    selected_text_color=t["on_accent"],
                    font=self._font(12, "bold"),
                    command=self._on_audio_quality_change,
                )
                self.audio_quality_selector.grid(row=0, column=0, sticky="ew")
            if self.audio_quality_selector is not None:
                self.audio_quality_selector.configure(state="disabled" if self._busy else "normal")
                self.audio_quality_selector.set(
                    self._audio_quality_to_label(self._audio_quality_value)
                )

        else:
            # WAV lossless
            self.lbl_quality.configure(text=self._t("sec_quality"))
            self.lbl_quality_tag.configure(
                text=self._t("qual_lossless"),
                fg_color=s["success_soft"],
                text_color=s["success_text"],
            )
            if force_rebuild or self._quality_body_mode != "wav":
                self._clear_quality_body()
                self._quality_body_mode = "wav"
                self.wav_note_pill = ctk.CTkLabel(
                    self.quality_body,
                    text=self._t("qual_wav_note"),
                    height=32,
                    corner_radius=11,
                    fg_color=t["subtle_bg"],
                    text_color=t["text_secondary"],
                    font=self._font(12, "bold"),
                )
                self.wav_note_pill.grid(row=0, column=0, sticky="ew")

    def _populate_manual_dropdown(self) -> None:
        if self.manual_quality_menu is None:
            return
        t = self._theme()
        s = SEMANTIC_THEME
        self._manual_label_to_height = {}
        options: list[str] = []

        if self._detected_resolutions:
            for opt in self._detected_resolutions:
                lbl = format_resolution_option(opt)
                options.append(lbl)
                self._manual_label_to_height[lbl] = str(opt.height)

            selected_lbl = options[0]
            for opt, lbl in zip(self._detected_resolutions, options):
                if str(opt.height) == str(self._active_manual_height):
                    selected_lbl = lbl
                    break
            self._active_manual_height = self._manual_label_to_height[selected_lbl]

            self.lbl_quality_tag.configure(
                text=self._t("qual_tag_detected", count=len(options)),
                fg_color=s["success_soft"],
                text_color=s["success_text"],
            )
            if self.btn_inspect_hint is not None:
                self.btn_inspect_hint.grid_forget()
        else:
            caps = self._manual_cap_labels()
            if self._custom_manual_height and self._custom_manual_height not in caps.values():
                custom_res = self._custom_manual_height
                custom_lbl = (
                    f"{custom_res}p (4K)"
                    if custom_res == "2160"
                    else f"{custom_res}p (2K)"
                    if custom_res == "1440"
                    else f"{custom_res}p"
                )
                options.append(custom_lbl)
                self._manual_label_to_height[custom_lbl] = custom_res

            for lbl, val in caps.items():
                options.append(lbl)
                self._manual_label_to_height[lbl] = val

            target_val = self._custom_manual_height or self._manual_cap_value
            selected_lbl = next(
                (lbl for lbl, val in self._manual_label_to_height.items() if val == target_val),
                options[0],
            )
            self._active_manual_height = self._manual_label_to_height[selected_lbl]

            self.lbl_quality_tag.configure(
                text=self._t("qual_tag_cap"),
                fg_color=t["subtle_bg"],
                text_color=t["text_secondary"],
            )
            if self.btn_inspect_hint is not None:
                self.btn_inspect_hint.configure(
                    text=self._t("qual_inspect_hint"),
                    state="disabled" if self._busy else "normal",
                )
                self.btn_inspect_hint.grid(row=2, column=0, sticky="w", pady=(6, 0))

        self.manual_quality_menu.configure(
            values=options,
            state="disabled" if self._busy else "normal",
        )
        self._manual_dropdown_var.set(selected_lbl)

    # ------------------------------------------------------------------
    # Activity View (Stats Strip + Color-Coded Log Console)
    # ------------------------------------------------------------------
    def _build_activity_view(self) -> None:
        t = self._theme()
        s = SEMANTIC_THEME
        p_icons = self._get_platform_icons(self._active_platform)
        v = self.view_activity
        v.grid_columnconfigure(0, weight=1)
        v.grid_rowconfigure(2, weight=1)

        # Page header
        page_bar = ctk.CTkFrame(v, fg_color="transparent")
        page_bar.grid(row=0, column=0, sticky="ew", padx=22, pady=(18, 12))
        page_bar.grid_columnconfigure(0, weight=1)

        self.lbl_activity_title = ctk.CTkLabel(
            page_bar,
            text=self._t("activity_title"),
            font=self._font(22, "bold", heading=True),
            text_color=t["text_primary"],
            anchor="w",
        )
        self.lbl_activity_title.grid(row=0, column=0, sticky="w")

        self.lbl_activity_subtitle = ctk.CTkLabel(
            page_bar,
            text=self._t("activity_subtitle"),
            font=self._font(12),
            text_color=t["text_secondary"],
            anchor="w",
        )
        self.lbl_activity_subtitle.grid(row=1, column=0, sticky="w", pady=(1, 0))

        actions = ctk.CTkFrame(page_bar, fg_color="transparent")
        actions.grid(row=0, column=1, rowspan=2, sticky="e")

        self.btn_copy_log = ctk.CTkButton(
            actions,
            text=self._t("btn_copy_log"),
            image=p_icons["copy"],
            compound="left",
            height=32,
            corner_radius=10,
            fg_color=t["card_bg"],
            hover_color=t["hover_bg"],
            border_width=1,
            border_color=t["border"],
            text_color=t["text_primary"],
            font=self._font(11, "bold"),
            command=self._copy_log,
        )
        self.btn_copy_log.grid(row=0, column=0, padx=(0, 8))
        _set_cursor_hand(self.btn_copy_log)

        self.btn_clear_log = ctk.CTkButton(
            actions,
            text=self._t("btn_clear_log"),
            image=p_icons["trash"],
            compound="left",
            height=32,
            corner_radius=10,
            fg_color=t["card_bg"],
            hover_color=t["hover_bg"],
            border_width=1,
            border_color=t["border"],
            text_color=t["text_secondary"],
            font=self._font(11, "bold"),
            command=self._clear_log,
        )
        self.btn_clear_log.grid(row=0, column=1)
        _set_cursor_hand(self.btn_clear_log)

        # Stats strip (3 compact cards)
        stats_row = ctk.CTkFrame(v, fg_color="transparent")
        stats_row.grid(row=1, column=0, sticky="ew", padx=22, pady=(0, 12))
        stats_row.grid_columnconfigure((0, 1, 2), weight=1, uniform="stats")
        self.stat_cards = []

        def _make_stat_card(col: int, label_key: str, val_color: tuple[str, str]) -> tuple[ctk.CTkLabel, ctk.CTkLabel]:
            card = ctk.CTkFrame(
                stats_row,
                corner_radius=14,
                border_width=1,
                border_color=t["border"],
                fg_color=t["card_bg"],
            )
            pad_l = 0 if col == 0 else 6
            pad_r = 0 if col == 2 else 6
            card.grid(row=0, column=col, sticky="ew", padx=(pad_l, pad_r))
            self.stat_cards.append(card)
            lbl_val = ctk.CTkLabel(
                card,
                text="0",
                font=self._font(22, "bold", heading=True),
                text_color=val_color,
                anchor="w",
            )
            lbl_val.grid(row=0, column=0, sticky="w", padx=16, pady=(10, 0))
            lbl_cap = ctk.CTkLabel(
                card,
                text=self._t(label_key),
                font=self._font(11, "bold"),
                text_color=t["text_muted"],
                anchor="w",
            )
            lbl_cap.grid(row=1, column=0, sticky="w", padx=16, pady=(0, 10))
            return lbl_val, lbl_cap

        self.lbl_stat_completed_val, self.lbl_stat_completed_cap = _make_stat_card(
            0, "stat_completed", s["success_text"]
        )
        self.lbl_stat_skipped_val, self.lbl_stat_skipped_cap = _make_stat_card(
            1, "stat_skipped", s["skipped_text"]
        )
        self.lbl_stat_errors_val, self.lbl_stat_errors_cap = _make_stat_card(
            2, "stat_errors", s["danger_text"]
        )

        # Log Console card
        self.log_card = ctk.CTkFrame(
            v,
            corner_radius=16,
            border_width=1,
            border_color=t["border"],
            fg_color=t["card_bg"],
        )
        self.log_card.grid(row=2, column=0, sticky="nsew", padx=22, pady=(0, 18))
        self.log_card.grid_columnconfigure(0, weight=1)
        self.log_card.grid_rowconfigure(0, weight=1)

        self.log_box = ctk.CTkTextbox(
            self.log_card,
            corner_radius=12,
            border_width=1,
            border_color=t["border"],
            fg_color=t["subtle_bg"],
            text_color=t["text_primary"],
            font=self._font(12, mono=True),
            state="disabled",
        )
        self.log_box.grid(row=0, column=0, sticky="nsew", padx=14, pady=14)

    def _configure_log_tags(self) -> None:
        palette = LOG_TAG_COLORS.get(self._appearance_mode, LOG_TAG_COLORS["Dark"])
        try:
            tb = self.log_box._textbox
            for tag, color in palette.items():
                tb.tag_config(tag, foreground=color)
        except Exception:
            pass

    def _refresh_activity_stats(self) -> None:
        self.lbl_stat_completed_val.configure(text=str(self._stat_completed))
        self.lbl_stat_skipped_val.configure(text=str(self._stat_skipped))
        self.lbl_stat_errors_val.configure(text=str(self._stat_errors))

    def _refresh_activity_badge(self) -> None:
        if self._current_view_key == "activity" or self._unread_log_count <= 0:
            self.lbl_activity_badge.place_forget()
            return
        t = self._theme()
        s = SEMANTIC_THEME
        txt = "99+" if self._unread_log_count > 99 else str(self._unread_log_count)
        is_err = self._stat_errors > 0
        self.lbl_activity_badge.configure(
            text=txt,
            fg_color=s["danger_soft"] if is_err else t["accent_soft"],
            text_color=s["danger_text"] if is_err else t["accent_text"],
        )
        # Activity nav button is row 1 (height 40, pad 4 -> y ~ 44..84)
        self.lbl_activity_badge.place(relx=1.0, x=-10, y=64, anchor="e")
        self.lbl_activity_badge.lift()

    # ------------------------------------------------------------------
    # Settings View
    # ------------------------------------------------------------------
    def _build_settings_view(self) -> None:
        t = self._theme()
        s = SEMANTIC_THEME
        p_icons = self._get_platform_icons(self._active_platform)
        v = self.view_settings
        v.grid_columnconfigure(0, weight=1)
        v.grid_rowconfigure(1, weight=1)

        # Page header
        page_bar = ctk.CTkFrame(v, fg_color="transparent")
        page_bar.grid(row=0, column=0, sticky="ew", padx=22, pady=(18, 10))
        page_bar.grid_columnconfigure(0, weight=1)

        self.lbl_settings_heading = ctk.CTkLabel(
            page_bar,
            text=self._t("nav_settings"),
            font=self._font(22, "bold", heading=True),
            text_color=t["text_primary"],
            anchor="w",
        )
        self.lbl_settings_heading.grid(row=0, column=0, sticky="w")

        self.lbl_settings_subtitle = ctk.CTkLabel(
            page_bar,
            text=self._t("settings_subtitle"),
            font=self._font(12),
            text_color=t["text_secondary"],
            anchor="w",
        )
        self.lbl_settings_subtitle.grid(row=1, column=0, sticky="w", pady=(1, 0))

        self.settings_scroll = ctk.CTkScrollableFrame(
            v,
            corner_radius=0,
            fg_color=t["app_bg"],
            scrollbar_button_color=t["border"],
            scrollbar_button_hover_color=t["accent"],
        )
        self.settings_scroll.grid(row=1, column=0, sticky="nsew", padx=(14, 10), pady=(0, 14))
        self.settings_scroll.grid_columnconfigure(0, weight=1)

        scroll = self.settings_scroll

        # Card 1: Download Preferences
        self.pref_card = ctk.CTkFrame(
            scroll,
            corner_radius=16,
            border_width=1,
            border_color=t["border"],
            fg_color=t["card_bg"],
        )
        self.pref_card.grid(row=0, column=0, sticky="ew", padx=8, pady=(0, 12))
        self.pref_card.grid_columnconfigure(0, weight=1)

        self.lbl_sec_prefs = ctk.CTkLabel(
            self.pref_card,
            text=self._t("sec_download_prefs"),
            font=self._font(11, "bold"),
            text_color=t["text_muted"],
        )
        self.lbl_sec_prefs.grid(row=0, column=0, sticky="w", padx=20, pady=(14, 10))

        skip_row = ctk.CTkFrame(self.pref_card, fg_color="transparent")
        skip_row.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 10))
        skip_row.grid_columnconfigure(0, weight=1)

        self.sw_skip = SmartSwitch(
            skip_row,
            text=self._t("sw_skip_history"),
            variable=self._skip_var,
            progress_color=t["accent"],
            fg_color=t["subtle_bg"],
            button_color_on=t["on_accent"],
            button_color_off=t["switch_knob_off"],
            text_color=t["text_primary"],
            font=self._font(13),
            command=self._persist_settings,
        )
        self.sw_skip.grid(row=0, column=0, sticky="w")

        self.lbl_archive_count = ctk.CTkLabel(
            skip_row,
            text=self._t("history_count", count=0),
            font=self._font(11),
            text_color=t["text_secondary"],
        )
        self.lbl_archive_count.grid(row=0, column=1, padx=(0, 10))

        self.btn_clear_archive = ctk.CTkButton(
            skip_row,
            text=self._t("btn_clear_history"),
            image=self._icons["trash_danger"],
            compound="left",
            width=126,
            height=30,
            corner_radius=10,
            fg_color=s["danger_soft"],
            hover_color=s["danger_soft_hover"],
            text_color=s["danger_text"],
            font=self._font(11, "bold"),
            command=self._clear_archive,
        )
        self.btn_clear_archive.grid(row=0, column=2, sticky="e")
        _set_cursor_hand(self.btn_clear_archive)

        org_row = ctk.CTkFrame(self.pref_card, fg_color="transparent")
        org_row.grid(row=2, column=0, sticky="ew", padx=20, pady=(0, 10))

        self.sw_organize_settings = SmartSwitch(
            org_row,
            text=self._t("sw_org_playlists_full"),
            variable=self._organize_var,
            progress_color=t["accent"],
            fg_color=t["subtle_bg"],
            button_color_on=t["on_accent"],
            button_color_off=t["switch_knob_off"],
            text_color=t["text_primary"],
            font=self._font(13),
            command=self._persist_settings,
        )
        self.sw_organize_settings.grid(row=0, column=0, sticky="w")

        sub_row = ctk.CTkFrame(self.pref_card, fg_color="transparent")
        sub_row.grid(row=3, column=0, sticky="ew", padx=20, pady=(0, 10))
        sub_row.grid_columnconfigure(0, weight=1)

        self.sw_subs_settings = SmartSwitch(
            sub_row,
            text=self._t("sw_subs_full"),
            variable=self._subs_var,
            progress_color=t["accent"],
            fg_color=t["subtle_bg"],
            button_color_on=t["on_accent"],
            button_color_off=t["switch_knob_off"],
            text_color=t["text_primary"],
            font=self._font(13),
            command=self._on_subs_toggle,
        )
        self.sw_subs_settings.grid(row=0, column=0, sticky="w")

        self.sub_lang_menu_settings = ctk.CTkOptionMenu(
            sub_row,
            values=list(self._sub_lang_labels().keys()),
            variable=self._sub_lang_label_var,
            width=96,
            height=28,
            corner_radius=9,
            fg_color=t["subtle_bg"],
            button_color=t["accent_soft"],
            button_hover_color=t["accent_soft_hover"],
            text_color=t["text_primary"],
            text_color_disabled=s["text_disabled"],
            dropdown_fg_color=t["card_bg"],
            dropdown_hover_color=t["hover_bg"],
            dropdown_text_color=t["text_primary"],
            font=self._font(12, "bold"),
            dropdown_font=self._font(12),
            command=self._on_sub_lang_change,
        )
        self.sub_lang_menu_settings.grid(row=0, column=1, sticky="e")
        _set_cursor_hand(self.sub_lang_menu_settings)

        ask_row = ctk.CTkFrame(self.pref_card, fg_color="transparent")
        ask_row.grid(row=4, column=0, sticky="ew", padx=20, pady=(0, 10))

        self.sw_ask_folder = SmartSwitch(
            ask_row,
            text=self._t("sw_ask_folder"),
            variable=self._ask_folder_var,
            progress_color=t["accent"],
            fg_color=t["subtle_bg"],
            button_color_on=t["on_accent"],
            button_color_off=t["switch_knob_off"],
            text_color=t["text_primary"],
            font=self._font(13),
            command=self._persist_settings,
        )
        self.sw_ask_folder.grid(row=0, column=0, sticky="w")

        save_row = ctk.CTkFrame(self.pref_card, fg_color="transparent")
        save_row.grid(row=5, column=0, sticky="ew", padx=20, pady=(4, 16))
        save_row.grid_columnconfigure(1, weight=1)

        self.lbl_save_folder = ctk.CTkLabel(
            save_row,
            text=self._t("lbl_save_folder"),
            font=self._font(12, "bold"),
            text_color=t["text_secondary"],
            anchor="w",
        )
        self.lbl_save_folder.grid(row=0, column=0, sticky="w", padx=(0, 10))

        self.settings_folder_entry = ctk.CTkEntry(
            save_row,
            textvariable=self._output_dir_var,
            height=34,
            corner_radius=10,
            border_width=1,
            border_color=t["input_border"],
            fg_color=t["subtle_bg"],
            text_color=t["text_primary"],
            font=self._font(12),
            state="readonly",
        )
        self.settings_folder_entry.grid(row=0, column=1, sticky="ew", padx=(0, 6))
        try:
            _set_cursor_hand(self.settings_folder_entry._entry)
        except Exception:
            pass
        self.settings_folder_entry.bind(
            "<Button-1>", lambda _e: None if self._busy else self._choose_folder()
        )

        self.btn_settings_choose_folder = ctk.CTkButton(
            save_row,
            text=self._t("btn_choose_short"),
            image=p_icons["folder"],
            compound="left",
            width=96,
            height=34,
            corner_radius=10,
            fg_color=t["accent_soft"],
            hover_color=t["accent_soft_hover"],
            text_color=t["accent_text"],
            font=self._font(11, "bold"),
            command=self._choose_folder,
        )
        self.btn_settings_choose_folder.grid(row=0, column=2, padx=(0, 6))
        _set_cursor_hand(self.btn_settings_choose_folder)

        self.btn_reset_folder = ctk.CTkButton(
            save_row,
            text=self._t("btn_reset"),
            width=76,
            height=34,
            corner_radius=10,
            fg_color=t["subtle_bg"],
            hover_color=t["hover_bg"],
            text_color=t["text_primary"],
            font=self._font(11, "bold"),
            command=self._reset_output_dir,
        )
        self.btn_reset_folder.grid(row=0, column=3, sticky="e")
        _set_cursor_hand(self.btn_reset_folder)

        # Card 2: Browser Cookies (Login)
        self.cookies_card = ctk.CTkFrame(
            scroll,
            corner_radius=16,
            border_width=1,
            border_color=t["border"],
            fg_color=t["card_bg"],
        )
        self.cookies_card.grid(row=1, column=0, sticky="ew", padx=8, pady=(0, 12))
        self.cookies_card.grid_columnconfigure(0, weight=1)

        ck_header = ctk.CTkFrame(self.cookies_card, fg_color="transparent")
        ck_header.grid(row=0, column=0, sticky="ew", padx=20, pady=(14, 4))
        ck_header.grid_columnconfigure(1, weight=1)

        self.cookies_header_icon = ctk.CTkLabel(ck_header, text="", image=p_icons["cookie"])
        self.cookies_header_icon.grid(row=0, column=0, sticky="w", padx=(0, 6))
        self.lbl_sec_cookies = ctk.CTkLabel(
            ck_header,
            text=self._t("sec_cookies"),
            font=self._font(11, "bold"),
            text_color=t["text_muted"],
        )
        self.lbl_sec_cookies.grid(row=0, column=1, sticky="w")

        self.lbl_cookies_desc = ctk.CTkLabel(
            self.cookies_card,
            text=self._t("cookies_desc"),
            font=self._font(12),
            text_color=t["text_secondary"],
            anchor="w",
        )
        self.lbl_cookies_desc.grid(row=1, column=0, sticky="w", padx=20, pady=(0, 10))

        ck_row = ctk.CTkFrame(self.cookies_card, fg_color="transparent")
        ck_row.grid(row=2, column=0, sticky="ew", padx=20, pady=(0, 8))
        ck_row.grid_columnconfigure(1, weight=1)

        self.lbl_cookie_source = ctk.CTkLabel(
            ck_row,
            text=self._t("cookie_source_label"),
            font=self._font(12, "bold"),
            text_color=t["text_primary"],
        )
        self.lbl_cookie_source.grid(row=0, column=0, sticky="w", padx=(0, 10))

        self.cookie_source_menu = ctk.CTkOptionMenu(
            ck_row,
            values=list(self._cookie_source_labels().keys()),
            variable=self._cookie_source_label_var,
            width=190,
            height=32,
            corner_radius=10,
            fg_color=t["subtle_bg"],
            button_color=t["accent_soft"],
            button_hover_color=t["accent_soft_hover"],
            text_color=t["text_primary"],
            dropdown_fg_color=t["card_bg"],
            dropdown_hover_color=t["hover_bg"],
            dropdown_text_color=t["text_primary"],
            font=self._font(12, "bold"),
            dropdown_font=self._font(12),
            command=self._on_cookie_source_change,
        )
        self.cookie_source_menu.grid(row=0, column=1, sticky="w")
        _set_cursor_hand(self.cookie_source_menu)

        self.cookie_file_row = ctk.CTkFrame(self.cookies_card, fg_color="transparent")
        self.cookie_file_row.grid_columnconfigure(0, weight=1)

        self.cookie_file_entry = ctk.CTkEntry(
            self.cookie_file_row,
            textvariable=self._cookie_file_var,
            height=32,
            corner_radius=10,
            border_width=1,
            border_color=t["input_border"],
            fg_color=t["subtle_bg"],
            text_color=t["text_primary"],
            font=self._font(12),
            state="readonly",
        )
        self.cookie_file_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self.btn_browse_cookies = ctk.CTkButton(
            self.cookie_file_row,
            text=self._t("btn_browse_cookies"),
            image=p_icons["folder"],
            compound="left",
            width=116,
            height=32,
            corner_radius=10,
            fg_color=t["accent_soft"],
            hover_color=t["accent_soft_hover"],
            text_color=t["accent_text"],
            font=self._font(11, "bold"),
            command=self._choose_cookie_file,
        )
        self.btn_browse_cookies.grid(row=0, column=1)
        _set_cursor_hand(self.btn_browse_cookies)

        self.lbl_cookies_tip = ctk.CTkLabel(
            self.cookies_card,
            text=self._t("cookies_tip_windows"),
            font=self._font(11),
            text_color=t["text_muted"],
            anchor="w",
            wraplength=540,
            justify="left",
        )
        self.lbl_cookies_tip.grid(row=4, column=0, sticky="w", padx=20, pady=(2, 14))

        # Card 3: Engine & Updates
        self.engine_card = ctk.CTkFrame(
            scroll,
            corner_radius=16,
            border_width=1,
            border_color=t["border"],
            fg_color=t["card_bg"],
        )
        self.engine_card.grid(row=2, column=0, sticky="ew", padx=8, pady=(0, 12))
        self.engine_card.grid_columnconfigure(0, weight=1)

        self.lbl_sec_engine = ctk.CTkLabel(
            self.engine_card,
            text=self._t("sec_engine_updates"),
            font=self._font(11, "bold"),
            text_color=t["text_muted"],
        )
        self.lbl_sec_engine.grid(row=0, column=0, sticky="w", padx=20, pady=(14, 10))

        yt_row = ctk.CTkFrame(self.engine_card, fg_color="transparent")
        yt_row.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 10))
        yt_row.grid_columnconfigure(0, weight=1)

        ver = get_yt_dlp_version()
        self.lbl_ytdlp_ver = ctk.CTkLabel(
            yt_row,
            text=self._t("ytdlp_engine_frozen" if IS_FROZEN else "ytdlp_engine", ver=ver),
            font=self._font(13, "bold"),
            text_color=t["text_primary"],
        )
        self.lbl_ytdlp_ver.grid(row=0, column=0, sticky="w")

        self.btn_update = ctk.CTkButton(
            yt_row,
            text=self._t("btn_standalone" if IS_FROZEN else "btn_update_ytdlp"),
            image=None if IS_FROZEN else p_icons["refresh_cta"],
            compound="left",
            width=146 if IS_FROZEN else 138,
            height=32,
            corner_radius=11,
            fg_color=t["subtle_bg"] if IS_FROZEN else t["accent"],
            hover_color=t["subtle_bg"] if IS_FROZEN else t["accent_hover"],
            text_color=t["text_secondary"] if IS_FROZEN else t["on_accent"],
            text_color_disabled=t["text_muted"],
            state="disabled" if IS_FROZEN else "normal",
            font=self._font(12, "bold"),
            command=self._start_update_yt_dlp,
        )
        self.btn_update.grid(row=0, column=1, sticky="e")
        if not IS_FROZEN:
            _set_cursor_hand(self.btn_update)

        ff_row = ctk.CTkFrame(self.engine_card, fg_color="transparent")
        ff_row.grid(row=2, column=0, sticky="ew", padx=20, pady=(0, 8))
        ff_row.grid_columnconfigure(0, weight=1)

        self.lbl_ffmpeg_desc = ctk.CTkLabel(
            ff_row,
            text=self._t("lbl_ffmpeg_desc"),
            font=self._font(13),
            text_color=t["text_secondary"],
        )
        self.lbl_ffmpeg_desc.grid(row=0, column=0, sticky="w")

        self.lbl_ffmpeg_badge = ctk.CTkLabel(
            ff_row,
            text=self._t("status_checking"),
            corner_radius=9,
            fg_color=t["subtle_bg"],
            text_color=t["text_secondary"],
            font=self._font(11, "bold"),
            padx=12,
            pady=3,
        )
        self.lbl_ffmpeg_badge.grid(row=0, column=1, sticky="e")

        js_row = ctk.CTkFrame(self.engine_card, fg_color="transparent")
        js_row.grid(row=3, column=0, sticky="ew", padx=20, pady=(0, 14))
        js_row.grid_columnconfigure(0, weight=1)

        self.lbl_js_desc = ctk.CTkLabel(
            js_row,
            text=self._t("lbl_js_desc"),
            font=self._font(13),
            text_color=t["text_secondary"],
        )
        self.lbl_js_desc.grid(row=0, column=0, sticky="w")

        self.lbl_js_badge = ctk.CTkLabel(
            js_row,
            text=self._t("status_checking"),
            corner_radius=9,
            fg_color=t["subtle_bg"],
            text_color=t["text_secondary"],
            font=self._font(11, "bold"),
            padx=12,
            pady=3,
        )
        self.lbl_js_badge.grid(row=0, column=1, sticky="e")

        # Card 4: Appearance & Language
        self.look_card = ctk.CTkFrame(
            scroll,
            corner_radius=16,
            border_width=1,
            border_color=t["border"],
            fg_color=t["card_bg"],
        )
        self.look_card.grid(row=3, column=0, sticky="ew", padx=8, pady=(0, 8))
        self.look_card.grid_columnconfigure(0, weight=1)

        look_row = ctk.CTkFrame(self.look_card, fg_color="transparent")
        look_row.grid(row=0, column=0, sticky="ew", padx=20, pady=(14, 12))
        look_row.grid_columnconfigure(0, weight=1)

        look_text = ctk.CTkFrame(look_row, fg_color="transparent")
        look_text.grid(row=0, column=0, sticky="w")

        self.lbl_sec_appearance = ctk.CTkLabel(
            look_text,
            text=self._t("sec_appearance"),
            font=self._font(11, "bold"),
            text_color=t["text_muted"],
        )
        self.lbl_sec_appearance.grid(row=0, column=0, sticky="w")

        self.lbl_appearance_desc = ctk.CTkLabel(
            look_text,
            text=self._t("appearance_desc"),
            font=self._font(12),
            text_color=t["text_secondary"],
        )
        self.lbl_appearance_desc.grid(row=1, column=0, sticky="w", pady=(2, 0))

        self.settings_theme_selector = PillSegmentedButton(
            look_row,
            values=self._theme_labels(),
            width=156,
            height=34,
            corner_radius=11,
            border_width=2,
            fg_color=t["subtle_bg"],
            selected_color=t["accent"],
            selected_hover_color=t["accent_hover"],
            unselected_color=t["subtle_bg"],
            unselected_hover_color=t["hover_bg"],
            text_color=t["text_primary"],
            selected_text_color=t["on_accent"],
            font=self._font(12, "bold"),
            command=self._on_theme_change,
        )
        self.settings_theme_selector.set(self._theme_mode_to_label(self._appearance_mode))
        self.settings_theme_selector.grid(row=0, column=1, sticky="e")

        lang_row = ctk.CTkFrame(self.look_card, fg_color="transparent")
        lang_row.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 14))
        lang_row.grid_columnconfigure(0, weight=1)

        lang_text = ctk.CTkFrame(lang_row, fg_color="transparent")
        lang_text.grid(row=0, column=0, sticky="w")

        self.lbl_sec_language = ctk.CTkLabel(
            lang_text,
            text=self._t("sec_language"),
            font=self._font(11, "bold"),
            text_color=t["text_muted"],
        )
        self.lbl_sec_language.grid(row=0, column=0, sticky="w")

        self.lbl_language_desc = ctk.CTkLabel(
            lang_text,
            text=self._t("language_desc"),
            font=self._font(12),
            text_color=t["text_secondary"],
        )
        self.lbl_language_desc.grid(row=1, column=0, sticky="w", pady=(2, 0))

        lang_pills = ctk.CTkFrame(lang_row, fg_color="transparent")
        lang_pills.grid(row=0, column=1, sticky="e")

        self._settings_lang_buttons = {}
        for idx, (code, short, _name) in enumerate(LANGUAGES):
            btn = ctk.CTkButton(
                lang_pills,
                text=short,
                image=self._flag_images[code],
                compound="left",
                width=68,
                height=32,
                corner_radius=10,
                border_width=1,
                border_color=t["border"],
                fg_color=t["subtle_bg"],
                hover_color=t["hover_bg"],
                text_color=t["text_primary"],
                font=self._font(11, "bold"),
                command=lambda c=code: self._on_select_language(c),
            )
            btn.grid(row=0, column=idx, padx=(0 if idx == 0 else 6, 0))
            _set_cursor_hand(btn)
            self._settings_lang_buttons[code] = btn

    # ------------------------------------------------------------------
    # Context Menu & Language Popover
    # ------------------------------------------------------------------
    def _bind_textbox_context_menu(self, widget: ctk.CTkTextbox) -> None:
        self._url_context_menu = tk.Menu(self, tearoff=0)
        self._rebuild_url_context_menu()

        def show_menu(event: tk.Event) -> None:
            self._theme_url_context_menu()
            try:
                self._url_context_menu.tk_popup(event.x_root, event.y_root)
            finally:
                self._url_context_menu.grab_release()

        widget.bind("<Button-3>", show_menu)

    def _theme_url_context_menu(self) -> None:
        menu = getattr(self, "_url_context_menu", None)
        if menu is None:
            return
        t = self._theme()
        idx = 0 if self._appearance_mode == "Light" else 1
        try:
            menu.configure(
                bg=t["card_bg"][idx],
                fg=t["text_primary"][idx],
                activebackground=t["accent_soft"][idx],
                activeforeground=t["accent_text"][idx],
                selectcolor=t["accent"][idx],
                relief="flat",
                borderwidth=1,
                activeborderwidth=0,
            )
        except Exception:
            pass

    def _rebuild_url_context_menu(self) -> None:
        menu = self._url_context_menu
        menu.delete(0, "end")
        menu.add_command(label=self._t("ctx_paste"), command=self._paste_clipboard)
        menu.add_command(
            label=self._t("ctx_copy"),
            command=lambda: None if self._url_has_placeholder else self.url_textbox.event_generate("<<Copy>>"),
        )
        menu.add_command(
            label=self._t("ctx_select_all"),
            command=lambda: None if self._url_has_placeholder else (self.url_textbox.tag_add("sel", "1.0", "end"), self.url_textbox.focus_set()),
        )
        menu.add_separator()
        menu.add_command(label=self._t("ctx_clear"), command=self._clear_urls)
        self._theme_url_context_menu()

    def _toggle_lang_popup(self) -> None:
        if self._lang_popup is not None and self._lang_popup.winfo_exists():
            self._close_lang_popup()
            return

        t = self._theme()
        popup = ctk.CTkFrame(
            self,
            corner_radius=12,
            border_width=1,
            border_color=t["border"],
            fg_color=t["card_bg"],
        )
        for row_idx, (code, _short, name) in enumerate(LANGUAGES):
            active = code == self._lang
            btn = ctk.CTkButton(
                popup,
                text=f"  {name}",
                image=self._flag_images[code],
                compound="left",
                anchor="w",
                width=162,
                height=34,
                corner_radius=9,
                fg_color=t["accent_soft"] if active else t["card_bg"],
                hover_color=t["accent_soft_hover"] if active else t["hover_bg"],
                text_color=t["accent_text"] if active else t["text_primary"],
                font=self._font(12, "bold" if active else "normal"),
                command=lambda c=code: self._on_select_language(c),
            )
            pad_top = 6 if row_idx == 0 else 2
            pad_bot = 6 if row_idx == len(LANGUAGES) - 1 else 2
            btn.grid(row=row_idx, column=0, padx=6, pady=(pad_top, pad_bot), sticky="ew")
            _set_cursor_hand(btn)

        self._lang_popup = popup
        # Anchor cleanly above the sidebar language button (clamped inside the window)
        popup.place(x=12, rely=1.0, y=-58, anchor="sw")
        popup.lift()

    def _close_lang_popup(self) -> None:
        if self._lang_popup is not None:
            try:
                self._lang_popup.destroy()
            except Exception:
                pass
            self._lang_popup = None

    def _on_root_click(self, event: tk.Event) -> None:
        if self._lang_popup is None or not self._lang_popup.winfo_exists():
            return
        clicked = event.widget
        if _is_descendant(clicked, self._lang_popup) or _is_descendant(clicked, self.btn_lang):
            return
        self._close_lang_popup()

    def _on_select_language(self, code: str) -> None:
        if code not in VALID_LANG_CODES:
            return
        self._close_lang_popup()
        if code == self._lang:
            return
        self._lang = code
        self.settings["language"] = code
        self._persist_settings()
        self._apply_language()

    def _sync_settings_lang_buttons(self) -> None:
        t = self._theme()
        for code, btn in self._settings_lang_buttons.items():
            active = code == self._lang
            btn.configure(
                fg_color=t["accent_soft"] if active else t["subtle_bg"],
                hover_color=t["accent_soft_hover"] if active else t["hover_bg"],
                border_color=t["accent"] if active else t["border"],
                text_color=t["accent_text"] if active else t["text_primary"],
            )

    def _apply_language(self) -> None:
        """Retranslate every visible widget immediately without restarting."""
        self.title(self._t("window_title"))
        self.lbl_brand_tagline.configure(text=self._t("brand_tagline"))
        self.btn_lang.configure(
            text=f"  {self._lang_name(self._lang)}",
            image=self._flag_images[self._lang],
        )
        self._sync_settings_lang_buttons()

        # Sidebar nav buttons
        for key, btn in self._nav_buttons.items():
            btn.configure(text=f"  {self._t(f'nav_{key}')}")

        # Theme selectors
        theme_vals = self._theme_labels()
        theme_cur = self._theme_mode_to_label(self._appearance_mode)
        self.sidebar_theme_selector.configure(values=theme_vals)
        self.sidebar_theme_selector.set(theme_cur)
        self.settings_theme_selector.configure(values=theme_vals)
        self.settings_theme_selector.set(theme_cur)

        # Page headers
        self.lbl_dl_heading.configure(text=self._t("nav_download"))
        self.lbl_dl_subtitle.configure(text=self._t("download_subtitle"))
        self.btn_header_open_folder.configure(text=self._t("btn_open_folder_short"))
        self.lbl_settings_heading.configure(text=self._t("nav_settings"))
        self.lbl_settings_subtitle.configure(text=self._t("settings_subtitle"))
        self.lbl_activity_title.configure(text=self._t("activity_title"))
        self.lbl_activity_subtitle.configure(text=self._t("activity_subtitle"))

        # URL card & adaptive platform bar
        self._sync_platform_ui()
        self._validate_current_urls_ui()
        self.btn_paste.configure(text=self._t("btn_paste"))
        self.btn_clear_urls.configure(text=self._t("btn_clear"))
        self.sw_ignore_playlist.configure(text=self._t("sw_single_video"))
        self._rebuild_url_context_menu()

        # Format & Smart Quality card
        self.lbl_sec_format.configure(text=self._t("sec_format"))
        self._sync_quality_controls(force_rebuild=True)

        # Destination & toggles card
        self.lbl_sec_save_to.configure(text=self._t("sec_save_to"))
        self.btn_choose_folder.configure(text=self._t("btn_choose_short"))
        self.sw_organize.configure(text=self._t("sw_playlist_subfolder"))
        self.sw_subs.configure(text=self._t("sw_subtitles"))

        sub_vals = list(self._sub_lang_labels().keys())
        self.sub_lang_menu.configure(values=sub_vals)
        self.sub_lang_menu_settings.configure(values=sub_vals)
        self._sub_lang_label_var.set(self._sub_lang_to_label(self._current_sub_lang))

        # Dock controls
        self.btn_pause.configure(text=self._t("btn_pause"))
        self.btn_cancel.configure(text=self._t("btn_cancel"))
        self.lbl_shortcut_hint.configure(text=self._t("footer_shortcut"))
        self._sync_action_buttons()
        if self._is_idle_status and not self._busy and self._paused_session is None:
            self.lbl_progress_title.configure(text=self._t("status_ready"))
            self.lbl_progress_detail.configure(
                text=self._t("detail_idle", platform=PLATFORM_DISPLAY_NAMES[self._active_platform])
            )
            self._set_status_badge(self._t("status_idle"), "accent")

        # Settings view
        self.lbl_sec_prefs.configure(text=self._t("sec_download_prefs"))
        self.sw_skip.configure(text=self._t("sw_skip_history"))
        self._refresh_archive_label()
        self.btn_clear_archive.configure(text=self._t("btn_clear_history"))
        self.sw_organize_settings.configure(text=self._t("sw_org_playlists_full"))
        self.sw_subs_settings.configure(text=self._t("sw_subs_full"))
        self.sw_ask_folder.configure(text=self._t("sw_ask_folder"))
        self.lbl_save_folder.configure(text=self._t("lbl_save_folder"))
        self.btn_settings_choose_folder.configure(text=self._t("btn_choose_short"))
        self.btn_reset_folder.configure(text=self._t("btn_reset"))
        self.lbl_sec_engine.configure(text=self._t("sec_engine_updates"))
        self.lbl_sec_cookies.configure(text=self._t("sec_cookies"))
        self.lbl_cookies_desc.configure(text=self._t("cookies_desc"))
        self.lbl_cookie_source.configure(text=self._t("cookie_source_label"))
        self.btn_browse_cookies.configure(text=self._t("btn_browse_cookies"))
        self.lbl_cookies_tip.configure(text=self._t("cookies_tip_windows"))
        self.cookie_source_menu.configure(values=list(self._cookie_source_labels().keys()))
        self._cookie_source_label_var.set(self._cookie_source_to_label(self._cookie_source))
        self._sync_cookie_ui()
        self.btn_update.configure(text=self._t("btn_standalone" if IS_FROZEN else "btn_update_ytdlp"))
        self.lbl_ffmpeg_desc.configure(text=self._t("lbl_ffmpeg_desc"))
        self.lbl_js_desc.configure(text=self._t("lbl_js_desc"))
        self.lbl_sec_appearance.configure(text=self._t("sec_appearance"))
        self.lbl_appearance_desc.configure(text=self._t("appearance_desc"))
        self.lbl_sec_language.configure(text=self._t("sec_language"))
        self.lbl_language_desc.configure(text=self._t("language_desc"))

        # Activity view
        self.btn_copy_log.configure(text=self._t("btn_copy_log"))
        self.btn_clear_log.configure(text=self._t("btn_clear_log"))
        self.lbl_stat_completed_cap.configure(text=self._t("stat_completed"))
        self.lbl_stat_skipped_cap.configure(text=self._t("stat_skipped"))
        self.lbl_stat_errors_cap.configure(text=self._t("stat_errors"))

        self._render_env_status()

        # Re-render dynamic cards if visible
        if self._startup_session is not None:
            self._show_recovery_banner(self._startup_session, log_notice=False)
        if self._inspection is not None:
            checked_map = {idx: var.get() for idx, var in self._playlist_vars}
            self._show_preview(self._inspection, self._last_thumb_bytes, checked_map=checked_map)

    # ------------------------------------------------------------------
    # Navigation, Theme & Control Callbacks
    # ------------------------------------------------------------------
    def _bind_cancel_hover(self) -> None:
        s = SEMANTIC_THEME

        def _on_enter(_e: Optional[tk.Event] = None) -> None:
            if str(self.btn_cancel.cget("state")) == "normal":
                self.btn_cancel.configure(
                    text_color=s["danger_text"],
                    image=self._icons["stop_danger"],
                )

        def _on_leave(_e: Optional[tk.Event] = None) -> None:
            if str(self.btn_cancel.cget("state")) == "normal":
                self.btn_cancel.configure(
                    text_color=s["neutral_btn_text"],
                    image=self._icons["stop_neutral"],
                )
            else:
                self.btn_cancel.configure(
                    text_color_disabled=s["text_disabled"],
                    image=self._icons["stop_disabled"],
                )

        self.btn_cancel.bind("<Enter>", _on_enter, add="+")
        self.btn_cancel.bind("<Leave>", _on_leave, add="+")

    def _on_url_strip_configure(self, event: tk.Event) -> None:
        new_w = max(80, int(event.width))
        if abs(new_w - self._url_strip_width) >= 4:
            self._url_strip_width = new_w
            if self._active_platform in PLATFORM_GRADIENT_STRIPS:
                self._render_url_strip(force=True)

    def _render_url_strip(self, force: bool = False) -> None:
        t = self._theme()
        grad_spec = PLATFORM_GRADIENT_STRIPS.get(self._active_platform)
        if grad_spec is not None:
            width = max(80, int(self.url_strip_host.winfo_width()) or self._url_strip_width)
            if width <= 10:
                width = self._url_strip_width
            if force or self._url_strip_img is None or self._url_strip_width != width:
                self._url_strip_width = width
                self._url_strip_img = make_dual_gradient_strip(
                    width=width,
                    height=3,
                    start_pair=grad_spec[0],
                    end_pair=grad_spec[1],
                    radius=2,
                )
            self.url_strip_host.configure(fg_color="transparent", bg_color=t["card_bg"])
            self.url_strip_grad_lbl.configure(image=self._url_strip_img)
            self.url_strip_grad_lbl.grid(row=0, column=0, sticky="ew")
        else:
            self._url_strip_img = None
            self.url_strip_grad_lbl.grid_forget()
            self.url_strip_host.configure(fg_color=t["accent"], bg_color=t["card_bg"])

    def _apply_platform_theme(self) -> None:
        """Two-tier zero-flicker dynamic retheme across shell, Download, Activity, and Settings."""
        t = self._theme()
        s = SEMANTIC_THEME
        p_icons = self._get_platform_icons(self._active_platform)
        plat_name = PLATFORM_DISPLAY_NAMES[self._active_platform]

        # ---- Tier 1: Focal controls first (immediate snap) ----
        self.platform_bar.configure(fg_color=t["card_bg"], border_color=t["border"])
        for plat, btn in self._platform_buttons.items():
            active = plat == self._active_platform
            indicator = self._platform_indicators.get(plat)
            if active:
                pt = PLATFORM_THEMES[plat]
                btn.configure(
                    fg_color=pt["accent_soft"],
                    hover_color=pt["accent_soft_hover"],
                    text_color=pt["accent_text"],
                    border_color=pt["accent_soft_hover"],
                    image=p_icons[f"plat_{plat}_active"],
                )
                if indicator is not None:
                    indicator.configure(fg_color=pt["accent"])
            else:
                btn.configure(
                    fg_color="transparent",
                    hover_color=t["hover_bg"],
                    text_color=t["text_secondary"],
                    border_color=t["card_bg"],
                    image=p_icons[f"plat_{plat}_idle"],
                )
                if indicator is not None:
                    indicator.configure(fg_color="transparent")

        self.platform_badge_pill.configure(
            text=f" {plat_name}",
            image=p_icons[f"plat_{self._active_platform}_badge"],
            fg_color=t["accent_soft"],
            text_color=t["accent_text"],
        )

        self._render_url_strip(force=True)

        p_val = 0.0
        try:
            p_val = float(self.progress_bar.get())
        except Exception:
            pass
        prog_active = self._progress_indeterminate or p_val > 0.0
        self.progress_bar.configure(
            fg_color=t["subtle_bg"],
            progress_color=t["accent"] if prog_active else t["subtle_bg"],
        )
        self._set_status_badge(str(self.lbl_progress_pct.cget("text")), self._current_status_tone)

        self._sync_action_buttons()

        for seg, text_key in (
            (self.mode_selector, "text_primary"),
            (self.quality_mode_selector, "text_primary"),
            (self.audio_quality_selector, "text_primary"),
            (self.sidebar_theme_selector, "text_secondary"),
            (self.settings_theme_selector, "text_primary"),
        ):
            if seg is not None:
                seg.configure(
                    fg_color=t["subtle_bg"],
                    selected_color=t["accent"],
                    selected_hover_color=t["accent_hover"],
                    unselected_color=t["subtle_bg"],
                    unselected_hover_color=t["hover_bg"],
                    text_color=t[text_key],
                    selected_text_color=t["on_accent"],
                )

        for key, btn in self._nav_buttons.items():
            active = key == self._current_view_key
            btn.configure(
                fg_color=t["accent_soft"] if active else "transparent",
                hover_color=t["accent_soft_hover"] if active else t["hover_bg"],
                text_color=t["accent_text"] if active else t["text_secondary"],
                image=p_icons[f"nav_{key}_active" if active else f"nav_{key}_idle"],
            )

        self.brand_logo_lbl.configure(image=p_icons["brand"])
        self.update_idletasks()

        # ---- Tier 2: Peripheral shell, cards, Settings, Activity & dynamic views ----
        self.configure(fg_color=t["app_bg"])
        self.main_stage.configure(fg_color=t["app_bg"])
        self.sidebar_frame.configure(fg_color=t["sidebar_bg"])
        self.sidebar_divider.configure(fg_color=t["border"])
        self.sidebar_dock_divider.configure(fg_color=t["border"])
        self.brand_title_lbl.configure(text_color=t["text_primary"])
        self.lbl_brand_tagline.configure(text_color=t["text_muted"])

        self.engine_pill.configure(fg_color=t["subtle_bg"], border_color=t["border"])
        self.lbl_env_status.configure(text_color=t["text_secondary"])
        if not self._env_info:
            self.lbl_env_dot.configure(fg_color=t["text_muted"])

        self.btn_lang.configure(
            fg_color=t["subtle_bg"],
            hover_color=t["hover_bg"],
            border_color=t["border"],
            text_color=t["text_primary"],
        )

        # Download view header & canvas
        self.lbl_dl_heading.configure(text_color=t["text_primary"])
        self.lbl_dl_subtitle.configure(text_color=t["text_secondary"])
        self.btn_header_open_folder.configure(
            fg_color=t["card_bg"],
            hover_color=t["hover_bg"],
            border_color=t["border"],
            text_color=t["text_primary"],
            image=p_icons["open_external"],
        )
        self.dl_scroll.configure(
            fg_color=t["app_bg"],
            scrollbar_button_color=t["border"],
            scrollbar_button_hover_color=t["accent"],
        )

        # URL card
        self.recovery_banner.configure(bg_color=t["app_bg"])
        self.url_card.configure(fg_color=t["card_bg"], border_color=t["border"], bg_color=t["app_bg"])
        self.url_link_icon.configure(image=p_icons["link"])
        self.lbl_sec_link.configure(text_color=t["text_muted"])
        self.btn_paste.configure(
            fg_color=t["subtle_bg"],
            hover_color=t["hover_bg"],
            text_color=t["text_primary"],
            image=p_icons["paste"],
        )
        self.btn_clear_urls.configure(
            fg_color=t["subtle_bg"],
            hover_color=t["hover_bg"],
            text_color=t["text_secondary"],
            image=p_icons["trash"],
        )
        focused = self.focus_get()
        url_has_focus = focused is not None and _is_descendant(focused, self.url_textbox)
        self.url_textbox.configure(
            fg_color=t["subtle_bg"],
            border_color=t["accent"] if url_has_focus else t["input_border"],
            text_color=t["text_muted"] if self._url_has_placeholder else t["text_primary"],
        )
        self.btn_switch_platform.configure(
            fg_color=t["accent"],
            hover_color=t["accent_hover"],
            text_color=t["on_accent"],
        )
        self.btn_inspect.configure(
            fg_color=t["accent_soft"],
            hover_color=t["accent_soft_hover"],
            text_color=t["accent_text"],
            image=p_icons["search"],
        )

        # Bento cards
        self.preview_card.configure(fg_color=t["card_bg"], border_color=t["accent_soft_hover"], bg_color=t["app_bg"])
        self.fmt_card.configure(fg_color=t["card_bg"], border_color=t["border"], bg_color=t["app_bg"])
        self.dest_card.configure(fg_color=t["card_bg"], border_color=t["border"], bg_color=t["app_bg"])
        self.dest_divider.configure(fg_color=t["border"])
        self.lbl_sec_format.configure(text_color=t["text_muted"])
        self.lbl_quality.configure(text_color=t["text_muted"])
        if self._current_mode == "video_mp4" and self._video_quality_mode == "best":
            self.lbl_quality_tag.configure(fg_color=t["accent_soft"], text_color=t["accent_text"])
        elif self._current_mode in ("audio_mp3", "audio_m4a"):
            self.lbl_quality_tag.configure(fg_color=t["accent_soft"], text_color=t["accent_text"])
        elif self._current_mode == "video_mp4" and self._video_quality_mode == "manual" and not self._detected_resolutions:
            self.lbl_quality_tag.configure(fg_color=t["subtle_bg"], text_color=t["text_secondary"])

        if self.lbl_quality_hint is not None:
            self.lbl_quality_hint.configure(text_color=t["text_secondary"])
        if self.btn_inspect_hint is not None:
            self.btn_inspect_hint.configure(
                hover_color=t["subtle_bg"],
                text_color=t["accent_text"],
                image=p_icons["search"],
            )
        if self.wav_note_pill is not None:
            self.wav_note_pill.configure(fg_color=t["subtle_bg"], text_color=t["text_secondary"])

        self.lbl_sec_save_to.configure(text_color=t["text_muted"])
        self.folder_entry.configure(
            fg_color=t["subtle_bg"],
            border_color=t["input_border"],
            text_color=t["text_primary"],
        )
        self.btn_choose_folder.configure(
            fg_color=t["accent_soft"],
            hover_color=t["accent_soft_hover"],
            text_color=t["accent_text"],
            image=p_icons["folder"],
        )
        self.lbl_platform_tip.configure(text_color=t["text_secondary"])
        self._sync_cookie_ui()

        # Sticky progress dock
        self.dock_card.configure(fg_color=t["card_bg"], border_color=t["border"])
        self.lbl_progress_title.configure(text_color=t["text_primary"])
        self.lbl_progress_detail.configure(text_color=t["text_secondary"])
        self.lbl_shortcut_hint.configure(text_color=t["text_muted"])

        # All 7 SmartSwitches
        for sw, txt_key in (
            (self.sw_ignore_playlist, "text_secondary"),
            (self.sw_organize, "text_primary"),
            (self.sw_subs, "text_primary"),
            (self.sw_skip, "text_primary"),
            (self.sw_organize_settings, "text_primary"),
            (self.sw_subs_settings, "text_primary"),
            (self.sw_ask_folder, "text_primary"),
        ):
            sw.configure(
                progress_color=t["accent"],
                fg_color=t["subtle_bg"],
                button_color_on=t["on_accent"],
                button_color_off=t["switch_knob_off"],
                text_color=t[txt_key],
            )

        # OptionMenus
        for menu in (
            self.manual_quality_menu,
            self.sub_lang_menu,
            self.sub_lang_menu_settings,
            self.cookie_source_menu,
        ):
            if menu is not None:
                menu.configure(
                    fg_color=t["subtle_bg"],
                    button_color=t["accent_soft"],
                    button_hover_color=t["accent_soft_hover"],
                    text_color=t["text_primary"],
                    text_color_disabled=s["text_disabled"],
                    dropdown_fg_color=t["card_bg"],
                    dropdown_hover_color=t["hover_bg"],
                    dropdown_text_color=t["text_primary"],
                )
        self._sync_subtitle_controls()
        self._theme_url_context_menu()

        # Activity view
        self.lbl_activity_title.configure(text_color=t["text_primary"])
        self.lbl_activity_subtitle.configure(text_color=t["text_secondary"])
        self.btn_copy_log.configure(
            fg_color=t["card_bg"],
            hover_color=t["hover_bg"],
            border_color=t["border"],
            text_color=t["text_primary"],
            image=p_icons["copy"],
        )
        self.btn_clear_log.configure(
            fg_color=t["card_bg"],
            hover_color=t["hover_bg"],
            border_color=t["border"],
            text_color=t["text_secondary"],
            image=p_icons["trash"],
        )
        for card in self.stat_cards:
            card.configure(fg_color=t["card_bg"], border_color=t["border"])
        for cap in (self.lbl_stat_completed_cap, self.lbl_stat_skipped_cap, self.lbl_stat_errors_cap):
            cap.configure(text_color=t["text_muted"])
        self.lbl_stat_skipped_val.configure(text_color=s["skipped_text"])
        self.log_card.configure(fg_color=t["card_bg"], border_color=t["border"])
        self.log_box.configure(
            fg_color=t["subtle_bg"],
            border_color=t["border"],
            text_color=t["text_primary"],
        )
        self._configure_log_tags()
        self._refresh_activity_badge()

        # Settings view
        self.lbl_settings_heading.configure(text_color=t["text_primary"])
        self.lbl_settings_subtitle.configure(text_color=t["text_secondary"])
        self.settings_scroll.configure(
            fg_color=t["app_bg"],
            scrollbar_button_color=t["border"],
            scrollbar_button_hover_color=t["accent"],
        )
        for card in (self.pref_card, self.cookies_card, self.engine_card, self.look_card):
            card.configure(fg_color=t["card_bg"], border_color=t["border"])
        for lbl in (
            self.lbl_sec_prefs,
            self.lbl_sec_cookies,
            self.lbl_cookies_tip,
            self.lbl_sec_engine,
            self.lbl_sec_appearance,
            self.lbl_sec_language,
        ):
            lbl.configure(text_color=t["text_muted"])
        for lbl in (
            self.lbl_archive_count,
            self.lbl_save_folder,
            self.lbl_cookies_desc,
            self.lbl_ffmpeg_desc,
            self.lbl_js_desc,
            self.lbl_appearance_desc,
            self.lbl_language_desc,
        ):
            lbl.configure(text_color=t["text_secondary"])
        self.lbl_cookie_source.configure(text_color=t["text_primary"])
        self.lbl_ytdlp_ver.configure(text_color=t["text_primary"])
        self.cookies_header_icon.configure(image=p_icons["cookie"])
        self.btn_clear_archive.configure(
            fg_color=s["danger_soft"],
            hover_color=s["danger_soft_hover"],
            text_color=s["danger_text"],
        )
        self.settings_folder_entry.configure(
            fg_color=t["subtle_bg"],
            border_color=t["input_border"],
            text_color=t["text_primary"],
        )
        self.btn_settings_choose_folder.configure(
            fg_color=t["accent_soft"],
            hover_color=t["accent_soft_hover"],
            text_color=t["accent_text"],
            image=p_icons["folder"],
        )
        self.btn_reset_folder.configure(
            fg_color=t["subtle_bg"],
            hover_color=t["hover_bg"],
            text_color=t["text_primary"],
        )
        self.cookie_file_entry.configure(
            fg_color=t["subtle_bg"],
            border_color=t["input_border"],
            text_color=t["text_primary"],
        )
        self.btn_browse_cookies.configure(
            fg_color=t["accent_soft"],
            hover_color=t["accent_soft_hover"],
            text_color=t["accent_text"],
            image=p_icons["folder"],
        )
        self.btn_update.configure(
            image=None if IS_FROZEN else p_icons["refresh_cta"],
            fg_color=t["subtle_bg"] if IS_FROZEN else t["accent"],
            hover_color=t["subtle_bg"] if IS_FROZEN else t["accent_hover"],
            text_color=t["text_secondary"] if IS_FROZEN else t["on_accent"],
            text_color_disabled=t["text_muted"],
        )
        self._render_env_status()
        self._sync_settings_lang_buttons()

        # Refresh dynamic cards if visible
        if self._startup_session is not None:
            self._show_recovery_banner(self._startup_session, log_notice=False)
        if self._inspection is not None:
            checked_map = {idx: var.get() for idx, var in self._playlist_vars}
            self._show_preview(self._inspection, self._last_thumb_bytes, checked_map=checked_map)

    def _on_nav_change_key(self, view_key: str) -> None:
        self._current_view_key = view_key
        self._close_lang_popup()
        t = self._theme()
        p_icons = self._get_platform_icons(self._active_platform)

        for key, btn in self._nav_buttons.items():
            active = key == view_key
            btn.configure(
                fg_color=t["accent_soft"] if active else "transparent",
                hover_color=t["accent_soft_hover"] if active else t["hover_bg"],
                text_color=t["accent_text"] if active else t["text_secondary"],
                image=p_icons[f"nav_{key}_active" if active else f"nav_{key}_idle"],
            )

        for frame in (self.view_download, self.view_activity, self.view_settings):
            frame.grid_forget()

        target_map = {
            "download": self.view_download,
            "activity": self.view_activity,
            "settings": self.view_settings,
        }
        target_map.get(view_key, self.view_download).grid(row=0, column=0, sticky="nsew")

        if view_key == "settings":
            self._refresh_archive_label()
        elif view_key == "activity":
            self._unread_log_count = 0
        self._refresh_activity_badge()

    def _on_theme_change(self, label: str) -> None:
        mode = "Light" if label == self._t("theme_light") else "Dark"
        self._appearance_mode = mode
        ctk.set_appearance_mode(mode)
        self.settings["appearance"] = mode
        target_label = self._theme_mode_to_label(mode)
        if self.sidebar_theme_selector.get() != target_label:
            self.sidebar_theme_selector.set(target_label)
        if self.settings_theme_selector.get() != target_label:
            self.settings_theme_selector.set(target_label)
        self._apply_platform_theme()
        self._persist_settings()

    # ------------------------------------------------------------------
    # Platform Bar, Strict Validation & Browser Cookies Callbacks
    # ------------------------------------------------------------------
    def _on_platform_change(self, platform: str) -> None:
        if platform not in PLATFORMS or self._busy:
            return
        if platform == self._active_platform:
            return
        self._close_lang_popup()
        self._active_platform = platform
        if self._inspection is not None and self._inspection.platform != platform:
            self._hide_preview()
        self._sync_platform_ui()
        self._apply_platform_theme()
        self._validate_current_urls_ui()

    def _sync_platform_ui(self) -> None:
        is_yt = self._active_platform == "youtube"
        is_ig = self._active_platform == "instagram"
        t = self._theme()
        p_icons = self._get_platform_icons(self._active_platform)
        plat_name = PLATFORM_DISPLAY_NAMES[self._active_platform]

        # Update top platform bar button styles + 2px active indicator pills
        for plat, btn in self._platform_buttons.items():
            active = plat == self._active_platform
            indicator = self._platform_indicators.get(plat)
            if active:
                pt = PLATFORM_THEMES[plat]
                btn.configure(
                    fg_color=pt["accent_soft"],
                    hover_color=pt["accent_soft_hover"],
                    text_color=pt["accent_text"],
                    border_color=pt["accent_soft_hover"],
                    image=p_icons[f"plat_{plat}_active"],
                )
                if indicator is not None:
                    indicator.configure(fg_color=pt["accent"])
            else:
                btn.configure(
                    fg_color="transparent",
                    hover_color=t["hover_bg"],
                    text_color=t["text_secondary"],
                    border_color=t["card_bg"],
                    image=p_icons[f"plat_{plat}_idle"],
                )
                if indicator is not None:
                    indicator.configure(fg_color="transparent")

        self.platform_badge_pill.configure(
            text=f" {plat_name}",
            image=p_icons[f"plat_{self._active_platform}_badge"],
            fg_color=t["accent_soft"],
            text_color=t["accent_text"],
        )

        # Link card header, placeholder & preview button label
        self.lbl_sec_link.configure(text=self._t(f"sec_link_{self._active_platform}"))
        self.btn_inspect.configure(
            text=self._t("btn_preview" if (is_yt or is_ig) else "btn_preview_simple")
        )
        if self._url_has_placeholder:
            self.url_textbox.delete("1.0", "end")
            self.url_textbox.insert("1.0", self._platform_placeholder())

        if self._is_idle_status and not self._busy and self._paused_session is None:
            self.lbl_progress_detail.configure(text=self._t("detail_idle", platform=plat_name))

        # Adaptive switches: YouTube-only vs social platform tips + cookies pill
        if is_yt:
            self.sw_ignore_playlist.grid(row=0, column=2, sticky="e")
            self.platform_info_box.grid_forget()
            self.sw_organize.grid(row=0, column=0, sticky="w", pady=(0, 10))
            self.sub_row.grid(row=1, column=0, sticky="ew")
        else:
            self.sw_ignore_playlist.grid_forget()
            self.sw_organize.grid_forget()
            self.sub_row.grid_forget()
            self.lbl_platform_tip.configure(text=self._t(f"tip_{self._active_platform}"))
            if self._active_platform in COOKIES_RECOMMENDED_PLATFORMS:
                self.btn_cookies_pill.grid(row=1, column=0, sticky="w")
                self._sync_cookie_ui()
            else:
                self.btn_cookies_pill.grid_forget()
            self.platform_info_box.grid(row=0, column=0, sticky="ew")

    def _validate_current_urls_ui(self) -> None:
        raw = self._get_url_text()
        if not raw:
            self._hide_platform_warning()
            return
        urls = normalize_urls(raw)
        if not urls:
            self._hide_platform_warning()
            return
        _matched, mismatched = validate_urls_for_platform(urls, self._active_platform)
        if not mismatched:
            self._hide_platform_warning()
            return

        detected_set = {det for _u, det in mismatched}
        active_name = PLATFORM_DISPLAY_NAMES[self._active_platform]
        if len(detected_set) == 1 and None not in detected_set:
            detected_plat = next(iter(detected_set))
            assert detected_plat is not None
            det_name = PLATFORM_DISPLAY_NAMES[detected_plat]
            self._warn_switch_target = detected_plat
            self.lbl_platform_warn.configure(
                text=self._t("warn_wrong_platform", detected=det_name, active=active_name)
            )
            self.btn_switch_platform.configure(
                text=self._t("btn_switch_platform", platform=det_name)
            )
            self.btn_switch_platform.grid(row=0, column=2, sticky="e", padx=(8, 10), pady=5)
        else:
            self._warn_switch_target = None
            self.lbl_platform_warn.configure(
                text=self._t("warn_unknown_platform", active=active_name)
            )
            self.btn_switch_platform.grid_forget()

        self.platform_warn_bar.grid(row=3, column=0, sticky="ew", padx=18, pady=(0, 10))

    def _hide_platform_warning(self) -> None:
        self._warn_switch_target = None
        self.platform_warn_bar.grid_forget()

    def _apply_suggested_platform(self) -> None:
        target = self._warn_switch_target
        if target and target in PLATFORMS and not self._busy:
            self._close_lang_popup()
            self._active_platform = target
            if self._inspection is not None and self._inspection.platform != target:
                self._hide_preview()
            self._sync_platform_ui()
            self._apply_platform_theme()
            self._validate_current_urls_ui()

    def _enforce_platform_match_or_switch(self, urls: list[str]) -> bool:
        """Return True if URLs match the active platform (or user agrees to switch)."""
        _matched, mismatched = validate_urls_for_platform(urls, self._active_platform)
        if not mismatched:
            self._hide_platform_warning()
            return True

        detected_set = {det for _u, det in mismatched}
        active_name = PLATFORM_DISPLAY_NAMES[self._active_platform]
        if len(detected_set) == 1 and None not in detected_set:
            detected_plat = next(iter(detected_set))
            assert detected_plat is not None
            det_name = PLATFORM_DISPLAY_NAMES[detected_plat]
            switch = messagebox.askyesno(
                self._t("dlg_wrong_platform_title"),
                self._t("dlg_wrong_platform_switch_body", detected=det_name, active=active_name),
            )
            if switch:
                self._close_lang_popup()
                self._active_platform = detected_plat
                if self._inspection is not None and self._inspection.platform != detected_plat:
                    self._hide_preview()
                self._sync_platform_ui()
                self._apply_platform_theme()
                self._hide_platform_warning()
                return True
            self._validate_current_urls_ui()
            return False

        self._validate_current_urls_ui()
        messagebox.showwarning(
            self._t("dlg_wrong_platform_title"),
            self._t("dlg_wrong_platform_body", active=active_name),
        )
        return False

    def _on_cookie_source_change(self, label: str) -> None:
        self._cookie_source = self._cookie_source_labels().get(label, "none")
        self._sync_cookie_ui()
        self._persist_settings()

    def _choose_cookie_file(self) -> None:
        selected = filedialog.askopenfilename(
            title=self._t("dlg_choose_cookies"),
            filetypes=[("Cookies file", "*.txt"), ("All files", "*.*")],
        )
        if selected:
            self._cookie_file_var.set(os.path.normpath(selected))
            self._sync_cookie_ui()
            self._persist_settings()

    def _sync_cookie_ui(self) -> None:
        t = self._theme()
        s = SEMANTIC_THEME
        p_icons = self._get_platform_icons(self._active_platform)
        if self._cookie_source == "file":
            self.cookie_file_row.grid(row=3, column=0, sticky="ew", padx=20, pady=(0, 8))
        else:
            self.cookie_file_row.grid_forget()

        has_active_cookies = (
            self._cookie_source in COOKIE_BROWSER_LABELS
            or (self._cookie_source == "file" and bool(self._cookie_file_var.get().strip()))
        )
        if has_active_cookies:
            src_name = (
                "cookies.txt"
                if self._cookie_source == "file"
                else COOKIE_BROWSER_LABELS[self._cookie_source]
            )
            self.btn_cookies_pill.configure(
                text=self._t("cookies_pill_on", source=src_name),
                image=self._icons["cookie_success"],
                fg_color=s["success_soft"],
                hover_color=s["success_soft_hover"],
                border_color=s["success"],
                text_color=s["success_text"],
            )
        else:
            self.btn_cookies_pill.configure(
                text=self._t("cookies_pill_off"),
                image=p_icons["cookie_muted"],
                fg_color=t["subtle_bg"],
                hover_color=t["hover_bg"],
                border_color=t["border"],
                text_color=t["text_secondary"],
            )

    def _on_mode_change(self, label: str) -> None:
        self._current_mode = MODE_LABELS.get(label, "video_mp4")
        self._sync_quality_controls()
        self._sync_subtitle_controls()
        self._persist_settings()

    def _on_video_quality_mode_change(self, label: str) -> None:
        self._video_quality_mode = "manual" if label == self._t("qual_manual") else "best"
        self._sync_quality_controls()
        self._persist_settings()

    def _on_manual_resolution_selected(self, label: str) -> None:
        val = self._manual_label_to_height.get(label)
        if not val:
            return
        self._active_manual_height = val
        if not self._detected_resolutions:
            if val in MANUAL_CAP_KEYS:
                self._manual_cap_value = val
                self._custom_manual_height = None
            else:
                self._custom_manual_height = val
        else:
            if val in MANUAL_CAP_KEYS:
                self._manual_cap_value = val
        self._persist_settings()

    def _on_audio_quality_change(self, label: str) -> None:
        self._audio_quality_value = self._audio_quality_labels().get(label, "192")
        self._persist_settings()

    def _on_subs_toggle(self) -> None:
        self._sync_subtitle_controls()
        self._persist_settings()

    def _on_sub_lang_change(self, label: str) -> None:
        self._current_sub_lang = self._sub_lang_labels().get(label, "en")
        self._persist_settings()

    def _sync_subtitle_controls(self) -> None:
        t = self._theme()
        s = SEMANTIC_THEME
        is_video = self._current_mode == "video_mp4"
        sw_state = "normal" if (is_video and not self._busy) else "disabled"
        menu_state = "normal" if (is_video and self._subs_var.get() and not self._busy) else "disabled"
        self.sw_subs.configure(state=sw_state)
        self.sw_subs_settings.configure(state=sw_state)
        btn_col = t["accent_soft"] if menu_state == "normal" else t["hover_bg"]
        for m in (self.sub_lang_menu, self.sub_lang_menu_settings):
            m.configure(
                state=menu_state,
                button_color=btn_col,
                text_color=t["text_primary"],
                text_color_disabled=s["text_disabled"],
            )

    def _on_folder_entry_configure(self, event: tk.Event) -> None:
        # Derive a comfortable character budget from the actual rendered entry width
        px_w = max(120, int(event.width))
        max_chars = max(20, int((px_w - 20) / 6.8))
        if abs(max_chars - self._folder_entry_max_chars) >= 2:
            self._folder_entry_max_chars = max_chars
            self._refresh_folder_display()

    def _refresh_folder_display(self) -> None:
        if not hasattr(self, "_output_dir_display_var"):
            return
        full = self._output_dir_var.get() or ""
        self._output_dir_display_var.set(_middle_ellipsize(full, self._folder_entry_max_chars))

    def _set_status_badge(self, text: str, tone: str = "accent") -> None:
        self._current_status_tone = tone
        t = self._theme()
        s = SEMANTIC_THEME
        tones = {
            "accent": (t["accent_soft"], t["accent_text"]),
            "success": (s["success_soft"], s["success_text"]),
            "warning": (s["warning_soft"], s["warning_text"]),
            "danger": (s["danger_soft"], s["danger_text"]),
            "muted": (t["subtle_bg"], t["text_secondary"]),
        }
        bg, fg = tones.get(tone, tones["accent"])
        self.lbl_progress_pct.configure(text=text, fg_color=bg, text_color=fg)

    def _refresh_archive_label(self) -> None:
        count = _count_archive_entries()
        self.lbl_archive_count.configure(text=self._t("history_count", count=count))

    def _render_env_status(self) -> None:
        t = self._theme()
        s = SEMANTIC_THEME
        ver = get_yt_dlp_version()
        self.lbl_ytdlp_ver.configure(
            text=self._t("ytdlp_engine_frozen" if IS_FROZEN else "ytdlp_engine", ver=ver)
        )
        if not self._env_info:
            self.lbl_env_status.configure(text=f"yt-dlp v{ver}")
            self.lbl_env_dot.configure(fg_color=t["text_muted"])
            self.lbl_ffmpeg_badge.configure(
                text=self._t("status_checking"),
                fg_color=t["subtle_bg"],
                text_color=t["text_secondary"],
            )
            self.lbl_js_badge.configure(
                text=self._t("status_checking"),
                fg_color=t["subtle_bg"],
                text_color=t["text_secondary"],
            )
            return
        ffmpeg_ok = bool(self._env_info.get("ffmpeg_ok"))
        runtimes = self._env_info.get("runtimes") or []
        self.lbl_env_dot.configure(
            fg_color=s["success"] if ffmpeg_ok else s["warning"]
        )
        short_ff = "FFmpeg OK" if ffmpeg_ok else "FFmpeg !"
        self.lbl_env_status.configure(text=f"{short_ff}  •  v{ver}")
        self.lbl_ffmpeg_badge.configure(
            text="OK" if ffmpeg_ok else self._t("status_missing"),
            fg_color=s["success_soft"] if ffmpeg_ok else s["warning_soft"],
            text_color=s["success_text"] if ffmpeg_ok else s["warning_text"],
        )
        self.lbl_js_badge.configure(
            text=", ".join(runtimes) if runtimes else self._t("status_default"),
            fg_color=s["success_soft"] if runtimes else t["subtle_bg"],
            text_color=s["success_text"] if runtimes else t["text_secondary"],
        )

    def _paste_clipboard(self) -> None:
        try:
            text = self.clipboard_get().strip()
        except tk.TclError:
            return
        if not text:
            return
        current = self._get_url_text()
        if not current:
            self._set_url_text(text)
        else:
            self._set_url_text(f"{current}\n{text}")
        self._on_url_content_changed()

    def _clear_urls(self) -> None:
        self._set_url_placeholder(True)
        self._hide_platform_warning()
        self._hide_preview()

    def _choose_folder(self) -> Optional[str]:
        selected = filedialog.askdirectory(
            title=self._t("dlg_choose_folder"),
            initialdir=_resolve_initial_dir(self._output_dir_var.get() or str(DEFAULT_OUTPUT_DIR)),
        )
        if not selected:
            return None
        norm = os.path.normpath(selected)
        self._output_dir_var.set(norm)
        self._persist_settings()
        self._append_log(self._t("log_folder_set", folder=norm), level="info")
        return norm

    def _reset_output_dir(self) -> None:
        self._output_dir_var.set(str(DEFAULT_OUTPUT_DIR))
        self._persist_settings()
        self._append_log(self._t("log_folder_reset", folder=DEFAULT_OUTPUT_DIR), level="info")

    def _open_folder(self) -> None:
        folder = self._output_dir_var.get() or str(DEFAULT_OUTPUT_DIR)
        os.makedirs(folder, exist_ok=True)
        try:
            if sys.platform == "win32":
                os.startfile(folder)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", folder])
            else:
                subprocess.Popen(["xdg-open", folder])
        except Exception as exc:
            messagebox.showerror(
                self._t("dlg_open_folder_err_title"),
                self._t("dlg_open_folder_err_body", err=exc),
            )

    def _clear_archive(self) -> None:
        count = _count_archive_entries()
        if count == 0:
            messagebox.showinfo(
                self._t("dlg_history_empty_title"), self._t("dlg_history_empty_body")
            )
            return

        confirm = messagebox.askyesno(
            self._t("dlg_clear_history_title"),
            self._t("dlg_clear_history_body", count=count),
        )
        if confirm:
            try:
                ARCHIVE_PATH.unlink(missing_ok=True)
                self._refresh_archive_label()
                self._append_log(self._t("log_history_cleared"), level="info")
            except Exception as exc:
                messagebox.showerror(
                    self._t("dlg_err_title"), self._t("dlg_clear_history_err", err=exc)
                )

    def _copy_log(self) -> None:
        content = self.log_box.get("1.0", "end").strip()
        if not content:
            return
        self.clipboard_clear()
        self.clipboard_append(content)
        self._append_log(self._t("log_copied"), level="info")

    def _clear_log(self) -> None:
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")
        self._log_count = 0
        self._unread_log_count = 0
        self._refresh_activity_badge()

    def _append_log(self, message: str, level: str = "info") -> None:
        now = datetime.now().strftime("%H:%M:%S")
        tag = level if level in ("info", "success", "warning", "error") else "info"
        self.log_box.configure(state="normal")
        try:
            tb = self.log_box._textbox
            tb.insert("end", f"[{now}] ", "timestamp")
            tb.insert("end", f"{message}\n", tag)
        except Exception:
            self.log_box.insert("end", f"[{now}] {message}\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

        self._log_count += 1
        if self._current_view_key != "activity":
            self._unread_log_count += 1
            self._refresh_activity_badge()

    def _set_busy(self, busy: bool, task: str = "") -> None:
        self._busy = busy
        self._active_task = task if busy else ""
        if busy:
            self._is_idle_status = False
        self._sync_action_buttons()
        self._sync_quality_controls()
        self._sync_subtitle_controls()

    def _busy_cta_fill(self) -> tuple[str, str]:
        t = self._theme()
        if self._active_platform == "x":
            # Keep X Dark crisp monochrome with strong >= 14:1 contrast while clearly busy
            return ("#27272A", "#D4D4D8")
        return t["accent"]

    def _sync_secondary_dock_buttons(self, pause_enabled: bool, cancel_enabled: bool) -> None:
        t = self._theme()
        s = SEMANTIC_THEME
        if pause_enabled:
            self.btn_pause.configure(
                state="normal",
                fg_color=s["warning_soft"],
                hover_color=s["warning_soft_hover"],
                border_width=1,
                border_color=s["warning"],
                text_color=s["warning_text"],
                image=self._icons["pause"],
            )
        else:
            self.btn_pause.configure(
                state="disabled",
                fg_color=t["subtle_bg"],
                hover_color=t["subtle_bg"],
                border_width=1,
                border_color=t["border"],
                text_color_disabled=s["text_disabled"],
                image=self._icons["pause_disabled"],
            )

        if cancel_enabled:
            self.btn_cancel.configure(
                state="normal",
                fg_color=s["neutral_btn_bg"],
                hover_color=s["neutral_btn_hover"],
                border_width=1,
                border_color=t["border"],
                text_color=s["neutral_btn_text"],
                image=self._icons["stop_neutral"],
            )
        else:
            self.btn_cancel.configure(
                state="disabled",
                fg_color=t["subtle_bg"],
                hover_color=t["subtle_bg"],
                border_width=1,
                border_color=t["border"],
                text_color_disabled=s["text_disabled"],
                image=self._icons["stop_disabled"],
            )

    def _sync_action_buttons(self) -> None:
        t = self._theme()
        p_icons = self._get_platform_icons(self._active_platform)
        if self._busy:
            is_dl = self._active_task == "download"
            self.btn_download.configure(
                state="disabled",
                text=self._t("btn_downloading" if is_dl else "btn_working"),
                image=p_icons["download_cta"],
                fg_color=self._busy_cta_fill(),
                hover_color=self._busy_cta_fill(),
                text_color=t["on_accent"],
                text_color_disabled=t["on_accent"],
            )
            self._sync_secondary_dock_buttons(pause_enabled=is_dl, cancel_enabled=is_dl)
            self.btn_inspect.configure(state="disabled")
            self.btn_update.configure(state="disabled")
            self.btn_choose_folder.configure(state="disabled")
            self.btn_settings_choose_folder.configure(state="disabled")
            self.btn_reset_folder.configure(state="disabled")
            self.mode_selector.configure(state="disabled")
            for p_btn in self._platform_buttons.values():
                p_btn.configure(state="disabled")
            return

        self.btn_inspect.configure(state="normal")
        self.btn_update.configure(state="disabled" if IS_FROZEN else "normal")
        self.btn_choose_folder.configure(state="normal")
        self.btn_settings_choose_folder.configure(state="normal")
        self.btn_reset_folder.configure(state="normal")
        self.mode_selector.configure(state="normal")
        for p_btn in self._platform_buttons.values():
            p_btn.configure(state="normal")

        if self._paused_session is not None:
            self.btn_download.configure(
                state="normal",
                text=self._t("btn_resume_download"),
                image=p_icons["play_cta"],
                fg_color=t["accent"],
                hover_color=t["accent_hover"],
                text_color=t["on_accent"],
                text_color_disabled=t["on_accent"],
            )
            self._sync_secondary_dock_buttons(pause_enabled=False, cancel_enabled=True)
        else:
            self.btn_download.configure(
                state="normal",
                text=self._t("btn_download_now"),
                image=p_icons["download_cta"],
                fg_color=t["accent"],
                hover_color=t["accent_hover"],
                text_color=t["on_accent"],
                text_color_disabled=t["on_accent"],
            )
            self._sync_secondary_dock_buttons(pause_enabled=False, cancel_enabled=False)

    # ------------------------------------------------------------------
    # Automatic Session Recovery
    # ------------------------------------------------------------------
    def _check_saved_session(self) -> None:
        saved = load_session()
        if not saved:
            return
        self._startup_session = saved
        self._show_recovery_banner(saved)

    def _show_recovery_banner(self, session: SessionState, log_notice: bool = True) -> None:
        for child in self.recovery_banner.winfo_children():
            child.destroy()

        t = self._theme()
        s = SEMANTIC_THEME
        p_icons = self._get_platform_icons(self._active_platform)
        self.recovery_banner.configure(
            border_color=s["warning"],
            fg_color=s["warning_soft"],
            bg_color=t["app_bg"],
        )

        if session.status == "paused":
            headline = self._t("rec_paused")
        elif session.status == "interrupted":
            headline = self._t("rec_interrupted")
        else:
            headline = self._t("rec_crashed")

        details: list[str] = []
        if session.last_badge or session.last_title:
            item_txt = (
                f"{session.last_badge} • {session.last_title}"
                if session.last_badge
                else session.last_title
            )
            if len(item_txt) > 48:
                item_txt = item_txt[:45] + "..."
            details.append(self._t("rec_last", item=item_txt))
        if session.completed_ids:
            details.append(self._t("rec_completed", count=len(session.completed_ids)))
        if session.config.playlist_items:
            details.append(self._t("rec_items", items=session.config.playlist_items))
        if session.updated_at:
            friendly_ts = _format_friendly_timestamp(session.updated_at)
            if friendly_ts:
                details.append(self._t("rec_saved", time=friendly_ts))

        ctk.CTkLabel(self.recovery_banner, text="", image=self._icons["alert"]).grid(
            row=0, column=0, sticky="w", padx=(14, 0), pady=10
        )

        text_box = ctk.CTkFrame(self.recovery_banner, fg_color="transparent")
        text_box.grid(row=0, column=1, sticky="ew", padx=(10, 12), pady=9)
        text_box.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            text_box,
            text=headline,
            font=self._font(12, "bold"),
            text_color=s["warning_text"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        if details:
            lbl_details = ctk.CTkLabel(
                text_box,
                text=" • ".join(details),
                font=self._font(11),
                text_color=s["warning_text"],
                anchor="w",
                justify="left",
                wraplength=420,
            )
            lbl_details.grid(row=1, column=0, sticky="ew", pady=(2, 0))
            text_box.bind(
                "<Configure>",
                lambda e, lbl=lbl_details: lbl.configure(wraplength=max(160, int(e.width) - 4)),
                add="+",
            )

        btns = ctk.CTkFrame(self.recovery_banner, fg_color="transparent")
        btns.grid(row=0, column=2, sticky="e", padx=(0, 14), pady=10)

        btn_res = ctk.CTkButton(
            btns,
            text=self._t("btn_resume"),
            image=p_icons["play_cta"],
            compound="left",
            width=96,
            height=30,
            corner_radius=10,
            fg_color=t["accent"],
            hover_color=t["accent_hover"],
            text_color=t["on_accent"],
            font=self._font(11, "bold"),
            command=self._resume_startup_session,
        )
        btn_res.grid(row=0, column=0, padx=(0, 6))
        _set_cursor_hand(btn_res)

        btn_dis = ctk.CTkButton(
            btns,
            text=self._t("btn_discard"),
            width=82,
            height=30,
            corner_radius=10,
            fg_color=t["subtle_bg"],
            hover_color=t["hover_bg"],
            text_color=t["text_primary"],
            font=self._font(11, "bold"),
            command=self._discard_startup_session,
        )
        btn_dis.grid(row=0, column=1)
        _set_cursor_hand(btn_dis)

        self.recovery_banner.grid(row=0, column=0, sticky="ew", padx=(8, 16), pady=(2, 8))
        if log_notice:
            self._append_log(self._t("log_session_found"), level="warning")

    def _hide_recovery_banner(self) -> None:
        self.recovery_banner.grid_forget()
        self._startup_session = None

    def _resume_startup_session(self) -> None:
        if self._busy or not self._startup_session:
            return
        session = self._startup_session
        self._hide_recovery_banner()
        self._resume_session(session)

    def _discard_startup_session(self) -> None:
        if self._busy:
            return
        clear_session(cleanup_parts=True)
        self._hide_recovery_banner()
        self._append_log(self._t("log_session_discarded"), level="info")

    def _apply_config_to_ui(self, config: DownloadConfig) -> None:
        self._set_url_text("\n".join(config.urls))
        self._output_dir_var.set(config.output_dir)
        self._current_mode = config.mode if config.mode in MODE_TO_LABEL else "video_mp4"
        if config.platform in PLATFORMS:
            self._active_platform = config.platform
        if config.cookie_source in COOKIE_SOURCES:
            self._cookie_source = config.cookie_source
            self._cookie_source_label_var.set(self._cookie_source_to_label(self._cookie_source))
        if config.cookie_file:
            self._cookie_file_var.set(config.cookie_file)
        self._sync_platform_ui()
        self._apply_platform_theme()
        self._sync_cookie_ui()
        self._hide_platform_warning()

        q = str(config.video_quality or "best")
        if q == "best":
            self._video_quality_mode = "best"
            self._custom_manual_height = None
        else:
            self._video_quality_mode = "manual"
            if q in MANUAL_CAP_KEYS:
                self._manual_cap_value = q
                self._active_manual_height = q
                self._custom_manual_height = None
            else:
                self._custom_manual_height = q
                self._active_manual_height = q

        self._audio_quality_value = (
            config.audio_quality if config.audio_quality in AUDIO_QUALITY_KEYS else "192"
        )
        self._current_sub_lang = (
            config.subtitle_lang if config.subtitle_lang in SUB_LANG_KEYS else "en"
        )
        self.mode_selector.set(MODE_TO_LABEL.get(self._current_mode, "MP4"))
        self._sub_lang_label_var.set(self._sub_lang_to_label(self._current_sub_lang))
        self._organize_var.set(bool(config.organize_playlist_folder))
        self._skip_var.set(bool(config.skip_downloaded))
        self._subs_var.set(bool(config.download_subtitles))
        self._ignore_playlist_var.set(bool(config.ignore_playlist))
        self._sync_quality_controls()
        self._sync_subtitle_controls()

    def _set_progress_bar(self, mode: str, ratio: float = 0.0) -> None:
        t = self._theme()
        if mode == "indeterminate":
            self.progress_bar.configure(progress_color=t["accent"])
            if not self._progress_indeterminate:
                self.progress_bar.configure(mode="indeterminate")
                self.progress_bar.start()
                self._progress_indeterminate = True
        else:
            if self._progress_indeterminate:
                self.progress_bar.stop()
                self.progress_bar.configure(mode="determinate")
                self._progress_indeterminate = False
            clamped = min(max(ratio, 0.0), 1.0)
            self.progress_bar.set(clamped)
            # Hide CTk's rounded-cap stub dot cleanly when idle at 0%
            self.progress_bar.configure(
                progress_color=t["accent"] if clamped > 0.0 else t["subtle_bg"]
            )

    def _persist_settings(self) -> None:
        self.settings.update(
            {
                "output_dir": self._output_dir_var.get(),
                "mode": self._current_mode,
                "video_quality_mode": self._video_quality_mode,
                "video_quality": self._manual_cap_value,
                "audio_quality": self._audio_quality_value,
                "organize_playlist_folder": bool(self._organize_var.get()),
                "skip_downloaded": bool(self._skip_var.get()),
                "download_subtitles": bool(self._subs_var.get()),
                "subtitle_lang": self._current_sub_lang,
                "ignore_playlist": bool(self._ignore_playlist_var.get()),
                "ask_folder_each_time": bool(self._ask_folder_var.get()),
                "cookie_source": self._cookie_source,
                "cookie_file": self._cookie_file_var.get().strip(),
                "language": self._lang,
            }
        )
        save_settings(self.settings)

    # ------------------------------------------------------------------
    # Background Environment Check
    # ------------------------------------------------------------------
    def _check_environment_async(self) -> None:
        def worker() -> None:
            ffmpeg_ok = detect_ffmpeg_dir() is not None
            runtimes = detect_js_runtimes()
            self._events.put(("env_status", {"ffmpeg_ok": ffmpeg_ok, "runtimes": list(runtimes.keys())}))

        threading.Thread(target=worker, daemon=True).start()

    # ------------------------------------------------------------------
    # Link Preview / Playlist & Channel Picker + Exact Resolution Detection
    # ------------------------------------------------------------------
    def _start_inspect(self) -> None:
        if self._busy:
            return
        urls = normalize_urls(self._get_url_text())
        if not urls:
            messagebox.showwarning(
                self._t("dlg_url_req_title"),
                self._t("dlg_url_req_body", platform=PLATFORM_DISPLAY_NAMES[self._active_platform]),
            )
            return
        if not self._enforce_platform_match_or_switch(urls):
            return

        target_url = urls[0]
        ignore_pl = bool(self._ignore_playlist_var.get()) if self._active_platform == "youtube" else False
        cookie_src = self._cookie_source
        cookie_file = self._cookie_file_var.get().strip()
        self._set_busy(True, task="inspect")
        self._set_progress_bar("indeterminate")
        self._set_status_badge(self._t("badge_inspecting"), "accent")
        self.lbl_progress_title.configure(text=self._t("msg_fetching_details"))
        self.lbl_progress_detail.configure(text=target_url)
        self._append_log(self._t("log_inspecting", url=target_url), level="info")

        def worker() -> None:
            try:
                inspection = inspect_url(
                    target_url,
                    ignore_playlist=ignore_pl,
                    cookie_source=cookie_src,
                    cookie_file=cookie_file,
                )
                thumb_bytes = fetch_thumbnail_bytes(inspection.thumbnail_url or "")
                self._events.put(
                    (
                        "inspect_done",
                        {"inspection": inspection, "thumb_bytes": thumb_bytes, "url": target_url},
                    )
                )
            except Exception as exc:
                self._events.put(("inspect_error", {"error": str(exc)}))

        threading.Thread(target=worker, daemon=True).start()

    def _pick_closest_detected_height(self, resolutions: list[VideoResolutionOption]) -> str:
        if not resolutions:
            return self._manual_cap_value
        try:
            cap = int(self._manual_cap_value)
        except ValueError:
            cap = 1080
        # Prefer highest available resolution <= cap; otherwise pick the highest available.
        at_or_below = [opt.height for opt in resolutions if opt.height <= cap]
        if at_or_below:
            return str(max(at_or_below))
        return str(resolutions[0].height)

    def _switch_to_manual_quality(self) -> None:
        self._video_quality_mode = "manual"
        self._sync_quality_controls()
        self._persist_settings()

    def _show_preview(
        self,
        inspection: MediaInspection,
        thumb_bytes: Optional[bytes],
        checked_map: Optional[dict[int, bool]] = None,
    ) -> None:
        for child in self.preview_card.winfo_children():
            child.destroy()

        t = self._theme()
        s = SEMANTIC_THEME
        p_icons = self._get_platform_icons(self._active_platform)
        self.preview_card.configure(fg_color=t["card_bg"], border_color=t["accent_soft_hover"])

        self._inspection = inspection
        self._last_thumb_bytes = thumb_bytes
        self._inspected_url = inspection.url
        self._playlist_vars = []
        self._playlist_check_widgets = []
        self._preview_capped = False
        self._thumb_ctk_image = None
        self.filter_entry = None
        self._playlist_filter_var.set("")

        # Update detected resolutions for single videos
        if not inspection.is_playlist and inspection.available_resolutions:
            self._detected_resolutions = list(inspection.available_resolutions)
            self._custom_manual_height = None
            if str(self._active_manual_height) not in {str(o.height) for o in self._detected_resolutions}:
                self._active_manual_height = self._pick_closest_detected_height(self._detected_resolutions)
        else:
            self._detected_resolutions = []
            self._custom_manual_height = None

        self._sync_quality_controls()

        top_row = ctk.CTkFrame(self.preview_card, fg_color="transparent")
        top_row.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 12))
        top_row.grid_columnconfigure(1, weight=1)

        if thumb_bytes:
            try:
                rounded = _make_rounded_thumbnail(thumb_bytes, size=(148, 84), radius=10)
                self._thumb_ctk_image = ctk.CTkImage(
                    light_image=rounded, dark_image=rounded, size=(148, 84)
                )
                ctk.CTkLabel(top_row, text="", image=self._thumb_ctk_image).grid(
                    row=0, column=0, rowspan=3, sticky="nw", padx=(0, 14)
                )
            except Exception:
                pass

        info_box = ctk.CTkFrame(top_row, fg_color="transparent")
        info_box.grid(row=0, column=1, sticky="nsew")
        info_box.grid_columnconfigure(0, weight=1)

        badge_row = ctk.CTkFrame(info_box, fg_color="transparent")
        badge_row.grid(row=0, column=0, sticky="w", pady=(0, 4))

        badge_key, badge_bg, badge_fg = self._media_badge_colors(inspection.media_type)
        ctk.CTkLabel(
            badge_row,
            text=self._t(badge_key),
            corner_radius=7,
            fg_color=badge_bg,
            text_color=badge_fg,
            font=self._font(10, "bold"),
            padx=8,
            pady=2,
        ).grid(row=0, column=0, sticky="w")

        # Show concise quality summary pill for single videos, or photo badge for IG photo posts
        if not inspection.is_playlist and inspection.media_type == "photo":
            ctk.CTkLabel(
                badge_row,
                text=self._t("preview_photo_badge"),
                corner_radius=7,
                fg_color=s["success_soft"],
                text_color=s["success_text"],
                font=self._font(10, "bold"),
                padx=8,
                pady=2,
            ).grid(row=0, column=1, sticky="w", padx=(6, 0))
        elif not inspection.is_playlist and inspection.available_resolutions:
            top_opt = inspection.available_resolutions[0]
            if top_opt.fps and top_opt.fps >= 45:
                max_lbl = (
                    f"{top_opt.height}p{top_opt.fps}"
                    if top_opt.label.endswith("p")
                    else f"{top_opt.label} {top_opt.fps}fps"
                )
            else:
                max_lbl = top_opt.label
            q_summary = self._t(
                "preview_qualities_summary",
                max_res=max_lbl,
                count=len(inspection.available_resolutions),
            )
            ctk.CTkLabel(
                badge_row,
                text=q_summary,
                corner_radius=7,
                fg_color=s["success_soft"],
                text_color=s["success_text"],
                font=self._font(10, "bold"),
                padx=8,
                pady=2,
            ).grid(row=0, column=1, sticky="w", padx=(6, 0))

        ctk.CTkLabel(
            info_box,
            text=inspection.title,
            font=self._font(13, "bold", heading=True),
            text_color=t["text_primary"],
            anchor="w",
            wraplength=440,
            justify="left",
        ).grid(row=1, column=0, sticky="w")

        meta_row = ctk.CTkFrame(info_box, fg_color="transparent")
        meta_row.grid(row=2, column=0, sticky="ew", pady=(3, 0))

        meta_parts: list[str] = []
        if inspection.uploader:
            meta_parts.append(inspection.uploader)
        if inspection.is_playlist:
            count_key = "items_count" if inspection.media_type == "carousel" else "videos_count"
            meta_parts.append(self._t(count_key, count=len(inspection.items)))
        elif inspection.duration is not None:
            meta_parts.append(format_duration(inspection.duration))

        ctk.CTkLabel(
            meta_row,
            text=" • ".join(meta_parts) if meta_parts else "",
            font=self._font(11),
            text_color=t["text_secondary"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        if (
            not inspection.is_playlist
            and inspection.available_resolutions
            and self._current_mode == "video_mp4"
            and self._video_quality_mode == "best"
        ):
            btn_pick = ctk.CTkButton(
                meta_row,
                text=self._t("btn_pick_quality"),
                image=p_icons["sliders"],
                compound="left",
                height=24,
                corner_radius=8,
                fg_color=t["accent_soft"],
                hover_color=t["accent_soft_hover"],
                text_color=t["accent_text"],
                font=self._font(10, "bold"),
                command=self._switch_to_manual_quality,
            )
            btn_pick.grid(row=0, column=1, sticky="w", padx=(10, 0))
            _set_cursor_hand(btn_pick)

        btn_close = ctk.CTkButton(
            top_row,
            text=self._t("btn_close_preview"),
            image=p_icons["close"],
            compound="left",
            width=78,
            height=28,
            corner_radius=9,
            fg_color=t["subtle_bg"],
            hover_color=t["hover_bg"],
            text_color=t["text_secondary"],
            font=self._font(11, "bold"),
            command=self._hide_preview,
        )
        btn_close.grid(row=0, column=2, sticky="ne", padx=(8, 0))
        _set_cursor_hand(btn_close)

        if inspection.is_playlist and inspection.items:
            total_items = len(inspection.items)
            visible_items = inspection.items[:MAX_PREVIEW_ITEMS]
            self._preview_capped = total_items > MAX_PREVIEW_ITEMS

            controls = ctk.CTkFrame(self.preview_card, fg_color="transparent")
            controls.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 8))
            controls.grid_columnconfigure(2, weight=1)

            btn_all = ctk.CTkButton(
                controls,
                text=self._t("btn_select_all"),
                width=96,
                height=28,
                corner_radius=9,
                fg_color=t["subtle_bg"],
                hover_color=t["hover_bg"],
                text_color=t["text_primary"],
                font=self._font(11, "bold"),
                command=lambda: self._toggle_all_playlist(True),
            )
            btn_all.grid(row=0, column=0, padx=(0, 6))
            _set_cursor_hand(btn_all)

            btn_none = ctk.CTkButton(
                controls,
                text=self._t("btn_deselect_all"),
                width=96,
                height=28,
                corner_radius=9,
                fg_color=t["subtle_bg"],
                hover_color=t["hover_bg"],
                text_color=t["text_secondary"],
                font=self._font(11, "bold"),
                command=lambda: self._toggle_all_playlist(False),
            )
            btn_none.grid(row=0, column=1, padx=(0, 10))
            _set_cursor_hand(btn_none)

            filter_entry = ctk.CTkEntry(
                controls,
                textvariable=self._playlist_filter_var,
                placeholder_text=self._t("ph_filter_videos"),
                height=28,
                corner_radius=9,
                border_width=1,
                border_color=t["input_border"],
                fg_color=t["subtle_bg"],
                text_color=t["text_primary"],
                placeholder_text_color=t["text_muted"],
                font=self._font(11),
            )
            filter_entry.grid(row=0, column=2, sticky="ew", padx=(0, 10))
            filter_entry.bind("<KeyRelease>", lambda _e: self._apply_playlist_filter())
            filter_entry.bind(
                "<FocusIn>",
                lambda _e, w=filter_entry: w.configure(border_color=self._theme()["accent"]),
                add="+",
            )
            filter_entry.bind(
                "<FocusOut>",
                lambda _e, w=filter_entry: w.configure(border_color=self._theme()["input_border"]),
                add="+",
            )
            self.filter_entry = filter_entry

            self.lbl_selection_count = ctk.CTkLabel(
                controls,
                text="",
                corner_radius=8,
                fg_color=t["accent_soft"],
                text_color=t["accent_text"],
                font=self._font(11, "bold"),
                padx=10,
                pady=2,
            )
            self.lbl_selection_count.grid(row=0, column=3, sticky="e")

            if self._preview_capped:
                ctk.CTkLabel(
                    self.preview_card,
                    text=self._t("preview_cap_notice", shown=MAX_PREVIEW_ITEMS, total=total_items),
                    font=self._font(11),
                    text_color=s["warning_text"],
                    anchor="w",
                ).grid(row=2, column=0, sticky="w", padx=16, pady=(0, 4))

            scroll = ctk.CTkScrollableFrame(
                self.preview_card,
                height=130,
                corner_radius=12,
                fg_color=t["subtle_bg"],
                border_width=1,
                border_color=t["border"],
                scrollbar_button_color=t["border"],
                scrollbar_button_hover_color=t["accent"],
            )
            scroll.grid(row=3, column=0, sticky="ew", padx=16, pady=(0, 14))
            scroll.grid_columnconfigure(0, weight=1)
            self._playlist_scroll = scroll

            for item in visible_items:
                initial = checked_map.get(item.index, True) if checked_map else True
                var = tk.BooleanVar(value=initial)
                self._playlist_vars.append((item.index, var))
                dur = f" ({format_duration(item.duration)})" if item.duration else ""
                type_prefix = ""
                if inspection.media_type == "carousel":
                    type_prefix = (
                        f"{self._t('item_tag_photo' if item.item_type == 'photo' else 'item_tag_video')} "
                    )
                label = f"{item.index:02d}. {type_prefix}{item.title}{dur}"
                chk = ctk.CTkCheckBox(
                    scroll,
                    text=label,
                    variable=var,
                    checkbox_width=18,
                    checkbox_height=18,
                    corner_radius=5,
                    fg_color=t["accent"],
                    hover_color=t["accent_hover"],
                    checkmark_color=t["on_accent"],
                    border_color=t["input_border"],
                    text_color=t["text_primary"],
                    font=self._font(12),
                    command=self._update_playlist_selection_count,
                )
                chk.grid(sticky="w", pady=2, padx=4)
                _set_cursor_hand(chk)
                self._playlist_check_widgets.append((label.lower(), chk))

            self._update_playlist_selection_count()

        self.preview_card.grid(row=2, column=0, sticky="ew", padx=(8, 16), pady=(0, 8))

    def _apply_playlist_filter(self) -> None:
        query = self._playlist_filter_var.get().strip().lower()
        for label_lower, chk in self._playlist_check_widgets:
            if not query or query in label_lower:
                chk.grid()
            else:
                chk.grid_remove()
        if self._playlist_scroll is not None:
            try:
                self._playlist_scroll.update_idletasks()
                canvas = self._playlist_scroll._parent_canvas
                canvas.configure(scrollregion=canvas.bbox("all"))
                canvas.yview_moveto(0.0)
            except Exception:
                pass

    def _toggle_all_playlist(self, checked: bool) -> None:
        for _idx, var in self._playlist_vars:
            var.set(checked)
        self._update_playlist_selection_count()

    def _update_playlist_selection_count(self) -> None:
        if not hasattr(self, "lbl_selection_count") or not self._playlist_vars:
            return
        selected = sum(1 for _idx, var in self._playlist_vars if var.get())
        total = (
            len(self._inspection.items)
            if (self._inspection and self._preview_capped)
            else len(self._playlist_vars)
        )
        if self._preview_capped and selected == len(self._playlist_vars):
            self.lbl_selection_count.configure(text=self._t("all_selected", total=total))
        else:
            self.lbl_selection_count.configure(
                text=self._t("selected_of_total", selected=selected, total=total)
            )

    def _hide_preview(self) -> None:
        self.preview_card.grid_forget()
        self._playlist_scroll = None
        self._inspection = None
        self._last_thumb_bytes = None
        self._inspected_url = ""
        self._playlist_vars = []
        self._playlist_check_widgets = []
        self._detected_resolutions = []
        self._preview_capped = False
        self._thumb_ctk_image = None
        self._sync_quality_controls()

    # ------------------------------------------------------------------
    # Download Execution, Pause & Resume
    # ------------------------------------------------------------------
    def _on_primary_download_click(self) -> None:
        if self._busy:
            return
        if self._paused_session is not None:
            self._resume_session(self._paused_session)
            return
        self._start_download()

    def _start_download(self) -> None:
        if self._busy:
            return
        urls = normalize_urls(self._get_url_text())
        if not urls:
            messagebox.showwarning(self._t("dlg_no_url_title"), self._t("dlg_no_url_body"))
            return
        if not self._enforce_platform_match_or_switch(urls):
            return

        playlist_items_spec: Optional[str] = None
        if (
            self._inspection
            and self._inspection.is_playlist
            and self._playlist_vars
            and len(urls) == 1
            and urls[0] == self._inspected_url
            and (self._active_platform != "youtube" or not self._ignore_playlist_var.get())
        ):
            selected_indices = [idx for idx, var in self._playlist_vars if var.get()]
            if not selected_indices:
                messagebox.showwarning(self._t("dlg_no_sel_title"), self._t("dlg_no_sel_body"))
                return
            if len(selected_indices) < len(self._playlist_vars):
                playlist_items_spec = format_playlist_items_spec(selected_indices)

        if self._ask_folder_var.get():
            chosen = self._choose_folder()
            if not chosen:
                return

        self._hide_recovery_banner()
        self._paused_session = None

        config = DownloadConfig(
            urls=urls,
            output_dir=self._output_dir_var.get() or str(DEFAULT_OUTPUT_DIR),
            mode=self._current_mode,
            video_quality=self._get_effective_video_quality(),
            audio_quality=self._audio_quality_value,
            organize_playlist_folder=bool(self._organize_var.get()),
            skip_downloaded=bool(self._skip_var.get()),
            download_subtitles=bool(self._subs_var.get()),
            subtitle_lang=self._current_sub_lang,
            ignore_playlist=bool(self._ignore_playlist_var.get()) if self._active_platform == "youtube" else False,
            playlist_items=playlist_items_spec,
            platform=self._active_platform,
            cookie_source=self._cookie_source,
            cookie_file=self._cookie_file_var.get().strip(),
        )
        self._launch_download_worker(config, resume_session=None)

    def _resume_session(self, session: SessionState) -> None:
        if self._busy:
            return
        self._hide_recovery_banner()
        self._paused_session = None
        self._apply_config_to_ui(session.config)
        self._append_log(self._t("log_resuming_saved", count=len(session.completed_ids)), level="info")
        self._launch_download_worker(session.config, resume_session=session)

    def _launch_download_worker(
        self, config: DownloadConfig, resume_session: Optional[SessionState]
    ) -> None:
        self._persist_settings()
        self._cancel_event.clear()
        self._pause_event.clear()
        self._set_busy(True, task="download")
        self._set_progress_bar("indeterminate")
        self._set_status_badge(self._t("badge_starting"), "accent")
        self.lbl_progress_title.configure(
            text=self._t("msg_resuming" if resume_session else "msg_preparing")
        )
        self.lbl_progress_detail.configure(
            text=self._t("msg_connecting", platform=PLATFORM_DISPLAY_NAMES[config.platform])
        )

        if not resume_session:
            self._append_log(
                self._t(
                    "log_starting",
                    mode=f"{MODE_TO_LABEL.get(config.mode, config.mode)} / {config.video_quality}"
                    if config.mode == "video_mp4"
                    else MODE_TO_LABEL.get(config.mode, config.mode),
                    folder=config.output_dir,
                ),
                level="info",
            )
            if config.playlist_items:
                self._append_log(self._t("log_selected_items", items=config.playlist_items), level="info")

        def emit(event_type: str, payload: dict[str, Any]) -> None:
            self._events.put((event_type, payload))

        def worker() -> None:
            summary = run_download(
                config=config,
                cancel_event=self._cancel_event,
                emit=emit,
                pause_event=self._pause_event,
                session=resume_session,
            )
            self._events.put(("download_done", {"summary": summary}))

        self._worker_thread = threading.Thread(target=worker, daemon=True)
        self._worker_thread.start()

    def _pause_download(self) -> None:
        if not self._busy or self._active_task != "download":
            return
        self._pause_event.set()
        self.btn_pause.configure(state="disabled")
        self._set_status_badge(self._t("badge_pausing"), "warning")
        self.lbl_progress_detail.configure(text=self._t("msg_pausing_disk"))
        self._append_log(self._t("log_pause_req"), level="warning")

    def _cancel_operation(self) -> None:
        if self._busy and self._active_task == "download":
            self._cancel_event.set()
            self.btn_pause.configure(state="disabled")
            self.btn_cancel.configure(state="disabled")
            self._set_status_badge(self._t("badge_cancelling"), "danger")
            self.lbl_progress_detail.configure(text=self._t("msg_cancelling_clean"))
            self._append_log(self._t("log_cancel_req"), level="warning")
            return

        if not self._busy and self._paused_session is not None:
            clear_session(cleanup_parts=True)
            self._paused_session = None
            self._is_idle_status = True
            self._sync_action_buttons()
            self._set_progress_bar("determinate", 0.0)
            self._set_status_badge(self._t("status_idle"), "muted")
            self.lbl_progress_title.configure(text=self._t("msg_discarded"))
            self.lbl_progress_detail.configure(text=self._t("msg_discarded_detail"))
            self._append_log(self._t("log_paused_discarded"), level="warning")

    # ------------------------------------------------------------------
    # yt-dlp Updater
    # ------------------------------------------------------------------
    def _start_update_yt_dlp(self) -> None:
        if self._busy or IS_FROZEN:
            return
        self._set_busy(True, task="update")
        self._set_progress_bar("indeterminate")
        self._set_status_badge(self._t("badge_updating"), "accent")
        self.lbl_progress_title.configure(text=self._t("msg_updating_ytdlp"))
        self.lbl_progress_detail.configure(text=self._t("msg_checking_pip"))
        self._append_log(self._t("log_checking_updates"), level="info")

        def worker() -> None:
            ok, msg = update_yt_dlp(
                lambda line: self._events.put(("log", {"level": "info", "message": line}))
            )
            self._events.put(("update_done", {"ok": ok, "message": msg}))

        threading.Thread(target=worker, daemon=True).start()

    # ------------------------------------------------------------------
    # Thread-safe Event Polling
    # ------------------------------------------------------------------
    def _poll_events(self) -> None:
        try:
            while True:
                event_type, payload = self._events.get_nowait()
                self._handle_event(event_type, payload)
        except queue.Empty:
            pass
        self.after(60, self._poll_events)

    def _handle_event(self, event_type: str, payload: dict[str, Any]) -> None:
        if event_type == "env_status":
            self._env_info = {
                "ffmpeg_ok": bool(payload.get("ffmpeg_ok")),
                "runtimes": list(payload.get("runtimes") or []),
            }
            self._render_env_status()

        elif event_type == "log":
            msg = str(payload.get("message") or "")
            level = str(payload.get("level") or "info")
            if msg:
                self._append_log(msg, level=level)

        elif event_type == "progress":
            self._is_idle_status = False
            title = str(payload.get("title") or "")
            badge = str(payload.get("badge") or "")
            ratio = float(payload.get("ratio") or 0.0)
            mode = str(payload.get("mode") or "determinate")
            header = f"{badge} • {title}" if badge else title
            self.lbl_progress_title.configure(text=header or self._t("btn_downloading"))
            self.lbl_progress_detail.configure(text=str(payload.get("detail") or ""))
            self._set_progress_bar(mode, ratio)
            if mode == "indeterminate":
                self._set_status_badge(self._t("badge_working"), "accent")
            else:
                self._set_status_badge(f"{int(round(ratio * 100))}%", "accent")

        elif event_type == "inspect_done":
            self._is_idle_status = False
            self._set_busy(False)
            self._set_progress_bar("determinate", 0.0)
            inspection: MediaInspection = payload["inspection"]
            self._show_preview(inspection, payload.get("thumb_bytes"))
            self._set_status_badge(self._t("badge_ready"), "success")
            if inspection.is_playlist:
                if inspection.media_type == "channel":
                    kind = self._t("kind_channel")
                elif inspection.media_type == "carousel":
                    kind = self._t("kind_carousel")
                else:
                    kind = self._t("kind_playlist")
                self.lbl_progress_title.configure(
                    text=self._t("msg_kind_loaded", kind=kind, count=len(inspection.items))
                )
                self.lbl_progress_detail.configure(text=self._t("msg_pick_above"))
                self._append_log(
                    self._t(
                        "log_inspected_list",
                        kind=kind,
                        title=inspection.title,
                        count=len(inspection.items),
                    ),
                    level="success",
                )
            else:
                self.lbl_progress_title.configure(text=self._t("status_ready"))
                self.lbl_progress_detail.configure(text=inspection.title)
                self._append_log(
                    self._t(
                        "log_inspected_single", kind=inspection.media_type, title=inspection.title
                    ),
                    level="success",
                )

        elif event_type == "inspect_error":
            self._is_idle_status = False
            self._set_busy(False)
            self._set_progress_bar("determinate", 0.0)
            self._set_status_badge(self._t("badge_error"), "danger")
            err = str(payload.get("error") or "Unknown error")
            self.lbl_progress_title.configure(text=self._t("msg_inspect_failed"))
            self.lbl_progress_detail.configure(text=err)
            self._append_log(self._t("log_inspect_err", err=err), level="error")
            messagebox.showerror(self._t("dlg_inspect_err_title"), err)

        elif event_type == "download_done":
            self._is_idle_status = False
            summary: DownloadSummary = payload["summary"]
            self._stat_completed += summary.completed
            self._stat_skipped += summary.skipped
            self._stat_errors += summary.errors
            self._refresh_activity_stats()
            self._refresh_archive_label()
            self._refresh_activity_badge()

            if summary.paused and summary.session is not None:
                self._paused_session = summary.session
                self._set_busy(False)
                ratio = summary.session.last_ratio
                self._set_progress_bar("determinate", ratio)
                self._set_status_badge(self._t("badge_paused"), "warning")
                item_label = summary.session.last_title or "Download"
                if summary.session.last_badge:
                    item_label = f"{summary.session.last_badge} • {item_label}"
                self.lbl_progress_title.configure(
                    text=self._t("msg_paused_title", item=item_label)
                )
                self.lbl_progress_detail.configure(
                    text=self._t(
                        "msg_paused_detail",
                        pct=ratio * 100,
                        count=len(summary.session.completed_ids),
                    )
                )
            elif summary.interrupted and summary.session is not None:
                self._paused_session = summary.session
                self._set_busy(False)
                ratio = summary.session.last_ratio
                self._set_progress_bar("determinate", ratio)
                self._set_status_badge(self._t("badge_interrupted"), "warning")
                self.lbl_progress_title.configure(text=self._t("msg_interrupted_title"))
                self.lbl_progress_detail.configure(
                    text=self._t(
                        "msg_interrupted_detail",
                        pct=ratio * 100,
                        count=len(summary.session.completed_ids),
                    )
                )
            elif summary.cancelled:
                self._paused_session = None
                self._set_busy(False)
                self._set_progress_bar("determinate", 0.0)
                self._set_status_badge(self._t("badge_cancelled"), "danger")
                self.lbl_progress_title.configure(text=self._t("msg_cancelled_title"))
                self.lbl_progress_detail.configure(
                    text=self._t("msg_cancelled_detail", count=summary.completed)
                )
            else:
                self._paused_session = None
                self._set_busy(False)
                self._set_progress_bar(
                    "determinate", 1.0 if (summary.completed > 0 or summary.skipped > 0) else 0.0
                )
                parts = []
                if summary.completed:
                    parts.append(self._t("msg_sum_downloaded", count=summary.completed))
                if summary.skipped:
                    parts.append(self._t("msg_sum_skipped", count=summary.skipped))
                if summary.errors:
                    parts.append(self._t("msg_sum_errors", count=summary.errors))
                summary_text = ", ".join(parts) if parts else self._t("msg_sum_none")

                if summary.errors and not summary.completed:
                    self._set_status_badge(self._t("badge_error"), "danger")
                    self.lbl_progress_title.configure(text=self._t("msg_finished_errors"))
                    log_lvl = "error"
                else:
                    self._set_status_badge(self._t("badge_done"), "success")
                    self.lbl_progress_title.configure(text=self._t("msg_download_complete"))
                    log_lvl = "success"
                self.lbl_progress_detail.configure(text=self._t("msg_summary", summary=summary_text))
                self._append_log(self._t("log_session_finished", summary=summary_text), level=log_lvl)

        elif event_type == "update_done":
            self._is_idle_status = False
            self._set_busy(False)
            ok = bool(payload.get("ok"))
            msg = str(payload.get("message") or "")
            self._set_progress_bar("determinate", 1.0 if ok else 0.0)
            self._set_status_badge(
                self._t("badge_updated" if ok else "badge_error"),
                "success" if ok else "danger",
            )
            self.lbl_progress_title.configure(
                text=self._t("msg_update_complete" if ok else "msg_update_failed")
            )
            self.lbl_progress_detail.configure(text=msg)
            self._append_log(msg, level="success" if ok else "error")
            if ok:
                messagebox.showinfo(self._t("dlg_update_ok_title"), msg)
            else:
                messagebox.showerror(self._t("dlg_update_err_title"), msg)

    def _on_close(self) -> None:
        if self._busy and self._active_task == "download":
            choice = messagebox.askyesnocancel(
                self._t("dlg_close_dl_title"),
                self._t("dlg_close_dl_body"),
            )
            if choice is None:
                return
            if choice is True:
                self._pause_event.set()
                if self._worker_thread and self._worker_thread.is_alive():
                    self._worker_thread.join(timeout=2.5)
                saved = load_session()
                if saved and saved.status != "paused":
                    saved.status = "paused"
                    save_session(saved)
            else:
                self._cancel_event.set()
                if self._worker_thread and self._worker_thread.is_alive():
                    self._worker_thread.join(timeout=2.0)
                clear_session(cleanup_parts=True)
        elif self._busy:
            confirm = messagebox.askyesno(
                self._t("dlg_close_op_title"),
                self._t("dlg_close_op_body"),
            )
            if not confirm:
                return
            self._cancel_event.set()

        self._persist_settings()
        self.destroy()


def _run_self_test(out_path: Optional[str]) -> int:
    """Headless smoke check used to verify packaged builds."""
    import traceback

    try:
        import PIL  # noqa: F401
        import static_ffmpeg  # noqa: F401
        import yt_dlp  # noqa: F401

        app = TubeFlowApp()
        app.withdraw()
        app.update_idletasks()
        ico_exists = (RESOURCE_DIR / "assets" / "icon.ico").is_file()
        png_exists = (RESOURCE_DIR / "assets" / "icon.png").is_file()
        flags_ok = all(code in app._flag_images for code, _, _ in LANGUAGES)
        ver = get_yt_dlp_version()
        app.destroy()

        report = "\n".join(
            [
                "SELF_TEST_PASSED",
                f"frozen={IS_FROZEN}",
                f"version={ver}",
                f"icon_exists={ico_exists and png_exists}",
                f"flags_ok={flags_ok}",
                f"data_dir={DATA_DIR}",
                f"resource_dir={RESOURCE_DIR}",
                "",
            ]
        )
        if out_path:
            Path(out_path).write_text(report, encoding="utf-8")
        else:
            print(report, end="")
        return 0
    except BaseException:
        err = traceback.format_exc()
        if out_path:
            try:
                Path(out_path).write_text(f"SELF_TEST_FAILED\n{err}\n", encoding="utf-8")
            except Exception:
                pass
        else:
            print(err, file=sys.stderr)
        return 1


def main() -> None:
    if "--self-test" in sys.argv:
        out_path: Optional[str] = None
        if "--self-test-out" in sys.argv:
            idx = sys.argv.index("--self-test-out")
            if idx + 1 < len(sys.argv):
                out_path = sys.argv[idx + 1]
        raise SystemExit(_run_self_test(out_path))

    app = TubeFlowApp()
    app.mainloop()


if __name__ == "__main__":
    main()

"""TubeFlow — Modern dual-theme YouTube video, Shorts, playlist, channel & audio downloader."""

from __future__ import annotations

import io
import json
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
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
    APP_DIR,
    ARCHIVE_PATH,
    DATA_DIR,
    DEFAULT_OUTPUT_DIR,
    IS_FROZEN,
    RESOURCE_DIR,
    DownloadConfig,
    DownloadSummary,
    MediaInspection,
    SessionState,
    clear_session,
    detect_ffmpeg_dir,
    detect_js_runtimes,
    fetch_thumbnail_bytes,
    format_duration,
    format_playlist_items_spec,
    get_yt_dlp_version,
    inspect_url,
    load_session,
    normalize_urls,
    run_download,
    save_session,
    update_yt_dlp,
)


CONFIG_PATH = DATA_DIR / "config.json"
MAX_PREVIEW_ITEMS = 150


def _ensure_stdio_streams() -> None:
    """Redirect None stdout/stderr to os.devnull for windowed PyInstaller builds."""
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")

# Dual-theme palette: (Light Mode — Soft Lavender-White, Dark Mode — Obsidian Violet)
THEME: dict[str, tuple[str, str]] = {
    "app_bg": ("#F3F2FA", "#0D0D13"),
    "card_bg": ("#FFFFFF", "#16161F"),
    "subtle_bg": ("#ECEAF7", "#1E1E2B"),
    "hover_bg": ("#E1DDF4", "#28283A"),
    "border": ("#E2DFF2", "#262636"),
    "accent": ("#7C3AED", "#7C3AED"),
    "accent_hover": ("#6D28D9", "#8B5CF6"),
    "accent_soft": ("#EDE9FE", "#261C45"),
    "accent_soft_hover": ("#DDD6FE", "#32245B"),
    "accent_text": ("#6D28D9", "#C4B5FD"),
    "text_primary": ("#1B1733", "#F4F4FA"),
    "text_secondary": ("#6B6785", "#9493AD"),
    "text_muted": ("#9490AB", "#64637C"),
    "text_disabled": ("#B4B0C8", "#4D4C64"),
    "success": ("#10B981", "#10B981"),
    "success_soft": ("#D1FAE5", "#0E2E25"),
    "success_text": ("#047857", "#6EE7B7"),
    "warning": ("#D97706", "#F59E0B"),
    "warning_hover": ("#B45309", "#D97706"),
    "warning_soft": ("#FEF3C7", "#2C210E"),
    "warning_text": ("#92400E", "#FCD34D"),
    "danger": ("#EF4444", "#EF4444"),
    "danger_hover": ("#DC2626", "#DC2626"),
    "danger_soft": ("#FEE2E2", "#35161B"),
    "danger_text": ("#B91C1C", "#FCA5A5"),
}

MODE_LABELS = {
    "MP4": "video_mp4",
    "MP3": "audio_mp3",
    "M4A": "audio_m4a",
    "WAV": "audio_wav",
}
MODE_TO_LABEL = {v: k for k, v in MODE_LABELS.items()}

VIDEO_QUALITY_LABELS = {
    "Best": "best",
    "4K": "2160",
    "1080p": "1080",
    "720p": "720",
    "480p": "480",
}
VIDEO_QUALITY_TO_LABEL = {v: k for k, v in VIDEO_QUALITY_LABELS.items()}

AUDIO_QUALITY_LABELS = {
    "320k": "320",
    "192k": "192",
    "128k": "128",
}
AUDIO_QUALITY_TO_LABEL = {v: k for k, v in AUDIO_QUALITY_LABELS.items()}

SUB_LANG_LABELS = {
    "EN": "en",
    "EN+PT": "en_pt",
    "PT": "pt",
    "ES": "es",
    "All": "all",
}
SUB_LANG_TO_LABEL = {v: k for k, v in SUB_LANG_LABELS.items()}

MEDIA_BADGE_STYLE: dict[str, tuple[str, tuple[str, str], tuple[str, str]]] = {
    "video": ("VIDEO", THEME["accent_soft"], THEME["accent_text"]),
    "short": ("SHORT", THEME["danger_soft"], THEME["danger_text"]),
    "live": ("LIVE", THEME["danger_soft"], THEME["danger_text"]),
    "playlist": ("PLAYLIST", THEME["success_soft"], THEME["success_text"]),
    "channel": ("CHANNEL", THEME["warning_soft"], THEME["warning_text"]),
}


def load_settings() -> dict[str, Any]:
    defaults: dict[str, Any] = {
        "output_dir": str(DEFAULT_OUTPUT_DIR),
        "mode": "video_mp4",
        "video_quality": "1080",
        "audio_quality": "192",
        "organize_playlist_folder": True,
        "skip_downloaded": True,
        "download_subtitles": False,
        "subtitle_lang": "en",
        "ignore_playlist": False,
        "appearance": "Dark",
    }
    if CONFIG_PATH.is_file():
        try:
            saved = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                defaults.update(saved)
        except Exception:
            pass
    if defaults.get("mode") not in MODE_TO_LABEL:
        defaults["mode"] = "video_mp4"
    if defaults.get("video_quality") not in VIDEO_QUALITY_TO_LABEL:
        defaults["video_quality"] = "1080"
    if defaults.get("audio_quality") not in AUDIO_QUALITY_TO_LABEL:
        defaults["audio_quality"] = "192"
    if defaults.get("subtitle_lang") not in SUB_LANG_TO_LABEL:
        defaults["subtitle_lang"] = "en"
    if defaults.get("appearance") not in ("Dark", "Light"):
        defaults["appearance"] = "Dark"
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


def _make_rounded_thumbnail(img_bytes: bytes, size: tuple[int, int] = (136, 76), radius: int = 10) -> Image.Image:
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


class PillSegmentedButton(ctk.CTkSegmentedButton):
    """CTkSegmentedButton subclass that keeps crisp white text on the selected violet pill."""

    def __init__(self, *args: Any, selected_text_color: str | tuple[str, str] = "#FFFFFF", **kwargs: Any) -> None:
        self._selected_text_color = selected_text_color
        super().__init__(*args, **kwargs)
        self._refresh_button_text_colors()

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

    def configure(self, **kwargs: Any) -> Any:
        result = super().configure(**kwargs)
        self._refresh_button_text_colors()
        return result


class TubeFlowApp(ctk.CTk):
    def __init__(self) -> None:
        self.settings = load_settings()
        ctk.set_appearance_mode(self.settings.get("appearance", "Dark"))
        ctk.set_default_color_theme("blue")

        super().__init__()
        self.title("TubeFlow — YouTube Downloader")
        self.configure(fg_color=THEME["app_bg"])
        self._icon_photo: Optional[tk.PhotoImage] = None
        self._apply_window_icon()

        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        win_w = min(920, max(800, screen_w - 80))
        win_h = min(740, max(640, screen_h - 80))
        pos_x = max(0, (screen_w - win_w) // 2)
        pos_y = max(0, (screen_h - win_h) // 2 - 12)
        self.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
        self.minsize(780, 620)

        self._font_family = "Segoe UI"
        self._mono_family = "Consolas"

        self._events: queue.Queue[tuple[str, dict[str, Any]]] = queue.Queue()
        self._cancel_event = threading.Event()
        self._pause_event = threading.Event()
        self._worker_thread: Optional[threading.Thread] = None
        self._active_task: str = ""  # "" | "download" | "inspect" | "update"
        self._busy = False
        self._progress_indeterminate = False

        self._paused_session: Optional[SessionState] = None
        self._startup_session: Optional[SessionState] = None

        self._inspection: Optional[MediaInspection] = None
        self._inspected_url: str = ""
        self._playlist_vars: list[tuple[int, tk.BooleanVar]] = []
        self._preview_capped = False
        self._thumb_ctk_image: Optional[ctk.CTkImage] = None

        self._output_dir_var = tk.StringVar(value=self.settings["output_dir"])
        self._organize_var = tk.BooleanVar(value=bool(self.settings["organize_playlist_folder"]))
        self._skip_var = tk.BooleanVar(value=bool(self.settings["skip_downloaded"]))
        self._subs_var = tk.BooleanVar(value=bool(self.settings["download_subtitles"]))
        self._ignore_playlist_var = tk.BooleanVar(value=bool(self.settings["ignore_playlist"]))
        self._sub_lang_label_var = tk.StringVar(
            value=SUB_LANG_TO_LABEL.get(str(self.settings.get("subtitle_lang", "en")), "EN")
        )

        self._current_mode = str(self.settings.get("mode", "video_mp4"))
        self._video_quality_value = str(self.settings.get("video_quality", "1080"))
        self._audio_quality_value = str(self.settings.get("audio_quality", "192"))
        self._current_sub_lang = str(self.settings.get("subtitle_lang", "en"))
        self._current_view = "Download"

        self._build_ui()
        self._sync_quality_controls()
        self._sync_subtitle_controls()
        self._sync_action_buttons()
        self._refresh_archive_label()
        self._on_nav_change("Download")
        self._check_saved_session()
        self._check_environment_async()

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.bind("<Control-Return>", lambda _e: self._on_primary_download_click())
        self.after(60, self._poll_events)

    # ------------------------------------------------------------------
    # Font helper
    # ------------------------------------------------------------------
    def _font(self, size: int = 12, weight: str = "normal", mono: bool = False) -> ctk.CTkFont:
        return ctk.CTkFont(
            family=self._mono_family if mono else self._font_family,
            size=size,
            weight=weight,
        )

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
    # UI Construction
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._build_header()

        self.view_download = ctk.CTkFrame(self, fg_color="transparent")
        self.view_settings = ctk.CTkFrame(self, fg_color="transparent")
        self.view_activity = ctk.CTkFrame(self, fg_color="transparent")

        self._build_download_view()
        self._build_settings_view()
        self._build_activity_view()
        self._build_footer()

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent", height=64)
        header.grid(row=0, column=0, sticky="ew", padx=20, pady=(14, 6))
        header.grid_columnconfigure(0, weight=1)
        header.grid_columnconfigure(1, weight=0)
        header.grid_columnconfigure(2, weight=1)

        # Left: Brand mark
        brand = ctk.CTkFrame(header, fg_color="transparent")
        brand.grid(row=0, column=0, sticky="w")

        icon_badge = ctk.CTkLabel(
            brand,
            text="▶",
            width=34,
            height=34,
            corner_radius=10,
            fg_color=THEME["accent"],
            text_color="#FFFFFF",
            font=self._font(14, "bold"),
        )
        icon_badge.grid(row=0, column=0, padx=(0, 10))

        ctk.CTkLabel(
            brand,
            text="TubeFlow",
            font=self._font(19, "bold"),
            text_color=THEME["text_primary"],
        ).grid(row=0, column=1)

        ctk.CTkLabel(
            brand,
            text="YouTube",
            corner_radius=10,
            fg_color=THEME["accent_soft"],
            text_color=THEME["accent_text"],
            font=self._font(11, "bold"),
            padx=9,
            pady=2,
        ).grid(row=0, column=2, padx=(8, 0))

        # Center: Floating pill navigation
        nav_shell = ctk.CTkFrame(
            header,
            corner_radius=20,
            fg_color=THEME["card_bg"],
            border_width=1,
            border_color=THEME["border"],
        )
        nav_shell.grid(row=0, column=1)

        self.nav_selector = PillSegmentedButton(
            nav_shell,
            values=["Download", "Settings", "Activity"],
            height=32,
            corner_radius=16,
            border_width=0,
            fg_color=THEME["card_bg"],
            selected_color=THEME["accent"],
            selected_hover_color=THEME["accent_hover"],
            unselected_color=THEME["card_bg"],
            unselected_hover_color=THEME["hover_bg"],
            text_color=THEME["text_secondary"],
            selected_text_color="#FFFFFF",
            font=self._font(12, "bold"),
            command=self._on_nav_change,
        )
        self.nav_selector.set("Download")
        self.nav_selector.grid(row=0, column=0, padx=4, pady=4)

        # Right: Theme toggle pill
        theme_shell = ctk.CTkFrame(
            header,
            corner_radius=18,
            fg_color=THEME["card_bg"],
            border_width=1,
            border_color=THEME["border"],
        )
        theme_shell.grid(row=0, column=2, sticky="e")

        self.header_theme_selector = PillSegmentedButton(
            theme_shell,
            values=["Dark", "Light"],
            width=108,
            height=28,
            corner_radius=14,
            border_width=0,
            fg_color=THEME["card_bg"],
            selected_color=THEME["accent"],
            selected_hover_color=THEME["accent_hover"],
            unselected_color=THEME["card_bg"],
            unselected_hover_color=THEME["hover_bg"],
            text_color=THEME["text_secondary"],
            selected_text_color="#FFFFFF",
            font=self._font(11, "bold"),
            command=self._on_theme_change,
        )
        self.header_theme_selector.set(self.settings.get("appearance", "Dark"))
        self.header_theme_selector.grid(row=0, column=0, padx=4, pady=4)

    def _build_download_view(self) -> None:
        v = self.view_download
        v.grid_columnconfigure(0, weight=1)
        v.grid_rowconfigure(5, weight=1)

        # Row 0: Recovery banner (hidden until needed)
        self.recovery_banner = ctk.CTkFrame(
            v,
            corner_radius=14,
            border_width=1,
            border_color=THEME["warning"],
            fg_color=THEME["warning_soft"],
        )
        self.recovery_banner.grid_columnconfigure(0, weight=1)

        # Row 1: URL Input card
        url_card = ctk.CTkFrame(
            v,
            corner_radius=18,
            border_width=1,
            border_color=THEME["border"],
            fg_color=THEME["card_bg"],
        )
        url_card.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        url_card.grid_columnconfigure(0, weight=1)

        url_top = ctk.CTkFrame(url_card, fg_color="transparent")
        url_top.grid(row=0, column=0, sticky="ew", padx=18, pady=(14, 6))
        url_top.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            url_top,
            text="YOUTUBE LINK",
            font=self._font(11, "bold"),
            text_color=THEME["text_muted"],
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            url_top,
            text="Paste",
            width=66,
            height=26,
            corner_radius=12,
            fg_color=THEME["subtle_bg"],
            hover_color=THEME["hover_bg"],
            text_color=THEME["text_primary"],
            font=self._font(11, "bold"),
            command=self._paste_clipboard,
        ).grid(row=0, column=1, padx=(0, 6))

        ctk.CTkButton(
            url_top,
            text="Clear",
            width=66,
            height=26,
            corner_radius=12,
            fg_color=THEME["subtle_bg"],
            hover_color=THEME["hover_bg"],
            text_color=THEME["text_secondary"],
            font=self._font(11, "bold"),
            command=self._clear_urls,
        ).grid(row=0, column=2)

        self.url_textbox = ctk.CTkTextbox(
            url_card,
            height=58,
            corner_radius=12,
            border_width=1,
            border_color=THEME["border"],
            fg_color=THEME["subtle_bg"],
            text_color=THEME["text_primary"],
            font=self._font(13),
        )
        self.url_textbox.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 10))
        self._bind_textbox_context_menu(self.url_textbox)

        url_bottom = ctk.CTkFrame(url_card, fg_color="transparent")
        url_bottom.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 14))
        url_bottom.grid_columnconfigure(1, weight=1)

        self.btn_inspect = ctk.CTkButton(
            url_bottom,
            text="Preview / Select Videos",
            height=30,
            corner_radius=14,
            fg_color=THEME["accent_soft"],
            hover_color=THEME["accent_soft_hover"],
            text_color=THEME["accent_text"],
            font=self._font(12, "bold"),
            command=self._start_inspect,
        )
        self.btn_inspect.grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            url_bottom,
            text="Supports videos, Shorts, playlists, channels & music (one URL per line)",
            font=self._font(11),
            text_color=THEME["text_muted"],
        ).grid(row=0, column=1, padx=12, sticky="w")

        self.sw_ignore_playlist = ctk.CTkSwitch(
            url_bottom,
            text="Single video only",
            variable=self._ignore_playlist_var,
            progress_color=THEME["accent"],
            fg_color=THEME["subtle_bg"],
            button_color=("#FFFFFF", "#E9E7FF"),
            button_hover_color=("#F3F2FA", "#FFFFFF"),
            text_color=THEME["text_secondary"],
            font=self._font(12),
            command=self._persist_settings,
        )
        self.sw_ignore_playlist.grid(row=0, column=2, sticky="e")

        # Row 2: Preview / Playlist Picker card (hidden until analyzed)
        self.preview_card = ctk.CTkFrame(
            v,
            corner_radius=18,
            border_width=1,
            border_color=THEME["border"],
            fg_color=THEME["card_bg"],
        )
        self.preview_card.grid_columnconfigure(0, weight=1)

        # Row 3: 2-column Bento options row
        bento = ctk.CTkFrame(v, fg_color="transparent")
        bento.grid(row=3, column=0, sticky="ew", pady=(0, 12))
        bento.grid_columnconfigure(0, weight=1, uniform="bento")
        bento.grid_columnconfigure(1, weight=1, uniform="bento")

        # Left Bento Card: Format & Quality
        fmt_card = ctk.CTkFrame(
            bento,
            corner_radius=18,
            border_width=1,
            border_color=THEME["border"],
            fg_color=THEME["card_bg"],
        )
        fmt_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        fmt_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            fmt_card,
            text="FORMAT",
            font=self._font(11, "bold"),
            text_color=THEME["text_muted"],
        ).grid(row=0, column=0, sticky="w", padx=18, pady=(14, 6))

        self.mode_selector = PillSegmentedButton(
            fmt_card,
            values=list(MODE_LABELS.keys()),
            height=34,
            corner_radius=12,
            border_width=2,
            fg_color=THEME["subtle_bg"],
            selected_color=THEME["accent"],
            selected_hover_color=THEME["accent_hover"],
            unselected_color=THEME["subtle_bg"],
            unselected_hover_color=THEME["hover_bg"],
            text_color=THEME["text_primary"],
            selected_text_color="#FFFFFF",
            font=self._font(12, "bold"),
            command=self._on_mode_change,
        )
        self.mode_selector.set(MODE_TO_LABEL.get(self._current_mode, "MP4"))
        self.mode_selector.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 12))

        self.lbl_quality = ctk.CTkLabel(
            fmt_card,
            text="RESOLUTION",
            font=self._font(11, "bold"),
            text_color=THEME["text_muted"],
        )
        self.lbl_quality.grid(row=2, column=0, sticky="w", padx=18, pady=(0, 6))

        self.quality_selector = PillSegmentedButton(
            fmt_card,
            values=list(VIDEO_QUALITY_LABELS.keys()),
            height=34,
            corner_radius=12,
            border_width=2,
            fg_color=THEME["subtle_bg"],
            selected_color=THEME["accent"],
            selected_hover_color=THEME["accent_hover"],
            unselected_color=THEME["subtle_bg"],
            unselected_hover_color=THEME["hover_bg"],
            text_color=THEME["text_primary"],
            selected_text_color="#FFFFFF",
            font=self._font(12, "bold"),
            command=self._on_quality_change,
        )
        self.quality_selector.grid(row=3, column=0, sticky="ew", padx=18, pady=(0, 16))

        # Right Bento Card: Destination & Quick Toggles
        dest_card = ctk.CTkFrame(
            bento,
            corner_radius=18,
            border_width=1,
            border_color=THEME["border"],
            fg_color=THEME["card_bg"],
        )
        dest_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        dest_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            dest_card,
            text="DESTINATION",
            font=self._font(11, "bold"),
            text_color=THEME["text_muted"],
        ).grid(row=0, column=0, sticky="w", padx=18, pady=(14, 6))

        folder_row = ctk.CTkFrame(dest_card, fg_color="transparent")
        folder_row.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 14))
        folder_row.grid_columnconfigure(0, weight=1)

        self.folder_entry = ctk.CTkEntry(
            folder_row,
            textvariable=self._output_dir_var,
            height=34,
            corner_radius=10,
            border_width=1,
            border_color=THEME["border"],
            fg_color=THEME["subtle_bg"],
            text_color=THEME["text_primary"],
            font=self._font(12),
            state="readonly",
        )
        self.folder_entry.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self.btn_choose_folder = ctk.CTkButton(
            folder_row,
            text="Browse",
            width=68,
            height=34,
            corner_radius=10,
            fg_color=THEME["subtle_bg"],
            hover_color=THEME["hover_bg"],
            text_color=THEME["text_primary"],
            font=self._font(11, "bold"),
            command=self._choose_folder,
        )
        self.btn_choose_folder.grid(row=0, column=1, padx=(0, 6))

        self.btn_open_folder = ctk.CTkButton(
            folder_row,
            text="Open",
            width=58,
            height=34,
            corner_radius=10,
            fg_color=THEME["accent_soft"],
            hover_color=THEME["accent_soft_hover"],
            text_color=THEME["accent_text"],
            font=self._font(11, "bold"),
            command=self._open_folder,
        )
        self.btn_open_folder.grid(row=0, column=2)

        toggles_row = ctk.CTkFrame(dest_card, fg_color="transparent")
        toggles_row.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 16))
        toggles_row.grid_columnconfigure(0, weight=1)

        self.sw_organize = ctk.CTkSwitch(
            toggles_row,
            text="Playlist subfolder",
            variable=self._organize_var,
            progress_color=THEME["accent"],
            fg_color=THEME["subtle_bg"],
            button_color=("#FFFFFF", "#E9E7FF"),
            button_hover_color=("#F3F2FA", "#FFFFFF"),
            text_color=THEME["text_primary"],
            font=self._font(12),
            command=self._persist_settings,
        )
        self.sw_organize.grid(row=0, column=0, sticky="w", pady=(0, 10))

        sub_row = ctk.CTkFrame(toggles_row, fg_color="transparent")
        sub_row.grid(row=1, column=0, sticky="ew")
        sub_row.grid_columnconfigure(0, weight=1)

        self.sw_subs = ctk.CTkSwitch(
            sub_row,
            text="Subtitles (.srt)",
            variable=self._subs_var,
            progress_color=THEME["accent"],
            fg_color=THEME["subtle_bg"],
            button_color=("#FFFFFF", "#E9E7FF"),
            button_hover_color=("#F3F2FA", "#FFFFFF"),
            text_color=THEME["text_primary"],
            font=self._font(12),
            command=self._on_subs_toggle,
        )
        self.sw_subs.grid(row=0, column=0, sticky="w")

        self.sub_lang_menu = ctk.CTkOptionMenu(
            sub_row,
            values=list(SUB_LANG_LABELS.keys()),
            variable=self._sub_lang_label_var,
            width=86,
            height=28,
            corner_radius=10,
            fg_color=THEME["subtle_bg"],
            button_color=THEME["accent_soft"],
            button_hover_color=THEME["accent_soft_hover"],
            text_color=THEME["text_primary"],
            dropdown_fg_color=THEME["card_bg"],
            dropdown_hover_color=THEME["hover_bg"],
            dropdown_text_color=THEME["text_primary"],
            font=self._font(11, "bold"),
            dropdown_font=self._font(11),
            command=self._on_sub_lang_change,
        )
        self.sub_lang_menu.grid(row=0, column=1, sticky="e")

        # Row 4: Action & Progress card
        action_card = ctk.CTkFrame(
            v,
            corner_radius=18,
            border_width=1,
            border_color=THEME["border"],
            fg_color=THEME["card_bg"],
        )
        action_card.grid(row=4, column=0, sticky="ew")
        action_card.grid_columnconfigure(0, weight=1)

        status_top = ctk.CTkFrame(action_card, fg_color="transparent")
        status_top.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 8))
        status_top.grid_columnconfigure(0, weight=1)

        self.lbl_progress_title = ctk.CTkLabel(
            status_top,
            text="Ready to download",
            font=self._font(14, "bold"),
            text_color=THEME["text_primary"],
            anchor="w",
        )
        self.lbl_progress_title.grid(row=0, column=0, sticky="ew", padx=(0, 10))

        self.lbl_progress_pct = ctk.CTkLabel(
            status_top,
            text="Idle",
            corner_radius=10,
            fg_color=THEME["accent_soft"],
            text_color=THEME["accent_text"],
            font=self._font(11, "bold"),
            padx=12,
            pady=3,
        )
        self.lbl_progress_pct.grid(row=0, column=1, sticky="e")

        self.progress_bar = ctk.CTkProgressBar(
            action_card,
            height=8,
            corner_radius=4,
            fg_color=THEME["subtle_bg"],
            progress_color=THEME["accent"],
        )
        self.progress_bar.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 8))
        self.progress_bar.set(0.0)

        self.lbl_progress_detail = ctk.CTkLabel(
            action_card,
            text="Paste any YouTube URL above and click Download Now.",
            font=self._font(12),
            text_color=THEME["text_secondary"],
            anchor="w",
        )
        self.lbl_progress_detail.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 16))

        btn_row = ctk.CTkFrame(action_card, fg_color="transparent")
        btn_row.grid(row=3, column=0, sticky="ew", padx=18, pady=(0, 18))
        btn_row.grid_columnconfigure(0, weight=1)

        self.btn_download = ctk.CTkButton(
            btn_row,
            text="Download Now",
            height=42,
            corner_radius=21,
            fg_color=THEME["accent"],
            hover_color=THEME["accent_hover"],
            text_color="#FFFFFF",
            font=self._font(14, "bold"),
            command=self._on_primary_download_click,
        )
        self.btn_download.grid(row=0, column=0, sticky="ew", padx=(0, 10))

        self.btn_pause = ctk.CTkButton(
            btn_row,
            text="Pause",
            width=108,
            height=42,
            corner_radius=21,
            fg_color=THEME["warning_soft"],
            hover_color=THEME["warning"],
            text_color=THEME["warning_text"],
            text_color_disabled=THEME["text_disabled"],
            font=self._font(13, "bold"),
            state="disabled",
            command=self._pause_download,
        )
        self.btn_pause.grid(row=0, column=1, padx=(0, 10))

        self.btn_cancel = ctk.CTkButton(
            btn_row,
            text="Cancel",
            width=108,
            height=42,
            corner_radius=21,
            fg_color=THEME["danger_soft"],
            hover_color=THEME["danger"],
            text_color=THEME["danger_text"],
            text_color_disabled=THEME["text_disabled"],
            font=self._font(13, "bold"),
            state="disabled",
            command=self._cancel_operation,
        )
        self.btn_cancel.grid(row=0, column=2)

    def _build_settings_view(self) -> None:
        v = self.view_settings
        v.grid_columnconfigure(0, weight=1)

        # Card 1: Download Preferences
        pref_card = ctk.CTkFrame(
            v,
            corner_radius=18,
            border_width=1,
            border_color=THEME["border"],
            fg_color=THEME["card_bg"],
        )
        pref_card.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        pref_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            pref_card,
            text="DOWNLOAD PREFERENCES",
            font=self._font(11, "bold"),
            text_color=THEME["text_muted"],
        ).grid(row=0, column=0, sticky="w", padx=20, pady=(16, 12))

        # Row: Skip already downloaded
        skip_row = ctk.CTkFrame(pref_card, fg_color="transparent")
        skip_row.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 12))
        skip_row.grid_columnconfigure(0, weight=1)

        self.sw_skip = ctk.CTkSwitch(
            skip_row,
            text="Skip already downloaded videos (History)",
            variable=self._skip_var,
            progress_color=THEME["accent"],
            fg_color=THEME["subtle_bg"],
            button_color=("#FFFFFF", "#E9E7FF"),
            button_hover_color=("#F3F2FA", "#FFFFFF"),
            text_color=THEME["text_primary"],
            font=self._font(13),
            command=self._persist_settings,
        )
        self.sw_skip.grid(row=0, column=0, sticky="w")

        self.lbl_archive_count = ctk.CTkLabel(
            skip_row,
            text="0 saved in history",
            font=self._font(11),
            text_color=THEME["text_secondary"],
        )
        self.lbl_archive_count.grid(row=0, column=1, padx=(0, 10))

        self.btn_clear_archive = ctk.CTkButton(
            skip_row,
            text="Clear History",
            width=108,
            height=30,
            corner_radius=12,
            fg_color=THEME["danger_soft"],
            hover_color=THEME["danger"],
            text_color=THEME["danger_text"],
            font=self._font(11, "bold"),
            command=self._clear_archive,
        )
        self.btn_clear_archive.grid(row=0, column=2, sticky="e")

        # Row: Organize playlists
        org_row = ctk.CTkFrame(pref_card, fg_color="transparent")
        org_row.grid(row=2, column=0, sticky="ew", padx=20, pady=(0, 12))

        self.sw_organize_settings = ctk.CTkSwitch(
            org_row,
            text="Organize playlists into subfolders automatically",
            variable=self._organize_var,
            progress_color=THEME["accent"],
            fg_color=THEME["subtle_bg"],
            button_color=("#FFFFFF", "#E9E7FF"),
            button_hover_color=("#F3F2FA", "#FFFFFF"),
            text_color=THEME["text_primary"],
            font=self._font(13),
            command=self._persist_settings,
        )
        self.sw_organize_settings.grid(row=0, column=0, sticky="w")

        # Row: Subtitles & Language
        sub_row = ctk.CTkFrame(pref_card, fg_color="transparent")
        sub_row.grid(row=3, column=0, sticky="ew", padx=20, pady=(0, 14))
        sub_row.grid_columnconfigure(0, weight=1)

        self.sw_subs_settings = ctk.CTkSwitch(
            sub_row,
            text="Download subtitles (.srt) when available",
            variable=self._subs_var,
            progress_color=THEME["accent"],
            fg_color=THEME["subtle_bg"],
            button_color=("#FFFFFF", "#E9E7FF"),
            button_hover_color=("#F3F2FA", "#FFFFFF"),
            text_color=THEME["text_primary"],
            font=self._font(13),
            command=self._on_subs_toggle,
        )
        self.sw_subs_settings.grid(row=0, column=0, sticky="w")

        self.sub_lang_menu_settings = ctk.CTkOptionMenu(
            sub_row,
            values=list(SUB_LANG_LABELS.keys()),
            variable=self._sub_lang_label_var,
            width=96,
            height=30,
            corner_radius=10,
            fg_color=THEME["subtle_bg"],
            button_color=THEME["accent_soft"],
            button_hover_color=THEME["accent_soft_hover"],
            text_color=THEME["text_primary"],
            dropdown_fg_color=THEME["card_bg"],
            dropdown_hover_color=THEME["hover_bg"],
            dropdown_text_color=THEME["text_primary"],
            font=self._font(12, "bold"),
            dropdown_font=self._font(12),
            command=self._on_sub_lang_change,
        )
        self.sub_lang_menu_settings.grid(row=0, column=1, sticky="e")

        # Row: Default output folder reset
        reset_row = ctk.CTkFrame(pref_card, fg_color="transparent")
        reset_row.grid(row=4, column=0, sticky="ew", padx=20, pady=(4, 18))
        reset_row.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            reset_row,
            text=f"Default folder: {DEFAULT_OUTPUT_DIR}",
            font=self._font(11),
            text_color=THEME["text_muted"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=(0, 10))

        self.btn_reset_folder = ctk.CTkButton(
            reset_row,
            text="Reset Output Folder to Default",
            height=30,
            corner_radius=12,
            fg_color=THEME["subtle_bg"],
            hover_color=THEME["hover_bg"],
            text_color=THEME["text_primary"],
            font=self._font(11, "bold"),
            command=self._reset_output_dir,
        )
        self.btn_reset_folder.grid(row=0, column=1, sticky="e")

        # Card 2: Engine & Updates
        engine_card = ctk.CTkFrame(
            v,
            corner_radius=18,
            border_width=1,
            border_color=THEME["border"],
            fg_color=THEME["card_bg"],
        )
        engine_card.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        engine_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            engine_card,
            text="ENGINE & UPDATES",
            font=self._font(11, "bold"),
            text_color=THEME["text_muted"],
        ).grid(row=0, column=0, sticky="w", padx=20, pady=(16, 12))

        yt_row = ctk.CTkFrame(engine_card, fg_color="transparent")
        yt_row.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 12))
        yt_row.grid_columnconfigure(0, weight=1)

        yt_ver_label = (
            f"yt-dlp engine  •  v{get_yt_dlp_version()} (update via GitHub Releases)"
            if IS_FROZEN
            else f"yt-dlp engine  •  v{get_yt_dlp_version()}"
        )
        self.lbl_ytdlp_ver = ctk.CTkLabel(
            yt_row,
            text=yt_ver_label,
            font=self._font(13, "bold"),
            text_color=THEME["text_primary"],
        )
        self.lbl_ytdlp_ver.grid(row=0, column=0, sticky="w")

        self.btn_update = ctk.CTkButton(
            yt_row,
            text="Standalone Build" if IS_FROZEN else "Update yt-dlp",
            width=136 if IS_FROZEN else 126,
            height=32,
            corner_radius=16,
            fg_color=THEME["subtle_bg"] if IS_FROZEN else THEME["accent"],
            hover_color=THEME["subtle_bg"] if IS_FROZEN else THEME["accent_hover"],
            text_color=THEME["text_secondary"] if IS_FROZEN else "#FFFFFF",
            text_color_disabled=THEME["text_muted"],
            state="disabled" if IS_FROZEN else "normal",
            font=self._font(12, "bold"),
            command=self._start_update_yt_dlp,
        )
        self.btn_update.grid(row=0, column=1, sticky="e")

        ff_row = ctk.CTkFrame(engine_card, fg_color="transparent")
        ff_row.grid(row=2, column=0, sticky="ew", padx=20, pady=(0, 10))
        ff_row.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            ff_row,
            text="FFmpeg (video merging & audio conversion)",
            font=self._font(13),
            text_color=THEME["text_secondary"],
        ).grid(row=0, column=0, sticky="w")

        self.lbl_ffmpeg_badge = ctk.CTkLabel(
            ff_row,
            text="Checking...",
            corner_radius=10,
            fg_color=THEME["subtle_bg"],
            text_color=THEME["text_secondary"],
            font=self._font(11, "bold"),
            padx=12,
            pady=3,
        )
        self.lbl_ffmpeg_badge.grid(row=0, column=1, sticky="e")

        js_row = ctk.CTkFrame(engine_card, fg_color="transparent")
        js_row.grid(row=3, column=0, sticky="ew", padx=20, pady=(0, 18))
        js_row.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            js_row,
            text="JavaScript Runtime (YouTube signature challenges)",
            font=self._font(13),
            text_color=THEME["text_secondary"],
        ).grid(row=0, column=0, sticky="w")

        self.lbl_js_badge = ctk.CTkLabel(
            js_row,
            text="Checking...",
            corner_radius=10,
            fg_color=THEME["subtle_bg"],
            text_color=THEME["text_secondary"],
            font=self._font(11, "bold"),
            padx=12,
            pady=3,
        )
        self.lbl_js_badge.grid(row=0, column=1, sticky="e")

        # Card 3: Appearance
        look_card = ctk.CTkFrame(
            v,
            corner_radius=18,
            border_width=1,
            border_color=THEME["border"],
            fg_color=THEME["card_bg"],
        )
        look_card.grid(row=2, column=0, sticky="ew")
        look_card.grid_columnconfigure(0, weight=1)

        look_row = ctk.CTkFrame(look_card, fg_color="transparent")
        look_row.grid(row=0, column=0, sticky="ew", padx=20, pady=18)
        look_row.grid_columnconfigure(0, weight=1)

        look_text = ctk.CTkFrame(look_row, fg_color="transparent")
        look_text.grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            look_text,
            text="APPEARANCE",
            font=self._font(11, "bold"),
            text_color=THEME["text_muted"],
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            look_text,
            text="Switch between Obsidian Dark and Soft Lavender-White Light mode.",
            font=self._font(12),
            text_color=THEME["text_secondary"],
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

        self.settings_theme_selector = PillSegmentedButton(
            look_row,
            values=["Dark", "Light"],
            width=140,
            height=34,
            corner_radius=14,
            border_width=2,
            fg_color=THEME["subtle_bg"],
            selected_color=THEME["accent"],
            selected_hover_color=THEME["accent_hover"],
            unselected_color=THEME["subtle_bg"],
            unselected_hover_color=THEME["hover_bg"],
            text_color=THEME["text_primary"],
            selected_text_color="#FFFFFF",
            font=self._font(12, "bold"),
            command=self._on_theme_change,
        )
        self.settings_theme_selector.set(self.settings.get("appearance", "Dark"))
        self.settings_theme_selector.grid(row=0, column=1, sticky="e")

    def _build_activity_view(self) -> None:
        v = self.view_activity
        v.grid_columnconfigure(0, weight=1)
        v.grid_rowconfigure(0, weight=1)

        log_card = ctk.CTkFrame(
            v,
            corner_radius=18,
            border_width=1,
            border_color=THEME["border"],
            fg_color=THEME["card_bg"],
        )
        log_card.grid(row=0, column=0, sticky="nsew")
        log_card.grid_columnconfigure(0, weight=1)
        log_card.grid_rowconfigure(1, weight=1)

        top = ctk.CTkFrame(log_card, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 10))
        top.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            top,
            text="Activity Log",
            font=self._font(15, "bold"),
            text_color=THEME["text_primary"],
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            top,
            text="Copy Log",
            width=84,
            height=28,
            corner_radius=12,
            fg_color=THEME["subtle_bg"],
            hover_color=THEME["hover_bg"],
            text_color=THEME["text_primary"],
            font=self._font(11, "bold"),
            command=self._copy_log,
        ).grid(row=0, column=1, padx=(0, 6))

        ctk.CTkButton(
            top,
            text="Clear Log",
            width=84,
            height=28,
            corner_radius=12,
            fg_color=THEME["subtle_bg"],
            hover_color=THEME["hover_bg"],
            text_color=THEME["text_secondary"],
            font=self._font(11, "bold"),
            command=self._clear_log,
        ).grid(row=0, column=2)

        self.log_box = ctk.CTkTextbox(
            log_card,
            corner_radius=12,
            border_width=1,
            border_color=THEME["border"],
            fg_color=THEME["subtle_bg"],
            text_color=THEME["text_primary"],
            font=self._font(12, mono=True),
            state="disabled",
        )
        self.log_box.grid(row=1, column=0, sticky="nsew", padx=18, pady=(0, 18))

    def _build_footer(self) -> None:
        footer = ctk.CTkFrame(self, fg_color="transparent", height=28)
        footer.grid(row=2, column=0, sticky="ew", padx=22, pady=(2, 10))
        footer.grid_columnconfigure(0, weight=1)

        self.lbl_env_status = ctk.CTkLabel(
            footer,
            text=f"Checking FFmpeg & JS runtime...  •  yt-dlp v{get_yt_dlp_version()}",
            font=self._font(11),
            text_color=THEME["text_muted"],
            anchor="w",
        )
        self.lbl_env_status.grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            footer,
            text="Shortcut: Ctrl+Enter to download",
            font=self._font(11),
            text_color=THEME["text_muted"],
            anchor="e",
        ).grid(row=0, column=1, sticky="e")

    def _bind_textbox_context_menu(self, widget: ctk.CTkTextbox) -> None:
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label="Paste", command=self._paste_clipboard)
        menu.add_command(label="Copy", command=lambda: widget.event_generate("<<Copy>>"))
        menu.add_command(
            label="Select All",
            command=lambda: (widget.tag_add("sel", "1.0", "end"), widget.focus_set()),
        )
        menu.add_separator()
        menu.add_command(label="Clear", command=self._clear_urls)

        def show_menu(event: tk.Event) -> None:
            try:
                menu.tk_popup(event.x_root, event.y_root)
            finally:
                menu.grab_release()

        widget.bind("<Button-3>", show_menu)

    # ------------------------------------------------------------------
    # Navigation, Theme & Control Callbacks
    # ------------------------------------------------------------------
    def _on_nav_change(self, tab_name: str) -> None:
        self._current_view = tab_name
        if self.nav_selector.get() != tab_name:
            self.nav_selector.set(tab_name)

        for frame in (self.view_download, self.view_settings, self.view_activity):
            frame.grid_forget()

        target_map = {
            "Download": self.view_download,
            "Settings": self.view_settings,
            "Activity": self.view_activity,
        }
        target = target_map.get(tab_name, self.view_download)
        target.grid(row=1, column=0, sticky="nsew", padx=20, pady=(6, 6))

        if tab_name == "Settings":
            self._refresh_archive_label()

    def _on_theme_change(self, label: str) -> None:
        mode = "Light" if label == "Light" else "Dark"
        ctk.set_appearance_mode(mode)
        self.settings["appearance"] = mode
        if self.header_theme_selector.get() != mode:
            self.header_theme_selector.set(mode)
        if self.settings_theme_selector.get() != mode:
            self.settings_theme_selector.set(mode)
        self._persist_settings()

    def _on_mode_change(self, label: str) -> None:
        self._current_mode = MODE_LABELS.get(label, "video_mp4")
        self._sync_quality_controls()
        self._sync_subtitle_controls()
        self._persist_settings()

    def _on_quality_change(self, label: str) -> None:
        if self._current_mode == "video_mp4":
            self._video_quality_value = VIDEO_QUALITY_LABELS.get(label, "1080")
        elif self._current_mode in ("audio_mp3", "audio_m4a"):
            self._audio_quality_value = AUDIO_QUALITY_LABELS.get(label, "192")
        self._persist_settings()

    def _on_subs_toggle(self) -> None:
        self._sync_subtitle_controls()
        self._persist_settings()

    def _on_sub_lang_change(self, label: str) -> None:
        self._current_sub_lang = SUB_LANG_LABELS.get(label, "en")
        self._persist_settings()

    def _sync_quality_controls(self) -> None:
        if self._current_mode == "video_mp4":
            self.lbl_quality.configure(text="RESOLUTION")
            self.quality_selector.configure(values=list(VIDEO_QUALITY_LABELS.keys()))
            self.quality_selector.set(VIDEO_QUALITY_TO_LABEL.get(self._video_quality_value, "1080p"))
            self.quality_selector.configure(state="disabled" if self._busy else "normal")
        elif self._current_mode in ("audio_mp3", "audio_m4a"):
            self.lbl_quality.configure(text="BITRATE")
            self.quality_selector.configure(values=list(AUDIO_QUALITY_LABELS.keys()))
            self.quality_selector.set(AUDIO_QUALITY_TO_LABEL.get(self._audio_quality_value, "192k"))
            self.quality_selector.configure(state="disabled" if self._busy else "normal")
        else:
            self.lbl_quality.configure(text="FORMAT")
            self.quality_selector.configure(values=["Lossless"])
            self.quality_selector.set("Lossless")
            self.quality_selector.configure(state="disabled")

    def _sync_subtitle_controls(self) -> None:
        is_video = self._current_mode == "video_mp4"
        sw_state = "normal" if (is_video and not self._busy) else "disabled"
        menu_state = "normal" if (is_video and self._subs_var.get() and not self._busy) else "disabled"
        self.sw_subs.configure(state=sw_state)
        self.sw_subs_settings.configure(state=sw_state)
        self.sub_lang_menu.configure(state=menu_state)
        self.sub_lang_menu_settings.configure(state=menu_state)

    def _set_status_badge(self, text: str, tone: str = "accent") -> None:
        tones = {
            "accent": (THEME["accent_soft"], THEME["accent_text"]),
            "success": (THEME["success_soft"], THEME["success_text"]),
            "warning": (THEME["warning_soft"], THEME["warning_text"]),
            "danger": (THEME["danger_soft"], THEME["danger_text"]),
            "muted": (THEME["subtle_bg"], THEME["text_secondary"]),
        }
        bg, fg = tones.get(tone, tones["accent"])
        self.lbl_progress_pct.configure(text=text, fg_color=bg, text_color=fg)

    def _refresh_archive_label(self) -> None:
        count = _count_archive_entries()
        self.lbl_archive_count.configure(text=f"{count} saved in history")

    def _paste_clipboard(self) -> None:
        try:
            text = self.clipboard_get().strip()
        except tk.TclError:
            return
        if not text:
            return
        current = self.url_textbox.get("1.0", "end").strip()
        if not current:
            self.url_textbox.insert("1.0", text)
        else:
            self.url_textbox.insert("end", f"\n{text}")

    def _clear_urls(self) -> None:
        self.url_textbox.delete("1.0", "end")
        self._hide_preview()

    def _choose_folder(self) -> None:
        selected = filedialog.askdirectory(
            title="Choose the folder where downloads will be saved",
            initialdir=self._output_dir_var.get() or str(DEFAULT_OUTPUT_DIR),
        )
        if selected:
            self._output_dir_var.set(os.path.normpath(selected))
            self._persist_settings()

    def _reset_output_dir(self) -> None:
        self._output_dir_var.set(str(DEFAULT_OUTPUT_DIR))
        self._persist_settings()
        self._append_log(f"Output folder reset to default: {DEFAULT_OUTPUT_DIR}")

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
            messagebox.showerror("Open Folder Failed", f"Could not open folder:\n{exc}")

    def _clear_archive(self) -> None:
        count = _count_archive_entries()
        if count == 0:
            messagebox.showinfo("History Empty", "No videos have been recorded in download history yet.")
            return

        confirm = messagebox.askyesno(
            "Clear Download History",
            f"Your download history contains {count} video(s).\n\n"
            "Clearing history lets you re-download those videos (your saved files will NOT be deleted).\n\n"
            "Continue?",
        )
        if confirm:
            try:
                ARCHIVE_PATH.unlink(missing_ok=True)
                self._refresh_archive_label()
                self._append_log("Download history cleared.")
            except Exception as exc:
                messagebox.showerror("Error", f"Could not clear download history: {exc}")

    def _copy_log(self) -> None:
        content = self.log_box.get("1.0", "end").strip()
        if not content:
            return
        self.clipboard_clear()
        self.clipboard_append(content)
        self._append_log("Activity log copied to clipboard.")

    def _clear_log(self) -> None:
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")

    def _append_log(self, message: str) -> None:
        now = datetime.now().strftime("%H:%M:%S")
        self.log_box.configure(state="normal")
        self.log_box.insert("end", f"[{now}] {message}\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _set_busy(self, busy: bool, task: str = "") -> None:
        self._busy = busy
        self._active_task = task if busy else ""
        self._sync_action_buttons()
        self._sync_quality_controls()
        self._sync_subtitle_controls()

    def _sync_action_buttons(self) -> None:
        if self._busy:
            is_dl = self._active_task == "download"
            self.btn_download.configure(
                state="disabled",
                text="Downloading..." if is_dl else "Working...",
                fg_color=THEME["accent"],
                hover_color=THEME["accent_hover"],
            )
            self.btn_pause.configure(state="normal" if is_dl else "disabled")
            self.btn_cancel.configure(state="normal" if is_dl else "disabled")
            self.btn_inspect.configure(state="disabled")
            self.btn_update.configure(state="disabled")
            self.btn_choose_folder.configure(state="disabled")
            self.btn_reset_folder.configure(state="disabled")
            self.mode_selector.configure(state="disabled")
            return

        self.btn_inspect.configure(state="normal")
        self.btn_update.configure(state="disabled" if IS_FROZEN else "normal")
        self.btn_choose_folder.configure(state="normal")
        self.btn_reset_folder.configure(state="normal")
        self.mode_selector.configure(state="normal")
        self.btn_pause.configure(state="disabled")

        if self._paused_session is not None:
            self.btn_download.configure(
                state="normal",
                text="Resume Download",
                fg_color=THEME["accent"],
                hover_color=THEME["accent_hover"],
            )
            self.btn_cancel.configure(state="normal")
        else:
            self.btn_download.configure(
                state="normal",
                text="Download Now",
                fg_color=THEME["accent"],
                hover_color=THEME["accent_hover"],
            )
            self.btn_cancel.configure(state="disabled")

    # ------------------------------------------------------------------
    # Automatic Session Recovery
    # ------------------------------------------------------------------
    def _check_saved_session(self) -> None:
        saved = load_session()
        if not saved:
            return
        self._startup_session = saved
        self._show_recovery_banner(saved)

    def _show_recovery_banner(self, session: SessionState) -> None:
        for child in self.recovery_banner.winfo_children():
            child.destroy()

        if session.status == "paused":
            headline = "Paused download found — resume right where you left off"
        elif session.status == "interrupted":
            headline = "Download interrupted by connection drop — ready to resume"
        else:
            headline = "Interrupted download detected from a previous session"

        details: list[str] = []
        if session.last_badge or session.last_title:
            item_txt = (
                f"{session.last_badge} • {session.last_title}"
                if session.last_badge
                else session.last_title
            )
            if len(item_txt) > 70:
                item_txt = item_txt[:67] + "..."
            details.append(f"Last: {item_txt}")
        if session.completed_ids:
            details.append(f"{len(session.completed_ids)} completed")
        if session.config.playlist_items:
            details.append(f"Items: {session.config.playlist_items}")
        if session.updated_at:
            details.append(f"Saved {session.updated_at}")

        text_box = ctk.CTkFrame(self.recovery_banner, fg_color="transparent")
        text_box.grid(row=0, column=0, sticky="ew", padx=(16, 10), pady=10)
        text_box.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            text_box,
            text=headline,
            font=self._font(12, "bold"),
            text_color=THEME["warning_text"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        if details:
            ctk.CTkLabel(
                text_box,
                text=" • ".join(details),
                font=self._font(11),
                text_color=THEME["warning_text"],
                anchor="w",
            ).grid(row=1, column=0, sticky="w", pady=(2, 0))

        btns = ctk.CTkFrame(self.recovery_banner, fg_color="transparent")
        btns.grid(row=0, column=1, sticky="e", padx=(0, 14), pady=10)

        ctk.CTkButton(
            btns,
            text="Resume",
            width=84,
            height=30,
            corner_radius=14,
            fg_color=THEME["accent"],
            hover_color=THEME["accent_hover"],
            text_color="#FFFFFF",
            font=self._font(12, "bold"),
            command=self._resume_startup_session,
        ).grid(row=0, column=0, padx=(0, 6))

        ctk.CTkButton(
            btns,
            text="Discard",
            width=80,
            height=30,
            corner_radius=14,
            fg_color=THEME["subtle_bg"],
            hover_color=THEME["hover_bg"],
            text_color=THEME["text_primary"],
            font=self._font(12),
            command=self._discard_startup_session,
        ).grid(row=0, column=1)

        self.recovery_banner.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        self._append_log("Previous download session detected. Click 'Resume' to continue.")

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
        self._append_log("Previous session discarded and temporary partial files removed.")

    def _apply_config_to_ui(self, config: DownloadConfig) -> None:
        self.url_textbox.delete("1.0", "end")
        self.url_textbox.insert("1.0", "\n".join(config.urls))
        self._output_dir_var.set(config.output_dir)
        self._current_mode = config.mode if config.mode in MODE_TO_LABEL else "video_mp4"
        self._video_quality_value = (
            config.video_quality if config.video_quality in VIDEO_QUALITY_TO_LABEL else "1080"
        )
        self._audio_quality_value = (
            config.audio_quality if config.audio_quality in AUDIO_QUALITY_TO_LABEL else "192"
        )
        self._current_sub_lang = (
            config.subtitle_lang if config.subtitle_lang in SUB_LANG_TO_LABEL else "en"
        )
        self.mode_selector.set(MODE_TO_LABEL.get(self._current_mode, "MP4"))
        self._sub_lang_label_var.set(SUB_LANG_TO_LABEL.get(self._current_sub_lang, "EN"))
        self._organize_var.set(bool(config.organize_playlist_folder))
        self._skip_var.set(bool(config.skip_downloaded))
        self._subs_var.set(bool(config.download_subtitles))
        self._ignore_playlist_var.set(bool(config.ignore_playlist))
        self._sync_quality_controls()
        self._sync_subtitle_controls()

    def _set_progress_bar(self, mode: str, ratio: float = 0.0) -> None:
        if mode == "indeterminate":
            if not self._progress_indeterminate:
                self.progress_bar.configure(mode="indeterminate")
                self.progress_bar.start()
                self._progress_indeterminate = True
        else:
            if self._progress_indeterminate:
                self.progress_bar.stop()
                self.progress_bar.configure(mode="determinate")
                self._progress_indeterminate = False
            self.progress_bar.set(min(max(ratio, 0.0), 1.0))

    def _persist_settings(self) -> None:
        self.settings.update(
            {
                "output_dir": self._output_dir_var.get(),
                "mode": self._current_mode,
                "video_quality": self._video_quality_value,
                "audio_quality": self._audio_quality_value,
                "organize_playlist_folder": bool(self._organize_var.get()),
                "skip_downloaded": bool(self._skip_var.get()),
                "download_subtitles": bool(self._subs_var.get()),
                "subtitle_lang": self._current_sub_lang,
                "ignore_playlist": bool(self._ignore_playlist_var.get()),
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
    # Link Preview / Playlist & Channel Picker
    # ------------------------------------------------------------------
    def _start_inspect(self) -> None:
        if self._busy:
            return
        urls = normalize_urls(self.url_textbox.get("1.0", "end"))
        if not urls:
            messagebox.showwarning("URL Required", "Paste a valid YouTube link before previewing.")
            return

        target_url = urls[0]
        ignore_pl = bool(self._ignore_playlist_var.get())
        self._set_busy(True, task="inspect")
        self._set_progress_bar("indeterminate")
        self._set_status_badge("Inspecting", "accent")
        self.lbl_progress_title.configure(text="Fetching link details...")
        self.lbl_progress_detail.configure(text=target_url)
        self._append_log(f"Inspecting: {target_url}")

        def worker() -> None:
            try:
                inspection = inspect_url(target_url, ignore_playlist=ignore_pl)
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

    def _show_preview(self, inspection: MediaInspection, thumb_bytes: Optional[bytes]) -> None:
        for child in self.preview_card.winfo_children():
            child.destroy()

        self._inspection = inspection
        self._inspected_url = inspection.url
        self._playlist_vars = []
        self._preview_capped = False
        self._thumb_ctk_image = None

        top_row = ctk.CTkFrame(self.preview_card, fg_color="transparent")
        top_row.grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 8))
        top_row.grid_columnconfigure(1, weight=1)

        if thumb_bytes:
            try:
                rounded = _make_rounded_thumbnail(thumb_bytes, size=(136, 76), radius=10)
                self._thumb_ctk_image = ctk.CTkImage(
                    light_image=rounded, dark_image=rounded, size=(136, 76)
                )
                ctk.CTkLabel(top_row, text="", image=self._thumb_ctk_image).grid(
                    row=0, column=0, rowspan=3, sticky="w", padx=(0, 14)
                )
            except Exception:
                pass

        info_box = ctk.CTkFrame(top_row, fg_color="transparent")
        info_box.grid(row=0, column=1, sticky="nsew")
        info_box.grid_columnconfigure(0, weight=1)

        badge_text, badge_bg, badge_fg = MEDIA_BADGE_STYLE.get(
            inspection.media_type, MEDIA_BADGE_STYLE["video"]
        )
        ctk.CTkLabel(
            info_box,
            text=badge_text,
            corner_radius=8,
            fg_color=badge_bg,
            text_color=badge_fg,
            font=self._font(10, "bold"),
            padx=8,
            pady=2,
        ).grid(row=0, column=0, sticky="w", pady=(0, 4))

        ctk.CTkLabel(
            info_box,
            text=inspection.title,
            font=self._font(13, "bold"),
            text_color=THEME["text_primary"],
            anchor="w",
            wraplength=520,
            justify="left",
        ).grid(row=1, column=0, sticky="w")

        meta_parts: list[str] = []
        if inspection.uploader:
            meta_parts.append(inspection.uploader)
        if inspection.is_playlist:
            meta_parts.append(f"{len(inspection.items)} video(s)")
        elif inspection.duration is not None:
            meta_parts.append(format_duration(inspection.duration))

        ctk.CTkLabel(
            info_box,
            text=" • ".join(meta_parts) if meta_parts else "",
            font=self._font(11),
            text_color=THEME["text_secondary"],
            anchor="w",
        ).grid(row=2, column=0, sticky="w", pady=(2, 0))

        ctk.CTkButton(
            top_row,
            text="✕ Close",
            width=76,
            height=26,
            corner_radius=12,
            fg_color=THEME["subtle_bg"],
            hover_color=THEME["hover_bg"],
            text_color=THEME["text_secondary"],
            font=self._font(11, "bold"),
            command=self._hide_preview,
        ).grid(row=0, column=2, sticky="ne", padx=(8, 0))

        if inspection.is_playlist and inspection.items:
            total_items = len(inspection.items)
            visible_items = inspection.items[:MAX_PREVIEW_ITEMS]
            self._preview_capped = total_items > MAX_PREVIEW_ITEMS

            controls = ctk.CTkFrame(self.preview_card, fg_color="transparent")
            controls.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 6))
            controls.grid_columnconfigure(2, weight=1)

            ctk.CTkButton(
                controls,
                text="Select All",
                width=84,
                height=26,
                corner_radius=12,
                fg_color=THEME["subtle_bg"],
                hover_color=THEME["hover_bg"],
                text_color=THEME["text_primary"],
                font=self._font(11, "bold"),
                command=lambda: self._toggle_all_playlist(True),
            ).grid(row=0, column=0, padx=(0, 6))

            ctk.CTkButton(
                controls,
                text="Deselect All",
                width=96,
                height=26,
                corner_radius=12,
                fg_color=THEME["subtle_bg"],
                hover_color=THEME["hover_bg"],
                text_color=THEME["text_secondary"],
                font=self._font(11, "bold"),
                command=lambda: self._toggle_all_playlist(False),
            ).grid(row=0, column=1)

            self.lbl_selection_count = ctk.CTkLabel(
                controls,
                text=f"{len(visible_items)} of {total_items} selected",
                font=self._font(11, "bold"),
                text_color=THEME["accent_text"],
            )
            self.lbl_selection_count.grid(row=0, column=2, sticky="e")

            if self._preview_capped:
                ctk.CTkLabel(
                    self.preview_card,
                    text=(
                        f"Showing first {MAX_PREVIEW_ITEMS} of {total_items} items — "
                        "keep all selected to download everything."
                    ),
                    font=self._font(11),
                    text_color=THEME["warning_text"],
                    anchor="w",
                ).grid(row=2, column=0, sticky="w", padx=16, pady=(0, 4))

            scroll = ctk.CTkScrollableFrame(
                self.preview_card,
                height=110,
                corner_radius=12,
                fg_color=THEME["subtle_bg"],
                border_width=1,
                border_color=THEME["border"],
            )
            scroll.grid(row=3, column=0, sticky="ew", padx=16, pady=(0, 12))
            scroll.grid_columnconfigure(0, weight=1)

            for item in visible_items:
                var = tk.BooleanVar(value=True)
                self._playlist_vars.append((item.index, var))
                dur = f" ({format_duration(item.duration)})" if item.duration else ""
                label = f"{item.index:02d}. {item.title}{dur}"
                chk = ctk.CTkCheckBox(
                    scroll,
                    text=label,
                    variable=var,
                    checkbox_width=18,
                    checkbox_height=18,
                    corner_radius=5,
                    fg_color=THEME["accent"],
                    hover_color=THEME["accent_hover"],
                    border_color=THEME["border"],
                    text_color=THEME["text_primary"],
                    font=self._font(12),
                    command=self._update_playlist_selection_count,
                )
                chk.grid(sticky="w", pady=2, padx=4)

        self.preview_card.grid(row=2, column=0, sticky="ew", pady=(0, 12))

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
            self.lbl_selection_count.configure(text=f"All {total} selected")
        else:
            self.lbl_selection_count.configure(text=f"{selected} of {total} selected")

    def _hide_preview(self) -> None:
        self.preview_card.grid_forget()
        self._inspection = None
        self._inspected_url = ""
        self._playlist_vars = []
        self._preview_capped = False
        self._thumb_ctk_image = None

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
        urls = normalize_urls(self.url_textbox.get("1.0", "end"))
        if not urls:
            messagebox.showwarning(
                "No URL Provided",
                "Paste at least one valid YouTube link (video, Short, playlist, or channel) to start.",
            )
            return

        playlist_items_spec: Optional[str] = None
        if (
            self._inspection
            and self._inspection.is_playlist
            and self._playlist_vars
            and len(urls) == 1
            and urls[0] == self._inspected_url
            and not self._ignore_playlist_var.get()
        ):
            selected_indices = [idx for idx, var in self._playlist_vars if var.get()]
            if not selected_indices:
                messagebox.showwarning(
                    "No Videos Selected",
                    "Select at least one video from the list before downloading.",
                )
                return
            # Only restrict playlist_items when the user explicitly unchecked at least one item.
            if len(selected_indices) < len(self._playlist_vars):
                playlist_items_spec = format_playlist_items_spec(selected_indices)

        self._hide_recovery_banner()
        self._paused_session = None

        config = DownloadConfig(
            urls=urls,
            output_dir=self._output_dir_var.get() or str(DEFAULT_OUTPUT_DIR),
            mode=self._current_mode,
            video_quality=self._video_quality_value,
            audio_quality=self._audio_quality_value,
            organize_playlist_folder=bool(self._organize_var.get()),
            skip_downloaded=bool(self._skip_var.get()),
            download_subtitles=bool(self._subs_var.get()),
            subtitle_lang=self._current_sub_lang,
            ignore_playlist=bool(self._ignore_playlist_var.get()),
            playlist_items=playlist_items_spec,
        )
        self._launch_download_worker(config, resume_session=None)

    def _resume_session(self, session: SessionState) -> None:
        if self._busy:
            return
        self._hide_recovery_banner()
        self._paused_session = None
        self._apply_config_to_ui(session.config)
        self._append_log(
            f"Resuming saved session ({len(session.completed_ids)} already completed)..."
        )
        self._launch_download_worker(session.config, resume_session=session)

    def _launch_download_worker(
        self, config: DownloadConfig, resume_session: Optional[SessionState]
    ) -> None:
        self._persist_settings()
        self._cancel_event.clear()
        self._pause_event.clear()
        self._set_busy(True, task="download")
        self._set_progress_bar("indeterminate")
        self._set_status_badge("Starting", "accent")
        self.lbl_progress_title.configure(
            text="Resuming download..." if resume_session else "Preparing download..."
        )
        self.lbl_progress_detail.configure(text="Connecting to YouTube and checking files...")

        if not resume_session:
            self._append_log(
                f"Starting download ({MODE_TO_LABEL.get(config.mode, config.mode)}) -> {config.output_dir}"
            )
            if config.playlist_items:
                self._append_log(f"Selected playlist items: {config.playlist_items}")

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
        self._set_status_badge("Pausing", "warning")
        self.lbl_progress_detail.configure(text="Pausing and saving progress to disk...")
        self._append_log("Pause requested...")

    def _cancel_operation(self) -> None:
        if self._busy and self._active_task == "download":
            self._cancel_event.set()
            self.btn_pause.configure(state="disabled")
            self.btn_cancel.configure(state="disabled")
            self._set_status_badge("Cancelling", "danger")
            self.lbl_progress_detail.configure(text="Cancelling download and removing temporary files...")
            self._append_log("Cancel requested...")
            return

        if not self._busy and self._paused_session is not None:
            clear_session(cleanup_parts=True)
            self._paused_session = None
            self._sync_action_buttons()
            self._set_progress_bar("determinate", 0.0)
            self._set_status_badge("Idle", "muted")
            self.lbl_progress_title.configure(text="Paused download discarded")
            self.lbl_progress_detail.configure(
                text="Temporary partial files removed. Completed videos were kept."
            )
            self._append_log("Paused download discarded by user.")

    # ------------------------------------------------------------------
    # yt-dlp Updater
    # ------------------------------------------------------------------
    def _start_update_yt_dlp(self) -> None:
        if self._busy:
            return
        self._set_busy(True, task="update")
        self._set_progress_bar("indeterminate")
        self._set_status_badge("Updating", "accent")
        self.lbl_progress_title.configure(text="Updating yt-dlp...")
        self.lbl_progress_detail.configure(text="Checking for a newer release via pip...")
        self._append_log("Checking for yt-dlp updates...")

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
            ffmpeg_ok = bool(payload.get("ffmpeg_ok"))
            runtimes = payload.get("runtimes") or []
            ff_txt = "FFmpeg: Ready" if ffmpeg_ok else "FFmpeg: Missing"
            js_txt = f"JS: {', '.join(runtimes)}" if runtimes else "JS: default"
            ver = get_yt_dlp_version()
            self.lbl_env_status.configure(text=f"{ff_txt}  •  {js_txt}  •  yt-dlp v{ver}")
            self.lbl_ytdlp_ver.configure(
                text=(
                    f"yt-dlp engine  •  v{ver} (update via GitHub Releases)"
                    if IS_FROZEN
                    else f"yt-dlp engine  •  v{ver}"
                )
            )
            self.lbl_ffmpeg_badge.configure(
                text="Ready" if ffmpeg_ok else "Missing",
                fg_color=THEME["success_soft"] if ffmpeg_ok else THEME["warning_soft"],
                text_color=THEME["success_text"] if ffmpeg_ok else THEME["warning_text"],
            )
            self.lbl_js_badge.configure(
                text=", ".join(runtimes) if runtimes else "Default",
                fg_color=THEME["success_soft"] if runtimes else THEME["subtle_bg"],
                text_color=THEME["success_text"] if runtimes else THEME["text_secondary"],
            )

        elif event_type == "log":
            msg = str(payload.get("message") or "")
            if msg:
                self._append_log(msg)

        elif event_type == "progress":
            title = str(payload.get("title") or "")
            badge = str(payload.get("badge") or "")
            ratio = float(payload.get("ratio") or 0.0)
            mode = str(payload.get("mode") or "determinate")
            header = f"{badge} • {title}" if badge else title
            self.lbl_progress_title.configure(text=header or "Downloading...")
            self.lbl_progress_detail.configure(text=str(payload.get("detail") or ""))
            self._set_progress_bar(mode, ratio)
            if mode == "indeterminate":
                self._set_status_badge("Working", "accent")
            else:
                self._set_status_badge(f"{int(round(ratio * 100))}%", "accent")

        elif event_type == "inspect_done":
            self._set_busy(False)
            self._set_progress_bar("determinate", 0.0)
            inspection: MediaInspection = payload["inspection"]
            self._show_preview(inspection, payload.get("thumb_bytes"))
            self._set_status_badge("Ready", "success")
            if inspection.is_playlist:
                kind = "Channel" if inspection.media_type == "channel" else "Playlist"
                self.lbl_progress_title.configure(
                    text=f"{kind} loaded: {len(inspection.items)} video(s)"
                )
                self.lbl_progress_detail.configure(
                    text="Pick the videos you want above and click Download Now."
                )
                self._append_log(
                    f"{kind} inspected: '{inspection.title}' ({len(inspection.items)} items)."
                )
            else:
                self.lbl_progress_title.configure(text="Ready to download")
                self.lbl_progress_detail.configure(text=inspection.title)
                self._append_log(f"Inspected ({inspection.media_type}): '{inspection.title}'.")

        elif event_type == "inspect_error":
            self._set_busy(False)
            self._set_progress_bar("determinate", 0.0)
            self._set_status_badge("Error", "danger")
            err = str(payload.get("error") or "Unknown error")
            self.lbl_progress_title.configure(text="Could not inspect link")
            self.lbl_progress_detail.configure(text=err)
            self._append_log(f"Inspect error: {err}")
            messagebox.showerror("Inspect Error", err)

        elif event_type == "download_done":
            summary: DownloadSummary = payload["summary"]
            self._refresh_archive_label()
            if summary.paused and summary.session is not None:
                self._paused_session = summary.session
                self._set_busy(False)
                ratio = summary.session.last_ratio
                self._set_progress_bar("determinate", ratio)
                self._set_status_badge("Paused", "warning")
                item_label = summary.session.last_title or "Download"
                if summary.session.last_badge:
                    item_label = f"{summary.session.last_badge} • {item_label}"
                self.lbl_progress_title.configure(text=f"Paused — {item_label}")
                self.lbl_progress_detail.configure(
                    text=(
                        f"Saved at {ratio * 100:.1f}% ({len(summary.session.completed_ids)} completed). "
                        "Click Resume Download anytime — even after restarting."
                    )
                )
            elif summary.interrupted and summary.session is not None:
                self._paused_session = summary.session
                self._set_busy(False)
                ratio = summary.session.last_ratio
                self._set_progress_bar("determinate", ratio)
                self._set_status_badge("Interrupted", "warning")
                self.lbl_progress_title.configure(text="Connection interrupted — progress saved")
                self.lbl_progress_detail.configure(
                    text=(
                        f"Stopped at {ratio * 100:.1f}% ({len(summary.session.completed_ids)} completed). "
                        "Click Resume Download when you're back online."
                    )
                )
            elif summary.cancelled:
                self._paused_session = None
                self._set_busy(False)
                self._set_progress_bar("determinate", 0.0)
                self._set_status_badge("Cancelled", "danger")
                self.lbl_progress_title.configure(text="Download cancelled")
                self.lbl_progress_detail.configure(
                    text=f"Stopped by user ({summary.completed} saved before cancelling)."
                )
            else:
                self._paused_session = None
                self._set_busy(False)
                self._set_progress_bar(
                    "determinate", 1.0 if (summary.completed > 0 or summary.skipped > 0) else 0.0
                )
                parts = []
                if summary.completed:
                    parts.append(f"{summary.completed} downloaded")
                if summary.skipped:
                    parts.append(f"{summary.skipped} skipped")
                if summary.errors:
                    parts.append(f"{summary.errors} error(s)")
                summary_text = ", ".join(parts) if parts else "no new files downloaded"

                if summary.errors and not summary.completed:
                    self._set_status_badge("Error", "danger")
                    self.lbl_progress_title.configure(text="Finished with errors")
                else:
                    self._set_status_badge("Done", "success")
                    self.lbl_progress_title.configure(text="Download complete!")
                self.lbl_progress_detail.configure(text=f"Summary: {summary_text}.")
                self._append_log(f"Session finished — {summary_text}.")

        elif event_type == "update_done":
            self._set_busy(False)
            ok = bool(payload.get("ok"))
            msg = str(payload.get("message") or "")
            self._set_progress_bar("determinate", 1.0 if ok else 0.0)
            self._set_status_badge("Updated" if ok else "Error", "success" if ok else "danger")
            self.lbl_progress_title.configure(text="Update complete" if ok else "Update failed")
            self.lbl_progress_detail.configure(text=msg)
            self._append_log(msg)
            if ok:
                messagebox.showinfo("Update Complete", msg)
            else:
                messagebox.showerror("Update Failed", msg)

    def _on_close(self) -> None:
        if self._busy and self._active_task == "download":
            choice = messagebox.askyesnocancel(
                "Download in Progress",
                "A download is currently running.\n\n"
                "• Yes: Pause and save progress so you can resume next time.\n"
                "• No: Cancel the download and exit.\n"
                "• Cancel: Keep downloading.",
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
                "Operation in Progress",
                "An inspection or update is currently running. Exit anyway?",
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
        ver = get_yt_dlp_version()
        app.destroy()

        report = "\n".join(
            [
                "SELF_TEST_PASSED",
                f"frozen={IS_FROZEN}",
                f"version={ver}",
                f"icon_exists={ico_exists and png_exists}",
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
    _ensure_stdio_streams()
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

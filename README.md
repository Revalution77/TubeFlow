# TubeFlow — Multi-Platform Media Downloader

[![License: MITNC-1.1](https://img.shields.io/badge/License-MITNC--1.1-red)](LICENSE)

A clean, modern multi-platform desktop app for downloading **YouTube, TikTok, Instagram (Reels, videos, photo posts & carousels), X (Twitter), Reddit, and Facebook** — built with **Python**, **CustomTkinter**, **yt-dlp**, and **FFmpeg**.

## Features

- **6 supported platforms (Strict Top Platform Bar)**: Switch cleanly between **YouTube** (default), **TikTok**, **Instagram**, **X**, **Reddit**, and **Facebook**. If you paste a link from another site, TubeFlow warns you and offers a 1-click switch button.
  - **YouTube**: Videos, Shorts, Playlists, Channels, Live Streams/VODs, YouTube Music, and subtitles (`.srt`).
  - **TikTok**: Watermark-free MP4 videos and audio tracks.
  - **Instagram**: Reels, video posts, single photo posts (original high-res images), and mixed photo/video carousels.
  - **X (Twitter)**: Videos, GIFs, and audio extraction.
  - **Reddit**: Videos with automatic FFmpeg audio merging.
  - **Facebook**: Public and cookie-authenticated videos and Reels.
- **Browser Cookies (Login Support)**: Optional **Browser Cookies** setting (`Off`, `Chrome`, `Edge`, `Brave`, `Firefox`, `Opera`, or `cookies.txt`) in **Settings** to unlock Instagram posts/Reels, X, Facebook, and age-restricted YouTube videos.
- **Multiple formats & smart quality selector**:
  - **Video (MP4)**: Choose **Best (Auto)** (always picks the highest available resolution — including 4K, 2K, 1080p, and vertical Shorts) or **Manual** (lists the video's exact detected resolutions with FPS & estimated file size when previewed, or practical `1080p / 720p / 480p / 360p` caps for playlists and quick downloads).
  - **Audio (MP3 / M4A)**: 320 kbps, 192 kbps, or 128 kbps — with embedded cover art and metadata.
  - **Audio (WAV)**: Lossless uncompressed audio.
- **Preview, filtering & selective downloads**: Inspect a link to see its thumbnail, type badge (`VIDEO`, `SHORT`, `LIVE`, `PLAYLIST`, `CHANNEL`, `REEL`, `POST`, `PHOTO`, `CAROUSEL`), duration, exact available resolutions (for single videos), and pick specific videos or carousel slides using a live search filter.
- **Subtitles (`.srt`)**: Optional subtitle download in `EN`, `EN+PT`, `PT`, `ES`, or `All`.
- **Pause, Resume & Recovery**: Safely pause downloads or recover automatically after closing the app, losing internet, or shutting down your PC.
- **Dynamic Platform-Themed Studio UI**: Switching platforms dynamically adapts accents, brand mark, top hairline, progress bar, switches, and subtle surface tints (**YouTube** Red, **TikTok** OLED Black + Cyan/Rose, **X** Monochrome B&W, **Instagram** Magenta/Rose, **Reddit** Orange, **Facebook** Blue) in both **Dark** and **Light** modes — with left sidebar navigation, sticky bottom Download & Progress dock, crisp custom vector-style icons, and a color-coded **Activity Log** with live session counters.
- **Multilingual UI (flag switcher)**: Click the language button in the bottom-left sidebar (or in **Settings**) to switch instantly between **English** (US), **Português** (BR), and **Español** (ES).
- **Automatic FFmpeg**: Uses your system FFmpeg or downloads it automatically via `static-ffmpeg` (no manual PATH setup needed).
- **Built-in updater (source mode)**: One-click **Update yt-dlp** button inside **Settings** when running from source.
- **Download history**: Automatically skips previously downloaded videos (toggleable and clearable anytime).

## Download (No Python Required)

Grab the latest standalone build for your operating system from the [GitHub Releases](https://github.com/Revalution77/TubeFlow/releases/latest) page:

- **Windows**: Download `TubeFlow-Windows.exe` and double-click it to run.
  - *Note*: Because this is an unsigned open-source app, Windows SmartScreen may show a warning. Click **More info → Run anyway**.
- **Linux**: Download `TubeFlow-Linux`, make it executable, and run it:
  ```bash
  chmod +x TubeFlow-Linux
  ./TubeFlow-Linux
  ```
- **macOS**: Download `TubeFlow-macOS.zip`, unzip it, and open `TubeFlow.app` (or run `./launch.sh` from source if Gatekeeper blocks unsigned apps).

Standalone builds save settings, history, and FFmpeg cleanly inside your user config folder (`%APPDATA%\TubeFlow` on Windows, `~/Library/Application Support/TubeFlow` on macOS, `~/.config/TubeFlow` on Linux).

## Run from Source

Requires **Python 3.10 or newer** (check **"Add Python to PATH"** on Windows).

### Windows (1-click launcher)

1. Download or clone this repository.
2. Double-click **`TubeFlow.bat`**.
   - First run automatically creates `.venv`, installs dependencies, and opens TubeFlow.
   - Every run after that opens instantly.

### Linux / macOS (1-click launcher)

```bash
git clone https://github.com/Revalution77/TubeFlow.git
cd TubeFlow
chmod +x launch.sh
./launch.sh
```

> **Linux note**: If `tkinter` is not installed yet, `launch.sh` will tell you the exact command for your distro (e.g. `sudo apt install python3-tk`).

By default, downloads are saved to `~/Downloads/TubeFlow`. You can change this anytime using **Choose Folder** (or by clicking the folder path box), or turn on **Ask where to save before each download** in **Settings**.

## Building the Executable Yourself

```bash
pip install -r app/requirements.txt pyinstaller
python build.py
```

The built executable is saved inside `dist/` (FFmpeg is fetched at runtime so the executable stays compact).

This repo also includes a GitHub Actions workflow (`.github/workflows/release.yml`). Pushing a version tag like `v1.0.0` (or clicking **Run workflow** in the Actions tab) automatically builds **Windows `.exe`**, **Linux**, and **macOS** releases.

## Project Structure

```text
TubeFlow/
├── app/
│   ├── main.py            # Dual-theme CustomTkinter desktop UI
│   ├── i18n.py            # EN/PT/ES translations & crisp flag icons
│   ├── icons.py           # Crisp Pillow vector-style icons
│   ├── downloader.py      # yt-dlp + FFmpeg backend & session recovery
│   └── requirements.txt   # Python dependencies
├── assets/
│   ├── icon.png           # App icon (Linux / macOS)
│   └── icon.ico           # App icon (Windows)
├── .github/workflows/
│   └── release.yml        # Automated Windows/Linux/macOS builds
├── build.py               # Cross-platform PyInstaller build script
├── TubeFlow.bat           # Windows 1-click setup & launcher
├── launch.sh              # Linux / macOS 1-click setup & launcher
├── HOW_TO_USE.txt         # Plain-text beginner guide
├── LICENSE                # MITNC-1.1 License
└── README.md              # Documentation
```

## Disclaimer

TubeFlow is intended for personal, educational, and archival use only. Please respect copyright laws, content creators, and YouTube's Terms of Service. You are responsible for ensuring you have the right to download any content you save with this tool.

## License

Licensed under the [MIT + No Capture License (MITNC-1.1)](LICENSE) (`SPDX-License-Identifier: LicenseRef-MITNC-1.1`).

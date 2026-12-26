# TubeFlow — YouTube Downloader

A clean, modern desktop app for downloading YouTube videos, Shorts, playlists, channels, live streams/VODs, and music — built with **Python**, **CustomTkinter**, **yt-dlp**, and **FFmpeg**.

## Features

- **Any YouTube content**: Videos, Shorts, Playlists, Channels, Live Streams/VODs, YouTube Music, and batch URLs (one link per line).
- **Multiple formats & qualities**:
  - **Video (MP4)**: Best available, 4K (2160p), 1080p, 720p, or 480p.
  - **Audio (MP3 / M4A)**: 320 kbps, 192 kbps, or 128 kbps — with embedded cover art and metadata.
  - **Audio (WAV)**: Lossless uncompressed audio.
- **Preview & selective downloads**: Inspect a link to see its thumbnail, type badge (`VIDEO`, `SHORT`, `LIVE`, `PLAYLIST`, `CHANNEL`), duration, and pick specific videos from a playlist or channel.
- **Subtitles (`.srt`)**: Optional subtitle download in `EN`, `EN+PT`, `PT`, `ES`, or `All`.
- **Pause, Resume & Recovery**: Safely pause downloads or recover automatically after closing the app, losing internet, or shutting down your PC.
- **Dual-theme Bento UI**: Switch instantly between **Obsidian Dark** and **Soft Lavender-White Light** modes.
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

By default, downloads are saved to `~/Downloads/TubeFlow` (changeable anytime with **Browse**).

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
├── LICENSE                # MITNC-1.0 License
└── README.md              # Documentation
```

## Disclaimer

TubeFlow is intended for personal, educational, and archival use only. Please respect copyright laws, content creators, and YouTube's Terms of Service. You are responsible for ensuring you have the right to download any content you save with this tool.

## License

Licensed under the [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE) (`SPDX-License-Identifier: LicenseRef-MITNC-1.0`).

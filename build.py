"""Cross-platform PyInstaller build script for TubeFlow."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
ENTRY_SCRIPT = ROOT / "app" / "main.py"
ASSETS_DIR = ROOT / "assets"
DIST_DIR = ROOT / "dist"


def build(name: str = "TubeFlow") -> int:
    icon_png = ASSETS_DIR / "icon.png"
    icon_ico = ASSETS_DIR / "icon.ico"

    cmd: list[str] = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        name,
        "--paths",
        str(ROOT / "app"),
        "--collect-data",
        "customtkinter",
        "--collect-data",
        "yt_dlp_ejs",
        "--collect-data",
        "certifi",
        "--hidden-import",
        "yt_dlp",
        "--hidden-import",
        "PIL._tkinter_finder",
        # Keep only the Python module — never bundle ~200 MB of ffmpeg binaries inside the exe.
        "--hidden-import",
        "static_ffmpeg",
    ]

    if icon_png.is_file():
        cmd.extend(["--add-data", f"{icon_png}{os.pathsep}assets"])
    if icon_ico.is_file():
        cmd.extend(["--add-data", f"{icon_ico}{os.pathsep}assets"])
    if sys.platform == "win32" and icon_ico.is_file():
        cmd.extend(["--icon", str(icon_ico)])

    cmd.append(str(ENTRY_SCRIPT))

    print(f"Building {name} on {sys.platform}...")
    result = subprocess.run(cmd, cwd=str(ROOT))
    if result.returncode != 0:
        return result.returncode

    if sys.platform == "win32":
        artifact = DIST_DIR / f"{name}.exe"
    elif sys.platform == "darwin" and (DIST_DIR / f"{name}.app").exists():
        artifact = DIST_DIR / f"{name}.app"
    else:
        artifact = DIST_DIR / name

    if artifact.exists():
        if artifact.is_file():
            size_mb = artifact.stat().st_size / (1024 * 1024)
            print(f"\nBuild complete: {artifact} ({size_mb:.1f} MB)")
        else:
            total_bytes = sum(p.stat().st_size for p in artifact.rglob("*") if p.is_file())
            size_mb = total_bytes / (1024 * 1024)
            print(f"\nBuild complete: {artifact} ({size_mb:.1f} MB)")
    else:
        print(f"\nBuild finished (check {DIST_DIR} for output).")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Build standalone TubeFlow executable.")
    parser.add_argument(
        "--name",
        default="TubeFlow",
        help="Output executable name (default: TubeFlow)",
    )
    args = parser.parse_args()
    raise SystemExit(build(args.name))


if __name__ == "__main__":
    main()

"""Hardware detection and quality presets.

The target machine for the default profile is a Ryzen 5 4500U with 8 GB of RAM
and integrated Radeon graphics. Everything here therefore assumes CPU rendering
is the norm, treats GPU use as optional acceleration, and never makes a heavy
profile the default.
"""

from __future__ import annotations

import ctypes
import json
import os
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .paths import REPO_ROOT, temp_root

GB = 1024**3


@dataclass(frozen=True)
class QualityPreset:
    """A render profile sized for a class of machine.

    ``benchmark_pixels`` is the frame budget used to warn about long renders; it
    is advisory, never a hard cap.
    """

    name: str
    width_1080p: int
    height_1080p: int
    fps: int
    crf: int
    preset: str
    threads: int
    preview_scale: float
    max_reference_pixels: int
    note: str


PRESETS: dict[str, QualityPreset] = {
    "draft": QualityPreset(
        name="draft",
        width_1080p=640,
        height_1080p=360,
        fps=15,
        crf=30,
        preset="veryfast",
        threads=2,
        preview_scale=0.5,
        max_reference_pixels=0,
        note="Fastest; for checking timing and text, not for delivery.",
    ),
    "preview": QualityPreset(
        name="preview",
        width_1080p=960,
        height_1080p=540,
        fps=24,
        crf=26,
        preset="veryfast",
        threads=3,
        preview_scale=0.5,
        max_reference_pixels=0,
        note="Review copy; readable text, light encode cost.",
    ),
    "standard": QualityPreset(
        name="standard",
        width_1080p=1280,
        height_1080p=720,
        fps=24,
        crf=23,
        preset="faster",
        threads=4,
        preview_scale=0.5,
        max_reference_pixels=0,
        note="Default for 8 GB / integrated graphics machines.",
    ),
    "high": QualityPreset(
        name="high",
        width_1080p=1920,
        height_1080p=1080,
        fps=30,
        crf=20,
        preset="medium",
        threads=0,
        preview_scale=0.5,
        max_reference_pixels=0,
        note="Full HD delivery on a machine that can spare the time.",
    ),
    "max": QualityPreset(
        name="max",
        width_1080p=2560,
        height_1080p=1440,
        fps=30,
        crf=18,
        preset="slow",
        threads=0,
        preview_scale=1.0,
        max_reference_pixels=0,
        note="2K; opt in only. Never the default on modest hardware.",
    ),
}

ASPECTS: dict[str, tuple[int, int]] = {
    "16:9": (16, 9),
    "9:16": (9, 16),
    "1:1": (1, 1),
    "4:5": (4, 5),
    "21:9": (21, 9),
}


@dataclass
class HardwareProfile:
    platform: str
    python: str
    logical_cpus: int
    physical_cpus: int | None
    ram_gb: float
    gpu: str
    ffmpeg: str | None
    ffprobe: str | None
    node: str | None
    npm: str | None
    free_disk_gb: float
    temp_dir: str
    recommended_preset: str
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _windows_memory_gb() -> float | None:
    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    try:
        status = MEMORYSTATUSEX()
        status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return None
        return round(status.ullTotalPhys / GB, 1)
    except Exception:
        return None


def _unix_memory_gb() -> float | None:
    try:
        pages = os.sysconf("SC_PHYS_PAGES")
        page_size = os.sysconf("SC_PAGE_SIZE")
        return round(pages * page_size / GB, 1)
    except (AttributeError, ValueError, OSError):
        return None


def _total_ram_gb() -> float:
    if sys.platform == "win32":
        value = _windows_memory_gb()
    else:
        value = _unix_memory_gb()
    return value or 8.0


def _physical_cores() -> int | None:
    if sys.platform == "win32":
        try:
            out = subprocess.run(
                ["wmic", "cpu", "get", "NumberOfCores", "/value"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            ).stdout
            for line in out.splitlines():
                if "=" in line and line.split("=", 1)[1].strip().isdigit():
                    return int(line.split("=", 1)[1].strip())
        except (OSError, subprocess.SubprocessError):
            return None
    try:
        import multiprocessing

        return multiprocessing.cpu_count() // 2 or None
    except Exception:
        return None


def _gpu_name() -> str:
    if sys.platform == "win32":
        try:
            out = subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    "(Get-CimInstance Win32_VideoController).Name -join '; '",
                ],
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            ).stdout.strip()
            if out:
                return out
        except (OSError, subprocess.SubprocessError):
            pass
    return "unknown"


def _which(name: str) -> str | None:
    found = shutil.which(name)
    if found:
        return found
    if sys.platform == "win32":
        candidate = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links" / f"{name}.exe"
        if candidate.is_file():
            return str(candidate)
        # Node.js / npm commonly live in Program Files even when not on PATH.
        for root in (Path(r"C:\Program Files\nodejs"), Path(r"C:\Program Files (x86)\nodejs")):
            candidate = root / f"{name}.exe"
            if candidate.is_file():
                return str(candidate)
    return None


def detect() -> HardwareProfile:
    """Inspect the machine and pick a preset that will actually finish."""
    ram = _total_ram_gb()
    cpus = os.cpu_count() or 4
    temp = temp_root()
    try:
        temp.mkdir(parents=True, exist_ok=True)
        free_gb = round(shutil.disk_usage(temp).free / GB, 1)
    except OSError:
        free_gb = 0.0

    notes: list[str] = []
    if ram <= 9:
        preset = "standard"
        notes.append("8 GB class machine: standard 720p is the default; 2K is opt-in only.")
    elif ram <= 17:
        preset = "high"
        notes.append("16 GB class machine: 1080p is comfortable.")
    else:
        preset = "high"
        notes.append("32 GB or more: 2K is safe if you have the time.")

    if cpus <= 4:
        notes.append("Four threads or fewer: renders run single-voice and skip bloom-heavy effects.")
    if free_gb and free_gb < 5:
        notes.append(f"Only {free_gb} GB free on the temp drive; point AIOF_TEMP_DIR at a larger disk.")

    ffmpeg = _which("ffmpeg")
    ffprobe = _which("ffprobe")
    if not ffmpeg or not ffprobe:
        notes.append("ffmpeg/ffprobe missing: encoding and quality inspection will fail.")

    return HardwareProfile(
        platform=f"{sys.platform} {sys.version.split()[0]}",
        python=sys.version.split()[0],
        logical_cpus=cpus,
        physical_cpus=_physical_cores(),
        ram_gb=ram,
        gpu=_gpu_name(),
        ffmpeg=ffmpeg,
        ffprobe=ffprobe,
        node=_which("node"),
        npm=_which("npm"),
        free_disk_gb=free_gb,
        temp_dir=str(temp),
        recommended_preset=preset,
        notes=notes,
    )


def preset(name: str) -> QualityPreset:
    key = name.strip().lower()
    if key not in PRESETS:
        raise ValueError(f"unknown quality preset {name!r}; choose from {', '.join(PRESETS)}")
    return PRESETS[key]


def resolve_size(
    preset_name: str,
    aspect: str = "16:9",
    width: int | None = None,
    height: int | None = None,
) -> tuple[int, int]:
    """Return an even-pixel frame size for a preset and aspect ratio.

    Explicit width/height win, which is how the CLI and tests request tiny
    frames. Output is rounded to even numbers because H.264 4:2:0 needs them.
    """
    if width and height:
        return max(2, width - width % 2), max(2, height - height % 2)

    ratio_w, ratio_h = ASPECTS.get(aspect, ASPECTS["16:9"])
    base_w = preset(preset_name).width_1080p
    base_h = preset(preset_name).height_1080p
    if aspect in ("16:9",):
        w, h = base_w, base_h
    else:
        # Fit the preset's long edge inside the requested aspect.
        long_edge = max(base_w, base_h)
        if ratio_w >= ratio_h:
            w = long_edge
            h = round(long_edge * ratio_h / ratio_w)
        else:
            h = long_edge
            w = round(long_edge * ratio_w / ratio_h)
    return max(2, w - w % 2), max(2, h - h % 2)


def summary() -> str:
    profile = detect()
    lines = [
        f"platform      {profile.platform}",
        f"cpu           {profile.logical_cpus} logical / {profile.physical_cpus or '?'} physical",
        f"ram           {profile.ram_gb} GB",
        f"gpu           {profile.gpu}",
        f"ffmpeg        {profile.ffmpeg or 'MISSING'}",
        f"node          {profile.node or 'MISSING'}",
        f"temp dir      {profile.temp_dir} ({profile.free_disk_gb} GB free)",
        f"preset        {profile.recommended_preset}",
    ]
    for note in profile.notes:
        lines.append(f"note          {note}")
    return "\n".join(lines)


if __name__ == "__main__":  # pragma: no cover - developer convenience
    print(summary())
    print(json.dumps(detect().to_dict(), indent=2))

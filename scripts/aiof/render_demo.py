"""Render the All in One Film zero-paid-API demo video with full voice & audio.

End-to-end, free, local:

1. Auto-select a style from the brief.
2. Generate narration via offline TTS (Kokoro-82M ONNX, Windows SAPI fallback).
3. Generate procedural background music.
4. Generate procedural sound effects.
5. Mix narration + music + SFX with ducking and loudness normalization.
6. Render video with the mixed audio.
7. Verify with ffprobe (video + audio streams, duration, loudness).

Outputs `demo/demo-final.mp4` plus production assets:
  - demo/narration.wav
  - demo/music.wav
  - demo/sound-effects.wav
  - demo/final-mix.wav
  - demo/subtitles.srt
  - demo/demo-report.json

Run:

    .venv\\Scripts\\python.exe -m scripts.aiof.render_demo "a bright rubber-hose cartoon teapot dance"
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.aiof.engine import ProductionEngine
from core.aiof.paths import REPO_ROOT


def _ffmpeg() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        raise SystemExit("ffmpeg is required for the demo; it was not found on PATH")
    return path


def _ffprobe(path: Path) -> dict:
    cmd = [
        shutil.which("ffprobe"), "-v", "error",
        "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate,duration",
        "-show_entries", "format=duration,size,bit_rate",
        "-of", "json", str(path),
    ]
    return json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)


def _loudness(path: Path) -> float | None:
    """Integrated loudness (LUFS) via the ebur128 filter."""
    ffmpeg = _ffmpeg()
    cmd = [
        ffmpeg, "-hide_banner", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-",
    ]
    out = subprocess.run(cmd, capture_output=True, text=True).stderr
    lines = out.splitlines()
    for index, line in enumerate(lines):
        if "Integrated loudness:" in line and index + 1 < len(lines):
            try:
                return float(lines[index + 1].split("I:")[1].split("LUFS")[0].strip())
            except (IndexError, ValueError):
                return None
    return None


def _check_audio_not_silent(path: Path, threshold: float = -45.0) -> bool:
    """Use ffmpeg volumedetect to confirm audio is not silent."""
    ffmpeg = _ffmpeg()
    cmd = [
        ffmpeg, "-i", str(path), "-af", "volumedetect", "-f", "null", "-",
    ]
    out = subprocess.run(cmd, capture_output=True, text=True).stderr
    for line in out.splitlines():
        if "mean_volume:" in line or "mean volume:" in line:
            try:
                for sep in ("mean_volume:", "mean volume:"):
                    if sep in line:
                        val = float(line.split(sep)[1].split("dB")[0].strip())
                        return val > threshold
            except (IndexError, ValueError):
                return False
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("brief", help="Natural-language brief for the demo")
    parser.add_argument("--preset", default="draft")
    parser.add_argument("--duration", type=float, default=8.0)
    parser.add_argument("--style", default=None)
    parser.add_argument("--voice", default=None)
    parser.add_argument("--voice-style", default="documentary")
    parser.add_argument("--out", default="demo/demo-final.mp4")
    args = parser.parse_args(argv)

    demo_dir = REPO_ROOT / "demo"
    demo_dir.mkdir(parents=True, exist_ok=True)

    # 1-6. Full production: narration, music, SFX, mix, render, QA.
    eng = ProductionEngine()
    result = eng.produce(
        args.brief,
        style_id=args.style,
        duration_seconds=args.duration,
        preset_name=args.preset,
        voice_id=args.voice,
        voice_style=args.voice_style,
        narration_enabled=True,
        music_enabled=True,
        sfx_enabled=True,
    )

    if not result.output_path or not result.output_path.is_file():
        print("render did not deliver a video:", result.notes, file=sys.stderr)
        return 1

    video_path = result.output_path
    print(f"rendered video: {video_path} ({result.style_id})")

    # Copy production assets to demo directory for easy access.
    asset_map = {
        "narration.wav": result.narration_path,
        "music.wav": result.music_path,
        "sound-effects.wav": result.sfx_path,
        "final-mix.wav": result.mix_path,
        "subtitles.srt": result.subtitles_path,
    }
    for asset_name, src_path in asset_map.items():
        if src_path and Path(src_path).is_file():
            dst = demo_dir / asset_name
            shutil.copy2(src_path, dst)
            print(f"asset: {asset_name} <- {src_path}")

    # 7. Final verification.
    final_path = REPO_ROOT / args.out
    # The engine already wrote to result.output_path; copy to the demo output path.
    if video_path != final_path:
        shutil.copy2(video_path, final_path)

    info = _ffprobe(final_path)
    streams = info.get("streams", [])
    video = [s for s in streams if s.get("codec_type") == "video"]
    audio = [s for s in streams if s.get("codec_type") == "audio"]
    fmt = info.get("format", {})
    loudness = _loudness(final_path)
    audio_not_silent = _check_audio_not_silent(final_path)

    # Verify narration is present (not just music/silence).
    narration_has_content = False
    if result.narration_path and Path(result.narration_path).is_file():
        narration_has_content = _check_audio_not_silent(Path(result.narration_path))

    report = {
        "brief": args.brief,
        "style_id": result.style_id,
        "preset": args.preset,
        "duration_seconds": args.duration,
        "final_path": str(final_path),
        "ffprobe": {
            "duration": float(fmt.get("duration", 0)),
            "size_bytes": int(fmt.get("size", 0)),
            "bit_rate": int(fmt.get("bit_rate", 0)) if fmt.get("bit_rate") else None,
            "streams": len(streams),
            "video": video[0] if video else None,
            "audio": audio[0] if audio else None,
        },
        "loudness_lufs": loudness,
        "audio_not_silent": audio_not_silent,
        "narration_has_content": narration_has_content,
        "qa_passed": result.qa.get("passed", False),
        "qa_issues": result.qa.get("issues", []),
        "engine_stages": [s.stage for s in result.stages],
        "engine_notes": result.notes,
        "assets": {
            "narration": str(result.narration_path) if result.narration_path else None,
            "music": str(result.music_path) if result.music_path else None,
            "sound_effects": str(result.sfx_path) if result.sfx_path else None,
            "final_mix": str(result.mix_path) if result.mix_path else None,
            "subtitles": str(result.subtitles_path) if result.subtitles_path else None,
        },
    }
    report_path = demo_dir / "demo-report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("=== demo report ===")
    print(json.dumps(report, indent=2))

    # Definition of Done checks.
    all_ok = (
        result.qa.get("passed", False)
        and bool(video and audio)
        and audio_not_silent
        and narration_has_content
        and loudness is not None
        and abs(loudness - (-16.0)) < 8.0  # Within 8 LUFS of target
    )
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

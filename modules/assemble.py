"""
Assemble audio + visuals into a final MP4 with optional burned-in captions.
"""
from __future__ import annotations
import os, json, tempfile, subprocess
from pathlib import Path

# Avoid moviepy import-time X11 warnings
os.environ.setdefault("IMAGEIO_FFMPEG_EXE", "ffmpeg")

FORMAT_SPECS = {
    "short": {"width": 1080, "height": 1920, "fps": 30},
    "long":  {"width": 1920, "height": 1080, "fps": 30},
}


# ── helpers ──────────────────────────────────────────────────────────────────

def get_audio_duration(audio_path: str) -> float:
    """Return duration in seconds using ffprobe."""
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        audio_path,
    ]
    try:
        out = subprocess.check_output(cmd, stderr=subprocess.DEVNULL).decode().strip()
        return float(out)
    except Exception:
        return 5.0  # safe default


def prepare_visual_clip(visual: dict, duration: float, width: int, height: int, out_path: str) -> None:
    """
    Resize + center-crop visual to exact WxH, loop/trim to duration, save as MP4.
    Works for both video and image inputs.
    """
    src = visual["path"]
    vtype = visual["type"]

    # FFmpeg filter: scale to fill, then crop center
    vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height}"
    )

    if vtype == "image":
        cmd = [
            "ffmpeg", "-y",
            "-loop", "1", "-i", src,
            "-vf", vf,
            "-t", str(duration),
            "-r", "30",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-preset", "fast",
            out_path,
        ]
    else:
        # video: get its duration and loop if needed
        src_dur = get_audio_duration(src)  # ffprobe works on video too
        if src_dur < duration:
            # need to loop
            loop_count = int(duration / src_dur) + 2
            cmd = [
                "ffmpeg", "-y",
                "-stream_loop", str(loop_count), "-i", src,
                "-vf", vf,
                "-t", str(duration),
                "-r", "30",
                "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-preset", "fast",
                "-an",
                out_path,
            ]
        else:
            cmd = [
                "ffmpeg", "-y", "-i", src,
                "-vf", vf,
                "-t", str(duration),
                "-r", "30",
                "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-preset", "fast",
                "-an",
                out_path,
            ]

    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def mux_video_audio(video_path: str, audio_path: str, out_path: str) -> None:
    """Combine silent video clip with audio."""
    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-i", audio_path,
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        out_path,
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def concat_clips(clip_paths: list[str], out_path: str) -> None:
    """Concatenate mp4 clips using FFmpeg concat demuxer."""
    list_file = out_path + "_concat_list.txt"
    with open(list_file, "w") as f:
        for p in clip_paths:
            f.write(f"file '{os.path.abspath(p)}'\n")
    cmd = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0",
        "-i", list_file,
        "-c", "copy",
        out_path,
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.remove(list_file)


# ── captions ─────────────────────────────────────────────────────────────────

def transcribe_audio(audio_path: str) -> list[dict]:
    """Use whisper to get word-level timestamps."""
    import whisper
    print("  [captions] Transcribing audio with Whisper (base model)...")
    model = whisper.load_model("base")
    result = model.transcribe(audio_path, word_timestamps=True)
    segments = []
    for seg in result.get("segments", []):
        segments.append({
            "start": seg["start"],
            "end": seg["end"],
            "text": seg["text"].strip(),
        })
    return segments


def burn_captions(video_path: str, audio_path: str, out_path: str, width: int, height: int) -> None:
    """Transcribe audio and burn subtitle captions into video."""
    try:
        segments = transcribe_audio(audio_path)
    except Exception as e:
        print(f"  [captions] Whisper failed ({e}), skipping captions")
        import shutil
        shutil.copy2(video_path, out_path)
        return

    # Write SRT
    srt_path = video_path + ".srt"
    with open(srt_path, "w", encoding="utf-8") as f:
        for i, seg in enumerate(segments, 1):
            f.write(f"{i}\n")
            f.write(f"{_fmt_time(seg['start'])} --> {_fmt_time(seg['end'])}\n")
            f.write(f"{seg['text']}\n\n")

    # Font size scales with resolution
    font_size = max(36, int(height * 0.038))
    y_pos = int(height * 0.82)  # lower third

    # subtitles filter — white text with black outline
    srt_escaped = srt_path.replace("\\", "/").replace(":", "\\:")
    vf = (
        f"subtitles='{srt_escaped}':"
        f"force_style='FontName=Arial,FontSize={font_size},"
        f"PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
        f"BorderStyle=1,Outline=2,Shadow=0,"
        f"Alignment=2,MarginV={height - y_pos}'"
    )

    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-vf", vf,
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-c:a", "copy",
        out_path,
    ]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    except subprocess.CalledProcessError as e:
        print(f"  [captions] FFmpeg subtitle burn failed, copying without captions. stderr: {e.stderr[-200:]}")
        import shutil
        shutil.copy2(video_path, out_path)
    finally:
        if os.path.exists(srt_path):
            os.remove(srt_path)


def _fmt_time(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds % 1) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


# ── main assembly ─────────────────────────────────────────────────────────────

def assemble(
    scenes: list[dict],
    audio_paths: list[str],
    visual_dicts: list[dict],
    work_dir: str,
    fmt: str = "short",
    captions: bool = True,
) -> str:
    """
    Full assembly pipeline. Returns path to final.mp4.
    """
    spec = FORMAT_SPECS[fmt]
    W, H = spec["width"], spec["height"]
    clips_dir = os.path.join(work_dir, "clips")
    os.makedirs(clips_dir, exist_ok=True)

    print(f"[assemble] Building {len(scenes)} scene clips ({W}x{H})...")
    muxed_paths = []

    for i, (scene, audio_path, visual) in enumerate(zip(scenes, audio_paths, visual_dicts)):
        n = scene["scene_number"]
        duration = get_audio_duration(audio_path)
        print(f"  Scene {n}: {duration:.1f}s — {visual['type']}")

        vis_clip = os.path.join(clips_dir, f"vis_{n:02d}.mp4")
        muxed = os.path.join(clips_dir, f"muxed_{n:02d}.mp4")

        prepare_visual_clip(visual, duration, W, H, vis_clip)
        mux_video_audio(vis_clip, audio_path, muxed)
        muxed_paths.append(muxed)

    print("[assemble] Concatenating clips...")
    raw_video = os.path.join(work_dir, "raw.mp4")
    # concat also needs audio, re-encode to ensure compatibility
    _concat_with_audio(muxed_paths, raw_video)

    final_path = os.path.join(work_dir, "final.mp4")

    if captions:
        print("[assemble] Burning captions...")
        # Gather full audio for whisper
        full_audio = os.path.join(work_dir, "full_audio.mp3")
        _concat_audio(audio_paths, full_audio)
        burn_captions(raw_video, full_audio, final_path, W, H)
    else:
        import shutil
        shutil.copy2(raw_video, final_path)

    print(f"[assemble] Final video: {final_path}")
    return final_path


def _concat_with_audio(clip_paths: list[str], out_path: str) -> None:
    list_file = out_path + "_list.txt"
    with open(list_file, "w") as f:
        for p in clip_paths:
            f.write(f"file '{os.path.abspath(p)}'\n")
    cmd = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0", "-i", list_file,
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-c:a", "aac", "-b:a", "192k",
        out_path,
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.remove(list_file)


def _concat_audio(audio_paths: list[str], out_path: str) -> None:
    list_file = out_path + "_list.txt"
    with open(list_file, "w") as f:
        for p in audio_paths:
            f.write(f"file '{os.path.abspath(p)}'\n")
    cmd = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0", "-i", list_file,
        "-c:a", "libmp3lame", "-b:a", "128k",
        out_path,
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.remove(list_file)


if __name__ == "__main__":
    print("Run make.py to test full assembly.")

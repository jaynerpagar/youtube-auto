"""
Convert narration text to MP3 audio files.
Primary: edge-tts (free). Optional: ElevenLabs via env toggle.
"""
from __future__ import annotations
import os, asyncio
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

EDGE_TTS_VOICE = "en-US-ChristopherNeural"  # deep male voice, great for faceless


async def _edge_tts_async(text: str, out_path: str) -> None:
    import edge_tts
    communicate = edge_tts.Communicate(text, EDGE_TTS_VOICE)
    await communicate.save(out_path)


def synthesize_edge(text: str, out_path: str) -> None:
    asyncio.run(_edge_tts_async(text, out_path))


def synthesize_elevenlabs(text: str, out_path: str) -> None:
    import requests
    api_key = os.environ["ELEVENLABS_API_KEY"]
    voice_id = os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {"xi-api-key": api_key, "Content-Type": "application/json"}
    payload = {
        "text": text,
        "model_id": "eleven_monolingual_v1",
        "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
    }
    resp = requests.post(url, json=payload, headers=headers, timeout=30)
    resp.raise_for_status()
    with open(out_path, "wb") as f:
        f.write(resp.content)


def synthesize(text: str, out_path: str) -> str:
    """Render text to audio at out_path. Returns out_path."""
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)

    if os.getenv("ELEVENLABS_API_KEY"):
        try:
            print(f"    [voice] ElevenLabs → {Path(out_path).name}")
            synthesize_elevenlabs(text, out_path)
            return out_path
        except Exception as e:
            print(f"    [voice] ElevenLabs failed ({e}), falling back to edge-tts")

    print(f"    [voice] edge-tts → {Path(out_path).name}")
    synthesize_edge(text, out_path)
    return out_path


def generate_scene_audio(scenes: list[dict], work_dir: str) -> list[str]:
    """Generate one MP3 per scene. Returns list of file paths."""
    print(f"[voice] Generating audio for {len(scenes)} scenes...")
    audio_dir = os.path.join(work_dir, "audio")
    os.makedirs(audio_dir, exist_ok=True)
    paths = []
    for scene in scenes:
        n = scene["scene_number"]
        text = scene["narration"]
        out = os.path.join(audio_dir, f"scene_{n:02d}.mp3")
        synthesize(text, out)
        paths.append(out)
    print(f"[voice] Audio done: {len(paths)} files")
    return paths


if __name__ == "__main__":
    import sys
    text = sys.argv[1] if len(sys.argv) > 1 else "Welcome to today's video about building wealth."
    out = sys.argv[2] if len(sys.argv) > 2 else "/tmp/test_voice.mp3"
    synthesize(text, out)
    print(f"Saved to {out}")

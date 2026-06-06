"""
Fetch stock visuals per scene.
Priority: Pexels video → Pixabay video → Pixabay image → Pollinations AI image
"""
from __future__ import annotations
import os, time, hashlib, urllib.request
from pathlib import Path
from dotenv import load_dotenv
import requests

load_dotenv()


# ── Pexels ───────────────────────────────────────────────────────────────────

def fetch_pexels_video(query: str, out_path: str, orientation: str = "portrait") -> bool:
    api_key = os.getenv("PEXELS_API_KEY", "")
    if not api_key:
        return False
    try:
        url = "https://api.pexels.com/videos/search"
        params = {"query": query, "per_page": 5, "orientation": orientation, "size": "medium"}
        headers = {"Authorization": api_key}
        resp = requests.get(url, params=params, headers=headers, timeout=15)
        resp.raise_for_status()
        videos = resp.json().get("videos", [])
        if not videos:
            return False
        # pick first video that has an HD file
        for video in videos:
            files = video.get("video_files", [])
            files_sorted = sorted(files, key=lambda f: f.get("width", 0), reverse=True)
            for vf in files_sorted:
                link = vf.get("link", "")
                if link:
                    _download(link, out_path)
                    return True
    except Exception as e:
        print(f"      [visuals] Pexels failed: {e}")
    return False


# ── Pixabay ──────────────────────────────────────────────────────────────────

def fetch_pixabay_video(query: str, out_path: str, orientation: str = "vertical") -> bool:
    api_key = os.getenv("PIXABAY_API_KEY", "")
    if not api_key:
        return False
    try:
        url = "https://pixabay.com/api/videos/"
        params = {
            "key": api_key, "q": query, "per_page": 5,
            "video_type": "all", "orientation": orientation,
        }
        resp = requests.get(url, params=params, timeout=15)
        resp.raise_for_status()
        hits = resp.json().get("hits", [])
        if not hits:
            return False
        for hit in hits:
            videos = hit.get("videos", {})
            for quality in ["large", "medium", "small", "tiny"]:
                v = videos.get(quality, {})
                link = v.get("url", "")
                if link:
                    _download(link, out_path)
                    return True
    except Exception as e:
        print(f"      [visuals] Pixabay video failed: {e}")
    return False


def fetch_pixabay_image(query: str, out_path: str) -> bool:
    api_key = os.getenv("PIXABAY_API_KEY", "")
    if not api_key:
        return False
    try:
        url = "https://pixabay.com/api/"
        params = {"key": api_key, "q": query, "per_page": 5, "image_type": "photo", "orientation": "vertical"}
        resp = requests.get(url, params=params, timeout=15)
        resp.raise_for_status()
        hits = resp.json().get("hits", [])
        if hits:
            link = hits[0].get("largeImageURL", "")
            if link:
                _download(link, out_path)
                return True
    except Exception as e:
        print(f"      [visuals] Pixabay image failed: {e}")
    return False


# ── Pollinations AI (no key needed) ─────────────────────────────────────────

def fetch_pollinations_image(query: str, out_path: str, width: int = 1080, height: int = 1920) -> bool:
    try:
        # encode query for URL
        encoded = urllib.parse.quote(query)
        seed = int(hashlib.md5(query.encode()).hexdigest()[:8], 16) % 10000
        url = f"https://image.pollinations.ai/prompt/{encoded}?width={width}&height={height}&seed={seed}&nologo=true"
        _download(url, out_path, timeout=60)
        return True
    except Exception as e:
        print(f"      [visuals] Pollinations failed: {e}")
    return False


# ── helpers ──────────────────────────────────────────────────────────────────

def _download(url: str, out_path: str, timeout: int = 30) -> None:
    import urllib.parse
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    resp = requests.get(url, timeout=timeout, stream=True)
    resp.raise_for_status()
    with open(out_path, "wb") as f:
        for chunk in resp.iter_content(chunk_size=65536):
            f.write(chunk)


def fetch_visual_for_scene(
    scene: dict,
    work_dir: str,
    fmt: str = "short",
) -> dict:
    """
    Fetch the best visual for a scene.
    Returns dict with keys: path, type ('video' or 'image')
    """
    query = scene.get("visual_query", "abstract background")
    n = scene["scene_number"]
    orientation = "portrait" if fmt == "short" else "landscape"
    visuals_dir = os.path.join(work_dir, "visuals")
    os.makedirs(visuals_dir, exist_ok=True)

    # Try in priority order
    video_path = os.path.join(visuals_dir, f"scene_{n:02d}.mp4")
    image_path = os.path.join(visuals_dir, f"scene_{n:02d}.jpg")

    print(f"    [visuals] Scene {n}: '{query}'")

    if fetch_pexels_video(query, video_path, orientation):
        print(f"      → Pexels video")
        return {"path": video_path, "type": "video"}

    time.sleep(0.3)  # be polite to APIs

    if fetch_pixabay_video(query, video_path, orientation):
        print(f"      → Pixabay video")
        return {"path": video_path, "type": "video"}

    if fetch_pixabay_image(query, image_path):
        print(f"      → Pixabay image")
        return {"path": image_path, "type": "image"}

    w, h = (1080, 1920) if fmt == "short" else (1920, 1080)
    if fetch_pollinations_image(query, image_path, w, h):
        print(f"      → Pollinations AI image")
        return {"path": image_path, "type": "image"}

    # last resort: generate a solid color placeholder image
    print(f"      → Placeholder (all sources failed)")
    _make_placeholder(image_path, w, h, query)
    return {"path": image_path, "type": "image"}


def _make_placeholder(out_path: str, width: int, height: int, text: str) -> None:
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (width, height), color=(20, 20, 40))
    draw = ImageDraw.Draw(img)
    # wrap text
    words = text.split()
    lines, line = [], []
    for w in words:
        line.append(w)
        if len(" ".join(line)) > 30:
            lines.append(" ".join(line[:-1]))
            line = [w]
    if line:
        lines.append(" ".join(line))
    y = height // 2 - len(lines) * 30
    for ln in lines:
        x = width // 2
        draw.text((x, y), ln, fill=(200, 200, 200), anchor="mm")
        y += 60
    img.save(out_path)


def fetch_all_visuals(scenes: list[dict], work_dir: str, fmt: str = "short") -> list[dict]:
    """Returns list of visual dicts (path + type) per scene."""
    print(f"[visuals] Fetching visuals for {len(scenes)} scenes...")
    results = []
    for scene in scenes:
        visual = fetch_visual_for_scene(scene, work_dir, fmt)
        results.append(visual)
    print(f"[visuals] Done fetching visuals")
    return results


# needed for fetch_pollinations_image
import urllib.parse

if __name__ == "__main__":
    import sys, json
    query = sys.argv[1] if len(sys.argv) > 1 else "person counting money"
    out = sys.argv[2] if len(sys.argv) > 2 else "/tmp/test_visual.jpg"
    result = fetch_visual_for_scene({"scene_number": 1, "visual_query": query}, "/tmp/test_visuals")
    print(json.dumps(result))

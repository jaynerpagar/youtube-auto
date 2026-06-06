#!/usr/bin/env python3
"""
make.py — Faceless YouTube video generator
Usage:
    python make.py --niche "personal finance"
    python make.py --topic "5 money habits"
    python make.py --topic "5 money habits" --format long
    python make.py --topic "5 money habits" --no-captions
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Generate a faceless YouTube video ready for manual upload."
    )
    group = p.add_mutually_exclusive_group()
    group.add_argument("--topic", type=str, help="Force a specific video topic")
    group.add_argument("--niche", type=str, default="", help="Niche for auto topic discovery")
    p.add_argument(
        "--format",
        choices=["short", "long"],
        default="short",
        help="short=9:16 vertical (~45-60s), long=16:9 (4-8 min). Default: short",
    )
    p.add_argument(
        "--no-captions",
        action="store_true",
        dest="no_captions",
        help="Skip caption burning (faster)",
    )
    return p.parse_args()


def main() -> None:
    args = parse_args()
    start = time.time()

    # ── Output directory ──────────────────────────────────────────────────────
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    work_dir = os.path.join("output", ts)
    os.makedirs(work_dir, exist_ok=True)
    print(f"\n{'='*60}")
    print(f"  YouTube Auto — output/{ts}")
    print(f"{'='*60}\n")

    # ── Stage 1: Topic ────────────────────────────────────────────────────────
    print("STAGE 1/5 — Topic")
    if args.topic:
        topic = args.topic
        print(f"[topic] Using provided topic: '{topic}'")
    else:
        from modules.trends import discover_topic
        topic = discover_topic(args.niche)

    # ── Stage 2: Script ───────────────────────────────────────────────────────
    print("\nSTAGE 2/5 — Script")
    from modules.script import generate_script
    script = generate_script(topic, args.format)

    script_path = os.path.join(work_dir, "script.json")
    with open(script_path, "w", encoding="utf-8") as f:
        json.dump(script, f, indent=2, ensure_ascii=False)
    print(f"[script] Saved → {script_path}")

    scenes = script.get("scenes", [])
    if not scenes:
        print("ERROR: Script has no scenes. Aborting.")
        sys.exit(1)

    # ── Stage 3: Voice ────────────────────────────────────────────────────────
    print("\nSTAGE 3/5 — Voice")
    from modules.voice import generate_scene_audio
    audio_paths = generate_scene_audio(scenes, work_dir)

    # ── Stage 4: Visuals ──────────────────────────────────────────────────────
    print("\nSTAGE 4/5 — Visuals")
    from modules.visuals import fetch_all_visuals
    visual_dicts = fetch_all_visuals(scenes, work_dir, args.format)

    # ── Stage 5: Assemble ─────────────────────────────────────────────────────
    print("\nSTAGE 5/5 — Assemble")
    from modules.assemble import assemble
    final_video = assemble(
        scenes=scenes,
        audio_paths=audio_paths,
        visual_dicts=visual_dicts,
        work_dir=work_dir,
        fmt=args.format,
        captions=not args.no_captions,
    )

    # ── Write metadata ────────────────────────────────────────────────────────
    meta_path = os.path.join(work_dir, "metadata.txt")
    with open(meta_path, "w", encoding="utf-8") as f:
        f.write(f"TITLE\n{'─'*60}\n{script.get('title', topic)}\n\n")
        f.write(f"DESCRIPTION\n{'─'*60}\n{script.get('description', '')}\n\n")
        tags = script.get("tags", [])
        f.write(f"TAGS\n{'─'*60}\n{', '.join(tags)}\n")
    print(f"\n[meta] Saved → {meta_path}")

    elapsed = time.time() - start
    print(f"\n{'='*60}")
    print(f"  DONE in {elapsed:.0f}s")
    print(f"  Video  : {final_video}")
    print(f"  Meta   : {meta_path}")
    print(f"  Script : {script_path}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()

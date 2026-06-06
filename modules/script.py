"""
Generate a JSON video script from a topic using Groq (or Anthropic fallback).
"""
from __future__ import annotations
import os, json, re
from dotenv import load_dotenv

load_dotenv()

SHORT_SCENE_COUNT = (8, 12)
LONG_SCENE_COUNT = (12, 20)

SYSTEM_PROMPT = """You are an expert YouTube scriptwriter for faceless video channels.
You write engaging, retention-optimized scripts.
You ALWAYS respond with ONLY valid JSON — no markdown, no explanation, no code fences."""

def _build_user_prompt(topic: str, fmt: str) -> str:
    n_min, n_max = SHORT_SCENE_COUNT if fmt == "short" else LONG_SCENE_COUNT
    duration = "45-60 seconds" if fmt == "short" else "4-8 minutes"
    return f"""Create a faceless YouTube video script about: "{topic}"

Format: {fmt} ({duration} total)
Number of scenes: between {n_min} and {n_max}

Return ONLY this JSON structure (no markdown, no extra text):
{{
  "title": "Compelling YouTube title (max 70 chars)",
  "hook": "First 5-second hook sentence to grab attention",
  "scenes": [
    {{
      "scene_number": 1,
      "narration": "What the voiceover says for this scene (2-4 sentences)",
      "visual_query": "Short descriptive search query for stock video/image (e.g. 'person counting money desk')"
    }}
  ],
  "description": "YouTube description (150-200 words, SEO-optimized, include call to action)",
  "tags": ["tag1", "tag2", "tag3", "tag4", "tag5", "tag6", "tag7", "tag8"]
}}"""


def _strip_json_fences(text: str) -> str:
    text = text.strip()
    # Remove ```json ... ``` or ``` ... ```
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def generate_with_groq(topic: str, fmt: str) -> dict:
    from groq import Groq
    print("  [script] Using Groq (llama-3.3-70b-versatile)...")
    client = Groq(api_key=os.environ["GROQ_API_KEY"])
    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": _build_user_prompt(topic, fmt)},
        ],
        temperature=0.7,
        max_tokens=4096,
    )
    raw = response.choices[0].message.content
    return json.loads(_strip_json_fences(raw))


def generate_with_anthropic(topic: str, fmt: str) -> dict:
    import anthropic
    print("  [script] Using Anthropic (claude-3-5-haiku-latest) as fallback...")
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=4096,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": _build_user_prompt(topic, fmt)}],
    )
    raw = response.content[0].text
    return json.loads(_strip_json_fences(raw))


def generate_script(topic: str, fmt: str = "short") -> dict:
    """Generate a script dict for the given topic and format."""
    print(f"[script] Generating script for: '{topic}' (format={fmt})")
    errors = []

    if os.getenv("GROQ_API_KEY"):
        try:
            script = generate_with_groq(topic, fmt)
            print(f"[script] Script ready: '{script.get('title', topic)}' — {len(script.get('scenes', []))} scenes")
            return script
        except Exception as e:
            errors.append(f"Groq: {e}")
            print(f"  [script] Groq failed: {e}")

    if os.getenv("ANTHROPIC_API_KEY"):
        try:
            script = generate_with_anthropic(topic, fmt)
            print(f"[script] Script ready: '{script.get('title', topic)}' — {len(script.get('scenes', []))} scenes")
            return script
        except Exception as e:
            errors.append(f"Anthropic: {e}")
            print(f"  [script] Anthropic failed: {e}")

    raise RuntimeError(f"All LLM providers failed: {'; '.join(errors)}\nSet GROQ_API_KEY or ANTHROPIC_API_KEY in .env")


if __name__ == "__main__":
    import sys, json
    topic = sys.argv[1] if len(sys.argv) > 1 else "5 money habits that changed my life"
    fmt = sys.argv[2] if len(sys.argv) > 2 else "short"
    result = generate_script(topic, fmt)
    print(json.dumps(result, indent=2))

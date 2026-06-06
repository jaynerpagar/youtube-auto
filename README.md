# YouTube Auto — Faceless Video Generator

One command → finished MP4 + metadata, ready for manual YouTube upload.

## Prerequisites

### 1. FFmpeg
**macOS:**
```bash
brew install ffmpeg
```
**Ubuntu/Debian:**
```bash
sudo apt update && sudo apt install ffmpeg
```
**Windows:** Download from https://ffmpeg.org/download.html and add to PATH.

### 2. Python 3.10+
```bash
python --version  # must be 3.10+
```

### 3. Install Python dependencies
```bash
pip install -r requirements.txt
```

> **Note:** `openai-whisper` requires PyTorch. If `pip install` doesn't pull it automatically:
> ```bash
> pip install torch --index-url https://download.pytorch.org/whl/cpu
> ```

---

## API Keys (all free)

Copy `.env.example` to `.env` and fill in:

| Key | Where to get it | Required? |
|-----|----------------|-----------|
| `GROQ_API_KEY` | https://console.groq.com/ — free tier, generous limits | **Yes** (or Anthropic) |
| `ANTHROPIC_API_KEY` | https://console.anthropic.com/ | Fallback if no Groq |
| `PEXELS_API_KEY` | https://www.pexels.com/api/ — free, 200 req/hr | Recommended |
| `PIXABAY_API_KEY` | https://pixabay.com/api/docs/ — free | Recommended |
| `ELEVENLABS_API_KEY` | https://elevenlabs.io — free tier 10k chars/mo | Optional |
| `YOUTUBE_API_KEY` | https://console.cloud.google.com — for trend discovery only, NOT upload | Optional |

Minimum working setup: `GROQ_API_KEY` + `PEXELS_API_KEY`.

```bash
cp .env.example .env
# edit .env with your keys
```

---

## Usage

```bash
# Auto-discover a trending topic in a niche
python make.py --niche "personal finance"

# Force a specific topic (short vertical video, default)
python make.py --topic "5 money habits that changed my life"

# Long 16:9 video (4-8 min)
python make.py --topic "Complete guide to budgeting" --format long

# Skip captions (faster)
python make.py --topic "5 money habits" --no-captions
```

### Quick test (no internet needed for visuals)
```bash
python make.py --topic "test video" --no-captions
```

---

## Output

Each run creates `output/<timestamp>/`:

```
output/20250101_120000/
├── final.mp4       ← upload this to YouTube
├── metadata.txt    ← copy/paste title, description, tags
└── script.json     ← raw script for review/edits
```

---

## Format specs

| Format | Resolution | Duration | Scenes |
|--------|-----------|----------|--------|
| short (default) | 1080×1920 (9:16) | ~45–60s | 8–12 |
| long | 1920×1080 (16:9) | 4–8 min | 12–20 |

- 30 fps, libx264 video, AAC audio
- Each scene clip duration = narration audio length
- Short clips are looped; long clips are trimmed
- Captions: white text, black outline, lower-third position

---

## Pipeline

```
trend/topic
    └─► script.py   (Groq → Anthropic fallback) → script.json
    └─► voice.py    (edge-tts → ElevenLabs opt.) → audio per scene
    └─► visuals.py  (Pexels → Pixabay → Pollinations AI) → video/image per scene
    └─► assemble.py (FFmpeg: resize+crop+loop+mux+concat) → raw.mp4
    └─► assemble.py (Whisper → SRT → FFmpeg burn) → final.mp4
```

---

## Test individual modules

```bash
# Trend discovery
python modules/trends.py "fitness"

# Script generation
python modules/script.py "5 morning habits"

# Voice synthesis
python modules/voice.py "This is a test sentence." /tmp/test.mp3

# Visual fetch
python modules/visuals.py "person exercising gym"
```

---

## Troubleshooting

**`ffmpeg not found`** — Install FFmpeg (see above) and ensure it's on PATH.

**`No module named 'whisper'`** — Run `pip install openai-whisper`.

**Captions burn fails** — Your FFmpeg may lack subtitle support. Run `--no-captions` and add captions manually on YouTube.

**All visuals are placeholders** — Add `PEXELS_API_KEY` and `PIXABAY_API_KEY` to `.env`.

**LLM returns non-JSON** — This is rare; the code strips markdown fences and retries. If it persists, check your API key quota.

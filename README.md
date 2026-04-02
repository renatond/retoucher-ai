# Retoucher AI

AI-powered photo retouch analysis that combines **Gemini** (scene understanding) with **Moondream 3** (precise coordinate detection) to produce actionable, spatially-accurate retouching reports.

Upload a photo, pick a retouch type (skin, astrophotography, or landscape), and get back a structured report with exact pixel locations for every issue — ready to guide your Photoshop workflow.

![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.135-009688)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

### Skin Analysis
![Skin analysis results](docs/examples/06-results-skin.png)

### Landscape Analysis
![Landscape analysis results](docs/examples/05-results-landscape.png)

---

## How It Works

```
Photo ──> Gemini (analysis + tool calls) ──> Moondream 3 (coordinate detection) ──> Structured JSON report
```

1. **Gemini** receives the image and a domain-specific prompt (skin / astro / landscape). It identifies issues and calls the `locate_point` tool for each one.
2. **Moondream 3** (running locally on GPU, via cloud API, or via fal.ai) receives each query and returns precise normalized coordinates.
3. The API merges both into a final report with pixel-accurate `x_point` / `y_point` for every issue.
4. The web frontend renders the photo with interactive overlay points and a filterable report panel.

## Features

- **Three retouch domains** — Skin, astrophotography, and landscape, each with expert-level prompts
- **Three Moondream backends** — Local GPU, Moondream cloud API, or fal.ai
- **Precise spatial analysis** — Every issue is pinpointed to exact pixel coordinates
- **Interactive frontend** — Points overlay on the image, hover to highlight the matching report card, filter by priority
- **Structured JSON output** — Clean Pydantic schema, easy to integrate with other tools
- **Fallback pipeline** — If the agent skips a tool call, the API fills coordinates automatically

## Quick Start

### Prerequisites

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) package manager
- NVIDIA GPU with CUDA 12.6+ (for local Moondream backend)
- Google API key (for Gemini)
- HuggingFace token (for model download)

### Setup

```bash
# Clone
git clone https://github.com/renatond/retoucher-ai.git
cd retoucher-ai

# Create env and install
uv sync

# Configure
cp .env.example .env
# Edit .env with your API keys
```

### Run

```bash
uvicorn retoucher.app:app --reload --port 8001
```

Open http://localhost:8001 in your browser.

### API Usage

```bash
curl -X POST http://localhost:8001/analyze \
  -F "image=@photo.jpg" \
  -F "backend=local" \
  -F "prompt_type=skin"
```

Response:

```json
{
  "report": [
    {
      "description": "Excessive shine on the forehead",
      "relevance": "Recommended",
      "photoshop_techniques": ["Dodge & Burn (Burn in midtones)"],
      "query": "bright shine on forehead",
      "x_point": 359,
      "y_point": 179
    }
  ]
}
```

## Project Structure

```
retoucher-ai/
├── src/retoucher/          # Python package
│   ├── app.py              # FastAPI server
│   ├── agent.py            # Gemini agent factory
│   ├── vision.py           # VisionLocator (Moondream 3 backends)
│   ├── models.py           # Pydantic schemas
│   └── parsing.py          # LLM response parsing
├── prompts/                # Domain-specific analysis prompts
│   ├── skin.md
│   ├── astro.md
│   └── landscape.md
├── static/                 # Frontend (HTML + JS + Tailwind)
│   └── index.html
├── pyproject.toml
├── .env.example
└── docs/
    └── USER_GUIDE.md
```

## Configuration

| Variable | Required | Description |
|---|---|---|
| `GOOGLE_API_KEY` | Yes | Gemini API key |
| `HF_TOKEN` | Yes | HuggingFace token for model download |
| `GEMINI_MODEL` | No | Override Gemini model (default: `gemini-2.5-flash`) |
| `MOONDREAM_API_KEY` | No | For Moondream cloud backend |
| `FAL_KEY` | No | For fal.ai backend |
| `OPENROUTER_API_KEY` | No | For OpenRouter LLM alternative |

## Moondream Backends

| Backend | Flag | Requires | Latency | Cost |
|---|---|---|---|---|
| **Local GPU** | `local` | NVIDIA GPU + CUDA | ~2s/point | Free |
| **Moondream API** | `api` | `MOONDREAM_API_KEY` | ~1s/point | Pay-per-use |
| **fal.ai** | `fal` | `FAL_KEY` | ~1-3s/point | Pay-per-use |

## Tech Stack

- **Gemini** — Multimodal LLM for scene analysis and tool orchestration
- **Moondream 3** — Vision model for precise coordinate detection
- **Agno** — Agent framework with tool calling
- **FastAPI** — API server
- **Tailwind CSS** — Frontend styling

## License

MIT

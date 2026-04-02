# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

AI-powered photo retouch analysis combining **Gemini** (multimodal LLM via Agno agent framework) with **Moondream 3** (vision model for precise coordinate detection). Three domains: skin, astrophotography, landscape.

## Commands

```bash
# Install
uv sync

# Run server
uvicorn retoucher.app:app --reload --port 8001

# Lint
ruff check src/

# Test API (requires server running + test image at images/img1.jpeg)
python test_api.py              # defaults: backend=local, prompt_type=skin
python test_api.py api astro    # specify backend and prompt type
```

## Architecture

```
src/retoucher/
  app.py        — FastAPI server, /analyze endpoint, serves frontend
  agent.py      — Gemini agent factory via Agno, VisionLocator caching
  vision.py     — VisionLocator Toolkit (local GPU / Moondream API / fal.ai)
  models.py     — Pydantic schemas (AgentReportItem → ReportItem → AnalysisResponse)
  parsing.py    — LLM raw text → structured JSON parsing
prompts/        — Domain-specific analysis prompts (skin.md, astro.md, landscape.md, skin_pt.md)
static/         — Frontend (single-page HTML + Tailwind CDN, served by FastAPI)
```

**Pipeline:** Image → Gemini agent (analysis + `locate_point` tool calls) → Moondream 3 (coordinates) → JSON report

**Two-phase model split:**
1. `AgentReportItem` / `AgentAnalysisSchema` — what the LLM returns (no coordinates)
2. `ReportItem` / `AnalysisResponse` — final output with coordinates filled by VisionLocator

**Coordinate fallback chain** (in `app.py`): if the agent didn't call tools for an item, the API tries `locate_point` → `detect_region` center → leaves as `None`.

## Key Design Decisions

- Gemini does NOT support tool calling + JSON response mode together. The prompt instructs JSON output in text, then `parsing.py` extracts it with regex + Pydantic validation.
- `VisionLocator` extends `agno.tools.Toolkit`, exposing `locate_point`, `locate_points`, and `detect_region` as agent-callable tools. Backends are initialized eagerly in `__init__`, but locator instances are cached per backend in `agent.py`.
- Moondream returns normalized (0-1) coordinates; `VisionLocator` converts to pixel coordinates using the image dimensions.
- Prompts use `{img_path}` placeholder, replaced at runtime in `app.py`.
- `GEMINI_MODEL` env var overrides the default model (`gemini-2.5-flash`).
- Uploaded files are saved to `uploads/`, processed, then deleted in a `finally` block.

## Environment

- Requires `.env` with `GOOGLE_API_KEY` and `HF_TOKEN` at minimum (see `.env.example`).
- Optional: `MOONDREAM_API_KEY` (api backend), `FAL_KEY` (fal backend), `OPENROUTER_API_KEY`, `GEMINI_MODEL`.
- CUDA GPU required for `local` Moondream backend.
- `torch` is pulled from the PyTorch CUDA 12.6 index via `[tool.uv.sources]`.
- Ruff configured: line-length 100, target py311, select E/F/I/W.

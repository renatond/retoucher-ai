"""
FastAPI application — serves the analysis API and the frontend.

Run:
    uvicorn retoucher.app:app --reload --port 8001
"""

import json
import shutil
import traceback
import uuid
from pathlib import Path

from agno.media import Image as AgnoImage
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from retoucher.agent import get_agent, get_locator
from retoucher.models import AnalysisResponse, ReportItem
from retoucher.parsing import parse_agent_response

load_dotenv()

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent.parent  # repo root
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)
STATIC_DIR = BASE_DIR / "static"
PROMPTS_DIR = BASE_DIR / "prompts"

# ---------------------------------------------------------------------------
# Prompts (loaded once, cached)
# ---------------------------------------------------------------------------

PROMPTS: dict[str, str] = {}
for p in PROMPTS_DIR.glob("*.md"):
    key = p.stem.split("_")[0]  # skin_pt.md -> skin (skip duplicates)
    if key not in PROMPTS:
        PROMPTS[key] = p.read_text(encoding="utf-8")

# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Retoucher AI",
    description="AI-powered photo retouch analysis using Gemini + Moondream 3.",
    version="0.1.0",
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
async def index():
    """Serve the frontend."""
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.post("/analyze", response_model=AnalysisResponse)
async def analyze(
    image: UploadFile = File(...),
    backend: str = Form("local"),
    prompt_type: str = Form("skin"),
):
    """Upload a photo and receive a structured retouch analysis.

    - **backend**: ``local`` (GPU), ``api`` (Moondream cloud), or ``fal`` (fal.ai)
    - **prompt_type**: ``skin``, ``astro``, or ``landscape``
    """
    ext = Path(image.filename).suffix or ".png"
    filepath = UPLOAD_DIR / f"{uuid.uuid4().hex}{ext}"

    with open(filepath, "wb") as f:
        shutil.copyfileobj(image.file, f)

    response = None
    try:
        locator = get_locator(backend)
        agent = get_agent(locator)

        base_prompt = PROMPTS.get(prompt_type, PROMPTS["skin"])
        prompt = base_prompt.replace("{img_path}", str(filepath))

        print(f"\n[API] Analyze — backend={backend}, prompt={prompt_type}")

        # Step 1 — Agent analyses the image (may call VisionLocator tools)
        response = agent.run(prompt, images=[AgnoImage(filepath=str(filepath))])

        raw = str(response.content)
        print(f"\n{'=' * 60}\n[AGENT] Response:\n{'=' * 60}\n{raw}\n{'=' * 60}\n")

        analysis = parse_agent_response(raw)

        # Step 2 — Fill missing coordinates via fallback
        report: list[ReportItem] = []
        img = str(filepath)

        print(f"[REPORT] Processing {len(analysis.report)} items:")
        for i, item in enumerate(analysis.report):
            x, y = item.x_point, item.y_point
            source = "agent" if x is not None and y is not None else None

            if x is None or y is None:
                try:
                    r = json.loads(locator.locate_point(img, item.query))
                    if "error" not in r:
                        x, y, source = r["x"], r["y"], "fallback:locate_point"
                except Exception as e:
                    print(f"  [WARN] locate_point('{item.query}'): {e}")

            if x is None or y is None:
                try:
                    r = json.loads(locator.detect_region(img, item.query))
                    if "error" not in r and r["count"] > 0:
                        reg = r["regions"][0]
                        x = reg["x"] + reg["width"] // 2
                        y = reg["y"] + reg["height"] // 2
                        source = "fallback:detect_region"
                except Exception as e:
                    print(f"  [WARN] detect_region('{item.query}'): {e}")

            print(f"  [{i + 1}] '{item.query}' -> ({x}, {y}) [{source or 'NONE'}]")
            report.append(ReportItem(
                description=item.description, relevance=item.relevance,
                photoshop_techniques=item.photoshop_techniques,
                query=item.query, x_point=x, y_point=y,
            ))

        return AnalysisResponse(report=report)

    except Exception as e:
        traceback.print_exc()
        return JSONResponse(status_code=500, content={
            "error": str(e), "type": type(e).__name__,
            "raw_response": str(response.content)[:2000] if response else None,
        })
    finally:
        filepath.unlink(missing_ok=True)

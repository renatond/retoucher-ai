# User Guide

## Getting Started

### 1. Installation

Make sure you have Python 3.11+ and [uv](https://docs.astral.sh/uv/) installed.

```bash
git clone https://github.com/renatond/retoucher-ai.git
cd retoucher-ai
uv sync
```

> **Note:** The first run downloads the Moondream 3 model (~4 GB) to `~/.cache/huggingface/hub/`. This only happens once.

### 2. API Keys

Copy the example env file and add your keys:

```bash
cp .env.example .env
```

**Minimum required keys:**

| Key | Where to get it |
|---|---|
| `GOOGLE_API_KEY` | [Google AI Studio](https://aistudio.google.com/apikey) |
| `HF_TOKEN` | [HuggingFace Settings](https://huggingface.co/settings/tokens) |

**Optional keys** (only needed if you use cloud Moondream backends):

| Key | Where to get it |
|---|---|
| `MOONDREAM_API_KEY` | [Moondream Console](https://console.moondream.ai/) |
| `FAL_KEY` | [fal.ai Dashboard](https://fal.ai/dashboard/keys) |

### 3. Start the Server

```bash
uvicorn retoucher.app:app --reload --port 8001
```

Open **http://localhost:8001** in your browser.

---

## Using the Web Interface

![Home screen](examples/01-home.png)

### Step 1: Choose Retouch Type

Select the type of photo you're analyzing:

- **Skin** — Portraits, beauty, headshots. Analyzes pores, blemishes, wrinkles, dark circles, shine, skin tone.
- **Astro** — Night sky, Milky Way, deep-sky. Analyzes noise, star shapes, light pollution, nebula detail.
- **Landscape** — Nature, seascapes, mountains. Analyzes exposure, sky highlights, shadow detail, haze, color.

### Step 2: Upload Your Photo

![Upload screen](examples/02-upload-skin.png)

Drag and drop an image onto the upload zone, or click to browse. Supports PNG and JPG up to 20 MB.

### Step 3: Choose Processing Source

Select where Moondream 3 runs for coordinate detection:

| Option | When to use |
|---|---|
| **Local GPU** | You have an NVIDIA GPU. Fastest, free, no API key needed. |
| **Moondream API** | No GPU available. Requires `MOONDREAM_API_KEY`. |
| **fal.ai** | No GPU, prefer fal.ai. Requires `FAL_KEY`. |

### Step 4: Analyze

Click **Analyze Photo**. The process takes 30-90 seconds depending on the image and model.

![Analyzing](examples/04-analyzing.png)

### Step 5: Review Results

![Results — landscape](examples/05-results-landscape.png)

![Results — skin](examples/06-results-skin.png)

The results screen shows:

- **Left panel** — Your photo with colored overlay points marking each issue
  - Red = Essential (must fix)
  - Yellow = Recommended (improves quality)
  - Green = Optional (fine refinement)
- **Right panel** — Scrollable list of report cards with descriptions and Photoshop techniques
- **Hover interaction** — Hover a point to highlight the matching card; hover a card to enlarge the matching point
- **Filter** — Click the priority pills (e.g. "3 Recommended") at the top right to show/hide issues by priority

---

## Using the API Directly

### Endpoint

```
POST /analyze
```

### Parameters (multipart form)

| Field | Type | Default | Description |
|---|---|---|---|
| `image` | file | required | The photo to analyze |
| `backend` | string | `"local"` | Moondream backend: `local`, `api`, or `fal` |
| `prompt_type` | string | `"skin"` | Analysis type: `skin`, `astro`, or `landscape` |

### Example

```bash
curl -X POST http://localhost:8001/analyze \
  -F "image=@portrait.jpg" \
  -F "backend=local" \
  -F "prompt_type=skin"
```

### Response Schema

```json
{
  "report": [
    {
      "description": "string — what the issue is",
      "relevance": "Essential | Recommended | Optional",
      "photoshop_techniques": ["string — Photoshop technique name"],
      "query": "string — the English query sent to Moondream",
      "x_point": 412,
      "y_point": 305
    }
  ]
}
```

- `x_point` / `y_point` are pixel coordinates relative to the original image dimensions.
- `null` coordinates mean neither locate_point nor detect_region could find the element.

### Integration Example (Python)

```python
import httpx

with open("photo.jpg", "rb") as f:
    response = httpx.post(
        "http://localhost:8001/analyze",
        files={"image": ("photo.jpg", f, "image/jpeg")},
        data={"backend": "local", "prompt_type": "skin"},
        timeout=300,
    )

data = response.json()
for item in data["report"]:
    print(f"[{item['relevance']}] {item['description']}")
    print(f"  Location: ({item['x_point']}, {item['y_point']})")
    print(f"  Techniques: {', '.join(item['photoshop_techniques'])}")
```

---

## Adding Custom Prompts

Create a new `.md` file in the `prompts/` directory. The file must include:

1. `IMG_PATH: {img_path}` — so the agent knows the image path for tool calls
2. A `CRITICAL: Output Format` section with the JSON schema (copy from `skin.md`)
3. Instructions to call `locate_point` for every issue

The filename (minus extension) becomes the `prompt_type` value. For example, `prompts/product.md` is used with `prompt_type=product`.

---

## Troubleshooting

| Problem | Solution |
|---|---|
| `CUDA out of memory` | Close other GPU processes, or use `api` / `fal` backend |
| `Rate limit error` from Gemini | Wait 60s and retry, or switch to a different model via `GEMINI_MODEL` |
| Points placed incorrectly | Moondream works best with short, specific English queries. Check the `query` field in the response. |
| `No endpoints found` (OpenRouter) | The free model may be rate-limited. Try a different model or wait. |
| Slow first request | The Moondream model loads on first use (~20-30s). Subsequent requests are fast. |
| `HF_TOKEN` errors | Ensure your token has read access and is set in `.env` |

---

## Architecture Overview

```
┌─────────────┐     ┌──────────────┐     ┌────────────────┐
│   Frontend   │────>│   FastAPI     │────>│  Gemini Agent  │
│  (Browser)   │<────│   /analyze    │<────│  (Analysis)    │
└─────────────┘     └──────┬───────┘     └───────┬────────┘
                           │                     │ tool calls
                           │              ┌──────▼────────┐
                           │              │ VisionLocator  │
                           │              │  (Moondream 3) │
                           │              └──────┬────────┘
                           │                     │
                           │              ┌──────▼────────┐
                           │              │  local | api   │
                           │              │    | fal       │
                           └──────────────┴───────────────┘
```

1. The **frontend** uploads an image and parameters to `/analyze`.
2. **FastAPI** saves the file, builds the prompt, and runs the **Gemini agent**.
3. Gemini analyzes the image and calls **VisionLocator** tools to get coordinates.
4. If any coordinates are missing, the API runs a **fallback** pipeline (locate_point -> detect_region).
5. The structured **JSON response** is returned to the frontend and rendered as an interactive overlay.

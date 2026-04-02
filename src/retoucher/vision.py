"""
Vision Locator — Moondream 3 powered coordinate detection.

Supports three processing backends:
  - local:  GPU inference via HuggingFace Transformers (default)
  - api:    Moondream cloud API (requires MOONDREAM_API_KEY)
  - fal:    fal.ai hosted inference (requires FAL_KEY)
"""

import json
import os

from PIL import Image

from agno.tools import Toolkit


class VisionLocator(Toolkit):
    """Agno Toolkit that locates visual elements in images using Moondream 3.

    Args:
        backend: ``"local"`` (GPU), ``"api"`` (Moondream cloud), or ``"fal"`` (fal.ai).
    """

    def __init__(self, backend: str = "local"):
        super().__init__(
            name="vision_locator",
            tools=[self.locate_point, self.locate_points, self.detect_region],
            instructions=(
                "Use these tools whenever you need precise pixel coordinates "
                "for elements in a photograph. Always call a locator tool before "
                "specifying coordinates for retouching — never guess positions."
            ),
            add_instructions=True,
        )
        self._backend = backend
        self._model = None

        if backend == "local":
            self._init_local()
        elif backend == "api":
            self._init_api()
        elif backend == "fal":
            self._init_fal()
        else:
            raise ValueError(f"Unknown backend: {backend!r}. Use 'local', 'api', or 'fal'.")

        print(f"[MOONDREAM] Initialized with backend: {backend}")

    # ------------------------------------------------------------------
    # Backend initialization
    # ------------------------------------------------------------------

    def _init_local(self):
        import torch
        from transformers import AutoModelForCausalLM

        self._model = AutoModelForCausalLM.from_pretrained(
            "moondream/moondream3-preview",
            trust_remote_code=True,
            dtype=torch.bfloat16,
            device_map={"": "cuda"},
        )
        self._model.compile()

    def _init_api(self):
        import moondream as md

        api_key = os.getenv("MOONDREAM_API_KEY")
        if not api_key:
            raise RuntimeError("MOONDREAM_API_KEY is not set in .env")
        self._model = md.vl(api_key=api_key)

    def _init_fal(self):
        import fal_client  # noqa: F401

        if not os.getenv("FAL_KEY"):
            raise RuntimeError("FAL_KEY is not set in .env")
        self._fal = fal_client

    # ------------------------------------------------------------------
    # Internal dispatch
    # ------------------------------------------------------------------

    def _point(self, image_path: str, element: str) -> list[dict]:
        """Return list of ``{"x": float, "y": float}`` (normalized 0-1)."""
        if self._backend in ("local", "api"):
            image = Image.open(image_path)
            result = self._model.point(image=image, object=element)
            return result.get("points", [])

        # fal backend
        image_url = self._fal.upload_file(image_path)
        result = self._fal.subscribe(
            "fal-ai/moondream3-preview/point",
            arguments={"image_url": image_url, "object": element},
        )
        return result.get("points", [])

    def _detect(self, image_path: str, element: str) -> list[dict]:
        """Return list of ``{"x_min", "y_min", "x_max", "y_max"}`` (normalized 0-1)."""
        if self._backend in ("local", "api"):
            image = Image.open(image_path)
            result = self._model.detect(image=image, object=element)
            return result.get("objects", [])

        image_url = self._fal.upload_file(image_path)
        result = self._fal.subscribe(
            "fal-ai/moondream3-preview/detect",
            arguments={"image_url": image_url, "object": element},
        )
        return result.get("objects", [])

    # ------------------------------------------------------------------
    # Public tools (exposed to the agent)
    # ------------------------------------------------------------------

    def locate_point(self, image_path: str, element: str) -> str:
        """Find the single best (x, y) pixel coordinate for an element.

        Args:
            image_path (str): Absolute path to the image file.
            element (str): Natural-language description of what to find.

        Returns:
            str: JSON with pixel coordinates and image dimensions.
        """
        image = Image.open(image_path)
        w, h = image.size
        points = self._point(image_path, element)

        if not points:
            print(f"[MOONDREAM:{self._backend}] locate_point('{element}') -> NO POINTS FOUND")
            return json.dumps({"error": f"Could not locate '{element}' in the image."})

        pt = points[0]
        x_px, y_px = round(pt["x"] * w), round(pt["y"] * h)
        print(
            f"[MOONDREAM:{self._backend}] locate_point('{element}') "
            f"-> x={x_px}, y={y_px} (norm: {pt['x']:.4f}, {pt['y']:.4f}) [img: {w}x{h}]"
        )
        return json.dumps({
            "x": x_px, "y": y_px,
            "x_normalized": pt["x"], "y_normalized": pt["y"],
            "image_width": w, "image_height": h,
        })

    def locate_points(self, image_path: str, element: str) -> str:
        """Find ALL occurrences of an element and return their pixel coordinates.

        Args:
            image_path (str): Absolute path to the image file.
            element (str): Natural-language description of what to find.

        Returns:
            str: JSON with a list of pixel coordinates.
        """
        image = Image.open(image_path)
        w, h = image.size
        points = self._point(image_path, element)

        if not points:
            return json.dumps({"error": f"Could not locate '{element}' in the image."})

        pixel_points = [
            {"x": round(pt["x"] * w), "y": round(pt["y"] * h),
             "x_normalized": pt["x"], "y_normalized": pt["y"]}
            for pt in points
        ]
        return json.dumps({"points": pixel_points, "count": len(pixel_points),
                           "image_width": w, "image_height": h})

    def detect_region(self, image_path: str, element: str) -> str:
        """Detect a bounding-box region around an element.

        Args:
            image_path (str): Absolute path to the image file.
            element (str): Natural-language description of the region.

        Returns:
            str: JSON with bounding boxes in pixel coordinates.
        """
        image = Image.open(image_path)
        w, h = image.size
        objects = self._detect(image_path, element)

        if not objects:
            print(f"[MOONDREAM:{self._backend}] detect_region('{element}') -> NO REGIONS FOUND")
            return json.dumps({"error": f"Could not detect '{element}' in the image."})

        regions = [
            {
                "x": round(obj["x_min"] * w), "y": round(obj["y_min"] * h),
                "width": round((obj["x_max"] - obj["x_min"]) * w),
                "height": round((obj["y_max"] - obj["y_min"]) * h),
                "x_min_normalized": obj["x_min"], "y_min_normalized": obj["y_min"],
                "x_max_normalized": obj["x_max"], "y_max_normalized": obj["y_max"],
            }
            for obj in objects
        ]
        return json.dumps({"regions": regions, "count": len(regions),
                           "image_width": w, "image_height": h})

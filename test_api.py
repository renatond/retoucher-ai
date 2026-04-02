"""Quick test for the /analyze endpoint. Run while uvicorn is up."""

import json
import sys

import httpx

API_URL = "http://localhost:8001/analyze"
IMAGE_PATH = "images/img1.jpeg"


def test_analyze(backend="local", prompt_type="skin"):
    print(f"POST {API_URL}")
    print(f"Image: {IMAGE_PATH} | Backend: {backend} | Type: {prompt_type}\n")

    try:
        with open(IMAGE_PATH, "rb") as f:
            response = httpx.post(
                API_URL,
                files={"image": (IMAGE_PATH, f, "image/jpeg")},
                data={"backend": backend, "prompt_type": prompt_type},
                timeout=300,
            )
    except httpx.ConnectError:
        print("FAIL - Could not connect. Is the server running?")
        sys.exit(1)
    except httpx.ReadTimeout:
        print("FAIL - Request timed out (300s).")
        sys.exit(1)

    print(f"Status: {response.status_code}")
    print(f"Content-Type: {response.headers.get('content-type', 'N/A')}\n")

    if response.status_code != 200:
        print(f"FAIL - Expected 200, got {response.status_code}")
        print(f"Response body:\n{response.text}")
        sys.exit(1)

    try:
        data = response.json()
    except json.JSONDecodeError:
        print("FAIL - Response is not valid JSON")
        print(f"Raw response:\n{response.text[:500]}")
        sys.exit(1)

    if "report" not in data:
        print(f"FAIL - Missing 'report' key. Keys found: {list(data.keys())}")
        sys.exit(1)

    report = data["report"]
    if not isinstance(report, list) or len(report) == 0:
        print(f"FAIL - 'report' should be a non-empty list, got {len(report) if isinstance(report, list) else type(report).__name__}")
        sys.exit(1)

    required_fields = {"description", "relevance", "photoshop_techniques", "query", "x_point", "y_point"}
    valid_relevance = {"Essential", "Recommended", "Optional"}

    for i, item in enumerate(report):
        missing = required_fields - set(item.keys())
        if missing:
            print(f"FAIL - Item [{i}] missing fields: {missing}")
            sys.exit(1)
        if item["relevance"] not in valid_relevance:
            print(f"FAIL - Item [{i}] invalid relevance '{item['relevance']}'")
            sys.exit(1)

    print(f"PASS - {len(report)} issue(s) found\n")
    print("-" * 60)
    for i, item in enumerate(report):
        coords = f"({item['x_point']}, {item['y_point']})" if item["x_point"] else "N/A"
        print(f"\n[{i+1}] {item['relevance'].upper()} — {item['description']}")
        print(f"    Location: {coords}")
        print(f"    Techniques: {', '.join(item['photoshop_techniques'])}")
    print()


if __name__ == "__main__":
    backend = sys.argv[1] if len(sys.argv) > 1 else "local"
    prompt_type = sys.argv[2] if len(sys.argv) > 2 else "skin"
    test_analyze(backend, prompt_type)

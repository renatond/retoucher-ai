"""Utilities for parsing the LLM's raw text response into structured data."""

import re

from retoucher.models import AnalysisResponse


def parse_agent_response(raw: str) -> AnalysisResponse:
    """Extract and validate an ``AnalysisResponse`` from the agent's raw output.

    Handles common quirks: markdown code fences, missing outer braces,
    and extra text surrounding the JSON block.
    """
    raw = raw.strip()

    # Strip markdown code fences
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)

    # Add missing outer braces
    if raw.lstrip().startswith('"report"'):
        raw = "{" + raw
    if not raw.rstrip().endswith("}"):
        raw = raw + "}"

    # Extract the JSON object containing "report"
    match = re.search(r'\{[\s\S]*"report"[\s\S]*\}', raw)
    if match:
        raw = match.group(0)

    return AnalysisResponse.model_validate_json(raw)

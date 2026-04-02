"""Agent factory — creates analysis agents wired to a VisionLocator backend."""

import os

from agno.agent import Agent
from agno.models.google import Gemini
from agno.models.openai import OpenAILike

from retoucher.vision import VisionLocator

# Cache locators so the model is only loaded once per backend
_locators: dict[str, VisionLocator] = {}


def get_locator(backend: str = "local") -> VisionLocator:
    """Get or create a cached VisionLocator for *backend*."""
    if backend not in _locators:
        _locators[backend] = VisionLocator(backend=backend)
    return _locators[backend]


def get_agent(locator: VisionLocator) -> Agent:
    """Return an Agno Agent wired to *locator* for tool calling."""
    return Agent(
        model=Gemini(id=os.getenv("GEMINI_MODEL", "gemini-2.5-flash")),
        tools=[locator],
    )

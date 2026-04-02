"""Pydantic schemas for the retouch analysis pipeline."""

from typing import Literal, Optional

from pydantic import BaseModel, Field


class AgentReportItem(BaseModel):
    """What the LLM returns — analysis + a query for the locator."""

    description: str = Field(description="A description of the issue found in the image.")
    relevance: Literal["Essential", "Recommended", "Optional"] = Field(
        description="The relevance of this issue to the overall image quality."
    )
    photoshop_techniques: list[str] = Field(
        description="A list of Photoshop techniques that could be used to address this issue."
    )
    query: str = Field(
        description=(
            "A short visual description of the element to locate in the image, "
            "e.g. 'dark spot on left cheek', 'shine on forehead', 'wrinkle near right eye'."
        )
    )


class AgentAnalysisSchema(BaseModel):
    """Schema the LLM must follow — no coordinates, just analysis + queries."""

    report: list[AgentReportItem] = Field(description="A list of issues found in the image.")


class ReportItem(AgentReportItem):
    """Final output with coordinates filled by VisionLocator."""

    x_point: Optional[float] = Field(
        default=None,
        description="The x pixel coordinate of the issue, filled by VisionLocator.",
    )
    y_point: Optional[float] = Field(
        default=None,
        description="The y pixel coordinate of the issue, filled by VisionLocator.",
    )


class AnalysisResponse(BaseModel):
    """API response with located coordinates."""

    report: list[ReportItem] = Field(
        description="A list of issues found in the image, with precise coordinates."
    )

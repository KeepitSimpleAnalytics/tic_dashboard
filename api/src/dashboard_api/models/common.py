"""Common models shared across endpoints."""

from pydantic import BaseModel, Field


class TracerCode(BaseModel):
    """A tracer billing code with description."""

    code: str = Field(..., description="CPT/HCPCS code")
    description: str = Field(..., description="Code description")
    volume: int = Field(0, description="Number of rates for this code")


class FilterOptions(BaseModel):
    """Available filter options for the dashboard."""

    cities: list[str] = Field(default_factory=list, description="Available cities")
    tracer_codes: list[TracerCode] = Field(
        default_factory=list, description="Available tracer codes"
    )
    payers: list[str] = Field(default_factory=list, description="Available payers")
    years: list[int] = Field(default_factory=list, description="Available years")
    billing_classes: list[str] = Field(
        default_factory=list, description="Available billing classes"
    )


class Quartiles(BaseModel):
    """Quartile statistics for a distribution."""

    p0: float = Field(..., description="Minimum (0th percentile)")
    p25: float = Field(..., description="25th percentile")
    p50: float = Field(..., description="Median (50th percentile)")
    p75: float = Field(..., description="75th percentile")
    p100: float = Field(..., description="Maximum (100th percentile)")

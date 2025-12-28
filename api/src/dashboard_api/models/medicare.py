"""Models for Medicare sensitivity endpoint."""

from pydantic import BaseModel, Field


class ScatterPoint(BaseModel):
    """A point on the Medicare sensitivity scatter plot."""

    npi: str = Field(..., description="Provider NPI")
    name: str = Field("", description="Provider name")
    master_org_name: str | None = Field(None, description="Master organization name")
    pct_medicare: float = Field(..., description="Rate as percentage of Medicare")
    volume: int = Field(0, description="Number of rates for this provider/code")
    avg_rate: float = Field(0.0, description="Average negotiated rate")
    is_outlier: bool = Field(False, description="Whether this is an outlier")
    city: str | None = Field(None, description="Provider city")


class OutlierProvider(BaseModel):
    """An outlier provider with detailed stats."""

    npi: str = Field(..., description="Provider NPI")
    name: str = Field("", description="Provider name")
    master_org_name: str | None = Field(None, description="Master organization name")
    pct_medicare: float = Field(..., description="Rate as percentage of Medicare")
    rate: float = Field(..., description="Negotiated rate")
    medicare_rate: float = Field(..., description="Medicare fee schedule rate")
    delta: float = Field(..., description="Difference from median")
    city: str | None = Field(None, description="Provider city")


class MedicareSensitivityResponse(BaseModel):
    """Response for Medicare sensitivity endpoint."""

    scatter_points: list[ScatterPoint] = Field(
        default_factory=list, description="Points for scatter plot"
    )
    median_pct: float = Field(100.0, description="Median percentage of Medicare")
    mean_pct: float = Field(100.0, description="Mean percentage of Medicare")
    outlier_threshold_high: float = Field(
        400.0, description="Upper outlier threshold (% of Medicare)"
    )
    outlier_threshold_low: float = Field(
        50.0, description="Lower outlier threshold (% of Medicare)"
    )
    outliers: dict[str, list[OutlierProvider]] = Field(
        default_factory=lambda: {"high": [], "low": []},
        description="Top outliers high and low",
    )
    total_providers: int = Field(0, description="Total providers analyzed")

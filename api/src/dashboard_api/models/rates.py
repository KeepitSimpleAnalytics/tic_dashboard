"""Models for rate benchmarking endpoint."""

from pydantic import BaseModel, Field

from .common import Quartiles


class HistogramBucket(BaseModel):
    """A bucket in a rate distribution histogram."""

    bucket: str = Field(..., description="Bucket range label (e.g., '0-200')")
    min_val: float = Field(..., description="Bucket minimum value")
    max_val: float = Field(..., description="Bucket maximum value")
    count: int = Field(..., description="Number of rates in this bucket")


class BillingClassStats(BaseModel):
    """Statistics for a specific billing class."""

    count: int = Field(0, description="Number of rates")
    quartiles: Quartiles | None = Field(None, description="Quartile statistics")
    avg: float | None = Field(None, description="Average rate")


class RateDistribution(BaseModel):
    """Rate distribution statistics for a tracer code."""

    code: str = Field(..., description="Billing code")
    description: str = Field("", description="Code description")
    quartiles: Quartiles = Field(..., description="Overall quartile statistics")
    medicare_rate: float | None = Field(None, description="Medicare fee schedule rate")
    avg_pct_medicare: float | None = Field(
        None, description="Average percentage of Medicare"
    )
    total_count: int = Field(0, description="Total number of rates")
    histogram: list[HistogramBucket] = Field(
        default_factory=list, description="Distribution histogram"
    )
    by_billing_class: dict[str, BillingClassStats] = Field(
        default_factory=dict, description="Stats by billing class"
    )


class ProviderRate(BaseModel):
    """A provider's rate for a specific code."""

    npi: str = Field(..., description="Provider NPI")
    name: str = Field("", description="Provider name")
    master_org_id: str | None = Field(None, description="Master organization ID")
    master_org_name: str | None = Field(None, description="Master organization name")
    city: str | None = Field(None, description="Provider city")
    rate: float = Field(..., description="Negotiated rate")
    pct_medicare: float | None = Field(None, description="Rate as percentage of Medicare")
    billing_class: str = Field("", description="Billing class")
    payer_name: str = Field("", description="Payer name")


class PriceBenchmarkResponse(BaseModel):
    """Response for price benchmarking endpoint."""

    distributions: list[RateDistribution] = Field(
        default_factory=list, description="Rate distributions per code"
    )
    providers: list[ProviderRate] = Field(
        default_factory=list, description="Individual provider rates"
    )
    total_providers: int = Field(0, description="Total number of providers")

"""Models for organization scorecards endpoint."""

from pydantic import BaseModel, Field


class OrgSummary(BaseModel):
    """Summary statistics for an organization."""

    npi_count: int = Field(0, description="Number of NPIs")
    ghost_count: int = Field(0, description="Number of ghost NPIs")
    ghost_pct: float = Field(0.0, description="Ghost percentage")
    has_ein: bool = Field(False, description="Whether org has EIN")
    tracer_coverage: int = Field(0, description="Number of tracer codes with rates")
    avg_medicare_pct: float | None = Field(
        None, description="Average percentage of Medicare"
    )
    total_rates: int = Field(0, description="Total number of rate records")


class NpiDetail(BaseModel):
    """Detailed information about an NPI."""

    npi: str = Field(..., description="NPI")
    name: str = Field("", description="Provider name")
    taxonomy: str = Field("", description="Primary taxonomy code")
    taxonomy_name: str = Field("", description="Taxonomy description")
    city: str | None = Field(None, description="City")
    state: str | None = Field(None, description="State")
    is_ghost: bool = Field(False, description="Whether this is a ghost NPI")
    rate_count: int = Field(0, description="Number of rates for this NPI")


class RateTrendPoint(BaseModel):
    """A point in a rate trend time series."""

    date: str = Field(..., description="Date (YYYY-MM)")
    rate: float = Field(..., description="Average rate")
    count: int = Field(0, description="Number of rates")


class RateTrend(BaseModel):
    """Rate trend for a specific billing code."""

    code: str = Field(..., description="Billing code")
    description: str = Field("", description="Code description")
    points: list[RateTrendPoint] = Field(
        default_factory=list, description="Trend data points"
    )
    current_avg: float | None = Field(None, description="Current average rate")
    pct_medicare: float | None = Field(None, description="Current % of Medicare")


class OrgScorecard(BaseModel):
    """Full scorecard for an organization."""

    master_org_id: str = Field(..., description="Master organization ID")
    name: str = Field(..., description="Organization name")
    confidence: str = Field("medium", description="Data confidence level")
    summary: OrgSummary = Field(
        default_factory=OrgSummary, description="Summary statistics"
    )
    npis: list[NpiDetail] = Field(default_factory=list, description="NPI details")
    rate_trends: list[RateTrend] = Field(
        default_factory=list, description="Rate trends by code"
    )
    top_codes: list[str] = Field(
        default_factory=list, description="Top billing codes by volume"
    )
    cities: list[str] = Field(
        default_factory=list, description="Cities where org operates"
    )


class OrgListItem(BaseModel):
    """Summary item for organization listing."""

    master_org_id: str = Field(..., description="Master organization ID")
    name: str = Field(..., description="Organization name")
    confidence: str = Field("medium", description="Data confidence level")
    npi_count: int = Field(0, description="Number of NPIs")
    ghost_count: int = Field(0, description="Number of ghost NPIs")
    has_ein: bool = Field(False, description="Whether org has EIN")
    avg_medicare_pct: float | None = Field(None, description="Avg % of Medicare")
    city: str | None = Field(None, description="Primary city")


class OrgListResponse(BaseModel):
    """Response for organization listing."""

    orgs: list[OrgListItem] = Field(default_factory=list, description="Organizations")
    total: int = Field(0, description="Total count")
    page: int = Field(1, description="Current page")
    page_size: int = Field(50, description="Page size")

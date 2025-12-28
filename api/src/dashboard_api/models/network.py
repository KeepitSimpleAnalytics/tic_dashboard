"""Models for network integrity endpoint."""

from pydantic import BaseModel, Field


class NetworkSummary(BaseModel):
    """Summary statistics for network integrity."""

    total_npis: int = Field(0, description="Total NPIs in the network")
    ghost_count: int = Field(0, description="Number of ghost NPIs")
    ghost_pct: float = Field(0.0, description="Percentage of ghost NPIs")
    ein_coverage_pct: float = Field(0.0, description="Percentage with EIN")
    unique_taxonomies: int = Field(0, description="Number of unique taxonomies")


class TaxonomyBreakdown(BaseModel):
    """Provider count by taxonomy code."""

    taxonomy: str = Field(..., description="Taxonomy code")
    taxonomy_name: str = Field("", description="Taxonomy description")
    count: int = Field(0, description="Number of providers")
    ghost_count: int = Field(0, description="Number of ghost providers")
    ghost_pct: float = Field(0.0, description="Ghost percentage for this taxonomy")


class GeoPoint(BaseModel):
    """Geographic point with provider metrics."""

    lat: float = Field(..., description="Latitude")
    lng: float = Field(..., description="Longitude")
    city: str = Field("", description="City name")
    npi_count: int = Field(0, description="Number of NPIs at this location")
    ghost_count: int = Field(0, description="Number of ghost NPIs")
    ghost_pct: float = Field(0.0, description="Ghost percentage")
    has_ein_count: int = Field(0, description="NPIs with EIN")


class NetworkIntegrityResponse(BaseModel):
    """Response for network integrity endpoint."""

    summary: NetworkSummary = Field(
        default_factory=NetworkSummary, description="Overall summary stats"
    )
    by_taxonomy: list[TaxonomyBreakdown] = Field(
        default_factory=list, description="Breakdown by taxonomy"
    )
    geo_points: list[GeoPoint] = Field(
        default_factory=list, description="Geographic distribution"
    )

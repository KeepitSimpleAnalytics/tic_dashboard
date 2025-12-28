"""Data coverage and statistics endpoints."""

from fastapi import APIRouter, Query
from pydantic import BaseModel

from ..deps import ClickHouseDep

router = APIRouter()


class HeroStats(BaseModel):
    """Top-level statistics."""
    total_records: int
    unique_codes: int
    unique_providers: int
    unique_cities: int
    unique_states: int


class CodeTypeStats(BaseModel):
    """Statistics per code type."""
    code_type: str
    unique_codes: int
    record_count: int


class DataQualityMetrics(BaseModel):
    """Data quality indicators."""
    valid_provider_pct: float
    ghost_provider_pct: float
    medicare_coverage_pct: float
    ein_coverage_pct: float
    org_linkage_pct: float


class RateStatistics(BaseModel):
    """Rate distribution statistics."""
    min_rate: float
    max_rate: float
    median_rate: float
    avg_rate: float


class DataCoverageResponse(BaseModel):
    """Complete data coverage response."""
    hero: HeroStats
    code_types: list[CodeTypeStats]
    quality: DataQualityMetrics
    rates: RateStatistics


class CodeDetail(BaseModel):
    """Detail for a single billing code."""
    code: str
    description: str
    record_count: int
    median_rate: float


class CodeTypeDetailResponse(BaseModel):
    """Response for code type drilldown."""
    code_type: str
    unique_codes: int
    total_records: int
    top_codes: list[CodeDetail]


@router.get("/coverage", response_model=DataCoverageResponse)
async def get_data_coverage(ch: ClickHouseDep) -> DataCoverageResponse:
    """
    Get comprehensive data coverage statistics.

    Returns hero stats, code type distribution, data quality metrics,
    and rate statistics.
    """
    # Hero stats
    hero_query = """
    SELECT
        count() as total_records,
        countDistinct(billing_code) as unique_codes,
        countDistinct(provider_npi) as unique_providers
    FROM tic.negotiated_rates_v2
    """
    hero_result = ch.query(hero_query)
    total_records, unique_codes, unique_providers = hero_result.result_rows[0]

    # Geographic coverage
    geo_query = """
    SELECT
        countDistinct(address_city) as unique_cities,
        countDistinct(address_state) as unique_states
    FROM tic.golden_dictionary
    WHERE address_city != '' AND address_state != '' AND length(address_state) = 2
    """
    geo_result = ch.query(geo_query)
    unique_cities, unique_states = geo_result.result_rows[0]

    # Code type distribution
    code_type_query = """
    SELECT
        billing_code_type as code_type,
        countDistinct(billing_code) as unique_codes,
        count() as record_count
    FROM tic.negotiated_rates_v2
    WHERE billing_code_type != ''
    GROUP BY billing_code_type
    ORDER BY record_count DESC
    """
    code_type_result = ch.query(code_type_query)
    code_types = [
        CodeTypeStats(
            code_type=row[0],
            unique_codes=row[1],
            record_count=row[2]
        )
        for row in code_type_result.result_rows
    ]

    # Data quality metrics
    quality_query = """
    SELECT
        countIf(is_ghost = false) * 100.0 / count() as valid_pct,
        countIf(is_ghost = true) * 100.0 / count() as ghost_pct,
        countIf(ein != '' AND ein IS NOT NULL) * 100.0 / count() as ein_pct,
        countIf(master_org_id != '' AND master_org_id IS NOT NULL) * 100.0 / count() as org_pct
    FROM tic.golden_dictionary
    """
    quality_result = ch.query(quality_query)
    valid_pct, ghost_pct, ein_pct, org_pct = quality_result.result_rows[0]

    # Medicare coverage
    medicare_query = """
    SELECT
        countDistinct(CASE WHEN m.hcpcs_code != '' THEN r.billing_code END) * 100.0
            / countDistinct(r.billing_code) as medicare_pct
    FROM tic.negotiated_rates_v2 r
    LEFT JOIN tic.medicare_fee_schedule m ON r.billing_code = m.hcpcs_code
    """
    medicare_result = ch.query(medicare_query)
    medicare_pct = medicare_result.result_rows[0][0] or 0

    # Rate statistics
    rate_query = """
    SELECT
        min(negotiated_rate) as min_rate,
        max(negotiated_rate) as max_rate,
        quantile(0.5)(negotiated_rate) as median_rate,
        avg(negotiated_rate) as avg_rate
    FROM tic.negotiated_rates_v2
    WHERE negotiated_rate > 0 AND negotiated_rate < 100000
    """
    rate_result = ch.query(rate_query)
    min_rate, max_rate, median_rate, avg_rate = rate_result.result_rows[0]

    return DataCoverageResponse(
        hero=HeroStats(
            total_records=total_records,
            unique_codes=unique_codes,
            unique_providers=unique_providers,
            unique_cities=unique_cities,
            unique_states=unique_states,
        ),
        code_types=code_types,
        quality=DataQualityMetrics(
            valid_provider_pct=round(valid_pct, 1),
            ghost_provider_pct=round(ghost_pct, 1),
            medicare_coverage_pct=round(medicare_pct, 1),
            ein_coverage_pct=round(ein_pct, 1),
            org_linkage_pct=round(org_pct, 1),
        ),
        rates=RateStatistics(
            min_rate=round(min_rate, 2),
            max_rate=round(max_rate, 2),
            median_rate=round(median_rate, 2),
            avg_rate=round(avg_rate, 2),
        ),
    )


@router.get("/coverage/codes/{code_type}", response_model=CodeTypeDetailResponse)
async def get_codes_by_type(
    ch: ClickHouseDep,
    code_type: str,
    limit: int = Query(10, description="Number of top codes to return"),
) -> CodeTypeDetailResponse:
    """
    Get top codes for a specific code type with volume and rate info.
    """
    # Get summary stats for this code type
    summary_query = f"""
    SELECT
        countDistinct(billing_code) as unique_codes,
        count() as total_records
    FROM tic.negotiated_rates_v2
    WHERE billing_code_type = %(code_type)s
    """
    summary_result = ch.query(summary_query, parameters={"code_type": code_type})
    unique_codes, total_records = summary_result.result_rows[0]

    # Get top codes by volume with median rate
    # Use subquery to calculate counts first, then join for descriptions
    # This avoids the JOIN multiplying rows and inflating counts
    top_codes_query = f"""
    SELECT
        t.code,
        any(m.description) as description,
        t.record_count,
        t.median_rate
    FROM (
        SELECT
            billing_code as code,
            count() as record_count,
            quantile(0.5)(negotiated_rate) as median_rate
        FROM tic.negotiated_rates_v2
        WHERE billing_code_type = %(code_type)s
          AND negotiated_rate > 0
        GROUP BY billing_code
        ORDER BY record_count DESC
        LIMIT %(limit)s
    ) t
    LEFT JOIN tic.medicare_fee_schedule m
        ON t.code = m.hcpcs_code
        AND (m.modifier = '' OR m.modifier IS NULL)
    GROUP BY t.code, t.record_count, t.median_rate
    ORDER BY t.record_count DESC
    """
    top_codes_result = ch.query(
        top_codes_query,
        parameters={"code_type": code_type, "limit": limit}
    )

    top_codes = [
        CodeDetail(
            code=row[0],
            description=row[1] or f"{code_type} Code {row[0]}",
            record_count=row[2],
            median_rate=round(float(row[3]), 2),
        )
        for row in top_codes_result.result_rows
    ]

    return CodeTypeDetailResponse(
        code_type=code_type,
        unique_codes=unique_codes,
        total_records=total_records,
        top_codes=top_codes,
    )

"""Procedure cost explorer endpoints."""

from fastapi import APIRouter, Query
from pydantic import BaseModel

from ..deps import ClickHouseDep

router = APIRouter()


class ProcedureSearchResult(BaseModel):
    """Search result for a procedure."""
    code: str
    description: str
    code_type: str
    record_count: int


class RateStats(BaseModel):
    """Rate statistics for a procedure."""
    min_rate: float
    median_rate: float
    max_rate: float
    avg_rate: float
    record_count: int


class MedicareComparison(BaseModel):
    """Medicare benchmark comparison."""
    medicare_rate: float | None
    pct_of_medicare: float | None


class StateBreakdown(BaseModel):
    """Rate breakdown by state."""
    state: str
    median_rate: float
    record_count: int


class ProviderRate(BaseModel):
    """Provider rate for a procedure."""
    provider_name: str
    city: str
    state: str
    rate: float
    pct_of_medicare: float | None


class HistogramBucket(BaseModel):
    """Histogram bucket for rate distribution."""
    bucket: str
    count: int
    min_val: float
    max_val: float


class ProcedureDetailResponse(BaseModel):
    """Detailed procedure information."""
    code: str
    description: str
    code_type: str
    stats: RateStats
    medicare: MedicareComparison
    by_state: list[StateBreakdown]
    top_providers: list[ProviderRate]
    histogram: list[HistogramBucket]


@router.get("/procedures/search", response_model=list[ProcedureSearchResult])
async def search_procedures(
    ch: ClickHouseDep,
    q: str = Query(..., min_length=2, description="Search query (code or description)"),
    code_type: str | None = Query(None, description="Filter by code type (CPT, HCPCS, etc.)"),
    limit: int = Query(20, le=50, description="Max results to return"),
) -> list[ProcedureSearchResult]:
    """
    Search for procedures by code or description.

    Returns matching procedures with their record counts.
    """
    # Build code type filter
    code_type_filter = ""
    if code_type:
        code_type_filter = "AND r.billing_code_type = %(code_type)s"

    # Search query - search in both codes and descriptions
    # Use negotiated_rates_v2 as the primary source since not all codes are in medicare_fee_schedule
    search_query = f"""
    SELECT
        r.billing_code as code,
        COALESCE(any(m.description), concat(r.billing_code_type, ' Code ', r.billing_code)) as description,
        r.billing_code_type as code_type,
        count() as record_count
    FROM tic.negotiated_rates_v2 r
    LEFT JOIN tic.medicare_fee_schedule m
        ON r.billing_code = m.hcpcs_code
        AND (m.modifier = '' OR m.modifier IS NULL)
    WHERE (
        r.billing_code ILIKE %(pattern)s
        OR m.description ILIKE %(pattern)s
    )
    AND r.negotiated_rate > 0
    {code_type_filter}
    GROUP BY r.billing_code, r.billing_code_type
    ORDER BY record_count DESC
    LIMIT %(limit)s
    """

    params = {
        "pattern": f"%{q}%",
        "limit": limit,
    }
    if code_type:
        params["code_type"] = code_type

    result = ch.query(search_query, parameters=params)

    return [
        ProcedureSearchResult(
            code=row[0],
            description=row[1] or f"Code {row[0]}",
            code_type=row[2] or "Unknown",
            record_count=row[3],
        )
        for row in result.result_rows
    ]


@router.get("/procedures/{code}", response_model=ProcedureDetailResponse)
async def get_procedure_detail(
    ch: ClickHouseDep,
    code: str,
) -> ProcedureDetailResponse:
    """
    Get detailed statistics for a specific procedure code.

    Returns rate statistics, Medicare comparison, state breakdown,
    top providers, and rate distribution histogram.
    """
    # Get basic info and stats
    stats_query = """
    SELECT
        r.billing_code_type as code_type,
        any(m.description) as description,
        min(r.negotiated_rate) as min_rate,
        quantile(0.5)(r.negotiated_rate) as median_rate,
        max(r.negotiated_rate) as max_rate,
        avg(r.negotiated_rate) as avg_rate,
        count() as record_count,
        any(m.non_facility_rate) as medicare_rate
    FROM tic.negotiated_rates_v2 r
    LEFT JOIN tic.medicare_fee_schedule m
        ON r.billing_code = m.hcpcs_code
        AND (m.modifier = '' OR m.modifier IS NULL)
    WHERE r.billing_code = %(code)s
      AND r.negotiated_rate > 0
      AND r.negotiated_rate < 100000
    GROUP BY r.billing_code_type
    """
    stats_result = ch.query(stats_query, parameters={"code": code})

    if not stats_result.result_rows:
        # Return empty result if code not found
        return ProcedureDetailResponse(
            code=code,
            description=f"Code {code}",
            code_type="Unknown",
            stats=RateStats(min_rate=0, median_rate=0, max_rate=0, avg_rate=0, record_count=0),
            medicare=MedicareComparison(medicare_rate=None, pct_of_medicare=None),
            by_state=[],
            top_providers=[],
            histogram=[],
        )

    row = stats_result.result_rows[0]
    code_type = row[0] or "Unknown"
    description = row[1] or f"{code_type} Code {code}"
    min_rate = float(row[2]) if row[2] else 0
    median_rate = float(row[3]) if row[3] else 0
    max_rate = float(row[4]) if row[4] else 0
    avg_rate = float(row[5]) if row[5] else 0
    record_count = row[6]
    medicare_rate = float(row[7]) if row[7] else None

    # Calculate % of Medicare
    pct_of_medicare = None
    if medicare_rate and medicare_rate > 0 and median_rate > 0:
        pct_of_medicare = round((median_rate / medicare_rate) * 100, 1)

    # Get state breakdown
    state_query = """
    SELECT
        g.address_state as state,
        quantile(0.5)(r.negotiated_rate) as median_rate,
        count() as record_count
    FROM tic.negotiated_rates_v2 r
    LEFT JOIN tic.golden_dictionary g ON r.provider_npi = g.npi
    WHERE r.billing_code = %(code)s
      AND r.negotiated_rate > 0
      AND r.negotiated_rate < 100000
      AND g.address_state != ''
      AND length(g.address_state) = 2
    GROUP BY g.address_state
    ORDER BY median_rate DESC
    LIMIT 15
    """
    state_result = ch.query(state_query, parameters={"code": code})
    by_state = [
        StateBreakdown(
            state=row[0],
            median_rate=round(float(row[1]), 2),
            record_count=row[2],
        )
        for row in state_result.result_rows
    ]

    # Get top providers (use master_org_name from golden_dictionary)
    provider_query = """
    SELECT
        g.master_org_name as provider_name,
        g.address_city as city,
        g.address_state as state,
        quantile(0.5)(r.negotiated_rate) as rate,
        count() as volume
    FROM tic.negotiated_rates_v2 r
    INNER JOIN tic.golden_dictionary g ON r.provider_npi = g.npi
    WHERE r.billing_code = %(code)s
      AND r.negotiated_rate > 0
      AND r.negotiated_rate < 100000
      AND g.master_org_name != ''
      AND g.master_org_name IS NOT NULL
    GROUP BY g.master_org_name, g.address_city, g.address_state
    ORDER BY volume DESC
    LIMIT 10
    """
    provider_result = ch.query(provider_query, parameters={"code": code})
    top_providers = [
        ProviderRate(
            provider_name=row[0],
            city=row[1] or "",
            state=row[2] or "",
            rate=round(float(row[3]), 2),
            pct_of_medicare=round((float(row[3]) / medicare_rate) * 100, 1) if medicare_rate and medicare_rate > 0 else None,
        )
        for row in provider_result.result_rows
    ]

    # Generate histogram buckets
    # Use log scale for better distribution visualization
    histogram_query = """
    SELECT
        multiIf(
            negotiated_rate < 50, '$0-50',
            negotiated_rate < 100, '$50-100',
            negotiated_rate < 200, '$100-200',
            negotiated_rate < 500, '$200-500',
            negotiated_rate < 1000, '$500-1K',
            negotiated_rate < 2000, '$1K-2K',
            negotiated_rate < 5000, '$2K-5K',
            negotiated_rate < 10000, '$5K-10K',
            negotiated_rate < 25000, '$10K-25K',
            '$25K+'
        ) as bucket,
        count() as cnt,
        min(negotiated_rate) as min_val,
        max(negotiated_rate) as max_val
    FROM tic.negotiated_rates_v2
    WHERE billing_code = %(code)s
      AND negotiated_rate > 0
      AND negotiated_rate < 100000
    GROUP BY bucket
    ORDER BY min_val
    """
    histogram_result = ch.query(histogram_query, parameters={"code": code})

    # Define bucket order
    bucket_order = [
        '$0-50', '$50-100', '$100-200', '$200-500', '$500-1K',
        '$1K-2K', '$2K-5K', '$5K-10K', '$10K-25K', '$25K+'
    ]

    # Create histogram with all buckets (including zeros)
    histogram_dict = {row[0]: (row[1], row[2], row[3]) for row in histogram_result.result_rows}
    histogram = []
    for bucket in bucket_order:
        if bucket in histogram_dict:
            cnt, min_v, max_v = histogram_dict[bucket]
            histogram.append(HistogramBucket(
                bucket=bucket,
                count=cnt,
                min_val=float(min_v),
                max_val=float(max_v),
            ))
        else:
            # Add empty bucket with approximate range
            histogram.append(HistogramBucket(bucket=bucket, count=0, min_val=0, max_val=0))

    return ProcedureDetailResponse(
        code=code,
        description=description,
        code_type=code_type,
        stats=RateStats(
            min_rate=round(min_rate, 2),
            median_rate=round(median_rate, 2),
            max_rate=round(max_rate, 2),
            avg_rate=round(avg_rate, 2),
            record_count=record_count,
        ),
        medicare=MedicareComparison(
            medicare_rate=round(medicare_rate, 2) if medicare_rate else None,
            pct_of_medicare=pct_of_medicare,
        ),
        by_state=by_state,
        top_providers=top_providers,
        histogram=histogram,
    )

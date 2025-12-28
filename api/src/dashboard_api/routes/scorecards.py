"""Organization scorecards endpoints."""

from fastapi import APIRouter, HTTPException, Query

from ..deps import ClickHouseDep
from ..models.scorecards import (
    NpiDetail,
    OrgListItem,
    OrgListResponse,
    OrgScorecard,
    OrgSummary,
    RateTrend,
    RateTrendPoint,
)

router = APIRouter()


@router.get("/orgs", response_model=OrgListResponse)
async def list_organizations(
    ch: ClickHouseDep,
    cities: str | None = Query(None, description="Comma-separated cities"),
    search: str | None = Query(None, description="Search by org name"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=100, description="Page size"),
) -> OrgListResponse:
    """
    List organizations with summary metrics.
    """
    # Build WHERE clause
    where_parts = ["master_org_id != ''"]

    if cities:
        city_list = [c.strip().upper() for c in cities.split(",")]
        where_parts.append(f"upper(address_city) IN ({','.join(repr(c) for c in city_list)})")

    if search:
        where_parts.append(f"lower(master_org_name) LIKE lower('%{search}%')")

    where_clause = " AND ".join(where_parts)
    offset = (page - 1) * page_size

    # Get org list with aggregated stats
    list_query = f"""
    SELECT
        master_org_id,
        any(master_org_name) as name,
        any(source_confidence) as confidence,
        count() as npi_count,
        countIf(is_ghost = true) as ghost_count,
        countIf(ein != '' AND ein IS NOT NULL) > 0 as has_ein,
        any(address_city) as city
    FROM tic.golden_dictionary
    WHERE {where_clause}
    GROUP BY master_org_id
    ORDER BY npi_count DESC
    LIMIT {page_size} OFFSET {offset}
    """

    result = ch.query(list_query)

    orgs = [
        OrgListItem(
            master_org_id=row[0],
            name=row[1] or "",
            confidence=row[2] or "medium",
            npi_count=row[3],
            ghost_count=row[4],
            has_ein=row[5],
            avg_medicare_pct=None,  # Would need to join with rates
            city=row[6],
        )
        for row in result.result_rows
    ]

    # Get total count
    count_query = f"""
    SELECT countDistinct(master_org_id)
    FROM tic.golden_dictionary
    WHERE {where_clause}
    """
    count_result = ch.query(count_query)
    total = count_result.result_rows[0][0] if count_result.result_rows else 0

    return OrgListResponse(
        orgs=orgs,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/orgs/{master_org_id}", response_model=OrgScorecard)
async def get_organization(
    ch: ClickHouseDep,
    master_org_id: str,
) -> OrgScorecard:
    """
    Get detailed scorecard for an organization.
    """
    # Get org basic info
    org_query = f"""
    SELECT
        master_org_id,
        any(master_org_name) as name,
        any(source_confidence) as confidence,
        count() as npi_count,
        countIf(is_ghost = true) as ghost_count,
        countIf(ein != '' AND ein IS NOT NULL) > 0 as has_ein,
        groupArray(DISTINCT address_city) as cities
    FROM tic.golden_dictionary
    WHERE master_org_id = {repr(master_org_id)}
    GROUP BY master_org_id
    """

    org_result = ch.query(org_query)

    if not org_result.result_rows:
        raise HTTPException(status_code=404, detail="Organization not found")

    row = org_result.result_rows[0]
    org_id, name, confidence, npi_count, ghost_count, has_ein, cities = row

    summary = OrgSummary(
        npi_count=npi_count,
        ghost_count=ghost_count,
        ghost_pct=round((ghost_count / npi_count) * 100 if npi_count > 0 else 0, 2),
        has_ein=has_ein,
        tracer_coverage=0,  # Will calculate below
        avg_medicare_pct=None,
        total_rates=0,
    )

    # Get NPI details
    npis_query = f"""
    SELECT
        g.npi,
        COALESCE(p.organization_name, CONCAT(p.first_name, ' ', p.last_name), '') as name,
        splitByChar('|', g.taxonomy_codes)[1] as taxonomy,
        g.address_city,
        g.address_state,
        g.is_ghost
    FROM tic.golden_dictionary g
    LEFT JOIN tic.provider_npis p ON g.npi = p.npi
    WHERE g.master_org_id = {repr(master_org_id)}
    ORDER BY g.is_ghost ASC, name ASC
    LIMIT 100
    """

    npis_result = ch.query(npis_query)

    npis = [
        NpiDetail(
            npi=row[0],
            name=row[1] or "",
            taxonomy=row[2] or "",
            taxonomy_name="",  # Would need lookup
            city=row[3],
            state=row[4],
            is_ghost=row[5],
            rate_count=0,
        )
        for row in npis_result.result_rows
    ]

    # Get rate stats for org
    rate_stats_query = f"""
    SELECT
        countDistinct(r.billing_code) as tracer_coverage,
        count() as total_rates,
        avg(r.negotiated_rate / m.non_facility_rate * 100) as avg_medicare_pct
    FROM tic.negotiated_rates_v2 r
    INNER JOIN tic.golden_dictionary g ON r.provider_npi = g.npi
    LEFT JOIN tic.medicare_fee_schedule m ON r.billing_code = m.hcpcs_code AND m.modifier = ''
    WHERE g.master_org_id = {repr(master_org_id)}
      AND m.non_facility_rate > 0
    """

    rate_result = ch.query(rate_stats_query)
    if rate_result.result_rows:
        tracer, total, avg_pct = rate_result.result_rows[0]
        summary.tracer_coverage = tracer or 0
        summary.total_rates = total or 0
        summary.avg_medicare_pct = round(avg_pct, 2) if avg_pct else None

    # Get top codes for this org
    codes_query = f"""
    SELECT r.billing_code, count() as cnt
    FROM tic.negotiated_rates_v2 r
    INNER JOIN tic.golden_dictionary g ON r.provider_npi = g.npi
    WHERE g.master_org_id = {repr(master_org_id)}
    GROUP BY r.billing_code
    ORDER BY cnt DESC
    LIMIT 10
    """

    codes_result = ch.query(codes_query)
    top_codes = [row[0] for row in codes_result.result_rows]

    return OrgScorecard(
        master_org_id=org_id,
        name=name or "",
        confidence=confidence or "medium",
        summary=summary,
        npis=npis,
        rate_trends=[],  # Would need time-series data
        top_codes=top_codes,
        cities=[c for c in cities if c],
    )

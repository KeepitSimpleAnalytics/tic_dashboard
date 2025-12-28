"""Medicare sensitivity endpoints."""

from fastapi import APIRouter, Query

from ..deps import ClickHouseDep
from ..models.medicare import (
    MedicareSensitivityResponse,
    OutlierProvider,
    ScatterPoint,
)

router = APIRouter()


@router.get("/medicare/sensitivity", response_model=MedicareSensitivityResponse)
async def get_medicare_sensitivity(
    ch: ClickHouseDep,
    codes: str | None = Query(None, description="Comma-separated billing codes"),
    cities: str | None = Query(None, description="Comma-separated cities"),
    payers: str | None = Query(None, description="Comma-separated payers"),
    outlier_high: float = Query(400, description="High outlier threshold (% of Medicare)"),
    outlier_low: float = Query(50, description="Low outlier threshold (% of Medicare)"),
    limit: int = Query(1000, description="Max points to return"),
) -> MedicareSensitivityResponse:
    """
    Get Medicare sensitivity analysis.

    Returns scatter plot data showing providers vs Medicare rates.
    """
    # Build WHERE clause
    where_parts = [
        "m.non_facility_rate > 0",
        "r.negotiated_rate > 0",
    ]

    if codes:
        code_list = [c.strip() for c in codes.split(",")]
        where_parts.append(f"r.billing_code IN ({','.join(repr(c) for c in code_list)})")

    if cities:
        city_list = [c.strip().upper() for c in cities.split(",")]
        where_parts.append(f"upper(g.address_city) IN ({','.join(repr(c) for c in city_list)})")

    if payers:
        payer_list = [p.strip() for p in payers.split(",")]
        where_parts.append(f"r.payer_name IN ({','.join(repr(p) for p in payer_list)})")

    where_clause = " AND ".join(where_parts)

    # Get aggregated provider stats
    provider_query = f"""
    SELECT
        r.provider_npi,
        COALESCE(g.master_org_name, r.provider_name, '') as name,
        g.master_org_name,
        g.address_city,
        avg(r.negotiated_rate) as avg_rate,
        avg(m.non_facility_rate) as avg_medicare,
        avg(r.negotiated_rate / m.non_facility_rate * 100) as pct_medicare,
        count() as volume
    FROM tic.negotiated_rates_v2 r
    LEFT JOIN tic.golden_dictionary g ON r.provider_npi = g.npi
    INNER JOIN tic.medicare_fee_schedule m ON r.billing_code = m.hcpcs_code AND m.modifier = ''
    WHERE {where_clause}
    GROUP BY r.provider_npi, g.master_org_name, r.provider_name, g.address_city
    HAVING pct_medicare > 0
    ORDER BY volume DESC
    LIMIT {limit}
    """

    result = ch.query(provider_query)

    scatter_points: list[ScatterPoint] = []
    all_pcts: list[float] = []
    high_outliers: list[OutlierProvider] = []
    low_outliers: list[OutlierProvider] = []

    for row in result.result_rows:
        npi, name, org_name, city, avg_rate, avg_medicare, pct, volume = row

        is_outlier = pct >= outlier_high or pct <= outlier_low
        all_pcts.append(pct)

        scatter_points.append(ScatterPoint(
            npi=npi,
            name=name or "",
            master_org_name=org_name,
            pct_medicare=round(pct, 2),
            volume=volume,
            avg_rate=round(avg_rate, 2),
            is_outlier=is_outlier,
            city=city,
        ))

        if pct >= outlier_high:
            high_outliers.append(OutlierProvider(
                npi=npi,
                name=name or "",
                master_org_name=org_name,
                pct_medicare=round(pct, 2),
                rate=round(avg_rate, 2),
                medicare_rate=round(avg_medicare, 2),
                delta=round(pct - 100, 2),
                city=city,
            ))
        elif pct <= outlier_low:
            low_outliers.append(OutlierProvider(
                npi=npi,
                name=name or "",
                master_org_name=org_name,
                pct_medicare=round(pct, 2),
                rate=round(avg_rate, 2),
                medicare_rate=round(avg_medicare, 2),
                delta=round(pct - 100, 2),
                city=city,
            ))

    # Calculate median and mean
    median_pct = 100.0
    mean_pct = 100.0
    if all_pcts:
        sorted_pcts = sorted(all_pcts)
        median_pct = sorted_pcts[len(sorted_pcts) // 2]
        mean_pct = sum(all_pcts) / len(all_pcts)

    # Sort outliers by severity
    high_outliers.sort(key=lambda x: x.pct_medicare, reverse=True)
    low_outliers.sort(key=lambda x: x.pct_medicare)

    return MedicareSensitivityResponse(
        scatter_points=scatter_points,
        median_pct=round(median_pct, 2),
        mean_pct=round(mean_pct, 2),
        outlier_threshold_high=outlier_high,
        outlier_threshold_low=outlier_low,
        outliers={
            "high": high_outliers[:5],
            "low": low_outliers[:5],
        },
        total_providers=len(scatter_points),
    )

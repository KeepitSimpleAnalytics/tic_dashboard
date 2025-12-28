"""Rate benchmarking endpoints."""

from fastapi import APIRouter, Query

from ..deps import ClickHouseDep
from ..models.common import Quartiles
from ..models.rates import (
    BillingClassStats,
    HistogramBucket,
    PriceBenchmarkResponse,
    ProviderRate,
    RateDistribution,
)

router = APIRouter()


def build_histogram(rates: list[float], num_buckets: int = 10) -> list[HistogramBucket]:
    """Build histogram buckets from rate values."""
    if not rates:
        return []

    min_rate = min(rates)
    max_rate = max(rates)
    bucket_size = (max_rate - min_rate) / num_buckets if max_rate > min_rate else 1

    buckets: list[HistogramBucket] = []
    for i in range(num_buckets):
        min_val = min_rate + i * bucket_size
        max_val = min_rate + (i + 1) * bucket_size
        count = sum(1 for r in rates if min_val <= r < max_val or (i == num_buckets - 1 and r == max_val))
        # Format bucket label with dollar signs
        if i == num_buckets - 1:
            bucket_label = f"${int(min_val)}+"
        else:
            bucket_label = f"${int(min_val)}-${int(max_val)}"
        buckets.append(HistogramBucket(
            bucket=bucket_label,
            min_val=min_val,
            max_val=max_val,
            count=count,
        ))
    return buckets


@router.get("/rates/tracer", response_model=PriceBenchmarkResponse)
async def get_tracer_rates(
    ch: ClickHouseDep,
    codes: str = Query(..., description="Comma-separated billing codes"),
    cities: str | None = Query(None, description="Comma-separated cities"),
    payers: str | None = Query(None, description="Comma-separated payers"),
    billing_class: str | None = Query(None, description="Billing class filter"),
    limit: int = Query(500, description="Max providers to return"),
) -> PriceBenchmarkResponse:
    """
    Get rate benchmarking data for tracer codes.

    Returns distributions and provider-level rates.
    """
    code_list = [c.strip() for c in codes.split(",")]

    # Build WHERE clause
    where_parts = [f"r.billing_code IN ({','.join(repr(c) for c in code_list)})"]

    if cities:
        city_list = [c.strip().upper() for c in cities.split(",")]
        where_parts.append(f"upper(g.address_city) IN ({','.join(repr(c) for c in city_list)})")

    if payers:
        payer_list = [p.strip() for p in payers.split(",")]
        where_parts.append(f"r.payer_name IN ({','.join(repr(p) for p in payer_list)})")

    if billing_class:
        where_parts.append(f"r.billing_class = {repr(billing_class)}")

    where_clause = " AND ".join(where_parts)

    # Get distribution stats per code
    dist_query = f"""
    SELECT
        r.billing_code,
        COALESCE(m.description, '') as description,
        quantile(0)(r.negotiated_rate) as p0,
        quantile(0.25)(r.negotiated_rate) as p25,
        quantile(0.5)(r.negotiated_rate) as p50,
        quantile(0.75)(r.negotiated_rate) as p75,
        quantile(1)(r.negotiated_rate) as p100,
        avg(r.negotiated_rate) as avg_rate,
        count() as total_count,
        any(m.non_facility_rate) as medicare_rate
    FROM tic.negotiated_rates_v2 r
    LEFT JOIN tic.golden_dictionary g ON r.provider_npi = g.npi
    LEFT JOIN tic.medicare_fee_schedule m ON r.billing_code = m.hcpcs_code AND m.modifier = ''
    WHERE {where_clause}
    GROUP BY r.billing_code, m.description
    ORDER BY total_count DESC
    """

    dist_result = ch.query(dist_query)

    distributions: list[RateDistribution] = []
    for row in dist_result.result_rows:
        code, desc, p0, p25, p50, p75, p100, avg_rate, count, medicare = row

        pct_medicare = None
        if medicare and medicare > 0 and p50:
            pct_medicare = (p50 / medicare) * 100

        # Build histogram from actual rate data for this code
        histogram_where = where_clause.replace(
            f"r.billing_code IN ({','.join(repr(c) for c in code_list)})",
            f"r.billing_code = {repr(code)}"
        )
        histogram_query = f"""
        SELECT negotiated_rate
        FROM tic.negotiated_rates_v2 r
        LEFT JOIN tic.golden_dictionary g ON r.provider_npi = g.npi
        WHERE {histogram_where}
          AND r.negotiated_rate > 0
          AND r.negotiated_rate < 10000
        LIMIT 10000
        """
        hist_result = ch.query(histogram_query)
        rates = [float(row[0]) for row in hist_result.result_rows]
        histogram = build_histogram(rates, num_buckets=8)

        distributions.append(RateDistribution(
            code=code,
            description=desc or "",
            quartiles=Quartiles(p0=p0 or 0, p25=p25 or 0, p50=p50 or 0, p75=p75 or 0, p100=p100 or 0),
            medicare_rate=medicare,
            avg_pct_medicare=pct_medicare,
            total_count=count,
            histogram=histogram,
            by_billing_class={},
        ))

    # Get provider-level rates (aggregated per provider)
    provider_query = f"""
    SELECT
        r.provider_npi,
        any(COALESCE(g.master_org_name, r.provider_name, '')) as name,
        any(g.master_org_id) as master_org_id,
        any(g.master_org_name) as master_org_name,
        any(g.address_city) as address_city,
        avg(r.negotiated_rate) as avg_rate,
        count() as rate_count,
        if(countDistinct(r.billing_class) = 1, any(r.billing_class), 'Multiple') as billing_class,
        if(countDistinct(r.payer_name) = 1, any(r.payer_name), 'Multiple Payers') as payer_name,
        avg(m.non_facility_rate) as medicare_rate
    FROM tic.negotiated_rates_v2 r
    LEFT JOIN tic.golden_dictionary g ON r.provider_npi = g.npi
    LEFT JOIN tic.medicare_fee_schedule m ON r.billing_code = m.hcpcs_code AND m.modifier = ''
    WHERE {where_clause}
    GROUP BY r.provider_npi
    ORDER BY avg_rate DESC
    LIMIT {limit}
    """

    provider_result = ch.query(provider_query)

    providers: list[ProviderRate] = []
    for row in provider_result.result_rows:
        npi, name, org_id, org_name, city, rate, rate_count, billing_cls, payer, medicare = row

        pct_medicare = None
        if medicare and medicare > 0:
            pct_medicare = (rate / medicare) * 100

        providers.append(ProviderRate(
            npi=npi,
            name=name or "",
            master_org_id=org_id,
            master_org_name=org_name,
            city=city,
            rate=rate,
            pct_medicare=pct_medicare,
            billing_class=billing_cls or "",
            payer_name=payer or "",
        ))

    return PriceBenchmarkResponse(
        distributions=distributions,
        providers=providers,
        total_providers=len(providers),
    )

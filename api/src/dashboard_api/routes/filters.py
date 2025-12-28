"""Filter options endpoint - returns available filter values."""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from ..deps import ClickHouseDep
from ..models import FilterOptions, TracerCode

router = APIRouter()


@router.get("/filters", response_model=FilterOptions)
async def get_filters(ch: ClickHouseDep) -> FilterOptions:
    """
    Get available filter options from the database.

    Returns cities, tracer codes, payers, and years that have data.
    """
    # Get cities from golden_dictionary
    # Filter out invalid values: zip codes, street addresses, suite numbers, PO boxes
    # Valid city names: don't start with numbers, don't contain digits,
    # don't contain address keywords, reasonable length
    cities_query = """
    SELECT DISTINCT address_city
    FROM tic.golden_dictionary
    WHERE address_city != ''
      AND address_city IS NOT NULL
      AND length(address_city) >= 3
      AND length(address_city) <= 30
      AND NOT match(address_city, '^[0-9]')
      AND NOT match(address_city, '[0-9]')
      AND NOT match(upper(address_city), '.*(SUITE|STE|BLVD|BOULEVARD|LANE|LN|STREET|ST\\s|AVE|AVENUE|ROAD|RD|DRIVE|DR|WAY|COURT|CT|CIRCLE|CIR|PLAZA|PO BOX|P\\.O\\.|PMB|UNIT|FLOOR|BLDG|BUILDING|#).*')
    ORDER BY address_city
    LIMIT 100
    """
    cities_result = ch.query(cities_query)
    cities = [row[0] for row in cities_result.result_rows]

    # Get top tracer codes by volume with descriptions from Medicare fee schedule
    tracer_query = """
    SELECT
        r.billing_code,
        COALESCE(m.description, '') as description,
        count() as volume
    FROM tic.negotiated_rates_v2 r
    LEFT JOIN tic.medicare_fee_schedule m ON r.billing_code = m.hcpcs_code
    WHERE r.billing_code != ''
    GROUP BY r.billing_code, m.description
    ORDER BY volume DESC
    LIMIT 50
    """
    tracer_result = ch.query(tracer_query)
    tracer_codes = [
        TracerCode(code=row[0], description=row[1] or "", volume=row[2])
        for row in tracer_result.result_rows
    ]

    # Get payers
    payers_query = """
    SELECT DISTINCT payer_name
    FROM tic.negotiated_rates_v2
    WHERE payer_name != ''
    ORDER BY payer_name
    LIMIT 50
    """
    payers_result = ch.query(payers_query)
    payers = [row[0] for row in payers_result.result_rows]

    # Get years from effective dates
    years_query = """
    SELECT DISTINCT toYear(effective_date) as year
    FROM tic.negotiated_rates_v2
    WHERE effective_date IS NOT NULL
    ORDER BY year DESC
    """
    years_result = ch.query(years_query)
    years = [row[0] for row in years_result.result_rows]

    # Get billing classes
    billing_classes_query = """
    SELECT DISTINCT billing_class
    FROM tic.negotiated_rates_v2
    WHERE billing_class != ''
    ORDER BY billing_class
    """
    billing_result = ch.query(billing_classes_query)
    billing_classes = [row[0] for row in billing_result.result_rows]

    return FilterOptions(
        cities=cities,
        tracer_codes=tracer_codes,
        payers=payers,
        years=years,
        billing_classes=billing_classes,
    )


@router.get("/filters/stats")
async def get_stats(ch: ClickHouseDep) -> JSONResponse:
    """
    Get high-level statistics for the hero dashboard.
    """
    stats_query = """
    SELECT
        count() as total_rates,
        countDistinct(provider_npi) as total_providers,
        countDistinct(payer_name) as total_payers,
        countDistinct(billing_code) as total_codes
    FROM tic.negotiated_rates_v2
    """
    result = ch.query(stats_query)
    row = result.result_rows[0] if result.result_rows else (0, 0, 0, 0)

    return JSONResponse(
        content={
            "total_rates": row[0],
            "total_providers": row[1],
            "total_payers": row[2],
            "total_codes": row[3],
        },
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
            "Expires": "0",
        },
    )

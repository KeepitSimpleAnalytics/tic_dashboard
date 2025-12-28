"""Network integrity endpoints."""

from fastapi import APIRouter, Query

from ..deps import ClickHouseDep
from ..models.network import (
    GeoPoint,
    NetworkIntegrityResponse,
    NetworkSummary,
    TaxonomyBreakdown,
)

router = APIRouter()

# Common taxonomy code to name mapping
TAXONOMY_NAMES = {
    "207R00000X": "Internal Medicine",
    "207Q00000X": "Family Medicine",
    "208600000X": "Surgery",
    "2085R0202X": "Radiology",
    "282N00000X": "General Acute Care Hospital",
    "207RC0000X": "Cardiovascular Disease",
    "2084P0800X": "Psychiatry",
    "207V00000X": "Obstetrics & Gynecology",
    "1223G0001X": "General Practice Dentistry",
    "363L00000X": "Nurse Practitioner",
}


@router.get("/network/integrity", response_model=NetworkIntegrityResponse)
async def get_network_integrity(
    ch: ClickHouseDep,
    cities: str | None = Query(None, description="Comma-separated cities"),
    taxonomies: str | None = Query(None, description="Comma-separated taxonomy codes"),
) -> NetworkIntegrityResponse:
    """
    Get network integrity analysis.

    Returns ghost provider stats, EIN coverage, and taxonomy breakdown.
    """
    # Build WHERE clause
    where_parts = ["1=1"]

    if cities:
        city_list = [c.strip().upper() for c in cities.split(",")]
        where_parts.append(f"upper(address_city) IN ({','.join(repr(c) for c in city_list)})")

    if taxonomies:
        tax_list = [t.strip() for t in taxonomies.split(",")]
        # Check if any taxonomy in the array matches
        tax_conditions = " OR ".join(f"has(splitByChar('|', taxonomy_codes), {repr(t)})" for t in tax_list)
        where_parts.append(f"({tax_conditions})")

    where_clause = " AND ".join(where_parts)

    # Get summary stats
    summary_query = f"""
    SELECT
        count() as total_npis,
        countIf(is_ghost = true) as ghost_count,
        countIf(is_ghost = true) * 100.0 / count() as ghost_pct,
        countIf(ein != '' AND ein IS NOT NULL) * 100.0 / count() as ein_coverage_pct,
        countDistinct(splitByChar('|', taxonomy_codes)[1]) as unique_taxonomies
    FROM tic.golden_dictionary
    WHERE {where_clause}
    """

    summary_result = ch.query(summary_query)
    row = summary_result.result_rows[0] if summary_result.result_rows else (0, 0, 0, 0, 0)

    summary = NetworkSummary(
        total_npis=row[0],
        ghost_count=row[1],
        ghost_pct=round(row[2] or 0, 2),
        ein_coverage_pct=round(row[3] or 0, 2),
        unique_taxonomies=row[4],
    )

    # Get taxonomy breakdown
    taxonomy_query = f"""
    SELECT
        splitByChar('|', taxonomy_codes)[1] as primary_taxonomy,
        count() as count,
        countIf(is_ghost = true) as ghost_count
    FROM tic.golden_dictionary
    WHERE {where_clause} AND taxonomy_codes != ''
    GROUP BY primary_taxonomy
    ORDER BY count DESC
    LIMIT 20
    """

    taxonomy_result = ch.query(taxonomy_query)

    by_taxonomy = [
        TaxonomyBreakdown(
            taxonomy=row[0],
            taxonomy_name=TAXONOMY_NAMES.get(row[0], ""),
            count=row[1],
            ghost_count=row[2],
            ghost_pct=round((row[2] / row[1]) * 100 if row[1] > 0 else 0, 2),
        )
        for row in taxonomy_result.result_rows
    ]

    # Get geographic distribution (aggregate by city for now)
    # Note: Real implementation would need lat/lng from geocoding
    geo_query = f"""
    SELECT
        address_city,
        count() as npi_count,
        countIf(is_ghost = true) as ghost_count,
        countIf(ein != '' AND ein IS NOT NULL) as has_ein_count
    FROM tic.golden_dictionary
    WHERE {where_clause} AND address_city != ''
    GROUP BY address_city
    ORDER BY npi_count DESC
    LIMIT 50
    """

    geo_result = ch.query(geo_query)

    # Hardcoded lat/lng for NC cities (would use geocoding service in production)
    CITY_COORDS = {
        "RALEIGH": (35.7796, -78.6382),
        "DURHAM": (35.9940, -78.8986),
        "CARY": (35.7915, -78.7811),
        "CHAPEL HILL": (35.9132, -79.0558),
        "CHARLOTTE": (35.2271, -80.8431),
        "GREENSBORO": (36.0726, -79.7920),
        "WINSTON-SALEM": (36.0999, -80.2442),
        "FAYETTEVILLE": (35.0527, -78.8784),
    }

    geo_points = []
    for row in geo_result.result_rows:
        city, npi_count, ghost_count, has_ein = row
        coords = CITY_COORDS.get(city.upper(), (35.7796, -78.6382))  # Default to Raleigh

        geo_points.append(GeoPoint(
            lat=coords[0],
            lng=coords[1],
            city=city,
            npi_count=npi_count,
            ghost_count=ghost_count,
            ghost_pct=round((ghost_count / npi_count) * 100 if npi_count > 0 else 0, 2),
            has_ein_count=has_ein,
        ))

    return NetworkIntegrityResponse(
        summary=summary,
        by_taxonomy=by_taxonomy,
        geo_points=geo_points,
    )

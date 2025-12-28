#!/usr/bin/env python3
"""
HCPCS Level II Code Loader for ClickHouse

Downloads and loads CMS HCPCS Alpha-Numeric files into the tic.hcpcs_codes table.

Usage:
    python load_hcpcs.py                           # Load from local file
    python load_hcpcs.py --download                # Download latest and load
    python load_hcpcs.py --quarter 2026Q1          # Specify quarter
    python load_hcpcs.py --file path/to/file.txt   # Load specific file

Source: https://www.cms.gov/medicare/coding-billing/healthcare-common-procedure-system/quarterly-update
"""

import argparse
import os
import re
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Optional
from urllib.request import urlretrieve

# clickhouse_connect imported lazily in load_to_clickhouse()

# CMS HCPCS download URLs by quarter
HCPCS_URLS = {
    "2026Q1": "https://www.cms.gov/files/zip/january-2026-alpha-numeric-hcpcs-file.zip",
    "2025Q4": "https://www.cms.gov/files/zip/october-2025-alpha-numeric-hcpcs-file.zip",
    "2025Q3": "https://www.cms.gov/files/zip/july-2025-alpha-numeric-hcpcs-file.zip",
    "2025Q2": "https://www.cms.gov/files/zip/april-2025-alpha-numeric-hcpcs-file.zip",
}

# Fixed-width field positions (0-indexed) based on CMS record layout
FIELDS = {
    "hcpcs_code": (0, 5),           # HCPCS Code
    "seq_num": (5, 10),             # Sequence Number
    "rec_id": (10, 11),             # Record ID (3=proc first, 4=proc cont, 7=mod first, 8=mod cont)
    "long_desc": (11, 91),          # Long Description (80 chars)
    "short_desc": (91, 119),        # Short Description (28 chars)
    "pricing_1": (119, 121),        # Pricing Indicator 1
    "pricing_2": (121, 123),        # Pricing Indicator 2
    "pricing_3": (123, 125),        # Pricing Indicator 3
    "pricing_4": (125, 127),        # Pricing Indicator 4
    "multi_pricing": (127, 128),    # Multiple Pricing Indicator
    "coverage_code": (229, 230),    # Coverage Code
    "asc_indicator": (230, 232),    # ASC Payment Group
    "asc_date": (232, 240),         # ASC Effective Date (YYYYMMDD)
    "betos_code": (256, 259),       # BETOS Code
    "type_of_service": (260, 261),  # Type of Service
    "anesthesia_units": (265, 268), # Anesthesia Base Units
    "add_date": (268, 276),         # Code Added Date (YYYYMMDD)
    "effective_date": (276, 284),   # Action Effective Date (YYYYMMDD)
    "termination_date": (284, 292), # Termination Date (YYYYMMDD)
    "action_code": (292, 293),      # Action Code
}


def parse_date(date_str: str) -> Optional[str]:
    """Parse YYYYMMDD date string to YYYY-MM-DD or None."""
    date_str = date_str.strip()
    if not date_str or date_str == "00000000" or len(date_str) != 8:
        return None
    try:
        return f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]}"
    except Exception:
        return None


def extract_field(line: str, field_name: str) -> str:
    """Extract a field from a fixed-width line."""
    start, end = FIELDS[field_name]
    if len(line) < end:
        return ""
    return line[start:end].strip()


def download_hcpcs(quarter: str, dest_dir: Path) -> Path:
    """Download HCPCS ZIP file from CMS."""
    if quarter not in HCPCS_URLS:
        available = ", ".join(sorted(HCPCS_URLS.keys(), reverse=True))
        raise ValueError(f"Unknown quarter: {quarter}. Available: {available}")

    url = HCPCS_URLS[quarter]
    zip_path = dest_dir / f"hcpcs_{quarter.lower()}.zip"

    print(f"Downloading {url}...")
    urlretrieve(url, zip_path)
    print(f"  Saved to {zip_path}")

    # Extract
    with zipfile.ZipFile(zip_path, "r") as zf:
        for name in zf.namelist():
            if name.endswith(".txt") and "ANWEB" in name.upper() and "recordlayout" not in name.lower():
                print(f"  Extracting {name}...")
                zf.extract(name, dest_dir)
                return dest_dir / name

    raise FileNotFoundError("No HCPCS data file found in ZIP")


def parse_hcpcs_file(file_path: Path, quarter: str) -> list[dict]:
    """Parse HCPCS fixed-width file into records."""
    records = {}  # hcpcs_code -> record dict
    continuation_desc = {}  # hcpcs_code -> list of continuation lines

    with open(file_path, "r", encoding="latin-1") as f:
        for line in f:
            if len(line) < 120:
                continue

            rec_id = extract_field(line, "rec_id")
            hcpcs_code = extract_field(line, "hcpcs_code")

            if not hcpcs_code:
                continue

            # Record ID 3 = First line of procedure code (with all data fields)
            # Record ID 4 = Continuation of long description
            # Record ID 7 = First line of modifier (skip for now - modifiers have 2-char codes)
            # Record ID 8 = Continuation of modifier description

            if rec_id == "3":
                # Primary procedure record
                pricing = extract_field(line, "pricing_1")
                if not pricing:
                    pricing = extract_field(line, "pricing_2")

                records[hcpcs_code] = {
                    "hcpcs_code": hcpcs_code,
                    "short_description": extract_field(line, "short_desc"),
                    "long_description": extract_field(line, "long_desc"),
                    "pricing_indicator": pricing,
                    "coverage_code": extract_field(line, "coverage_code"),
                    "betos_code": extract_field(line, "betos_code"),
                    "type_of_service": extract_field(line, "type_of_service"),
                    "asc_indicator": extract_field(line, "asc_indicator"),
                    "asc_effective_date": parse_date(extract_field(line, "asc_date")),
                    "add_date": parse_date(extract_field(line, "add_date")),
                    "effective_date": parse_date(extract_field(line, "effective_date")),
                    "termination_date": parse_date(extract_field(line, "termination_date")),
                    "action_code": extract_field(line, "action_code"),
                    "anesthesia_base_units": int(extract_field(line, "anesthesia_units") or "0"),
                    "source_file": file_path.name,
                    "source_quarter": quarter,
                }
                continuation_desc[hcpcs_code] = []

            elif rec_id == "4" and hcpcs_code in records:
                # Continuation line - append to long description
                cont_text = extract_field(line, "long_desc")
                if cont_text:
                    continuation_desc[hcpcs_code].append(cont_text)

    # Merge continuation descriptions
    for code, continuations in continuation_desc.items():
        if continuations and code in records:
            full_desc = records[code]["long_description"]
            for cont in continuations:
                full_desc += " " + cont
            records[code]["long_description"] = full_desc.strip()

    return list(records.values())


def load_to_clickhouse(
    records: list[dict],
    host: str = "localhost",
    port: int = 8123,
    database: str = "tic",
    username: str = "default",
    password: str = "",
):
    """Load records into ClickHouse."""
    import clickhouse_connect

    client = clickhouse_connect.get_client(
        host=host,
        port=port,
        database=database,
        username=username,
        password=password,
    )

    # Columns to insert (must match table schema order)
    columns = [
        "hcpcs_code",
        "short_description",
        "long_description",
        "pricing_indicator",
        "coverage_code",
        "betos_code",
        "type_of_service",
        "asc_indicator",
        "asc_effective_date",
        "add_date",
        "effective_date",
        "termination_date",
        "action_code",
        "anesthesia_base_units",
        "source_file",
        "source_quarter",
    ]

    # Convert to rows
    rows = []
    for rec in records:
        row = [rec.get(col) for col in columns]
        rows.append(row)

    print(f"Inserting {len(rows):,} records into {database}.hcpcs_codes...")
    client.insert("hcpcs_codes", rows, column_names=columns)
    print("  Done!")

    # Verify
    count = client.query("SELECT count() FROM hcpcs_codes").result_rows[0][0]
    print(f"  Total records in table: {count:,}")


def main():
    parser = argparse.ArgumentParser(description="Load CMS HCPCS codes into ClickHouse")
    parser.add_argument("--download", action="store_true", help="Download from CMS")
    parser.add_argument("--quarter", default="2026Q1", help="Quarter to download (e.g., 2026Q1)")
    parser.add_argument("--file", type=Path, help="Path to local HCPCS .txt file")
    parser.add_argument("--host", default=os.environ.get("CLICKHOUSE_HOST", "localhost"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("CLICKHOUSE_PORT", "8123")))
    parser.add_argument("--database", default=os.environ.get("CLICKHOUSE_DATABASE", "tic"))
    parser.add_argument("--username", default=os.environ.get("CLICKHOUSE_USER", "default"))
    parser.add_argument("--password", default=os.environ.get("CLICKHOUSE_PASSWORD", ""))
    parser.add_argument("--dry-run", action="store_true", help="Parse only, don't load")

    args = parser.parse_args()

    # Determine data file
    if args.file:
        data_file = args.file
        quarter = args.quarter
    elif args.download:
        data_dir = Path(__file__).parent.parent / "data" / "hcpcs"
        data_dir.mkdir(parents=True, exist_ok=True)
        data_file = download_hcpcs(args.quarter, data_dir)
        quarter = args.quarter
    else:
        # Look for existing file
        data_dir = Path(__file__).parent.parent / "data" / "hcpcs"
        candidates = list(data_dir.glob("*ANWEB*.txt"))
        if not candidates:
            print("No HCPCS file found. Use --download or --file")
            sys.exit(1)
        data_file = candidates[0]
        quarter = args.quarter

    print(f"Parsing {data_file}...")
    records = parse_hcpcs_file(data_file, quarter)
    print(f"  Parsed {len(records):,} HCPCS codes")

    # Show sample
    print("\n--- Sample Records ---")
    for rec in records[:5]:
        print(f"  {rec['hcpcs_code']}: {rec['short_description']}")
        print(f"    Long: {rec['long_description'][:80]}...")

    if args.dry_run:
        print("\nDry run - skipping database load")
        return

    load_to_clickhouse(
        records,
        host=args.host,
        port=args.port,
        database=args.database,
        username=args.username,
        password=args.password,
    )


if __name__ == "__main__":
    main()

-- HCPCS Level II Reference Table
-- Source: CMS Quarterly HCPCS Alpha-Numeric File
-- https://www.cms.gov/medicare/coding-billing/healthcare-common-procedure-system/quarterly-update

CREATE TABLE IF NOT EXISTS tic.hcpcs_codes
(
    -- Core identifiers
    hcpcs_code          String          COMMENT 'HCPCS Level II code (A0000-V9999)',

    -- Descriptions
    short_description   String          COMMENT 'Short description (28 chars max)',
    long_description    String          COMMENT 'Full description (may span multiple lines)',

    -- Pricing and coverage
    pricing_indicator   LowCardinality(String)  COMMENT 'Pricing methodology code (00-99)',
    coverage_code       LowCardinality(String)  COMMENT 'Medicare coverage status (C/D/I/M/S)',

    -- Type of service
    betos_code          LowCardinality(String)  COMMENT 'Berenson-Eggers Type of Service code',
    type_of_service     LowCardinality(String)  COMMENT 'CMS Type of Service code',

    -- ASC (Ambulatory Surgical Center)
    asc_indicator       LowCardinality(String)  COMMENT 'ASC payment indicator (YY=approved)',
    asc_effective_date  Nullable(Date)          COMMENT 'Date assigned to ASC payment group',

    -- Dates
    add_date            Nullable(Date)          COMMENT 'Date code was added to HCPCS',
    effective_date      Nullable(Date)          COMMENT 'Effective date of last action',
    termination_date    Nullable(Date)          COMMENT 'Last date code may be used',

    -- Status
    action_code         LowCardinality(String)  COMMENT 'Last action (A=Add, C=Change, D=Discontinue, N=No change)',

    -- Anesthesia
    anesthesia_base_units   UInt8               COMMENT 'Anesthesia base units (0-255)',

    -- Metadata
    source_file         String                  COMMENT 'Source CMS file name',
    source_quarter      String                  COMMENT 'Quarter/year of source file (e.g., 2026Q1)',
    loaded_at           DateTime DEFAULT now()  COMMENT 'Record load timestamp'
)
ENGINE = ReplacingMergeTree(loaded_at)
ORDER BY (hcpcs_code)
COMMENT 'HCPCS Level II codes with descriptions and Medicare administrative data';

-- Useful for description searches
ALTER TABLE tic.hcpcs_codes ADD INDEX idx_short_desc short_description TYPE tokenbf_v1(10240, 3, 0) GRANULARITY 4;
ALTER TABLE tic.hcpcs_codes ADD INDEX idx_long_desc long_description TYPE tokenbf_v1(10240, 3, 0) GRANULARITY 4;

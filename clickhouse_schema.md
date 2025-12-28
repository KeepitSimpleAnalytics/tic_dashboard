# TiC ClickHouse Schema Documentation

**Generated**: 2025-12-25
**Database**: `tic`
**Version**: 2.0

---

## Table of Contents

1. [Entity Relationship Diagram](#entity-relationship-diagram)
2. [Schema Overview](#schema-overview)
3. [Core Tables](#core-tables)
   - [negotiated_rates_v2](#negotiated_rates_v2)
   - [golden_dictionary](#golden_dictionary)
   - [medicare_fee_schedule](#medicare_fee_schedule)
   - [provider_npis](#provider_npis)
4. [Staging Tables](#staging-tables)
   - [staging_rates_raw](#staging_rates_raw)
   - [staging_provider_refs](#staging_provider_refs)
   - [staging_external_refs](#staging_external_refs)
   - [staging_batch_metadata](#staging_batch_metadata)
5. [Pipeline Tables](#pipeline-tables)
   - [pipeline_jobs](#pipeline_jobs)
   - [pipeline_logs](#pipeline_logs)
   - [layer_progress](#layer_progress)
   - [mrf_files](#mrf_files)
6. [Data Dictionary](#data-dictionary)

---

## Entity Relationship Diagram

```mermaid
erDiagram
    %% Core Data Flow
    staging_rates_raw ||--o{ staging_provider_refs : "provider_group_id"
    staging_rates_raw ||--o{ negotiated_rates_v2 : "joins via source_file"
    staging_provider_refs ||--o{ negotiated_rates_v2 : "provides NPI"

    %% Reference Data
    negotiated_rates_v2 }o--|| golden_dictionary : "provider_npi = npi"
    negotiated_rates_v2 }o--|| medicare_fee_schedule : "billing_code = hcpcs_code"
    golden_dictionary }o--|| provider_npis : "npi"

    %% Pipeline Tracking
    pipeline_jobs ||--o{ pipeline_logs : "run_id"
    pipeline_jobs ||--o{ layer_progress : "run_id"
    pipeline_jobs ||--o{ mrf_files : "run_id"
    mrf_files ||--o{ staging_batch_metadata : "source_file"
    staging_batch_metadata ||--o{ staging_rates_raw : "batch_id"
    staging_batch_metadata ||--o{ staging_provider_refs : "batch_id"
    staging_batch_metadata ||--o{ staging_external_refs : "batch_id"

    %% Table Definitions
    negotiated_rates_v2 {
        UUID rate_id PK
        String provider_npi FK
        String billing_code
        Decimal negotiated_rate
        String payer_name
        String source_file
    }

    golden_dictionary {
        String npi PK
        String master_org_id
        String master_org_name
        String ein
    }

    medicare_fee_schedule {
        String hcpcs_code PK
        Decimal facility_rate
        Decimal non_facility_rate
        Decimal work_rvu
    }

    staging_rates_raw {
        String batch_id FK
        String rate_id
        String provider_group_id
        Decimal negotiated_rate
    }

    staging_provider_refs {
        String batch_id FK
        String provider_group_id
        String npi
    }
```

---

## Schema Overview

### Table Categories

| Category | Tables | Purpose |
|----------|--------|---------|
| **Core** | `negotiated_rates_v2`, `golden_dictionary`, `medicare_fee_schedule`, `provider_npis` | Production data for API queries |
| **Staging** | `staging_rates_raw`, `staging_provider_refs`, `staging_external_refs`, `staging_batch_metadata` | Intermediate storage during MRF extraction |
| **Pipeline** | `pipeline_jobs`, `pipeline_logs`, `layer_progress`, `mrf_files` | Job tracking and orchestration |

### Current Data Volumes

| Table | Row Count | Description |
|-------|-----------|-------------|
| `negotiated_rates_v2` | 870,680,662 | Final joined rates with provider NPIs |
| `staging_provider_refs` | 399,893,656 | Provider group → NPI mappings from MRFs |
| `staging_rates_raw` | 73,917,184 | Raw extracted rates before join |
| `provider_npis` | 9,276,626 | NPPES provider registry |
| `golden_dictionary` | 1,262,005 | Master organization mappings |
| `medicare_fee_schedule` | 16,647 | CMS Physician Fee Schedule |
| `mrf_files` | 1,332 | Tracked MRF file URLs |
| `pipeline_jobs` | 170 | Pipeline execution history |

---

## Core Tables

### negotiated_rates_v2

**Purpose**: Final production table containing negotiated rates joined with provider NPIs. This is the primary table for API queries.

**Engine**: `MergeTree()`
**Order By**: `(payer_id, billing_code, provider_npi)`

| Column | Type | Default | Nullable | Description |
|--------|------|---------|----------|-------------|
| `rate_id` | UUID | `generateUUIDv4()` | No | Unique identifier for each rate record |
| `provider_npi` | String | - | No | 10-digit National Provider Identifier |
| `provider_name` | String | - | Yes | Provider organization or individual name |
| `tin` | String | - | No | Tax Identification Number |
| `tin_type` | LowCardinality(String) | - | No | TIN type: 'ein' or 'npi' |
| `billing_code` | String | - | No | CPT/HCPCS procedure code (5 chars) |
| `billing_code_type` | LowCardinality(String) | - | No | Code type: 'CPT', 'HCPCS', 'DRG', etc. |
| `billing_code_modifier` | String | - | Yes | Modifier codes (e.g., '26', 'TC') |
| `billing_class` | LowCardinality(String) | - | No | 'institutional', 'professional', or empty |
| `negotiated_rate` | Decimal(12,2) | - | No | Dollar amount of negotiated rate |
| `negotiated_type` | LowCardinality(String) | - | No | 'negotiated', 'fee schedule', 'derived', etc. |
| `payer_id` | String | - | No | Internal payer identifier |
| `payer_name` | String | - | No | Insurance company name |
| `plan_id` | String | - | Yes | Insurance plan identifier |
| `plan_name` | String | - | Yes | Insurance plan name |
| `service_code` | String | - | Yes | Place of service code |
| `effective_date` | Date | - | No | Rate effective date |
| `expiration_date` | Date | - | Yes | Rate expiration date |
| `source_file` | String | - | No | Source MRF filename for audit |
| `created_at` | DateTime | `now()` | No | Record creation timestamp |

**Key Relationships**:
- `provider_npi` → `golden_dictionary.npi` (provider master data)
- `billing_code` → `medicare_fee_schedule.hcpcs_code` (benchmark rates)

---

### golden_dictionary

**Purpose**: Master organization mapping table that consolidates NPIs into parent organizations. Used to group related providers (e.g., hospital subsidiaries) under a single master organization.

**Engine**: `ReplacingMergeTree(updated_at)`
**Order By**: `(master_org_id, npi)`

| Column | Type | Default | Nullable | Description |
|--------|------|---------|----------|-------------|
| `master_org_id` | String | - | No | Unique identifier for the master organization |
| `master_org_name` | String | - | No | Display name of the master organization |
| `npi` | String | - | No | 10-digit NPI (unique per record) |
| `ein` | String | - | Yes | Employer Identification Number |
| `taxonomy_codes` | String | - | No | Pipe-separated taxonomy codes |
| `address_city` | String | - | Yes | City from NPPES |
| `address_state` | String | - | Yes | 2-letter state code |
| `address_zip` | String | - | Yes | ZIP code (5 or 9 digit) |
| `source_confidence` | LowCardinality(String) | 'medium' | No | Confidence level: 'high', 'medium', 'low' |
| `is_ghost` | Bool | false | No | True if NPI found in MRF but not in NPPES |
| `created_at` | DateTime | `now()` | No | Record creation timestamp |
| `updated_at` | DateTime | `now()` | No | Last update timestamp |
| `last_validated_at` | DateTime | `now()` | No | Last NPPES validation timestamp |

**Usage Notes**:
- Master org grouping solves the "Russian Doll" problem where hospital subsidiaries have different NPIs
- `is_ghost` flags NPIs that exist in MRFs but are not in the current NPPES data

---

### medicare_fee_schedule

**Purpose**: CMS Physician Fee Schedule reference data used for benchmarking negotiated rates. Contains national payment amounts and RVU components.

**Engine**: `ReplacingMergeTree()`
**Order By**: `(hcpcs_code, modifier, mac_locality)`

| Column | Type | Default | Nullable | Description |
|--------|------|---------|----------|-------------|
| `hcpcs_code` | String | - | No | 5-character HCPCS/CPT code |
| `modifier` | String | - | Yes | Procedure modifier (e.g., '26', 'TC', 'LT') |
| `description` | String | - | No | Short description of the procedure |
| `mac_locality` | String | - | No | Medicare locality code (default '99' for national) |
| `state` | String | - | Yes | State for locality-specific rates |
| `facility_rate` | Decimal(12,2) | - | Yes | Medicare payment in facility setting |
| `non_facility_rate` | Decimal(12,2) | - | Yes | Medicare payment in office setting |
| `limiting_charge` | Decimal(12,2) | - | Yes | Maximum non-participating provider charge |
| `work_rvu` | Decimal(10,4) | - | Yes | Physician work relative value units |
| `facility_pe_rvu` | Decimal(10,4) | - | Yes | Facility practice expense RVUs |
| `non_facility_pe_rvu` | Decimal(10,4) | - | Yes | Non-facility practice expense RVUs |
| `mp_rvu` | Decimal(10,4) | - | Yes | Malpractice RVUs |
| `conversion_factor` | Decimal(10,4) | - | Yes | Dollar conversion factor ($32.3465 for 2025) |
| `status_code` | LowCardinality(String) | '' | No | CMS status indicator (A=Active, I=Invalid, etc.) |
| `effective_year` | UInt16 | - | No | Fee schedule year |
| `effective_quarter` | UInt8 | - | Yes | Quarter within year (1-4) |
| `global_days` | Int16 | - | Yes | Global surgery period (0, 10, 90, or special codes) |
| `source_file` | String | - | No | Source CMS file for audit |

**Payment Calculation**:
```
Facility Rate = (Work RVU + Facility PE RVU + MP RVU) × Conversion Factor
Non-Facility Rate = (Work RVU + Non-Facility PE RVU + MP RVU) × Conversion Factor
```

**Status Codes**:
- `A` = Active (payable code)
- `I` = Invalid for Medicare
- `N` = Non-covered
- `R` = Restricted coverage
- `T` = Injections

---

### provider_npis

**Purpose**: Complete NPPES (National Plan and Provider Enumeration System) registry. Contains all registered healthcare providers in the US.

**Engine**: `ReplacingMergeTree(updated_at)`
**Order By**: `(npi)`

| Column | Type | Default | Nullable | Description |
|--------|------|---------|----------|-------------|
| `npi` | FixedString(10) | - | No | 10-digit National Provider Identifier |
| `entity_type` | LowCardinality(String) | - | No | '1' = Individual, '2' = Organization |
| `organization_name` | String | - | Yes | Name for Type 2 (organization) providers |
| `last_name` | String | - | Yes | Last name for Type 1 (individual) providers |
| `first_name` | String | - | Yes | First name for Type 1 providers |
| `credential` | String | - | Yes | Professional credentials (MD, DO, NP, etc.) |
| `address_line1` | String | - | Yes | Practice location address |
| `city` | String | - | Yes | City |
| `state` | FixedString(2) | - | Yes | 2-letter state code |
| `zip_code` | String | - | Yes | ZIP code |
| `phone` | String | - | Yes | Phone number |
| `enumeration_date` | Date | - | Yes | Date NPI was assigned |
| `last_update_date` | Date | - | Yes | Last NPPES update |
| `deactivation_date` | Date | - | Yes | NPI deactivation date (if applicable) |
| `primary_taxonomy_code` | LowCardinality(String) | - | Yes | Primary healthcare taxonomy code |
| `taxonomy_codes` | Array(LowCardinality(String)) | - | No | All taxonomy codes |
| `ein` | String | - | Yes | Employer Identification Number |
| `parent_org_lbn` | String | - | Yes | Parent organization legal business name |
| `npi_status` | LowCardinality(String) | 'active' | No | 'active' or 'deactivated' |
| `source_file` | String | - | No | NPPES source file |
| `data_month` | String | - | No | NPPES data month (YYYY-MM) |

**Entity Types**:
- Type 1: Individual practitioners (physicians, nurses, therapists)
- Type 2: Organizations (hospitals, clinics, group practices)

---

## Staging Tables

### staging_rates_raw

**Purpose**: Raw rate records extracted from MRF files before joining with provider references. Uses `provider_group_id` as a pointer to the provider_references section.

**Engine**: `MergeTree()`
**Order By**: `(batch_id, provider_group_id, billing_code)`

| Column | Type | Default | Nullable | Description |
|--------|------|---------|----------|-------------|
| `batch_id` | String | - | No | Extraction batch identifier |
| `rate_id` | String | - | No | Unique rate identifier within batch |
| `provider_group_id` | String | - | No | Pointer to provider_references section |
| `billing_code` | String | - | No | CPT/HCPCS code |
| `billing_code_type` | LowCardinality(String) | 'CPT' | No | Code type |
| `billing_class` | LowCardinality(String) | '' | No | Billing class |
| `negotiated_rate` | Decimal(18,2) | - | No | Dollar amount |
| `negotiated_type` | LowCardinality(String) | 'negotiated' | No | Rate type |
| `payer_name` | String | - | No | Payer name |
| `plan_name` | String | '' | No | Plan name |
| `bucket_id` | UInt16 | 0 | No | Partition bucket for parallel processing |
| `source_file` | String | '' | No | Source MRF filename |
| `inserted_at` | DateTime | `now()` | No | Insert timestamp |

**Notes**:
- The `provider_group_id` is NOT the NPI - it's a reference to the provider_references section
- Must be joined with `staging_provider_refs` to get actual NPIs

---

### staging_provider_refs

**Purpose**: Provider reference mappings extracted from the `provider_references` section of MRF files. Maps `provider_group_id` to actual NPIs.

**Engine**: `MergeTree()`
**Order By**: `(batch_id, provider_group_id, npi)`

| Column | Type | Default | Nullable | Description |
|--------|------|---------|----------|-------------|
| `batch_id` | String | - | No | Extraction batch identifier |
| `provider_group_id` | String | - | No | Provider group reference ID from MRF |
| `npi` | String | - | No | 10-digit NPI from provider_groups array |
| `tin_type` | LowCardinality(String) | '' | No | TIN type: 'ein' or 'npi' |
| `tin_value` | String | '' | No | Tax ID value |
| `bucket_id` | UInt16 | 0 | No | Partition bucket |
| `source_file` | String | '' | No | Source MRF filename |
| `inserted_at` | DateTime | `now()` | No | Insert timestamp |

**Join Pattern**:
```sql
SELECT r.*, pr.npi
FROM staging_rates_raw r
INNER JOIN staging_provider_refs pr
    ON r.source_file = pr.source_file
    AND r.provider_group_id = pr.provider_group_id
```

---

### staging_external_refs

**Purpose**: Tracks external provider reference URLs that need to be fetched separately. Some MRFs reference provider data from external JSON files.

**Engine**: `ReplacingMergeTree(fetched_at)`
**Order By**: `(batch_id, provider_group_id, location_url)`

| Column | Type | Default | Nullable | Description |
|--------|------|---------|----------|-------------|
| `batch_id` | String | - | No | Extraction batch identifier |
| `provider_group_id` | String | - | No | Provider group reference ID |
| `location_url` | String | - | No | URL to external provider JSON |
| `status` | LowCardinality(String) | 'pending' | No | 'pending', 'fetched', 'failed' |
| `fetched_at` | DateTime | - | Yes | Fetch completion timestamp |
| `error_message` | String | - | Yes | Error details if fetch failed |
| `provider_data_rows` | UInt32 | 0 | No | Number of providers fetched |
| `inserted_at` | DateTime | `now()` | No | Insert timestamp |

---

### staging_batch_metadata

**Purpose**: Tracks the status and statistics of each MRF extraction batch.

**Engine**: `ReplacingMergeTree(completed_at)`
**Order By**: `(batch_id)`

| Column | Type | Default | Nullable | Description |
|--------|------|---------|----------|-------------|
| `batch_id` | String | - | No | Unique batch identifier |
| `run_id` | String | - | No | Pipeline run identifier |
| `payer_id` | String | - | No | Payer identifier |
| `source_file` | String | - | No | MRF filename |
| `file_size_bytes` | UInt64 | 0 | No | MRF file size |
| `status` | LowCardinality(String) | 'extracting' | No | 'extracting', 'extracted', 'joining', 'completed', 'failed' |
| `provider_refs_count` | UInt64 | 0 | No | Number of provider references extracted |
| `rates_count` | UInt64 | 0 | No | Number of raw rates extracted |
| `external_refs_count` | UInt32 | 0 | No | Number of external references found |
| `started_at` | DateTime | `now()` | No | Extraction start time |
| `extracted_at` | DateTime | - | Yes | Extraction completion time |
| `joined_at` | DateTime | - | Yes | Join completion time |
| `completed_at` | DateTime | - | Yes | Full completion time |
| `error_message` | String | - | Yes | Error details if failed |
| `joined_rows` | UInt64 | 0 | No | Number of rows after join |
| `unmatched_rates` | UInt64 | 0 | No | Rates without matching provider refs |

---

## Pipeline Tables

### pipeline_jobs

**Purpose**: Tracks pipeline job execution including status, timing, and configuration.

**Engine**: `ReplacingMergeTree(updated_at)`
**Order By**: `(run_id)`

| Column | Type | Default | Nullable | Description |
|--------|------|---------|----------|-------------|
| `run_id` | String | - | No | Unique job identifier (timestamp_payer format) |
| `status` | LowCardinality(String) | - | No | 'pending', 'running', 'completed', 'failed' |
| `started_at` | DateTime64(3) | - | No | Job start timestamp |
| `completed_at` | DateTime64(3) | - | Yes | Job completion timestamp |
| `payer_id` | String | - | Yes | Target payer identifier |
| `payer_name` | String | - | Yes | Target payer name |
| `current_layer` | String | - | Yes | Currently executing layer |
| `current_node` | String | - | Yes | Currently executing node |
| `layers` | String | '{}' | No | JSON: Layer status dictionary |
| `nodes` | String | '{}' | No | JSON: Node status dictionary |
| `config` | String | '{}' | No | JSON: Job configuration |
| `error_message` | String | - | Yes | Error details if failed |

---

### pipeline_logs

**Purpose**: Stores pipeline execution logs for debugging and monitoring.

**Engine**: `MergeTree()`
**Order By**: `(run_id, timestamp)`
**TTL**: 30 days

| Column | Type | Default | Nullable | Description |
|--------|------|---------|----------|-------------|
| `run_id` | String | - | No | Job identifier |
| `timestamp` | DateTime64(3) | - | No | Log timestamp |
| `level` | LowCardinality(String) | - | No | 'DEBUG', 'INFO', 'WARNING', 'ERROR' |
| `layer` | String | - | Yes | Layer name (e.g., 'layer2', 'layer4') |
| `phase` | String | - | Yes | Processing phase |
| `message` | String | - | No | Log message content |

---

### layer_progress

**Purpose**: Tracks progress of individual layers within a pipeline run.

**Engine**: `ReplacingMergeTree(updated_at)`
**Order By**: `(run_id, layer_id)`

| Column | Type | Default | Nullable | Description |
|--------|------|---------|----------|-------------|
| `run_id` | String | - | No | Job identifier |
| `layer_id` | String | - | No | Layer identifier (e.g., 'layer0') |
| `layer_name` | String | - | No | Human-readable layer name |
| `status` | LowCardinality(String) | - | No | 'pending', 'running', 'completed', 'failed' |
| `started_at` | DateTime64(3) | - | Yes | Layer start time |
| `completed_at` | DateTime64(3) | - | Yes | Layer completion time |
| `node_count` | UInt32 | 0 | No | Total nodes in layer |
| `nodes_completed` | UInt32 | 0 | No | Nodes completed |
| `error_message` | String | - | Yes | Error details if failed |

---

### mrf_files

**Purpose**: Tracks MRF file URLs discovered from payer Table of Contents files.

**Engine**: `ReplacingMergeTree(updated_at)`
**Order By**: `(run_id, payer_id, url)`

| Column | Type | Default | Nullable | Description |
|--------|------|---------|----------|-------------|
| `run_id` | String | - | No | Discovery run identifier |
| `payer_id` | String | - | No | Payer identifier |
| `url` | String | - | No | MRF file URL |
| `description` | String | '' | No | File description from TOC |
| `file_type` | LowCardinality(String) | 'in_network' | No | 'in_network', 'allowed_amounts', 'toc' |
| `priority` | Int32 | 2 | No | Processing priority (1=high, 3=low) |
| `status` | LowCardinality(String) | 'pending' | No | 'pending', 'downloading', 'processing', 'completed', 'failed' |
| `local_path` | String | - | Yes | Local file path after download |
| `file_size_bytes` | UInt64 | - | Yes | File size |
| `rates_extracted` | UInt64 | - | Yes | Rates extracted from file |
| `provider_refs_count` | UInt64 | - | Yes | Provider refs extracted |
| `error_message` | String | - | Yes | Error details if failed |
| `retry_count` | UInt8 | 0 | No | Number of retry attempts |
| `discovered_at` | DateTime | `now()` | No | URL discovery timestamp |
| `started_at` | DateTime | - | Yes | Processing start time |
| `completed_at` | DateTime | - | Yes | Processing completion time |

---

## Data Dictionary

### Common Field Definitions

| Field Name | Standard Definition |
|------------|---------------------|
| `npi` | National Provider Identifier - 10-digit unique identifier assigned by CMS to healthcare providers |
| `ein` | Employer Identification Number - 9-digit tax ID for organizations |
| `tin` | Tax Identification Number - Either an EIN or SSN used for tax purposes |
| `billing_code` | CPT (Current Procedural Terminology) or HCPCS (Healthcare Common Procedure Coding System) code |
| `billing_class` | Service category: 'institutional' (facility), 'professional' (physician), or 'outpatient' |
| `negotiated_rate` | Dollar amount agreed between payer and provider for a service |
| `negotiated_type` | Rate category: 'negotiated' (actual rate), 'fee schedule' (reference), 'derived', 'percentage' |
| `taxonomy_code` | Healthcare Provider Taxonomy Code - 10-character alphanumeric code describing provider specialty |
| `source_file` | Original MRF filename used for audit trail and data lineage |
| `batch_id` | Unique identifier for an extraction batch (typically timestamp + random suffix) |
| `run_id` | Pipeline execution identifier (format: YYYYMMDD_HHMMSS_payer) |

### Rate Type Definitions

| Rate Type | Description | Use in Analysis |
|-----------|-------------|-----------------|
| `negotiated` | Actual dollar amount agreed between payer and provider | Primary comparison metric |
| `fee schedule` | Reference to external fee schedule | May require lookup |
| `percentage` | Percentage of billed charges | Exclude - requires chargemaster |
| `per diem` | Daily rate for inpatient stays | Not procedure-comparable |
| `derived` | Calculated from other values | Use with caution |

### Status Code Definitions

| Status | Context | Meaning |
|--------|---------|---------|
| `pending` | Job/File/Batch | Not yet started |
| `running` | Job | Currently executing |
| `extracting` | Batch | Extracting rates from MRF |
| `extracted` | Batch | Extraction complete, awaiting join |
| `joining` | Batch | Joining rates with provider refs |
| `completed` | Job/File/Batch | Successfully finished |
| `failed` | Job/File/Batch | Terminated with error |

---

## Query Examples

### Get rates with Medicare benchmark comparison

```sql
SELECT
    r.billing_code,
    r.payer_name,
    g.master_org_name,
    r.negotiated_rate,
    m.non_facility_rate as medicare_rate,
    r.negotiated_rate / m.non_facility_rate * 100 as pct_of_medicare
FROM tic.negotiated_rates_v2 r
LEFT JOIN tic.golden_dictionary g ON r.provider_npi = g.npi
LEFT JOIN tic.medicare_fee_schedule m ON r.billing_code = m.hcpcs_code
WHERE r.billing_code = '99213'
  AND m.non_facility_rate > 0
ORDER BY pct_of_medicare DESC
LIMIT 100
```

### Find all rates for a provider organization

```sql
SELECT
    r.billing_code,
    r.billing_class,
    r.payer_name,
    r.negotiated_rate,
    r.effective_date
FROM tic.negotiated_rates_v2 r
WHERE r.provider_npi IN (
    SELECT npi FROM tic.golden_dictionary
    WHERE master_org_name ILIKE '%rex hospital%'
)
ORDER BY r.billing_code, r.payer_name
```

### Reconciliation stats by source file

```sql
SELECT
    source_file,
    count() as total_rates,
    countDistinct(provider_npi) as unique_providers,
    countDistinct(billing_code) as unique_codes,
    avg(negotiated_rate) as avg_rate
FROM tic.negotiated_rates_v2
GROUP BY source_file
ORDER BY total_rates DESC
LIMIT 20
```

---

## Maintenance Notes

### Data Retention
- `pipeline_logs`: 30-day TTL recommended
- `staging_*` tables: Can be truncated after successful join to `negotiated_rates_v2`
- `negotiated_rates_v2`: Permanent storage

### Performance Indexes
- Primary ordering keys are optimized for common query patterns
- Consider adding skip indexes for frequently filtered columns
- LowCardinality strings reduce memory for repeated values

### Data Quality
- `is_ghost` in `golden_dictionary` flags NPIs not found in NPPES
- `source_confidence` indicates data quality level
- Always validate NPI length (must be 10 digits)

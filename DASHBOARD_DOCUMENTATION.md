# Raleigh Transparency Studio - Dashboard Documentation

---

# TAB INSIGHTS & BUSINESS VALUE

## Tab 1: Price Benchmarking

### What Insights Users Get:
- **Rate Distribution Analysis**: See how negotiated rates are distributed across providers for specific procedure codes (min, 25th percentile, median, 75th percentile, max)
- **Medicare Comparison**: Understand how commercial rates compare to Medicare fee schedule (e.g., "providers charge 158% of Medicare on average")
- **Provider-Level Transparency**: Identify which specific providers charge the highest/lowest rates for a procedure
- **Payer Variation**: See how rates differ across insurance companies for the same procedure

### Business Value:
- **Contract Negotiations**: Employers/payers can identify providers charging above market rates
- **Cost Containment**: Find lower-cost alternatives for high-volume procedures
- **Benchmark Setting**: Establish fair rate targets for future negotiations
- **Network Design**: Identify high-value providers to include in narrow networks

---

## Tab 2: Network Integrity

### What Insights Users Get:
- **Ghost Provider Detection**: Identify NPIs that appear in payer MRF files but don't exist in current NPPES registry (potentially fraudulent or outdated)
- **EIN Coverage Analysis**: Understand what percentage of providers have valid tax IDs (important for payment integrity)
- **Taxonomy Distribution**: See the specialty mix of providers in a geographic area
- **Geographic Patterns**: Identify cities/regions with high ghost rates or low EIN coverage

### Business Value:
- **Fraud Prevention**: Ghost providers may indicate billing fraud or stale network data
- **Directory Accuracy**: Ensure member directories reflect actual available providers
- **Compliance**: EIN coverage is important for 1099 reporting and payment verification
- **Network Adequacy**: Taxonomy breakdown helps assess if specialty needs are met

---

## Tab 3: Service Mix & Setting Shift

### What Insights Users Get:
- **Billing Class Distribution**: Understand the mix of professional vs institutional claims
- **Place of Service Patterns**: See where care is delivered (office, outpatient hospital, ASC, ER, inpatient)
- **Modifier Usage**: Analyze technical component (TC) vs professional component (26) billing patterns
- **Setting Shift Opportunities**: Model potential savings from moving care to lower-cost settings

### Business Value:
- **Site-of-Service Savings**: Shifting procedures from hospital outpatient to ASC can save 40-60%
- **Billing Pattern Anomalies**: Unusual modifier patterns may indicate upcoding
- **Network Strategy**: Prioritize ASC and office-based providers for cost savings
- **What-If Analysis**: Quantify potential savings from care redirection programs

---

## Tab 4: Medicare Sensitivity

### What Insights Users Get:
- **Rate Outlier Detection**: Identify providers charging >400% or <50% of Medicare (extreme outliers)
- **Market Positioning**: See where providers cluster relative to Medicare benchmarks
- **Volume-Weighted Analysis**: High-volume providers have more impact on total spend
- **Median/Mean Comparisons**: Understand central tendency of market rates

### Business Value:
- **Outlier Negotiations**: Target the most expensive providers for rate reductions
- **Reference-Based Pricing**: Identify providers willing to accept Medicare-based rates
- **Risk Assessment**: Providers far below Medicare may have quality concerns
- **Savings Quantification**: Calculate potential savings if outliers were brought to median

---

## Tab 5: Provider Scorecards

### What Insights Users Get:
- **Organization-Level View**: Aggregate metrics across all NPIs belonging to a health system
- **Confidence Scoring**: Understand data quality/linkage confidence for each organization
- **NPI Drill-Down**: See individual providers within an organization with ghost status
- **Rate Coverage**: How many procedure codes have negotiated rates for this organization

### Business Value:
- **System-Level Negotiations**: Negotiate with health systems rather than individual providers
- **Data Quality Assessment**: Low-confidence organizations may have linking issues
- **Network Composition**: Understand the full scope of a health system's presence
- **Competitive Intelligence**: Compare organizations on pricing and network integrity

---

# ROOT CAUSE: Cities Filter Data Quality Issue

## Problem
The cities filter contains invalid values (zip codes, street names, PO boxes, suite numbers) instead of actual city names.

## Root Cause
The `address_city` field in `tic.golden_dictionary` table contains **raw, uncleansed NPPES data**. The NPPES (National Plan and Provider Enumeration System) is provider-self-reported data with no validation on the city field.

## Technical Details
- **Source Table**: `tic.golden_dictionary.address_city`
- **Data Origin**: NPPES provider registry (CMS)
- **Validation**: None - only filters out NULL and empty strings
- **Examples of Bad Data**: "19131" (zip), "222-19 LINDEN BLVD" (address), "1846 CHARTER LANE SUITE 210" (suite)

## Fix Applied
Added validation to filter only valid city names by excluding:
- Values starting with or containing numbers (zip codes, suite numbers)
- Values containing address keywords (SUITE, BLVD, LANE, STREET, AVE, PO BOX, etc.)
- Values with unreasonable length (<3 or >30 characters)

---

# ALL SQL QUERIES USED IN DASHBOARD

## 1. FILTER QUERIES (api/src/dashboard_api/routes/filters.py)

### 1.1 Get Cities (with validation)
```sql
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
```

### 1.2 Get Tracer Codes (Top 50 by Volume)
```sql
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
```

### 1.3 Get Payers
```sql
SELECT DISTINCT payer_name
FROM tic.negotiated_rates_v2
WHERE payer_name != ''
ORDER BY payer_name
LIMIT 50
```

### 1.4 Get Years
```sql
SELECT DISTINCT toYear(effective_date) as year
FROM tic.negotiated_rates_v2
WHERE effective_date IS NOT NULL
ORDER BY year DESC
```

### 1.5 Get Billing Classes
```sql
SELECT DISTINCT billing_class
FROM tic.negotiated_rates_v2
WHERE billing_class != ''
ORDER BY billing_class
```

### 1.6 Dashboard Hero Stats
```sql
SELECT
    count() as total_rates,
    countDistinct(provider_npi) as total_providers,
    countDistinct(payer_name) as total_payers,
    countDistinct(billing_code) as total_codes
FROM tic.negotiated_rates_v2
```

---

## 2. PRICE BENCHMARKING QUERIES (api/src/dashboard_api/routes/rates.py)

### 2.1 Rate Distribution Statistics
```sql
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
WHERE r.billing_code IN ('99213', '73721')  -- Dynamic: codes from query param
  AND upper(g.address_city) IN ('RALEIGH', 'DURHAM')  -- Optional city filter
GROUP BY r.billing_code, m.description
ORDER BY total_count DESC
```

### 2.2 Provider-Level Rates (Aggregated per Provider)
```sql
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
WHERE r.billing_code IN ('99213', '73721')
GROUP BY r.provider_npi
ORDER BY avg_rate DESC
LIMIT 500
```

---

## 3. NETWORK INTEGRITY QUERIES (api/src/dashboard_api/routes/network.py)

### 3.1 Network Summary Statistics
```sql
SELECT
    count() as total_npis,
    countIf(is_ghost = true) as ghost_count,
    countIf(is_ghost = true) * 100.0 / count() as ghost_pct,
    countIf(ein != '' AND ein IS NOT NULL) * 100.0 / count() as ein_coverage_pct,
    countDistinct(splitByChar('|', taxonomy_codes)[1]) as unique_taxonomies
FROM tic.golden_dictionary
WHERE upper(address_city) IN ('RALEIGH')  -- Optional filter
```

### 3.2 Taxonomy Breakdown
```sql
SELECT
    splitByChar('|', taxonomy_codes)[1] as primary_taxonomy,
    count() as count,
    countIf(is_ghost = true) as ghost_count
FROM tic.golden_dictionary
WHERE taxonomy_codes != ''
GROUP BY primary_taxonomy
ORDER BY count DESC
LIMIT 20
```

### 3.3 Geographic Distribution
```sql
SELECT
    address_city,
    count() as npi_count,
    countIf(is_ghost = true) as ghost_count,
    countIf(ein != '' AND ein IS NOT NULL) as has_ein_count
FROM tic.golden_dictionary
WHERE address_city != ''
GROUP BY address_city
ORDER BY npi_count DESC
LIMIT 50
```

---

## 4. MEDICARE SENSITIVITY QUERIES (api/src/dashboard_api/routes/medicare.py)

### 4.1 Provider Medicare Comparison
```sql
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
WHERE m.non_facility_rate > 0
  AND r.negotiated_rate > 0
GROUP BY r.provider_npi, g.master_org_name, r.provider_name, g.address_city
HAVING pct_medicare > 0
ORDER BY volume DESC
LIMIT 1000
```

---

## 5. ORGANIZATION SCORECARD QUERIES (api/src/dashboard_api/routes/scorecards.py)

### 5.1 Organization List
```sql
SELECT
    master_org_id,
    any(master_org_name) as name,
    any(source_confidence) as confidence,
    count() as npi_count,
    countIf(is_ghost = true) as ghost_count,
    countIf(ein != '' AND ein IS NOT NULL) > 0 as has_ein,
    any(address_city) as city
FROM tic.golden_dictionary
WHERE master_org_id != ''
GROUP BY master_org_id
ORDER BY npi_count DESC
LIMIT 50 OFFSET 0
```

### 5.2 Organization Detail
```sql
SELECT
    master_org_id,
    any(master_org_name) as name,
    any(source_confidence) as confidence,
    count() as npi_count,
    countIf(is_ghost = true) as ghost_count,
    countIf(ein != '' AND ein IS NOT NULL) > 0 as has_ein,
    groupArray(DISTINCT address_city) as cities
FROM tic.golden_dictionary
WHERE master_org_id = 'ORG_ID_HERE'
GROUP BY master_org_id
```

### 5.3 Organization NPI Details
```sql
SELECT
    g.npi,
    COALESCE(p.organization_name, CONCAT(p.first_name, ' ', p.last_name), '') as name,
    splitByChar('|', g.taxonomy_codes)[1] as taxonomy,
    g.address_city,
    g.address_state,
    g.is_ghost
FROM tic.golden_dictionary g
LEFT JOIN tic.provider_npis p ON g.npi = p.npi
WHERE g.master_org_id = 'ORG_ID_HERE'
ORDER BY g.is_ghost ASC, name ASC
LIMIT 100
```

### 5.4 Organization Rate Statistics
```sql
SELECT
    countDistinct(r.billing_code) as tracer_coverage,
    count() as total_rates,
    avg(r.negotiated_rate / m.non_facility_rate * 100) as avg_medicare_pct
FROM tic.negotiated_rates_v2 r
INNER JOIN tic.golden_dictionary g ON r.provider_npi = g.npi
LEFT JOIN tic.medicare_fee_schedule m ON r.billing_code = m.hcpcs_code AND m.modifier = ''
WHERE g.master_org_id = 'ORG_ID_HERE'
  AND m.non_facility_rate > 0
```

### 5.5 Organization Top Codes
```sql
SELECT r.billing_code, count() as cnt
FROM tic.negotiated_rates_v2 r
INNER JOIN tic.golden_dictionary g ON r.provider_npi = g.npi
WHERE g.master_org_id = 'ORG_ID_HERE'
GROUP BY r.billing_code
ORDER BY cnt DESC
LIMIT 10
```

---

# TABLES REFERENCED

| Table | Purpose |
|-------|---------|
| `tic.negotiated_rates_v2` | Main rates table with negotiated prices from payer MRF files |
| `tic.golden_dictionary` | Master provider directory with org linkage, ghost flags, EIN |
| `tic.medicare_fee_schedule` | CMS Medicare fee schedule for benchmark comparison |
| `tic.provider_npis` | NPPES provider details (names, credentials) |

---

# API ENDPOINTS

| Endpoint | Tab | Purpose |
|----------|-----|---------|
| `GET /api/filters` | All | Get available filter options (cities, codes, payers, years) |
| `GET /api/filters/stats` | Header | Dashboard hero statistics |
| `GET /api/rates/tracer` | Price Benchmarking | Rate distributions and provider-level rates |
| `GET /api/network/integrity` | Network Integrity | Ghost stats, EIN coverage, taxonomy breakdown |
| `GET /api/medicare/sensitivity` | Medicare Sensitivity | Provider scatter plot vs Medicare |
| `GET /api/orgs` | Scorecards | Organization list with summary metrics |
| `GET /api/orgs/{id}` | Scorecards | Organization detail with NPIs and rate stats |

# Healthcare Price Transparency - Top 10 High-Impact Business Use Cases

## Data Schema Overview

### Core Tables

| Table | Records | Description |
|-------|---------|-------------|
| `negotiated_rates_v2` | 870.7M | Negotiated rates between payers and providers |
| `golden_dictionary` | 968K | Master provider directory with org linkage |
| `medicare_fee_schedule` | 16.6K | CMS Medicare reimbursement rates |
| `provider_npis` | Full NPPES | Complete NPI registry with demographics |
| `mrf_files` | Pipeline tracking | Source file metadata and processing status |

### Key Dimensions

- **Providers**: 25,798 unique NPIs with rates, 968K in master dictionary
- **Procedures**: 50,237 unique billing codes (CPT, HCPCS, MS-DRG)
- **Geographic**: 101 states/territories, city-level granularity
- **Taxonomy**: Provider specialty classification (200+ categories)
- **Organizations**: Master org ID linkage for health system aggregation

### Key Metrics

- **Negotiated Rate**: Contract price between payer and provider
- **Medicare Rate**: CMS benchmark (facility and non-facility)
- **% of Medicare**: Ratio showing commercial vs Medicare pricing
- **Ghost Status**: Provider validation against active NPPES registry
- **EIN Coverage**: Tax ID availability for payment integrity

---

# USE CASE 1: Contract Negotiation Leverage

## The Business Question
**"Which providers are charging significantly above market rates for high-volume procedures, and what would it cost to bring them to median?"**

Employers and health plans spend millions annually on provider contracts but lack visibility into whether their rates are competitive. This use case identifies overpriced contracts and quantifies the savings opportunity.

## The Solution
Join `negotiated_rates_v2` with `medicare_fee_schedule` to calculate each provider's pricing relative to Medicare and market median. Flag providers >150% of median for targeted renegotiation.

## The Impact

| Metric | Value |
|--------|-------|
| **Typical Rate Variance** | 114% - 223% of Medicare across procedures |
| **Outlier Rates Found** | Up to 8,196,536% of Medicare (data quality flag) |
| **Savings Potential** | 15-30% reduction on targeted contracts |
| **Typical Contract Value** | $50M-$500M annually for mid-size employer |

**Conservative ROI**: If 10% of spend is 50% above median, renegotiating to median = 5% total cost reduction.

## Sample Logic

```sql
-- Find providers charging above market for high-volume codes
WITH market_stats AS (
    SELECT
        billing_code,
        quantile(0.5)(negotiated_rate) as median_rate,
        quantile(0.75)(negotiated_rate) as p75_rate
    FROM tic.negotiated_rates_v2
    WHERE negotiated_rate > 0
    GROUP BY billing_code
)
SELECT
    r.provider_npi,
    g.master_org_name as organization,
    r.billing_code,
    m.description,
    count() as volume,
    round(avg(r.negotiated_rate), 2) as avg_rate,
    round(ms.median_rate, 2) as market_median,
    round(avg(r.negotiated_rate) / ms.median_rate * 100, 1) as pct_of_median,
    round((avg(r.negotiated_rate) - ms.median_rate) * count(), 2) as excess_spend
FROM tic.negotiated_rates_v2 r
JOIN tic.golden_dictionary g ON r.provider_npi = g.npi
JOIN tic.medicare_fee_schedule m ON r.billing_code = m.hcpcs_code
    AND (m.modifier = '' OR m.modifier IS NULL)
JOIN market_stats ms ON r.billing_code = ms.billing_code
WHERE r.negotiated_rate > ms.p75_rate  -- Above 75th percentile
GROUP BY r.provider_npi, g.master_org_name, r.billing_code, m.description, ms.median_rate
HAVING volume >= 100
ORDER BY excess_spend DESC
LIMIT 100;
```

---

# USE CASE 2: Network Adequacy & Quality Scoring

## The Business Question
**"Do we have sufficient in-network providers by specialty in each geographic region, and which providers show signs of data integrity issues?"**

Health plans must meet CMS network adequacy requirements and ensure member directories are accurate. Ghost providers (NPIs in contracts but not in active NPPES) indicate stale data or potential fraud.

## The Solution
Cross-reference `golden_dictionary` (with ghost flags) against `provider_npis` and aggregate by state, city, and taxonomy to identify coverage gaps and data quality issues.

## The Impact

| Metric | Value |
|--------|-------|
| **Ghost Provider Rate** | 17.5% of dictionary entries (169,539 providers) |
| **Low Confidence Records** | 13.4% of providers |
| **EIN Coverage Gap** | 87.6% missing EIN data |
| **States Covered** | 101 (all US territories) |

**Risk Mitigation**: Each ghost provider in a network file represents compliance risk and potential member access issues. CMS fines for inaccurate directories can reach $100K+ per violation.

## Sample Logic

```sql
-- Network adequacy scorecard by state and specialty
SELECT
    g.address_state,
    splitByChar('|', g.taxonomy_codes)[1] as primary_taxonomy,
    count() as total_providers,
    countIf(g.is_ghost = true) as ghost_count,
    round(countIf(g.is_ghost = true) * 100.0 / count(), 2) as ghost_pct,
    countIf(g.ein IS NOT NULL AND length(g.ein) > 0) as has_ein,
    countIf(g.source_confidence = 'high') as high_confidence,
    countIf(g.source_confidence = 'low') as low_confidence
FROM tic.golden_dictionary g
WHERE g.address_state IS NOT NULL
  AND length(g.address_state) = 2
  AND length(g.taxonomy_codes) > 0
GROUP BY g.address_state, primary_taxonomy
HAVING total_providers >= 10
ORDER BY ghost_pct DESC, total_providers DESC
LIMIT 100;

-- Identify specific ghost providers for remediation
SELECT
    g.npi,
    g.master_org_name,
    g.address_city,
    g.address_state,
    g.taxonomy_codes,
    g.source_confidence,
    g.last_validated_at
FROM tic.golden_dictionary g
WHERE g.is_ghost = true
  AND g.address_state = 'PA'  -- Focus on specific state
ORDER BY g.last_validated_at ASC
LIMIT 500;
```

---

# USE CASE 3: Reference-Based Pricing Opportunity Analysis

## The Business Question
**"Which procedures have the largest spread between current commercial rates and Medicare, and which providers would accept Medicare-based reimbursement?"**

Self-insured employers increasingly adopt reference-based pricing (paying Medicare + X%) instead of negotiated network rates. This analysis identifies procedures and providers where the strategy yields maximum savings.

## The Impact

| Metric | Value |
|--------|-------|
| **Average Commercial Rate** | $3,396 (all procedures) |
| **Average Medicare Rate** | $653 |
| **Average % of Medicare** | 120-225% depending on procedure |
| **High-Variance Procedures** | Some codes show 2M%+ variance (outliers) |

**Savings Model**: Moving 20% of spend to Medicare + 50% pricing = 10-15% total cost reduction.

## The Solution
Calculate the gap between negotiated rates and Medicare benchmarks, identify procedures with largest absolute dollar opportunity, and find providers already accepting rates near Medicare levels.

## Sample Logic

```sql
-- Procedure-level Medicare gap analysis (savings opportunity)
SELECT
    r.billing_code,
    m.description,
    count() as claim_volume,
    round(avg(m.non_facility_rate), 2) as medicare_rate,
    round(avg(r.negotiated_rate), 2) as avg_commercial_rate,
    round(avg(r.negotiated_rate) - avg(m.non_facility_rate), 2) as avg_gap,
    round(avg(r.negotiated_rate) / avg(m.non_facility_rate) * 100, 1) as pct_of_medicare,
    round((avg(r.negotiated_rate) - avg(m.non_facility_rate)) * count(), 0) as total_gap_dollars
FROM tic.negotiated_rates_v2 r
JOIN tic.medicare_fee_schedule m ON r.billing_code = m.hcpcs_code
    AND (m.modifier = '' OR m.modifier IS NULL)
WHERE m.non_facility_rate > 10  -- Exclude trivial codes
  AND r.negotiated_rate > 0
  AND r.negotiated_rate < 100000  -- Exclude outliers
GROUP BY r.billing_code, m.description
HAVING claim_volume >= 1000
ORDER BY total_gap_dollars DESC
LIMIT 50;

-- Find providers accepting near-Medicare rates (potential RBP partners)
SELECT
    r.provider_npi,
    g.master_org_name,
    g.address_city,
    g.address_state,
    count() as procedure_count,
    round(avg(r.negotiated_rate / m.non_facility_rate * 100), 1) as avg_pct_medicare
FROM tic.negotiated_rates_v2 r
JOIN tic.golden_dictionary g ON r.provider_npi = g.npi
JOIN tic.medicare_fee_schedule m ON r.billing_code = m.hcpcs_code
    AND (m.modifier = '' OR m.modifier IS NULL)
WHERE m.non_facility_rate > 0
  AND r.negotiated_rate > 0
  AND r.negotiated_rate < 100000
GROUP BY r.provider_npi, g.master_org_name, g.address_city, g.address_state
HAVING procedure_count >= 50
  AND avg_pct_medicare BETWEEN 100 AND 150  -- Near Medicare rates
ORDER BY procedure_count DESC
LIMIT 100;
```

---

# USE CASE 4: Health System Competitive Intelligence

## The Business Question
**"How do health systems compare on pricing, network composition, and data quality, and which systems offer the best value for inclusion in narrow networks?"**

Organizations building high-performance networks need to compare health systems holistically - not just on price, but on breadth of services, data integrity, and geographic coverage.

## The Solution
Aggregate provider-level data to the `master_org_id` level from `golden_dictionary`, join with rate data, and create scorecards comparing health systems across multiple dimensions.

## The Impact

| Metric | Value |
|--------|-------|
| **Unique Organizations** | 968K master org IDs |
| **Multi-NPI Systems** | Aggregation reveals true system footprint |
| **Pricing Variance** | Systems can vary 50%+ on same procedures |
| **Confidence Levels** | 86.6% medium, 13.4% low confidence linkage |

**Strategic Value**: Narrow networks with top-quartile value providers can reduce costs 15-20% while maintaining quality.

## Sample Logic

```sql
-- Health system scorecard
WITH org_rates AS (
    SELECT
        g.master_org_id,
        g.master_org_name,
        countDistinct(r.provider_npi) as npi_count,
        countDistinct(r.billing_code) as code_coverage,
        avg(r.negotiated_rate / m.non_facility_rate * 100) as avg_pct_medicare,
        count() as total_rates
    FROM tic.negotiated_rates_v2 r
    JOIN tic.golden_dictionary g ON r.provider_npi = g.npi
    JOIN tic.medicare_fee_schedule m ON r.billing_code = m.hcpcs_code
        AND (m.modifier = '' OR m.modifier IS NULL)
    WHERE m.non_facility_rate > 0
      AND r.negotiated_rate > 0
      AND r.negotiated_rate < 100000
      AND length(g.master_org_id) > 0
    GROUP BY g.master_org_id, g.master_org_name
),
org_quality AS (
    SELECT
        master_org_id,
        count() as total_npis,
        countIf(is_ghost = true) as ghost_npis,
        countIf(ein IS NOT NULL AND length(ein) > 0) as has_ein_count,
        any(source_confidence) as confidence
    FROM tic.golden_dictionary
    WHERE length(master_org_id) > 0
    GROUP BY master_org_id
)
SELECT
    r.master_org_id,
    r.master_org_name,
    r.npi_count as contracted_npis,
    q.total_npis as total_npis,
    r.code_coverage,
    round(r.avg_pct_medicare, 1) as avg_pct_medicare,
    r.total_rates,
    q.ghost_npis,
    round(q.ghost_npis * 100.0 / q.total_npis, 1) as ghost_pct,
    q.confidence
FROM org_rates r
JOIN org_quality q ON r.master_org_id = q.master_org_id
WHERE r.npi_count >= 10
ORDER BY r.avg_pct_medicare ASC, r.code_coverage DESC
LIMIT 100;
```

---

# USE CASE 5: Procedure-Level Market Rate Intelligence

## The Business Question
**"What is the fair market rate for each procedure in our geography, and how should we set our fee schedule or evaluate provider proposals?"**

Whether setting allowed amounts, evaluating provider contract proposals, or benchmarking current spend, organizations need accurate market rate data by procedure and geography.

## The Solution
Build a comprehensive rate benchmarking dataset with percentile distributions, Medicare comparisons, and geographic segmentation from `negotiated_rates_v2`.

## The Impact

| Metric | Value |
|--------|-------|
| **Procedures Covered** | 50,237 unique billing codes |
| **Rate Points** | 870.7M negotiated rates |
| **Percentile Accuracy** | Statistical significance with 1000+ rates per code |
| **Geographic Granularity** | State and city level available |

**Decision Support**: Accurate fee schedule benchmarking can prevent overpaying by 10-25% on new contracts.

## Sample Logic

```sql
-- Comprehensive rate benchmarks by procedure (national)
SELECT
    r.billing_code,
    r.billing_code_type,
    m.description,
    count() as rate_count,
    countDistinct(r.provider_npi) as provider_count,
    round(min(r.negotiated_rate), 2) as min_rate,
    round(quantile(0.10)(r.negotiated_rate), 2) as p10,
    round(quantile(0.25)(r.negotiated_rate), 2) as p25,
    round(quantile(0.50)(r.negotiated_rate), 2) as median,
    round(quantile(0.75)(r.negotiated_rate), 2) as p75,
    round(quantile(0.90)(r.negotiated_rate), 2) as p90,
    round(max(r.negotiated_rate), 2) as max_rate,
    round(avg(r.negotiated_rate), 2) as mean_rate,
    round(m.non_facility_rate, 2) as medicare_rate,
    round(quantile(0.50)(r.negotiated_rate) / m.non_facility_rate * 100, 1) as median_pct_medicare
FROM tic.negotiated_rates_v2 r
LEFT JOIN tic.medicare_fee_schedule m ON r.billing_code = m.hcpcs_code
    AND (m.modifier = '' OR m.modifier IS NULL)
WHERE r.negotiated_rate > 0
  AND r.negotiated_rate < 100000  -- Exclude extreme outliers
GROUP BY r.billing_code, r.billing_code_type, m.description, m.non_facility_rate
HAVING rate_count >= 100
ORDER BY rate_count DESC
LIMIT 500;

-- Geographic rate comparison for specific procedures
SELECT
    g.address_state,
    r.billing_code,
    m.description,
    count() as rate_count,
    round(quantile(0.50)(r.negotiated_rate), 2) as state_median,
    round(avg(r.negotiated_rate), 2) as state_avg,
    round(m.non_facility_rate, 2) as medicare_rate
FROM tic.negotiated_rates_v2 r
JOIN tic.golden_dictionary g ON r.provider_npi = g.npi
LEFT JOIN tic.medicare_fee_schedule m ON r.billing_code = m.hcpcs_code
    AND (m.modifier = '' OR m.modifier IS NULL)
WHERE r.billing_code IN ('99213', '99214', '99215', '73721', '70553')  -- Common procedures
  AND g.address_state IS NOT NULL
  AND r.negotiated_rate > 0
  AND r.negotiated_rate < 10000
GROUP BY g.address_state, r.billing_code, m.description, m.non_facility_rate
HAVING rate_count >= 10
ORDER BY r.billing_code, state_median DESC;
```

---

# USE CASE 6: Specialty Drug Cost Management

## The Business Question
**"Which high-cost specialty drugs have the greatest price variance across providers, and where can we steer volume to lower-cost sites?"**

Specialty drugs (gene therapies, biologics, CAR-T) can cost $500K-$3.5M per treatment. Even small percentage differences translate to massive dollar savings.

## The Solution
Analyze J-codes (HCPCS drug codes) in `negotiated_rates_v2` to identify price variance by drug and provider. Cross-reference with `golden_dictionary` for site-of-care analysis.

## The Impact

| Metric | Value |
|--------|-------|
| **CAR-T Therapy Codes** | Q2041-Q2058 with rates $500K-$800K |
| **Gene Therapy Codes** | J1411-J1414 with rates up to $3.5M |
| **Price Variance** | Same drug can vary 100-1600% across providers |
| **Steering Opportunity** | 10-30% savings by directing to lower-cost sites |

**High Stakes**: A single CAR-T treatment can cost $500K. Finding a provider at 10% less = $50K saved per patient.

## Sample Logic

```sql
-- Specialty drug price variance analysis
SELECT
    r.billing_code,
    m.description as drug_name,
    count() as provider_count,
    round(min(r.negotiated_rate), 2) as min_rate,
    round(quantile(0.25)(r.negotiated_rate), 2) as p25_rate,
    round(quantile(0.50)(r.negotiated_rate), 2) as median_rate,
    round(quantile(0.75)(r.negotiated_rate), 2) as p75_rate,
    round(max(r.negotiated_rate), 2) as max_rate,
    round((quantile(0.75)(r.negotiated_rate) - quantile(0.25)(r.negotiated_rate))
          / quantile(0.50)(r.negotiated_rate) * 100, 1) as iqr_pct
FROM tic.negotiated_rates_v2 r
LEFT JOIN tic.medicare_fee_schedule m ON r.billing_code = m.hcpcs_code
WHERE r.billing_code LIKE 'J%' OR r.billing_code LIKE 'Q2%'
  AND r.negotiated_rate > 10000  -- High-cost drugs only
GROUP BY r.billing_code, m.description
HAVING provider_count >= 10
ORDER BY median_rate DESC
LIMIT 50;

-- Find lowest-cost providers for specific specialty drugs
SELECT
    r.provider_npi,
    g.master_org_name,
    g.address_city,
    g.address_state,
    r.billing_code,
    r.negotiated_rate,
    round(r.negotiated_rate / med.median_rate * 100, 1) as pct_of_median
FROM tic.negotiated_rates_v2 r
JOIN tic.golden_dictionary g ON r.provider_npi = g.npi
JOIN (
    SELECT billing_code, quantile(0.5)(negotiated_rate) as median_rate
    FROM tic.negotiated_rates_v2
    WHERE billing_code IN ('Q2041', 'Q2042', 'Q2053', 'Q2054', 'Q2055', 'Q2056')
    GROUP BY billing_code
) med ON r.billing_code = med.billing_code
WHERE r.billing_code IN ('Q2041', 'Q2042', 'Q2053', 'Q2054', 'Q2055', 'Q2056')
  AND r.negotiated_rate < med.median_rate
ORDER BY r.billing_code, r.negotiated_rate ASC
LIMIT 100;
```

---

# USE CASE 7: Geographic Cost Variation Analysis

## The Business Question
**"How do healthcare prices vary by state and city, and where should we focus network development or steer members for lower costs?"**

Healthcare costs can vary 2-3x between states and even more between cities. Understanding geographic patterns enables smarter network design and member guidance.

## The Solution
Join `negotiated_rates_v2` with `golden_dictionary` geography fields to analyze rate distributions by state, city, and region.

## The Impact

| Metric | Value |
|--------|-------|
| **Highest Cost States** | ND ($816), AK ($708), SD ($692) avg rate |
| **Lowest Cost States** | Available through analysis |
| **Urban vs Rural Gap** | Typically 20-40% variance |
| **Cross-Border Savings** | Members near state borders may save 15-25% |

**Network Strategy**: Prioritizing contracts in low-cost geographies can reduce overall plan spend by 5-10%.

## Sample Logic

```sql
-- State-level cost comparison
SELECT
    g.address_state,
    count() as rate_count,
    countDistinct(r.provider_npi) as provider_count,
    round(avg(r.negotiated_rate), 2) as avg_rate,
    round(quantile(0.5)(r.negotiated_rate), 2) as median_rate,
    round(stddevPop(r.negotiated_rate), 2) as rate_stddev,
    round(avg(r.negotiated_rate) / avg(m.non_facility_rate) * 100, 1) as avg_pct_medicare
FROM tic.negotiated_rates_v2 r
JOIN tic.golden_dictionary g ON r.provider_npi = g.npi
LEFT JOIN tic.medicare_fee_schedule m ON r.billing_code = m.hcpcs_code
    AND (m.modifier = '' OR m.modifier IS NULL)
WHERE r.negotiated_rate > 0
  AND r.negotiated_rate < 10000
  AND g.address_state IS NOT NULL
  AND length(g.address_state) = 2
  AND m.non_facility_rate > 0
GROUP BY g.address_state
ORDER BY avg_rate DESC;

-- City-level analysis for specific high-volume procedures
SELECT
    g.address_state,
    g.address_city,
    r.billing_code,
    count() as rate_count,
    round(avg(r.negotiated_rate), 2) as avg_rate,
    round(quantile(0.5)(r.negotiated_rate), 2) as median_rate
FROM tic.negotiated_rates_v2 r
JOIN tic.golden_dictionary g ON r.provider_npi = g.npi
WHERE r.billing_code IN ('99213', '99214', '73721', '70553')  -- Common procedures
  AND r.negotiated_rate > 0
  AND r.negotiated_rate < 5000
  AND g.address_city IS NOT NULL
GROUP BY g.address_state, g.address_city, r.billing_code
HAVING rate_count >= 10
ORDER BY r.billing_code, avg_rate DESC
LIMIT 200;
```

---

# USE CASE 8: Provider Compliance & Fraud Detection

## The Business Question
**"Which providers in our network have compliance risks such as deactivated NPIs, ghost status, or suspicious billing patterns?"**

Paying claims to invalid providers represents fraud risk and compliance violations. Identifying these issues before payment prevents waste.

## The Solution
Cross-reference `negotiated_rates_v2` providers against `provider_npis` (for deactivation status) and `golden_dictionary` (for ghost flags).

## The Impact

| Metric | Value |
|--------|-------|
| **Deactivated NPIs with Rates** | 89 providers with 3.2M rate entries |
| **Ghost Providers** | 169,539 (17.5%) of dictionary entries |
| **Low Confidence Linkage** | 13.4% of provider records |
| **EIN Missing** | 87.6% lack tax ID for 1099 verification |

**Fraud Prevention**: Each claim paid to an invalid provider is potential fraud. Average fraud recovery is $3-5 per $1 invested in detection.

## Sample Logic

```sql
-- Find providers with rates but deactivated NPI status
SELECT
    r.provider_npi,
    p.organization_name,
    p.first_name,
    p.last_name,
    p.npi_status,
    p.deactivation_date,
    p.deactivation_reason,
    count() as rate_count,
    sum(r.negotiated_rate) as total_rate_value
FROM tic.negotiated_rates_v2 r
JOIN tic.provider_npis p ON r.provider_npi = p.npi
WHERE p.npi_status = 'deactivated'
   OR p.deactivation_date IS NOT NULL
GROUP BY r.provider_npi, p.organization_name, p.first_name, p.last_name,
         p.npi_status, p.deactivation_date, p.deactivation_reason
ORDER BY rate_count DESC
LIMIT 100;

-- Ghost provider analysis with rate exposure
SELECT
    g.npi,
    g.master_org_name,
    g.address_city,
    g.address_state,
    g.source_confidence,
    g.last_validated_at,
    count() as rate_count,
    round(avg(r.negotiated_rate), 2) as avg_rate
FROM tic.golden_dictionary g
JOIN tic.negotiated_rates_v2 r ON g.npi = r.provider_npi
WHERE g.is_ghost = true
GROUP BY g.npi, g.master_org_name, g.address_city, g.address_state,
         g.source_confidence, g.last_validated_at
ORDER BY rate_count DESC
LIMIT 100;

-- TIN/EIN analysis for payment integrity
SELECT
    r.tin_type,
    count() as rate_count,
    countDistinct(r.tin) as unique_tins,
    countDistinct(r.provider_npi) as unique_providers,
    round(countDistinct(r.provider_npi) * 1.0 / countDistinct(r.tin), 2) as npis_per_tin
FROM tic.negotiated_rates_v2 r
GROUP BY r.tin_type
ORDER BY rate_count DESC;
```

---

# USE CASE 9: Facility vs Office Setting Optimization

## The Business Question
**"Which procedures have large price gaps between facility and non-facility settings, and where can we steer care to lower-cost sites?"**

The same procedure can cost 10-25x more in a hospital outpatient setting versus a physician office. Identifying these gaps enables site-of-service steering programs.

## The Solution
Analyze `medicare_fee_schedule` facility vs non-facility rate gaps, then find commercial rate patterns for same procedures across provider types.

## The Impact

| Metric | Value |
|--------|-------|
| **Largest Medicare Gap** | $11,340 (27278 - SI joint arthrodesis) |
| **Typical Gap Range** | $5,000-$10,000 for interventional procedures |
| **Gap as % of Facility Rate** | 860% - 2,439% for top procedures |
| **Steering Savings** | 30-60% per procedure for appropriate cases |

**Member Impact**: Shifting appropriate care from hospital outpatient to ASC or office can save $1,000-$5,000 per procedure with equal outcomes.

## Sample Logic

```sql
-- Identify procedures with largest facility vs non-facility gaps
SELECT
    m.hcpcs_code,
    m.description,
    round(m.facility_rate, 2) as facility_rate,
    round(m.non_facility_rate, 2) as non_facility_rate,
    round(m.non_facility_rate - m.facility_rate, 2) as rate_gap,
    round((m.non_facility_rate - m.facility_rate) / m.facility_rate * 100, 1) as gap_pct
FROM tic.medicare_fee_schedule m
WHERE m.facility_rate > 0
  AND m.non_facility_rate > 0
  AND m.non_facility_rate > m.facility_rate
ORDER BY rate_gap DESC
LIMIT 50;

-- Find commercial rates for high-gap procedures by provider type
SELECT
    r.billing_code,
    m.description,
    splitByChar('|', g.taxonomy_codes)[1] as provider_taxonomy,
    count() as rate_count,
    round(avg(r.negotiated_rate), 2) as avg_commercial_rate,
    round(m.facility_rate, 2) as medicare_facility,
    round(m.non_facility_rate, 2) as medicare_non_facility
FROM tic.negotiated_rates_v2 r
JOIN tic.golden_dictionary g ON r.provider_npi = g.npi
JOIN tic.medicare_fee_schedule m ON r.billing_code = m.hcpcs_code
    AND (m.modifier = '' OR m.modifier IS NULL)
WHERE r.billing_code IN ('27278', '37231', '37227', '55882', '55881')  -- High-gap codes
  AND r.negotiated_rate > 0
  AND length(g.taxonomy_codes) > 0
GROUP BY r.billing_code, m.description, provider_taxonomy, m.facility_rate, m.non_facility_rate
HAVING rate_count >= 5
ORDER BY r.billing_code, avg_commercial_rate ASC;
```

---

# USE CASE 10: Value-Based Payment Design

## The Business Question
**"Which procedures deliver the highest value (quality/cost ratio), and how should we design payment models that reward efficiency?"**

RVU (Relative Value Unit) data indicates the work, practice expense, and malpractice components of each procedure. Comparing payment to RVUs reveals which services are over/under-valued.

## The Solution
Join `medicare_fee_schedule` RVU data with negotiated rates to calculate dollars-per-RVU and identify payment outliers.

## The Impact

| Metric | Value |
|--------|-------|
| **Highest $/RVU** | $2,602/RVU (glucose sensor implant) |
| **Typical $/RVU Range** | $35-$200 for most procedures |
| **Overvalued Services** | Procedures with $/RVU >$500 |
| **Payment Model Opportunity** | Normalize payments to RVU benchmarks |

**Strategic Application**: Moving to RVU-based payment can reduce total spend 5-10% while maintaining provider income for efficient care.

## Sample Logic

```sql
-- Calculate dollars-per-RVU for all procedures with rate data
SELECT
    m.hcpcs_code,
    m.description,
    round(toFloat64(m.work_rvu), 2) as work_rvu,
    round(toFloat64(m.non_facility_rate), 2) as medicare_rate,
    round(toFloat64(m.non_facility_rate) / toFloat64(m.work_rvu), 2) as medicare_dollars_per_rvu,
    round(avg(r.negotiated_rate), 2) as avg_commercial_rate,
    round(avg(r.negotiated_rate) / toFloat64(m.work_rvu), 2) as commercial_dollars_per_rvu,
    count() as rate_volume
FROM tic.medicare_fee_schedule m
JOIN tic.negotiated_rates_v2 r ON m.hcpcs_code = r.billing_code
WHERE m.work_rvu > 0
  AND m.non_facility_rate > 0
  AND r.negotiated_rate > 0
  AND r.negotiated_rate < 50000
GROUP BY m.hcpcs_code, m.description, m.work_rvu, m.non_facility_rate
HAVING rate_volume >= 100
ORDER BY commercial_dollars_per_rvu DESC
LIMIT 50;

-- Identify procedures where commercial rates exceed RVU-fair value
WITH rvu_benchmarks AS (
    SELECT
        quantile(0.5)(toFloat64(non_facility_rate) / toFloat64(work_rvu)) as median_dollars_per_rvu
    FROM tic.medicare_fee_schedule
    WHERE work_rvu > 0 AND non_facility_rate > 0
)
SELECT
    m.hcpcs_code,
    m.description,
    round(toFloat64(m.work_rvu), 2) as work_rvu,
    round(avg(r.negotiated_rate), 2) as avg_commercial_rate,
    round(avg(r.negotiated_rate) / toFloat64(m.work_rvu), 2) as actual_dollars_per_rvu,
    round(rb.median_dollars_per_rvu * toFloat64(m.work_rvu), 2) as fair_value_rate,
    round(avg(r.negotiated_rate) - (rb.median_dollars_per_rvu * toFloat64(m.work_rvu)), 2) as overpayment,
    count() as rate_volume
FROM tic.medicare_fee_schedule m
JOIN tic.negotiated_rates_v2 r ON m.hcpcs_code = r.billing_code
CROSS JOIN rvu_benchmarks rb
WHERE m.work_rvu > 0
  AND r.negotiated_rate > 0
  AND r.negotiated_rate < 50000
GROUP BY m.hcpcs_code, m.description, m.work_rvu, rb.median_dollars_per_rvu
HAVING rate_volume >= 100 AND overpayment > 100
ORDER BY overpayment DESC
LIMIT 50;
```

---

# Summary: Business Impact Matrix

| # | Use Case | Primary Benefit | Typical ROI | Time to Value |
|---|----------|-----------------|-------------|---------------|
| 1 | **Contract Negotiation** | Cost reduction | 5-15% savings | 3-6 months |
| 2 | **Network Adequacy** | Compliance & access | Risk mitigation | 1-2 months |
| 3 | **Reference-Based Pricing** | Cost reduction | 10-20% savings | 6-12 months |
| 4 | **Competitive Intelligence** | Strategic planning | Informed decisions | Ongoing |
| 5 | **Market Rate Intelligence** | Fee schedule accuracy | 10-25% on new contracts | 1 month |
| 6 | **Specialty Drug Management** | High-cost drug savings | $50K-$500K per case | 1-3 months |
| 7 | **Geographic Optimization** | Network efficiency | 5-10% regional savings | 3-6 months |
| 8 | **Fraud Detection** | Compliance & recovery | $3-5 per $1 invested | 1-2 months |
| 9 | **Site-of-Service Steering** | Care setting optimization | 30-60% per procedure | 3-6 months |
| 10 | **Value-Based Payment** | Payment model design | 5-10% total spend | 6-12 months |

---

# Data Quality Considerations

1. **Single Payer Currently**: Data is from Capital BlueCross; expand to multiple payers for true market view
2. **Outlier Handling**: Some rates are extreme (>8M% of Medicare) - implement outlier filters
3. **Date Field Issue**: Effective dates showing 1970-01-01 need investigation
4. **Ghost Provider Rate**: 17.5% ghost rate indicates data freshness opportunity
5. **EIN Coverage**: 87.6% missing EIN - limits payment integrity analysis

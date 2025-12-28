import axios from 'axios'

// Create axios instance with base configuration
// In production, use relative /api paths for nginx proxying
// In development, VITE_API_URL can point to the API server directly
const getBaseUrl = () => {
  const envUrl = import.meta.env.VITE_API_URL
  if (!envUrl || envUrl === '/api') return '/api'
  // If a full URL is provided, append /api
  return envUrl.endsWith('/api') ? envUrl : `${envUrl}/api`
}

export const apiClient = axios.create({
  baseURL: getBaseUrl(),
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Request interceptor
apiClient.interceptors.request.use(
  (config) => {
    // Add any auth headers here if needed
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// Response interceptor
apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    // Handle common errors
    if (error.response) {
      const { status } = error.response
      if (status === 401) {
        console.error('Unauthorized')
      } else if (status === 500) {
        console.error('Server error')
      }
    }
    return Promise.reject(error)
  }
)

// API types
export interface FilterOptions {
  cities: string[]
  tracer_codes: Array<{ code: string; description: string; volume: number }>
  payers: string[]
  years: number[]
  billing_classes: string[]
}

export interface DashboardStats {
  total_rates: number
  total_providers: number
  total_payers: number
  total_codes: number
}

export interface Quartiles {
  p0: number
  p25: number
  p50: number
  p75: number
  p100: number
}

export interface RateDistribution {
  code: string
  description: string
  quartiles: Quartiles
  medicare_rate: number | null
  avg_pct_medicare: number | null
  total_count: number
  histogram: Array<{ bucket: string; min_val: number; max_val: number; count: number }>
}

export interface ProviderRate {
  npi: string
  name: string
  master_org_id: string | null
  master_org_name: string | null
  city: string | null
  rate: number
  pct_medicare: number | null
  billing_class: string
  payer_name: string
}

export interface PriceBenchmarkResponse {
  distributions: RateDistribution[]
  providers: ProviderRate[]
  total_providers: number
}

export interface NetworkSummary {
  total_npis: number
  ghost_count: number
  ghost_pct: number
  ein_coverage_pct: number
  unique_taxonomies: number
}

export interface TaxonomyBreakdown {
  taxonomy: string
  taxonomy_name: string
  count: number
  ghost_count: number
  ghost_pct: number
}

export interface GeoPoint {
  lat: number
  lng: number
  city: string
  npi_count: number
  ghost_count: number
  ghost_pct: number
  has_ein_count: number
}

export interface NetworkIntegrityResponse {
  summary: NetworkSummary
  by_taxonomy: TaxonomyBreakdown[]
  geo_points: GeoPoint[]
}

export interface ScatterPoint {
  npi: string
  name: string
  master_org_name: string | null
  pct_medicare: number
  volume: number
  avg_rate: number
  is_outlier: boolean
  city: string | null
}

export interface OutlierProvider {
  npi: string
  name: string
  master_org_name: string | null
  pct_medicare: number
  rate: number
  medicare_rate: number
  delta: number
  city: string | null
}

export interface MedicareSensitivityResponse {
  scatter_points: ScatterPoint[]
  median_pct: number
  mean_pct: number
  outlier_threshold_high: number
  outlier_threshold_low: number
  outliers: {
    high: OutlierProvider[]
    low: OutlierProvider[]
  }
  total_providers: number
}

export interface OrgListItem {
  master_org_id: string
  name: string
  confidence: string
  npi_count: number
  ghost_count: number
  has_ein: boolean
  avg_medicare_pct: number | null
  city: string | null
}

export interface OrgListResponse {
  orgs: OrgListItem[]
  total: number
  page: number
  page_size: number
}

export interface OrgScorecard {
  master_org_id: string
  name: string
  confidence: string
  summary: {
    npi_count: number
    ghost_count: number
    ghost_pct: number
    has_ein: boolean
    tracer_coverage: number
    avg_medicare_pct: number | null
    total_rates: number
  }
  npis: Array<{
    npi: string
    name: string
    taxonomy: string
    taxonomy_name: string
    city: string | null
    state: string | null
    is_ghost: boolean
    rate_count: number
  }>
  rate_trends: Array<{
    code: string
    description: string
    points: Array<{ date: string; rate: number; count: number }>
    current_avg: number | null
    pct_medicare: number | null
  }>
  top_codes: string[]
  cities: string[]
}

export interface HeroStats {
  total_records: number
  unique_codes: number
  unique_providers: number
  unique_cities: number
  unique_states: number
}

export interface CoverageCodeTypeStats {
  code_type: string
  unique_codes: number
  record_count: number
}

export interface DataQualityMetrics {
  valid_provider_pct: number
  ghost_provider_pct: number
  medicare_coverage_pct: number
  ein_coverage_pct: number
  org_linkage_pct: number
}

export interface RateStatistics {
  min_rate: number
  max_rate: number
  median_rate: number
  avg_rate: number
}

export interface DataCoverageResponse {
  hero: HeroStats
  code_types: CoverageCodeTypeStats[]
  quality: DataQualityMetrics
  rates: RateStatistics
}

export interface CodeDetail {
  code: string
  description: string
  record_count: number
  median_rate: number
}

export interface CodeTypeDetailResponse {
  code_type: string
  unique_codes: number
  total_records: number
  top_codes: CodeDetail[]
}

// Procedure Explorer types
export interface ProcedureSearchResult {
  code: string
  description: string
  code_type: string
  record_count: number
}

export interface ProcedureRateStats {
  min_rate: number
  median_rate: number
  max_rate: number
  avg_rate: number
  record_count: number
}

export interface ProcedureMedicareComparison {
  medicare_rate: number | null
  pct_of_medicare: number | null
}

export interface ProcedureStateBreakdown {
  state: string
  median_rate: number
  record_count: number
}

export interface ProcedureProviderRate {
  provider_name: string
  city: string
  state: string
  rate: number
  pct_of_medicare: number | null
}

export interface ProcedureHistogramBucket {
  bucket: string
  count: number
  min_val: number
  max_val: number
}

export interface ProcedureDetailResponse {
  code: string
  description: string
  code_type: string
  stats: ProcedureRateStats
  medicare: ProcedureMedicareComparison
  by_state: ProcedureStateBreakdown[]
  top_providers: ProcedureProviderRate[]
  histogram: ProcedureHistogramBucket[]
}

// API functions
export const api = {
  // Filters
  getFilters: () => apiClient.get<FilterOptions>('/filters').then((r) => r.data),
  getStats: () => apiClient.get<DashboardStats>('/filters/stats').then((r) => r.data),

  // Rates
  getRates: (params: {
    codes: string
    cities?: string
    payers?: string
    billing_class?: string
    limit?: number
  }) => apiClient.get<PriceBenchmarkResponse>('/rates/tracer', { params }).then((r) => r.data),

  // Network
  getNetworkIntegrity: (params: { cities?: string; taxonomies?: string }) =>
    apiClient.get<NetworkIntegrityResponse>('/network/integrity', { params }).then((r) => r.data),

  // Medicare
  getMedicareSensitivity: (params: {
    codes?: string
    cities?: string
    payers?: string
    outlier_high?: number
    outlier_low?: number
    limit?: number
  }) =>
    apiClient.get<MedicareSensitivityResponse>('/medicare/sensitivity', { params }).then((r) => r.data),

  // Organizations
  getOrgs: (params: { cities?: string; search?: string; page?: number; page_size?: number }) =>
    apiClient.get<OrgListResponse>('/orgs', { params }).then((r) => r.data),

  getOrg: (orgId: string) => apiClient.get<OrgScorecard>(`/orgs/${orgId}`).then((r) => r.data),

  // Procedure Explorer
  searchProcedures: (params: { q: string; code_type?: string; limit?: number }) =>
    apiClient.get<ProcedureSearchResult[]>('/procedures/search', { params }).then((r) => r.data),

  getProcedureDetail: (code: string) =>
    apiClient.get<ProcedureDetailResponse>(`/procedures/${code}`).then((r) => r.data),

  // Data Coverage
  getDataCoverage: () =>
    apiClient.get<DataCoverageResponse>('/coverage').then((r) => r.data),

  getCodesByType: (codeType: string, limit?: number) =>
    apiClient.get<CodeTypeDetailResponse>(`/coverage/codes/${codeType}`, {
      params: { limit: limit || 10 },
    }).then((r) => r.data),
}

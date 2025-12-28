import { useState, useMemo } from 'react'
import { motion } from 'framer-motion'
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
} from 'recharts'
import { useProcedureSearch, useProcedureDetail } from '@/api/hooks/useProcedures'
import { GlassCard, StatCard } from '@/components/ui/GlassCard'
import { GradientText } from '@/components/ui/GradientText'
import { Badge } from '@/components/ui/Badge'
import { SkeletonChart, SkeletonTable } from '@/components/ui/Skeleton'
import { formatCurrency, formatCompact } from '@/utils/formatters'
import { CHART_COLORS } from '@/utils/colors'
import {
  Search,
  DollarSign,
  TrendingUp,
  MapPin,
  Activity,
  ChevronRight,
  AlertCircle,
} from 'lucide-react'

const CODE_TYPES = ['All', 'CPT', 'HCPCS', 'MS-DRG', 'RC']

export function ProcedureExplorerPanel() {
  const [searchQuery, setSearchQuery] = useState('')
  const [debouncedQuery, setDebouncedQuery] = useState('')
  const [selectedCodeType, setSelectedCodeType] = useState<string>('All')
  const [selectedCode, setSelectedCode] = useState<string | null>(null)

  // Debounce search query
  useMemo(() => {
    const timer = setTimeout(() => {
      setDebouncedQuery(searchQuery)
    }, 300)
    return () => clearTimeout(timer)
  }, [searchQuery])

  const codeTypeFilter = selectedCodeType === 'All' ? undefined : selectedCodeType
  const { data: searchResults, isLoading: isSearching } = useProcedureSearch(debouncedQuery, codeTypeFilter)
  const { data: procedureDetail, isLoading: isLoadingDetail } = useProcedureDetail(selectedCode)

  const handleSelectProcedure = (code: string) => {
    setSelectedCode(code)
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <GradientText as="h2" variant="primary" className="text-2xl font-bold">
            Procedure Cost Explorer
          </GradientText>
          <p className="text-slate-400 text-sm mt-1">
            Search and analyze pricing for any billing code
          </p>
        </div>
        <Badge variant="info">
          <Activity className="h-3 w-3 mr-1" />
          50K+ Codes
        </Badge>
      </div>

      {/* Search Section */}
      <GlassCard padding="lg">
        <div className="flex flex-col md:flex-row gap-4">
          {/* Search Input */}
          <div className="flex-1 relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-5 w-5 text-slate-400" />
            <input
              type="text"
              placeholder="Search by code or description (e.g., 99213, MRI, knee)"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-10 pr-4 py-3 bg-slate-800/50 border border-slate-700 rounded-lg text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent"
            />
          </div>

          {/* Code Type Filter */}
          <div className="flex gap-2">
            {CODE_TYPES.map((type) => (
              <button
                key={type}
                onClick={() => setSelectedCodeType(type)}
                className={`px-4 py-2 rounded-lg text-sm font-medium transition-all ${
                  selectedCodeType === type
                    ? 'bg-primary-500 text-white'
                    : 'bg-slate-800 text-slate-400 hover:bg-slate-700'
                }`}
              >
                {type}
              </button>
            ))}
          </div>
        </div>

        {/* Search Results */}
        {debouncedQuery.length >= 2 && (
          <div className="mt-4">
            {isSearching ? (
              <div className="space-y-2">
                {[...Array(3)].map((_, i) => (
                  <div key={i} className="h-12 bg-slate-800/50 rounded-lg shimmer" />
                ))}
              </div>
            ) : searchResults && searchResults.length > 0 ? (
              <div className="max-h-64 overflow-y-auto space-y-1">
                {searchResults.map((result) => (
                  <motion.button
                    key={result.code}
                    onClick={() => handleSelectProcedure(result.code)}
                    className={`w-full p-3 rounded-lg text-left transition-all flex items-center justify-between ${
                      selectedCode === result.code
                        ? 'bg-primary-500/20 border border-primary-500/40'
                        : 'bg-slate-800/30 hover:bg-slate-800/50 border border-transparent'
                    }`}
                    whileHover={{ scale: 1.005 }}
                    whileTap={{ scale: 0.995 }}
                  >
                    <div className="flex items-center gap-3">
                      <span className="font-mono text-sm px-2 py-1 rounded bg-slate-700 text-primary-400">
                        {result.code}
                      </span>
                      <span className="text-slate-300 truncate max-w-md">
                        {result.description}
                      </span>
                      <span className="text-xs text-slate-500 bg-slate-800 px-2 py-0.5 rounded">
                        {result.code_type}
                      </span>
                    </div>
                    <div className="flex items-center gap-2 text-slate-400">
                      <span className="text-sm font-mono">{formatCompact(result.record_count)}</span>
                      <ChevronRight className="h-4 w-4" />
                    </div>
                  </motion.button>
                ))}
              </div>
            ) : (
              <div className="text-center py-8 text-slate-500">
                <AlertCircle className="h-8 w-8 mx-auto mb-2 text-slate-600" />
                <p>No procedures found matching "{debouncedQuery}"</p>
              </div>
            )}
          </div>
        )}

        {/* Empty state when no search */}
        {debouncedQuery.length < 2 && !selectedCode && (
          <div className="mt-4 text-center py-8 text-slate-500">
            <Search className="h-12 w-12 mx-auto mb-3 text-slate-600" />
            <p className="text-lg">Search for a procedure code to explore pricing data</p>
            <p className="text-sm mt-1">Enter at least 2 characters to search</p>
          </div>
        )}
      </GlassCard>

      {/* Procedure Details */}
      {selectedCode && (
        <>
          {isLoadingDetail ? (
            <div className="space-y-6">
              <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                {[...Array(4)].map((_, i) => (
                  <div key={i} className="glass-card p-6 h-28 shimmer" />
                ))}
              </div>
              <SkeletonChart className="h-64" />
              <SkeletonTable rows={5} />
            </div>
          ) : procedureDetail ? (
            <>
              {/* Selected Procedure Header */}
              <GlassCard padding="md" className="bg-gradient-to-r from-primary-900/30 to-accent-900/30">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-4">
                    <span className="font-mono text-lg px-3 py-1 rounded-lg bg-primary-500/20 text-primary-400 font-bold">
                      {procedureDetail.code}
                    </span>
                    <div>
                      <h3 className="text-lg font-semibold text-white">{procedureDetail.description}</h3>
                      <span className="text-sm text-slate-400">{procedureDetail.code_type}</span>
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-sm text-slate-400">Total Records</div>
                    <div className="text-xl font-mono font-bold text-white">
                      {formatCompact(procedureDetail.stats.record_count)}
                    </div>
                  </div>
                </div>
              </GlassCard>

              {/* Stats Cards */}
              <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                <StatCard
                  label="Minimum Rate"
                  value={formatCurrency(procedureDetail.stats.min_rate)}
                  icon={<DollarSign className="h-5 w-5" />}
                  color="warning"
                />
                <StatCard
                  label="Median Rate"
                  value={formatCurrency(procedureDetail.stats.median_rate)}
                  icon={<TrendingUp className="h-5 w-5" />}
                  color="primary"
                />
                <StatCard
                  label="Maximum Rate"
                  value={formatCurrency(procedureDetail.stats.max_rate)}
                  icon={<DollarSign className="h-5 w-5" />}
                  color="danger"
                />
                <StatCard
                  label="% of Medicare"
                  value={
                    procedureDetail.medicare.pct_of_medicare
                      ? `${procedureDetail.medicare.pct_of_medicare}%`
                      : 'N/A'
                  }
                  subValue={
                    procedureDetail.medicare.medicare_rate
                      ? `Medicare: ${formatCurrency(procedureDetail.medicare.medicare_rate)}`
                      : undefined
                  }
                  icon={<Activity className="h-5 w-5" />}
                  color={
                    procedureDetail.medicare.pct_of_medicare
                      ? procedureDetail.medicare.pct_of_medicare > 200
                        ? 'danger'
                        : procedureDetail.medicare.pct_of_medicare > 150
                        ? 'warning'
                        : 'success'
                      : 'primary'
                  }
                />
              </div>

              {/* Charts Row */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                {/* Rate Distribution Histogram */}
                <GlassCard padding="lg">
                  <h3 className="text-lg font-semibold text-white mb-4">Rate Distribution</h3>
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        data={procedureDetail.histogram.filter((b) => b.count > 0)}
                        margin={{ top: 10, right: 10, left: 10, bottom: 30 }}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
                        <XAxis
                          dataKey="bucket"
                          stroke="#64748b"
                          tick={{ fill: '#94a3b8', fontSize: 10 }}
                          angle={-45}
                          textAnchor="end"
                          height={60}
                        />
                        <YAxis
                          stroke="#64748b"
                          tick={{ fill: '#94a3b8', fontSize: 11 }}
                          tickFormatter={(v) => formatCompact(v)}
                        />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: 'rgba(15, 23, 42, 0.95)',
                            border: '1px solid rgba(255, 255, 255, 0.1)',
                            borderRadius: '8px',
                          }}
                          formatter={(value: number) => [formatCompact(value), 'Records']}
                        />
                        <Bar dataKey="count" fill={CHART_COLORS.primary} radius={[4, 4, 0, 0]} />
                        {procedureDetail.medicare.medicare_rate && (
                          <ReferenceLine
                            x={(() => {
                              const rate = procedureDetail.medicare.medicare_rate
                              if (rate < 50) return '$0-50'
                              if (rate < 100) return '$50-100'
                              if (rate < 200) return '$100-200'
                              if (rate < 500) return '$200-500'
                              if (rate < 1000) return '$500-1K'
                              if (rate < 2000) return '$1K-2K'
                              if (rate < 5000) return '$2K-5K'
                              if (rate < 10000) return '$5K-10K'
                              if (rate < 25000) return '$10K-25K'
                              return '$25K+'
                            })()}
                            stroke={CHART_COLORS.success}
                            strokeWidth={2}
                            strokeDasharray="5 5"
                            label={{
                              value: 'Medicare',
                              position: 'top',
                              fill: CHART_COLORS.success,
                              fontSize: 11,
                            }}
                          />
                        )}
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </GlassCard>

                {/* State Breakdown */}
                <GlassCard padding="lg">
                  <div className="flex items-center justify-between mb-4">
                    <h3 className="text-lg font-semibold text-white">By State</h3>
                    <Badge variant="info">
                      <MapPin className="h-3 w-3 mr-1" />
                      Top 15
                    </Badge>
                  </div>
                  <div className="space-y-2 max-h-64 overflow-y-auto">
                    {procedureDetail.by_state.length > 0 ? (
                      procedureDetail.by_state.map((state, i) => {
                        const maxRate = Math.max(...procedureDetail.by_state.map((s) => s.median_rate))
                        const widthPct = (state.median_rate / maxRate) * 100
                        return (
                          <motion.div
                            key={state.state}
                            initial={{ opacity: 0, x: -10 }}
                            animate={{ opacity: 1, x: 0 }}
                            transition={{ delay: i * 0.03 }}
                            className="flex items-center gap-3"
                          >
                            <span className="w-8 font-mono text-sm text-slate-400">{state.state}</span>
                            <div className="flex-1 h-6 bg-slate-800 rounded-full overflow-hidden">
                              <div
                                className="h-full rounded-full transition-all"
                                style={{
                                  width: `${widthPct}%`,
                                  background: `linear-gradient(90deg, ${CHART_COLORS.primary}, ${CHART_COLORS.accent})`,
                                }}
                              />
                            </div>
                            <span className="w-20 text-right font-mono text-sm text-white">
                              {formatCurrency(state.median_rate)}
                            </span>
                          </motion.div>
                        )
                      })
                    ) : (
                      <div className="text-center py-8 text-slate-500">
                        No state data available
                      </div>
                    )}
                  </div>
                </GlassCard>
              </div>

              {/* Top Providers Table */}
              <GlassCard padding="lg">
                <div className="flex items-center justify-between mb-4">
                  <h3 className="text-lg font-semibold text-white">Top Providers by Volume</h3>
                  {procedureDetail.top_providers.length > 0 && (
                    <Badge variant="info">{procedureDetail.top_providers.length} Providers</Badge>
                  )}
                </div>

                {procedureDetail.top_providers.length > 0 ? (
                  <div className="overflow-x-auto">
                    <table className="w-full">
                      <thead className="bg-slate-900/50">
                        <tr>
                          <th className="px-4 py-3 text-left text-sm font-medium text-slate-400">Provider</th>
                          <th className="px-4 py-3 text-left text-sm font-medium text-slate-400">Location</th>
                          <th className="px-4 py-3 text-right text-sm font-medium text-slate-400">Rate</th>
                          <th className="px-4 py-3 text-right text-sm font-medium text-slate-400">% Medicare</th>
                        </tr>
                      </thead>
                      <tbody>
                        {procedureDetail.top_providers.map((provider, i) => (
                          <motion.tr
                            key={`${provider.provider_name}-${i}`}
                            initial={{ opacity: 0, y: 10 }}
                            animate={{ opacity: 1, y: 0 }}
                            transition={{ delay: i * 0.05 }}
                            className="border-t border-slate-800/50 hover:bg-slate-800/30 transition-colors"
                          >
                            <td className="px-4 py-3">
                              <span className="text-sm text-white font-medium">{provider.provider_name}</span>
                            </td>
                            <td className="px-4 py-3 text-sm text-slate-400">
                              {provider.city && provider.state
                                ? `${provider.city}, ${provider.state}`
                                : provider.state || '-'}
                            </td>
                            <td className="px-4 py-3 text-right">
                              <span className="font-mono text-sm text-emerald-400">
                                {formatCurrency(provider.rate)}
                              </span>
                            </td>
                            <td className="px-4 py-3 text-right">
                              {provider.pct_of_medicare ? (
                                <span
                                  className={`font-mono text-sm ${
                                    provider.pct_of_medicare > 200
                                      ? 'text-rose-400'
                                      : provider.pct_of_medicare > 150
                                      ? 'text-amber-400'
                                      : 'text-emerald-400'
                                  }`}
                                >
                                  {provider.pct_of_medicare}%
                                </span>
                              ) : (
                                <span className="text-slate-500">-</span>
                              )}
                            </td>
                          </motion.tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <div className="text-center py-8 text-slate-500">
                    <AlertCircle className="h-8 w-8 mx-auto mb-2 text-slate-600" />
                    <p>No provider data available for this procedure</p>
                  </div>
                )}
              </GlassCard>
            </>
          ) : (
            <GlassCard padding="lg">
              <div className="text-center py-8 text-slate-500">
                <AlertCircle className="h-8 w-8 mx-auto mb-2 text-slate-600" />
                <p>Failed to load procedure details</p>
              </div>
            </GlassCard>
          )}
        </>
      )}
    </div>
  )
}

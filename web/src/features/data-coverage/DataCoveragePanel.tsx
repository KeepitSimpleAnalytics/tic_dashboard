import { useState } from 'react'
import { motion } from 'framer-motion'
import { useCoverage, useCodesByType } from '@/api/hooks/useCoverage'
import { GlassCard, StatCard } from '@/components/ui/GlassCard'
import { GradientText } from '@/components/ui/GradientText'
import { Badge } from '@/components/ui/Badge'
import { SkeletonChart, SkeletonTable } from '@/components/ui/Skeleton'
import { CompactCounter } from '@/components/ui/AnimatedCounter'
import { formatCurrency, formatCompact } from '@/utils/formatters'
import { CHART_COLORS } from '@/utils/colors'
import {
  Database,
  FileCode,
  Users,
  MapPin,
  CheckCircle2,
  AlertCircle,
  TrendingUp,
} from 'lucide-react'

const CODE_TYPE_COLORS: Record<string, string> = {
  CPT: CHART_COLORS.primary,
  HCPCS: CHART_COLORS.accent,
  'MS-DRG': CHART_COLORS.purple,
  RC: CHART_COLORS.success,
}

const CODE_TYPE_NAMES: Record<string, string> = {
  CPT: 'Current Procedural Terminology',
  HCPCS: 'Healthcare Common Procedure Coding System',
  'MS-DRG': 'Medicare Severity Diagnosis Related Groups',
  RC: 'Revenue Codes',
}

export function DataCoveragePanel() {
  const { data, isLoading, error } = useCoverage()
  const [selectedCodeType, setSelectedCodeType] = useState<string | null>('CPT')
  const { data: codeTypeDetail, isLoading: isLoadingDetail } = useCodesByType(selectedCodeType)

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {[...Array(4)].map((_, i) => (
            <div key={i} className="glass-card p-6 h-32 shimmer" />
          ))}
        </div>
        <SkeletonChart className="h-64" />
        <SkeletonTable rows={5} />
      </div>
    )
  }

  if (error) {
    return (
      <GlassCard className="p-8 text-center">
        <p className="text-rose-400">Error loading data coverage. Please try again.</p>
      </GlassCard>
    )
  }

  const codeTypeData = data?.code_types.map((ct) => ({
    ...ct,
    name: CODE_TYPE_NAMES[ct.code_type] || ct.code_type,
    color: CODE_TYPE_COLORS[ct.code_type] || CHART_COLORS.primary,
  })) || []

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <GradientText as="h2" variant="accent" className="text-2xl font-bold">
            Data Coverage
          </GradientText>
          <p className="text-slate-400 text-sm mt-1">
            Explore the depth and breadth of our healthcare pricing dataset
          </p>
        </div>
        <Badge variant="info">
          <Database className="h-3 w-3 mr-1" />
          Live Data
        </Badge>
      </div>

      {/* Hero Stats */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Total Rate Records"
          value={<CompactCounter value={data?.hero.total_records || 0} />}
          icon={<Database className="h-5 w-5" />}
          color="primary"
        />
        <StatCard
          label="Billing Codes"
          value={<CompactCounter value={data?.hero.unique_codes || 0} />}
          icon={<FileCode className="h-5 w-5" />}
          color="accent"
        />
        <StatCard
          label="Providers"
          value={<CompactCounter value={data?.hero.unique_providers || 0} />}
          icon={<Users className="h-5 w-5" />}
          color="success"
        />
        <StatCard
          label="Geographic Coverage"
          value={
            <span className="text-2xl font-bold">
              {data?.hero.unique_states || 0}+ States
            </span>
          }
          icon={<MapPin className="h-5 w-5" />}
          color="warning"
        />
      </div>

      {/* Code Type Distribution + Data Quality */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Code Type Distribution */}
        <GlassCard padding="lg">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold text-white">Code Type Distribution</h3>
            <Badge variant="info">Click to explore</Badge>
          </div>

          <div className="space-y-3">
            {codeTypeData.map((item) => {
              const isSelected = selectedCodeType === item.code_type
              const maxCount = Math.max(...codeTypeData.map(d => d.record_count))
              // Use log scale for visual bar width to show small values
              const logMax = Math.log10(maxCount)
              const logValue = Math.log10(Math.max(item.record_count, 1))
              const widthPercent = (logValue / logMax) * 100

              return (
                <motion.div
                  key={item.code_type}
                  className={`p-3 rounded-lg cursor-pointer transition-all ${
                    isSelected
                      ? 'bg-slate-700/50 ring-2 ring-white/20'
                      : 'bg-slate-800/30 hover:bg-slate-800/50'
                  }`}
                  onClick={() => setSelectedCodeType(item.code_type)}
                  whileHover={{ scale: 1.01 }}
                  whileTap={{ scale: 0.99 }}
                >
                  <div className="flex items-center justify-between mb-2">
                    <div className="flex items-center gap-2">
                      <span
                        className="w-3 h-3 rounded-full"
                        style={{ backgroundColor: item.color }}
                      />
                      <span className="font-medium text-white">{item.code_type}</span>
                      <span className="text-xs text-slate-500">
                        ({formatCompact(item.unique_codes)} codes)
                      </span>
                    </div>
                    <span className="font-mono text-sm text-white">
                      {formatCompact(item.record_count)}
                    </span>
                  </div>
                  <div className="h-2 bg-slate-700 rounded-full overflow-hidden">
                    <motion.div
                      className="h-full rounded-full"
                      style={{ backgroundColor: item.color }}
                      initial={{ width: 0 }}
                      animate={{ width: `${widthPercent}%` }}
                      transition={{ duration: 0.5 }}
                    />
                  </div>
                </motion.div>
              )
            })}
          </div>
          <p className="text-xs text-slate-500 mt-3">
            * Bar widths use logarithmic scale for visibility
          </p>
        </GlassCard>

        {/* Data Quality Metrics */}
        <GlassCard padding="lg">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold text-white">Data Quality</h3>
            <Badge variant="success">
              <CheckCircle2 className="h-3 w-3 mr-1" />
              Validated
            </Badge>
          </div>

          <div className="space-y-4">
            {/* Valid Providers */}
            <div>
              <div className="flex items-center justify-between mb-1">
                <span className="text-sm text-slate-300">Valid Providers</span>
                <span className="text-sm font-mono text-emerald-400">
                  {data?.quality.valid_provider_pct}%
                </span>
              </div>
              <div className="h-2 bg-slate-800 rounded-full overflow-hidden">
                <motion.div
                  initial={{ width: 0 }}
                  animate={{ width: `${data?.quality.valid_provider_pct || 0}%` }}
                  transition={{ duration: 0.8 }}
                  className="h-full rounded-full bg-emerald-500"
                />
              </div>
            </div>

            {/* Medicare Coverage */}
            <div>
              <div className="flex items-center justify-between mb-1">
                <span className="text-sm text-slate-300">Medicare Benchmark Coverage</span>
                <span className="text-sm font-mono text-primary-400">
                  {data?.quality.medicare_coverage_pct}%
                </span>
              </div>
              <div className="h-2 bg-slate-800 rounded-full overflow-hidden">
                <motion.div
                  initial={{ width: 0 }}
                  animate={{ width: `${data?.quality.medicare_coverage_pct || 0}%` }}
                  transition={{ duration: 0.8, delay: 0.1 }}
                  className="h-full rounded-full bg-primary-500"
                />
              </div>
            </div>

            {/* EIN Coverage */}
            <div>
              <div className="flex items-center justify-between mb-1">
                <span className="text-sm text-slate-300">EIN Coverage</span>
                <span className="text-sm font-mono text-amber-400">
                  {data?.quality.ein_coverage_pct}%
                </span>
              </div>
              <div className="h-2 bg-slate-800 rounded-full overflow-hidden">
                <motion.div
                  initial={{ width: 0 }}
                  animate={{ width: `${data?.quality.ein_coverage_pct || 0}%` }}
                  transition={{ duration: 0.8, delay: 0.2 }}
                  className="h-full rounded-full bg-amber-500"
                />
              </div>
            </div>

            {/* Org Linkage */}
            <div>
              <div className="flex items-center justify-between mb-1">
                <span className="text-sm text-slate-300">Organization Linkage</span>
                <span className="text-sm font-mono text-accent-400">
                  {data?.quality.org_linkage_pct}%
                </span>
              </div>
              <div className="h-2 bg-slate-800 rounded-full overflow-hidden">
                <motion.div
                  initial={{ width: 0 }}
                  animate={{ width: `${data?.quality.org_linkage_pct || 0}%` }}
                  transition={{ duration: 0.8, delay: 0.3 }}
                  className="h-full rounded-full bg-accent-500"
                />
              </div>
            </div>

            {/* Ghost Rate Warning */}
            {data?.quality.ghost_provider_pct && data.quality.ghost_provider_pct > 10 && (
              <div className="flex items-center gap-2 mt-4 p-2 rounded-lg bg-amber-500/10 border border-amber-500/20">
                <AlertCircle className="h-4 w-4 text-amber-400 flex-shrink-0" />
                <span className="text-xs text-amber-300">
                  {data.quality.ghost_provider_pct}% of providers are "ghost" (not in active NPPES registry)
                </span>
              </div>
            )}
          </div>
        </GlassCard>
      </div>

      {/* Code Type Drilldown */}
      <GlassCard padding="lg">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-3">
            <h3 className="text-lg font-semibold text-white">Code Type Drilldown</h3>
            {selectedCodeType && (
              <span
                className="px-2 py-1 rounded-md text-xs font-medium"
                style={{
                  backgroundColor: `${CODE_TYPE_COLORS[selectedCodeType]}20`,
                  color: CODE_TYPE_COLORS[selectedCodeType],
                }}
              >
                {selectedCodeType}
              </span>
            )}
          </div>
          {codeTypeDetail && (
            <div className="text-sm text-slate-400">
              {formatCompact(codeTypeDetail.unique_codes)} codes |{' '}
              {formatCompact(codeTypeDetail.total_records)} records
            </div>
          )}
        </div>

        {selectedCodeType && (
          <p className="text-sm text-slate-400 mb-4">
            {CODE_TYPE_NAMES[selectedCodeType]}
          </p>
        )}

        {isLoadingDetail ? (
          <SkeletonTable rows={5} />
        ) : codeTypeDetail?.top_codes.length ? (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-slate-900/50">
                <tr>
                  <th className="px-4 py-3 text-left text-sm font-medium text-slate-400">Code</th>
                  <th className="px-4 py-3 text-left text-sm font-medium text-slate-400">Description</th>
                  <th className="px-4 py-3 text-right text-sm font-medium text-slate-400">Volume</th>
                  <th className="px-4 py-3 text-right text-sm font-medium text-slate-400">Median Rate</th>
                </tr>
              </thead>
              <tbody>
                {codeTypeDetail.top_codes.map((code, i) => (
                  <motion.tr
                    key={code.code}
                    initial={{ opacity: 0, x: -10 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ delay: i * 0.05 }}
                    className="border-t border-slate-800/50 hover:bg-slate-800/30 transition-colors"
                  >
                    <td className="px-4 py-3">
                      <span
                        className="font-mono text-sm font-medium px-2 py-1 rounded"
                        style={{
                          backgroundColor: `${CODE_TYPE_COLORS[selectedCodeType!]}20`,
                          color: CODE_TYPE_COLORS[selectedCodeType!],
                        }}
                      >
                        {code.code}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-sm text-slate-300 max-w-md truncate">
                      {code.description}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <span className="font-mono text-sm text-white">
                        {formatCompact(code.record_count)}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <span className="font-mono text-sm text-emerald-400">
                        {formatCurrency(code.median_rate)}
                      </span>
                    </td>
                  </motion.tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="text-center py-8 text-slate-500">
            Select a code type above to see top codes
          </div>
        )}
      </GlassCard>

      {/* Rate Statistics Footer */}
      <GlassCard padding="md" className="bg-gradient-to-r from-slate-900/50 to-slate-800/50">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <TrendingUp className="h-5 w-5 text-primary-400" />
            <span className="text-sm font-medium text-slate-300">Rate Statistics</span>
          </div>
          <div className="flex items-center gap-8">
            <div className="text-center">
              <div className="text-xs text-slate-500 uppercase">Min</div>
              <div className="font-mono text-sm text-white">
                {formatCurrency(data?.rates.min_rate || 0)}
              </div>
            </div>
            <div className="text-center">
              <div className="text-xs text-slate-500 uppercase">Median</div>
              <div className="font-mono text-sm text-emerald-400 font-medium">
                {formatCurrency(data?.rates.median_rate || 0)}
              </div>
            </div>
            <div className="text-center">
              <div className="text-xs text-slate-500 uppercase">Average</div>
              <div className="font-mono text-sm text-primary-400">
                {formatCurrency(data?.rates.avg_rate || 0)}
              </div>
            </div>
            <div className="text-center">
              <div className="text-xs text-slate-500 uppercase">Max</div>
              <div className="font-mono text-sm text-white">
                {formatCurrency(data?.rates.max_rate || 0)}
              </div>
            </div>
          </div>
        </div>
      </GlassCard>
    </div>
  )
}

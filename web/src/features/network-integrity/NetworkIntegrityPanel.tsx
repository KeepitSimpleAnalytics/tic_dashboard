import { useMemo } from 'react'
import { motion } from 'framer-motion'
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts'
import { useNetworkIntegrity } from '@/api/hooks/useNetwork'
import { GlassCard, StatCard } from '@/components/ui/GlassCard'
import { GradientText } from '@/components/ui/GradientText'
import { Badge } from '@/components/ui/Badge'
import { SkeletonChart, SkeletonCard, SkeletonMap } from '@/components/ui/Skeleton'
import { CompactCounter, PercentCounter } from '@/components/ui/AnimatedCounter'
import { formatPercent } from '@/utils/formatters'
import { getPercentColor, CHART_COLORS } from '@/utils/colors'
import { Network, Ghost, Building, MapPin, Users, AlertTriangle } from 'lucide-react'

export function NetworkIntegrityPanel() {
  const { data, isLoading, error } = useNetworkIntegrity()

  // Process chart data
  const taxonomyData = useMemo(() => {
    if (!data?.by_taxonomy) return []
    return data.by_taxonomy.slice(0, 10).map((t) => ({
      name: t.taxonomy_name || t.taxonomy.slice(0, 8),
      total: t.count,
      ghost: t.ghost_count,
      valid: t.count - t.ghost_count,
      ghostPct: t.ghost_pct,
    }))
  }, [data])

  const geoData = useMemo(() => {
    if (!data?.geo_points) return []
    return data.geo_points.slice(0, 8)
  }, [data])

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {[...Array(4)].map((_, i) => (
            <SkeletonCard key={i} />
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <SkeletonChart className="h-80" />
          <SkeletonMap className="h-80" />
        </div>
      </div>
    )
  }

  if (error) {
    return (
      <GlassCard className="p-8 text-center">
        <p className="text-rose-400">Error loading network data. Please try again.</p>
      </GlassCard>
    )
  }

  const summary = data?.summary || {
    total_npis: 0,
    ghost_count: 0,
    ghost_pct: 0,
    ein_coverage_pct: 0,
    unique_taxonomies: 0,
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <GradientText as="h2" variant="accent" className="text-2xl font-bold">
            Network Integrity
          </GradientText>
          <p className="text-slate-400 text-sm mt-1">
            Ghost providers, EIN coverage, and taxonomy analysis
          </p>
        </div>
        {summary.ghost_pct > 10 && (
          <Badge variant="danger" pulse>
            <AlertTriangle className="h-3 w-3 mr-1" />
            High ghost rate
          </Badge>
        )}
      </div>

      {/* Stats row */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Total NPIs"
          value={<CompactCounter value={summary.total_npis} />}
          icon={<Users className="h-5 w-5" />}
          color="primary"
        />
        <StatCard
          label="Ghost Providers"
          value={<CompactCounter value={summary.ghost_count} />}
          subValue={`(${formatPercent(summary.ghost_pct)})`}
          icon={<Ghost className="h-5 w-5" />}
          color={summary.ghost_pct > 10 ? 'danger' : 'warning'}
        />
        <StatCard
          label="EIN Coverage"
          value={<PercentCounter value={summary.ein_coverage_pct} />}
          icon={<Building className="h-5 w-5" />}
          color={summary.ein_coverage_pct > 80 ? 'success' : 'warning'}
        />
        <StatCard
          label="Unique Taxonomies"
          value={summary.unique_taxonomies}
          icon={<Network className="h-5 w-5" />}
          color="accent"
        />
      </div>

      {/* Charts row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Taxonomy breakdown */}
        <GlassCard padding="lg">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold text-white">By Taxonomy</h3>
            <Badge variant="ghost">{taxonomyData.length} types</Badge>
          </div>

          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={taxonomyData}
                layout="vertical"
                margin={{ top: 5, right: 30, left: 80, bottom: 5 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" horizontal={false} />
                <XAxis type="number" stroke="#64748b" tick={{ fill: '#94a3b8', fontSize: 11 }} />
                <YAxis
                  type="category"
                  dataKey="name"
                  stroke="#64748b"
                  tick={{ fill: '#94a3b8', fontSize: 11 }}
                  width={70}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: 'rgba(15, 23, 42, 0.95)',
                    border: '1px solid rgba(255, 255, 255, 0.1)',
                    borderRadius: '8px',
                  }}
                  formatter={(value: number, name: string) => [
                    value,
                    name === 'valid' ? 'Valid' : 'Ghost',
                  ]}
                />
                <Bar dataKey="valid" stackId="a" fill={CHART_COLORS.success} radius={[0, 0, 0, 0]} />
                <Bar dataKey="ghost" stackId="a" fill={CHART_COLORS.danger} radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        {/* Geographic distribution */}
        <GlassCard padding="lg">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold text-white">Geographic Distribution</h3>
            <Badge variant="ghost">{geoData.length} cities</Badge>
          </div>

          <div className="space-y-3">
            {geoData.map((point, i) => (
              <motion.div
                key={point.city}
                initial={{ opacity: 0, x: -10 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: i * 0.05 }}
                className="flex items-center gap-3 p-3 rounded-lg bg-slate-800/30 hover:bg-slate-800/50 transition-colors"
              >
                <div
                  className="w-10 h-10 rounded-full flex items-center justify-center"
                  style={{ backgroundColor: getPercentColor(point.ghost_pct) + '20' }}
                >
                  <MapPin
                    className="h-5 w-5"
                    style={{ color: getPercentColor(point.ghost_pct) }}
                  />
                </div>
                <div className="flex-1">
                  <div className="text-sm font-medium text-white">{point.city}</div>
                  <div className="text-xs text-slate-400">
                    {point.npi_count.toLocaleString()} NPIs
                  </div>
                </div>
                <div className="text-right">
                  <div
                    className="text-sm font-mono font-medium"
                    style={{ color: getPercentColor(point.ghost_pct) }}
                  >
                    {formatPercent(point.ghost_pct)}
                  </div>
                  <div className="text-xs text-slate-500">ghost</div>
                </div>
                {/* Mini bar */}
                <div className="w-20 h-2 bg-slate-700 rounded-full overflow-hidden">
                  <div
                    className="h-full rounded-full transition-all"
                    style={{
                      width: `${Math.min(point.ghost_pct * 2, 100)}%`,
                      backgroundColor: getPercentColor(point.ghost_pct),
                    }}
                  />
                </div>
              </motion.div>
            ))}
          </div>
        </GlassCard>
      </div>

      {/* EIN Coverage breakdown */}
      <GlassCard padding="lg">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-lg font-semibold text-white">EIN Coverage by City</h3>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-8 gap-4">
          {geoData.map((point) => {
            const einPct = (point.has_ein_count / point.npi_count) * 100
            return (
              <motion.div
                key={point.city}
                whileHover={{ scale: 1.02 }}
                className="text-center p-3 rounded-lg bg-slate-800/30"
              >
                <div className="relative w-16 h-16 mx-auto mb-2">
                  <svg className="w-full h-full transform -rotate-90">
                    <circle
                      cx="32"
                      cy="32"
                      r="28"
                      stroke="#334155"
                      strokeWidth="4"
                      fill="none"
                    />
                    <circle
                      cx="32"
                      cy="32"
                      r="28"
                      stroke={einPct > 80 ? CHART_COLORS.success : CHART_COLORS.warning}
                      strokeWidth="4"
                      fill="none"
                      strokeDasharray={`${(einPct / 100) * 176} 176`}
                      strokeLinecap="round"
                    />
                  </svg>
                  <div className="absolute inset-0 flex items-center justify-center">
                    <span className="text-xs font-mono font-bold text-white">
                      {Math.round(einPct)}%
                    </span>
                  </div>
                </div>
                <div className="text-xs text-slate-400 truncate">{point.city}</div>
              </motion.div>
            )
          })}
        </div>
      </GlassCard>
    </div>
  )
}

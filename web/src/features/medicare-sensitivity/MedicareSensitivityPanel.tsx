import { useMemo, useState } from 'react'
import { motion } from 'framer-motion'
import {
  ScatterChart,
  Scatter,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
  ZAxis,
} from 'recharts'
import { useMedicareSensitivity } from '@/api/hooks/useMedicare'
import { GlassCard, StatCard } from '@/components/ui/GlassCard'
import { GradientText } from '@/components/ui/GradientText'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
import { SkeletonChart, SkeletonCard } from '@/components/ui/Skeleton'
import { PercentCounter } from '@/components/ui/AnimatedCounter'
import { formatPercent, formatCurrency } from '@/utils/formatters'
import { getMedicareColor, CHART_COLORS } from '@/utils/colors'
import { Target, TrendingUp, TrendingDown, Lock, Unlock } from 'lucide-react'

export function MedicareSensitivityPanel() {
  const { data, isLoading } = useMedicareSensitivity()
  const [lockedMedian, setLockedMedian] = useState(false)

  const chartData = useMemo(() => {
    if (!data?.scatter_points) return []
    return data.scatter_points.map((point) => ({
      ...point,
      x: point.volume,
      y: point.pct_medicare,
      z: Math.min(point.avg_rate / 10, 100), // Size based on rate
      fill: getMedicareColor(point.pct_medicare),
    }))
  }, [data])

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {[...Array(4)].map((_, i) => (
            <SkeletonCard key={i} />
          ))}
        </div>
        <SkeletonChart className="h-96" />
      </div>
    )
  }

  const stats = data || {
    median_pct: 100,
    mean_pct: 100,
    total_providers: 0,
    outliers: { high: [], low: [] },
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <GradientText as="h2" variant="ocean" className="text-2xl font-bold">
            Medicare Benchmark Sensitivity
          </GradientText>
          <p className="text-slate-400 text-sm mt-1">
            Analyze provider rates relative to Medicare fee schedule
          </p>
        </div>
        <Button
          variant={lockedMedian ? 'primary' : 'ghost'}
          size="sm"
          onClick={() => setLockedMedian(!lockedMedian)}
          icon={lockedMedian ? <Lock className="h-4 w-4" /> : <Unlock className="h-4 w-4" />}
        >
          {lockedMedian ? 'Median Locked' : 'Lock Median'}
        </Button>
      </div>

      {/* Stats row */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Median % of Medicare"
          value={<PercentCounter value={stats.median_pct} />}
          icon={<Target className="h-5 w-5" />}
          color="primary"
        />
        <StatCard
          label="Mean % of Medicare"
          value={<PercentCounter value={stats.mean_pct} />}
          icon={<Target className="h-5 w-5" />}
          color="accent"
        />
        <StatCard
          label="High Outliers"
          value={stats.outliers?.high?.length || 0}
          subValue="> 400%"
          icon={<TrendingUp className="h-5 w-5" />}
          color="danger"
        />
        <StatCard
          label="Low Outliers"
          value={stats.outliers?.low?.length || 0}
          subValue="< 50%"
          icon={<TrendingDown className="h-5 w-5" />}
          color="success"
        />
      </div>

      {/* Main content */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Scatter plot */}
        <GlassCard padding="lg" className="lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold text-white">Provider Distribution</h3>
            <Badge variant="ghost">
              {stats.total_providers} providers
            </Badge>
          </div>

          <div className="h-96">
            <ResponsiveContainer width="100%" height="100%">
              <ScatterChart margin={{ top: 20, right: 20, bottom: 20, left: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
                <XAxis
                  type="number"
                  dataKey="x"
                  name="Volume"
                  stroke="#64748b"
                  tick={{ fill: '#94a3b8', fontSize: 11 }}
                  label={{ value: 'Volume (# of rates)', position: 'bottom', fill: '#64748b', fontSize: 12 }}
                />
                <YAxis
                  type="number"
                  dataKey="y"
                  name="% of Medicare"
                  stroke="#64748b"
                  tick={{ fill: '#94a3b8', fontSize: 11 }}
                  domain={[0, 500]}
                  label={{ value: '% of Medicare', angle: -90, position: 'left', fill: '#64748b', fontSize: 12 }}
                />
                <ZAxis type="number" dataKey="z" range={[20, 200]} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: 'rgba(15, 23, 42, 0.95)',
                    border: '1px solid rgba(255, 255, 255, 0.1)',
                    borderRadius: '8px',
                    padding: '12px',
                  }}
                  content={({ payload }) => {
                    if (!payload?.[0]?.payload) return null
                    const point = payload[0].payload
                    return (
                      <div className="space-y-1">
                        <div className="font-medium text-white">{point.name || point.npi}</div>
                        {point.master_org_name && (
                          <div className="text-xs text-slate-400">{point.master_org_name}</div>
                        )}
                        <div className="text-sm">
                          <span className="text-slate-400">Rate: </span>
                          <span className="text-white font-mono">{formatCurrency(point.avg_rate)}</span>
                        </div>
                        <div className="text-sm">
                          <span className="text-slate-400">% Medicare: </span>
                          <span
                            className="font-mono font-medium"
                            style={{ color: getMedicareColor(point.pct_medicare) }}
                          >
                            {formatPercent(point.pct_medicare)}
                          </span>
                        </div>
                        <div className="text-sm">
                          <span className="text-slate-400">Volume: </span>
                          <span className="text-white">{point.volume}</span>
                        </div>
                      </div>
                    )
                  }}
                />
                {/* Reference lines */}
                <ReferenceLine
                  y={100}
                  stroke={CHART_COLORS.success}
                  strokeDasharray="5 5"
                  label={{ value: 'Medicare', fill: CHART_COLORS.success, fontSize: 11 }}
                />
                {lockedMedian && (
                  <ReferenceLine
                    y={stats.median_pct}
                    stroke={CHART_COLORS.accent}
                    strokeWidth={2}
                    label={{ value: `Median: ${formatPercent(stats.median_pct)}`, fill: CHART_COLORS.accent, fontSize: 11 }}
                  />
                )}
                <ReferenceLine
                  y={400}
                  stroke={CHART_COLORS.danger}
                  strokeDasharray="3 3"
                  label={{ value: 'High Threshold', fill: CHART_COLORS.danger, fontSize: 10 }}
                />
                <Scatter
                  name="Providers"
                  data={chartData}
                  fill={CHART_COLORS.primary}
                />
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        {/* Outliers panel */}
        <GlassCard padding="lg">
          <h3 className="text-lg font-semibold text-white mb-4">Outliers</h3>

          {/* High outliers */}
          <div className="mb-6">
            <div className="flex items-center gap-2 mb-3">
              <TrendingUp className="h-4 w-4 text-rose-400" />
              <span className="text-sm font-medium text-rose-400">Above 400%</span>
            </div>
            <div className="space-y-2">
              {stats.outliers?.high?.slice(0, 5).map((outlier, i) => (
                <motion.div
                  key={outlier.npi}
                  initial={{ opacity: 0, x: 10 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: i * 0.05 }}
                  className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/20 hover:bg-rose-500/20 transition-colors cursor-pointer"
                >
                  <div className="flex items-center justify-between">
                    <div className="truncate">
                      <div className="text-sm font-medium text-white truncate">
                        {outlier.name || outlier.npi}
                      </div>
                      <div className="text-xs text-slate-400">{outlier.city}</div>
                    </div>
                    <div className="text-right">
                      <div className="text-sm font-mono font-bold text-rose-400">
                        {formatPercent(outlier.pct_medicare)}
                      </div>
                      <div className="text-xs text-slate-500">
                        {formatCurrency(outlier.rate)}
                      </div>
                    </div>
                  </div>
                </motion.div>
              ))}
              {(!stats.outliers?.high || stats.outliers.high.length === 0) && (
                <div className="text-sm text-slate-500 text-center py-4">
                  No high outliers detected
                </div>
              )}
            </div>
          </div>

          {/* Low outliers */}
          <div>
            <div className="flex items-center gap-2 mb-3">
              <TrendingDown className="h-4 w-4 text-emerald-400" />
              <span className="text-sm font-medium text-emerald-400">Below 50%</span>
            </div>
            <div className="space-y-2">
              {stats.outliers?.low?.slice(0, 5).map((outlier, i) => (
                <motion.div
                  key={outlier.npi}
                  initial={{ opacity: 0, x: 10 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: i * 0.05 }}
                  className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/20 hover:bg-emerald-500/20 transition-colors cursor-pointer"
                >
                  <div className="flex items-center justify-between">
                    <div className="truncate">
                      <div className="text-sm font-medium text-white truncate">
                        {outlier.name || outlier.npi}
                      </div>
                      <div className="text-xs text-slate-400">{outlier.city}</div>
                    </div>
                    <div className="text-right">
                      <div className="text-sm font-mono font-bold text-emerald-400">
                        {formatPercent(outlier.pct_medicare)}
                      </div>
                      <div className="text-xs text-slate-500">
                        {formatCurrency(outlier.rate)}
                      </div>
                    </div>
                  </div>
                </motion.div>
              ))}
              {(!stats.outliers?.low || stats.outliers.low.length === 0) && (
                <div className="text-sm text-slate-500 text-center py-4">
                  No low outliers detected
                </div>
              )}
            </div>
          </div>
        </GlassCard>
      </div>
    </div>
  )
}

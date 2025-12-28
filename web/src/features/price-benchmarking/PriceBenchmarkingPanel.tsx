import { useMemo } from 'react'
import { motion } from 'framer-motion'
import {
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
  BarChart,
  Bar,
  Cell,
} from 'recharts'
import { useRates } from '@/api/hooks/useRates'
import { GlassCard, StatCard } from '@/components/ui/GlassCard'
import { GradientText } from '@/components/ui/GradientText'
import { Badge } from '@/components/ui/Badge'
import { SkeletonChart, SkeletonTable } from '@/components/ui/Skeleton'
import { CompactCounter, CurrencyCounter, PercentCounter } from '@/components/ui/AnimatedCounter'
import { formatCurrency, formatPercent } from '@/utils/formatters'
import { getMedicareColor, CHART_COLORS } from '@/utils/colors'
import { TrendingUp, DollarSign, Users, Activity } from 'lucide-react'

export function PriceBenchmarkingPanel() {
  const { data, isLoading, error } = useRates()

  // Process data for charts
  const chartData = useMemo(() => {
    if (!data?.distributions?.[0]) return null

    const dist = data.distributions[0]

    // Get histogram data from API
    const histogram = dist.histogram || []

    return {
      distribution: dist,
      histogram,
      medicareRate: dist.medicare_rate,
      median: dist.quartiles.p50,
      avgPctMedicare: dist.avg_pct_medicare,
    }
  }, [data])

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {[...Array(4)].map((_, i) => (
            <div key={i} className="glass-card p-6 h-32 shimmer" />
          ))}
        </div>
        <SkeletonChart className="h-80" />
        <SkeletonTable rows={5} />
      </div>
    )
  }

  if (error) {
    return (
      <GlassCard className="p-8 text-center">
        <p className="text-rose-400">Error loading data. Please try again.</p>
      </GlassCard>
    )
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <GradientText as="h2" variant="primary" className="text-2xl font-bold">
            Price Benchmarking
          </GradientText>
          <p className="text-slate-400 text-sm mt-1">
            Compare negotiated rates against Medicare fee schedule
          </p>
        </div>
        <Badge variant="success" pulse>
          {data?.total_providers || 0} providers
        </Badge>
      </div>

      {/* Stats row */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Median Rate"
          value={<CurrencyCounter value={chartData?.median || 0} />}
          icon={<DollarSign className="h-5 w-5" />}
          color="primary"
        />
        <StatCard
          label="Medicare Rate"
          value={<CurrencyCounter value={chartData?.medicareRate || 0} />}
          icon={<Activity className="h-5 w-5" />}
          color="accent"
        />
        <StatCard
          label="Avg % of Medicare"
          value={<PercentCounter value={chartData?.avgPctMedicare || 0} />}
          icon={<TrendingUp className="h-5 w-5" />}
          trend={{ value: 3.2, label: 'vs last month' }}
          color="warning"
        />
        <StatCard
          label="Total Providers"
          value={<CompactCounter value={data?.total_providers || 0} />}
          icon={<Users className="h-5 w-5" />}
          color="success"
        />
      </div>

      {/* Distribution chart */}
      <GlassCard padding="lg">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-lg font-semibold text-white">Rate Distribution</h3>
          <Badge variant="info">
            Code: {chartData?.distribution?.code || 'All'}
          </Badge>
        </div>

        <div className="h-80">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData?.histogram} margin={{ top: 20, right: 30, left: 20, bottom: 5 }}>
              <defs>
                <linearGradient id="barGradient" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={CHART_COLORS.primary} stopOpacity={0.8} />
                  <stop offset="100%" stopColor={CHART_COLORS.primary} stopOpacity={0.3} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#334155" vertical={false} />
              <XAxis
                dataKey="bucket"
                stroke="#64748b"
                tick={{ fill: '#94a3b8', fontSize: 12 }}
              />
              <YAxis
                stroke="#64748b"
                tick={{ fill: '#94a3b8', fontSize: 12 }}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: 'rgba(15, 23, 42, 0.95)',
                  border: '1px solid rgba(255, 255, 255, 0.1)',
                  borderRadius: '8px',
                  backdropFilter: 'blur(10px)',
                }}
                labelStyle={{ color: '#e2e8f0' }}
                itemStyle={{ color: '#94a3b8' }}
              />
              <ReferenceLine
                x={chartData?.medicareRate ? `$${Math.floor(chartData.medicareRate / 200) * 200}-${Math.floor(chartData.medicareRate / 200) * 200 + 200}` : undefined}
                stroke={CHART_COLORS.accent}
                strokeDasharray="5 5"
                label={{
                  value: 'Medicare',
                  fill: CHART_COLORS.accent,
                  fontSize: 12,
                }}
              />
              <Bar dataKey="count" fill="url(#barGradient)" radius={[4, 4, 0, 0]}>
                {chartData?.histogram.map((_, index) => (
                  <Cell
                    key={`cell-${index}`}
                    fill={CHART_COLORS.primary}
                    opacity={0.8 - index * 0.1}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </GlassCard>

      {/* Provider table */}
      <GlassCard padding="none">
        <div className="p-4 border-b border-slate-800">
          <h3 className="text-lg font-semibold text-white">Provider Rates</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="bg-slate-900/50">
              <tr>
                <th className="px-4 py-3 text-left text-sm font-medium text-slate-400">Provider</th>
                <th className="px-4 py-3 text-left text-sm font-medium text-slate-400">Organization</th>
                <th className="px-4 py-3 text-left text-sm font-medium text-slate-400">City</th>
                <th className="px-4 py-3 text-right text-sm font-medium text-slate-400">Rate</th>
                <th className="px-4 py-3 text-right text-sm font-medium text-slate-400">% Medicare</th>
                <th className="px-4 py-3 text-left text-sm font-medium text-slate-400">Payer</th>
              </tr>
            </thead>
            <tbody>
              {data?.providers?.slice(0, 10).map((provider, i) => (
                <motion.tr
                  key={provider.npi}
                  initial={{ opacity: 0, x: -10 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: i * 0.05 }}
                  className="border-t border-slate-800/50 hover:bg-slate-800/30 transition-colors cursor-pointer"
                >
                  <td className="px-4 py-3">
                    <div className="text-sm font-medium text-white truncate max-w-[200px]">
                      {provider.name || provider.npi}
                    </div>
                    <div className="text-xs text-slate-500">{provider.npi}</div>
                  </td>
                  <td className="px-4 py-3 text-sm text-slate-300 truncate max-w-[150px]">
                    {provider.master_org_name || '-'}
                  </td>
                  <td className="px-4 py-3 text-sm text-slate-400">
                    {provider.city || '-'}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <span className="font-mono text-sm text-white">
                      {formatCurrency(provider.rate)}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    {provider.pct_medicare ? (
                      <span
                        className="font-mono text-sm font-medium"
                        style={{ color: getMedicareColor(provider.pct_medicare) }}
                      >
                        {formatPercent(provider.pct_medicare)}
                      </span>
                    ) : (
                      <span className="text-slate-500">-</span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-sm text-slate-400 truncate max-w-[150px]">
                    {provider.payer_name}
                  </td>
                </motion.tr>
              ))}
            </tbody>
          </table>
        </div>
      </GlassCard>
    </div>
  )
}

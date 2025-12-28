import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { useOrgList, useOrgScorecard } from '@/api/hooks/useScorecard'
import { GlassCard, StatCard } from '@/components/ui/GlassCard'
import { GradientText } from '@/components/ui/GradientText'
import { Badge, ConfidenceBadge } from '@/components/ui/Badge'
import { IconButton } from '@/components/ui/Button'
import { SkeletonCard } from '@/components/ui/Skeleton'
import { PercentCounter } from '@/components/ui/AnimatedCounter'
import { formatPercent } from '@/utils/formatters'
import { cn } from '@/utils/cn'
import {
  Building2,
  Users,
  Ghost,
  CheckCircle,
  X,
  ChevronRight,
  MapPin,
  FileText,
  TrendingUp,
} from 'lucide-react'

export function ScorecardsPanel() {
  const { data, isLoading } = useOrgList()
  const [selectedOrgId, setSelectedOrgId] = useState<string | null>(null)
  const { data: orgDetail } = useOrgScorecard(selectedOrgId)

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {[...Array(6)].map((_, i) => (
            <SkeletonCard key={i} />
          ))}
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <GradientText as="h2" variant="success" className="text-2xl font-bold">
            Provider Scorecards
          </GradientText>
          <p className="text-slate-400 text-sm mt-1">
            Organization metrics, NPI coverage, and rate analysis
          </p>
        </div>
        <Badge variant="info">
          {data?.total || 0} organizations
        </Badge>
      </div>

      {/* Organization grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {data?.orgs.map((org, i) => (
          <motion.div
            key={org.master_org_id}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.05 }}
          >
            <OrgCard
              org={org}
              onClick={() => setSelectedOrgId(org.master_org_id)}
              isSelected={selectedOrgId === org.master_org_id}
            />
          </motion.div>
        ))}
      </div>

      {/* Detail drawer */}
      <AnimatePresence>
        {selectedOrgId && orgDetail && (
          <OrgDrawer
            org={orgDetail}
            onClose={() => setSelectedOrgId(null)}
          />
        )}
      </AnimatePresence>
    </div>
  )
}

interface OrgCardProps {
  org: {
    master_org_id: string
    name: string
    confidence: string
    npi_count: number
    ghost_count: number
    has_ein: boolean
    avg_medicare_pct: number | null
    city: string | null
  }
  onClick: () => void
  isSelected: boolean
}

function OrgCard({ org, onClick, isSelected }: OrgCardProps) {
  const ghostPct = org.npi_count > 0 ? (org.ghost_count / org.npi_count) * 100 : 0

  return (
    <GlassCard
      hover
      padding="none"
      className={cn(
        'cursor-pointer transition-all',
        isSelected && 'ring-2 ring-primary-500'
      )}
      onClick={onClick}
    >
      <div className="p-4">
        {/* Header */}
        <div className="flex items-start justify-between mb-3">
          <div className="flex items-center gap-2">
            <div className="p-2 rounded-lg bg-primary-500/10">
              <Building2 className="h-5 w-5 text-primary-400" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-white truncate max-w-[180px]">
                {org.name}
              </h3>
              {org.city && (
                <div className="flex items-center gap-1 text-xs text-slate-500">
                  <MapPin className="h-3 w-3" />
                  {org.city}
                </div>
              )}
            </div>
          </div>
          <ConfidenceBadge level={org.confidence as 'high' | 'medium' | 'low'} showLabel={false} />
        </div>

        {/* Stats */}
        <div className="grid grid-cols-3 gap-2 mb-3">
          <div className="text-center p-2 rounded bg-slate-800/30">
            <div className="text-lg font-bold text-white font-mono">{org.npi_count}</div>
            <div className="text-xs text-slate-500">NPIs</div>
          </div>
          <div className="text-center p-2 rounded bg-slate-800/30">
            <div
              className="text-lg font-bold font-mono"
              style={{ color: ghostPct > 10 ? '#f43f5e' : '#10b981' }}
            >
              {org.ghost_count}
            </div>
            <div className="text-xs text-slate-500">Ghost</div>
          </div>
          <div className="text-center p-2 rounded bg-slate-800/30">
            <div className="text-lg font-bold text-white font-mono">
              {org.avg_medicare_pct ? `${Math.round(org.avg_medicare_pct)}%` : '-'}
            </div>
            <div className="text-xs text-slate-500">Medicare</div>
          </div>
        </div>

        {/* Badges */}
        <div className="flex items-center justify-between">
          <div className="flex gap-1">
            {org.has_ein ? (
              <Badge variant="success" size="sm">
                <CheckCircle className="h-3 w-3 mr-1" />
                EIN
              </Badge>
            ) : (
              <Badge variant="warning" size="sm">
                No EIN
              </Badge>
            )}
            {ghostPct > 10 && (
              <Badge variant="danger" size="sm">
                <Ghost className="h-3 w-3 mr-1" />
                {formatPercent(ghostPct)}
              </Badge>
            )}
          </div>
          <ChevronRight className="h-4 w-4 text-slate-500" />
        </div>
      </div>

      {/* Bottom accent */}
      <div
        className="h-1 w-full"
        style={{
          background: `linear-gradient(90deg,
            ${org.confidence === 'high' ? '#10b981' : org.confidence === 'medium' ? '#f59e0b' : '#f43f5e'} 0%,
            transparent 100%
          )`,
        }}
      />
    </GlassCard>
  )
}

interface OrgDrawerProps {
  org: {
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
      city: string | null
      is_ghost: boolean
    }>
    top_codes: string[]
    cities: string[]
  }
  onClose: () => void
}

function OrgDrawer({ org, onClose }: OrgDrawerProps) {
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex justify-end"
    >
      {/* Backdrop */}
      <div className="absolute inset-0 bg-black/50" onClick={onClose} />

      {/* Drawer */}
      <motion.div
        initial={{ x: '100%' }}
        animate={{ x: 0 }}
        exit={{ x: '100%' }}
        transition={{ type: 'spring', damping: 30, stiffness: 300 }}
        className="relative w-full max-w-lg bg-slate-950 border-l border-white/10 overflow-y-auto"
      >
        {/* Header */}
        <div className="sticky top-0 z-10 bg-slate-950/95 backdrop-blur-xl border-b border-white/10 p-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-xl font-bold text-white">{org.name}</h2>
              <div className="flex items-center gap-2 mt-1">
                <ConfidenceBadge level={org.confidence as 'high' | 'medium' | 'low'} />
                {org.cities.length > 0 && (
                  <span className="text-sm text-slate-400">
                    {org.cities.slice(0, 3).join(', ')}
                  </span>
                )}
              </div>
            </div>
            <IconButton onClick={onClose}>
              <X className="h-5 w-5" />
            </IconButton>
          </div>
        </div>

        {/* Content */}
        <div className="p-4 space-y-6">
          {/* Summary stats */}
          <div className="grid grid-cols-2 gap-3">
            <StatCard
              label="Total NPIs"
              value={org.summary.npi_count}
              icon={<Users className="h-4 w-4" />}
              padding="sm"
              color="primary"
            />
            <StatCard
              label="Ghost Rate"
              value={<PercentCounter value={org.summary.ghost_pct} />}
              icon={<Ghost className="h-4 w-4" />}
              padding="sm"
              color={org.summary.ghost_pct > 10 ? 'danger' : 'success'}
            />
            <StatCard
              label="Tracer Coverage"
              value={org.summary.tracer_coverage}
              icon={<FileText className="h-4 w-4" />}
              padding="sm"
              color="accent"
            />
            <StatCard
              label="Avg Medicare %"
              value={org.summary.avg_medicare_pct ? <PercentCounter value={org.summary.avg_medicare_pct} /> : '-'}
              icon={<TrendingUp className="h-4 w-4" />}
              padding="sm"
              color="warning"
            />
          </div>

          {/* Top codes */}
          {org.top_codes.length > 0 && (
            <GlassCard padding="sm">
              <h3 className="text-sm font-medium text-slate-400 mb-2">Top Billing Codes</h3>
              <div className="flex flex-wrap gap-2">
                {org.top_codes.map((code) => (
                  <Badge key={code} variant="ghost">{code}</Badge>
                ))}
              </div>
            </GlassCard>
          )}

          {/* NPI list */}
          <div>
            <h3 className="text-sm font-medium text-slate-400 mb-3">NPIs ({org.npis.length})</h3>
            <div className="space-y-2 max-h-96 overflow-y-auto">
              {org.npis.map((npi, i) => (
                <motion.div
                  key={npi.npi}
                  initial={{ opacity: 0, x: 10 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: i * 0.02 }}
                  className={cn(
                    'p-3 rounded-lg border transition-colors',
                    npi.is_ghost
                      ? 'bg-rose-500/5 border-rose-500/20'
                      : 'bg-slate-800/30 border-slate-700/50 hover:bg-slate-800/50'
                  )}
                >
                  <div className="flex items-center justify-between">
                    <div>
                      <div className="text-sm font-medium text-white">
                        {npi.name || npi.npi}
                      </div>
                      <div className="text-xs text-slate-500">
                        {npi.npi} {npi.taxonomy && `• ${npi.taxonomy}`}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      {npi.city && (
                        <span className="text-xs text-slate-400">{npi.city}</span>
                      )}
                      {npi.is_ghost && (
                        <Badge variant="danger" size="sm">
                          <Ghost className="h-3 w-3" />
                        </Badge>
                      )}
                    </div>
                  </div>
                </motion.div>
              ))}
            </div>
          </div>
        </div>
      </motion.div>
    </motion.div>
  )
}

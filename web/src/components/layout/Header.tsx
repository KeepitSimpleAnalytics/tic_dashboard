import { Activity, Moon, Sun, Menu } from 'lucide-react'
import { motion } from 'framer-motion'
import { useState, useEffect } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from '@/api/client'
import { GradientText } from '@/components/ui/GradientText'
import { IconButton } from '@/components/ui/Button'
import { Badge } from '@/components/ui/Badge'

interface HeaderProps {
  onMenuClick?: () => void
}

export function Header({ onMenuClick }: HeaderProps) {
  const [isDark, setIsDark] = useState(true)

  // Fetch dashboard stats
  const { data: stats, isLoading, error } = useQuery({
    queryKey: ['dashboard-stats'],
    queryFn: () => api.getStats(),
    staleTime: 0,
    refetchInterval: 60000, // Refresh every minute
  })

  // Debug logging
  console.log('Stats query:', { stats, isLoading, error })

  // Toggle dark mode
  useEffect(() => {
    document.documentElement.classList.toggle('dark', isDark)
  }, [isDark])

  return (
    <header className="sticky top-0 z-50 w-full">
      {/* Mesh gradient background */}
      <div className="absolute inset-0 mesh-background opacity-50" />

      {/* Glass header */}
      <div className="relative bg-slate-950/80 backdrop-blur-xl border-b border-white/5">
        <div className="flex items-center justify-between px-4 lg:px-6 h-16">
          {/* Left: Logo & Title */}
          <div className="flex items-center gap-4">
            <IconButton
              className="lg:hidden"
              onClick={onMenuClick}
            >
              <Menu className="h-5 w-5" />
            </IconButton>

            <motion.div
              className="flex items-center gap-3"
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
            >
              {/* Logo */}
              <div className="relative">
                <div className="absolute inset-0 bg-primary-500 rounded-lg blur-lg opacity-50" />
                <div className="relative bg-gradient-to-br from-primary-500 to-purple-600 p-2 rounded-lg">
                  <Activity className="h-5 w-5 text-white" />
                </div>
              </div>

              {/* Title */}
              <div className="hidden sm:block">
                <GradientText variant="primary" className="text-lg font-bold tracking-tight">
                  Raleigh Transparency Studio
                </GradientText>
              </div>
            </motion.div>

            {/* Live indicator */}
            <Badge variant="success" pulse size="sm" className="hidden md:flex">
              Live
            </Badge>
          </div>

          {/* Center: Stats (desktop only) */}
          <div className="hidden lg:flex items-center gap-8">
            {isLoading ? (
              <span className="text-slate-400 text-sm">Loading stats...</span>
            ) : error ? (
              <span className="text-rose-400 text-sm">Error loading stats</span>
            ) : stats ? (
              <>
                <StatItem label="Rates Indexed" value={stats.total_rates} />
                <StatItem label="Providers" value={stats.total_providers} />
                <StatItem label="Payers" value={stats.total_payers} />
                <StatItem label="Codes" value={stats.total_codes} />
              </>
            ) : (
              <span className="text-slate-400 text-sm">No stats available</span>
            )}
          </div>

          {/* Right: Actions */}
          <div className="flex items-center gap-2">
            <IconButton onClick={() => setIsDark(!isDark)}>
              {isDark ? (
                <Sun className="h-5 w-5 text-slate-400" />
              ) : (
                <Moon className="h-5 w-5 text-slate-400" />
              )}
            </IconButton>
          </div>
        </div>
      </div>
    </header>
  )
}

function StatItem({ label, value }: { label: string; value: number }) {
  // Format number compactly
  const formatCompact = (n: number) => {
    if (n >= 1_000_000_000) return `${(n / 1_000_000_000).toFixed(1)}B`
    if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`
    if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`
    return n.toString()
  }

  return (
    <motion.div
      className="text-center"
      initial={{ opacity: 0, y: -10 }}
      animate={{ opacity: 1, y: 0 }}
    >
      <div className="text-2xl font-bold font-mono text-white tracking-tight">
        {formatCompact(value)}
      </div>
      <div className="text-xs text-slate-400 mt-0.5">{label}</div>
    </motion.div>
  )
}

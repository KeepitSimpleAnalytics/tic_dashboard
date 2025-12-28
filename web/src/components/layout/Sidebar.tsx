import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  BarChart3,
  Network,
  Search,
  Target,
  Building2,
  ChevronLeft,
  Lightbulb,
  X,
  Database,
} from 'lucide-react'
import { cn } from '@/utils/cn'
import { IconButton } from '@/components/ui/Button'
import { GlassCard } from '@/components/ui/GlassCard'
import { Badge } from '@/components/ui/Badge'

export type PanelId = 'data-coverage' | 'price-benchmarking' | 'network-integrity' | 'procedure-explorer' | 'medicare-sensitivity' | 'scorecards'

interface SidebarProps {
  activePanel: PanelId
  onPanelChange: (panel: PanelId) => void
  isOpen: boolean
  onClose: () => void
  insights?: Array<{ id: string; type: 'warning' | 'danger' | 'info'; message: string }>
}

const panels = [
  {
    id: 'data-coverage' as PanelId,
    label: 'Data Coverage',
    icon: Database,
    description: 'Explore dataset depth & breadth',
  },
  {
    id: 'price-benchmarking' as PanelId,
    label: 'Price Benchmarking',
    icon: BarChart3,
    description: 'Compare negotiated rates vs Medicare',
  },
  {
    id: 'network-integrity' as PanelId,
    label: 'Network Integrity',
    icon: Network,
    description: 'Ghost providers & EIN coverage',
  },
  {
    id: 'procedure-explorer' as PanelId,
    label: 'Procedure Explorer',
    icon: Search,
    description: 'Search & analyze procedure costs',
  },
  {
    id: 'medicare-sensitivity' as PanelId,
    label: 'Medicare Sensitivity',
    icon: Target,
    description: 'Rate outlier detection',
  },
  {
    id: 'scorecards' as PanelId,
    label: 'Scorecards',
    icon: Building2,
    description: 'Organization metrics',
  },
]

export function Sidebar({ activePanel, onPanelChange, isOpen, onClose, insights = [] }: SidebarProps) {
  const [collapsed, setCollapsed] = useState(false)

  return (
    <>
      {/* Mobile overlay */}
      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 bg-black/50 z-40 lg:hidden"
            onClick={onClose}
          />
        )}
      </AnimatePresence>

      {/* Sidebar */}
      <motion.aside
        className={cn(
          'fixed lg:sticky top-0 lg:top-16 left-0 z-50 lg:z-30',
          'h-screen lg:h-[calc(100vh-4rem)]',
          'bg-slate-950/95 lg:bg-transparent backdrop-blur-xl lg:backdrop-blur-none',
          'border-r border-white/5',
          'flex flex-col',
          'transition-all duration-300',
          collapsed ? 'w-16' : 'w-64',
          isOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        )}
      >
        {/* Mobile close button */}
        <div className="flex items-center justify-between p-4 lg:hidden">
          <span className="text-sm font-medium text-slate-400">Navigation</span>
          <IconButton onClick={onClose}>
            <X className="h-5 w-5" />
          </IconButton>
        </div>

        {/* Collapse toggle (desktop) */}
        <div className="hidden lg:flex justify-end p-2">
          <IconButton onClick={() => setCollapsed(!collapsed)}>
            <ChevronLeft
              className={cn(
                'h-4 w-4 transition-transform',
                collapsed && 'rotate-180'
              )}
            />
          </IconButton>
        </div>

        {/* Navigation */}
        <nav className="flex-1 p-2 space-y-1 overflow-y-auto">
          {panels.map((panel) => {
            const isActive = activePanel === panel.id
            const Icon = panel.icon

            return (
              <motion.button
                key={panel.id}
                onClick={() => {
                  onPanelChange(panel.id)
                  onClose()
                }}
                className={cn(
                  'w-full flex items-center gap-3 px-3 py-2.5 rounded-lg',
                  'transition-all duration-200',
                  'group relative',
                  isActive
                    ? 'bg-primary-500/20 text-primary-400'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/50'
                )}
                whileHover={{ x: 2 }}
                whileTap={{ scale: 0.98 }}
              >
                {/* Active indicator */}
                {isActive && (
                  <motion.div
                    layoutId="activeIndicator"
                    className="absolute left-0 top-1/2 -translate-y-1/2 w-1 h-6 bg-primary-500 rounded-r-full"
                  />
                )}

                <Icon className={cn('h-5 w-5 flex-shrink-0', isActive && 'text-primary-400')} />

                {!collapsed && (
                  <div className="flex-1 text-left">
                    <div className="text-sm font-medium">{panel.label}</div>
                    <div className="text-xs text-slate-500 group-hover:text-slate-400 transition-colors">
                      {panel.description}
                    </div>
                  </div>
                )}
              </motion.button>
            )
          })}
        </nav>

        {/* Insights panel */}
        {!collapsed && insights.length > 0 && (
          <div className="p-3 border-t border-white/5">
            <GlassCard padding="sm" className="bg-amber-500/5 border-amber-500/20">
              <div className="flex items-center gap-2 mb-2">
                <Lightbulb className="h-4 w-4 text-amber-400" />
                <span className="text-xs font-medium text-amber-400">
                  {insights.length} Insight{insights.length > 1 ? 's' : ''}
                </span>
              </div>
              <div className="space-y-1">
                {insights.slice(0, 3).map((insight) => (
                  <div
                    key={insight.id}
                    className="text-xs text-slate-400 truncate"
                  >
                    <Badge variant={insight.type} size="sm" className="mr-1">
                      {insight.type === 'danger' ? '!' : insight.type === 'warning' ? '?' : 'i'}
                    </Badge>
                    {insight.message}
                  </div>
                ))}
              </div>
            </GlassCard>
          </div>
        )}
      </motion.aside>
    </>
  )
}

import { forwardRef, type ReactNode } from 'react'
import { motion } from 'framer-motion'
import { cn } from '@/utils/cn'

interface GlassCardProps {
  children: ReactNode
  glow?: boolean
  hover?: boolean
  padding?: 'none' | 'sm' | 'md' | 'lg'
  animate?: boolean
  className?: string
  onClick?: () => void
}

const paddingClasses = {
  none: '',
  sm: 'p-3',
  md: 'p-4',
  lg: 'p-6',
}

export const GlassCard = forwardRef<HTMLDivElement, GlassCardProps>(
  ({ children, glow = false, hover = true, padding = 'md', animate = true, className, onClick }, ref) => {
    if (animate) {
      return (
        <motion.div
          ref={ref}
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3 }}
          onClick={onClick}
          className={cn(
            'bg-white/[0.03] backdrop-blur-xl',
            'border border-white/[0.08] rounded-xl',
            'shadow-xl shadow-black/20',
            hover && 'transition-all duration-300 hover:border-white/[0.15] hover:shadow-2xl hover:shadow-primary-500/10',
            glow && 'shadow-glow',
            paddingClasses[padding],
            className
          )}
        >
          {children}
        </motion.div>
      )
    }

    return (
      <div
        ref={ref}
        onClick={onClick}
        className={cn(
          'bg-white/[0.03] backdrop-blur-xl',
          'border border-white/[0.08] rounded-xl',
          'shadow-xl shadow-black/20',
          hover && 'transition-all duration-300 hover:border-white/[0.15] hover:shadow-2xl hover:shadow-primary-500/10',
          glow && 'shadow-glow',
          paddingClasses[padding],
          className
        )}
      >
        {children}
      </div>
    )
  }
)

GlassCard.displayName = 'GlassCard'

// Stat card variant with gradient accent
interface StatCardProps {
  label: string
  value: ReactNode
  subValue?: string
  icon?: ReactNode
  trend?: {
    value: number
    label?: string
  }
  color?: 'primary' | 'accent' | 'success' | 'warning' | 'danger'
  padding?: 'sm' | 'md' | 'lg'
  className?: string
}

const colorClasses = {
  primary: 'from-primary-500/20 to-transparent',
  accent: 'from-accent-500/20 to-transparent',
  success: 'from-emerald-500/20 to-transparent',
  warning: 'from-amber-500/20 to-transparent',
  danger: 'from-rose-500/20 to-transparent',
}

const iconColorClasses = {
  primary: 'text-primary-400',
  accent: 'text-accent-400',
  success: 'text-emerald-400',
  warning: 'text-amber-400',
  danger: 'text-rose-400',
}

export function StatCard({
  label,
  value,
  subValue,
  icon,
  trend,
  color = 'primary',
  padding = 'lg',
  className,
}: StatCardProps) {
  return (
    <GlassCard
      padding={padding}
      className={cn('relative overflow-hidden', className)}
    >
      {/* Gradient glow */}
      <div
        className={cn(
          'absolute -top-24 -right-24 w-48 h-48',
          'bg-gradient-radial',
          colorClasses[color],
          'rounded-full blur-2xl opacity-60'
        )}
      />

      <div className="relative z-10">
        <div className="flex items-center justify-between mb-2">
          <span className="text-sm font-medium text-slate-400">{label}</span>
          {icon && (
            <span className={cn('opacity-80', iconColorClasses[color])}>
              {icon}
            </span>
          )}
        </div>

        <div className="flex items-baseline gap-2">
          <motion.span
            className="text-3xl font-bold text-white font-mono tracking-tight"
            initial={{ opacity: 0, scale: 0.8 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.4, delay: 0.1 }}
          >
            {value}
          </motion.span>
          {subValue && (
            <span className="text-sm text-slate-400">{subValue}</span>
          )}
        </div>

        {trend && (
          <div className="mt-2 flex items-center gap-1">
            <span
              className={cn(
                'text-sm font-medium',
                trend.value >= 0 ? 'text-emerald-400' : 'text-rose-400'
              )}
            >
              {trend.value >= 0 ? '↑' : '↓'} {Math.abs(trend.value)}%
            </span>
            {trend.label && (
              <span className="text-xs text-slate-500">{trend.label}</span>
            )}
          </div>
        )}
      </div>
    </GlassCard>
  )
}

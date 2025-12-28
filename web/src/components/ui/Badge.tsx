import { type ReactNode } from 'react'
import { cn } from '@/utils/cn'

type BadgeVariant = 'default' | 'success' | 'warning' | 'danger' | 'info' | 'ghost'

interface BadgeProps {
  children: ReactNode
  variant?: BadgeVariant
  size?: 'sm' | 'md' | 'lg'
  pulse?: boolean
  icon?: ReactNode
  className?: string
}

const variantClasses: Record<BadgeVariant, string> = {
  default: 'bg-slate-500/20 text-slate-300 ring-slate-500/30',
  success: 'bg-emerald-500/20 text-emerald-400 ring-emerald-500/30',
  warning: 'bg-amber-500/20 text-amber-400 ring-amber-500/30',
  danger: 'bg-rose-500/20 text-rose-400 ring-rose-500/30',
  info: 'bg-primary-500/20 text-primary-400 ring-primary-500/30',
  ghost: 'bg-slate-800/50 text-slate-400 ring-slate-700/50',
}

const sizeClasses = {
  sm: 'px-1.5 py-0.5 text-[10px]',
  md: 'px-2.5 py-0.5 text-xs',
  lg: 'px-3 py-1 text-sm',
}

export function Badge({
  children,
  variant = 'default',
  size = 'md',
  pulse = false,
  icon,
  className,
}: BadgeProps) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-full font-medium ring-1',
        variantClasses[variant],
        sizeClasses[size],
        pulse && 'relative',
        className
      )}
    >
      {pulse && (
        <span className="absolute -top-0.5 -right-0.5 flex h-2 w-2">
          <span className={cn(
            'absolute inline-flex h-full w-full rounded-full opacity-75 animate-ping',
            variant === 'success' && 'bg-emerald-400',
            variant === 'warning' && 'bg-amber-400',
            variant === 'danger' && 'bg-rose-400',
            variant === 'info' && 'bg-primary-400',
            variant === 'default' && 'bg-slate-400',
          )} />
          <span className={cn(
            'relative inline-flex h-2 w-2 rounded-full',
            variant === 'success' && 'bg-emerald-500',
            variant === 'warning' && 'bg-amber-500',
            variant === 'danger' && 'bg-rose-500',
            variant === 'info' && 'bg-primary-500',
            variant === 'default' && 'bg-slate-500',
          )} />
        </span>
      )}
      {icon && <span className="opacity-80">{icon}</span>}
      {children}
    </span>
  )
}

// Confidence badge with dots
interface ConfidenceBadgeProps {
  level: 'high' | 'medium' | 'low'
  showLabel?: boolean
  className?: string
}

export function ConfidenceBadge({ level, showLabel = true, className }: ConfidenceBadgeProps) {
  const config = {
    high: { dots: 3, color: 'bg-emerald-500', label: 'High' },
    medium: { dots: 2, color: 'bg-amber-500', label: 'Medium' },
    low: { dots: 1, color: 'bg-rose-500', label: 'Low' },
  }[level]

  return (
    <span className={cn('inline-flex items-center gap-1.5', className)}>
      <span className="flex gap-0.5">
        {[1, 2, 3].map((i) => (
          <span
            key={i}
            className={cn(
              'w-1.5 h-1.5 rounded-full',
              i <= config.dots ? config.color : 'bg-slate-700'
            )}
          />
        ))}
      </span>
      {showLabel && (
        <span className="text-xs text-slate-400">{config.label}</span>
      )}
    </span>
  )
}

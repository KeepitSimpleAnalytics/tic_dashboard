import { type ReactNode } from 'react'
import { cn } from '@/utils/cn'

type GradientVariant = 'primary' | 'accent' | 'success' | 'sunset' | 'ocean'

interface GradientTextProps {
  children: ReactNode
  variant?: GradientVariant
  animate?: boolean
  className?: string
  as?: 'span' | 'h1' | 'h2' | 'h3' | 'h4' | 'p'
}

const variantClasses: Record<GradientVariant, string> = {
  primary: 'from-indigo-400 via-purple-400 to-pink-400',
  accent: 'from-cyan-400 via-blue-400 to-indigo-400',
  success: 'from-emerald-400 via-teal-400 to-cyan-400',
  sunset: 'from-orange-400 via-rose-400 to-pink-400',
  ocean: 'from-blue-400 via-cyan-400 to-teal-400',
}

export function GradientText({
  children,
  variant = 'primary',
  animate = false,
  className,
  as: Component = 'span',
}: GradientTextProps) {
  return (
    <Component
      className={cn(
        'bg-gradient-to-r bg-clip-text text-transparent',
        variantClasses[variant],
        animate && 'animate-gradient bg-[length:200%_auto]',
        className
      )}
    >
      {children}
    </Component>
  )
}

// Title variant with larger, bolder styling
export function GradientTitle({
  children,
  variant = 'primary',
  className,
  ...props
}: Omit<GradientTextProps, 'as'>) {
  return (
    <GradientText
      as="h1"
      variant={variant}
      className={cn('text-4xl font-bold tracking-tight', className)}
      {...props}
    >
      {children}
    </GradientText>
  )
}

// Subtitle variant
export function GradientSubtitle({
  children,
  variant = 'accent',
  className,
  ...props
}: Omit<GradientTextProps, 'as'>) {
  return (
    <GradientText
      as="h2"
      variant={variant}
      className={cn('text-2xl font-semibold', className)}
      {...props}
    >
      {children}
    </GradientText>
  )
}

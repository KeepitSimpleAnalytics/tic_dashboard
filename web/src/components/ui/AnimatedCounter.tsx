import { useEffect, useRef, useState } from 'react'
import { motion, useSpring, useTransform, useInView } from 'framer-motion'
import { cn } from '@/utils/cn'

interface AnimatedCounterProps {
  value: number
  duration?: number
  decimals?: number
  prefix?: string
  suffix?: string
  className?: string
  format?: (value: number) => string
}

export function AnimatedCounter({
  value,
  duration = 2,
  decimals = 0,
  prefix = '',
  suffix = '',
  className,
  format,
}: AnimatedCounterProps) {
  const ref = useRef<HTMLSpanElement>(null)
  const isInView = useInView(ref, { once: true, margin: '-50px' })
  const [hasAnimated, setHasAnimated] = useState(false)

  const spring = useSpring(0, {
    duration: duration * 1000,
    bounce: 0,
  })

  const display = useTransform(spring, (latest) => {
    if (format) {
      return format(latest)
    }
    return latest.toFixed(decimals)
  })

  useEffect(() => {
    if (isInView && !hasAnimated) {
      spring.set(value)
      setHasAnimated(true)
    }
  }, [isInView, value, spring, hasAnimated])

  // Update when value changes after initial animation
  useEffect(() => {
    if (hasAnimated) {
      spring.set(value)
    }
  }, [value, spring, hasAnimated])

  return (
    <span ref={ref} className={cn('tabular-nums', className)}>
      {prefix}
      <motion.span>{display}</motion.span>
      {suffix}
    </span>
  )
}

// Compact number formatter (e.g., 1.2M, 456K)
export function CompactCounter({
  value,
  className,
  ...props
}: Omit<AnimatedCounterProps, 'format' | 'decimals'>) {
  const format = (n: number) => {
    if (n >= 1_000_000_000) {
      return `${(n / 1_000_000_000).toFixed(1)}B`
    }
    if (n >= 1_000_000) {
      return `${(n / 1_000_000).toFixed(1)}M`
    }
    if (n >= 1_000) {
      return `${(n / 1_000).toFixed(1)}K`
    }
    return n.toFixed(0)
  }

  return <AnimatedCounter value={value} format={format} className={className} {...props} />
}

// Currency formatter
export function CurrencyCounter({
  value,
  className,
  decimals = 0,
  ...props
}: AnimatedCounterProps) {
  const format = (n: number) => {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: 'USD',
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    }).format(n)
  }

  return <AnimatedCounter value={value} format={format} className={className} {...props} />
}

// Percentage formatter
export function PercentCounter({
  value,
  className,
  decimals = 1,
  ...props
}: AnimatedCounterProps) {
  return (
    <AnimatedCounter
      value={value}
      decimals={decimals}
      suffix="%"
      className={className}
      {...props}
    />
  )
}

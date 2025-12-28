/**
 * Chart and visualization color utilities
 */

// Premium color palette for charts
export const CHART_COLORS = {
  primary: '#6366f1',
  accent: '#22d3ee',
  success: '#10b981',
  warning: '#f59e0b',
  danger: '#f43f5e',
  purple: '#8b5cf6',
  pink: '#ec4899',
  orange: '#f97316',
} as const

// Gradient colors for area charts
export const GRADIENTS = {
  primary: ['#6366f1', '#8b5cf6'],
  accent: ['#06b6d4', '#22d3ee'],
  success: ['#059669', '#10b981'],
  warning: ['#d97706', '#f59e0b'],
  danger: ['#dc2626', '#f43f5e'],
} as const

// Color scale for heatmaps and choropleth
export const COLOR_SCALES = {
  // Green to red (good to bad)
  diverging: [
    '#10b981', // Green
    '#34d399',
    '#6ee7b7',
    '#fde047', // Yellow
    '#fbbf24',
    '#f59e0b',
    '#f43f5e', // Red
  ],
  // Sequential blue
  sequential: [
    '#e0e7ff',
    '#c7d2fe',
    '#a5b4fc',
    '#818cf8',
    '#6366f1',
    '#4f46e5',
    '#4338ca',
  ],
  // Categorical (distinct colors)
  categorical: [
    '#6366f1',
    '#22d3ee',
    '#10b981',
    '#f59e0b',
    '#ec4899',
    '#8b5cf6',
    '#f97316',
    '#14b8a6',
  ],
}

/**
 * Get color based on percentage (0-100 scale, higher = worse)
 */
export function getPercentColor(percent: number): string {
  if (percent <= 20) return '#10b981' // Green
  if (percent <= 40) return '#6ee7b7' // Light green
  if (percent <= 60) return '#fde047' // Yellow
  if (percent <= 80) return '#f59e0b' // Orange
  return '#f43f5e' // Red
}

/**
 * Get color based on Medicare percentage (100 = Medicare rate)
 */
export function getMedicareColor(pctMedicare: number): string {
  if (pctMedicare <= 100) return '#10b981' // At or below Medicare
  if (pctMedicare <= 150) return '#fde047' // 1-1.5x Medicare
  if (pctMedicare <= 200) return '#f59e0b' // 1.5-2x Medicare
  if (pctMedicare <= 300) return '#f97316' // 2-3x Medicare
  return '#f43f5e' // 3x+ Medicare
}

/**
 * Generate a color with opacity
 */
export function withOpacity(color: string, opacity: number): string {
  // Handle hex colors
  if (color.startsWith('#')) {
    const r = parseInt(color.slice(1, 3), 16)
    const g = parseInt(color.slice(3, 5), 16)
    const b = parseInt(color.slice(5, 7), 16)
    return `rgba(${r}, ${g}, ${b}, ${opacity})`
  }
  return color
}

/**
 * Get contrasting text color (black or white) for a background
 */
export function getContrastColor(hexColor: string): string {
  const r = parseInt(hexColor.slice(1, 3), 16)
  const g = parseInt(hexColor.slice(3, 5), 16)
  const b = parseInt(hexColor.slice(5, 7), 16)
  const luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255
  return luminance > 0.5 ? '#000000' : '#ffffff'
}

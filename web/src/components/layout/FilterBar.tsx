import { useQuery } from '@tanstack/react-query'
import { X, Filter, RotateCcw } from 'lucide-react'
import { motion, AnimatePresence } from 'framer-motion'
import { api } from '@/api/client'
import { useFilterStore } from '@/stores/filterStore'
import { GlassCard } from '@/components/ui/GlassCard'
import { IconButton } from '@/components/ui/Button'
import { Badge } from '@/components/ui/Badge'
import { cn } from '@/utils/cn'

export function FilterBar() {
  const {
    selectedCities,
    selectedCodes,
    selectedPayers,
    setCities,
    setCodes,
    resetFilters,
    hasActiveFilters,
  } = useFilterStore()

  // Fetch filter options
  const { data: filters } = useQuery({
    queryKey: ['filters'],
    queryFn: api.getFilters,
    staleTime: 1000 * 60 * 10, // 10 minutes
  })

  const toggleCity = (city: string) => {
    if (selectedCities.includes(city)) {
      setCities(selectedCities.filter((c) => c !== city))
    } else {
      setCities([...selectedCities, city])
    }
  }

  const toggleCode = (code: string) => {
    if (selectedCodes.includes(code)) {
      setCodes(selectedCodes.filter((c) => c !== code))
    } else {
      setCodes([...selectedCodes, code])
    }
  }

  return (
    <GlassCard
      padding="sm"
      className="mx-4 lg:mx-6 mb-4"
      animate={false}
    >
      <div className="flex flex-wrap items-center gap-3">
        {/* Filter icon */}
        <div className="flex items-center gap-2 text-slate-400">
          <Filter className="h-4 w-4" />
          <span className="text-sm font-medium hidden sm:inline">Filters</span>
        </div>

        <div className="h-6 w-px bg-slate-700" />

        {/* City chips */}
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs text-slate-500">Cities:</span>
          {filters?.cities.slice(0, 8).map((city) => (
            <FilterChip
              key={city}
              label={city}
              selected={selectedCities.includes(city)}
              onClick={() => toggleCity(city)}
            />
          ))}
        </div>

        <div className="h-6 w-px bg-slate-700 hidden md:block" />

        {/* Code chips */}
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs text-slate-500 hidden md:inline">Codes:</span>
          {filters?.tracer_codes.slice(0, 5).map((tracer) => (
            <FilterChip
              key={tracer.code}
              label={tracer.code}
              tooltip={tracer.description}
              selected={selectedCodes.includes(tracer.code)}
              onClick={() => toggleCode(tracer.code)}
            />
          ))}
        </div>

        {/* Spacer */}
        <div className="flex-1" />

        {/* Active filter count & reset */}
        <AnimatePresence>
          {hasActiveFilters() && (
            <motion.div
              initial={{ opacity: 0, scale: 0.8 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.8 }}
              className="flex items-center gap-2"
            >
              <Badge variant="info">
                {selectedCities.length + selectedCodes.length + selectedPayers.length} active
              </Badge>
              <IconButton onClick={resetFilters} className="text-slate-400 hover:text-slate-200">
                <RotateCcw className="h-4 w-4" />
              </IconButton>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </GlassCard>
  )
}

interface FilterChipProps {
  label: string
  selected: boolean
  onClick: () => void
  tooltip?: string
}

function FilterChip({ label, selected, onClick, tooltip }: FilterChipProps) {
  return (
    <motion.button
      onClick={onClick}
      className={cn(
        'px-2.5 py-1 rounded-full text-xs font-medium',
        'transition-all duration-200',
        'border',
        selected
          ? 'bg-primary-500/20 text-primary-400 border-primary-500/50'
          : 'bg-slate-800/50 text-slate-400 border-slate-700 hover:border-slate-600 hover:text-slate-300'
      )}
      whileHover={{ scale: 1.02 }}
      whileTap={{ scale: 0.98 }}
      title={tooltip}
    >
      {label}
      {selected && (
        <X className="inline-block ml-1 h-3 w-3" />
      )}
    </motion.button>
  )
}

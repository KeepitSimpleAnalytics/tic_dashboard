import { create } from 'zustand'
import { persist } from 'zustand/middleware'

export interface FilterState {
  // Selected filters
  selectedCities: string[]
  selectedCodes: string[]
  selectedPayers: string[]
  selectedYear: number | null
  selectedBillingClass: string | null

  // Date range
  dateRange: {
    start: Date | null
    end: Date | null
  }

  // Actions
  setCities: (cities: string[]) => void
  setCodes: (codes: string[]) => void
  setPayers: (payers: string[]) => void
  setYear: (year: number | null) => void
  setBillingClass: (billingClass: string | null) => void
  setDateRange: (start: Date | null, end: Date | null) => void
  resetFilters: () => void

  // Helpers
  hasActiveFilters: () => boolean
}

const initialState = {
  selectedCities: ['RALEIGH'],
  selectedCodes: [],
  selectedPayers: [],
  selectedYear: null,
  selectedBillingClass: null,
  dateRange: {
    start: null,
    end: null,
  },
}

export const useFilterStore = create<FilterState>()(
  persist(
    (set, get) => ({
      ...initialState,

      setCities: (cities) => set({ selectedCities: cities }),
      setCodes: (codes) => set({ selectedCodes: codes }),
      setPayers: (payers) => set({ selectedPayers: payers }),
      setYear: (year) => set({ selectedYear: year }),
      setBillingClass: (billingClass) => set({ selectedBillingClass: billingClass }),
      setDateRange: (start, end) => set({ dateRange: { start, end } }),

      resetFilters: () => set(initialState),

      hasActiveFilters: () => {
        const state = get()
        return (
          state.selectedCities.length > 0 ||
          state.selectedCodes.length > 0 ||
          state.selectedPayers.length > 0 ||
          state.selectedYear !== null ||
          state.selectedBillingClass !== null
        )
      },
    }),
    {
      name: 'tic-filters',
      partialize: (state) => ({
        selectedCities: state.selectedCities,
        selectedCodes: state.selectedCodes,
      }),
    }
  )
)

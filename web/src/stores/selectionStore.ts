import { create } from 'zustand'

export interface SelectionState {
  // Selected items for cross-filtering
  selectedProviders: Set<string>
  selectedOrgs: Set<string>
  hoveredProvider: string | null
  hoveredOrg: string | null

  // Brush selection ranges
  rateRange: [number, number] | null
  medicareRange: [number, number] | null

  // Active panel for highlighting
  activePanel: string | null

  // Actions
  selectProvider: (npi: string) => void
  deselectProvider: (npi: string) => void
  toggleProvider: (npi: string) => void
  clearProviders: () => void

  selectOrg: (orgId: string) => void
  deselectOrg: (orgId: string) => void
  toggleOrg: (orgId: string) => void
  clearOrgs: () => void

  setHoveredProvider: (npi: string | null) => void
  setHoveredOrg: (orgId: string | null) => void

  setRateRange: (range: [number, number] | null) => void
  setMedicareRange: (range: [number, number] | null) => void

  setActivePanel: (panel: string | null) => void

  clearAll: () => void
}

export const useSelectionStore = create<SelectionState>((set) => ({
  selectedProviders: new Set(),
  selectedOrgs: new Set(),
  hoveredProvider: null,
  hoveredOrg: null,
  rateRange: null,
  medicareRange: null,
  activePanel: null,

  selectProvider: (npi) =>
    set((state) => ({
      selectedProviders: new Set([...state.selectedProviders, npi]),
    })),

  deselectProvider: (npi) =>
    set((state) => {
      const newSet = new Set(state.selectedProviders)
      newSet.delete(npi)
      return { selectedProviders: newSet }
    }),

  toggleProvider: (npi) =>
    set((state) => {
      const newSet = new Set(state.selectedProviders)
      if (newSet.has(npi)) {
        newSet.delete(npi)
      } else {
        newSet.add(npi)
      }
      return { selectedProviders: newSet }
    }),

  clearProviders: () => set({ selectedProviders: new Set() }),

  selectOrg: (orgId) =>
    set((state) => ({
      selectedOrgs: new Set([...state.selectedOrgs, orgId]),
    })),

  deselectOrg: (orgId) =>
    set((state) => {
      const newSet = new Set(state.selectedOrgs)
      newSet.delete(orgId)
      return { selectedOrgs: newSet }
    }),

  toggleOrg: (orgId) =>
    set((state) => {
      const newSet = new Set(state.selectedOrgs)
      if (newSet.has(orgId)) {
        newSet.delete(orgId)
      } else {
        newSet.add(orgId)
      }
      return { selectedOrgs: newSet }
    }),

  clearOrgs: () => set({ selectedOrgs: new Set() }),

  setHoveredProvider: (npi) => set({ hoveredProvider: npi }),
  setHoveredOrg: (orgId) => set({ hoveredOrg: orgId }),

  setRateRange: (range) => set({ rateRange: range }),
  setMedicareRange: (range) => set({ medicareRange: range }),

  setActivePanel: (panel) => set({ activePanel: panel }),

  clearAll: () =>
    set({
      selectedProviders: new Set(),
      selectedOrgs: new Set(),
      hoveredProvider: null,
      hoveredOrg: null,
      rateRange: null,
      medicareRange: null,
      activePanel: null,
    }),
}))

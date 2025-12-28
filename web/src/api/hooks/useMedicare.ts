import { useQuery } from '@tanstack/react-query'
import { api } from '@/api/client'
import { useFilterStore } from '@/stores/filterStore'

export function useMedicareSensitivity() {
  const { selectedCities, selectedCodes, selectedPayers } = useFilterStore()

  return useQuery({
    queryKey: ['medicare-sensitivity', selectedCities, selectedCodes, selectedPayers],
    queryFn: () =>
      api.getMedicareSensitivity({
        codes: selectedCodes.length > 0 ? selectedCodes.join(',') : undefined,
        cities: selectedCities.length > 0 ? selectedCities.join(',') : undefined,
        payers: selectedPayers.length > 0 ? selectedPayers.join(',') : undefined,
        limit: 1000,
      }),
    staleTime: 1000 * 60 * 5, // 5 minutes
  })
}

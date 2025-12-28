import { useQuery } from '@tanstack/react-query'
import { api } from '@/api/client'
import { useFilterStore } from '@/stores/filterStore'

export function useNetworkIntegrity() {
  const { selectedCities } = useFilterStore()

  return useQuery({
    queryKey: ['network-integrity', selectedCities],
    queryFn: () =>
      api.getNetworkIntegrity({
        cities: selectedCities.length > 0 ? selectedCities.join(',') : undefined,
      }),
    staleTime: 1000 * 60 * 5, // 5 minutes
  })
}

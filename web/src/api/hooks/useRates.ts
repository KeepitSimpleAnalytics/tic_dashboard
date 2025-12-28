import { useQuery } from '@tanstack/react-query'
import { api } from '@/api/client'
import { useFilterStore } from '@/stores/filterStore'

export function useRates() {
  const { selectedCities, selectedCodes, selectedPayers, selectedBillingClass } = useFilterStore()

  return useQuery({
    queryKey: ['rates', selectedCities, selectedCodes, selectedPayers, selectedBillingClass],
    queryFn: () =>
      api.getRates({
        codes: selectedCodes.length > 0 ? selectedCodes.join(',') : '99213,73721', // Default codes
        cities: selectedCities.length > 0 ? selectedCities.join(',') : undefined,
        payers: selectedPayers.length > 0 ? selectedPayers.join(',') : undefined,
        billing_class: selectedBillingClass || undefined,
        limit: 500,
      }),
    enabled: true,
    staleTime: 1000 * 60 * 2, // 2 minutes
  })
}

import { useQuery } from '@tanstack/react-query'
import { api } from '@/api/client'
import { useFilterStore } from '@/stores/filterStore'

export function useOrgList(page = 1, pageSize = 50) {
  const { selectedCities } = useFilterStore()

  return useQuery({
    queryKey: ['orgs', selectedCities, page, pageSize],
    queryFn: () =>
      api.getOrgs({
        cities: selectedCities.length > 0 ? selectedCities.join(',') : undefined,
        page,
        page_size: pageSize,
      }),
    staleTime: 1000 * 60 * 5, // 5 minutes
  })
}

export function useOrgScorecard(orgId: string | null) {
  return useQuery({
    queryKey: ['org', orgId],
    queryFn: () => (orgId ? api.getOrg(orgId) : Promise.reject('No org ID')),
    enabled: !!orgId,
    staleTime: 1000 * 60 * 5, // 5 minutes
  })
}

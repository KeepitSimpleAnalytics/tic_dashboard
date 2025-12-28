import { useQuery } from '@tanstack/react-query'
import { api } from '@/api/client'

export function useCoverage() {
  return useQuery({
    queryKey: ['data-coverage'],
    queryFn: () => api.getDataCoverage(),
    staleTime: 1000 * 60 * 10, // 10 minutes - this data doesn't change often
  })
}

export function useCodesByType(codeType: string | null, limit: number = 10) {
  return useQuery({
    queryKey: ['codes-by-type', codeType, limit],
    queryFn: () => api.getCodesByType(codeType!, limit),
    enabled: !!codeType,
    staleTime: 1000 * 60 * 5, // 5 minutes
  })
}

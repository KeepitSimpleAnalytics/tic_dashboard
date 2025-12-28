import { useQuery } from '@tanstack/react-query'
import { api } from '@/api/client'

export function useFilters() {
  return useQuery({
    queryKey: ['filters'],
    queryFn: api.getFilters,
    staleTime: 1000 * 60 * 10, // 10 minutes
  })
}

export function useStats() {
  return useQuery({
    queryKey: ['stats'],
    queryFn: api.getStats,
    refetchInterval: 60000, // Refresh every minute
  })
}

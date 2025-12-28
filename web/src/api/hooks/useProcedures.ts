import { useQuery } from '@tanstack/react-query'
import { api } from '@/api/client'

export function useProcedureSearch(query: string, codeType?: string) {
  return useQuery({
    queryKey: ['procedure-search', query, codeType],
    queryFn: () => api.searchProcedures({ q: query, code_type: codeType, limit: 20 }),
    enabled: query.length >= 2,
    staleTime: 1000 * 60 * 5, // 5 minutes
  })
}

export function useProcedureDetail(code: string | null) {
  return useQuery({
    queryKey: ['procedure-detail', code],
    queryFn: () => api.getProcedureDetail(code!),
    enabled: !!code,
    staleTime: 1000 * 60 * 5, // 5 minutes
  })
}

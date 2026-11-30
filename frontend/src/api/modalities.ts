import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiClient } from './client'
import { queryKeys } from './queryKeys'
import type { Modality } from './types'
import type { ServedWorkoutIcons } from '@/components/icons/workoutIcons'

export function useModalities() {
  return useQuery({
    queryKey: queryKeys.modalities.all,
    queryFn: () => apiClient.get<Modality[]>('/modalities') as unknown as Promise<Modality[]>,
    staleTime: Infinity,
  })
}

/** The session workout icons as paths: what a build made before an icon
 *  existed still draws it from (components/icons/workoutIcons.ts). */
export function useWorkoutIcons() {
  return useQuery({
    queryKey: ['workout-icons'],
    queryFn: () => apiClient.get<ServedWorkoutIcons>('/icons') as unknown as Promise<ServedWorkoutIcons>,
    staleTime: Infinity,
  })
}

export function useCreateModality() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (modality: Partial<Modality>) =>
      apiClient.post('/modalities', modality) as unknown as Promise<Modality>,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: queryKeys.modalities.all })
    },
  })
}

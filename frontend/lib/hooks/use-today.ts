import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useSession } from 'next-auth/react';
import { api } from '@/lib/api';
import { invalidateEveryItemWearCache, invalidateOutfitCaches } from '@/lib/hooks/cache-invalidation';
import { queryKeys } from '@/lib/hooks/query-keys';
import { applySessionToken, useSetTokenIfAvailable } from '@/lib/hooks/use-session-token';
import { useWeather } from '@/lib/hooks/use-weather';
import type { Outfit } from '@/lib/types';

export interface TodayData {
  date: string;
  worn: Outfit | null;
  looks: Outfit[];
}

export function useToday() {
  const { status } = useSession();
  useSetTokenIfAvailable();
  const weather = useWeather();
  // Rounded so that a small change in temperature does not reorder the looks.
  const feelsLike = weather.data ? Math.round(weather.data.feels_like) : null;

  const today = useQuery({
    queryKey: queryKeys.today.looks(feelsLike),
    queryFn: () =>
      api.get<TodayData>('/today', {
        params: feelsLike === null ? undefined : { feels_like: String(feelsLike) },
      }),
    // The order depends on the weather, so wait for it to load or fail.
    enabled: status !== 'loading' && !weather.isPending,
  });
  return { ...today, weather: weather.data, weatherFailed: weather.isError };
}

export function useWearTodaysLook() {
  const queryClient = useQueryClient();
  const { data: session } = useSession();

  return useMutation({
    mutationFn: (outfitId: string) => {
      applySessionToken(session);
      return api.post<Outfit>(`/today/${outfitId}/wear`);
    },
    onSuccess: (outfit) => {
      invalidateEveryItemWearCache(queryClient);
      invalidateOutfitCaches(queryClient, outfit.id);
      return queryClient.refetchQueries({ queryKey: queryKeys.today.all, type: 'active' });
    },
  });
}

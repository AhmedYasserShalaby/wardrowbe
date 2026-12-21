'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useSession } from 'next-auth/react';
import { api } from '@/lib/api';
import { applySessionToken, useSetTokenIfAvailable } from '@/lib/hooks/use-session-token';
import { queryKeys } from '@/lib/hooks/query-keys';

export interface PairedItem {
  id: string;
  name: string | null;
  type: string;
  thumbnail_url: string | null;
}

export interface ShoppingItem {
  id: string;
  gap: string;
  rank: number;
  name: string;
  brand: string | null;
  type: string;
  size: string | null;
  composition: string | null;
  price: number;
  url: string;
  notes: string | null;
  checked_on: string;
  pairs_with: PairedItem[];
}

export interface ShoppingList {
  budget: number | null;
  spent: number;
  currency: string;
  items: ShoppingItem[];
}

export interface ShoppingGap {
  gap: string;
  winner: ShoppingItem;
  alternatives: ShoppingItem[];
}

// The API returns options ordered by gap, then rank, so the first of each gap is its winner.
export function groupByGap(items: ShoppingItem[]): ShoppingGap[] {
  const gaps = new Map<string, ShoppingGap>();
  for (const item of items) {
    const group = gaps.get(item.gap);
    if (group) group.alternatives.push(item);
    else gaps.set(item.gap, { gap: item.gap, winner: item, alternatives: [] });
  }
  return Array.from(gaps.values());
}

export function useShoppingList() {
  const { status } = useSession();
  useSetTokenIfAvailable();

  return useQuery({
    queryKey: queryKeys.shopping,
    queryFn: () => api.get<ShoppingList>('/shopping'),
    enabled: status !== 'loading',
  });
}

export function useBuyShoppingItem() {
  const queryClient = useQueryClient();
  const { data: session } = useSession();

  return useMutation({
    mutationFn: ({ id, ...body }: { id: string; price: number; size?: string }) => {
      applySessionToken(session);
      return api.post<{ item_id: string }>(`/shopping/${id}/buy`, body);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.shopping });
      queryClient.invalidateQueries({ queryKey: queryKeys.items.all });
      queryClient.invalidateQueries({ queryKey: queryKeys.itemTypes });
      queryClient.invalidateQueries({ queryKey: queryKeys.colorDistribution });
      queryClient.invalidateQueries({ queryKey: queryKeys.analytics.all });
    },
  });
}

'use client';

import { useState } from 'react';
import Link from 'next/link';
import { AlertTriangle, ChevronDown, ExternalLink, ShoppingBag } from 'lucide-react';
import { useFormatter, useLocale, useTranslations } from 'next-intl';
import { BuyDialog } from '@/components/buy-dialog';
import { Button } from '@/components/ui/button';
import { Progress } from '@/components/ui/progress';
import { Skeleton } from '@/components/ui/skeleton';
import {
  groupByGap,
  useShoppingList,
  type ShoppingGap,
  type ShoppingItem,
  type ShoppingList,
} from '@/lib/hooks/use-shopping';
import { useTypeLabel } from '@/lib/hooks/use-translated-constants';
import { cn, formatDate, parseDateString } from '@/lib/utils';

function useMoney(currency: string) {
  const format = useFormatter();
  return (value: number) => format.number(value, { style: 'currency', currency });
}

function BudgetSummary({ list, planned }: { list: ShoppingList; planned: number }) {
  const t = useTranslations('shop');
  const money = useMoney(list.currency);
  if (list.budget === null) return null;

  const left = list.budget - list.spent;
  const overBudget = planned > left;
  return (
    <section className="rounded-lg border bg-card p-5" aria-label={t('budget.title')}>
      <p className="text-3xl font-semibold tracking-tight tabular-nums">
        {t('budget.left', { amount: money(left) })}
      </p>
      <Progress
        className="mt-4 h-1.5"
        value={list.budget > 0 ? Math.min(100, (list.spent / list.budget) * 100) : 100}
        aria-label={t('budget.title')}
      />
      <p className="mt-3 text-sm text-muted-foreground tabular-nums">
        {t('budget.spent', { spent: money(list.spent), budget: money(list.budget) })}
      </p>
      <p
        className={cn(
          'flex items-center gap-1.5 text-sm tabular-nums',
          overBudget ? 'font-medium' : 'text-muted-foreground'
        )}
      >
        {overBudget && <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />}
        {overBudget
          ? t('budget.over', { planned: money(planned), amount: money(planned - left) })
          : t('budget.planned', { planned: money(planned) })}
      </p>
    </section>
  );
}

function PairsWith({ item }: { item: ShoppingItem }) {
  const t = useTranslations('shop');
  const typeLabel = useTypeLabel();
  if (item.pairs_with.length === 0) return null;

  return (
    <div className="mt-4">
      <p className="mb-2 text-xs text-muted-foreground">{t('pairsWith')}</p>
      <ul className="flex flex-wrap gap-2">
        {item.pairs_with.map((owned) => {
          const name = owned.name ?? typeLabel(owned.type);
          return (
            <li key={owned.id}>
              <Link
                href={`/dashboard/wardrobe?item=${owned.id}`}
                className="flex min-h-11 items-center gap-2 rounded-md border bg-background pr-3 text-sm transition-colors hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                {owned.thumbnail_url ? (
                  <img
                    src={owned.thumbnail_url}
                    alt=""
                    width={44}
                    height={44}
                    loading="lazy"
                    className="h-11 w-11 rounded-l-md object-cover"
                  />
                ) : (
                  <span className="w-1" />
                )}
                {name}
              </Link>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

interface OptionProps {
  item: ShoppingItem;
  currency: string;
  winner?: boolean;
  onBuy: (item: ShoppingItem) => void;
}

function Option({ item, currency, winner = false, onBuy }: OptionProps) {
  const t = useTranslations('shop');
  const locale = useLocale();
  const money = useMoney(currency);
  const facts = [item.brand, item.size && t('size', { size: item.size }), item.composition];

  return (
    <div className="grid gap-4 sm:grid-cols-[1fr_auto] sm:gap-8">
      <div className="min-w-0">
        <h3 className={cn('font-semibold text-balance', winner ? 'text-lg' : 'text-base')}>
          {item.name}
        </h3>
        <p className="mt-1 text-sm text-muted-foreground">{facts.filter(Boolean).join(' · ')}</p>
        {item.notes && <p className="mt-3 max-w-prose text-sm text-pretty">{item.notes}</p>}
        <PairsWith item={item} />
      </div>
      <div className="flex flex-col gap-3 sm:w-44 sm:items-end sm:text-right">
        <div>
          <p className={cn('font-semibold tabular-nums', winner ? 'text-2xl' : 'text-lg')}>
            {money(item.price)}
          </p>
          <p className="text-xs text-muted-foreground tabular-nums">
            {t('checkedOn', {
              date: formatDate(parseDateString(item.checked_on), locale, {
                month: 'short',
                day: 'numeric',
              }),
            })}
          </p>
        </div>
        <div className="flex gap-2 sm:w-full sm:flex-col">
          <Button asChild variant={winner ? 'default' : 'outline'} className="h-11 flex-1 sm:w-full sm:flex-none">
            <a href={item.url} target="_blank" rel="noopener noreferrer">
              {t('openShop')}
              <ExternalLink className="ml-2 h-4 w-4" aria-hidden="true" />
            </a>
          </Button>
          <Button
            variant="outline"
            className="h-11 flex-1 sm:w-full sm:flex-none"
            aria-label={t('markBought', { name: item.name })}
            onClick={() => onBuy(item)}
          >
            {t('bought')}
          </Button>
        </div>
      </div>
    </div>
  );
}

function Gap({ group, currency, onBuy }: { group: ShoppingGap } & Omit<OptionProps, 'item' | 'winner'>) {
  const t = useTranslations('shop');
  return (
    <section className="rounded-lg border bg-card p-5">
      <h2 className="mb-3 text-sm font-medium text-muted-foreground">{group.gap}</h2>
      <Option item={group.winner} currency={currency} winner onBuy={onBuy} />
      {group.alternatives.length > 0 && (
        <details className="group mt-5 border-t pt-2">
          <summary className="flex min-h-11 cursor-pointer list-none items-center gap-2 rounded-md text-sm font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
            <ChevronDown
              className="h-4 w-4 transition-transform group-open:rotate-180 motion-reduce:transition-none"
              aria-hidden="true"
            />
            {t('alternatives', { count: group.alternatives.length })}
          </summary>
          <div className="divide-y">
            {group.alternatives.map((item) => (
              <div key={item.id} className="py-5 last:pb-0">
                <Option item={item} currency={currency} onBuy={onBuy} />
              </div>
            ))}
          </div>
        </details>
      )}
    </section>
  );
}

export default function ShopPage() {
  const t = useTranslations('shop');
  const tc = useTranslations('common');
  const { data, isPending, isError, refetch } = useShoppingList();
  const [buying, setBuying] = useState<ShoppingItem | null>(null);

  const gaps = data ? groupByGap(data.items) : [];
  const planned = gaps.reduce((sum, { winner }) => sum + winner.price, 0);

  return (
    <div className="max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{t('title')}</h1>
        <p className="text-muted-foreground">{t('subtitle')}</p>
      </div>

      {isError ? (
        <div role="alert" className="rounded-lg border p-8 text-center">
          <p className="mb-4">{t('loadError')}</p>
          <Button variant="outline" className="h-11" onClick={() => refetch()}>
            {tc('retry')}
          </Button>
        </div>
      ) : isPending ? (
        <div className="space-y-4" aria-busy="true">
          {[1, 2, 3].map((row) => (
            <Skeleton key={row} className="h-40 w-full rounded-lg" />
          ))}
        </div>
      ) : (
        <>
          <BudgetSummary list={data} planned={planned} />
          {gaps.length === 0 ? (
            <div className="flex flex-col items-center px-4 py-16 text-center">
              <ShoppingBag className="mb-4 h-10 w-10 text-muted-foreground" aria-hidden="true" />
              <h2 className="mb-2 text-lg font-semibold">{t('empty.title')}</h2>
              <p className="mb-6 max-w-sm text-muted-foreground">{t('empty.description')}</p>
              <Button asChild variant="outline" className="h-11">
                <Link href="/dashboard/wardrobe">{t('empty.action')}</Link>
              </Button>
            </div>
          ) : (
            gaps.map((group) => (
              <Gap key={group.gap} group={group} currency={data.currency} onBuy={setBuying} />
            ))
          )}
        </>
      )}

      {buying && data && (
        <BuyDialog item={buying} currency={data.currency} onClose={() => setBuying(null)} />
      )}
    </div>
  );
}

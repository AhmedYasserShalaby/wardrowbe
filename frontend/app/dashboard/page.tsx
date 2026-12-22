'use client';

import { useState } from 'react';
import Link from 'next/link';
import { Check, CloudRain, Loader2, MapPin, RefreshCw, Shirt } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { toast } from 'sonner';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { colorSwatch } from '@/lib/colors';
import { useSubmitFeedback, type Outfit, type OutfitItem } from '@/lib/hooks/use-outfits';
import { usePreferences } from '@/lib/hooks/use-preferences';
import { useToday, useWearTodaysLook } from '@/lib/hooks/use-today';
import {
  useOccasionLabel,
  useTypeLabel,
  useWeatherConditionLabel,
} from '@/lib/hooks/use-translated-constants';
import { displayValue, tempSymbol, type TempUnit } from '@/lib/temperature';
import type { CurrentWeather } from '@/lib/types';
import { cn, formatDate, parseDateString } from '@/lib/utils';

const RAIN_WORTH_SHOWING = 30;
const FOCUS = 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring';

function WeatherLine({ weather, failed }: { weather?: CurrentWeather; failed: boolean }) {
  const t = useTranslations('today');
  const { data: prefs } = usePreferences();
  const conditionLabel = useWeatherConditionLabel();
  const unit: TempUnit = prefs?.temperature_unit === 'fahrenheit' ? 'fahrenheit' : 'celsius';
  const temp = (value: number) => `${displayValue(value, unit)}${tempSymbol(unit)}`;

  if (failed) {
    return (
      <Link
        href="/dashboard/settings"
        className={cn('inline-flex min-h-11 items-center gap-1.5 rounded text-sm underline underline-offset-4', FOCUS)}
      >
        <MapPin className="h-4 w-4" aria-hidden="true" />
        {t('setLocation')}
      </Link>
    );
  }
  if (!weather) return null;

  return (
    <p className="flex flex-wrap items-center gap-x-3 text-sm text-muted-foreground tabular-nums">
      <span>
        {t('weather', { temp: temp(weather.temperature), condition: conditionLabel(weather.condition) })}
      </span>
      {Math.round(weather.feels_like) !== Math.round(weather.temperature) && (
        <span>{t('feels', { temp: temp(weather.feels_like) })}</span>
      )}
      {weather.precipitation_chance >= RAIN_WORTH_SHOWING && (
        <span className="inline-flex items-center gap-1 font-medium text-foreground">
          <CloudRain className="h-4 w-4" aria-hidden="true" />
          {t('rain', { percent: weather.precipitation_chance })}
        </span>
      )}
    </p>
  );
}

function Piece({ item, className }: { item: OutfitItem; className?: string }) {
  const typeLabel = useTypeLabel();
  const name = item.name ?? typeLabel(item.type);
  const photo = item.image_url ?? item.thumbnail_url;

  return (
    <li className={cn('min-h-0 min-w-0', className)}>
      <Link
        href={`/dashboard/wardrobe?item=${item.id}`}
        className={cn('group flex h-full flex-col gap-1.5 rounded-lg', FOCUS)}
      >
        <span className="relative min-h-0 flex-1 overflow-hidden rounded-lg bg-muted">
          {photo ? (
            <img
              src={photo}
              alt=""
              className="absolute inset-0 h-full w-full object-cover transition-transform duration-500 motion-safe:group-hover:scale-[1.02]"
            />
          ) : (
            <span
              className="absolute inset-0 flex items-end p-3"
              style={item.primary_color ? { background: colorSwatch(item.primary_color) } : undefined}
            >
              <span className="rounded bg-background p-1.5 text-foreground">
                <Shirt className="h-4 w-4" aria-hidden="true" />
              </span>
            </span>
          )}
        </span>
        <span className="truncate text-xs text-muted-foreground">{name}</span>
      </Link>
    </li>
  );
}

function Board({ look }: { look: Outfit }) {
  const t = useTranslations('today');
  const count = look.items.length;

  return (
    <ul
      key={look.id}
      aria-label={t('pieces')}
      className="grid h-[46dvh] min-h-72 auto-rows-fr grid-cols-2 gap-2 duration-300 motion-safe:animate-in motion-safe:fade-in motion-safe:slide-in-from-right-4 sm:h-[56dvh] sm:gap-3 lg:h-[calc(100dvh-17rem)]"
    >
      {look.items.map((item, index) => (
        <Piece
          key={item.id}
          item={item}
          // An odd number of pieces leaves a gap, so the first one fills it.
          className={cn(
            index === 0 && count === 3 && 'row-span-2',
            index === 0 && count !== 3 && count % 2 === 1 && 'col-span-2'
          )}
        />
      ))}
    </ul>
  );
}

function Rating({ look }: { look: Outfit }) {
  const t = useTranslations('today');
  const feedback = useSubmitFeedback();
  const options = [
    { rating: 5, label: t('love') },
    { rating: 3, label: t('fine') },
    { rating: 1, label: t('never') },
  ];

  if (look.feedback?.rating) {
    return <p className="text-sm text-muted-foreground">{t('rated')}</p>;
  }
  return (
    <fieldset disabled={feedback.isPending}>
      <legend className="mb-3 font-medium">{t('rate')}</legend>
      <div className="grid grid-cols-3 gap-2">
        {options.map(({ rating, label }) => (
          <Button
            key={rating}
            variant="outline"
            className="h-auto min-h-12 whitespace-normal px-2"
            onClick={() =>
              feedback.mutate(
                { outfitId: look.id, feedback: { rating } },
                { onError: () => toast.error(t('saveFailed')) }
              )
            }
          >
            {label}
          </Button>
        ))}
      </div>
    </fieldset>
  );
}

function OccasionFilter({
  occasions,
  selected,
  onSelect,
}: {
  occasions: string[];
  selected: string | null;
  onSelect: (occasion: string | null) => void;
}) {
  const t = useTranslations('today');
  const occasionLabel = useOccasionLabel();
  if (occasions.length < 2) return null;

  return (
    <div role="group" aria-label={t('occasions')} className="-mx-4 flex gap-2 overflow-x-auto px-4 lg:mx-0 lg:flex-wrap lg:px-0">
      {[null, ...occasions].map((occasion) => (
        <button
          key={occasion ?? 'all'}
          type="button"
          aria-pressed={selected === occasion}
          onClick={() => onSelect(occasion)}
          className={cn(
            'min-h-11 shrink-0 rounded-lg border px-4 text-sm transition-colors',
            FOCUS,
            selected === occasion ? 'border-foreground bg-foreground text-background' : 'hover:bg-muted'
          )}
        >
          {occasion ? occasionLabel(occasion) : t('allOccasions')}
        </button>
      ))}
    </div>
  );
}

function Message({ title, body, children }: { title: string; body?: string; children: React.ReactNode }) {
  return (
    <div className="max-w-md py-12">
      <h1 className="text-2xl font-semibold tracking-tight text-balance">{title}</h1>
      {body && <p className="mt-2 text-muted-foreground text-pretty">{body}</p>}
      <div className="mt-6">{children}</div>
    </div>
  );
}

export default function TodayPage() {
  const t = useTranslations('today');
  const locale = useLocale();
  const { data, isPending, isError, refetch, weather, weatherFailed } = useToday();
  const wear = useWearTodaysLook();
  const [occasion, setOccasion] = useState<string | null>(null);
  const [step, setStep] = useState(0);

  if (isPending) {
    return (
      <div role="status" aria-label={t('loading')} className="mx-auto max-w-6xl space-y-4">
        <Skeleton className="h-14 w-64" />
        <Skeleton className="h-[46dvh] min-h-72 w-full lg:h-[calc(100dvh-17rem)] lg:w-3/5" />
        <Skeleton className="h-12 w-full lg:w-3/5" />
      </div>
    );
  }
  if (isError) {
    return (
      <Message title={t('errorTitle')}>
        <Button onClick={() => refetch()}>{t('retry')}</Button>
      </Message>
    );
  }

  const occasions = Array.from(new Set(data.looks.map((look) => look.occasion)));
  // The chosen occasion can disappear when its last look is worn.
  const active = occasion && occasions.includes(occasion) ? occasion : null;
  const looks = active ? data.looks.filter((look) => look.occasion === active) : data.looks;
  const position = looks.length ? step % looks.length : 0;
  const look = data.worn ?? looks[position];

  const handleWear = () =>
    wear.mutate(look.id, {
      onSuccess: () => toast.success(t('saved')),
      onError: () => toast.error(t('saveFailed')),
    });

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <header>
        <div className="flex flex-wrap items-center gap-x-3 text-sm text-muted-foreground">
          <p>
            {formatDate(parseDateString(data.date), locale, {
              weekday: 'long',
              day: 'numeric',
              month: 'long',
            })}
          </p>
          <WeatherLine weather={weather} failed={weatherFailed} />
        </div>
        {look && (
          <h1
            aria-live="polite"
            className="mt-1 text-3xl font-semibold leading-tight tracking-tight text-balance lg:text-5xl"
          >
            {look.name ?? t('untitled')}
          </h1>
        )}
      </header>

      {!data.worn && (
        <OccasionFilter
          occasions={occasions}
          selected={active}
          onSelect={(next) => {
            setOccasion(next);
            setStep(0);
          }}
        />
      )}

      {!look ? (
        <Message title={t('emptyTitle')} body={t('emptyBody')}>
          <Button asChild>
            <Link href="/dashboard/outfits/new">{t('emptyAction')}</Link>
          </Button>
        </Message>
      ) : (
        <div className="grid gap-5 sm:max-w-xl lg:max-w-none lg:grid-cols-[3fr_2fr] lg:items-end lg:gap-10">
          <Board look={look} />
          <section className="flex flex-col gap-4 lg:gap-6">
            <div>
              {data.worn ? (
                <p className="flex items-center gap-1.5 text-sm text-muted-foreground">
                  <Check className="h-4 w-4" aria-hidden="true" />
                  {t('wearing')}
                </p>
              ) : (
                looks.length > 1 && (
                  <p className="text-sm text-muted-foreground tabular-nums">
                    {t('counter', { current: position + 1, total: looks.length })}
                  </p>
                )
              )}
              {(look.reasoning ?? look.style_notes) && (
                <p className="mt-1.5 max-w-prose text-pretty lg:text-lg">
                  {look.reasoning ?? look.style_notes}
                </p>
              )}
            </div>
            {data.worn ? (
              <Rating look={data.worn} />
            ) : (
              <div className="order-first flex gap-2 lg:order-none">
                <Button className="h-12 flex-1 text-base" onClick={handleWear} disabled={wear.isPending}>
                  {wear.isPending ? (
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" aria-hidden="true" />
                  ) : (
                    <Check className="mr-2 h-4 w-4" aria-hidden="true" />
                  )}
                  {t('wore')}
                </Button>
                {looks.length > 1 && (
                  <Button
                    variant="outline"
                    className="h-12 flex-1 text-base"
                    onClick={() => setStep(position + 1)}
                    disabled={wear.isPending}
                  >
                    <RefreshCw className="mr-2 h-4 w-4" aria-hidden="true" />
                    {t('another')}
                  </Button>
                )}
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}

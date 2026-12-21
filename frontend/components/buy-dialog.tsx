'use client';

import { useState, type FormEvent } from 'react';
import { Loader2 } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { toast } from 'sonner';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { useBuyShoppingItem, type ShoppingItem } from '@/lib/hooks/use-shopping';
import { useDescribeError } from '@/lib/errors';

interface BuyDialogProps {
  item: ShoppingItem;
  currency: string;
  onClose: () => void;
}

export function BuyDialog({ item, currency, onClose }: BuyDialogProps) {
  const t = useTranslations('shop');
  const tc = useTranslations('common');
  const describeError = useDescribeError();
  const buy = useBuyShoppingItem();
  const [price, setPrice] = useState(item.price.toFixed(2));
  const [size, setSize] = useState(item.size ?? '');

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    buy.mutate(
      { id: item.id, price: Number(price), size: size.trim() || undefined },
      {
        onSuccess: () => {
          toast.success(t('buy.success', { name: item.name }));
          onClose();
        },
        onError: (error) => toast.error(describeError(error, t('buy.error'))),
      }
    );
  };

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="sm:max-w-md">
        <form onSubmit={handleSubmit} className="space-y-6">
          <DialogHeader>
            <DialogTitle>{item.name}</DialogTitle>
            <DialogDescription>{t('buy.description')}</DialogDescription>
          </DialogHeader>
          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-2">
              <Label htmlFor="buy-price">{t('buy.price', { currency })}</Label>
              <Input
                id="buy-price"
                type="number"
                inputMode="decimal"
                min="0"
                step="0.01"
                required
                value={price}
                onChange={(event) => setPrice(event.target.value)}
                className="h-11 tabular-nums"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="buy-size">{t('buy.size')}</Label>
              <Input
                id="buy-size"
                maxLength={32}
                value={size}
                onChange={(event) => setSize(event.target.value)}
                className="h-11"
              />
            </div>
          </div>
          <DialogFooter className="gap-2 sm:gap-0">
            <Button type="button" variant="outline" className="h-11" onClick={onClose}>
              {tc('cancel')}
            </Button>
            <Button type="submit" className="h-11" disabled={buy.isPending}>
              {buy.isPending && <Loader2 className="mr-2 h-4 w-4 animate-spin" aria-hidden="true" />}
              {t('buy.confirm')}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

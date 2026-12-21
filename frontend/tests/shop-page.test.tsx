import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import ShopPage from '@/app/dashboard/shop/page'
import { api } from '@/lib/api'
import type { ShoppingItem } from '@/lib/hooks/use-shopping'

vi.mock('@/lib/api', async (original) => ({
  ...(await original<typeof import('@/lib/api')>()),
  api: { get: vi.fn(), post: vi.fn() },
  setAccessToken: vi.fn(),
}))

const option = (rank: number): ShoppingItem => ({
  id: `option-${rank}`,
  gap: 'Knit polo',
  rank,
  name: `Polo ${rank}`,
  brand: 'Example',
  type: 'polo',
  size: 'S',
  composition: '100% cotton',
  price: 40,
  url: 'https://example.com/polo',
  notes: null,
  checked_on: '2026-01-02',
  pairs_with: [],
})

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>
}

const list = (items: ShoppingItem[]) => ({ budget: 100, spent: 10, currency: 'EUR', items })

afterEach(() => vi.clearAllMocks())

describe('shop page', () => {
  it('shows the winner and folds the alternatives away', async () => {
    vi.mocked(api.get).mockResolvedValue(list([option(1), option(2), option(3)]))
    render(<ShopPage />, { wrapper })

    expect(await screen.findByText('Polo 1')).toBeVisible()
    expect(screen.getByText('Polo 2')).not.toBeVisible()
    fireEvent.click(screen.getByText('alternatives'))
    expect(screen.getByText('Polo 3')).toBeInTheDocument()
  })

  it('sends the paid price and size, then reloads the list', async () => {
    vi.mocked(api.get).mockResolvedValue(list([option(1)]))
    vi.mocked(api.post).mockResolvedValue({ item_id: 'owned-1' })
    render(<ShopPage />, { wrapper })

    fireEvent.click(await screen.findByRole('button', { name: 'markBought' }))
    fireEvent.change(screen.getByLabelText('buy.price'), { target: { value: '35.5' } })
    fireEvent.click(screen.getByRole('button', { name: 'buy.confirm' }))

    await waitFor(() =>
      expect(api.post).toHaveBeenCalledWith('/shopping/option-1/buy', { price: 35.5, size: 'S' })
    )
    await waitFor(() => expect(api.get).toHaveBeenCalledTimes(2))
    expect(screen.queryByLabelText('buy.price')).not.toBeInTheDocument()
  })

  it('explains an empty list', async () => {
    vi.mocked(api.get).mockResolvedValue(list([]))
    render(<ShopPage />, { wrapper })
    expect(await screen.findByText('empty.title')).toBeInTheDocument()
  })
})

import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import TodayPage from '@/app/dashboard/page'
import { api } from '@/lib/api'
import type { TodayData } from '@/lib/hooks/use-today'
import type { Outfit } from '@/lib/types'

vi.mock('@/lib/api', async (original) => ({
  ...(await original<typeof import('@/lib/api')>()),
  api: { get: vi.fn(), post: vi.fn() },
  setAccessToken: vi.fn(),
}))

const look = (id: string, occasion = 'casual', extra: Partial<Outfit> = {}) =>
  ({
    id,
    name: `Look ${id}`,
    occasion,
    reasoning: null,
    style_notes: null,
    feedback: null,
    items: [
      { id: `${id}-top`, type: 'polo', name: `Polo ${id}`, primary_color: 'navy', image_url: null },
      { id: `${id}-jeans`, type: 'jeans', name: `Jeans ${id}`, primary_color: null, image_url: '/j.jpg' },
    ],
    ...extra,
  }) as unknown as Outfit

let today: TodayData
let weather: () => Promise<unknown>

function show() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  )
  render(<TodayPage />, { wrapper })
}

beforeEach(() => {
  vi.clearAllMocks()
  today = { date: '2026-01-05', worn: null, looks: [look('a'), look('b', 'date')] }
  weather = async () => ({
    temperature: 6,
    feels_like: 3.6,
    precipitation_chance: 70,
    condition: 'rain',
  })
  vi.mocked(api.get).mockImplementation((path: string) => {
    if (path === '/today') return Promise.resolve(today) as never
    if (path === '/weather/current') return weather() as never
    return Promise.resolve({}) as never
  })
})

describe('today page', () => {
  it('shows one look, chosen for the weather', async () => {
    show()
    expect(await screen.findByRole('heading', { name: 'Look a' })).toBeInTheDocument()
    expect(screen.queryByText('Look b')).not.toBeInTheDocument()
    expect(screen.getByText('rain')).toBeInTheDocument()
    expect(api.get).toHaveBeenCalledWith('/today', { params: { feels_like: '4' } })
  })

  it('steps through the looks without rejecting any', async () => {
    show()
    const another = await screen.findByRole('button', { name: 'another' })
    fireEvent.click(another)
    expect(screen.getByRole('heading', { name: 'Look b' })).toBeInTheDocument()
    fireEvent.click(another)
    expect(screen.getByRole('heading', { name: 'Look a' })).toBeInTheDocument()
    expect(api.post).not.toHaveBeenCalled()
  })

  it('filters by occasion', async () => {
    show()
    fireEvent.click(await screen.findByRole('button', { name: /date/ }))
    expect(screen.getByRole('heading', { name: 'Look b' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'another' })).not.toBeInTheDocument()
  })

  it('records the shown look, then asks how it felt', async () => {
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'another' }))
    vi.mocked(api.post).mockImplementation(async () => {
      today = { ...today, worn: look('b', 'date'), looks: [look('a')] }
      return look('b', 'date')
    })
    fireEvent.click(screen.getByRole('button', { name: 'wore' }))
    expect(await screen.findByText('wearing')).toBeInTheDocument()
    expect(api.post).toHaveBeenCalledWith('/today/b/wear')
    expect(screen.queryByRole('button', { name: 'wore' })).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'love' }))
    await waitFor(() =>
      expect(api.post).toHaveBeenCalledWith('/outfits/b/feedback', { rating: 5 })
    )
  })

  it('still works when there is no weather', async () => {
    weather = () => Promise.reject(new Error('no location'))
    show()
    expect(await screen.findByRole('heading', { name: 'Look a' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'setLocation' })).toHaveAttribute('href', '/dashboard/settings')
  })

  it('explains an empty day', async () => {
    today = { ...today, looks: [] }
    show()
    expect(await screen.findByText('emptyTitle')).toBeInTheDocument()
  })
})

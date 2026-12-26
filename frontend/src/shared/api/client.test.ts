import {
  afterEach,
  describe,
  expect,
  it,
  vi,
} from 'vitest'

import { api } from './client'

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('Shared API client', () => {
  it('uses the shared API prefix', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({ status: 'ok' }),
        {
          status: 200,
          headers: {
            'Content-Type': 'application/json',
          },
        },
      ),
    )

    vi.stubGlobal('fetch', fetchMock)

    const result = await api.get<{ status: string }>(
      '/learning',
    )

    expect(result.status).toBe('ok')

    expect(fetchMock).toHaveBeenCalledWith(
      '/api/learning',
      expect.objectContaining({
        method: 'GET',
      }),
    )
  })

  it('handles structured API errors', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            error: {
              code: 'STALE_GOAL_VERSION',
              message: 'The learning goal has changed.',
            },
          }),
          { status: 409 },
        ),
      ),
    )

    await expect(
      api.post('/assessment', {}),
    ).rejects.toMatchObject({
      code: 'STALE_GOAL_VERSION',
      status: 409,
    })
  })

  it('handles network failures', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockRejectedValue(
        new TypeError('Failed to fetch'),
      ),
    )

    await expect(
      api.get('/learning'),
    ).rejects.toMatchObject({
      code: 'NETWORK_ERROR',
      status: 0,
    })
  })
})
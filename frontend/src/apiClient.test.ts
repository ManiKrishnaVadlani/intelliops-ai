import {afterEach, expect, test, vi} from 'vitest'
import {ApiError, apiBase, jsonApi} from './apiClient'

afterEach(() => vi.unstubAllGlobals())

test('uses the canonical Render hostname for the production portfolio', () => {
  expect(apiBase('https://intelliops-ai.onrender.co', 'intelliops-ai-nine.vercel.app'))
    .toBe('https://intelliops-ai.onrender.com/api/v1')
  expect(apiBase(undefined, 'intelliops-ai-nine.vercel.app'))
    .toBe('https://intelliops-ai.onrender.com/api/v1')
})

test('preserves local and custom deployments', () => {
  expect(apiBase(undefined, 'localhost')).toBe('/api/v1')
  expect(apiBase(' https://example.com/ ', 'preview.example')).toBe('https://example.com/api/v1')
})

test('keeps anonymous GET requests simple and supports real API JSON', async () => {
  const fetch = vi.fn().mockResolvedValue(new Response('[{"id":"demo"}]'))
  vi.stubGlobal('fetch', fetch)
  await expect(jsonApi('/api/v1/datasets', '')).resolves.toEqual([{id: 'demo'}])
  const headers = fetch.mock.calls[0][1].headers as Headers
  expect(headers.has('authorization')).toBe(false)
  expect(headers.has('content-type')).toBe(false)
})

test('distinguishes hosting, backend, browser and invalid response failures', async () => {
  const fetch = vi.fn()
    .mockResolvedValueOnce(new Response('<html>waking</html>', {status: 503}))
    .mockResolvedValueOnce(new Response('{"detail":"Detailed profiling is local only."}', {status: 403}))
    .mockRejectedValueOnce(new TypeError('Failed to fetch'))
    .mockResolvedValueOnce(new Response('<html>Wrong server</html>'))
  vi.stubGlobal('fetch', fetch)
  await expect(jsonApi('/api', '', {}, true)).rejects.toMatchObject({retryable: true})
  await expect(jsonApi('/api', '', {}, true)).rejects.toThrow('Detailed profiling is local only.')
  await expect(jsonApi('/api', '', {}, true)).rejects.toMatchObject({
    retryable: false, message: expect.stringContaining('CORS'),
  })
  await expect(jsonApi('/api', '', {}, true)).rejects.toBeInstanceOf(ApiError)
})

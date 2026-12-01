const portfolioHost = 'intelliops-ai-nine.vercel.app'
const portfolioApi = 'https://intelliops-ai.onrender.com'

export function apiBase(configured: string | undefined, hostname: string) {
  const origin = hostname === portfolioHost ? portfolioApi : (configured ?? '').trim()
  return origin.replace(/\/+$/, '') + '/api/v1'
}

export class ApiError extends Error {
  constructor(message: string, readonly retryable = false) {
    super(message)
  }
}

export async function requestApi(
  url: string,
  token: string,
  init: RequestInit = {},
  freePortfolio = false,
) {
  const headers = new Headers(init.headers)
  if (token) headers.set('Authorization', 'Bearer ' + token)

  const timeout = AbortSignal.timeout(freePortfolio ? 75_000 : 120_000)
  const signal = init.signal ? AbortSignal.any([init.signal, timeout]) : timeout
  let response: Response
  try {
    response = await fetch(url, {...init, headers, signal})
  } catch (error) {
    if (init.signal?.aborted) throw error
    if (timeout.aborted) {
      throw new ApiError(freePortfolio
        ? 'The API timed out. A free service can take about a minute to wake. Try again.'
        : 'The API request timed out.', true)
    }
    throw new ApiError('The browser could not reach the API. Check your connection or the API URL and CORS settings.')
  }

  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const transient = [502, 503, 504].includes(response.status)
    if (typeof body?.detail === 'string') throw new ApiError(body.detail)
    if (freePortfolio && transient) {
      throw new ApiError('The hosting service returned HTTP ' + response.status + '. The API may be starting or temporarily unavailable.', true)
    }
    throw new ApiError('API request failed (HTTP ' + response.status + ').')
  }
  return response
}

export async function jsonApi<T>(
  url: string,
  token: string,
  init: RequestInit = {},
  freePortfolio = false,
): Promise<T> {
  const response = await requestApi(url, token, init, freePortfolio)
  try {
    return await response.json()
  } catch {
    throw new ApiError('The API returned an unexpected response. Check that the API URL points to the backend.')
  }
}

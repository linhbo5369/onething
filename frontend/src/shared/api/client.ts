const API_BASE_URL = '/api'

export class ApiRequestError extends Error {
  readonly code: string
  readonly status: number

  constructor(
    message: string,
    code: string,
    status: number,
  ) {
    super(message)
    this.name = 'ApiRequestError'
    this.code = code
    this.status = status
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const headers = new Headers(options.headers)

  headers.set('Accept', 'application/json')

  if (options.body !== undefined) {
    headers.set('Content-Type', 'application/json')
  }

  let response: Response

  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers,
    })
  } catch (error) {
    if (error instanceof Error && error.name === 'AbortError') {
      throw error
    }

    throw new ApiRequestError(
      'Unable to connect to the server.',
      'NETWORK_ERROR',
      0,
    )
  }

  const data = await response.json().catch(() => null)

  if (!response.ok) {
    const message =
      data?.error?.message ??
      (typeof data?.detail === 'string'
        ? data.detail
        : `Request failed: ${response.status}`)

    throw new ApiRequestError(
      message,
      data?.error?.code ?? 'HTTP_ERROR',
      response.status,
    )
  }

  if (data === null) {
    throw new ApiRequestError(
      'Invalid JSON response.',
      'INVALID_RESPONSE',
      response.status,
    )
  }

  return data as T
}

export const api = {
  get<T>(path: string, signal?: AbortSignal) {
    return request<T>(path, {
      method: 'GET',
      signal,
    })
  },

  post<T>(
    path: string,
    body: unknown,
    signal?: AbortSignal,
  ) {
    return request<T>(path, {
      method: 'POST',
      body: JSON.stringify(body),
      signal,
    })
  },
}
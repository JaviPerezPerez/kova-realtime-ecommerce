import { env } from './env'
import { supabase } from './supabase'

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly details: unknown,
  ) {
    super(message)
  }
}

async function request(path: string, init: RequestInit = {}): Promise<Response> {
  const { data } = await supabase.auth.getSession()
  const headers = new Headers(init.headers)
  if (data.session) headers.set('Authorization', `Bearer ${data.session.access_token}`)
  if (init.body) headers.set('Content-Type', 'application/json')

  let res: Response
  try {
    res = await fetch(`${env.apiUrl}/api/v1${path}`, { ...init, headers })
  } catch {
    throw new ApiError(0, 'network_error', 'No se ha podido conectar con la tienda. Revisa tu conexión.', null)
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null)
    throw new ApiError(
      res.status,
      body?.error?.code ?? 'unknown',
      body?.error?.message ?? 'Ha ocurrido un error inesperado',
      body?.error?.details ?? null,
    )
  }
  return res
}

async function json<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const res = await request(path, { method, body: body === undefined ? undefined : JSON.stringify(body) })
  return (res.status === 204 ? undefined : await res.json()) as T
}

export const api = {
  get: <T>(path: string) => json<T>(path),
  post: <T>(path: string, body?: unknown) => json<T>(path, 'POST', body),
  put: <T>(path: string, body: unknown) => json<T>(path, 'PUT', body),
  patch: <T>(path: string, body: unknown) => json<T>(path, 'PATCH', body),
  delete: <T = void>(path: string) => json<T>(path, 'DELETE'),
  async download(path: string, filename: string) {
    const url = URL.createObjectURL(await (await request(path)).blob())
    const a = Object.assign(document.createElement('a'), { href: url, download: filename })
    a.click()
    setTimeout(() => URL.revokeObjectURL(url), 0)
  },
}

export const errorMessage = (e: unknown) => (e instanceof Error ? e.message : 'Ha ocurrido un error inesperado')

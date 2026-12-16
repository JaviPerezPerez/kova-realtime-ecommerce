import { afterEach, describe, expect, it, vi } from 'vitest'

const getSession = vi.fn()
vi.mock('./supabase', () => ({ supabase: { auth: { getSession: () => getSession() } } }))
vi.mock('./env', () => ({ env: { apiUrl: 'http://api.test' } }))

const { api, ApiError } = await import('./api')

function respond(body: unknown, status = 200) {
  const fetchMock = vi.fn().mockResolvedValue(new Response(body === null ? null : JSON.stringify(body), { status }))
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

const signedIn = (token: string | null) =>
  getSession.mockResolvedValue({ data: { session: token ? { access_token: token } : null } })

afterEach(() => vi.unstubAllGlobals())

describe('api', () => {
  it('adjunta el token de la sesión', async () => {
    signedIn('abc')
    const fetchMock = respond({})
    await api.get('/me')
    expect(fetchMock.mock.calls[0]![0]).toBe('http://api.test/api/v1/me')
    expect((fetchMock.mock.calls[0]![1].headers as Headers).get('Authorization')).toBe('Bearer abc')
  })

  it('no envía Authorization sin sesión', async () => {
    signedIn(null)
    const fetchMock = respond({})
    await api.get('/products')
    expect((fetchMock.mock.calls[0]![1].headers as Headers).has('Authorization')).toBe(false)
  })

  it('convierte el sobre de error de la API en ApiError', async () => {
    signedIn(null)
    respond({ error: { code: 'insufficient_stock', message: 'No hay stock suficiente', details: [1] } }, 409)
    const error = await api.post('/checkout', {}).catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 409, code: 'insufficient_stock', details: [1] })
  })

  it('distingue un fallo de red', async () => {
    signedIn(null)
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    await expect(api.get('/products')).rejects.toMatchObject({ status: 0, code: 'network_error' })
  })

  it('acepta respuestas 204', async () => {
    signedIn('abc')
    respond(null, 204)
    await expect(api.delete('/admin/products/1')).resolves.toBeUndefined()
  })
})

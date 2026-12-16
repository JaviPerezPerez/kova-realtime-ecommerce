import { useState } from 'react'
import { Navigate, useLocation } from 'react-router'
import { Button, Field, Spinner } from '@/components/ui'
import { useAuth } from '@/features/auth/AuthProvider'
import { supabase } from '@/lib/supabase'

/** Solo rutas internas: evita usar el login como redirección abierta. */
function safePath(value: unknown): string {
  return typeof value === 'string' && /^\/(?![/\\])/.test(value) ? value : '/'
}

export function AuthPage() {
  const { session, loading } = useAuth()
  const location = useLocation()
  const [mode, setMode] = useState<'login' | 'signup'>('login')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  if (loading) return <Spinner />
  if (session) return <Navigate to={safePath((location.state as { from?: unknown } | null)?.from)} replace />

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    setNotice(null)
    try {
      if (mode === 'login') {
        const { error } = await supabase.auth.signInWithPassword({ email, password })
        if (error) setError(error.code === 'invalid_credentials' ? 'El email o la contraseña no son correctos' : error.message)
      } else {
        const { data, error } = await supabase.auth.signUp({ email, password, options: { data: { full_name: name.trim() } } })
        if (error) setError(error.code === 'user_already_exists' ? 'Ya existe una cuenta con ese email' : error.message)
        else if (!data.session) setNotice('Te hemos enviado un email para confirmar la cuenta.')
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="animate-rise mx-auto max-w-sm px-6 py-20 sm:py-28">
      <p className="eyebrow">Cuenta</p>
      <h1 className="mt-2 text-3xl font-medium tracking-tight">{mode === 'login' ? 'Bienvenido de nuevo' : 'Crea tu cuenta'}</h1>
      <form className="mt-10 space-y-4" onSubmit={submit}>
        {mode === 'signup' && (
          <Field label="Nombre" value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" required maxLength={120} />
        )}
        <Field label="Email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required />
        <Field label="Contraseña" type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} required minLength={6} />
        {error && <p role="alert" className="text-xs text-danger">{error}</p>}
        {notice && <p role="status" className="text-xs text-ok">{notice}</p>}
        <Button type="submit" size="lg" className="w-full" loading={busy}>{mode === 'login' ? 'Iniciar sesión' : 'Registrarme'}</Button>
      </form>
      <p className="mt-6 text-center text-xs text-muted">
        {mode === 'login' ? '¿Aún no tienes cuenta?' : '¿Ya tienes cuenta?'}{' '}
        <button className="text-ink underline" onClick={() => { setMode(mode === 'login' ? 'signup' : 'login'); setError(null) }}>
          {mode === 'login' ? 'Regístrate' : 'Inicia sesión'}
        </button>
      </p>
    </div>
  )
}

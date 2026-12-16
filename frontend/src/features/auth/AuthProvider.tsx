import { useQuery, useQueryClient } from '@tanstack/react-query'
import type { Session } from '@supabase/supabase-js'
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { api } from '@/lib/api'
import { supabase } from '@/lib/supabase'
import type { Me } from '@/types/api'

interface AuthState {
  session: Session | null
  loading: boolean
  me: Me | undefined
  meLoading: boolean
}

const AuthContext = createContext<AuthState>({ session: null, loading: true, me: undefined, meLoading: false })
export const useAuth = () => useContext(AuthContext)

export function AuthProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient()
  const [session, setSession] = useState<Session | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const { data } = supabase.auth.onAuthStateChange((event, next) => {
      setSession(next)
      setLoading(false)
      if (event === 'SIGNED_OUT') {
        // Nada del usuario anterior debe sobrevivir en caché.
        qc.removeQueries({ predicate: (q) => ['me', 'cart', 'orders', 'quote', 'admin'].includes(String(q.queryKey[0])) })
      }
    })
    return () => data.subscription.unsubscribe()
  }, [qc])

  const userId = session?.user.id
  const me = useQuery({
    queryKey: ['me', userId],
    queryFn: () => api.get<Me>('/me'),
    enabled: !!userId,
    staleTime: 60_000,
  })

  return <AuthContext value={{ session, loading, me: me.data, meLoading: me.isLoading }}>{children}</AuthContext>
}

const required = (name: string, value: string | undefined): string => {
  if (!value) throw new Error(`Falta la variable de entorno ${name} (mira .env.example)`)
  return value
}

export const env = {
  apiUrl: (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, ''),
  supabaseUrl: required('VITE_SUPABASE_URL', import.meta.env.VITE_SUPABASE_URL),
  supabaseKey: required('VITE_SUPABASE_PUBLISHABLE_KEY', import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY),
}

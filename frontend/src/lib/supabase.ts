import { createClient } from '@supabase/supabase-js'
import { env } from './env'

// El frontend solo usa Supabase para autenticarse. Todos los datos pasan por la API.
export const supabase = createClient(env.supabaseUrl, env.supabaseKey)

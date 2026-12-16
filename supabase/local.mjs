// Kova Store · preparación del entorno local (septiembre 2025). Sin dependencias.
//
//   node supabase/local.mjs keys   genera la clave ES256 de Supabase Auth
//   node supabase/local.mjs env    escribe .env a partir de `supabase status`
import { execSync } from 'node:child_process'
import { generateKeyPairSync, randomUUID } from 'node:crypto'
import { existsSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const root = dirname(here)

function create(path, content) {
  if (existsSync(path)) {
    console.log(`${path} ya existe: no se toca`)
    return
  }
  writeFileSync(path, content)
  console.log(`creado ${path}`)
}

function keys() {
  const jwk = generateKeyPairSync('ec', { namedCurve: 'prime256v1' }).privateKey.export({ format: 'jwk' })
  const key = { ...jwk, kid: randomUUID(), alg: 'ES256', use: 'sig', key_ops: ['sign', 'verify'], ext: true }
  create(join(here, 'signing_keys.json'), JSON.stringify([key], null, 2) + '\n')
}

function env() {
  const cli = process.env.SUPABASE_BIN ?? 'npx supabase@2.45.5'
  const out = execSync(`${cli} status -o env`, { cwd: root, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] })
  const status = Object.fromEntries([...out.matchAll(/^(\w+)="?([^"\r\n]*)"?/gm)].map((m) => [m[1], m[2]]))
  for (const name of ['API_URL', 'PUBLISHABLE_KEY', 'SECRET_KEY', 'SERVICE_ROLE_KEY']) {
    if (!status[name]) throw new Error(`\`supabase status\` no devuelve ${name}. ¿Está arrancado?`)
  }
  const backendPort = process.env.BACKEND_PORT ?? '8000'
  const frontendPort = process.env.FRONTEND_PORT ?? '5173'
  const api = new URL(status.API_URL)
  create(join(root, '.env'), `ENVIRONMENT=development
SUPABASE_URL=http://host.docker.internal:${api.port}
SUPABASE_JWT_ISSUER=${api.origin}/auth/v1
SUPABASE_PUBLISHABLE_KEY=${status.PUBLISHABLE_KEY}
SUPABASE_SECRET_KEY=${status.SECRET_KEY}
SUPABASE_REALTIME_KEY=${status.SERVICE_ROLE_KEY}
CORS_ORIGINS=http://localhost:${frontendPort}
BACKEND_PORT=${backendPort}
DEMO_SEED_ENABLED=true
FRONTEND_PORT=${frontendPort}
VITE_API_URL=http://localhost:${backendPort}
VITE_SUPABASE_URL=${api.origin}
VITE_SUPABASE_PUBLISHABLE_KEY=${status.PUBLISHABLE_KEY}
`)
}

const command = { keys, env }[process.argv[2]]
if (!command) {
  console.error('uso: node supabase/local.mjs keys | env')
  process.exit(1)
}
command()

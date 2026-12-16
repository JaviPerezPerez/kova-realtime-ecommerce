import { LogOut, Moon, Package, ShoppingBag, SlidersHorizontal, Sun, User } from 'lucide-react'
import { useState } from 'react'
import { Link, Outlet, ScrollRestoration, useNavigate } from 'react-router'
import { useAuth } from '@/features/auth/AuthProvider'
import { CartDrawer } from '@/features/cart/CartDrawer'
import { useCart } from '@/features/cart/CartProvider'
import { SearchBox } from '@/features/catalog/SearchBox'
import { supabase } from '@/lib/supabase'

const icon = 'relative grid size-10 shrink-0 place-items-center rounded-full transition-colors hover:bg-sunken'

function ThemeToggle() {
  const [dark, setDark] = useState(() => document.documentElement.classList.contains('dark'))
  const toggle = () => {
    document.documentElement.classList.toggle('dark', !dark)
    localStorage.setItem('kova:theme', dark ? 'light' : 'dark')
    setDark(!dark)
  }
  return (
    <button className={icon} onClick={toggle} aria-label={dark ? 'Cambiar a modo claro' : 'Cambiar a modo oscuro'}>
      {dark ? <Sun className="size-[18px]" /> : <Moon className="size-[18px]" />}
    </button>
  )
}

export function Layout() {
  const { session, me } = useAuth()
  const { count, setOpen } = useCart()
  const navigate = useNavigate()

  return (
    <div className="flex min-h-dvh flex-col">
      <header className="sticky top-0 z-30 border-b border-line bg-paper/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-2 px-4 pb-3 pt-2 sm:h-16 sm:flex-nowrap sm:gap-x-4 sm:px-8 sm:py-0">
          <Link to="/" className="flex items-baseline gap-1 text-lg font-semibold tracking-tight">
            kova<span className="size-1.5 rounded-full bg-signal" aria-hidden />
          </Link>
          <SearchBox />
          <nav className="ml-auto flex items-center">
            <ThemeToggle />
            {me?.role === 'admin' && (
              <Link className={icon} to="/admin" aria-label="Panel de administración"><SlidersHorizontal className="size-[18px]" /></Link>
            )}
            {session ? (
              <>
                <Link className={icon} to="/pedidos" aria-label="Mis pedidos"><Package className="size-[18px]" /></Link>
                <button className={icon} aria-label="Cerrar sesión" onClick={() => { void supabase.auth.signOut(); void navigate('/') }}>
                  <LogOut className="size-[18px]" />
                </button>
              </>
            ) : (
              <Link className={icon} to="/acceso" aria-label="Iniciar sesión"><User className="size-[18px]" /></Link>
            )}
            <button className={icon} onClick={() => setOpen(true)} aria-label={`Carrito, ${count} artículos`}>
              <ShoppingBag className="size-[18px]" />
              {count > 0 && (
                <span key={count} className="num animate-rise absolute right-0.5 top-0.5 grid h-[18px] min-w-[18px] place-items-center rounded-full bg-signal px-1 text-[10px] text-on-signal">
                  {count}
                </span>
              )}
            </button>
          </nav>
        </div>
      </header>
      <main className="flex-1"><Outlet /></main>
      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-7xl flex-wrap justify-between gap-2 px-4 py-8 text-xs text-muted sm:px-8">
          <span>© 2025 Kova Store</span>
          <span>Tienda de demostración. Productos ficticios, pagos simulados.</span>
        </div>
      </footer>
      <CartDrawer />
      <ScrollRestoration />
    </div>
  )
}

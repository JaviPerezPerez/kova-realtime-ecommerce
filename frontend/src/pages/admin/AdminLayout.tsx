import { NavLink, Outlet } from 'react-router'
import { Message, Spinner } from '@/components/ui'
import { useAuth } from '@/features/auth/AuthProvider'

const tabs = [
  { to: '/admin', label: 'Resumen', end: true },
  { to: '/admin/productos', label: 'Productos e inventario' },
  { to: '/admin/pedidos', label: 'Pedidos' },
]

export function AdminLayout() {
  const { me, meLoading } = useAuth()
  if (meLoading || !me) return <Spinner />
  // Solo decide qué se pinta. La autorización real la hacen la API y la RLS.
  if (me.role !== 'admin') return <Message title="Esta zona es solo para administradores" />

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-8">
      <p className="eyebrow">Backoffice</p>
      <nav className="mb-10 mt-3 flex gap-6 overflow-x-auto overflow-y-hidden border-b border-line">
        {tabs.map((t) => (
          <NavLink key={t.to} to={t.to} end={t.end}
            className={({ isActive }) => `shrink-0 border-b-2 pb-3 text-sm transition-colors ${isActive ? 'border-ink' : 'border-transparent text-muted hover:text-ink'}`}>
            {t.label}
          </NavLink>
        ))}
      </nav>
      <Outlet />
    </div>
  )
}

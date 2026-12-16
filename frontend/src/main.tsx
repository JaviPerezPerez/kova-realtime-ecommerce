import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { lazy, StrictMode, Suspense, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter, Link, Navigate, Outlet, RouterProvider, useLocation } from 'react-router'
import { Layout } from '@/components/Layout'
import { buttonClass, Message, Spinner } from '@/components/ui'
import { AuthProvider, useAuth } from '@/features/auth/AuthProvider'
import { CartProvider } from '@/features/cart/CartProvider'
import { RealtimeProvider } from '@/features/realtime/RealtimeProvider'
import { ToastProvider } from '@/features/toast/ToastProvider'
import { ApiError } from '@/lib/api'
import { AuthPage } from '@/pages/Auth'
import { CatalogPage } from '@/pages/Catalog'
import { CheckoutPage } from '@/pages/Checkout'
import { OrdersPage } from '@/pages/Orders'
import { ProductPage } from '@/pages/Product'
import './index.css'

// El backoffice va en chunks aparte: un comprador no lo descarga.
const AdminLayout = lazy(() => import('@/pages/admin/AdminLayout').then((m) => ({ default: m.AdminLayout })))
const DashboardPage = lazy(() => import('@/pages/admin/Dashboard').then((m) => ({ default: m.DashboardPage })))
const AdminProductsPage = lazy(() => import('@/pages/admin/Products').then((m) => ({ default: m.AdminProductsPage })))
const AdminOrdersPage = lazy(() => import('@/pages/admin/Orders').then((m) => ({ default: m.AdminOrdersPage })))

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      retry: (count, error) => count < 2 && !(error instanceof ApiError && error.status >= 400 && error.status < 500),
    },
  },
})

function RequireSession() {
  const { session, loading } = useAuth()
  const location = useLocation()
  if (loading) return <Spinner />
  if (!session) return <Navigate to="/acceso" replace state={{ from: location.pathname }} />
  return <Outlet />
}

function Providers({ children }: { children: ReactNode }) {
  return (
    <AuthProvider>
      <RealtimeProvider>
        <CartProvider>{children}</CartProvider>
      </RealtimeProvider>
    </AuthProvider>
  )
}

const router = createBrowserRouter([
  {
    element: <Providers><Layout /></Providers>,
    children: [
      { index: true, element: <CatalogPage /> },
      { path: 'producto/:slug', element: <ProductPage /> },
      { path: 'acceso', element: <AuthPage /> },
      {
        element: <RequireSession />,
        children: [
          { path: 'checkout', element: <CheckoutPage /> },
          { path: 'pedidos', element: <OrdersPage /> },
          {
            path: 'admin',
            element: <Suspense fallback={<Spinner />}><AdminLayout /></Suspense>,
            children: [
              { index: true, element: <Suspense fallback={<Spinner />}><DashboardPage /></Suspense> },
              { path: 'productos', element: <Suspense fallback={<Spinner />}><AdminProductsPage /></Suspense> },
              { path: 'pedidos', element: <Suspense fallback={<Spinner />}><AdminOrdersPage /></Suspense> },
            ],
          },
        ],
      },
      { path: '*', element: <Message title="Esta página no existe"><Link to="/" className={buttonClass()}>Volver a la tienda</Link></Message> },
    ],
  },
])

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <RouterProvider router={router} />
      </ToastProvider>
    </QueryClientProvider>
  </StrictMode>,
)

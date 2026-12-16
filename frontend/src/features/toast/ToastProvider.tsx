import { createContext, useCallback, useContext, useRef, useState, type ReactNode } from 'react'

type Tone = 'info' | 'error'
const ToastContext = createContext<(message: string, tone?: Tone) => void>(() => {})
export const useToast = () => useContext(ToastContext)

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<{ id: number; message: string; tone: Tone }[]>([])
  const next = useRef(0)
  const push = useCallback((message: string, tone: Tone = 'info') => {
    const id = next.current++
    setItems((xs) => [...xs.slice(-2), { id, message, tone }])
    setTimeout(() => setItems((xs) => xs.filter((x) => x.id !== id)), 5000)
  }, [])

  return (
    <ToastContext value={push}>
      {children}
      <div aria-live="polite" className="pointer-events-none fixed inset-x-4 bottom-4 z-50 flex flex-col items-center gap-2">
        {items.map((t) => (
          <div key={t.id} className="animate-rise flex max-w-md items-center gap-3 rounded-full bg-ink px-5 py-2.5 text-sm text-paper">
            <span className={`size-1.5 shrink-0 rounded-full ${t.tone === 'error' ? 'bg-danger' : 'bg-signal'}`} />
            {t.message}
          </div>
        ))}
      </div>
    </ToastContext>
  )
}

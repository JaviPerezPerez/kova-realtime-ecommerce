import { useEffect, useRef } from 'react'

/** Sincroniza un <dialog> nativo (foco atrapado, Escape, top layer) con estado de React. */
export function useDialog(open: boolean) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    if (open && !el.open) el.showModal()
    if (!open && el.open) el.close()
  }, [open])
  return ref
}

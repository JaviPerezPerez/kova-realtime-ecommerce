import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Search } from 'lucide-react'
import { useId, useState, type KeyboardEvent } from 'react'
import { useNavigate } from 'react-router'
import { useDebounce } from '@/hooks/useDebounce'
import { api } from '@/lib/api'
import { money } from '@/lib/format'
import type { Suggestion } from '@/types/api'

export function SearchBox() {
  const navigate = useNavigate()
  const listId = useId()
  const [value, setValue] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(-1)
  const q = useDebounce(value.trim(), 220)

  const { data } = useQuery({
    queryKey: ['suggestions', q],
    queryFn: () => api.get<Suggestion[]>(`/search/suggestions?q=${encodeURIComponent(q)}`),
    enabled: q.length >= 2,
    placeholderData: keepPreviousData,
    staleTime: 30_000,
  })
  const items = q.length >= 2 && value.trim().length >= 2 ? (data ?? []) : []
  const show = open && items.length > 0

  const go = (to: string) => {
    setOpen(false)
    setValue('')
    setActive(-1)
    ;(document.activeElement as HTMLElement | null)?.blur()
    void navigate(to)
  }

  const onKeyDown = (e: KeyboardEvent) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      if (!items.length) return
      e.preventDefault()
      setActive((i) => (i + (e.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length)
    } else if (e.key === 'Enter') {
      const hit = show ? items[active] : undefined
      if (hit) go(`/producto/${hit.slug}`)
      else if (value.trim()) go(`/?q=${encodeURIComponent(value.trim())}`)
    } else if (e.key === 'Escape') {
      setOpen(false)
    }
  }

  return (
    <div className="relative order-last w-full sm:order-none sm:max-w-xs sm:flex-1">
      <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted sm:left-3.5" aria-hidden />
      <input
        role="combobox" aria-expanded={show} aria-controls={listId} aria-autocomplete="list"
        aria-activedescendant={show && active >= 0 ? `${listId}-${active}` : undefined}
        aria-label="Buscar productos" placeholder="Buscar" value={value}
        onChange={(e) => { setValue(e.target.value); setOpen(true); setActive(-1) }}
        onFocus={() => setOpen(true)} onBlur={() => setOpen(false)} onKeyDown={onKeyDown}
        className="h-10 w-full rounded-full bg-sunken pl-9 pr-3 text-sm placeholder:text-muted focus:outline-none focus-visible:outline-2 sm:pl-10 sm:pr-4"
      />
      {show && (
        <ul id={listId} role="listbox" className="animate-rise fixed inset-x-4 top-[108px] z-40 overflow-hidden rounded-2xl border border-line bg-surface p-1.5 sm:absolute sm:inset-x-auto sm:left-0 sm:top-12 sm:w-80">
          {items.map((s, i) => (
            <li key={s.slug} id={`${listId}-${i}`} role="option" aria-selected={i === active}
              onMouseDown={(e) => e.preventDefault()} onMouseEnter={() => setActive(i)} onClick={() => go(`/producto/${s.slug}`)}
              className={`flex cursor-pointer items-center gap-3 rounded-xl p-2 ${i === active ? 'bg-sunken' : ''}`}>
              {s.images[0] && <img src={s.images[0]} alt="" className="size-11 rounded-lg object-cover" />}
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-medium">{s.name}</span>
                <span className="block text-xs text-muted">{s.brand}</span>
              </span>
              <span className="num text-xs">{money(s.min_price_cents)}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

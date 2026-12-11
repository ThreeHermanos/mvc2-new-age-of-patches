/* An ⓘ button that shows a longer explanation in a tooltip (on hover, on focus, or on a tap),
   so the panels stay short. */
import { useState, type ReactNode } from 'react';

export function Info({ children, label = 'More about this' }: { children: ReactNode; label?: string }) {
  const [open, setOpen] = useState(false);
  return <span className={'info' + (open ? ' open' : '')} onMouseLeave={() => setOpen(false)}>
    <button type="button" className="ib" aria-label={label} aria-expanded={open}
      onClick={e => { e.stopPropagation(); setOpen(!open); }} onKeyDown={e => { if (e.key === 'Escape') setOpen(false); }}>i</button>
    <span role="tooltip" className="tip">{children}</span>
  </span>;
}

/** tabs kept for next time under key */
export function useTab<T extends string>(key: string, tabs: readonly T[], def: T): [T, (t: T) => void] {
  const [t, setT] = useState<T>(() => { const s = localStorage.getItem(key) as T; return tabs.includes(s) ? s : def; });
  return [t, (n: T) => { setT(n); try { localStorage.setItem(key, n); } catch { /* private mode */ } }];
}

export function Tabs<T extends string>({ tabs, value, onChange, labels }: { tabs: readonly T[]; value: T; onChange: (t: T) => void; labels?: Partial<Record<T, ReactNode>> }) {
  return <div className="sidetabs" role="tablist">
    {tabs.map(t => <button type="button" role="tab" key={t} aria-selected={value === t} className={value === t ? 'on' : undefined}
      onClick={() => onChange(t)}>{labels?.[t] ?? t}</button>)}
  </div>;
}

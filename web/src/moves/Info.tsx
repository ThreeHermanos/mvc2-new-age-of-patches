/* An ⓘ button that shows a longer explanation in a tooltip (on hover, on focus, or on a tap),
   so the panels stay short. The tooltip is fixed to the window, not the panel it sits in, so
   a scrolling panel's edge never cuts it off: it opens below the button, or above when there
   is more room there, and is kept inside the window. */
import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react';

const GAP = 6, EDGE = 8, WIDTH = 320;

export function Info({ children, label = 'More about this' }: { children: ReactNode; label?: string }) {
  const [open, setOpen] = useState(false);
  const [at, setAt] = useState<CSSProperties>();
  const box = useRef<HTMLSpanElement>(null);
  const place = () => {
    const b = box.current?.getBoundingClientRect();
    if (!b) return;
    const vw = window.innerWidth, vh = window.innerHeight;
    const w = Math.min(WIDTH, vw * 0.8);
    const left = Math.max(EDGE, Math.min(b.left - 8, vw - w - EDGE));
    const below = vh - b.bottom - GAP - EDGE, above = b.top - GAP - EDGE;
    setAt(below >= 160 || below >= above
      ? { left, width: w, top: b.bottom + GAP, maxHeight: below }
      : { left, width: w, bottom: vh - b.top + GAP, maxHeight: above });
  };
  // keep it by its button while the page or a panel scrolls
  useEffect(() => {
    if (!at) return;
    window.addEventListener('scroll', place, true); window.addEventListener('resize', place);
    return () => { window.removeEventListener('scroll', place, true); window.removeEventListener('resize', place); };
  }, [at !== undefined]);
  return <span ref={box} className={'info' + (open ? ' open' : '')} onMouseEnter={place} onFocus={place}
    onMouseLeave={() => { setOpen(false); }}>
    <button type="button" className="ib" aria-label={label} aria-expanded={open}
      onClick={e => { e.stopPropagation(); place(); setOpen(!open); }} onKeyDown={e => { if (e.key === 'Escape') setOpen(false); }}>i</button>
    <span role="tooltip" className="tip" style={at}>{children}</span>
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

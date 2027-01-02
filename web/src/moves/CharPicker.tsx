/* The character picker: typing filters the list (any part of the name, ignoring case, spaces
   and dots: "mbis" finds M. Bison), arrows move, Enter or a click picks, Escape or leaving puts
   the current character back. An ARIA combobox. */
import { useMemo, useRef, useState, useLayoutEffect, type ReactNode } from 'react';

const norm = (t: string) => t.toLowerCase().replace(/[^a-z0-9]/g, '');

/** the name with the letters the typed text matched highlighted (punctuation in between is skipped) */
function marked(name: string, want: string): ReactNode {
  if (!want) return name;
  const keep: number[] = []; for (let k = 0; k < name.length; k++) if (/[a-z0-9]/i.test(name[k])) keep.push(k);
  const at = norm(name).indexOf(want); if (at < 0) return name;
  const from = keep[at], to = keep[at + want.length - 1] + 1;
  return <>{name.slice(0, from)}<mark>{name.slice(from, to)}</mark>{name.slice(to)}</>;
}

/** id: what its elements' ids start with, for a second picker on the page.
 *  steps: with the list closed, up and down pick the character before or after (Alt+Down opens the list) */
export function CharPicker({ id = 'ch', steps = false, chars, current, onPick }: { id?: string; steps?: boolean; chars: [number, string][]; current: number | null; onPick: (i: number) => void }) {
  const all = useMemo(() => [...chars].sort((a, b) => a[1].localeCompare(b[1])), [chars]);
  const name = (i: number | null) => (chars.find(c => c[0] === i) || [0, ''])[1];
  const [text, setText] = useState(name(current));
  const [open, setOpen] = useState(false);
  const [want, setWant] = useState('');
  const [act, setAct] = useState(-1);
  const inp = useRef<HTMLInputElement>(null), list = useRef<HTMLUListElement>(null);
  const fresh = useRef(false);

  // the box shows the character in use whenever the list is closed
  const [shownFor, setShownFor] = useState(current);
  if (shownFor !== current) { setShownFor(current); if (!open) setText(name(current)); }

  /* names starting with it first, then the rest that contain it */
  const shown = useMemo(() => all.filter(([, n]) => norm(n).includes(want))
    .sort((a, b) => +norm(b[1]).startsWith(want) - +norm(a[1]).startsWith(want)), [all, want]);

  const show = (filter: boolean, value = text) => {
    const w = filter ? norm(value) : '';
    const list = all.filter(([, n]) => norm(n).includes(w)).sort((a, b) => +norm(b[1]).startsWith(w) - +norm(a[1]).startsWith(w));
    setWant(w); setOpen(true);
    setAct(w ? (list.length ? 0 : -1) : list.findIndex(c => c[0] === current));
  };
  const close = () => { setOpen(false); setAct(-1); };
  const pick = (k: number) => {
    const c = shown[k]; close();
    if (!c) { setText(name(current)); return; }
    setText(c[1]); if (c[0] !== current) onPick(c[0]);
  };
  const step = (d: number) => {
    const c = all[(all.findIndex(c => c[0] === current) + d + all.length) % all.length]; if (!c) return;
    setText(c[1]); onPick(c[0]);
  };
  // the name stays selected after a pick, so typing starts a new one
  useLayoutEffect(() => { if (steps && document.activeElement === inp.current) inp.current?.select(); }, [current]);
  useLayoutEffect(() => {
    if (open && act >= 0) list.current?.querySelector(`#${id}${shown[act]?.[0]}`)?.scrollIntoView({ block: 'nearest' });
  }, [open, act, shown]);

  return <div className="combo">
    <label htmlFor={id + 'arq'}>Character</label>
    <span className="cbox">
      <input id={id + 'arq'} ref={inp} role="combobox" aria-autocomplete="list" aria-expanded={open} aria-controls={id + 'arlist'}
        aria-activedescendant={open && act >= 0 && shown[act] ? id + shown[act][0] : undefined}
        autoComplete="off" spellCheck={false} placeholder="Type a name…" title={steps ? '↑ ↓: previous or next character' : undefined} value={text}
        /* focusing selects the name, so typing replaces it; a click's mouseup would
           otherwise drop that selection and leave the caret at the end */
        onFocus={e => { e.target.select(); fresh.current = true; show(false); }}
        onMouseUp={e => { if (fresh.current) { e.preventDefault(); fresh.current = false; } }}
        onClick={() => { if (!open) show(false); }}
        onChange={e => { setText(e.target.value); show(true, e.target.value); }}
        onKeyDown={e => {
          if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
            e.preventDefault(); if (!open) { if (steps && !e.altKey) step(e.key === 'ArrowDown' ? 1 : -1); else show(false); return; }
            if (shown.length) setAct((act + (e.key === 'ArrowDown' ? 1 : -1) + shown.length) % shown.length);
          } else if (e.key === 'Enter') { if (open) { e.preventDefault(); pick(act); } }
          else if (e.key === 'Escape') { if (open) { e.preventDefault(); close(); setText(name(current)); requestAnimationFrame(() => inp.current?.select()); } }
          else if (e.key === 'Home' && open && e.ctrlKey) { e.preventDefault(); setAct(0); }
          else if (e.key === 'End' && open && e.ctrlKey) { e.preventDefault(); setAct(shown.length - 1); }
        }}
        onBlur={() => { close(); setText(name(current)); }} />
      <button type="button" className="cbtn" tabIndex={-1} aria-label="Show every character"
        onMouseDown={e => e.preventDefault()}
        onClick={() => { if (!open) { inp.current?.focus(); show(false); } else close(); }}>
        <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M6 9l6 6 6-6" /></svg>
      </button>
      {/* mousedown keeps the focus in the box, so blur doesn't close the list first */}
      <ul id={id + 'arlist'} ref={list} role="listbox" aria-label="Characters" hidden={!open} onMouseDown={e => e.preventDefault()}>
        {shown.length ? shown.map(([i, n], k) =>
          <li key={i} role="option" id={id + i} aria-selected={i === current} className={k === act ? 'act' : undefined}
            onClick={() => pick(k)}>{marked(n, want)}</li>)
          : <li className="none">No character matches</li>}
      </ul>
    </span>
  </div>;
}

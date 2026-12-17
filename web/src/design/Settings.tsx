/* The wake-up explorer's settings: a ⚙ button that opens its switches (True Reversals, the
   assist call, own or shared setups, the bad options), and beside it a short line of what is
   on, so the matrix shows which settings it reflects. Closes on a click outside or Escape. */
import { useEffect, useRef, useState, type ReactNode } from 'react';

/** the attacker's bad options, hidden unless the gear shows them: his mistimed setups, the options
 *  the data flags `bad` (a meaty that comes late, a throw before the defender can be thrown, a late
 *  empty tri-jump). The one place the rule lives: Explorer.tsx, Pairs.tsx and OwnExplorer.tsx all
 *  filter their columns with it */
export const shownOption = (o: { bad?: boolean }, showBad: boolean) => showBad || !o.bad;

/** one switch: hint, the words in the line beside the gear while it is on (none: not shown) */
export interface Setting { id: string; label: ReactNode; desc?: ReactNode; on: boolean; set: (on: boolean) => void; hint?: string; disabled?: boolean }

/** idle: the line beside the gear when no switch with a hint is on */
export function SettingsGear({ items, idle }: { items: Setting[]; idle: string }) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null), btn = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    const down = (e: PointerEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    const key = (e: KeyboardEvent) => { if (e.key === 'Escape') { setOpen(false); btn.current?.focus(); } };
    document.addEventListener('pointerdown', down);
    document.addEventListener('keydown', key);
    return () => { document.removeEventListener('pointerdown', down); document.removeEventListener('keydown', key); };
  }, [open]);
  const on = items.filter(s => s.on && s.hint).map(s => s.hint!);
  return <div className="ex-settings" ref={box}>
    <button type="button" ref={btn} className={'gear' + (open ? ' on' : '')} aria-haspopup="true" aria-expanded={open}
      aria-controls="ex-settings-menu" onClick={() => setOpen(o => !o)} title="Settings">
      <span aria-hidden="true">⚙</span> Settings{on.length > 0 && <i className="dot" aria-hidden="true" />}</button>
    <span className="ex-hint" aria-live="polite">{on.length ? on.join(' · ') : idle}</span>
    {open && <div className="gear-menu" id="ex-settings-menu" role="group" aria-label="Explorer settings">
      {items.map(s => <label key={s.id} className={'gear-item' + (s.disabled ? ' off' : '')}>
        <input type="checkbox" checked={s.on} disabled={s.disabled} onChange={e => s.set(e.target.checked)} />
        <span><b>{s.label}</b>{s.desc && <span className="sub">{s.desc}</span>}</span>
      </label>)}
    </div>}
  </div>;
}

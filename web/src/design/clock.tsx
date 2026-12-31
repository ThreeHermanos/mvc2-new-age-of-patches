/* How often the defender's option still works with frame skip: defclock.json (tests/autotest/def_clock.py), "attacker|defender" ->
   o: {"option|tr": the places of the game's clocks, of 8, on which it doesn't come out in time}
   c: {"setup|option|tr": [the places on which the cell goes worse for the defender, [[what happens, on which frame, on how many], ...]]},
   each with the best timing found. The attacker's presses are fitted to every place, so the misses are the defender's. */
import { useEffect, useState } from 'react';
import { Info } from './parts';

type Cell = [number, [string, number | null, number][]];
interface Pair { o: Record<string, number>; c: Record<string, Cell> }
let loaded: Promise<Record<string, Pair>> | null = null;
const PLACES = 8;
/** the success rate, from the places it misses on */
const pct = (missed: number) => `${Math.round((PLACES - missed) / PLACES * 100)}%`;

/** the pair's numbers, or null while they load or where the pair isn't measured */
export function useClock(att: string, def: string): Pair | null {
  const [all, setAll] = useState<Record<string, Pair> | null>(null);
  useEffect(() => {
    let live = true;
    (loaded ??= import('./defclock.json').then(m => (m.default ?? m) as unknown as Record<string, Pair>, () => ({}))).then(c => { if (live) setAll(c); });
    return () => { live = false; };
  }, []);
  return all?.[`${att}|${def}`] ?? null;
}

/** under an option's name; nothing for one that has no single press to time */
export function ClockTag({ of, d, tr }: { of: Pair | null; d: string; tr: boolean }) {
  const n = of?.o[`${d}|${+tr}`] ?? of?.o[`${d}|0`];
  if (n == null) return null;
  return <span className={'skip' + (n ? '' : ' none')} title={`With frame skip this option comes out on time ${pct(n)} of the time, with the best timing found`}>on time {pct(n)}</span>;
}

/** a picked cell's line, with the details behind its ⓘ */
export function ClockLine({ of, a, d, tr, dn, title }: { of: Pair | null; a: string; d: string; tr: boolean; dn: string; title: string }) {
  const c = of?.c[`${a}|${d}|${+tr}`] ?? (d.startsWith('up_') ? of?.c[`${a}|${d}|0`] : undefined);
  if (!c) return null;
  return <div className="skipline">With frame skip: works {pct(c[0])} <Info title={`Frame skip: ${title}`}>
    <p>At turbo the game plays two frames in every 4th picture. It doesn't read the pad for the second one. A press meant for that frame comes out late or not at all.</p>
    <p>There are {PLACES} places the clock can be in when {dn} gets up. The player can't see which one it is. {dn} presses at the same moment on all of them. The attacker's setup lands on time, or one frame late where no press gives the exact frame.</p>
    <p><b>{`The option works here on ${c[0] ? `${PLACES - c[0]} of the` : 'all'} ${PLACES}.`}</b></p>
    {c[1].length > 0 && <><p>On the others:</p><ul>{c[1].map(([w, f, n], k) => <li key={k}>{n} of {PLACES}: {dn} {w}{f != null && ` on frame ${f}`}</li>)}</ul></>}
    <p>This is the best timing found. Cells the option loses without frame skip have no number.</p>
  </Info></div>;
}

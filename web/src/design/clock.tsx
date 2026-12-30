/* How often frame skip makes a setup fail, said under its name: clock_measured.json (tests/autotest/setup_clock.py), "attacker|defender" ->
   {setup: [the places of the game's clocks it misses on, of 8, {what happens there: on how many}]}, with the best timing found. */
import { useEffect, useState } from 'react';
import { Info } from './parts';

type Row = [number, Record<string, number>];
type Clock = Record<string, Record<string, Row>>;
let loaded: Promise<Clock> | null = null;
const PLACES = 8;

/** the pair's setups, or null while they load or where the pair isn't measured */
export function useClock(att: string, def: string) {
  const [all, setAll] = useState<Clock | null>(null);
  useEffect(() => {
    let live = true;
    (loaded ??= import('./clock_measured.json').then(m => (m.default ?? m) as unknown as Clock, () => ({}))).then(c => { if (live) setAll(c); });
    return () => { live = false; };
  }, []);
  return all?.[`${att}|${def}`] ?? null;
}

const pct = (n: number) => `${Math.round(n / PLACES * 100)}%`;

/** under a setup's name in the heading; nothing for one that isn't measured, or a mistimed one */
export function ClockTag({ of, bad }: { of?: Row; bad?: boolean }) {
  if (!of || bad) return null;
  return <span className={'skip' + (of[0] ? '' : ' none')} title={`Frame skip makes this setup fail ${pct(of[0])} of the time, with the best timing found`}>fails {pct(of[0])}</span>;
}

/** the picked setup's line, with the details behind its ⓘ */
export function ClockLine({ of, bad, name }: { of?: Row; bad?: boolean; name: string }) {
  if (!of || bad) return null;
  const why = Object.entries(of[1]).sort((a, b) => b[1] - a[1]);
  return <span className="skipline">Frame skip: fails {pct(of[0])} <Info title={`Frame skip: ${name}`}>
    <p>At turbo the game plays two frames in every 4th picture. It doesn't read the pad for the second one. A press meant for that frame comes out late.</p>
    <p>There are {PLACES} places the clock can be in when the defender gets up. The player can't see which one it is. The setup was played on all of them with the same timing.</p>
    <p><b>{of[0] ? `It fails on ${of[0]} of the ${PLACES}.` : `It works on all ${PLACES}.`}</b></p>
    {why.length > 0 && <ul>{why.map(([w, n]) => <li key={w}>{n} of {PLACES}: {w}</li>)}</ul>}
    <p>This is the best timing found. Another timing can fail more often. The defender guards here and doesn't call an assist. Other options can change the number.</p>
  </Info></span>;
}

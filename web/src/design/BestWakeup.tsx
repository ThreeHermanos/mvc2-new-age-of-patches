/* The best wake-up options, from the all-pairs test results (best_wakeup.json, made by
   tests/autotest/wakeup_best.py): each defender against Magneto's setups, Magneto's setups over every
   defender, and each attacker's own setups against Ryu. Hidden while ALL_PAIRS is false: the
   section then reads Magneto against Ryu from the explorer's own matrix (engine.ts). */
import { useEffect, useMemo, useState } from 'react';
import { ATTACKS, DEFENCES, resolve, type Option } from './engine';
import { fallbackMoves, loadAll, type Loaded } from './frames';
import { Info } from './parts';

/** the all-pairs results: off, the section is Magneto against Ryu only (the all-pairs code and
 *  best_wakeup.json stay, for when the other pairs come back) */
const ALL_PAIRS = false;

type Ref = { a?: string; d?: string; name: string; m: boolean };
type Opt = { d: string; name: string; short: string; played: number; beatenBy: Ref[]; beats: Ref[]; even: number; taken: number; dealt: number };
type Def = { slug: string; name: string; safest: string; best: string; safestTR: string | null; bestTR: string | null; options: Opt[]; measured: number; cells: number };
type Setup = { a: string; name: string; short: string; M: number; N: number; R: number; lose: { d: string; name: string; chars: { c: string; m: boolean }[] }[] };
type Att = { slug: string; name: string; best: string; setups: { a: string; name: string; short: string; played: number; beats: Ref[]; loses: Ref[] }[]; measured: number; cells: number };
type Best = { summary: { defenders: number; attackers: number; cells: number; measured: number; safest: { d: string; name: string; n: number }[]; best: { d: string; name: string; n: number }[] };
  defenders: Def[]; magneto: Setup[]; attackers: Att[] };

let bundled: Promise<Best> | undefined;
const load = () => bundled ??= import('./best_wakeup.json').then(m => (m.default ?? m) as unknown as Best);

/** a list of names, a measured one marked */
const Names = ({ xs }: { xs: Ref[] }) => xs.length ? <>{xs.map((x, i) => <span key={i}>{i ? ', ' : ''}{x.name}{x.m && <sup className="meas-mark" title="measured in the game">m</sup>}</span>)}</> : <span className="dim">none</span>;

const opt = (D: Def, id: string | null) => D.options.find(o => o.d === id);

/** the options by their common names (each character's own carry its move) */
const GEN: Record<string, string> = { sg: 'holding ← (stand guard)', cg: 'holding ↙ (crouch guard)', xg: 'holding → (cross-up guard)', ub: 'holding ↖ (guard or jump back)',
  nj: 'jumping ↑', fj: 'jumping ↗', tech: 'holding → and mashing HP (tech)', pb: 'the push block', srk: 'the reversal', 'srk TR': 'the reversal with True Reversals',
  mash: 'mashing a fast normal', roll: 'Ryu\'s roll' };
const gen = (d: string, nm: string) => GEN[d] ?? nm;
const cap = (t: string) => t[0].toUpperCase() + t.slice(1);

/** over every defender, how often each setup beats (or is beaten by) option d: the most common first */
function tally(B: Best, d: string, k: 'beatenBy' | 'beats', min = 1) {
  const n = new Map<string, number>();
  for (const D of B.defenders) for (const r of opt(D, d)?.[k] ?? []) n.set(r.name, (n.get(r.name) ?? 0) + 1);
  return [...n].filter(([, v]) => v >= min).sort((x, y) => y[1] - x[1]).map(([nm, v]) => `${nm} (${v})`).join(', ');
}

function OptCell({ o }: { o: Opt | undefined }) {
  if (!o) return <td>–</td>;
  return <td><b>{o.short}</b> <span className="dim">beaten by {o.beatenBy.length} of {o.played}, beats {o.beats.length}</span></td>;
}

export function BestWakeup() {
  return ALL_PAIRS ? <AllPairsBest /> : <RyuBest />;
}

type Tally = { d: Option; lose: Option[]; win: Option[]; even: number };
const shorts = (xs: Option[]) => xs.length ? xs.map(x => x.short).join(', ') : <span className="dim">none</span>;
/** fewest setups that beat it, then most it beats */
const safest = (T: Tally[]) => [...T].sort((x, y) => x.lose.length - y.lose.length || y.win.length - x.win.length)[0];
/** most setups it beats, then fewest that beat it */
const rewarded = (T: Tally[]) => [...T].sort((x, y) => y.win.length - x.win.length || x.lose.length - y.lose.length)[0];

/** Magneto against Ryu: each of Ryu's options over Magneto's on-time setups, as the explorer's
 *  matrix has them (its first step, without the assist call), with and without True Reversals */
function RyuBest() {
  const [L, setL] = useState<Loaded | null>(null);
  useEffect(() => { loadAll().then(setL, () => undefined); }, []);
  const F = L?.moves ?? fallbackMoves();
  const setups = ATTACKS.filter(a => !a.bad);
  const T = useMemo(() => [false, true].map(tr => DEFENCES.map(d => {
    const v = setups.map(a => ({ a, s: resolve(a, d, { tr, F }).side }));
    return { d, lose: v.filter(x => x.s === 'M').map(x => x.a), win: v.filter(x => x.s === 'R').map(x => x.a), even: v.filter(x => x.s === 'N').length };
  })), [F]);
  const [off, on] = T, sOff = safest(off), bOff = rewarded(off), sOn = safest(on), bOn = rewarded(on);
  const unbeaten = setups.filter(a => off.every(t => !t.win.includes(a)));
  return <>
    <p>From the <a href="#explorer">wake-up explorer</a>'s matrix, Magneto against Ryu. Each of Ryu's options is set against
      Magneto's {setups.length} on-time setups (the first step, without the assist call).{' '}
      <Info title="Reading this table" label="details">
        <p><b>Beaten by</b> lists the setups that leave Magneto ahead (a hit, a throw or a punish). <b>Beats</b> lists the ones that
          leave Ryu ahead. <b>Even</b> counts the rest, where nobody is hit.</p>
        <p>The safest option is beaten by the fewest setups. The best rewarded beats the most. The mistimed setups are left out.</p>
      </Info></p>
    <ul>
      <li><b>Safest:</b> {sOff.d.name}, beaten by {sOff.lose.length} of {setups.length}{sOff.lose.length ? <> ({shorts(sOff.lose)})</> : ''}.
        {sOn.d.id !== sOff.d.id && <> With True Reversals, {sOn.d.name}, beaten by {sOn.lose.length}.</>}</li>
      <li><b>Best rewarded:</b> {bOff.d.name}, beating {bOff.win.length} ({shorts(bOff.win)}).
        {bOn.d.id !== bOff.d.id || bOn.win.length !== bOff.win.length ? <> With True Reversals, {bOn.d.id === bOff.d.id ? 'it beats' : <>{bOn.d.name}, beating</>} {bOn.win.length} ({shorts(bOn.win)}).</> : ''}</li>
      <li><b>Magneto:</b> {unbeaten.length ? <>no option of Ryu's beats {shorts(unbeaten)}.</> : 'every setup loses to at least one of Ryu\'s options.'}</li>
    </ul>
    <div className="chart-scroll"><table className="grid best">
      <thead><tr><th>Ryu's option</th><th>Beaten by</th><th>Beats</th><th className="num">Even</th><th>With True Reversals</th></tr></thead>
      <tbody>{off.map((t, i) => { const u = on[i], same = u.lose.length === t.lose.length && u.win.length === t.win.length;
        return <tr key={t.d.id} className={t.d.id === sOff.d.id || t.d.id === bOff.d.id ? 'pick' : ''}><th>{t.d.name}</th>
          <td>{shorts(t.lose)}</td><td>{shorts(t.win)}</td><td className="num">{t.even}</td>
          <td>{same ? <span className="dim">same</span> : <>beaten by {u.lose.length}, beats {u.win.length}</>}</td></tr>; })}</tbody></table></div>
  </>;
}

function AllPairsBest() {
  const [B, setB] = useState<Best | null>(null);
  useEffect(() => { load().then(setB); }, []);
  if (!B) return <p className="dim">Loading the test results…</p>;
  const S = B.summary, safe = S.safest[0], best = S.best.slice(0, 2);
  const nTR = B.defenders.filter(d => d.bestTR).length, nTRs = B.defenders.filter(d => d.safestTR).length;
  const tjf = B.magneto[0], losers = B.magneto.filter(g => g.R > 9).sort((x, y) => y.R - x.R);
  return <>
    <p>The all-pairs test results: {S.cells.toLocaleString()} cells played in the game, {S.measured.toLocaleString()} with a measured
      verdict (<sup className="meas-mark">m</sup>). <Info title="Reading these results" label="details">
        <p>Every cell was played and passed in the game. {S.measured.toLocaleString()} of the {S.cells.toLocaleString()} carry a measured
          verdict, marked <sup className="meas-mark">m</sup> in the lists.</p>
        <p><b>Beaten by</b> counts the setups that leave the attacker ahead (a hit, a throw or a punish); <b>beats</b>, the ones that
          leave the defender ahead. Damage is summed over the setups.</p>
      </Info></p>
    <ul>
      <li><b>Safest:</b> {cap(gen(safe.d, safe.name))} for {safe.n} of {S.defenders} characters. It guards standing and jumps out of throws:
        it beats nothing and loses only to {tally(B, safe.d, 'beatenBy', 3)} (characters each beats it for).
        The rest: {S.safest.slice(1).map(s => `${gen(s.d, s.name)} (${s.n})`).join(', ')}.</li>
      <li><b>Best rewarded:</b> {best.map(b => `${gen(b.d, b.name)} for ${b.n}`).join(', ')}.
        {best.map(b => ` ${cap(gen(b.d, b.name))} beats ${tally(B, b.d, 'beats', 3)}.`).join('')} Both lose to on-time meaties
        and the tri-jump. With True Reversals an invincible reversal is the best rewarded for {nTR} characters and the safest for {nTRs}.</li>
      <li><b>Magneto:</b> {tjf.name} beats {tjf.M} of {tjf.M + tjf.N + tjf.R} options and loses to none. Most often beaten:
        {' '}{losers.map(g => `${g.name} (${g.R})`).join(', ')}. The tech and a mashed normal beat the frame-1 throw and the late meaty;
        a push block or a mashed normal beats s.LP. {B.magneto.filter(g => g.lose.some(l => l.d === 'srk')).length} setups lose to
        the reversals of {[...new Set(B.magneto.flatMap(g => g.lose.filter(l => l.d === 'srk').flatMap(l => l.chars.map(c => c.c))))].join(' and ')}.</li>
    </ul>

    <h4>Each defender against Magneto</h4>
    <p className="dim">Open a character: per option, the setups that beat it and the ones it beats.</p>
    <div className="chart-scroll"><table className="grid best">
      <thead><tr><th>Defender</th><th>Safest</th><th>Best rewarded</th><th>With True Reversals</th></tr></thead>
      <tbody>{B.defenders.map(D => <DefRow key={D.slug} D={D} />)}</tbody></table></div>

    <h4>Magneto's setups over every defender</h4>
    <div className="chart-scroll"><table className="grid best">
      <thead><tr><th>Setup</th><th className="num">Beats</th><th className="num">Even</th><th className="num">Loses</th><th>Loses to</th></tr></thead>
      <tbody>{B.magneto.map(g => <tr key={g.a}><th>{g.name}</th><td className="num">{g.M}</td><td className="num">{g.N}</td><td className="num">{g.R}</td>
        <td>{g.lose.length ? g.lose.map(l => <div key={l.d}><b>{l.name}</b> ({l.chars.length}): <Names xs={l.chars.map(c => ({ name: c.c, m: c.m }))} /></div>) : <span className="dim">nothing</span>}</td></tr>)}</tbody></table></div>

    <h4>Each attacker's own setups against Ryu</h4>
    <p className="dim">Best setup: the best balance of Ryu's options beaten against options lost to. Open a character for every setup.</p>
    <div className="chart-scroll"><table className="grid best">
      <thead><tr><th>Attacker</th><th>Best setup</th><th>Beats</th><th>Loses to</th></tr></thead>
      <tbody>{B.attackers.map(A => <AttRow key={A.slug} A={A} />)}</tbody></table></div>
  </>;
}

function DefRow({ D }: { D: Def }) {
  const [open, setOpen] = useState(false);
  const tr = [D.safestTR && `safest ${opt(D, D.safestTR)?.short}`, D.bestTR && `best ${opt(D, D.bestTR)?.short}`].filter(Boolean).join(', ');
  return <>
    <tr className="best-row" onClick={() => setOpen(!open)}><th>{open ? '▾' : '▸'} {D.name}</th><OptCell o={opt(D, D.safest)} /><OptCell o={opt(D, D.best)} /><td>{tr || <span className="dim">same</span>}</td></tr>
    {open && <tr><td colSpan={4}><table className="grid best-inner">
      <thead><tr><th>Option</th><th>Beaten by</th><th>Beats</th><th className="num">Even</th><th className="num">Taken</th><th className="num">Dealt</th></tr></thead>
      <tbody>{D.options.map(o => <tr key={o.d} className={o.d === D.safest || o.d === D.best ? 'pick' : ''}><th>{o.name}</th>
        <td><Names xs={o.beatenBy} /></td><td><Names xs={o.beats} /></td><td className="num">{o.even}</td><td className="num">{o.taken}</td><td className="num">{o.dealt}</td></tr>)}</tbody>
    </table></td></tr>}
  </>;
}

function AttRow({ A }: { A: Att }) {
  const [open, setOpen] = useState(false);
  const s = A.setups.find(x => x.a === A.best)!;
  return <>
    <tr className="best-row" onClick={() => setOpen(!open)}><th>{open ? '▾' : '▸'} {A.name}</th><td><b>{s.name}</b></td>
      <td>{s.beats.length} of {s.played}</td><td><Names xs={s.loses} /></td></tr>
    {open && <tr><td colSpan={4}><table className="grid best-inner">
      <thead><tr><th>Setup</th><th>Beats</th><th>Loses to</th></tr></thead>
      <tbody>{A.setups.map(x => <tr key={x.a} className={x.a === A.best ? 'pick' : ''}><th>{x.name}</th><td><Names xs={x.beats} /></td><td><Names xs={x.loses} /></td></tr>)}</tbody>
    </table></td></tr>}
  </>;
}

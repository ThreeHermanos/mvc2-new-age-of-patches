/* The second step after a blocked light wake-up attack of Magneto's (meaty cr.LK, s.LP, both
   tri-jumps): what each of his next choices does against each of Ryu's, measured in Flycast
   (tests/autotest/test_wakeup2.py, collected into wakeup2.json by wakeup2_results.py), and the
   sub-game that makes: what Magneto can count on with his best mix whatever Ryu does. A light
   that hits decides its cell (the chain combos), so only a blocked light has a second step.
   The explorer's cell shows the sub-game's verdict (subVerdict); picking it opens the
   sub-matrix over the main matrix (SecondOverlay). */
import { useEffect, useRef, useState } from 'react';
import type { Loaded } from './frames';
import { Info } from './parts';
import { corridorHits, secondScene } from './second';

type Cell ={ k: string; side: 'M' | 'R' | 'N'; at: number | null; combo?: boolean | null; adv: number | null;
  free: { ryu: number | null; magneto: number | null } | null; blocks?: number[]; dmg: { ryu: number; magneto: number; captain?: number }; score: number;
  /** with the call: the frame Captain Commando's Corridor started (none: he left) */
  corridor?: number | null;
  /** with the call: what the Corridor did (wakeup2_results.py corridor_fate): hit or block Magneto, whiff,
   *  stopped (Captain hit before it was active), leave (it never started); at: that frame */
  cap?: { start: number | null; fate: 'hit' | 'block' | 'whiff' | 'stopped' | 'leave'; at: number | null } };
type Game = { value: number; mag: Record<string, number>; ryu: Record<string, number>; mag_dominant: string[]; ryu_dominant: string[]; ryu_safe: string[] };
type State = { a: string; d: string; call?: boolean; mags?: string[]; contact: number; free: { ryu: number; magneto: number };
  cells: Record<string, Record<string, Cell>>; complete: boolean; game: Game | null };
export type SecondData = { mag: Record<string, { name: string; height: string; strength: string }>; ryu: Record<string, string>; states: Record<string, State> };
export type SecondCell = Cell;
export type SecondState = State;

let bundled: Promise<SecondData> | undefined;
const load = () => bundled ??= import('./wakeup2.json').then(m => (m.default ?? m) as unknown as SecondData);

/** the measured second steps, once loaded */
export function useSecondData() {
  const [D, setD] = useState<SecondData | null>(null);
  useEffect(() => { load().then(setD, () => setD(null)); }, []);
  return D;
}

/** the explorer's cells where Ryu blocks one of the measured lights, the same way (standing or
 *  crouching) */
const STATE_OF: Record<string, Record<string, string>> = {
  meaty: { cg: 'meaty_blk' },
  slp: { sg: 'slp_blk', ub: 'slp_blk' },
  tjf: { sg: 'tjf_blk', ub: 'tjf_blk' },
  tjx: { xg: 'tjx_blk', fj: 'tjx_blk' },
};
/** with Ryu's assist call, the same block with Captain Commando on his way in: state '<id>+call' */
export const secondState = (a: string, d: string, call = false) => { const st = STATE_OF[a]?.[d]; return st ? (call ? st + '+call' : st) : null; };

/** Ryu's answers, short enough for a cell */
const RYU_SHORT: Record<string, string> = { cg: 'crouch guard', sg: 'stand guard', ub: 'jump back', mash: 'jab', thr: 'throw', srk: 'SRK', pb: 'push block' };

const fmt = (n: number) => (n > 0 ? '+' : '') + n;
const pct = (p: number) => `${Math.round(p * 100)}%`;
const list = (xs: string[]) => xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}`;

export type SubVerdict = { side: 'M' | 'R' | 'N'; head: string; tail: string; text: string };

/** the sub-game's result, for the parent cell (head, tail) and in words (text) */
export function subVerdict(D: SecondData, st: string): SubVerdict | null {
  const G = D.states[st]?.game;
  if (!G) return null;
  if (G.mag_dominant.length) return { side: 'M', head: 'Magneto', tail: G.mag_dominant.length === 1 ? '1 follow-up beats all' : `${G.mag_dominant.length} follow-ups beat all`,
    text: `Magneto wins outright: ${list(G.mag_dominant.map(m => D.mag[m].name))} each beat every answer.` };
  if (G.ryu_dominant.length) return { side: 'R', head: 'Ryu', tail: `${G.ryu_dominant.map(r => RYU_SHORT[r] ?? r).join(', ')} beats all`,
    text: `Ryu wins outright: ${list(G.ryu_dominant.map(r => D.ryu[r]))} beats every follow-up.` };
  if (G.ryu_safe.length) return { side: 'N', head: 'even', tail: `${G.ryu_safe.map(r => RYU_SHORT[r] ?? r).join(', ')} safe`,
    text: `Even: Ryu has a safe answer, ${list(G.ryu_safe.map(r => D.ryu[r]))}; nothing Magneto does lands on it.` };
  const side = G.value > 0.05 ? 'M' : G.value < -0.05 ? 'R' : 'N';
  return { side, head: 'a guess', tail: `Magneto ${fmt(Math.round(G.value * 100))} in 100`,
    text: `A guess: Magneto's best mix wins ${fmt(Math.round(G.value * 100))} in 100 on balance.` };
}

/** Magneto hit by Captain Commando's Corridor, not by Ryu */
const byCorridor = corridorHits;

function short(c: Cell) {
  if (byCorridor(c)) return 'Corridor hits';
  if (c.k === 'mblocked' && c.cap?.fate === 'block') return 'blocks Corridor';
  switch (c.k) {
    case 'hitR': return c.combo ? 'combo' : 'hits';
    case 'thrR': return 'throws';
    case 'hitM': return 'Ryu hits';
    case 'thrM': return 'Ryu throws';
    case 'tech': return 'tech';
    case 'blocked': return c.adv == null ? 'blocked' : `blocked ${fmt(c.adv)}`;
    case 'mblocked': return 'Ryu blocked';
    case 'hitC': return 'hits Captain';
    default: return '—';
  }
}

/** with the call, what Captain Commando's Corridor did, where the cell's own sentence doesn't say */
function capNote(c: Cell, call: boolean) {
  if (!call || byCorridor(c)) return '';
  const f = c.cap;
  if (!f) return ' What Captain Commando\'s Corridor did isn\'t measured for this cell.';
  switch (f.fate) {
    case 'hit': return ` Captain Commando's Corridor then hits Magneto on frame ${f.at}.`;
    case 'block': return c.k === 'mblocked' ? '' : ` Magneto blocks Captain Commando's Corridor on frame ${f.at}.`;
    case 'whiff': return ` Captain Commando's Corridor touches no one.`;
    case 'stopped': return ` Captain Commando is hit before his Corridor is active.`;
    case 'leave': return ` Captain Commando leaves without attacking: Ryu was hit or thrown before he landed.`;
  }
}

function sentence(c: Cell, mag: string, ryu: string, call = false) {
  return cellSentence(c, mag, ryu, call) + capNote(c, call);
}

function cellSentence(c: Cell, mag: string, ryu: string, call: boolean) {
  const at = c.at != null ? ` on frame ${c.at}` : '';
  const after = c.adv == null ? '' : c.adv === 0 ? ' Afterwards both are free on the same frame.'
    : ` Afterwards ${c.adv > 0 ? 'Magneto' : 'Ryu'} is free first, by ${Math.abs(c.adv)}.`;
  if (byCorridor(c)) return `Captain Commando's Corridor hits Magneto${at} (${c.dmg.magneto} damage).${after}`;
  if (call && c.k === 'mblocked' && c.cap?.fate === 'block') return `Nothing lands on either side: Magneto blocks Captain Commando's Corridor on frame ${c.cap.at}.${after}`;
  switch (c.k) {
    case 'hitR': return `Magneto's ${mag} hits${at}${c.combo ? ', before Ryu was free again: a combo' : ''} (${c.dmg.ryu} damage to Ryu in all).${after}`;
    case 'thrR': return `Magneto throws Ryu${at} (${c.dmg.ryu} damage).`;
    case 'hitM': return `Ryu's ${ryu} hits Magneto${at} (${c.dmg.magneto} damage).${after}`;
    case 'thrM': return `Ryu throws Magneto${at} (${c.dmg.magneto} damage).`;
    case 'tech': return `A throw is broken${at}: both are knocked apart.`;
    case 'blocked': return `Ryu blocks${c.blocks?.length ? ` (frame ${c.blocks.join(', ')})` : ''} and nothing else lands.${after}`;
    case 'mblocked': return `Magneto blocks Ryu's ${ryu} and nothing lands.${after}`;
    case 'hitC': return `Magneto's ${mag} hits Captain Commando${at}, who can't guard as an assist (${c.dmg.captain ?? 0} damage to him${c.dmg.ryu ? `, ${c.dmg.ryu} to Ryu` : ''}).${after}`;
    default: return `Nothing lands.${after}`;
  }
}

/** the sub-matrix of one blocked light, laid over the explorer's matrix; a picked cell plays
 *  in the explorer's own scene player, beside it (secondSceneOf) */
export function SecondOverlay({ D, st, title, onClose, pick, setPick }: { D: SecondData; st: string; title: string; onClose: () => void;
  pick: [string, string] | null; setPick: (p: [string, string]) => void }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => { box.current?.focus(); }, [st]);
  useEffect(() => {
    // Escape closes it, unless an ⓘ dialog over it takes the Escape
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape' && !document.querySelector('dialog[open]')) { e.preventDefault(); onClose(); } };
    document.addEventListener('keydown', esc);
    return () => document.removeEventListener('keydown', esc);
  }, [onClose]);
  const S = D.states[st];
  const V = subVerdict(D, st);
  const mags = S?.mags ?? Object.keys(D.mag).filter(m => S?.cells[m]), ryus = Object.keys(D.ryu);
  const G = S?.game;
  const names = (o: Record<string, number>, of: (k: string) => string) => Object.entries(o).sort((x, y) => y[1] - x[1]).map(([k, p]) => `${of(k)} ${pct(p)}`).join(', ');
  const sel = S && pick && S.cells[pick[0]]?.[pick[1]];
  return <div className="second-ov" role="dialog" aria-label={`The second step: ${title}`} tabIndex={-1} ref={box}>
    <div className="ov-head">
      <h4>The second step <span className="sub">{title}, after the block</span></h4>
      <button type="button" className="ov-close" onClick={onClose} aria-label="Close the second step (Esc)" title="Close (Esc)">✕</button>
    </div>
    {!S || !Object.keys(S.cells).length ? <p className="sub">Not measured.</p> : <>
    <p className="sub">Both choose again once the light is blocked. Without a second attack Ryu is free on frame {S.free.ryu} and
      Magneto on {S.free.magneto}. Every cell is measured in Flycast.
      {S.call && <> Captain Commando lands on frame 23; his Corridor reaches Magneto on 37 unless Ryu is hit or thrown first.</>}
      <Info title="How the second step is played">
        <p>Magneto's attacks {['meaty', 'slp'].includes(S.a)
          ? 'are chained into the light (a light chains into a medium, the same button again, or a heavy, on hit or block; a medium or heavy chains into nothing)'
          : `start as he lands, on frame ${S.free.magneto}; a medium only comes from a chain, so those are a light and its chain`}.</p>
        {S.call && <p>Ryu called Captain Commando as he got up: he lands between them on frame 23. An assist can't guard, so
          Magneto's last options go after him instead.</p>}
        <p>A cell scores who is hit or thrown first after the light. Who is free first afterwards (+ Magneto) is in each cell,
          not in the verdict.</p>
      </Info></p>
    {V && <div className={'verdict ' + V.side}>{V.text}</div>}
    <div className="ov-body">
      <div className="ov-table">
        <table className="mx sub2">
          <thead><tr><th>Ryu ↓ / Magneto →</th>{mags.map(m => <th key={m} title={`${D.mag[m].height}${D.mag[m].strength ? ', ' + D.mag[m].strength : ''}`}>{D.mag[m].name}</th>)}</tr></thead>
          <tbody>{ryus.map(r => <tr key={r}><th>{D.ryu[r]}</th>{mags.map(m => {
            const c = S.cells[m]?.[r];
            if (!c) return <td key={m} className="na">·</td>;
            const on = pick && pick[0] === m && pick[1] === r;
            return <td key={m} className={c.side + (on ? ' sel' : '')} role="button" tabIndex={0} onClick={() => setPick([m, r])}
              onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setPick([m, r]); } }}
              title={sentence(c, D.mag[m].name, D.ryu[r], !!S.call)}>{short(c)}</td>;
          })}</tr>)}</tbody>
        </table>
        <p className="pick2">{sel && pick
          ? <><b>{D.ryu[pick[1]]}</b> against <b>{D.mag[pick[0]].name}</b>: {sentence(sel, D.mag[pick[0]].name, D.ryu[pick[1]], !!S.call)}</>
          : <span className="sub">Pick a cell to read it and play it beside.</span>}</p>
      </div>
      <div className="ov-text">
        {G && !G.mag_dominant.length && <ul className="why">{ryus.map(r => {
          const beats = mags.filter(m => S.cells[m]?.[r]?.score > 0), loses = mags.filter(m => S.cells[m]?.[r]?.score < 0);
          return <li key={r}><b>{D.ryu[r]}</b>: {beats.length ? <>loses to {list(beats.map(m => D.mag[m].name))}</> : 'loses to nothing'}{loses.length ? <>; beats {list(loses.map(m => D.mag[m].name))}</> : ''}.</li>;
        })}</ul>}
        {G && !G.mag_dominant.length && !G.ryu_dominant.length && !G.ryu_safe.length && <p className="sub">Best mixes (each side's mix that the other can't exploit): Magneto {names(G.mag, k => D.mag[k].name)}; Ryu {names(G.ryu, k => D.ryu[k])}.</p>}
      </div>
    </div>
    </>}
  </div>;
}

/** a picked sub-cell's scene for the explorer's player, or null without the sprites */
export function secondSceneOf(D: SecondData, st: string, m: string, r: string, L: Loaded | null) {
  return L && Object.keys(L.chars).length >= 2 && D.states[st]?.cells[m]?.[r] ? secondScene(D, st, m, r, L) : null;
}

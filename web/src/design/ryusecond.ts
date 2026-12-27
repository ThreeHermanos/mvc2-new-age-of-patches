/* Magneto against Ryu, after a hit: the follow-ups played from the real knockdown (docs/wakeup/magneto_ryu_2.js, made by
   tests/autotest/second_scenes.py as for every other defender), beside the ones wakeup2.json has. The two air combos into the
   slam join each measured state; the "↑ on frame 1, then a move" rows, which wakeup2.json hasn't, take all of theirs from here.
   Each follow-up kept Ryu in hit stun from the first hit to the last, so one answer (he holds ↙) stands for them all.
   With Captain Commando called the same comes from docs/wakeup/magneto_ryu_2_call.js. The snapback joins every state it combos from, and
   the cr.HP launcher's cells (a hit confirm, whose combo is their first step) have the air combo and the snapback as their second. */
import { snapName, stateOf, type Second } from './OwnSecond';
import { kindOf, type SecondCell, type SecondData, type SecondState } from './SecondStep';
import type { PairScene } from './pairscene';
import { tracedPlay } from './traced';

type Casts = Parameters<typeof tracedPlay>[2];
/** a follow-up's name in the recordings, by its name here */
const RECORDED: Record<string, string> = { pslam: 'pslam', launch: 'launch', psy: 'psj', crhp: 'crhp', crhk: 'crhk', pfu: 'pfu', rair: 'air', rsnap: 'snap' };
/** the ones the measured states don't have */
const SLAMS = ['pslam', 'launch', 'rsnap'];
/** his light still out, which the follow-ups chain to */
const CHAINS = new Set(['meaty', 'slp', 'late']);
/** the jumps that guard are hit on the same frame as the plain ones, before either can guard */
const PLAIN: Record<string, string> = { cnj: 'nj', cfj: 'fj' };
/** the state's key for the rows only the recordings have */
const OWN = 'rec_';
const ANSWER = 'cg';

const recorded = (T: Second | null, a: string, d: string, tr: boolean) => { const k = stateOf(T, a, PLAIN[d] ?? d, tr); return k && T!.states[k].k === 'hit' ? k : null; };
const nameOf = (a: string, m: string, route?: string) => {
  // (as wakeup2.json words them)
  if (m === 'rsnap') return route === 'psysnap' ? `Psylocke (A1), ${CHAINS.has(a) ? 'cr.MK chained' : 'cr.LK → cr.MK'}, snapback` : snapName(a, route)[0].replace(' (1 bar)', '');
  const c = CHAINS.has(a), psy = `Psylocke (A1), ${c ? 'cr.MK chained' : 'cr.LK → cr.MK'}, super jump`;
  return ({ pslam: `${psy}, air combo into the slam`, launch: `cr.HP launcher${c ? ', chained' : ''}, air combo into the slam`, psy: `${psy} j.LK`,
    crhp: `cr.HP launcher${c ? ', chained' : ''}`, crhk: `cr.HK${c ? ', chained' : ''}`, pfu: 'dash cr.LK as Ryu lands', rair: 'super jump, air combo into the slam' } as Record<string, string>)[m];
};
const rowOf = (T: Second, k: string, m: string): Record<string, SecondCell> | null => {
  const c = T.states[k].cells[RECORDED[m]]?.[ANSWER];
  return c?.combo ? { [ANSWER]: { ...c, cap: c.cap && { ...c.cap, start: null }, cap_damage: c.dmg.captain || undefined, adv: null, free: null } } : null;
};

/** the measured second steps with the recorded follow-ups added; a follow-up joins a state only where it combos in every cell the state stands for */
export function withRecorded(D: SecondData, T: Second | null, call = false): SecondData {
  if (!T) return D;
  const states: Record<string, SecondState> = { ...D.states };
  for (const [st, S] of Object.entries(D.states)) {
    if (S.kind !== 'hit' || !!S.call !== call) continue;
    const keys = (S.covers ?? []).filter(c => !/^roll/.test(c)).map(c => recorded(T, S.a, c.replace(/T$/, ''), c.endsWith('T')));
    if (!keys.length || keys.some(k => !k)) continue;
    // (a measured route into a snapback of the same kind stays the one shown)
    const had = Object.entries(S.cells).filter(([, row]) => Object.values(row).every(c => c.combo)).map(([m, row]) => kindOf(S.names?.[m] ?? D.mag[m]?.name ?? '', Object.values(row)[0]));
    const add = SLAMS.filter(m => keys.every(k => rowOf(T, k!, m)) && (m !== 'rsnap' || !had.includes(kindOf('snapback', rowOf(T, keys[0]!, m)![ANSWER]))));
    // (with a recorded double snapback whose follow-up on the assist was played, the measured ones without it leave the list)
    const dbl = add.includes('rsnap') && kindOf('snapback', rowOf(T, keys[0]!, 'rsnap')![ANSWER]) === 'double';
    const old = (S.mags ?? Object.keys(S.cells)).filter(m => !(dbl && Object.values(S.cells[m] ?? {}).some(c => c.hb?.by === 'snap' && c.hb.fu == null)));
    if (add.length) states[st] = { ...S, mags: [...add, ...old], names: { ...S.names, ...Object.fromEntries(add.map(m => [m, nameOf(S.a, m, T.states[keys[0]!].cells.snap?.[ANSWER]?.snap)])) },
      cells: { ...S.cells, ...Object.fromEntries(add.map(m => [m, rowOf(T, keys[0]!, m)!])) } };
  }
  for (const [k, R] of Object.entries(T.states)) {
    // (the launcher's cells: every row, for the measured data has no combo of theirs)
    const covers = R.k === 'hit' ? R.covers.filter(c => R.a === 'crhp' || c.startsWith('up_')).map(c => c.split('|')) : [];
    const mags = Object.keys(RECORDED).filter(m => rowOf(T, k, m));
    if (!covers.length || !mags.length) continue;
    const all = Object.fromEntries(mags.map(m => [m, 1 / mags.length]));
    // (an "↑, then a move" row is the same with True Reversals on; the others name their own)
    const own = (c: string[]) => c[0].startsWith('up_') ? [c[0], c[0] + 'T'] : [c[0] + (c[1] === '1' ? 'T' : '')];
    states[OWN + k + (call ? '+call' : '')] = { a: R.a, d: covers[0][0], kind: 'hit', ...(call ? { call } : {}), ...(R.a === 'crhp' ? { confirm: true } : {}), covers: [...new Set(covers.flatMap(own))], contact: R.at, free: { ryu: R.free.ryu ?? R.at, magneto: R.free.magneto ?? R.at }, complete: true,
      mags, ryus: [ANSWER], names: Object.fromEntries(mags.map(m => [m, nameOf(R.a, m, R.cells.snap?.[ANSWER]?.snap)])), cells: Object.fromEntries(mags.map(m => [m, rowOf(T, k, m)!])),
      game: { value: 1, mag: all, ryu: { [ANSWER]: 1 }, mag_dominant: mags, ryu_dominant: [], ryu_safe: [] } };
  }
  const mag = { ...D.mag };
  for (const m of [...SLAMS, 'rair']) mag[m] = { name: nameOf('', m), height: '', strength: '' };
  return { ...D, mag, states };
}

/** whether state st plays m from its recording */
export const isRecorded = (st: string, m: string) => SLAMS.includes(m) || st.startsWith(OWN);

/** a recorded follow-up in the picked cell, its first step in the same recording */
export function recordedSecond(T: Second | null, a: string, d: string, tr: boolean, m: string, said: string, casts: Casts): (PairScene & { rows: [] }) | null {
  const k = recorded(T, a, d, tr), c = k && T!.states[k].cells[RECORDED[m]]?.[ANSWER], P = c && tracedPlay(T!, `${k}|${RECORDED[m]}|${ANSWER}`, casts);
  if (!P) return null;
  return { ...P.S, rows: [], labels: [{ at: 0, n: P.S.free - 1, text: 'Ryu gets up: he can\'t be hit or thrown.' }, { at: Math.max(P.S.free, P.at(c.at ?? 1)), n: 60, text: said }] };
}

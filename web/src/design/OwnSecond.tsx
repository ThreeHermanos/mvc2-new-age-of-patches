/* The second step of a pair but Magneto against Ryu (OwnExplorer.tsx): what Magneto goes on with after one of his setups hit or was
   blocked, Psylocke's call among it. Every cell is played in the game (tests/autotest/test_pair_second.py) and read with its scene
   from docs/wakeup/magneto_<defender>_2.js (second_scenes.py). After a hit only the follow-ups that combo are there, so the
   defender has no answer; after a block both choose again. With the defender's assist called (…_2_call.js, second_call.py's plays) a third
   kind of state joins them: the assist hits Magneto, and he cancels away or takes it. What a hit comes to is its kind (best.ts), never its
   damage: a double snapback, a hit confirm, a snapback, or a hit nothing follows. */
import { useEffect, useMemo, useRef, useState } from 'react';
import { choices, KIND, lines, WHY_DOUBLE, type Kind, type Line, type Side } from './best';
import { ANSWER, averageLabel, kindLabel, LABEL, stepLabel } from './labels';
import { Info } from './parts';
import { loadTraced, tracedPlay, type TracedPair } from './traced';
import type { Casts } from './pairplay';
import type { PairScene } from './pairscene';

export interface Cell2 { k: 'hitR' | 'thrR' | 'hitM' | 'thrM' | 'tech' | 'blocked' | 'mblocked' | 'none' | 'hitC'; side: Side; score: number; at: number | null; dmg: { ryu: number; magneto: number; captain?: number }; combo: boolean; blocks?: number[];
  /** the follow-up in words and in short, where it isn't one of Magneto's (second_any.py) */
  say?: [string, string];
  /** a combo Magneto can go on from (second_read.py goes_on) */
  conf?: boolean;
  /** with the call: what the assist did, who hit Magneto first (c: the assist), a snapback that caught both */
  cap?: { fate: 'leave' | 'hit' | 'block' | 'whiff' | 'stopped'; at: number | null }; by?: 'r' | 'c'; hb?: { at: number; ryu_hit: number; cap_damage: number; by?: 'psy' | 'snap'; /** whether he can launch the assist over and over after it, and how; none: not tested */ fu?: string | false };
  /** the snapback: its route, and the frames the defender (r) and the assist (c) are off the screen */
  snap?: string; gone?: { r: number | null; c: number | null };
  /** the defender's own hit off the assist's, by its name in second_call.py */
  pun?: string }
interface Game { value: number; mag: Record<string, number>; ryu: Record<string, number>; mag_dominant: string[]; ryu_dominant: string[]; ryu_safe: string[] }
export interface State2 { a: string; k: 'hit' | 'block' | 'cor'; armour?: boolean; /** the assist's hit on Magneto, and what came before it */ cor?: number; how?: 'block' | 'miss'; at: number; free: { ryu: number | null; magneto: number | null }; covers: string[]; mags: string[]; ryus: string[]; cells: Record<string, Record<string, Cell2>>; game?: Game | null }
export type Second = TracedPair & { states: Record<string, State2> };

const MAG: Record<string, [string, string]> = {
  pslam: ['Psylocke (A1), super jump, air combo into the slam', 'BnB slam'], launch: ['cr.HP launcher, air combo into the slam', 'cr.HP slam'],
  air: ['air combo into the slam', 'air slam'], psj: ['Psylocke (A1), super jump j.LK', 'Psylocke → sj.LK'], psy: ['Psylocke (A1) with cr.LK → cr.MK', 'BnB'],
  crmk: ['Psylocke (A1) with cr.LK → cr.MK', 'BnB'], crhk: ['cr.HK', 'cr.HK'], crhp: ['cr.HP launcher', 'cr.HP'], pfu: ['dash in, cr.LK', 'dash cr.LK'],
  throw: ['walk-in throw', 'Throw'], shimmy: ['shimmy', 'Shimmy'], tj: ['tri-jump again', 'TJ'],
  capmk: ['cr.LK → cr.MK on the assist', 'cr.MK on assist'], flight: ['cancel into Flight (↓↙← + LK+HK)', 'Flight'], none: ['no cancel', 'No cancel'], snap: ['snapback (↓↘→ + assist, 1 bar)', 'Snapback'],
};
/** the routes into the snapback (second_call.py routes), after each kind of setup */
const LIGHTS: Record<string, string> = { meaty: 'cr.LK', late: 'cr.LK', slp: 's.LP' };
const CHAINED: Record<string, string> = { mpsnap: 'cr.MP', mksnap: 'cr.MK', hpsnap: 'cr.HP', hksnap: 'cr.HK' };
export function snapName(a: string, route: string | undefined): [string, string] {
  const light = LIGHTS[a], to = route && CHAINED[route];
  if (route === 'psysnap') return [`Psylocke (A1) with ${light === 'cr.LK' ? 'cr.MK' : 'cr.LK → cr.MK'}, snapback (1 bar)`, 'BnB snap'];
  if (to) return [`${light ? `${to} chained` : `cr.LK → ${to}`}, snapback (1 bar)`, /^m/.test(route!) ? 'BnB snap' : `${to} → snap`];
  if (route === 'blsnap') return ['Psylocke (A1), snapback as the defender falls from her blade (1 bar)', 'Psylocke → snap'];
  if (route === 'dsnap') return ['dash in, snapback as the defender falls (1 bar)', 'dash → snap'];
  return [`snapback (1 bar)${light ? `, the ${light} cancelled into it` : a === 'crhp' ? ', the cr.HP cancelled into it' : ' from the first free frame'}`, 'Snapback'];
}
/** the assist the defender calls, and his attack */
const helper = (dn: string) => dn === 'Captain Commando' ? { who: 'Ryu', move: 'Shoryuken' } : { who: 'Captain Commando', move: 'Corridor' };
const PUN: Record<string, string> = { dchp: 'dash in, cr.HP', dshp: 'dash in, s.HP', dchk: 'dash in, cr.HK', sjhp: 'super jump, j.HP' };
export const punName = (c: Cell2 | undefined) => PUN[c?.pun?.slice(0, 4) ?? ''] ?? 'own hit';
const DEF: Record<string, string> = { cg: 'crouch guard', sg: 'standing guard', ub: 'jump back', mash: 'cr.LP mash', thr: 'throw mash', pb: 'push block', srk: 'his reversal', pun: 'own hit with the assist\'s' };
/** the attackers with second steps */
export const SECOND = new Set(['magneto', 'sentinel', 'iron_man', 'storm']);
export const magName2 = (m: string) => MAG[m]?.[0] ?? m;
/** a follow-up's name in full [0] and in short [1]: the play's own words, else Magneto's */
const named = (S: State2, m: string, c = Object.values(S.cells[m] ?? {})[0]): [string, string] => c?.say ?? (m === 'snap' && S.k === 'hit' ? snapName(S.a, c?.snap) : MAG[m] ?? [m, m]);
/** the kind of a cell that lands */
export const kind2 = (c: Cell2): Kind => c.hb?.by === 'snap' ? c.hb.fu ? 'double' : 'doubleNo' : c.snap && c.combo ? 'snap' : c.conf ? 'confirm' : 'hit';
const judged = (_m: string, _r: string, c: Cell2): { side: Side; kind: Kind } => ({ side: c.side, kind: c.side === 'M' || c.side === 'H' ? kind2(c) : c.pun ? 'confirm' as const : 'hit' as const });
const ranked = (S: State2) => lines(S.cells, S.mags, S.ryus, judged);
const pct = (p: number) => `${Math.round(p * 100)}%`, sign = (n: number) => (n > 0 ? '+' : '') + n;

/** the pair's second steps, null while they load or where there are none */
export function useSecond(att: string, def: string, on: boolean, call = false) {
  const [T, setT] = useState<Second | null>(null);
  useEffect(() => {
    let live = true; setT(null);
    if (on) loadTraced(att, `${def}_2`, call).then(x => live && setT((x as Second | null)?.states ? x as Second : null), () => undefined);
    return () => { live = false; };
  }, [att, def, on, call]);
  return T;
}
/** the second step of a cell: the state its first step leaves */
export function stateOf(T: Second | null, a: string, d: string, tr: boolean): string | null {
  if (!T) return null;
  const find = (k: string) => Object.keys(T.states).find(s => T.states[s].a === a && T.states[s].covers.includes(k));
  return (tr ? find(`${d}|1`) : undefined) ?? find(`${d}|0`) ?? null;
}

/** what the first step did, as the second step's headings say it */
export const afterOf = (S: State2) => S.k === 'hit' ? 'after the hit' : S.k === 'cor' ? S.how === 'block' ? 'after the block, the assist on his way' : 'nothing landed, the assist on his way' : S.armour ? 'after the armour took it' : 'after the block';
/** the choice a mix plays most */
const most = (o: Record<string, number>) => Object.entries(o).sort((p, q) => q[1] - p[1])[0]?.[0];
/** label: what the cell says (labels.ts); text: the detail pane's */
export interface Verdict2 { side: Side; label: string; text: string; pick: [string, string] | null; /** the other kinds of result he can choose instead */ more?: More2[] }
export interface More2 { text: string; pick: [string, string]; side: Side }
/** what the snapback wins, said wherever it is named */
export const snapSays = (c: Pick<Cell2, 'hb'>, dn: string, an = 'Magneto') => `${c.hb ? `It catches ${dn} and ${helper(dn).who} both. ${c.hb.fu ? `After it ${an} launches ${helper(dn).who} over and over: ${c.hb.fu}. ` : c.hb.fu === false ? an === 'Magneto' ? `${an} can\'t relaunch ${helper(dn).who} after it, who leaves the stage. ` : `None of the relaunches of ${helper(dn).who} tried after it reaches the KO. ` : 'Relaunching the assist after it isn\'t tested. '}` : `It catches ${dn} alone. `}${dn} leaves the screen and the partner on the pressed assist button is forced in. It costs a bar and needs a living partner on ${dn}'s team.`;
/** the best of the lines and the other kinds he can choose, in words; say: a line's name, in full and short; extra: more to say of one */
export function chosen<C extends { side: Side; hb?: Cell2['hb'] }>(ls: Line<C>[], say: (l: Line<C>) => [string, string], onBoth: (l: Line<C>) => boolean, dn: string, an = 'Magneto'): Verdict2 | null {
  const [L, ...rest] = choices(ls);
  if (!L) return null;
  const k = (l: Line<C>) => l.out.kind ?? 'hit', isSnap = (l: Line<C>) => k(l) === 'snap' || k(l) === 'double' || k(l) === 'doubleNo';
  const text = (l: Line<C>, head: string) => `${head}: ${k(l) === 'hit' ? 'a hit, no confirm' : `a ${KIND[k(l)]}`}, by ${say(l)[0]}${onBoth(l) ? `, on ${dn} and ${helper(dn).who} both` : ''}${k(l) === 'hit' ? ', and nothing follows' : ''}.${isSnap(l) ? ` ${snapSays(l.c, dn, an)}` : ''}`;
  return { side: k(L) === 'double' || k(L) === 'doubleNo' ? 'H' : 'M', label: kindLabel(k(L)), pick: [L.m, L.r], text: text(L, 'Guaranteed'),
    ...(rest.length ? { more: rest.map(l => ({ side: k(l) === 'double' || k(l) === 'doubleNo' ? 'H' as const : 'M' as const, pick: [l.m, l.r] as [string, string], text: text(l, 'Or, his choice') })) } : {}) };
}
/** what a second step comes to: after a hit the best kind of result; after a block what both sides' best mixes come to */
export function verdictOf(S: State2, dn: string, an = 'Magneto'): Verdict2 | null {
  if (S.k === 'hit') return chosen(ranked(S), l => named(S, l.m, l.c), l => !!l.c.dmg.captain && !l.c.hb && l.c.k === 'hitR', dn, an)
    ?? { side: 'M', label: LABEL.hit, pick: null, text: `A hit, no confirm: no follow-up of ${an}'s combos here.` };
  if (S.k === 'cor') {
    const { who, move } = helper(dn), F = S.cells.flight, own = S.cells.none?.pun, c = own ?? S.cells.none?.cg; if (!c) return null;
    const took = `${who}'s ${move} hits ${an} on frame ${S.cor}${own ? `, and ${dn} joins it (${punName(own)}) in one combo` : ''}`;
    if (F && Object.values(F).every(x => x.side !== 'R')) return { side: 'N', label: 'Flight escapes', pick: ['flight', own ? 'pun' : 'cg'], text: `Nothing is guaranteed: cancelled into Flight, ${an} is away from the ${move} whatever ${dn} does. Without it ${took}.` };
    if (F && S.game && !S.game.ryu_dominant.length) return { side: S.game.value < -0.05 ? 'R' : 'N', label: averageLabel(Math.round(S.game.value * 100)), pick: ['flight', most(S.game.ryu) ?? 'cg'], text: `Nothing is guaranteed: Flight gets ${an} away from the ${move}, but not from every answer of ${dn}'s. Without it ${took}.` };
    return { side: 'R', label: own ? kindLabel('confirm') : LABEL.assist, pick: ['none', own ? 'pun' : 'cg'], text: `Guaranteed for ${dn}: a hit${own ? ' confirm' : ', no confirm'}. ${took}.` };
  }
  const G = S.game; if (!G) return null;
  const m = most(G.mag), r = most(G.ryu), n = Math.round(G.value * 100);
  const side: Side = G.value > 0.05 ? 'M' : G.value < -0.05 ? 'R' : 'N';
  const pick = m && r && S.cells[m]?.[r] ? [m, r] as [string, string] : null;
  if (G.mag_dominant.length) return { side: 'M', label: LABEL.all, pick, text: `Guaranteed: ${G.mag_dominant.map(magName2).join(', ')} beats every answer.` };
  if (G.ryu_dominant.length) return { side: 'R', label: LABEL.all, pick, text: `${dn}'s ${G.ryu_dominant.map(q => DEF[q]).join(', ')} beats every follow-up.` };
  return { side, label: averageLabel(n), pick, text: `Nothing is guaranteed ${S.armour ? 'here' : 'off a block'}. With both sides mixing their good options, ${an} comes to ${sign(n)} in 100.${pick ? ` Played most: ${magName2(pick[0])} against ${DEF[pick[1]]}.` : ''}` };
}

/** a cell in words; a: the setup, for the snapback's route */
export function say2(c: Cell2, m: string, r: string, dn: string, a = '', an = 'Magneto') {
  const at = c.at != null ? ` on frame ${c.at}` : '', { who, move } = helper(dn), name = c.say?.[0] ?? (m === 'snap' && c.snap ? snapName(a, c.snap)[0] : magName2(m));
  // (what the assist does beside it, where the sentence is about the point characters)
  const cap = !c.cap || c.by === 'c' ? '' : (c.dmg.captain && !c.hb && c.k !== 'hitC' ? ` ${who} is hit too.` : '')
    + (c.cap.fate === 'hit' ? ` ${who}'s ${move} then hits ${an} on frame ${c.cap.at}.` : c.cap.fate === 'block' ? ` ${an} blocks ${who}'s ${move} on frame ${c.cap.at}.` : c.cap.fate === 'whiff' ? ` ${who}'s ${move} touches no one.` : '');
  const said = () => {
    switch (c.k) {
      case 'hitR': return c.hb ? `${name}: the snapback hits ${dn} on frame ${c.hb.ryu_hit} and ${who} on ${c.hb.at}, one combo.` : `${name} ${c.combo ? 'combos' : 'hits'}${at}.${c.snap && c.gone?.r ? ` ${dn} is off the screen on frame ${c.gone.r}.` : ''}`;
      case 'thrR': return `${an} throws ${dn}${at}.`;
      case 'hitM': return c.by === 'c' ? `${who}'s ${move} hits ${an}${at}${c.pun ? `, and ${dn}'s ${punName(c)} joins the combo` : ''}.` : `${dn} hits ${an}${at}.`;
      case 'thrM': return `${dn} throws ${an}${at}.`;
      case 'hitC': return `${m === 'capmk' ? 'cr.LK → cr.MK' : name} hits ${who}${at}, who can't guard as an assist.`;
      case 'tech': return `A throw is broken${at}.`;
      case 'blocked': return `${dn} blocks and nothing lands.`;
      case 'mblocked': return c.cap?.fate === 'block' ? 'Nothing lands on either side.' : `${an} blocks ${DEF[r]} and nothing lands.`;
      default: return 'Nothing lands.';
    }
  };
  return said() + cap;
}
/** what a follow-up after a hit comes to, said under the list */
const comesTo = (c: Cell2, dn: string, an: string) => c.snap && c.combo ? snapSays(c, dn, an) : c.combo ? kind2(c) === 'hit' ? 'A hit, no confirm: nothing follows.' : `A ${KIND[kind2(c)]}.` : '';
/** a second step's cell, played from its recording */
export function useSecondScene(T: Second | null, st: string | null, pick: [string, string] | null, cast: Casts | null | 'none', dn: string, an = 'Magneto'): PairScene | null {
  return useMemo(() => {
    if (!T || !st || !pick || !cast || cast === 'none') return null;
    const c = T.states[st].cells[pick[0]]?.[pick[1]], P = c && tracedPlay(T, `${st}|${pick[0]}|${pick[1]}`, cast, c.k === 'tech' ? c.at ?? undefined : undefined); if (!c || !P) return null;
    return { ...P.S, labels: [{ at: 0, n: P.S.free - 1, text: `${dn} gets up: can't be hit or thrown until it ends.` }, { at: Math.max(P.S.free, P.at(c.at ?? T.states[st].at)), n: 60, text: say2(c, pick[0], pick[1], dn, T.states[st].a, an) }] };
  }, [T, st, pick?.[0], pick?.[1], cast, dn, an]);
}

/** the second step, laid over the matrix: after a hit the follow-ups that combo, best first; after a block the matrix of both choices */
export function OwnStep({ S, dn, an = 'Magneto', title, pick, setPick, onClose }: { S: State2; dn: string; an?: string; title: string; pick: [string, string] | null; setPick: (p: [string, string]) => void; onClose: () => void }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => { box.current?.focus(); }, [S]);
  useEffect(() => {
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape' && !document.querySelector('dialog[open]')) { e.preventDefault(); onClose(); } };
    document.addEventListener('keydown', esc);
    return () => document.removeEventListener('keydown', esc);
  }, [onClose]);
  const V = verdictOf(S, dn, an), hit = S.k === 'hit', sel = (m: string, r: string) => pick?.[0] === m && pick[1] === r ? ' sel' : '';
  const cor = S.k === 'cor', { who, move } = helper(dn), call = cor || Object.values(S.cells).some(x => Object.values(x).some(c => c.cap));
  const headOf2 = (m: string) => named(S, m)[1], nameOf = (m: string) => named(S, m)[0];
  const td = (m: string, r: string) => { const c = S.cells[m]?.[r]; return !c ? <td key={r} className="na">·</td> : <td key={m + r} className={c.side + sel(m, r)} title={say2(c, m, r, dn, S.a, an)} onClick={() => setPick([m, r])}>
    <button type="button" className="cell-btn" aria-pressed={!!sel(m, r)} aria-label={`${DEF[r]} against ${nameOf(m)}: ${say2(c, m, r, dn, S.a, an)}`} onClick={() => setPick([m, r])}>{stepLabel(c, kind2(c), c.k === 'hitM' && c.by === 'c', !!c.pun)}</button></td>; };
  const c = pick && S.cells[pick[0]]?.[pick[1]];
  return <div className="second-ov" role="dialog" aria-label={`The second step: ${title}`} tabIndex={-1} ref={box}>
    <div className="ov-head">
      <h4>The second step <span className="sub">{title}, {afterOf(S)}</span>{' '}
        <Info title="How the second step is played">{hit
          ? <p>The setup hit on frame {S.at}. {an} goes on from the first possible frame: each follow-up here kept {dn} in hit stun from the first hit to the last, so {dn} has no answer. {WHY_DOUBLE}
            The snapback (↓↘→ + assist) costs a bar and can't be done in the air, so it ends a combo of its own.</p>
          : cor ? <p>{S.how === 'block' ? <>{dn} blocked the setup on frame {S.at}.</> : <>The setup met no one.</>} {who}'s {move} reaches {an} on frame {S.cor}, before a guard is possible.
            {S.cells.flight ? ` A normal is cancelled into Flight on any frame, which takes ${an} off the ground and away.` : ' Nothing cancels in time here.'} {dn} answers from {dn}'s own first frame.</p>
          : <p>{S.armour ? <>{dn}'s armour took the setup on frame {S.at}, and the hit stop holds {dn} longer than {an}.</> : <>{dn} blocked the setup on frame {S.at}.</>} {an} goes on from it, or from the first frame on the ground, and {dn} answers from {dn}'s own first frame.</p>}
          {call && <p>{who} jumps in on frame 1 and lands on 23, and looks at {dn} only then: hit or thrown on that frame, {dn} sends him away without attacking. He can still be hit on his way out.</p>}
          <p>Every cell is played in the game. MvC2 has no medium button: a medium is the light pressed again in a chain.</p></Info></h4>
      <button type="button" className="ov-close" onClick={onClose} aria-label="Close the second step (Esc)" title="Close (Esc)">✕</button>
    </div>
    {V && <div className={'verdict ' + V.side}>{V.text}</div>}
    {V?.more?.map(x => <div key={x.pick[0]} className={'verdict ' + x.side}>{x.text}</div>)}
    <div className="ov-body"><div className="ov-table">{hit
      ? <table className="mx sub2 hitlist"><thead><tr><th>{an}'s follow-up</th><th>Result</th></tr></thead>
        <tbody>{ranked(S).map(L => <tr key={L.m}><th title={nameOf(L.m)}>{headOf2(L.m)}</th>{td(L.m, L.r)}</tr>)}</tbody></table>
      : <table className="mx sub2"><thead><tr><th>{dn} ↓ / {an} →</th>{S.mags.map(m => <th key={m} title={magName2(m)}>{MAG[m][1]}</th>)}</tr></thead>
        <tbody>{S.ryus.map(r => <tr key={r}><th title={DEF[r]}>{ANSWER[r] ?? DEF[r]}</th>{S.mags.map(m => td(m, r))}</tr>)}</tbody></table>}
      <p className="pick2">{c && pick ? <><b>{nameOf(pick[0])}</b>{hit ? '' : <> against <b>{DEF[pick[1]]}</b></>}: {say2(c, pick[0], pick[1], dn, S.a, an)}{hit && <> {comesTo(c, dn, an)}</>}</> : <span className="sub">Pick a cell to play it beside.</span>}</p>
    </div></div>
  </div>;
}
export const defName2 = (r: string) => DEF[r], mixOf = (G: Game) => ({ mag: Object.entries(G.mag).map(([m, p]) => `${magName2(m)} ${pct(p)}`), def: Object.entries(G.ryu).map(([r, p]) => `${DEF[r]} ${pct(p)}`) });

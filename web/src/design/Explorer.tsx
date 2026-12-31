/* The wake-up explorer: Ryu gets up, Magneto has set up his option to land on Ryu's first free
   frame. Every pair of options is worked out by engine.ts from the game's rules and the frame
   data (frames.ts), and played by Player.tsx: the Duel canvas with the disc's sprites when they
   are there, the scene's captions and the frame timeline as its track.
   The pickers at the top choose any other two characters (Pairs.tsx works those out), tagged
   Alpha; PICK_PAIRS false hides them and keeps the explorer to Magneto against Ryu. */
import { Fragment, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { ATTACKS, DEFENCES, ROWS, HIT_SHOWN, LAST, LEAD, isUpRow, resolve, sceneOf, type Plan } from './engine';
import { CAPTAIN_COMMANDO, fallbackMoves, loadAll, PSYLOCKE, type Loaded } from './frames';
import { CharPick, MAGNETO_ID, PICK_ATTACKERS, RYU_ID } from './Pairs';
import { OwnExplorer, OwnPanel, useOwnPair } from './OwnExplorer';
import { Info } from './parts';
import { Player } from './Player';

/** the character pickers (Alpha): off, the explorer shows Magneto against Ryu only */
export const PICK_PAIRS = true;
import { SettingsGear, shownOption, type Setting } from './Settings';
import { hitLines, hitState, kindOf, mag2Name, SecondOverlay, secondSceneOf, secondState, stepAxes, subVerdict, useSecondData } from './SecondStep';
import { mainNext, magName, ryuName, startOf, StepOverlay, stepScene, stepVerdict, twoNext, useThirdData, type T3Cell } from './ThirdStep';
import { lines, type Judged, type Line, type Side } from './best';
import { decisionAt } from './decision';
import type { Scene } from './scene';
import { loadTraced, realScene, recordedRow, recordedScene, type TracedPair } from './traced';
import { shownCell, type Shown } from './ryureal';
import { firstDecision } from './decided';
import { aheadSays, averageLabel, cellLabel, kindLabel, LABEL } from './labels';
import { afterOf, chosen, OwnStep, SECOND, stateOf, useSecond, useSecondScene, verdictOf } from './OwnSecond';
import { nameOf, slugOf } from './allchars';
import { ClockLine, ClockTag, useClock } from './clock';
import { isRecorded, recordedSecond, withRecorded } from './ryusecond';

/** a switch of the settings gear, kept in the browser */
function useStored(key: string, init: boolean) {
  const [v, setV] = useState(() => { const x = localStorage.getItem(key); return x == null ? init : x === '1'; });
  useEffect(() => { localStorage.setItem(key, v ? '1' : '0'); }, [key, v]);
  return [v, setV] as const;
}

const SIDE = { R: 'Ryu', M: 'Magneto', N: 'Neutral' } as const;
/** the jumps that guard in the air (the rows) and the same jumps with no air guard (stepOnly) */
const PLAIN: Record<string, string> = { cnj: 'nj', cfj: 'fj' };
/** a jump that guards, where the cell has no other second step: in the air Ryu guards (the row) or
 *  doesn't (the plain jump, measured as its own cell), his second step. Only against the throws
 *  (whose s.HP reaches him in the air) do the two differ; the jump-outs' own second steps carry the
 *  no-block choice among theirs */
const guardStep = (d: string) => PLAIN[d] ? DEFENCES.find(x => x.id === PLAIN[d]) ?? null : null;
const THROWS = new Set(['thr4', 'thr1']);
/** a row's id in the pairs' rows (allchars.ts), for Magneto's own columns: the jumps are the plain ones there
 *  (his own setups meet the pre-jump, where neither guards) */
const ownRow = (d: string) => PLAIN[d] ?? d;
/** the light attacks of each step's options: Magneto's light chains and cr.LK, Ryu's cr.LP mash and
 *  lights (second step: wakeup2.json; later steps: wakeup3.json) */
const LIGHT2 = { mag: new Set(['crmk', 'smk', 'landlk']), ryu: new Set(['mash']) };
const LIGHT3 = { mag: new Set(['mash', 'crlk', 'slp']), ryu: new Set(['jab', 'crlk', 'mash']) };
type Freed = { side: string; free?: { ryu: number | null; magneto: number | null } | null };
/** a neutral cell where both sides press lights at each other ends on the neutral check: the frame
 *  both are free again (the later of their free frames), held HIT_SHOWN frames; the lights pressed
 *  on after it decide nothing. dt: the step's frames on from the cell's own */
function neutralCut<T extends Scene & { free: number }>(S: T, c: Freed | undefined, pick: [string, string] | null, light: typeof LIGHT2, dt = 0): T {
  if (!c || !pick || c.side !== 'N' || !light.mag.has(pick[0]) || !light.ryu.has(pick[1]) || c.free?.ryu == null || c.free?.magneto == null) return S;
  const end = S.free - 1 + Math.max(c.free.ryu, c.free.magneto) + dt + HIT_SHOWN;
  return end < S.total - 1 ? { ...S, total: end + 1 } : S;
}
const same = (a: [string, string] | null | undefined, b: [string, string] | null | undefined) => !!a && !!b && a[0] === b[0] && a[1] === b[1];

/** a cell's guaranteed line (best.ts): its result and, step by step, the picks that play it */
type BestLine = { side: Side; label: string; text: string; two?: [string, string]; n2?: [string, string];
  third?: { b: string; via: 'two' | 'new2' }; p3?: [string, string] };

/** a cell's plan as a scene with no one drawn (the sprites aren't beside the page): its captions,
 *  sparks and timeline still play, on sceneOf's frames */
const bareScene = (p: Plan) => ({
  actors: [], total: LEAD + LAST, free: LEAD,
  sparks: p.sparks.map(s => ({ ...s, at: s.at + LEAD - 1 })),
  labels: p.labels.map(l => ({ ...l, at: l.at + LEAD - 1 })),
});

export function Explorer() {
  const [L, setL] = useState<Loaded | null>(null);
  const [failed, setFailed] = useState(false);
  // the settings gear: True Reversals; Ryu calls Captain Commando as he gets up, whatever else he
  // does; the attacker's bad options shown
  const [tr, setTr] = useStored('mvc2.design.tr', false);
  const [call, setCall] = useStored('mvc2.design.call', false);
  const [bad, setBad] = useStored('mvc2.design.bad', false);
  const [best, setBest] = useStored('mvc2.design.best', false);
  // the picked cell; ownPick: one of Magneto's own columns (his EM Disruptor) in its row instead
  const [pick, setCell] = useState<[number, number]>([0, 0]);
  const [ownPick, setOwnPick] = useState<string | null>(null);
  const setPick = (p: [number, number]) => { setOwnPick(null); setCell(p); };
  // a blocked light's second step, open over the matrix
  const measured2 = useSecondData();
  const [open, setOpen] = useState(false);
  // the sub-cell picked in it, played in the panel's scene
  const [pick2, setPick2] = useState<[string, string] | null>(null);
  // the later steps (ThirdStep.tsx): a new second step of the picked cell, and a third step,
  // reached from a second-step cell (old or new); each with its picked cell
  const T3 = useThirdData();
  const [n2, setN2] = useState(false);
  const [pickN, setPickN] = useState<[string, string] | null>(null);
  const [third, setThird] = useState<{ b: string; via: 'two' | 'new2' } | null>(null);
  const [pick3, setPick3] = useState<[string, string] | null>(null);
  const mxRef = useRef<HTMLDivElement>(null);
  // the page header's slot (App.tsx) the settings gear goes in, with its line of what is on
  const [headerSlot, setHeaderSlot] = useState<HTMLElement | null>(null);
  useEffect(() => { setHeaderSlot(document.getElementById('header-tools')); }, []);
  const [pair, setPair] = useState<[number, number]>(() => {
    const m = PICK_PAIRS ? /^(\d+),(\d+)$/.exec(localStorage.getItem('mvc2.design.pair') ?? '') : null;
    // (a stored attacker the picker no longer offers sets up as Magneto)
    return m ? [PICK_ATTACKERS.includes(+m[1]) ? +m[1] : MAGNETO_ID, +m[2]] : [MAGNETO_ID, RYU_ID];
  });
  useEffect(() => { if (PICK_PAIRS) localStorage.setItem('mvc2.design.pair', pair.join(',')); }, [pair]);
  const classic = pair[0] === MAGNETO_ID && pair[1] === RYU_ID;
  // the measured second steps, and the follow-ups played from the real knockdown beside them (ryusecond.ts)
  const T2 = useSecond('magneto', 'ryu', classic, call);
  const D2 = useMemo(() => measured2 && withRecorded(measured2, T2, call), [measured2, T2, call]);
  // Magneto's own columns (ownsets.ts), the ones ATTACKS doesn't have: beside the others, their second step from the recordings (OwnSecond.tsx)
  const { S: OP, cast: ownCast } = useOwnPair(MAGNETO_ID, RYU_ID, classic, call), ownP = OP && OP !== 'none' ? OP : null;
  const skip = useClock('magneto', 'ryu');
  const owns = useMemo(() => ownP ? ownP.set.attacks.filter(a => !a.bad && !ATTACKS.some(x => x.id === a.id)) : [], [ownP]);
  useEffect(() => { loadAll().then(setL, () => setFailed(true)); }, []);
  const F = L?.moves ?? fallbackMoves();
  const grid = useMemo(() => ROWS.map(d => ATTACKS.map(a => ({ on: shownCell(a.id, d.id, true, call, resolve(a, d, { tr: true, F, call })), off: shownCell(a.id, d.id, false, call, resolve(a, d, { tr: false, F, call })) }))), [F, call]);
  /** the cell's second step, where one was measured */
  const stOf = (k: number, r: number) => {
    const st = secondState(ATTACKS[k].id, ROWS[r].id, call);
    return st && D2?.states[st] ? st : D2 ? hitState(D2, ATTACKS[k].id, ROWS[r].id, call, tr) : null;
  };
  // the columns shown: the bad options (mistimed setups) only when the gear shows them, last,
  // behind a dashed line
  const cols = ATTACKS.map((_, k) => k).filter(k => shownOption(ATTACKS[k], bad));
  const firstBad = cols.find(k => ATTACKS[k].bad) ?? -1, nGood = cols.filter(k => !ATTACKS[k].bad).length;
  const groups: [boolean, number][] = [[false, nGood + owns.length], ...(nGood < cols.length ? [[true, cols.length - nGood] as [boolean, number]] : [])];
    // (no raw tag with an assist on screen: its row isn't a choice with the call on)
  const barred = (r: number) => call && ROWS[r].id === 'tag';
  const di = barred(pick[0]) ? 0 : pick[0], oc = classic ? owns.find(a => a.id === ownPick) ?? null : null;
  /** the second step of one of Magneto's own columns */
  const stOwn = (a: string, r: number) => stateOf(T2, a, ownRow(ROWS[r].id), tr);
  const vOwn = (a: string, r: number) => { const s = stOwn(a, r); return s && T2 ? verdictOf(T2.states[s], 'Ryu') : null; };
  const [openO, setOpenO] = useState(false), [pickO, setPickO] = useState<[string, string] | null>(null);
  const closeO = useCallback(() => setOpenO(false), []);
  useEffect(() => { setOpenO(false); setPickO(null); }, [ownPick, pick[0], pair, call, tr]);
  const stO = oc ? stOwn(oc.id, di) : null, SO = stO && T2 ? T2.states[stO] : null, VO = SO ? verdictOf(SO, 'Ryu') : null;
  const pO = pickO ?? (best ? VO?.pick ?? null : null), sceneO = useSecondScene(T2, stO, pO, ownCast, 'Ryu');
  const ai = cols.includes(pick[1]) ? pick[1] : cols[0], cell = grid[di][ai], out: Shown = tr ? cell.on : cell.off;
  const sub = (r: number, k: number) => { const st = stOf(k, r); return st && D2 ? subVerdict(D2, st) : null; };
  /** a hit's guaranteed results, the best kind first and the others he can choose (OwnSecond.tsx) */
  const choiceOf = (r: number, k: number) => {
    const st = stOf(k, r); if (!st || !D2 || D2.states[st]?.kind !== 'hit') return null;
    const nm = (l: { m: string }) => mag2Name(D2, st, l.m);
    return chosen(hitLines(D2, st), l => [nm(l), nm(l)], l => !!(l.c.cap_damage || l.c.dmg.captain) && l.c.hb?.by !== 'snap', 'Ryu');
  };
  const moreOf = (r: number, k: number) => choiceOf(r, k)?.more ?? [];
  const st2 = stOf(ai, di), sv = sub(di, ai);
  /** a cell's new second step, where it has no measured one and isn't neutral */
  const nOf = (k: number, r: number) => T3 && !stOf(k, r) ? mainNext(T3, ATTACKS[k].id, ROWS[r].id, tr, call) : null;
  const nb = nOf(ai, di), nv = nb && T3 ? stepVerdict(T3, nb) : null;
  const sub3 = (r: number, k: number) => { const b = nOf(k, r); return b && T3 ? stepVerdict(T3, b) : null; };
  /** a throw against a jump that guards: its second step, guard or not in the air (guardStep) */
  const jumpOf = (r: number, k: number) => {
    const p = guardStep(ROWS[r].id);
    if (!p || stOf(k, r) || nOf(k, r)) return null;
    const g = grid[r][k], o = tr ? g.on : g.off, n = resolve(ATTACKS[k], p, { tr, F, call });
    return { p, o, n, v: { side: o.side, label: cellLabel(o),
      text: `In the air, air guard (←): ${o.title}. No block (↑ held), the bad choice: ${n.title}.` } };
  };
  // the guaranteed-outcome setting. After a setup that hit Ryu: Magneto's best guaranteed line (at
  // every step the follow-up whose worst result is the best, and Ryu the answer that gives it; a
  // later step's line stands for the cell that leads to it), or, where every follow-up of his can
  // be punished, the step's average. After one that didn't hit: always the step's average
  const bestBase = (b: string, depth = 0): Line<T3Cell> | undefined => {
    const B = T3?.bases[b];
    return B ? lines(B.cells, B.mags, B.ryus, (_m, _r, c) => (depth < 2 && c.next ? bestBase(c.next, depth + 1)?.out : undefined) ?? c)[0] : undefined;
  };
  /** the choice a mix plays most */
  const most = (o: Record<string, number> | undefined) => Object.entries(o ?? {}).sort((p, q) => q[1] - p[1])[0]?.[0];
  /** the step's average: its sub-game's value with both sides mixing their good options, as a
   *  side, and the pair the two mixes play most (and, where it leads on, the next step's) */
  const average = (r: number, k: number, hit: boolean): BestLine | null => {
    const st = stOf(k, r), b = st ? null : nOf(k, r);
    const G = st && D2 ? D2.states[st]?.game : b && T3 ? T3.bases[b]?.game : null;
    if (!G) return null;
    const side: Side = G.value > 0.05 ? 'M' : G.value < -0.05 ? 'R' : 'N', n = Math.round(G.value * 100);
    const m = most(G.mag), rr = most(G.ryu);
    const pair = m && rr && (st ? D2!.states[st].cells[m]?.[rr] : T3!.bases[b!].cells[m]?.[rr]) ? [m, rr] as [string, string] : null;
    const name = pair ? (st ? mag2Name(D2!, st, pair[0]) : magName(T3!, b!, pair[0])) : '', ryu = pair ? (st ? D2!.ryu[pair[1]] : ryuName(T3!, pair[1])) : '';
    const n3 = pair && T3 ? (st ? twoNext(T3, st, pair[0], pair[1]) : T3.bases[b!].cells[pair[0]][pair[1]].next ?? null) : null;
    const G3 = n3 ? T3?.bases[n3]?.game : null, m3 = most(G3?.mag), r3 = most(G3?.ryu);
    const p3 = n3 && m3 && r3 && T3!.bases[n3].cells[m3]?.[r3] ? [m3, r3] as [string, string] : null;
    const who = side === 'M' ? 'Magneto comes out ahead' : side === 'R' ? 'Ryu comes out ahead' : 'neutral';
    return { side, label: averageLabel(n),
      text: `${hit ? 'No guaranteed outcome: every follow-up of Magneto\'s can be punished. ' : ''}On average, with both sides mixing their good options: Magneto ${n > 0 ? '+' : ''}${n} in 100, ${who}.${pair ? ` Played most: ${name} against ${ryu}${p3 && n3 ? `, then ${magName(T3!, n3, p3[0])} against ${ryuName(T3!, p3[1])}` : ''}.` : ''}`,
      ...(pair ? st ? { two: pair } : { n2: pair } : {}),
      ...(p3 && n3 ? { third: { b: n3, via: st ? 'two' as const : 'new2' as const }, p3 } : {}) };
  };
  const bestOf = (r: number, k: number): BestLine | null => {
    if (!best) return null;
    const st = stOf(k, r), o1 = tr ? grid[r][k].on : grid[r][k].off;
    const hit = (st && D2?.states[st]?.kind === 'hit') || o1.ev.k === 'hitR' || o1.ev.k === 'thrR';
    if (!hit) return average(r, k, false);
    const C = choiceOf(r, k);
    if (C) return { side: C.side, label: C.label, text: C.text, two: C.pick! };
    let L2: Line<{ side: Side; kind?: Judged['kind']; combo?: boolean | null }> | undefined, n3: string | null = null, name2 = '', ryu2 = '';
    if (st && D2) {
      const { mags, ryus } = stepAxes(D2, st);
      const next = (m: string, rr: string) => T3 ? twoNext(T3, st, m, rr) : null;
      L2 = lines(D2.states[st].cells, mags, ryus, (m, rr, c) => { const b = next(m, rr); return (b ? bestBase(b)?.out : undefined) ?? { side: c.side, kind: kindOf(mag2Name(D2, st, m), c) }; })[0];
      if (!L2) return null;
      n3 = next(L2.m, L2.r); name2 = mag2Name(D2, st, L2.m); ryu2 = D2.ryu[L2.r];
    } else {
      const b = nOf(k, r);
      if (!b || !T3) return null;
      const B = bestBase(b);
      if (!B) return null;
      L2 = B; n3 = B.c.next && T3.bases[B.c.next] ? B.c.next : null; name2 = magName(T3, b, B.m); ryu2 = ryuName(T3, B.r);
    }
    if (L2.out.side === 'R') return average(r, k, true);
    const L3 = n3 ? bestBase(n3) : undefined, o = L2.out;
    const step3 = L3 && T3 && n3 ? `, then ${magName(T3, n3, L3.m)} against ${ryuName(T3, L3.r)}` : '';
    const what = o.side === 'H' ? 'a double snapback' : o.side === 'M' ? 'Magneto hits' : 'neutral';
    return { side: o.side, label: o.side === 'M' || o.side === 'H' ? kindLabel(o.kind) : LABEL.neutral,
      text: `Best guaranteed for Magneto: ${name2}${L2.combos ? ' (a combo whatever Ryu does)' : ` against Ryu's best answer, ${ryu2}`}${step3}: ${what}.`,
      ...(st ? { two: [L2.m, L2.r] as [string, string] } : { n2: [L2.m, L2.r] as [string, string] }),
      ...(L3 && n3 ? { third: { b: n3, via: st ? 'two' as const : 'new2' as const }, p3: [L3.m, L3.r] as [string, string] } : {}) };
  };
  /** the cell's later steps, where it has any (its ② button opens them) */
  const hasNext = (r: number, k: number) => !!(sub(r, k) ?? sub3(r, k) ?? jumpOf(r, k)?.v);
  /** what the cell shows from its later steps: with the Guaranteed outcome setting on, its guaranteed
   *  line (or its sub-game's verdict where there is none); off, nothing: the cell is its first step */
  const later = (r: number, k: number) => best ? bestOf(r, k) ?? sub(r, k) ?? sub3(r, k) ?? jumpOf(r, k)?.v ?? null : null;
  const BL = bestOf(di, ai), MO = moreOf(di, ai);
  // with the setting on, the steps nobody picked play the best line
  const p2 = pick2 ?? BL?.two ?? null, pN = pickN ?? BL?.n2 ?? null;
  const onLine = !!BL && (BL.two ? !pick2 || same(pick2, BL.two) : !pickN || same(pickN, BL.n2));
  const th = third ?? (onLine ? BL?.third ?? null : null), p3 = third ? pick3 : onLine ? BL?.p3 ?? null : null;
  // a cell plays its first step; its ② button opens the second step over the matrix
  const choose = (r: number, k: number) => { setPick([r, k]); };
  const openSecond = (r: number, k: number) => { setPick([r, k]); setOpen(true); };
  const close = useCallback(() => { setOpen(false); setPick2(null); setThird(null); setPick3(null); }, []);
  const closeN = useCallback(() => { setN2(false); setPickN(null); setThird(null); setPick3(null); }, []);
  const close3 = useCallback(() => { setThird(null); setPick3(null); }, []);
  useEffect(() => { setPick2(null); setPickN(null); setThird(null); setPick3(null); setPickJ(null); }, [ai, di, pair, call, tr]);
  // a throw against a jump that guards: its second step's dialog, and the choice played
  // which cell's dialog is open, so picking that cell (which resets the steps) doesn't close it
  const [jgAt, setJgAt] = useState<string | null>(null);
  const jg = jgAt === `${di},${ai}`;
  const [pickJ, setPickJ] = useState<'guard' | 'none' | null>(null);
  const JG = jumpOf(di, ai);
  const closeJ = useCallback(() => { setJgAt(null); setPickJ(null); }, []);
  useEffect(() => {
    if (!jg) return;
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape' && !document.querySelector('dialog[open]')) { e.preventDefault(); closeJ(); } };
    document.addEventListener('keydown', esc);
    return () => document.removeEventListener('keydown', esc);
  }, [jg, closeJ]);
  useEffect(() => { setJgAt(null); }, [pair, call]);
  useEffect(() => { setOpen(false); setN2(false); }, [call]);
  // closing puts the focus back on the cell that opened it
  const wasOpen = useRef(false);
  useEffect(() => {
    if (wasOpen.current && !open && !n2) (mxRef.current?.querySelector<HTMLElement>('td.sel .two-btn') ?? mxRef.current?.querySelector<HTMLElement>('td.sel .cell-btn'))?.focus();
    wasOpen.current = open || n2;
  }, [open, n2]);
  useEffect(() => { setOpen(false); setN2(false); }, [pair]);
  const sides = L && Object.keys(L.chars).length >= 2;
  const [traced, setTraced] = useState<TracedPair | null>(null);
  useEffect(() => { let live = true; loadTraced('magneto', 'ryu').then(T => { if (live) setTraced(T); }); return () => { live = false; }; }, []);
  // (the cells shown from the real knockdown: ryureal.ts)
  const [tracedReal, setTracedReal] = useState<TracedPair | null>(null);
  useEffect(() => { let live = true; loadTraced('magneto', 'ryu_real').then(T => { if (live) setTracedReal(T); }); return () => { live = false; }; }, []);
  // (the "up, then a move" rows with the call are in the pair's other file)
  const [tracedCall, setTracedCall] = useState<TracedPair | null>(null);
  useEffect(() => { if (!call || !classic) return; let live = true; loadTraced('magneto', 'ryu', true).then(T => { if (live) setTracedCall(T); }); return () => { live = false; }; }, [call, classic]);
  // the first level ends on the second decision's frame (decision.ts)
  const decide1 = decisionAt(measured2, T3, ATTACKS[ai].id, ROWS[di].id, tr, call);
  const scene1 = useMemo(() => sides ? sceneOf(ATTACKS[ai], ROWS[di], out.base ?? out, L!, false, decide1) : bareScene(out.plan), [sides, ai, di, out, L, decide1]);
  // shown as Flycast played it (traced.ts); the later steps go on from the worked-out one, which their data is timed by
  const casts = useMemo(() => {
    const m = L?.chars[MAGNETO_ID], r = L?.chars[RYU_ID];
    return m && r ? { A: m, D: r, psy: L!.chars[PSYLOCKE] ?? null, cap: L!.chars[CAPTAIN_COMMANDO] ?? null } : null;
  }, [L]);
  const recorded = (base: typeof scene1, off: boolean) => {
    if (!sides || !casts) return base;
    // (off: only as far as the cell's first decision, so a hit confirm's launch is in the recording too)
    const ev = { ...(out.ev as { k: string; at?: number; confirm?: number }), ...(off ? { confirm: undefined } : {}) };
    if (out.base) return realScene(tracedReal, ATTACKS[ai].id, ROWS[di].id, tr, base as Scene & { free: number }, out.title, ev.at, casts);
    return isUpRow(ROWS[di].id) ? recordedRow(call ? tracedCall : traced, ATTACKS[ai].id, ROWS[di].id, base as Scene & { free: number }, out.title, ev.at, casts)
      : recordedScene(traced, ATTACKS[ai].id, ROWS[di].id, tr, call, base as Scene & { free: number }, ev, casts);
  };
  const shown1 = useMemo(() => recorded(scene1, false), [traced, tracedCall, tracedReal, scene1, sides, casts, ai, di, tr, call, out]);
  // with the Guaranteed outcome setting off the cell is its first decision, and its scene stops there: decided.ts
  const shownOff = useMemo(() => best ? null : firstDecision(recorded(sides ? sceneOf(ATTACKS[ai], ROWS[di], out.base ?? out, L!, true) : bareScene(out.plan), true) as Scene & { free: number }, out),
    [best, traced, tracedCall, tracedReal, sides, casts, L, ai, di, tr, call, out]);
  // the second step takes over from the first level on its decision frame (second.ts secondScene, secondsim.ts sceneFrom):
  // that first level ends on the decision itself, never on the verdict's later hit (engine.ts atDecision)
  const join1 = useMemo(() => sides && decide1 != null ? sceneOf(ATTACKS[ai], ROWS[di], out, L!, false, decide1, true) : null, [sides, ai, di, out, L, decide1]);
  const scene2 = useMemo(() => p2 && D2 && st2 ? isRecorded(st2, p2[0])
    ? casts && recordedSecond(T2, ATTACKS[ai].id, ROWS[di].id, tr, p2[0], `${mag2Name(D2, st2, p2[0])}: one combo.`, casts)
    : secondSceneOf(D2, st2, p2[0], p2[1], L, ROWS[di].id, tr, join1) : null,
    // keyed by the picks themselves: the best line makes new arrays each render
    [p2?.[0], p2?.[1], D2, T2, st2, L, casts, ai, di, tr, join1]);
  // the new second step: the cell's own first step, then the step as measured, from its start
  const sceneN = useMemo(() => pN && T3 && nb && sides ? stepScene(T3, L, nb, pN[0], pN[1], scene1, out.rows, startOf(T3.bases[nb])) : null,
    [pN?.[0], pN?.[1], T3, nb, sides, L, scene1, out]);
  // the third step: the second step's scene (its cell picked), cut where that cell's sides are
  // first free again
  const scene3 = useMemo(() => {
    if (!th || !p3 || !T3 || !sides) return null;
    if (th.via === 'two') {
      const c = p2 && D2 && st2 ? D2.states[st2]?.cells[p2[0]]?.[p2[1]] : null;
      if (!scene2 || !c?.free || c.free.ryu == null || c.free.magneto == null) return null;
      return stepScene(T3, L, th.b, p3[0], p3[1], scene2, scene2.rows, Math.min(c.free.ryu, c.free.magneto));
    }
    const c = pN && nb ? T3.bases[nb]?.cells[pN[0]]?.[pN[1]] : null;
    if (!sceneN || !c?.free || c.free.ryu == null || c.free.magneto == null) return null;
    return stepScene(T3, L, th.b, p3[0], p3[1], sceneN, sceneN.rows, Math.min(c.free.ryu, c.free.magneto));
  }, [th?.b, th?.via, p3?.[0], p3?.[1], T3, sides, p2?.[0], p2?.[1], D2, st2, scene2, pN?.[0], pN?.[1], nb, sceneN, L]);
  // the throw against a jump that guards, no air guard picked: the plain jump's own cell
  const outJ = useMemo(() => JG && pickJ === 'none' ? resolve(ATTACKS[ai], JG.p, { tr, F, call }) : null, [JG?.p, pickJ, ai, tr, F, call]);
  const sceneJ = useMemo(() => outJ && JG && sides ? sceneOf(ATTACKS[ai], JG.p, outJ, L!) : null, [outJ, sides, ai, L]);
  const scene = useMemo(() => {
    if (sceneJ) return best || !outJ ? sceneJ : firstDecision(sceneJ as Scene & { free: number }, outJ);
    if (scene3 && th && p3 && T3) {
      const B = T3.bases[th.b], prev = th.via === 'two' ? (p2 && D2 && st2 ? D2.states[st2]?.cells[p2[0]]?.[p2[1]] : null) : (pN && nb ? T3.bases[nb]?.cells[pN[0]]?.[pN[1]] : null);
      const t = prev?.free?.ryu != null && prev.free.magneto != null ? Math.min(prev.free.ryu, prev.free.magneto) : startOf(B);
      return neutralCut(scene3, B?.cells[p3[0]]?.[p3[1]], p3, LIGHT3, t - startOf(B));
    }
    if (sceneN && T3 && nb && pN) return neutralCut(sceneN, T3.bases[nb]?.cells[pN[0]]?.[pN[1]], pN, LIGHT3);
    if (scene2 && D2 && st2 && p2) return neutralCut(scene2, D2.states[st2]?.cells[p2[0]]?.[p2[1]], p2, LIGHT2);
    return shownOff ?? shown1;
  }, [sceneJ, outJ, scene3, sceneN, scene2, shown1, shownOff, th, p3, T3, p2, D2, st2, pN, nb, best]);
  const rowsNow = outJ ? outJ.rows : scene3 ? scene3.rows : sceneN ? sceneN.rows : scene2 ? scene2.rows : out.rows;
  const counts = { R: 0, M: 0, N: 0, H: 0 };
  grid.forEach((row, r) => !barred(r) && cols.forEach(k => { const c = row[k]; counts[(later(r, k) ?? (tr ? c.on : c.off)).side]++; }));
  ROWS.forEach((d, r) => !barred(r) && owns.forEach(a => { counts[(best ? vOwn(a.id, r)?.side : null) ?? ownP!.set.judge(a.id, ownRow(d.id), tr).side]++; }));
  const pn = pair[1] === CAPTAIN_COMMANDO ? 'Ryu' : 'Captain Commando';
  const settings: Setting[] = [
    { id: 'tr', label: 'True Reversals', on: tr, set: setTr, hint: 'True Reversals',
      desc: tr ? 'A special or hyper pressed in the get-up\'s last 10 frames comes out on the first free frame (tools/true_reversal.py).'
        : 'Off: the original game. A special pressed during the get-up is refused, so a reversal needs the exact first free frame.' },
    { id: 'call', label: `The defender calls ${pn}`, on: call, set: setCall, hint: `${pn} called`,
      desc: <>Every row also calls {pn} ({pair[1] === CAPTAIN_COMMANDO ? 'Captain Commando\'s own partner here' : 'Captain Corridor, β'}) in the get-up: he jumps in on frame 1 and lands on 23,
        and looks at his point only then: if the defender is in hit stun, knocked down or being thrown on that frame, he leaves without
        attacking. Otherwise his attack starts and plays out whatever happens to the defender after{pair[1] === CAPTAIN_COMMANDO ? '' : ', reaching the attacker from frame 37'}.
        A single light hit on frame 1 leaves the defender free again on 23, so he still attacks. Every cell is measured
        in the game. There is no raw tag with him on the screen: it needs every partner off it.</> },
    ...(SECOND.has(slugOf(pair[0])) ? [{ id: 'best', label: 'Guaranteed outcome', on: best, set: setBest, hint: 'guaranteed outcome',
      desc: !classic ? <>Off, each cell shows its first step only, and its scene stops on the moment that settles it; its ② button opens the next step. On, each cell the
        setup hit in shows the best guaranteed outcome of {nameOf(pair[0])}'s follow-ups: a double snapback, then a hit confirm, a snapback, a hit nothing follows.
        Picking a cell plays both steps.</>
        : <>Off, each cell shows its first step only, and its scene stops on the moment that settles it; its ② button opens the next step. On, each cell shows where its later
        steps end. Where Magneto's setup hit: his best guaranteed outcome, taking at
        every step the follow-up whose worst result is the best. Where it didn't, or where every follow-up of his can be
        punished: the average, who comes out ahead with both sides mixing their good options. Picking a cell plays the
        line: the guaranteed one, or the follow-up and answer the two mixes play most.</> }] : []),
    { id: 'bad', label: 'Show bad options (mistimed setups)', on: bad, set: setBad, hint: 'bad options shown',
      desc: 'The attacker\'s mistimed setups (a meaty that comes late, a throw before the defender can be thrown), as extra columns.' },
  ];

  /** Magneto's own columns' headings and cells, drawn after the others and before the bad options */
  const ownHeads = owns.map(a => <th key={a.id} className={oc === a ? 'sel' : ''} title={a.desc}>
    <button type="button" onClick={() => setOwnPick(a.id)}>{a.short}</button></th>);
  const ownCells = (r: number) => owns.map(a => {
    // (with the assist called, the raw tag against his own columns isn't played yet)
    if (call && ROWS[r].id === 'tag') return <td key={a.id} className="na" title={`${ROWS[r].name} against ${a.name}: not tested yet`}>—</td>;
    const d = ROWS[r], J = ownP!.set.judge, id = ownRow(d.id), o = J(a.id, id, tr), chg = J(a.id, id, true).side !== J(a.id, id, false).side, on = r === di && oc === a;
    const go = () => { setCell([r, ai]); setOwnPick(a.id); };
    const n = vOwn(a.id, r), v = best ? n : null, say = `${o.title}${v ? `. ${v.text}${(v.more ?? []).map(x => ` ${x.text}`).join('')}` : ''}`;
    return <td key={a.id} className={(v ? v.side : o.side) + (o.basis === 'inferred' ? ' guess' : '') + (n ? ' two' : '') + (on ? ' sel' : '')} title={`${d.name} vs ${a.name}: ${say} (${o.basis})`}
      onClick={e => { if (e.target === e.currentTarget) go(); }}>
      <button type="button" className="cell-btn" aria-label={`${d.name} against ${a.name}: ${say}`} aria-pressed={on} onClick={go}>
        {v ? v.label : cellLabel(o)}{chg && <span className="chg">TR</span>}</button>
      {n && <button type="button" className="two-btn" aria-haspopup="dialog" aria-label={`Open the second step: ${d.name} against ${a.name}`} title="Open the second step" onClick={() => { go(); setTimeout(() => setOpenO(true)); }}>2</button>}</td>;
  });

  return <div className="explorer">
    {(() => { const gear = <SettingsGear items={settings} idle="Original game · no assist call" />;
      return headerSlot ? createPortal(gear, headerSlot) : gear; })()}
    {PICK_PAIRS && <CharPick att={pair[0]} def={pair[1]} set={(a, d) => setPair([a, d])} />}
    {classic ? <>
    <div className="legend"><span className="R">Ryu hits: {counts.R}</span><span className="M">Magneto hits: {counts.M}</span><span className="N">Neutral: {counts.N}</span>{counts.H > 0 && <span className="H">Double snapback: {counts.H}</span>}</div>
    <div className="ex-main">
      <div className="mx-area">
      <div className="matrix" ref={mxRef} inert={(open && !!D2 && !!st2) || (n2 && !!nb) || (openO && !!SO)}>
        <table className="mx">
          <thead><tr className="grp"><th />{groups.map(([b, n]) => <th key={String(b)} colSpan={n} className={b ? 'bad' : ''}>
            {b ? 'Bad options' : 'Setups'}</th>)}</tr>
          <tr><th className="corner">Ryu ↓ / Magneto → <a className="info" href="#about-explorer" title="Reading the matrix, on the About tab" aria-label="Reading the matrix (About)"><span aria-hidden="true">ⓘ</span></a></th>{cols.map(k => { const a = ATTACKS[k]; return <Fragment key={a.id}>{k === firstBad && ownHeads}<th className={(k === ai && !oc ? 'sel' : '') + (a.bad ? ' bad' : '') + (k === firstBad ? ' gap' : '')} title={a.desc}>
            <button type="button" onClick={() => setPick([di, k])}>{a.short}</button></th></Fragment>; })}{firstBad < 0 && ownHeads}</tr></thead>
          <tbody>{ROWS.map((d, r) => <tr key={d.id}>
            <th className={r === di ? 'sel' : ''} title={d.desc}><button type="button" disabled={barred(r)} onClick={() => setCell([r, ai])}>{d.short}</button>{!call && <ClockTag of={skip} d={ownRow(d.id)} tr={tr} />}</th>
            {barred(r) ? <td className="na" colSpan={cols.length + owns.length} title={grid[r][0].on.why.join(' ')}>{LABEL.no}</td> : cols.map(k => {
              const a = ATTACKS[k], c = grid[r][k], o = tr ? c.on : c.off, chg = c.on.side !== c.off.side, s2 = later(r, k), nx = hasNext(r, k), isN = !stOf(k, r) && nx;
              const st = stOf(k, r), after = st && D2?.states[st]?.kind === 'hit' ? ', after the hit' : ', after the block';
              const more = s2 ? moreOf(r, k) : [];
              const say = s2 ? `${o.title} Second step${isN ? '' : after}: ${s2.text}${more.map(x => ` ${x.text}`).join('')}` : o.title;
              return <Fragment key={a.id}>{k === firstBad && ownCells(r)}<td className={(s2 ? s2.side : o.side) + (nx ? ' two' : '') + (r === di && k === ai && !oc ? ' sel' : '') + (k === firstBad ? ' gap' : '')}
                title={`${d.name} vs ${a.name}: ${say}`} onClick={e => { if (e.target === e.currentTarget) choose(r, k); }}>
                <button type="button" className="cell-btn" aria-label={`${d.name} against ${a.name}: ${say}`} aria-pressed={r === di && k === ai && !oc} onClick={() => choose(r, k)}>
                  {s2 ? s2.label : cellLabel(o)}{chg && <span className="chg">TR</span>}</button>
                {nx && <button type="button" className="two-btn" aria-haspopup="dialog" aria-label={`Open the second step: ${d.name} against ${a.name}`}
                  title="Open the second step" onClick={e => { e.stopPropagation(); if (jumpOf(r, k) && !stOf(k, r)) { setPick([r, k]); setJgAt(`${r},${k}`); } else if (isN) { setPick([r, k]); setN2(true); } else openSecond(r, k); }}>2</button>}</td></Fragment>;
            })}{firstBad < 0 && !barred(r) && ownCells(r)}
          </tr>)}</tbody>
        </table>
        <div className="picked">
          <div className="o"><span className="who">Magneto</span><b>{(oc ?? ATTACKS[ai]).name}</b>{(oc ?? ATTACKS[ai]).desc}</div>
          <div className="o"><span className="who">Ryu</span><b>{ROWS[di].name}</b>{ROWS[di].desc}</div>
        </div>
        <p className="sub">Pick a row or column heading to read its option here.</p>
      </div>
      {jg && JG && <div className="second-ov" role="dialog" aria-label={`The second step: ${ROWS[di].name} against ${ATTACKS[ai].name}`} tabIndex={-1}
        ref={e => e?.focus()}>
        <div className="ov-head">
          <h4>The second step <span className="sub">{ROWS[di].name} against {ATTACKS[ai].name}, in the air</span></h4>
          <button type="button" className="ov-close" onClick={closeJ} aria-label="Close the second step (Esc)" title="Close (Esc)">✕</button>
        </div>
        <p className="sub">{THROWS.has(ATTACKS[ai].id) ? 'Ryu has left the ground before the throw can take him, so it comes out as Magneto\'s s.HP. ' : ''}In
          the air he guards (← from frame 5, the row) or doesn't block (↑ held, the same jump with no air guard), the bad choice. Pick one
          to play it beside.</p>
        <table className="mx sub2 hitlist"><thead><tr><th>Ryu in the air</th><th>Result</th></tr></thead>
          <tbody>{([['guard', '← air guard', JG.o], ['none', '↑ no guard', JG.n]] as const).map(([id, name, v]) =>
            <tr key={id}><th>{name}</th><td className={v.side + ((pickJ ?? 'guard') === id ? ' sel' : '')}>
              <button type="button" className="cell-btn" aria-pressed={(pickJ ?? 'guard') === id} onClick={() => setPickJ(id)} title={v.title}>{cellLabel(v)}</button></td></tr>)}</tbody>
        </table>
        <p className="pick2"><b>{(pickJ ?? 'guard') === 'guard' ? 'Air guard (←)' : 'No block (↑ held), the bad choice'}</b>: {((pickJ ?? 'guard') === 'guard' ? JG.o : JG.n).title}</p>
      </div>}
      {open && D2 && st2 && !third && <SecondOverlay D={D2} st={st2} title={`${ROWS[di].name} against ${ATTACKS[ai].name}`} onClose={close} pick={p2} setPick={setPick2}
        third={T3 ? (m, r) => twoNext(T3, st2, m, r) : undefined} onThird={(m, r) => { const b = T3 && twoNext(T3, st2, m, r); if (b) { setThird({ b, via: 'two' }); setPick3(null); } }} />}
      {openO && oc && SO && <OwnStep S={SO} dn="Ryu" title={`${ROWS[di].name} against ${oc.name}`} pick={pO} setPick={setPickO} onClose={closeO} />}
      {n2 && T3 && nb && !third && <StepOverlay T={T3} b={nb} title={`${ROWS[di].name} against ${ATTACKS[ai].name}`} onClose={closeN} pick={pN} setPick={setPickN}
        onNext={(m, r) => { const b = T3.bases[nb]?.cells[m]?.[r]?.next; if (b) { setThird({ b, via: 'new2' }); setPick3(null); } }} />}
      {third && T3 && <StepOverlay T={T3} b={third.b} title={`${ROWS[di].name} against ${ATTACKS[ai].name}, then ${third.via === 'two'
        ? (pick2 && D2 && st2 ? `${D2.ryu[pick2[1]]} against ${mag2Name(D2, st2, pick2[0])}` : '')
        : (pickN && nb ? `${ryuName(T3, pickN[1])} against ${magName(T3, nb, pickN[0])}` : '')}`}
        onClose={third.via === 'two' ? close : closeN} onBack={close3} pick={pick3} setPick={setPick3} />}
      </div>
      {oc && ownP ? <OwnPanel P={ownP} cast={ownCast} a={oc.id} d={ownRow(ROWS[di].id)} tr={tr} title={ROWS[di].name} scene2={sceneO} whole={best}>
        {!call && <ClockLine of={skip} a={oc.id} d={ownRow(ROWS[di].id)} tr={tr} dn="Ryu" title={`${ROWS[di].name} against ${oc.name}`} />}
        {best && VO && <><div className="step-of">Step 2, {afterOf(SO!)}</div><div className={'verdict ' + VO.side}>{VO.text}</div>
          {VO.more?.map(x => <div key={x.pick[0]} className={'verdict ' + x.side}>{x.text}{' '}<button type="button" className="open2" onClick={() => setPickO(x.pick)}>Play it</button></div>)}</>}
        {sceneO && <div className="step-of">Playing both steps{pickO && <>{' '}<button type="button" className="open2" onClick={() => setPickO(null)}>Back to {best ? 'the guaranteed line' : 'step 1'}</button></>}</div>}
      </OwnPanel> : <div className="panel">
        <h3>{ROWS[di].name} <span className="sub">against</span> {ATTACKS[ai].name} <span className="tt tested" title="Played in the game">tested</span>{' '}
          {/* why the cell comes out as it does: the rules and measurements behind it */}
          <Info title={`${ROWS[di].name} against ${ATTACKS[ai].name}`}>
            <ul className="why">{out.why.map((w, k) => <li key={k}>{w}</li>)}</ul>
          </Info></h3>
        {best && st2 && <div className="step-of">Step 1, the light</div>}
        <div className={'verdict ' + out.side}>{out.side === 'N' ? out.title : `${SIDE[out.side]}: ${out.title}`}{aheadSays(out) && `.${aheadSays(out)}`}</div>
        {!call && <ClockLine of={skip} a={ATTACKS[ai].id} d={ownRow(ROWS[di].id)} tr={tr} dn="Ryu" title={`${ROWS[di].name} against ${ATTACKS[ai].name}`} />}
        {BL && <div className={'verdict ' + BL.side}>{BL.text}</div>}
        {best && MO.map(x => <div key={x.pick[0]} className={'verdict ' + x.side}>{x.text}{' '}<button type="button" className="open2" onClick={() => setPick2(x.pick)}>Play it</button></div>)}
        {best && !BL && st2 && sv && <>
          <div className="step-of">Step 2, after the {D2?.states[st2]?.kind === 'hit' ? 'hit' : 'block'} (the cell's colour)</div>
          <div className={'verdict ' + sv.side}>{sv.text}</div>
        </>}
        {best && !BL && nb && nv && T3 && <>
          <div className="step-of">Step 2, {T3.bases[nb].title} (the cell's colour)</div>
          <div className={'verdict ' + nv.side}>{nv.text}</div>
        </>}
        {sceneJ && JG && <div className="step-of">Playing step 2: no block (↑ held) against {ATTACKS[ai].name}
          {' '}<button type="button" className="open2" onClick={() => setPickJ(null)}>Back to step 1</button></div>}
        {scene2 && D2 && st2 && pick2 && !scene3 && <div className="step-of">Playing step 2: {D2.ryu[pick2[1]]} against {mag2Name(D2, st2, pick2[0])}
          {' '}<button type="button" className="open2" onClick={() => setPick2(null)}>Back to step 1</button></div>}
        {sceneN && T3 && nb && pickN && !scene3 && <div className="step-of">Playing step 2: {ryuName(T3, pickN[1])} against {magName(T3, nb, pickN[0])}
          {' '}<button type="button" className="open2" onClick={() => setPickN(null)}>Back to step 1</button></div>}
        {scene3 && T3 && third && pick3 && <div className="step-of">Playing step 3: {ryuName(T3, pick3[1])} against {magName(T3, third.b, pick3[0])}
          {' '}<button type="button" className="open2" onClick={() => setPick3(null)}>Back to step 2</button></div>}
        {BL && onLine && !third && (scene2 || sceneN) && <div className="step-of">Playing the guaranteed line, every step</div>}
        <Player scene={scene} rows={rowsNow} who="Ryu"
          note={L?.fromDisc ? 'frame data read from the disc' : undefined}
          stage={sides ? undefined : <div className="nostage">{failed || L
            ? <>No sprites beside this page, so no one is drawn: they are the game's art, made from your own disc. Run <code>python
              tools/sprite_dump.py</code> and open <code>docs/design.html</code> from the repo.</>
            : 'Loading the sprites…'}</div>} />
      </div>}
    </div>
    </> : <OwnExplorer att={pair[0]} def={pair[1]} tr={tr} bad={bad} call={call} best={best} />}
  </div>;
}

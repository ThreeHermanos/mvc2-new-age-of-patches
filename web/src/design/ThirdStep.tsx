/* The explorer's later decision steps, measured in Flycast (tests/autotest/test_wakeup3.py,
   collected into wakeup3.json by wakeup3_results.py). A cell continues while its end state isn't
   neutral: the side free first can touch the other before he is free (wakeup_neutral.py). Its next
   step starts from that end state, both choosing again as it starts (the side still busy guards,
   or jumps, until he is free; his attacks come out on his first free frame):
     - a main cell with no measured second step links to a new second step (layer 2);
     - a second-step cell, old or new, links to one of the shared third steps (layer 3): many end
       the same way (who leads, by how much, how far apart), so each shared state is measured
       once, from one path, and linked from every cell that ends close to it.
   A third-step cell that still isn't neutral only says who leads, by how much: there is no
   fourth step.
   A cell's scene replays the steps before it as the explorer shows them (their own scenes, cut
   where the new step starts) and then the new step as the game played it: each side's position,
   facing and animation, frame by frame, from the run's log. */
import { useEffect, useRef, useState } from 'react';
import type { Actor, Scene, Seg, Spark } from './Duel';
import type { Row, Span, SpanKind } from './engine';
import { MAGNETO, RYU, type Loaded } from './frames';
import { poseAt } from './scene';

type Track = { segs: [number, number, number, number, number, number, number, number, number, 1 | -1, 'hit' | 'guard' | null][]; spans: [number, number, SpanKind][] };
export type T3Cell = { k: string; side: 'M' | 'R' | 'N'; score: number; at: number | null; dmg: { ryu: number; magneto: number } | null;
  free: { ryu: number | null; magneto: number | null } | null; adv: number | null; gap: number | null; blocks?: number[]; mblocks?: number[];
  /** the neutral rule on the cell's end: [neutral | open | terminal | unknown, why] */
  end: [string, string] | null; next: string | null; track?: { ryu?: Track; mag?: Track } };
type Game = { value: number; mag: Record<string, number>; ryu: Record<string, number>; mag_dominant: string[]; ryu_dominant: string[]; ryu_safe: string[] };
export type Base = { layer: 2 | 3; title: string; path: (string | boolean)[]; free: { ryu: number; magneto: number }; gap: number;
  mags: string[]; ryus: string[]; cells: Record<string, Record<string, T3Cell>>; game: Game | null };
export type ThirdData = { opts: { mag: Record<string, string>; ryu: Record<string, string>; whiff: Record<string, string> };
  bases: Record<string, Base>; links: { main: Record<string, { base: string }>; two: Record<string, { base: string }> } };

let bundled: Promise<ThirdData> | undefined;
const load = () => bundled ??= import('./wakeup3.json').then(m => (m.default ?? m) as unknown as ThirdData);

/** the measured later steps, once loaded */
export function useThirdData() {
  const [D, setD] = useState<ThirdData | null>(null);
  useEffect(() => { load().then(setD, () => setD(null)); }, []);
  return D;
}

/** a main cell's new second step (only the Shoryuken row changes with True Reversals) */
export const mainNext = (T: ThirdData, a: string, d: string, tr: boolean, call: boolean) => {
  const b = T.links.main[`${a}|${d}|${d === 'srk' && tr ? 1 : 0}|${call ? 1 : 0}`]?.base;
  return b && T.bases[b] ? b : null;
};
/** a measured second-step cell's shared third step */
export const twoNext = (T: ThirdData, st: string, m: string, r: string) => {
  const b = T.links.two[`${st}|${m}|${r}`]?.base;
  return b && T.bases[b] ? b : null;
};

export const magName = (T: ThirdData, b: string, m: string) => (b === 'srk_whiff' ? T.opts.whiff[m] : null) ?? T.opts.mag[m] ?? m;
export const ryuName = (T: ThirdData, r: string) => T.opts.ryu[r] ?? r;
/** the frame the step starts: the first side free */
export const startOf = (B: Base) => Math.min(B.free.ryu, B.free.magneto);

const list = (xs: string[]) => xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}`;
const lead = (c: T3Cell) => !c.adv ? 'even' : `${c.adv > 0 ? 'Magneto' : 'Ryu'} +${Math.abs(c.adv)}`;

/** a cell's text, short (for the matrix) */
export function short(c: T3Cell) {
  switch (c.k) {
    case 'hitR': return 'Magneto hits';
    case 'thrR': return 'Magneto throws';
    case 'hitM': return 'Ryu hits';
    case 'thrM': return 'Ryu throws';
    case 'tech': return 'tech';
    case 'blocked': return `Ryu blocks, ${lead(c)}`;
    case 'mblocked': return `Magneto blocks, ${lead(c)}`;
    default: return c.adv != null && c.end?.[0] === 'open' ? `nothing, ${lead(c)}` : 'neutral';
  }
}

/** a cell in words */
export function sentence(T: ThirdData, b: string, c: T3Cell, m: string, r: string, layer: number) {
  const at = c.at != null ? ` on frame ${c.at}` : '';
  const M = magName(T, b, m), R = ryuName(T, r);
  const after = c.adv == null ? '' : c.adv === 0 ? ' Afterwards both are free on the same frame.'
    : ` Afterwards ${c.adv > 0 ? 'Magneto' : 'Ryu'} is free first, by ${Math.abs(c.adv)}${c.gap != null && c.end?.[0] !== 'open' && c.end?.[0] !== 'neutral' ? `, ${Math.round(c.gap / (5 / 3))} dots apart` : ''}.`;
  const open = c.end?.[0] === 'open'
    ? layer >= 3 ? ` Not neutral yet (${c.end[1]}); the explorer stops at three steps.` : ` Not neutral yet (${c.end[1]}): a third step follows.`
    : '';
  switch (c.k) {
    case 'hitR': return `Magneto (${M}) hits Ryu${at} (${c.dmg?.ryu ?? 0} damage).${after}${open}`;
    case 'thrR': return `Magneto throws Ryu${at} (${c.dmg?.ryu ?? 0} damage).`;
    case 'hitM': return `Ryu (${R}) hits Magneto${at} (${c.dmg?.magneto ?? 0} damage).${after}${open}`;
    case 'thrM': return `Ryu throws Magneto${at} (${c.dmg?.magneto ?? 0} damage).`;
    case 'tech': return `A throw is broken${at}: both are knocked apart.${after}${open}`;
    case 'blocked': return `Ryu blocks${c.blocks?.length ? ` (frame ${c.blocks.join(', ')})` : ''} and nothing else lands.${after}${open}`;
    case 'mblocked': return `Magneto blocks${c.mblocks?.length ? ` (frame ${c.mblocks.join(', ')})` : ''} and nothing lands.${after}${open}`;
    default: return `Nothing lands.${after}${open}`;
  }
}

export type StepVerdict = { side: 'M' | 'R' | 'N'; head: string; tail: string; text: string };
/** the step's sub-game result, for the cell that leads to it */
export function stepVerdict(T: ThirdData, b: string): StepVerdict | null {
  const B = T.bases[b], G = B?.game;
  if (!G) return null;
  if (G.mag_dominant.length) return { side: 'M', head: 'Magneto', tail: G.mag_dominant.length === 1 ? '1 option beats all' : `${G.mag_dominant.length} options beat all`,
    text: `Magneto wins outright: ${list(G.mag_dominant.map(m => magName(T, b, m)))} each beat every answer.` };
  if (G.ryu_dominant.length) return { side: 'R', head: 'Ryu', tail: G.ryu_dominant.length === 1 ? '1 option beats all' : `${G.ryu_dominant.length} options beat all`,
    text: `Ryu wins outright: ${list(G.ryu_dominant.map(r => ryuName(T, r)))} each beat every option of Magneto's.` };
  if (G.ryu_safe.length) return { side: 'N', head: 'neutral', tail: `${G.ryu_safe.length} safe for Ryu`,
    text: `Neutral: against ${list(G.ryu_safe.map(r => ryuName(T, r)))} nothing of Magneto's lands.` };
  const side = G.value > 0.05 ? 'M' : G.value < -0.05 ? 'R' : 'N';
  const n = Math.round(G.value * 100);
  return { side, head: 'a guess', tail: `Magneto ${n > 0 ? '+' : ''}${n} in 100`, text: `A guess: Magneto's best mix wins ${n > 0 ? '+' : ''}${n} in 100 on balance.` };
}

/** the neutral rule, in words (the explorer's ⓘ) */
export const NEUTRAL_RULE = <>A step ends <b>neutral</b> when nobody is hit or thrown and the side free first can't touch the
  other before he is free too: a lead of 3 frames or less, or a lead too short for his quickest normal that reaches (its
  start-up, plus the frames walking in to its reach; reaches from the disc's boxes, walk speeds measured: Ryu 4 dots a
  frame, Magneto 3). Otherwise the cell isn't neutral yet and a next step follows, both choosing again
  as it starts. Mediums aren't counted: MvC2 has no medium button, a medium only comes chained from its light (the magic
  series). Three steps at most: a third step that still isn't neutral says who leads, by how much.</>;

/** a step's matrix, laid over the explorer's: as SecondOverlay, for the steps of wakeup3.json */
export function StepOverlay({ T, b, title, onClose, onBack, pick, setPick, onNext }: { T: ThirdData; b: string; title: string; onClose: () => void;
  /** a third step opened from a second: back to that second step, its cell still picked. Escape
   *  goes back one step, as it closes the second step back to the matrix */
  onBack?: () => void;
  pick: [string, string] | null; setPick: (p: [string, string]) => void; onNext?: (m: string, r: string) => void }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => { box.current?.focus(); }, [b]);
  const onEsc = onBack ?? onClose;
  useEffect(() => {
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape' && !document.querySelector('dialog[open]')) { e.preventDefault(); onEsc(); } };
    document.addEventListener('keydown', esc);
    return () => document.removeEventListener('keydown', esc);
  }, [onEsc]);
  const B = T.bases[b];
  if (!B) return null;
  const V = stepVerdict(T, b);
  const sel = pick && B.cells[pick[0]]?.[pick[1]];
  const nth = B.layer === 2 ? 'second' : 'third';
  return <div className="second-ov" role="dialog" aria-label={`The ${nth} step: ${title}`} tabIndex={-1} ref={box}>
    <div className="ov-head">
      <h4>The {nth} step <span className="sub">{title}</span></h4>
      <span className="ov-btns">
        {onBack && <button type="button" className="ov-close" onClick={onBack} aria-label="Back to the second step (Esc)" title="Back to the second step (Esc)">← Back</button>}
        <button type="button" className="ov-close" onClick={onClose} aria-label={onBack ? 'Close every step' : `Close the ${nth} step (Esc)`} title={onBack ? 'Close every step' : 'Close (Esc)'}>✕</button>
      </span>
    </div>
    <p className="sub"><b>{B.title}.</b> Ryu is free on frame {B.free.ryu} and Magneto on {B.free.magneto}, {Math.round(B.gap / (5 / 3))} dots apart
      {B.layer === 3 && <> (measured from one path that ends this way; each cell that links here ends with the same side
        ahead by a similar margin, at a distance that can differ by up to about 130 dots, so its scene puts Magneto
        at the measured distance where the step starts)</>}. Both choose again as the step starts: the side still busy goes on with the earlier step's move (in
      the run, he holds his guard or a jump) until he is free, and his part of the step starts there. Every cell is measured in Flycast.
      {' '}<a className="info" href="#about-steps" title="How a step is played, on the About tab" aria-label="How a step is played (About)"><span aria-hidden="true">ⓘ</span></a></p>
    {V && <div className={'verdict ' + V.side}>{V.text}</div>}
    <div className="ov-body">
      <div className="ov-table">
        <table className="mx sub2">
          <thead><tr><th>Ryu ↓ / Magneto →</th>{B.mags.map(m => <th key={m}>{magName(T, b, m)}</th>)}</tr></thead>
          <tbody>{B.ryus.map(r => <tr key={r}><th>{ryuName(T, r)}</th>{B.mags.map(m => {
            const c = B.cells[m]?.[r];
            if (!c) return <td key={m} className="na" title="Not measured">·</td>;
            const on = pick && pick[0] === m && pick[1] === r;
            const nx = B.layer === 2 && c.next && T.bases[c.next] ? c.next : null;
            return <td key={m} className={c.side + (on ? ' sel' : '') + (nx ? ' two' : '')} onClick={e => { if (e.target === e.currentTarget) setPick([m, r]); }}>
              <button type="button" className="cell-btn" onClick={() => setPick([m, r])} title={sentence(T, b, c, m, r, B.layer)}>{short(c)}</button>
              {nx && onNext && <button type="button" className="two-btn" aria-haspopup="dialog" aria-label={`Open the third step: ${ryuName(T, r)} against ${magName(T, b, m)}`}
                title="Open the third step" onClick={e => { e.stopPropagation(); setPick([m, r]); onNext(m, r); }}>3</button>}</td>;
          })}</tr>)}</tbody>
        </table>
        <p className="pick2">{sel && pick
          ? <><b>{ryuName(T, pick[1])}</b> against <b>{magName(T, b, pick[0])}</b>: {sentence(T, b, sel, pick[0], pick[1], B.layer)}</>
          : <span className="sub">Pick a cell to read it and play it beside.</span>}</p>
      </div>
    </div>
  </div>;
}

/* ---------- the scenes ---------- */
const LOOP_GROUPS = new Set([0, 3, 5, 6, 16]);

/** an earlier scene with its rows, cut for each side where the measured step takes it over, and
 *  the step's tracks played from there, shifted dt frames (the cell's own start against the
 *  shared step's) and dx dots (Ryu's position where the earlier scene leaves him). A side takes the
 *  step over on its own free frame (own: explorer frames): before it, a side still busy goes on
 *  with the earlier scene's move, not the move of the path the shared step was measured on */
export function spliceScene(L: Loaded, S0: Scene & { free: number }, rows0: Row[], own: { ryu: number; mag: number }, c: T3Cell, dt: number,
  say: { at: number; n: number; text: string }[]): (Scene & { free: number; rows: Row[] }) | null {
  const tr = c.track;
  if (!tr?.ryu || !tr.mag) return null;
  const lead = S0.free, t = Math.min(own.ryu, own.mag), T0 = t + lead - 1;
  const ryuC = L.chars[RYU]?.C, magC = L.chars[MAGNETO]?.C;
  const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
  // a segment the cut falls inside ends there and keeps its path: the line to the place on the cut
  // frame, and the rest of its arc (a parabola's first part is a parabola: its height scaled by c²)
  const cutSegs = (a: Actor, T: number) => a.segs.filter(s => s.at < T).map(s => {
    if (s.at + s.n <= T) return s;
    const c = (T - s.at) / Math.max(1, s.n), A = s.arc ?? 0;
    return { ...s, n: T - s.at, x1: lerp(s.x0, s.x1 ?? s.x0, c), y1: lerp(s.y0 ?? 0, s.y1 ?? s.y0 ?? 0, c) + 4 * A * c * (1 - c), arc: A ? A * c * c : undefined };
  });
  const posAt = (a: Actor, f: number) => {
    let s: Seg | null = null;
    for (const q of a.segs) if (q.at <= f) s = q;
    if (!s) return null;
    return lerp(s.x0, s.x1 ?? s.x0, Math.min(1, Math.max(0, (f - s.at) / Math.max(1, s.n))));
  };
  /** a track from step frame f on (a segment it starts inside begins at f) */
  type TSeg = Track['segs'][number];
  const from = (k: Track, f: number): TSeg[] => k.segs.filter(q => q[0] + q[1] > f).map(q => {
    if (q[0] >= f) return q;
    const [at, n, g, i, x0, x1, y0, y1, , face, tint] = q, kk = (f - at) / Math.max(1, n);
    return [f, at + n - f, g, i, lerp(x0, x1, kk), x1, lerp(y0, y1, kk), y1, 0, face, tint] as TSeg;
  });
  const ryuA = S0.actors.find(a => a.C === ryuC), magA = S0.actors.find(a => a.C === magC);
  if (!ryuA || !magA) return null;
  // each side's own frame, in the step's frames and the scene's
  const fR = own.ryu - dt, fM = own.mag - dt, TR = own.ryu + lead - 1, TM = own.mag + lead - 1;
  // a shared step measured with the two on the other sides of each other than here is played
  // mirrored (the game is the same either way round): each x turned about the middle, each facing turned
  const tAt = (k: Track, f: number) => { const q = k.segs.find(q => q[0] <= f && f < q[0] + q[1]) ?? k.segs[0]; return q ? lerp(q[4], q[5], Math.min(1, Math.max(0, (f - q[0]) / Math.max(1, q[1])))) : 0; };
  // where the earlier scene shows each side (its hit stops and pushes, the actor's dx, included)
  const shown = (a: Actor, f: number) => poseAt(a, f)?.x ?? posAt(a, f);
  const sR = shown(ryuA, T0), sM = shown(magA, T0), f0 = t - dt;
  const flip = sR != null && sM != null && Math.sign(sM - sR) * Math.sign(tAt(tr.mag, f0) - tAt(tr.ryu, f0)) < 0;
  const turned = (k: Track): Track => flip ? { ...k, segs: k.segs.map(q => { const m = [...q] as typeof q; m[4] = -q[4]; m[5] = -q[5]; m[9] = (-q[9]) as 1 | -1; return m; }) } : k;
  const ryuT = from(turned(tr.ryu), fR), magT = from(turned(tr.mag), fM);
  const rx = shown(ryuA, TR), mx = shown(magA, TM), r0 = ryuT[0], m0 = magT[0];
  if (rx == null || !r0) return null;
  // the game's x against the scene's. A shared step is measured from its own path, so the distance
  // between them can differ from this path's: the side that takes the step over first stays where the
  // earlier scene has him (Ryu when both do at once), and the other, still busy with the earlier
  // step's move (held in a guard, a move's end), is carried from where the earlier scene has him to
  // where the step's track takes him over, evenly over those frames, as a push would. Neither jumps.
  const magFirst = TM < TR && mx != null && !!m0;
  const dx = magFirst ? mx! - m0![4] : rx - r0[4];
  const segsOf = (k: TSeg[]): Seg[] => k.map(([at, n, g, i, x0, x1, y0, y1, arc, face, tint]) => ({
    at: at + dt + lead - 1, n, g, i, hold: !LOOP_GROUPS.has(g), x0: x0 + dx, x1: x1 + dx, y0, y1, arc: arc || undefined, face,
    tint: tint ?? undefined }));
  /** an actor's per-frame offsets (the actor's dx) to his own frame T, plus the carry: `by` dots,
   *  evenly from the step's start to T; from T on none (his track is the measured one, placed by dx) */
  const carried = (v: number[] | undefined, T: number, by: number) => {
    if (!v && !by) return v;
    const out: number[] = [];
    for (let f = 0; f < T; f++) out.push((v?.[Math.min(f, v.length - 1)] ?? 0) + (by && T > T0 ? by * Math.min(1, Math.max(0, (f - T0) / (T - T0))) : 0));
    return [...out, 0];
  };
  const ryuBy = magFirst ? r0[4] + dx - rx : 0, magBy = !magFirst && mx != null && m0 ? m0[4] + dx - mx : 0;
  const actors = S0.actors.map(a => a === ryuA ? { ...a, dx: carried(a.dx, TR, ryuBy), dy: carried(a.dy, TR, 0), segs: [...cutSegs(a, TR), ...segsOf(ryuT)] }
    : a === magA ? { ...a, dx: carried(a.dx, TM, magBy), dy: carried(a.dy, TM, 0), segs: [...cutSegs(a, TM), ...segsOf(magT)] } : a);
  const xAt = (k: TSeg[], f: number) => { const s = k.filter(q => q[0] + dt <= f).pop() ?? k[0]; return s ? s[4] + dx : 0; };
  const sparks: Spark[] = S0.sparks.filter(s => s.at < T0);
  const sp = (f: number, k: TSeg[], kind: Spark['kind']) => sparks.push({ at: f + lead - 1, n: 8, x: xAt(k, f), y: 60, kind });
  if (c.at != null && (c.k === 'hitR' || c.k === 'hitM')) sp(c.at + dt, c.k === 'hitR' ? ryuT : magT, 'hit');
  (c.blocks ?? []).forEach(f => sp(f + dt, ryuT, 'guard'));
  (c.mblocks ?? []).forEach(f => sp(f + dt, magT, 'guard'));
  const end = Math.max(...ryuT.map(s => s[0] + s[1]), ...magT.map(s => s[0] + s[1])) + dt;
  const labels = [...(S0.labels ?? []).filter(l => l.at < T0).map(l => l.at + l.n > T0 ? { ...l, n: T0 - l.at } : l),
    ...say.map(l => ({ ...l, at: l.at + lead - 1 }))];
  const NAME: Record<SpanKind, string> = { gu: 'guarding', ac: 'attacking', ai: 'in the air', su: 'start-up', re: 'recovery', iv: 'invincible', wk: 'walking' };
  const spansOf = (k: Track, f: number): Span[] => k.spans.filter(([, b]) => b > f).map(([a, b, kind]) => ({ a: Math.max(a, f) + dt, b: b + dt, k: kind, t: NAME[kind] }));
  const cutRow = (r: Row, T: number): Span[] => r.spans.filter(s => s.a < T).map(s => s.b > T ? { ...s, b: T } : s);
  const rows = rows0.map(r => r.label === 'Ryu' ? { ...r, spans: [...cutRow(r, own.ryu), ...spansOf(tr.ryu!, fR)] }
    : r.label === 'Magneto' ? { ...r, spans: [...cutRow(r, own.mag), ...spansOf(tr.mag!, fM)] } : { ...r, spans: cutRow(r, t) });
  return { actors, sparks, labels, total: Math.max(S0.total, end + lead + 10), free: lead, rows };
}

/** a step cell's scene: the earlier scene (with its rows) cut where this step starts, t (the
 *  cell's own first free frame after the earlier step), and the step as measured */
export function stepScene(T: ThirdData, L: Loaded | null, b: string, m: string, r: string, S0: (Scene & { free: number }) | null, rows0: Row[], t: number) {
  const B = T.bases[b], c = B?.cells[m]?.[r];
  if (!L || !S0 || !B || !c) return null;
  const dt = t - startOf(B);
  const nth = B.layer === 2 ? 'Step 2' : 'Step 3';
  const say = [{ at: t, n: 16, text: `${nth}: Magneto ${magName(T, b, m)}; Ryu ${ryuName(T, r)}.` }];
  if (c.at != null) say.push({ at: c.at + dt, n: 14, text: `Frame ${c.at + dt}: ${short(c)}.` });
  // each side takes the step over on the base's free frame for it (the side free first, on t)
  return spliceScene(L, S0, rows0, { ryu: B.free.ryu + dt, mag: B.free.magneto + dt }, c, dt, say);
}

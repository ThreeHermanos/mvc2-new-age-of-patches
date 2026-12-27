/* A pair's scenes as Flycast played them (docs/wakeup/magneto_<defender>.js, made by
   tests/autotest/cast_scenes.py from the wake-up tests' traces). Every fighter's animation and place is the
   trace's, its hit stops, shakes and pushes in them, so none of the contact rules are played over it; only
   the contacts' records (for the marks and the sounds) and where a spark lands are worked out here. */
import { loadScript } from '../moves/model';
import { type Cell, type Profile } from './allchars';
import { meetingPoint } from './boxstep';
import { MARK_DELAY, normalRecord, recordOf, type Contact } from './hitsim';
import { poseAt, type Actor, type Scene, type Seg, type Spark } from './scene';
import type { Cast, PairScene } from './pairscene';

/** [frame, length, group, animation, frames into it, still, facing, x0, x1, y0, y1] */
type Run = [number, number, number, number, number, number, 1 | -1, number, number, number, number];
type Who = 'r' | 'm' | 'p' | 'c';
/** f, e: its first and last frame; c: [frame, by, whom, kind, hit stop]; r, m, p, k's (the partner's) runs as [first, how many]
 *  pairs into the file's list; cam: the camera's eye as [frame, across, up] corners */
interface TracedCell { f: number; e: number; c: [number, Who, Who, 'hit' | 'guard' | 'throw' | 'armour', number][]; r?: number[]; m?: number[]; p?: number[]; k?: number[]; cam?: [number, number, number][] }
export interface TracedPair { runs: Run[]; cells: Record<string, TracedCell> }
declare global { interface Window { MVC2_WAKEUP?: Record<string, TracedPair> } }

/** the pair's recorded scenes (call: those with the defender's assist called), null where there are none (no file beside the page) */
export async function loadTraced(att: string, def: string, call = false): Promise<TracedPair | null> {
  const k = `${att}_${def}${call ? '_call' : ''}`;
  if (!window.MVC2_WAKEUP?.[k]) await loadScript(`wakeup/${k}.js`);
  return window.MVC2_WAKEUP?.[k] ?? null;
}
export const tracedKey = (c: Cell) => `${c.a}_${c.d}${c.tr ? '_tr' : ''}`;

const eyeOf = (cam: [number, number, number][], f0: number, n: number) => Array.from({ length: n }, (_, t) => {
  const f = f0 + t, k = Math.max(1, cam.findIndex(c => c[0] >= f)), [a, b] = [cam[Math.min(k, cam.length) - 1], cam[Math.min(k, cam.length - 1)]];
  const u = b[0] > a[0] ? Math.max(0, Math.min(1, (f - a[0]) / (b[0] - a[0]))) : 0;
  return { x: a[1] + (b[1] - a[1]) * u, rise: a[2] + (b[2] - a[2]) * u };
});
/** casts.cap: the defender's partner, the one a raw tag brings in */
interface TracedCasts { A: Cast; D: Cast; psy: Cast | null; cap?: Cast | null }
/** the recorded scene by its name in the file, nothing said over it */
export function tracedPlay(T: TracedPair, key: string, casts: TracedCasts, broke?: number): { S: PairScene; at: (f: number) => number } | null {
  const S = T.cells[key]; if (!S) return null;
  const free = 1 - S.f, total = S.e - S.f + 1, at = (f: number) => f + free - 1, actors: Actor[] = [], idx = new Map<Who, number>();
  const add = (w: Who, refs: number[] | undefined, c: Cast | null | undefined, team: 0 | 1, o: Partial<Actor>) => {
    if (!refs?.length || !c) return !refs?.length;
    const segs: Seg[] = [];
    for (let k = 0; k < refs.length; k += 2) for (let j = 0; j < refs[k + 1]; j++) {
      const [t, n, g, i, e, still, face, x0, x1, y0, y1] = T.runs[refs[k] + j];
      segs.push({ at: at(t), n, g, i, hold: false, e0: e, ...(still ? { still: true } : {}), x0, x1, y0, y1, face, traced: true });
    }
    idx.set(w, actors.length); actors.push({ C: c.C, pix: c.pix, segs, colour: 0, team, ...o });
    return true;
  };
  add('p', S.p, casts.psy, 1, { point: false, assist: true });
  // (the partner's sprites are still loading: no scene yet)
  if (!add('c', S.k, casts.cap, 0, { point: false, assist: true })) return null;
  add('m', S.m, casts.A, 1, { point: true, assist: false });
  add('r', S.r, casts.D, 0, { point: true, assist: false, front: true });
  const contacts: Contact[] = [], sparks: Spark[] = [];
  for (const [f, by, whom, kind, H] of S.c) {
    const t = at(f), k = idx.get(by), j = idx.get(whom); if (k == null || j == null || t >= total) continue;
    const C = actors[k].C, p = poseAt(actors[k], t) ?? poseAt(actors[k], t - 1); if (!p) continue;
    const r = recordOf(C, p.s.g, p.s.i) ?? normalRecord(C, p.s.g, p.s.i), b = (n: number) => r ? parseInt(r[1].substr(2 * n, 2), 16) : 0;
    const vector = (b(8) ^ 0x80) - 0x80, right = p.s.face > 0, struck = kind === 'armour' ? 'hit' as const : kind;
    contacts.push({ at: t, att: k, def: j, kind: struck, rec: r?.[0] ?? null, H, mark: b(0x0B), se: r ? b(0x0D) : 0xff, vector, steps: null, ...(kind === 'armour' ? { armour: true } : {}) });
    if (struck === 'throw') continue;
    const at0 = meetingPoint(actors[k], actors[j], t);
    sparks.push({ at: t + MARK_DELAY, n: 12, ...at0, kind: struck, by: actors[k].assist ? 'assist' : 'point', mark: b(0x0B), vector: right ? 32 - vector & 31 : vector & 31, ...(kind === 'armour' ? { armour: true } : {}) });
  }
  const cut = broke == null ? undefined : at(broke);
  if (cut != null && cut < total) {
    const [p, q] = [poseAt(actors[idx.get('r')!], cut), poseAt(actors[idx.get('m')!], cut)];
    if (p && q) sparks.push({ at: cut, n: 12, x: (p.x + q.x) / 2, y: 60, kind: 'tech' });
  }
  return { at, S: { actors, sparks, contacts, total, free, holds: [], rules: true, ...(cut != null ? { broke: cut } : {}), ...(S.cam ? { cam: eyeOf(S.cam, S.f, total) } : {}) } };
}

/** a pair page's cell: its recording, with the get-up and the verdict said on their frames */
export function tracedScene(T: TracedPair, cell: Cell, D: Profile, casts: TracedCasts): PairScene | null {
  const ev = cell.ev as { k: string; at?: number }, P = tracedPlay(T, tracedKey(cell), casts, ev.k === 'tech' ? ev.at : undefined); if (!P) return null;
  const { at, S } = P, { contacts, free, broke } = S;
  // what is said: the get-up, then the verdict on the frame it names
  const first = contacts!.find(c => ev.at == null || c.at >= at(ev.at) - 1) ?? contacts![0];
  const labels = [{ at: 0, n: Math.max(12, free - 1), text: `${D.name} gets up (${D.getUp} frames): can't be hit or thrown until it ends.` },
    { at: broke ?? (first ? Math.max(free, first.at) : at(6)), n: 40, text: cell.title }];
  return { ...S, labels };
}

/** Magneto against Ryu: a first-level cell's worked-out scene P played from its recording instead, on the same
 *  frames, with P's end and captions. A hit confirm keeps P: its launcher combo is not in the recording */
export function recordedScene<S extends Scene & { free: number }>(T: TracedPair | null, a: string, d: string, tr: boolean, call: boolean, P: S, ev: { k: string; at?: number; confirm?: number },
  casts: TracedCasts): S {
  if (!T || ev.confirm != null) return P;
  const R = tracedPlay(T, `${a}_${d}${tr && d === 'srk' ? '_tr' : ''}${call ? '_call' : ''}`, casts, ev.k === 'tech' ? ev.at : undefined);
  if (!R || R.S.free !== P.free) return P;
  const total = Math.min(P.total, R.S.total), before = <X extends { at: number }>(l: X[]) => l.filter(q => q.at < total);
  return { ...P, ...R.S, total, contacts: before(R.S.contacts ?? []), sparks: before(R.S.sparks), labels: P.labels };
}

/** Magneto against Ryu, a cell shown from the real knockdown (ryureal.ts): its own recording, on its own frames */
export function realScene<S extends Scene & { free: number }>(T: TracedPair | null, a: string, d: string, tr: boolean, P: S, said: string, at: number | undefined, casts: TracedCasts): S {
  const R = T && tracedPlay(T, `${a}_${d}${tr && (d === 'srk' || d === 'tag') ? '_tr' : ''}`, casts); if (!R) return P;
  return { ...P, ...R.S, labels: [{ at: 0, n: R.S.free - 1, text: 'Ryu gets up: he can\'t be hit or thrown.' }, { at: Math.max(R.S.free, R.at(at ?? 6)), n: 40, text: said }] };
}

/** Magneto against Ryu, a row played only as recorded (↑ on frame 1, then a move), to P's last frame (a recording may start later than P) */
export function recordedRow<S extends Scene & { free: number }>(T: TracedPair | null, a: string, d: string, P: S, said: string, at: number | undefined, casts: TracedCasts): S {
  const R = T && tracedPlay(T, `${a}_${d}`, casts); if (!R) return P;
  const total = Math.min(P.total - P.free + R.S.free, R.S.total), before = <X extends { at: number }>(l: X[]) => l.filter(q => q.at < total), first = at != null ? R.at(at) : R.at(6);
  return { ...P, ...R.S, total, contacts: before(R.S.contacts ?? []), sparks: before(R.S.sparks),
    labels: [{ at: 0, n: R.S.free - 1, text: 'Ryu gets up: he can\'t be hit or thrown.' }, { at: Math.max(R.S.free, first), n: 40, text: said }] };
}

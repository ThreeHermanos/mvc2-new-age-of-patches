/* With the Guaranteed outcome setting off a cell is its first decision, and its scene stops there: on the moment the
   cell's own result names (decidedAt), held long enough to read the reaction and never into anyone's next action. */
import type { Seg } from './scene';
import type { PairScene } from './pairscene';

export interface Said { side: string; short: string; title: string; ev: { k: string; at?: number; then?: number; brk?: number; blocked?: number; took?: number; over?: number } }
type S0 = Pick<PairScene, 'actors' | 'total' | 'free' | 'sparks'> & { contacts?: PairScene['contacts']; labels?: PairScene['labels'] };

/** frames shown after it: a hit or a block with its hit stop and the start of the reaction; a throw, to the ground */
const AFTER = 26, AFTER_THROW = 44;
/** the least of it, where someone else acts at once */
const LEAST = 8;
/** frames the last one stays up before the scene plays again (Player.tsx) */
const HOLD = 90;

/** the frame (1: the defender's first free) that decides what the cell says, null where nothing touches anyone */
export function decidedAt(o: Said): number | null {
  const { ev } = o;
  // (who is ahead comes from the last block, the assist's: a later "then … hits" is not what the cell says)
  if (/ ahead$/.test(o.short)) {
    const named = [...o.title.split(/; then |, then /)[0].matchAll(/on frame (\d+)/g)].map(m => +m[1]);
    if (named.length) return Math.max(...named);
  }
  // (a block that says who is ahead: the punish it allows is the next decision's)
  if (/^block/.test(o.short) && ev.blocked != null) return ev.blocked;
  if (ev.k === 'arm' && ev.brk != null) return ev.brk;
  if ((ev.k === 'trade' || ev.k === 'blk' && o.side === 'M') && ev.then != null) return Math.max(ev.at ?? 0, ev.then);
  // (took: a hit his armour takes, no lead for either)
  return ev.at ?? ev.blocked ?? ev.took ?? null;
}

/** the groups of animations that are an action of their own (moves/model.ts GROUPS): the normals, the throws, the command
 *  normals, the specials and the hypers; and a jump, a dash or flight from its first frame */
const attack = (s: Seg) => (s.g >= 7 && s.g <= 12) || s.g === 15 || (s.g >= 20 && s.g <= 22);
const move = (s: Seg) => s.g === 2 || s.g === 26 || (s.g === 1 && [0, 1, 2, 6, 7].includes(s.i));

/** the scene to its first decision */
export function firstDecision<S extends S0>(S: S, o: Said): S & { hold: number } {
  const points = S.actors.filter(a => a.point), free = S.free, guards = (S.contacts ?? []).filter(c => c.kind === 'guard' && c.at >= free);
  const assisted = /(blocks the Corridor)(?! on frame)/.test(o.title);
  // (a block its sentence gives no frame: the assist's where it names his, else the first)
  const seen = /^block/.test(o.short) ? (assisted ? guards.filter(c => S.actors[c.att]?.assist).pop() : undefined) ?? guards[0] : undefined;
  const said = decidedAt(o), named = seen && (assisted || said == null) ? seen.at - free + 1 : said;
  // (a special of several animations goes on: only a change of group starts another one)
  const starts = (segs: Seg[]) => segs.filter((s, k) => { const p = segs[k - 1]; return (attack(s) || move(s)) && !(p && p.g === s.g && ((p.i === s.i && (s.e0 ?? 0) >= (p.e0 ?? 0)) || s.g >= 15)); });
  let end: number;
  if (named != null) {
    const t = named + free - 1, after = /^thr/.test(o.ev.k) ? AFTER_THROW : AFTER;
    end = t + after;
    for (const a of points) for (const s of starts(a.segs)) if (s.at > t + 2) end = Math.min(end, Math.max(t + LEAST, s.at));
    // (someone else's hit or block after it isn't what the cell says; the same attack's own later hits are)
    const by = S.contacts?.find(c => Math.abs(c.at - t) <= 1);
    for (const c of S.contacts ?? []) if (c.at > t + 1 && by && c.att !== by.att) end = Math.min(end, Math.max(t + LEAST, c.at));
  } else {
    // nothing touches anyone: to the top of the jump that clears it, or until the first attacks have missed
    const D = points[points.length - 1], up = D?.segs.filter(s => s.at >= free - 1 && (s.y1 ?? 0) > 60) ?? [];
    const over = points.flatMap(a => a.segs.filter(s => attack(s) && s.at + s.n > free && s.at < free + 30).map(s => s.at + s.n));
    let top = up[0];
    for (const s of up) { if ((s.y1 ?? 0) < (top.y1 ?? 0)) break; top = s; }
    // (over: the frame a raw tag's kick has missed on, the partner landing)
    end = o.ev.over != null ? free + o.ev.over + 8 : Math.max(free + 19, o.ev.k === 'esc' && top ? top.at + top.n + 6 : Math.min(Math.max(0, ...over) + 4, free + 60));
  }
  const total = Math.min(S.total, Math.max(end, free + 8));
  if (total >= S.total) return { ...S, hold: HOLD };
  const before = <X extends { at: number }>(l: X[]) => l.filter(q => q.at < total);
  return { ...S, total, hold: HOLD, sparks: before(S.sparks), ...(S.contacts ? { contacts: before(S.contacts) } : {}), ...(S.labels ? { labels: before(S.labels) } : {}) };
}

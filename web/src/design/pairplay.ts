/* An any-pair cell's scene as the game plays it: pairscene.ts's plan through the rules the Magneto
   against Ryu scenes use (engine.ts sceneOf's order): the held guards (holdback.ts), the contact rules
   (hitsim.ts), the measured and coded motion (measured.ts, blow.ts), the push boxes (push.ts) and the
   camera's edges (camera.ts). The page draws this, tools/simulate.py films it and
   tests/autotest/pair_trace_check.ts compares it with the game frame by frame. */
import { playWalls } from './camera';
import { playHold } from './holdback';
import { playRules } from './hitsim';
import { playMeasured } from './measured';
import { playPush } from './push';
import { isUp, pairOf, type Cell, type MoveInfo, type Pair, type Profile } from './allchars';
import { jumpInAt, type Extras, type OwnOpt } from './ownsets';
import { addContact, hitAgain, laterHit, newContact, playFlights } from './flight';
import { followOf, follows } from './follow';
import { segAt } from './scene';
import { pairScene, type Cast, type OwnDraw, type PairScene } from './pairscene';
import { tracedScene, type TracedPair } from './traced';

/** traced: the pair's scenes as Flycast played them (traced.ts); cap: the partner a raw tag brings in */
export interface Casts { A: Cast; D: Cast; psy: Cast | null; cap?: Cast | null; traced?: TracedPair | null }

/** d: the defender's answer (its matrix id) */
export function playPair(P: PairScene, d: string): PairScene {
  let H = P;
  const play = (prev?: PairScene) => playWalls(playPush(playFlights(playMeasured(playRules(playHold(H, H.holds, true, prev), { pushBlock: d === 'pb', jumps: true }), d, undefined, true)), P.free - 29), true);
  /** played, then again with the guards timed by the frames it was played on */
  const settle = () => { let z = play(); if (H.holds.length) for (let k = 0; k < 2; k++) z = play(z); return z; };
  let S = settle();
  // a move's later hits (flight.ts), one at a time: each one's hit stop and slide decide the next
  // and the contacts of the moves that come after the first exchange, found by their boxes; a mash that has
  // met someone goes on to its next button
  const chained = new Set<number>();
  /** the plan's frame for the played scene's t in fighter k's move: the hit stops before it move the move */
  const planAt = (k: number, t: number) => {
    const s = segAt(S.actors[k], t); if (!s) return t;
    const h = H.actors[k].segs.filter(q => q.g === s.g && q.i === s.i && q.at <= s.at).pop();
    return h ? t - (s.at - h.at) : t;
  };
  for (let n = 0; n < 12; n++) {
    const m = (S.contacts ?? []).find(c => !chained.has(c.att) && !!S.chain?.(c.att, planAt(c.att, c.at), c.at));
    if (m) {
      chained.add(m.att);
      const pt = planAt(m.att, m.at);
      H = { ...H, actors: H.actors.map((a, k) => k !== m.att ? a : { ...a, segs: [...a.segs.filter(s => s.at <= pt).map(s => ({ ...s, n: Math.min(s.n, pt + 1 - s.at), ...(s.at + s.n > pt ? { chained: true } : {}) })), ...S.chain!(k, pt, m.at)!] }) };
    } else {
      const h = laterHit(S), c = newContact(S);
      if (h && (!c || h.at <= c.at)) H = hitAgain(H, h); else if (c) H = addContact(H, c); else break;
    }
    S = settle();
  }
  return S;
}

/** the longest a scene runs after the wake-up, for a reversal's landing */
const SPAN = 130;

/** a cell of the shared matrix (allchars.ts), played */
export function cellScene(cell: Cell, A: Profile, D: Profile, P: Pair, psy: MoveInfo | null, cast: Casts, own?: OwnDraw): PairScene {
  if (!follows(cell)) return playPair(pairScene(cell, A, D, P, psy, cast, own), cell.d);
  // the follow-up starts from where both are once the first exchange is over (follow.ts): the scene is
  // played without it, then with it. A punish the attacker gains nothing from ends there
  const S = playPair(pairScene(cell, A, D, P, psy, cast, own, null), cell.d), fu0 = followOf(S, cell, A, D);
  // (a reversal still in the air as the scene ends: he is punished as he lands, so the scene runs on to it)
  if (!fu0 && cell.ev.k === 'punish' && cell.side === 'M' && !cell.span) {
    const long = { ...cell, span: SPAN }, L = playPair(pairScene(long, A, D, P, psy, cast, own, null), cell.d), fl = followOf(L, long, A, D);
    if (fl) return cellScene({ ...long, span: Math.min(SPAN, fl.hit + 24) }, A, D, P, psy, cast, own);
  }
  // (the plan's frames don't have his own move's hit stops yet: playRules puts them in)
  const mi = S.actors.findIndex(a => a.point && a.team === 1), held = fu0 && segAt(S.actors[mi], fu0.from + S.free - 1);
  const H = !fu0 ? 0 : held?.pt != null ? held.at - held.pt : (S.contacts ?? []).filter(c => c.att === mi && c.kind !== 'throw' && c.at - S.free + 1 < fu0.from).reduce((n, c) => n + c.H, 0);
  const fu = fu0 && { ...fu0, lag: H };
  if (fu) return playPair(pairScene(cell, A, D, P, psy, cast, own, fu), cell.d);
  return cell.ev.k === 'punish' && cell.side === 'M' ? playPair(pairScene(cell, A, D, P, psy, cast, own), cell.d) : S;
}

/** a cell as the page shows it: played from its Flycast trace where the pair has one, else worked out */
export function shownScene(o: OwnOpt, cell: Cell, A: Profile, D: Profile, psy: MoveInfo | null, X: Extras | null, cast: Casts): PairScene | null {
  const S = cast.traced && tracedScene(cast.traced, cell, D, cast);
  // (with the assist called: a recording only)
  if (cell.call) return S || null;
  // (the raw tag's partner and the moves out of a jump start aren't planned: their scenes are recordings only)
  return S || (cell.d === 'tag' || isUp(cell.d) ? null : ownScene(o, cell, A, D, psy, X, cast));
}

/** a cell of the attacker's own setups (ownsets.ts), played: a column every attacker has is the shared
 *  one's scene, his own is drawn from its kind and its move */
export function ownScene(o: OwnOpt, cell: Cell, A: Profile, D: Profile, psy: MoveInfo | null, X: Extras | null, cast: Casts): PairScene {
  if (o.via === o.id) return cellScene(cell, A, D, pairOf(A, D, psy), psy, cast);
  if (o.kind === 'ioh2') { const A2: Profile = { ...A, ...(o.swapIn ?? {}) }; return cellScene({ ...cell, a: 'ioh' }, A2, D, pairOf(A2, D, psy), psy, cast); }
  const m = o.kind === 'dive' || o.kind === 'proj' ? X?.[A.slug]?.[o.move ?? o.id]?.m ?? null : o.move === 'jHK' ? A.jHK : A.jLK;
  const at = m && (o.kind === 'ji' || o.kind === 'dive') ? jumpInAt(A, D, m) : null;
  return cellScene(cell, A, D, pairOf(A, D, psy), psy, cast, { kind: o.kind, m, ...(at ? { jumpAt: at.k } : {}) });
}

/* The best guaranteed outcome of a step: Magneto's follow-up whose worst result, over every answer
   of Ryu's, is the best (the maximin), played against the answer that gives that worst result.
   The post-hit list (SecondStep.tsx) ranks the follow-ups this way, and the Guaranteed outcome
   setting (Explorer.tsx) follows it through the later steps after a setup that hit. */

export type Side = 'H' | 'M' | 'N' | 'R';
export type Judged = { side: Side; dmg?: { ryu: number; magneto: number } | null };

/** the sides from Magneto's worst to his best: Ryu hits, neutral, Magneto hits, a happy birthday */
const RANK: Record<Side, number> = { R: 0, N: 1, M: 2, H: 3 };

/** a result's worth to Magneto: its side first, then the damage he deals less the damage he takes */
export const worth = (c: Judged) => RANK[c.side] * 1000 + (c.dmg ? c.dmg.ryu - c.dmg.magneto : 0);

export type Line<C> = {
  /** Magneto's follow-up, and Ryu's answer that gives its worst result */
  m: string; r: string;
  /** that cell, and the result it leads to (the cell's own, or the best guaranteed of the step after it) */
  c: C; out: Judged;
  /** every answer of Ryu's gives the follow-up's own combo: Ryu can't change it */
  combos: boolean;
};

/** each follow-up at its worst, the best first; `value` gives a cell's result where it leads on to
 *  a later step (the cell's own otherwise). Ties keep the follow-ups' order */
export function lines<C extends Judged & { combo?: boolean | null }>(cells: Record<string, Record<string, C> | undefined>, mags: string[], ryus: string[],
  value: (m: string, r: string, c: C) => Judged = (_m, _r, c) => c): Line<C>[] {
  const out: Line<C>[] = [];
  for (const m of mags) {
    const rs = ryus.filter(r => cells[m]?.[r]);
    if (!rs.length) continue;
    let w: Line<C> | null = null;
    for (const r of rs) {
      const c = cells[m]![r]!, v = value(m, r, c);
      if (!w || worth(v) < worth(w.out)) w = { m, r, c, out: v, combos: false };
    }
    w!.combos = rs.every(r => cells[m]![r]!.combo);
    out.push(w!);
  }
  return out.map((l, i) => [l, i] as const).sort((a, b) => worth(b[0].out) - worth(a[0].out) || a[1] - b[1]).map(([l]) => l);
}


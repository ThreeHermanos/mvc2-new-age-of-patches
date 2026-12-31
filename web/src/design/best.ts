/* The best guaranteed outcome of a step: the attacker's follow-up whose worst result, over every answer
   of Ryu's, is the best (the maximin), played against the answer that gives that worst result.
   The post-hit list (SecondStep.tsx) ranks the follow-ups this way, and the Guaranteed outcome
   setting (Explorer.tsx) follows it through the later steps after a setup that hit.
   A result is ranked by its kind, never by its damage: any confirmed hit can go on into a combo that kills. */

export type Side = 'H' | 'M' | 'N' | 'R';
/** what a hit leaves: a snapback that catches the defender and the assist, with (double) or without (doubleNo) a way to launch the
 *  assist over and over after it; a hit confirm (a launch, an air combo, or free to act while the other is still in hit stun); a snapback that
 *  catches one; a hit or a throw nothing follows */
export type Kind = 'double' | 'confirm' | 'doubleNo' | 'snap' | 'hit';
export type Judged = { side: Side; kind?: Kind };

/** the kinds from the best. A double snapback is worth the most only where he can relaunch the assist */
const WORTH: Record<Kind, number> = { double: 5, confirm: 4, doubleNo: 3, snap: 2, hit: 1 };
export const KIND: Record<Kind, string> = { double: 'double snapback', confirm: 'hit confirm', doubleNo: 'double snapback', snap: 'snapback', hit: 'hit' };
/** why the double snapback leads, said behind the ⓘ of every second step */
export const WHY_DOUBLE = 'Outcomes are ranked by kind: double snapback, hit confirm, snapback, then a hit nothing follows. The double snapback is the best because the defender is gone and the assist is left alone on the screen: it easily kills a whole character, usually their best assist. That holds only where the attacker can launch the assist over and over after it, on the stage to the KO: an assist can\'t guard, and leaves only once he is let up. Damage isn\'t counted, because any confirmed hit can go on into a combo that kills.';

/** a result's worth to the attacker: the kind of hit he lands, less the kind he takes */
export const worth = (c: Judged) => c.side === 'N' ? 0 : (c.side === 'R' ? -1 : 1) * WORTH[c.kind ?? 'hit'];

export type Line<C> = {
  /** the attacker's follow-up, and the defender's answer that gives its worst result */
  m: string; r: string;
  /** that cell, and the result it leads to (the cell's own, or the best guaranteed of the step after it) */
  c: C; out: Judged;
  /** every answer of Ryu's gives the follow-up's own combo: Ryu can't change it */
  combos: boolean;
};

/** each follow-up at its worst, the best first; `value` gives a cell's result where it leads on to
 *  a later step (the cell's own otherwise). Ties keep the follow-ups' order, which is from the one that
 *  combos on the most defenders */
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

/** the guaranteed lines of a step after a hit, one of each kind, the best first: his choice. A snapback on one alone isn't listed beside one on both */
export function choices<C>(ls: Line<C>[]): Line<C>[] {
  const got = ls.filter((l, i) => l.combos && (l.out.side === 'M' || l.out.side === 'H') && ls.findIndex(x => x.combos && (x.out.kind ?? 'hit') === (l.out.kind ?? 'hit')) === i);
  const both = got.some(l => l.out.kind === 'double' || l.out.kind === 'doubleNo');
  return got.filter((l, i) => (l.out.kind ?? 'hit') !== 'hit' && !(both && l.out.kind === 'snap') || i === 0);
}

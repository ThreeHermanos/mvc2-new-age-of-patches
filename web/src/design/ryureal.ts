/* Magneto against Ryu: the first-level cells whose punish has no second step to hold it, with the verdict Flycast gave
   from the real knockdown (ryu_real.json and docs/wakeup/magneto_ryu_real.js, made by tests/autotest/ryu_real.py).
   engine.ts keeps its own verdict: its scenes and the tests of its rules go by that one (base). */
import REAL from './ryu_real.json';
import type { Outcome } from './engine';

type Said = Pick<Outcome, 'side' | 'short' | 'title' | 'ev'>;
const CELLS = (REAL as unknown as { cells: Record<string, Said> }).cells;
export type Shown = Outcome & { base?: Outcome };

/** the cell as the page shows it (only the two reversal rows and the raw tag change with True Reversals) */
export function shownCell(a: string, d: string, tr: boolean, call: boolean, o: Outcome): Shown {
  const v = call ? undefined : CELLS[`${a}|${d}|${tr && (d === 'srk' || d === 'tag') ? 1 : 0}`];
  return v ? { ...o, ...v, why: [`Played in Flycast from the real knockdown: ${v.title.charAt(0).toLowerCase()}${v.title.slice(1)}.`, ...o.why], base: o } : o;
}

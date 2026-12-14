/* The wake-up explorer's attacker sets beyond Magneto against Ryu (engine.ts). Each set is one
   attacker's own options against one defender's own wake-up options, worked out from the game's
   rules and both characters' frame data, with the reasons in words. Add an attacker by writing
   a set (sentinel.ts is the model) and listing it in SETS.

   Sides keep the explorer's colours: 'M' the attacker comes out ahead (red), 'R' the defender
   does (green), 'N' neither. Frames are the defender's: 1 is his first free frame. */
import type { Side } from './engine';
import { SENTINEL_MAGNETO } from './sentinel';

export interface XOption { id: string; name: string; short: string; desc: string; bad?: boolean; tr?: boolean }
/** an option the attacker or defender doesn't have here, and why */
export interface XLack { id: string; name: string; why: string }
/** how a verdict is known: the disc's data, a rule of the code, a guess from both, or a test */
export type XBasis = 'data' | 'rule' | 'inferred' | 'measured';
/** what happens between them; by: 'att' the attacker, 'psy' his assist. `then`: the frame the
 *  gainer's follow-up lands; `by` on a defender's hit names his move */
/** follow: a side ahead without a hit acts on it from frame `start` (the tests play it out; by:
 *  the frame the other side is free, the deadline; miss: the lead is played out and reaches
 *  nothing, the measured reason in `why`; try: the approaches it was played out with; apart:
 *  the units between them when the gainer can move, which picks the closest call a test plays
 *  when nothing fits in time) */
export type XEv = { why?: string; follow?: { side: 'M' | 'R'; start: number; by?: number; miss?: boolean; try?: string[]; apart?: number } } & (
  | { k: 'hitD'; at: number; how: 'hi' | 'lo' | 'cr' | 'air'; by: 'att' | 'psy'; then?: number; chain?: string }
  | { k: 'blk'; at: number; crouch: boolean; by: 'att' | 'psy'; pb?: boolean; then?: number; punish?: string }
  | { k: 'thrD'; at: number }
  | { k: 'tech'; at: number }
  | { k: 'thrA'; at: number }
  | { k: 'hitA'; at: number; by: string; arm?: number }
  | { k: 'arm'; at: number; by: string; then: number }
  /** the attacker blocks the defender's move (the bait); punish: his follow-up */
  | { k: 'blkA'; at: number; by: string; punish?: string }
  /** both are hit (by: the defender's move) */
  | { k: 'trade'; at: number; by: string }
  | { k: 'esc' }
  | { k: 'none' });
export interface XCell { a: string; d: string; tr: boolean; side: Side; short: string; title: string; why: string[]; ev: XEv; basis: XBasis }
/** a knockdown the attacker can set up from: the frame he is free on (defender's frames) */
export interface XKnockdown { id: string; name: string; free: number | null; lies: boolean | null; roll: boolean | null; basis: XBasis; note: string }
export interface AttackerSet {
  slug: string;
  attacker: { id: number; name: string };
  defender: { id: number; name: string };
  knockdowns: XKnockdown[];
  /** the knockdown the matrix is worked out after */
  kd: string;
  attacks: XOption[];
  defences: XOption[];
  /** the attacker's options that don't exist here, and the defender's */
  lacks: XLack[];
  dLacks: XLack[];
  judge(a: string, d: string, tr: boolean): XCell;
}

export const SETS: AttackerSet[] = [SENTINEL_MAGNETO];
export const setFor = (att: number, def: number) => SETS.find(s => s.attacker.id === att && s.defender.id === def) ?? null;

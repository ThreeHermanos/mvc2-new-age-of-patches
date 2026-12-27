/* The wake-up with Captain Commando called (A1 in the get-up; Ryu for Captain Commando himself): what Flycast
   showed of every option but the raw tag, which an assist on screen rules out. call_measured.json is made by
   tests/autotest/call_measured.py from test_pair_call.py's traces, and docs/wakeup/<pair>_call.js are its scenes. */
import CALLM from './call_measured.json';
import type { Cell, Profile } from './allchars';
import type { OwnMatrix } from './ownsets';

/** what the assist did: hit, was blocked, met nobody, left (his point was hit or thrown as he landed), or never attacked */
type Fate = 'hit' | 'block' | 'whiff' | 'leave' | 'none';
type Called = Pick<Cell, 'side' | 'short' | 'title' | 'ev'> & { cap: Fate; in?: number; /** his landing, where a hyper's flash held him in the air */ land?: number };
const MEASURED = CALLM as unknown as Record<string, Record<string, Called>>;

export const calledCell = (att: string, def: string, a: string, d: string, tr: boolean): Called | undefined => MEASURED[`${att}|${def}`]?.[`${a}|${d}|${tr ? 1 : 0}`];
/** the call's own rules, said with every cell */
export function callWhy({ cap: fate, in: on = 1, land }: Called, dn: string, own: boolean): string[] {
  const pn = own ? 'Ryu' : 'Captain Commando', at = own ? 'attack' : 'Captain Corridor';
  return [`The assist press is kept for 16 frames, which carries the call through the get-up: ${pn} jumps in on frame ${on} and lands on ${land ?? on + 22}${land ? ', held in the air by the hyper\'s flash' : ''}.`,
    fate === 'leave' ? `As he lands he looks at ${dn} once: hit, knocked down or being thrown on that frame, ${dn} sends him away without attacking.`
      : fate === 'none' ? `${pn} didn't get to attack.` : `As he lands ${dn} isn't in hit stun or being thrown, so his ${at} starts and plays out whatever happens to ${dn} after.`];
}
/** a pair's matrix with the call */
export function withCall(m: OwnMatrix, D: Profile): OwnMatrix {
  const own = D.slug === 'captain_commando';
  return { ...m, cells: m.cells.map(c => {
    if (c.short === 'n/a') return c;
    const base = { ...c, call: true, uses: [] };
    if (c.d === 'tag') return { ...base, side: 'N' as const, short: '—', title: 'Not possible: the assist is on screen', why: ['The raw tag needs every partner off the screen (pl_change_ck), so once an assist is called the press does nothing until he has left.'], ev: { k: 'none' as const }, basis: 'rule' as const };
    const v = calledCell(m.attacker, D.slug, c.a, c.d, c.tr);
    if (!v) return { ...base, side: 'N' as const, short: '…', title: 'Not tested with the assist call', why: [], ev: { k: 'none' as const }, basis: 'inferred' as const };
    const { cap: _, in: __, land: ___, ...cell } = v;
    return { ...base, ...cell, basis: 'measured' as const, why: [`Played in Flycast: ${v.title}.`, ...callWhy(v, D.name, own)] };
  }) };
}

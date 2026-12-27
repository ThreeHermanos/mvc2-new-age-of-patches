/* Magneto's timed air setups, per defender: where he stands and the frame of each input, as the
   all-characters test plays them (tests/autotest/test_wakeup_all.py TRI_JUMP, TRI_DEF, TRI_K,
   DASHPSY_RYU, DASHPSY_DEF: calibrated in the game). Distances in dots, frames as the matrix counts
   them (1 = the defender's first free frame). */
import type { Act } from './course';

/** the gap, the super jump's frame (its first of two frames crouched), the air dash's, the kick's */
const TJF: [number, number, number, number] = [150, -17, -7, -5], TJX: [number, number, number, number] = [74, -24, -10, -5];
const TJX_DEF: Record<string, [number, number, number, number]> = {
  iron_man: [74, -24, -10, -6], war_machine: [74, -24, -10, -6], dhalsim: [89, -24, -10, -6], cyclops: [94, -24, -10, -6], colossus: [104, -24, -10, -6],
};
/** the whole ↓+LK tri-jump this many frames sooner */
const TJF_EARLY: Record<string, number> = { servbot: 1 };
/** the assist and the jump over: the gap from which he clears a longer body */
const DASHPSY_LONG = new Set(['anakaris', 'cable', 'captain_america', 'guile', 'marrow', 'ruby_heart', 'sabretooth', 'shuma_gorath', 'silver_samurai', 'storm', 'tron']);

export function magnetoSetup(a: string, def: string): { gap: number; acts: Act[] } | null {
  const tri = ([gap, sj, dash, kick]: [number, number, number, number], dir: 'up' | 'fwd', an: [number, number], n: number, k = 0) => ({ gap, acts: [
    { at: sj + 2 - k, do: 'sjump', dir }, { at: dash - k, do: 'dash', dir: 'down' }, { at: kick - k, do: 'hit', an, n }] as Act[] });
  switch (a) {
    case 'tjf': return tri(TJF, 'up', [12, 3], 22, TJF_EARLY[def] ?? 0);
    case 'tjx': return tri(TJX_DEF[def] ?? TJX, 'fwd', [12, 2], 60);
    case 'dashpsy': return { gap: DASHPSY_LONG.has(def) ? 130 : 110, acts: [{ at: -22, do: 'jump', dir: 'fwd' }, { at: -10, do: 'dash', dir: 'fwd' }] };
  }
  return null;
}

/** the defenders Magneto is still getting up from his sweep beside until frame -23 (traced: he stands from -22);
 *  beside the rest he has stood since -42 */
export const SWEEP_LATE = new Set(['amingo', 'anakaris', 'blackheart', 'cable', 'captain_commando', 'colossus', 'dhalsim', 'doom', 'juggernaut', 'magneto',
  'marrow', 'omega_red', 'sabretooth', 'sentinel', 'zangief']);

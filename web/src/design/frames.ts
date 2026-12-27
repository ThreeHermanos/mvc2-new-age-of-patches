/* The frame data the explorer works from: read from the disc's animations and hit records when
   the move viewer's data is beside the page (docs/sprites/, made on your computer by
   tools/sprite_dump.py), else the same numbers as this project read them (FALLBACK). */
import { animAt, chain, dur, fbox, inflate, loadChar, loadShared, type CharData } from '../moves/model';
import { guardTime } from './profile';

export const RYU = 0x00, MAGNETO = 0x2C, PSYLOCKE = 0x08, CAPTAIN_COMMANDO = 0x38;

/** an animation's timing: the game frame its attack box first shows (1 = the first frame), how
 *  many frames it shows, how long the whole animation runs, and how many frames from its start
 *  have neither a hurt box nor a throw box (inv: can't be hit or thrown) */
export interface Timing { startup: number; active: number; total: number; inv?: number }
/** what a hit record says that the explorer uses */
/** guardStun: the guard stun it sets (pl_dmg.c guard_char_set, profile.ts guardTime); null only in
 *  the fallback table, where guardStunOf works it out from the level */
export interface Rec { damage: number; guard: 'mid' | 'overhead' | 'low' | 'unblockable'; level: number; hitstop: number; guardStun: number | null }
/** a record's guard stun: its own, else (the fallback table: normals) guard_char_set's by level, 11,
 *  14 or 18 */
export const guardStunOf = (r?: Rec | null) => r?.guardStun ?? ({ 1: 11, 2: 14 } as Record<number, number>)[r?.level ?? 3] ?? 18;
/** frames from a guarded contact to the guard's end: the hit stop, then the guard stun counted down
 *  (act_guard, act_air_guard_hold), free on the frame after */
export const guardHeldOf = (r?: Rec | null) => (r?.hitstop ?? 10) + guardStunOf(r) + 1;
export interface MoveData extends Timing { anim: [number, number]; rec?: Rec; fromDisc: boolean }

/** the moves the explorer uses: character, animation, hit record (-1 none) */
export const MOVES = {
  ryuSrkL: [RYU, 21, 2, 51], ryuSrkH: [RYU, 21, 3, 55], ryuCrLP: [RYU, 9, 0, 6], ryuStepHP: [RYU, 20, 0, -1], ryuSHP: [RYU, 7, 2, 2],
  ryuGetUp: [RYU, 17, 0, -1], ryuRollB: [RYU, 17, 3, -1], ryuRollF: [RYU, 17, 2, -1], ryuJump: [RYU, 1, 0, -1], ryuShinku: [RYU, 22, 4, 85],
  magCrLK: [MAGNETO, 10, 0, 9], magJLK: [MAGNETO, 12, 0, 15], magJDLK: [MAGNETO, 12, 3, 18], magSHP: [MAGNETO, 7, 2, 2], magLaunch: [MAGNETO, 20, 7, 65],
  magCrMK: [MAGNETO, 10, 1, 10], magThrow: [MAGNETO, 15, 0, -1], magDash: [MAGNETO, 2, 0, -1], magJump: [MAGNETO, 1, 1, -1],
  magAirDash: [MAGNETO, 26, 2, -1], magSLK: [MAGNETO, 8, 0, 3], magSLP: [MAGNETO, 7, 0, 0], magSHK: [MAGNETO, 8, 2, 5],
  magJHK: [MAGNETO, 12, 2, 17], magCrLP: [MAGNETO, 9, 0, 6], ryuCrHP: [RYU, 9, 2, 8], ryuCrMP: [RYU, 9, 1, 7],
  psyBlade: [PSYLOCKE, 21, 12, 60],
  // (the Corridor's shot is an effect: an assist's takes record 64, shl38_00_corridor_init)
  capCorridor: [CAPTAIN_COMMANDO, 22, 8, 64],
} as const;
export type MoveKey = keyof typeof MOVES;

/** as tools/sprite_dump.py's data gives them (checked against docs/) */
const FALLBACK: Record<MoveKey, Omit<MoveData, 'anim' | 'fromDisc'>> = {
  ryuSrkL: { startup: 4, active: 14, total: 40, inv: 13, rec: { damage: 20, guard: 'mid', level: 3, hitstop: 10, guardStun: null } },
  ryuSrkH: { startup: 5, active: 22, total: 49, inv: 14, rec: { damage: 20, guard: 'mid', level: 3, hitstop: 10, guardStun: null } },
  ryuCrLP: { startup: 4, active: 3, total: 15, rec: { damage: 4, guard: 'mid', level: 1, hitstop: 10, guardStun: null } },
  ryuCrMP: { startup: 7, active: 4, total: 20, rec: { damage: 8, guard: 'mid', level: 2, hitstop: 11, guardStun: null } },
  ryuStepHP: { startup: 23, active: 8, total: 50, rec: { damage: 13, guard: 'mid', level: 3, hitstop: 12, guardStun: null } },
  ryuSHP: { startup: 9, active: 3, total: 27, rec: { damage: 13, guard: 'mid', level: 3, hitstop: 12, guardStun: null } },
  ryuGetUp: { startup: 0, active: 0, total: 30 },
  ryuRollB: { startup: 0, active: 0, total: 30, inv: 30 },
  ryuRollF: { startup: 0, active: 0, total: 42, inv: 42 },
  ryuJump: { startup: 0, active: 0, total: 46 },
  ryuShinku: { startup: 0, active: 0, total: 45, rec: { damage: 4, guard: 'mid', level: 3, hitstop: 6, guardStun: null } },
  magCrLK: { startup: 2, active: 4, total: 14, rec: { damage: 4, guard: 'low', level: 1, hitstop: 10, guardStun: null } },
  magJLK: { startup: 3, active: 10, total: 23, rec: { damage: 4, guard: 'overhead', level: 1, hitstop: 10, guardStun: null } },
  magJDLK: { startup: 3, active: 11, total: 22, rec: { damage: 4, guard: 'overhead', level: 1, hitstop: 10, guardStun: null } },
  magSHP: { startup: 6, active: 7, total: 36, rec: { damage: 13, guard: 'mid', level: 3, hitstop: 10, guardStun: null } },
  magLaunch: { startup: 7, active: 8, total: 39, rec: { damage: 14, guard: 'mid', level: 3, hitstop: 10, guardStun: null } },
  magCrMK: { startup: 3, active: 8, total: 31, rec: { damage: 7, guard: 'low', level: 2, hitstop: 10, guardStun: null } },
  magThrow: { startup: 0, active: 0, total: 72 },
  magDash: { startup: 0, active: 0, total: 35 },
  magJump: { startup: 0, active: 0, total: 46 },
  magAirDash: { startup: 0, active: 0, total: 8 },
  magSLK: { startup: 7, active: 6, total: 22, rec: { damage: 4, guard: 'mid', level: 1, hitstop: 10, guardStun: null } },
  magSLP: { startup: 3, active: 3, total: 14, rec: { damage: 4, guard: 'mid', level: 1, hitstop: 10, guardStun: null } },
  magCrLP: { startup: 4, active: 3, total: 17, rec: { damage: 4, guard: 'mid', level: 1, hitstop: 10, guardStun: null } },
  magSHK: { startup: 7, active: 20, total: 42, rec: { damage: 9, guard: 'mid', level: 3, hitstop: 10, guardStun: null } },
  magJHK: { startup: 7, active: 6, total: 27, rec: { damage: 9, guard: 'overhead', level: 3, hitstop: 10, guardStun: 14 } },
  ryuCrHP: { startup: 10, active: 5, total: 35, rec: { damage: 13, guard: 'mid', level: 3, hitstop: 12, guardStun: null } },
  psyBlade: { startup: 4, active: 31, total: 34, rec: { damage: 14, guard: 'mid', level: 2, hitstop: 10, guardStun: 18 } },
  capCorridor: { startup: 14, active: 8, total: 49, rec: { damage: 20, guard: 'mid', level: 0, hitstop: 12, guardStun: 18 } },
};

const GUARD: Record<number, Rec['guard']> = { 0: 'mid', 2: 'overhead', 4: 'low', 8: 'unblockable' };
export function readRec(hex: string | undefined): Rec | undefined {
  if (!hex) return undefined;
  const b = hex.match(/../g)!.map(x => parseInt(x, 16));
  return { damage: b[0], guard: GUARD[b[2] & 15] ?? 'mid', level: (b[3] >> 4) & 7, hitstop: b[5], guardStun: guardTime(hex) };
}
/** an animation's timing: the first and last frame with an attack box (the frame's box set,
 *  entries 0 and 1) */
export function timing(C: CharData, g: number, i: number): Timing | null {
  const p = animAt(C, g, i); if (!p) return null;
  let t = 0, first = -1, last = -1, inv = 0, open = true;
  for (const f of chain(C, p).frames) {
    const d = dur(f), b = fbox(C, f);
    // entry 1 with 0x8000 set is the box a throw catches (every standing frame has one), not an attack
    if ((b[0] & 0x1fff) || (!(b[1] & 0x8000) && (b[1] & 0x1fff))) { if (first < 0) first = t; last = t + d; }
    // entries 2 to 5 are the hurt boxes, 6 the box a throw takes hold of
    if (open && !b[2] && !b[3] && !b[4] && !b[5] && !b[6]) inv += d; else open = false;
    t += d;
  }
  return { startup: first < 0 ? 0 : first + 1, active: first < 0 ? 0 : last - first, total: t, ...(inv ? { inv } : {}) };
}

export interface Loaded { chars: Record<number, { C: CharData; pix: Uint8Array }>; moves: Record<MoveKey, MoveData>; fromDisc: boolean }

/** every move's data, from the disc when it is there */
export function fallbackMoves(): Record<MoveKey, MoveData> {
  const out = {} as Record<MoveKey, MoveData>;
  (Object.keys(MOVES) as MoveKey[]).forEach(k => { const [, g, i] = MOVES[k]; out[k] = { ...FALLBACK[k], anim: [g, i], fromDisc: false }; });
  return out;
}

export async function loadAll(): Promise<Loaded> {
  await loadShared();
  const chars: Loaded['chars'] = {};
  for (const id of [RYU, MAGNETO, PSYLOCKE, CAPTAIN_COMMANDO]) {
    const C = await loadChar(id); if (!C) continue;
    chars[id] = { C, pix: await inflate(C.pixels) };
  }
  const moves = fallbackMoves();
  let fromDisc = false;
  (Object.keys(MOVES) as MoveKey[]).forEach(k => {
    const [id, g, i, r] = MOVES[k], c = chars[id]; if (!c) return;
    const t = timing(c.C, g, i); if (!t) return;
    // an animation with no attack box keeps the length the scene needs, the rest of the fallback
    moves[k] = { ...moves[k], ...(r >= 0 && t.startup ? t : { total: t.total, inv: t.inv }), rec: r >= 0 ? readRec(c.C.records[r]) ?? moves[k].rec : moves[k].rec, fromDisc: true };
    fromDisc = true;
  });
  return { chars, moves, fromDisc };
}

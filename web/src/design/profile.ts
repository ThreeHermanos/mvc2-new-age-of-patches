/* The simulation's values for a character, by character number (pl_type, 0x00 Ryu ... 0x3A
   Servbot). Each comes from the game's own tables where the game keeps it (the decompilation's
   chrmove.c, chrdef.c and the characters' act code), with a value measured in Flycast
   (measured_motion.json, tools/measure_motion.py) taking its place where there is one. A rule
   asks here by character number and animation, never by name, so a character the data covers
   plays by the same rules as Ryu and Magneto. docs/media-simulation.md ("Adding a character")
   lists which values are read, which are measured and which rules are still the current cast's. */
import MM from './measured_motion.json';

const M = MM as unknown as { pace?: Record<string, Record<string, number>> };

/** walk_spd_tbl (chrmove.c): forward and back walking speed, 256ths of a dot a frame
 *  (pl_walk_spd_set; 1/256 game unit × 5/3 is the same speed in game units) */
export const WALK_SPD: [number, number][] = [[1024,-768],[512,-448],[1024,-768],[832,-704],[576,-512],[896,-768],[1024,-768],[768,-640],[896,-768],[1024,-768],[768,-640],[640,-512],[1024,-768],[512,-384],[1024,-768],[576,-512],[1024,-768],[1024,-768],[640,-512],[768,-512],[1024,-768],[576,-432],[1024,-768],[768,-640],[1024,-768],[1024,-768],[3072,-3072],[1280,-1024],[896,-768],[768,-640],[1024,-768],[768,-704],[960,-800],[896,-768],[896,-768],[896,-768],[896,-768],[384,-384],[896,-768],[1024,-768],[768,-640],[512,-384],[1056,-896],[1024,-768],[768,-640],[1024,-768],[768,-640],[512,-576],[1024,-768],[688,-768],[512,-448],[768,-640],[768,-768],[416,-384],[512,-384],[640,-512],[1024,-768],[768,-640],[1024,-768]];

/** guard_back_tbl (pl_main.c act_guard_back): a push block's slide, dots a frame (the table's
 *  256ths of a dot), one entry a frame from the second frame after the guard's hit stop until the
 *  0 that ends it: 27 frames, 212 dots in all. It moves only the attacker (dm_at_w), and not while
 *  he is at a wall (wall_flag) */
export const GUARD_BACK = [0x1000, 0x1000, 0x1000, 0x1000, 0x1000, 0x1000, 0x0c00, 0x0c00, 0x0c00, 0x0c00,
  0x0800, 0x0800, 0x0800, 0x0800, 0x0800, 0x0400, 0x0400, 0x0400, 0x0400, 0x0200, 0x0200, 0x0200, 0x0200,
  0x0100, 0x0100, 0x0100, 0x0100].map(v => v / 256);
/** how far a push block has slid the attacker after k frames of it */
export const guardBackAt = (k: number) => GUARD_BACK.slice(0, Math.max(0, k)).reduce((a, v) => a + v, 0);
/** the frame of the push block's first step, from the guard's contact: its hit stop, then one frame
 *  of act_guard_hold that sees guard_back_flag and starts act_guard_back (act_guard_back_init) */
export const guardBackFrom = (contact: number, hitStop: number) => contact + hitStop + 2;

/** a walk's pace, dots a frame: forwards (0/2) or back (0/3). The measured pace (only the frames
 *  clear of the other point) where there is one, else walk_spd_tbl's (they agree: Ryu 4 and 3,
 *  Magneto 3 and 2.5) */
export function walkPace(id: number, way: 'f' | 'b'): number {
  const m = M.pace?.[id]?.[way === 'f' ? '0/2' : '0/3'];
  return m ?? Math.abs(WALK_SPD[id]?.[way === 'f' ? 0 : 1] ?? 0) / 256;
}

/** change_in_ofs_tbl (chrdef.c): where an assist called in lands, dots behind (+) or in front (-)
 *  of its caller's place at the call, by character and assist type (pl_personal: α 0, β 1, γ 2;
 *  pl_assist_in_set). 384 is off the screen's way: the assist starts at the edge. */
const CHANGE_IN_OFS: [number, number, number][] = [[-48,80,16],[-48,16,-48],[-48,80,80],[-48,80,80],[80,48,-64],[64,80,80],[96,-48,-48],[16,-48,-48],[-80,80,80],[96,80,96],[-48,384,48],[384,-48,384],[80,16,-48],[-48,16,-48],[-48,-48,-48],[-48,16,96],[-48,-48,-48],[112,384,16],[384,64,384],[-48,-48,144],[112,80,-48],[160,160,128],[80,-48,16],[96,-48,96],[16,16,16],[16,16,16],[16,16,16],[80,-64,48],[80,-48,80],[80,384,384],[80,-48,16],[80,-16,-32],[-48,80,-48],[80,-48,80],[384,80,-16],[-48,-48,80],[-48,384,48],[80,-32,-16],[80,80,-48],[-48,-16,-48],[384,-48,-48],[-32,384,-48],[80,384,80],[384,80,-48],[96,-16,-48],[80,48,80],[96,-48,-16],[-48,80,-48],[384,-48,-16],[80,-48,-48],[384,-48,-48],[96,-48,-48],[-16,-48,384],[384,80,-48],[80,384,-48],[-48,-48,-48],[96,-48,80],[-48,-48,-48],[384,-16,-16]];
/** the assist type each assist of the current scenes is called as (Captain Commando's β, the
 *  Corridor; Psylocke's α, the Psy-Blade) */
export const ASSIST_TYPE: Record<number, number> = { 0x38: 1, 0x08: 0 };
/** where an assist called in lands, dots in front of its caller's place at the call (measured for
 *  Captain Commando where nothing pushes him: 48, the table's) */
export function calledIn(id: number, type = ASSIST_TYPE[id] ?? 0): number | undefined {
  const v = CHANGE_IN_OFS[id]?.[type];
  return v == null || Math.abs(v) >= 384 ? undefined : -v;
}

/** an act that waits on a marked frame for the ground (cg_type: the first marked frame it reaches
 *  in the air holds until it lands, then the animation plays on; s_pl00.c shouryu_fall, and the
 *  same code in Ken's s_pl27.c and Akuma's s_pl1e.c), with its speeds in dots a frame: across
 *  (vx, slowing by ax until it would turn), up (vy, ay) and the fall's gravity once past the top */
export interface LandWait { vx: number; ax: number; vy: number; ay: number; fall: number; hits?: number }
/** by character number and animation (group/index), from each act's init (shouryu_init): the
 *  Shoryuken LP (21/2) and HP (21/3). Across: Ryu 10 units (6 dots) LP and 10 dots HP, slowing
 *  0.729 units a frame; Ken 8 dots and 20 units (12 dots), the same; Akuma 8 and 12 dots, slowing
 *  0.5 dots. Up 8 dots (LP) or 16 (HP), 0.5 less a frame, 0.75 once falling.
 *  hits: the hits it gives, one on each marked frame while they last (shouryu_hits: Ryu's 1 each,
 *  Ken's and Akuma's HP 3; the scenes play the first) */
const LAND_WAITS: Record<number, Record<string, LandWait>> = {
  0x00: { '21/2': { vx: 6, ax: -0.4375, vy: 8, ay: -0.5, fall: -0.75 }, '21/3': { vx: 10, ax: -0.4375, vy: 16, ay: -0.5, fall: -0.75 } },
  0x27: { '21/2': { vx: 8, ax: -0.4375, vy: 8, ay: -0.5, fall: -0.75 }, '21/3': { vx: 12, ax: -0.4375, vy: 16, ay: -0.5, fall: -0.75, hits: 3 } },
  0x1E: { '21/2': { vx: 8, ax: -0.5, vy: 8, ay: -0.5, fall: -0.75 }, '21/3': { vx: 12, ax: -0.5, vy: 16, ay: -0.5, fall: -0.75, hits: 3 } },
};
export function landWaitOf(id: number, g: number, i: number): LandWait | undefined {
  return LAND_WAITS[id]?.[`${g}/${i}`];
}
/** a land-wait act's flight: frames from leaving the ground to landing, and dots forward */
export function landWaitFlight(w: LandWait): { frames: number; x: number } {
  let vy = w.vy, ay = w.ay, vx = w.vx, x = 0, y = 0, n = 0;
  while (n < 200) {
    y += vy; const old = vy; vy += ay; if (old >= 0 && vy < 0) ay = w.fall;
    if (vx * w.vx > 0) { x += vx; vx += w.ax; }
    n++;
    if (y <= 0) break;
  }
  return { frames: n, x };
}

/** the back jump held through a guard (measured, Ryu): the frames from the stun's last frame to
 *  the air, dots a frame back, its top (dots) and the frames from the stun's last frame to the
 *  top. A character with no measurement has none: the rule falls back to the plan's jump */
const BACK_JUMPS: Record<number, { air: number; x: number; top: number; half: number }> = {
  0x00: { air: 2, x: 4.12, top: 123.6, half: 24 },
};
export function backJumpOf(id: number) { return BACK_JUMPS[id]; }

/** weight_tbl (chrdef.c) and weight_diff_tbl: the knock-back level's change by the two weights
 *  (dm_back_no_get: the defender's weight less the attacker's) */
const WEIGHT = [3,4,3,3,3,3,3,3,3,3,3,3,3,6,3,3,3,3,3,3,3,3,3,3,7,7,7,2,3,3,3,3,3,3,3,3,2,3,3,3,3,7,3,3,3,3,3,3,3,3,3,3,7,7,3,3,3,3,0];
const WEIGHT_DIFF = [3, 3, 2, 2, 1, 1, 0, 0, 0, -1, -1, -2, -2, -3, -3, -3];
/** back_spd_tbl (chrdef.c): the knock-back's speed by level, 256ths of a dot a frame */
const BACK_SPD = [-1280, -1536, -1792, -2048, -2304, -2560, -2816, -3072, -3328, -3584, -3840, -4096, -4352, -4608, -4864, -5120];
/** a guard in the air sends the defender back at this many dots a frame (pl_dmg.c: dm_back_set,
 *  back_set_nml; the level is the record's power, byte 9, moved by the weights unless the record
 *  says NO_WEIGHT; no faster than 19 dots) */
export function airGuardBack(def: number, att: number, power: number): number {
  const w = WEIGHT_DIFF[((WEIGHT[def] ?? 3) - (WEIGHT[att] ?? 3) + 7) & 15];
  const no = Math.max(0, Math.min(15, power + w));
  return Math.min(19, Math.abs(BACK_SPD[no]) / 256);
}
/** jump_spd_tbl's fall (the straight-up entry's second number) by character, 256ths of a dot a
 *  frame each frame: a jump's gravity, which an air guard keeps (act_air_guard sets 0.375 dots only
 *  where there is none) */
const JUMP_FALL = [-108,-136,-108,-116,-15,-128,-108,-112,-104,-108,-120,-114,-108,-96,-108,-120,-108,-108,-108,-108,-108,-108,-108,-108,-108,-108,-108,-104,-96,-88,-108,-80,-120,-108,-108,-108,-128,-72,-128,-108,-112,-96,-112,-108,-120,-108,-120,-120,-108,-64,-116,-120,-56,-98,-104,-112,-128,-112,-108,-108];
export function jumpGravity(id: number): number {
  const g = Math.abs(JUMP_FALL[id] ?? 0) / 256;
  return g > 0.067 * 7 / 15 ? g : 0.375;
}
/** jump_limit_tbl and sjump_limit_tbl (chrmove.c), the backward half: the fastest a fighter goes back
 *  in a jump or a super jump, 256ths of a dot a frame (pl_jump_move holds spd.x inside them) */
const JUMP_BACK_LIMIT = [1280,1152,1280,1280,1280,1152,1280,1408,1536,1280,1056,1024,1280,1536,1280,1056,1280,1280,1280,1280,1280,1280,1280,1280,1280,1280,1280,1536,1024,896,1280,1280,1280,1280,1280,1280,1152,1280,1152,1280,1152,768,1280,1280,1056,1280,1056,1280,1280,1280,1280,1056,1280,1024,1536,1152,1280,1408,1280];
const SJUMP_BACK_LIMIT = [1024,1024,1024,1024,1024,1024,1024,1280,1024,1024,1024,1024,1024,1024,1024,1024,1024,1024,1024,1024,1024,1024,1024,1024,1024,1024,1024,1024,1280,1280,1024,1024,1024,1280,1280,1024,1024,1024,1024,1024,1024,1024,1024,1024,1024,1024,1024,1024,1024,1024,1024,1024,1024,1248,1024,1024,1024,1280,1024];
/** the fall out of an air recovery (act_air_recover keeps the launch's speeds; measured, Ryu's
 *  crhp_hi traces): v dots on the first frame Ryu is free, g more each frame after. Holding back
 *  he falls in the air guard (6/0), and an air guard in that fall keeps g */
export const REC_FALL = { v: 10.1, g: 0.33 };
export const jumpBackLimit = (id: number, sjump = false) => ((sjump ? SJUMP_BACK_LIMIT : JUMP_BACK_LIMIT)[id] ?? 1280) / 256;
/** a hit record's guard time (byte 0x14; 0 for the default: 18, or 14 and 11 for the two lighter
 *  strengths of an attack that is not a special or a hyper; pl_dmg.c guard_char_set) */
export function guardTime(rec: string): number {
  const b = (n: number) => parseInt(rec.substr(2 * n, 2), 16);
  if (b(0x14)) return b(0x14);
  const lv = b(3) & 0x70;
  return !(b(2) & 0xf0) && lv === 32 ? 14 : !(b(2) & 0xf0) && lv === 16 ? 11 : 18;
}

/* A straight-up jump's rise and fall, by character: jump_spd_tbl (chrmove.c), the entry of the
   three directions whose sideways speed is 0. pl_jump_spd_set makes spd.y = DOT_Y(v / 256) and
   acc.y = DOT_Y(g / 256), and move_pos_spd adds the speed to the position before the fall to the
   speed, so after n frames in the air the feet are n·v + g·n(n−1)/2 (over 256) sprite dots up:
   the boxes' units. */
const JUMP_SPD = [
  2432, -108, 2304, -136, 2432, -108, 2688, -116, 688, -15, 2816, -128, 2432, -108, 2688, -112,
  2432, -104, 2432, -108, 2816, -120, 2560, -114, 2432, -108, 2048, -96, 2432, -108, 2352, -120,
  2432, -108, 2432, -108, 2432, -108, 2432, -108, 2432, -108, 2432, -108, 2432, -108, 2432, -108,
  2432, -108, 2432, -108, 2432, -108, 2560, -104, 2304, -96, 2048, -88, 2432, -108, 2048, -80,
  2688, -120, 2432, -108, 2432, -108, 2432, -108, 2816, -128, 2000, -72, 2816, -128, 2432, -108,
  2912, -112, 1792, -96, 2592, -112, 2432, -108, 2352, -120, 2432, -108, 2816, -120, 2496, -120,
  2432, -108, 2048, -64, 2432, -116, 2816, -120, 1536, -56, 2048, -98, 2304, -104, 2496, -112,
  2688, -128, 2688, -112, 2432, -108, 2432, -108,
];
/* The forward and back jumps by character: jump_spd_tbl's other two entries (pl_jump_spd_set: jump_dir 0
   forward, 1 back; animations 1/1 and 1/2). Each is rise, fall and sideways speed; the sideways speed is
   x/256 sprite dots a frame (x5/3 game units), given here toward the opponent, so a back jump's is
   negative (measured: Akuma 3.75 dots forward and 4.125 back, Ryu 3.75 forward, Zangief 3 forward, Spider-Man
   4.125 back; the table's x drag shows no effect over 12 frames). */
const JUMP_DIR = [
  2464, -108, 960, 2560, -108, -1056, 2304, -136, 768, 2304, -136, -768, 2464, -108, 960, 2560, -108, -1056, 2624, -116, 880, 2656, -116, -896,
  896, -20, 640, 896, -20, -640, 2816, -128, 896, 2816, -128, -1024, 2464, -108, 960, 2560, -108, -1056, 2688, -112, 896, 2688, -112, -896,
  2304, -104, 1024, 2304, -104, -896, 2464, -108, 960, 2560, -108, -1056, 2816, -120, 768, 2816, -120, -768, 2560, -114, 896, 2560, -114, -768,
  2464, -108, 960, 2560, -108, -1056, 2048, -96, 640, 2048, -96, -640, 2464, -108, 960, 2560, -108, -1056, 2352, -120, 768, 2352, -120, -768,
  2464, -108, 960, 2560, -108, -1056, 2464, -108, 960, 2560, -108, -1056, 2464, -108, 960, 2560, -108, -1056, 2464, -108, 960, 2560, -108, -1056,
  2464, -108, 960, 2560, -108, -1056, 2464, -108, 768, 2560, -108, -544, 2464, -108, 960, 2560, -108, -1056, 2464, -108, 960, 2560, -108, -1056,
  2464, -108, 960, 2560, -108, -1056, 2464, -108, 960, 2560, -108, -1056, 2464, -108, 960, 2560, -108, -1056, 2560, -104, 704, 2560, -104, -640,
  2304, -96, 640, 2304, -96, -640, 2048, -88, 640, 2048, -88, -640, 2464, -108, 960, 2560, -108, -1056, 2048, -80, 1024, 2048, -80, -896,
  2688, -120, 1024, 2688, -120, -1056, 2464, -108, 960, 2560, -108, -1056, 2464, -108, 960, 2560, -108, -1056, 2464, -108, 960, 2560, -108, -1056,
  2816, -128, 896, 2816, -128, -1024, 2000, -72, 832, 2000, -72, -864, 2816, -128, 896, 2816, -128, -1024, 2464, -108, 960, 2560, -108, -1056,
  2816, -112, 768, 2816, -112, -640, 1792, -96, 768, 1792, -96, -768, 2560, -112, 768, 2624, -112, -800, 2464, -108, 960, 2560, -108, -1056,
  2352, -120, 768, 2352, -120, -768, 2464, -108, 960, 2560, -108, -1056, 2816, -120, 768, 2816, -120, -768, 2560, -120, 640, 2560, -120, -768,
  2464, -108, 960, 2560, -108, -1056, 1920, -64, 768, 2048, -64, -768, 2432, -116, 640, 2432, -116, -640, 2816, -120, 768, 2816, -120, -768,
  1536, -56, 896, 1536, -56, -512, 2048, -108, 960, 2048, -98, -672, 2304, -104, 704, 2304, -104, -640, 2464, -112, 768, 2464, -112, -736,
  2688, -128, 896, 2688, -128, -768, 2688, -112, 896, 2688, -112, -896, 2464, -108, 960, 2560, -108, -1056, 2464, -108, 960, 2560, -108, -1056,
];
export type JumpDir = 'nj' | 'fj' | 'ub';
/** the height of the feet, in sprite dots, after n frames of a jump (straight up unless dir says) */
export const jumpHeight = (id: number, n: number, dir: JumpDir = 'nj') => {
  const k = dir === 'fj' ? 0 : 3, v = dir === 'nj' ? JUMP_SPD[id * 2] : JUMP_DIR[id * 6 + k], g = dir === 'nj' ? JUMP_SPD[id * 2 + 1] : JUMP_DIR[id * 6 + k + 1];
  return v == null ? null : (n * v + g * n * (n - 1) / 2) / 256;
};
/** sprite dots a frame a jump carries the fighter toward the opponent (negative: away) */
export const jumpX = (id: number, dir: JumpDir) => dir === 'nj' ? 0 : (JUMP_DIR[id * 6 + (dir === 'fj' ? 2 : 5)] ?? 0) / 256;
/** the frames a jump from the ground is in the air (its feet above the floor), pre-jump left out:
 *  it lands on the frame after them */
export const jumpAir = (id: number, dir: JumpDir = 'nj') => { let n = 1; while (n < 200 && (jumpHeight(id, n, dir) ?? 0) > 0) n++; return n - 1; };

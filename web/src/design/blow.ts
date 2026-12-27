/* A launch or air hit, from the game's code: the defender's path and animations from the contact
   until he lands, recovers or lies down. No measurement goes in; tests/autotest/blow_check.ts holds
   it to the Flycast traces (measured_motion.json airHit).
   - pl_dmg.c pl_damage: the reaction (dm_no, the record's damage_type & 31) by stance (dm_tbl);
     standing or crouching, reactions 0 and 13 slide on the ground (dm_zuri) and aren't flights.
   - dm_blow_set → dm_blow_spd_set → blow_spd_nml / blow_spd_fix: the speed is dm_spd_get's for the
     record's vector (byte 8) and its power (byte 9) moved by the weights (dm_back_no_get), plus the
     attacker's own speed (half its rise in a super jump), across no faster than 19 dots a frame.
   - pl_dm.c dm_buttobi_init / dm_buttobi_fly / dm_blow_move: from the frame after the hit stop, the
     place moves by the speed, then the speed by the fall (1.4732143 units, 0.6875 dots), each frame,
     no faster than 32 dots a frame up or down.
   - The animations: dm_char_set (a ground hit: 2 frames) or dm_air_char_set (13/10-12, 10 frames),
     then dm_blow_char_set (13/16 + (dir + 2) / 4) and, once he falls, dm_fall_char_set (13/21 + ...).
   - The air recovery (dm_buttobi only: dm_buttobi_ng sets recover_ng_flag): recover_timer, the
     record's sandbag_time (byte 6) or 16, counts down each frame of the flight; once it is out and
     he falls faster than 6 dots a frame he recovers (13/30), and landing first he bounces (half his
     fall's speed, up) into it. pl_act_set runs the new act again that frame (move_again_flag), so
     the recovery's first frame moves twice. act_air_recover keeps the speeds and the fall; when
     13/30 has played (recoverLen: its game frames; the frame it starts on counts two) pl_sjump_ret
     drops him in the jump's fall pose (jump_ret_set, jump_dir 1: 1/11): act_sjump_air's
     pl_jump_move, 0.375 dots a frame faster (DOT_Y(0.375)) or, still rising then (sjump_flag 1),
     from the top the character's sjump_fall_tbl (pl_sjump_top_ck), no faster than 10 dots a frame
     down (pl_fall_limit), until he lands (pl_land_set: the last row, 1/3; the landing's other
     frames are the caller's).
   - Without a recovery he lands lying (13/26).
   Units: dots (5/3 game units across, 15/7 up). x is along the way the attacker sends him (away
   from the attacker), y up from where he was hit. */
import GT from './game_tables.json';
import { shakeOffset } from './hitsim';

const T = GT as unknown as { dm_pow_tbl: number[]; weight_tbl: number[]; weight_diff_tbl: number[]; sjump_fall_tbl: number[] };
const byte = (rec: string, n: number) => parseInt(rec.substr(2 * n, 2), 16);
const sbyte = (rec: string, n: number) => { const b = byte(rec, n); return b > 127 ? b - 256 : b; };

/** dm_buttobi_init's fall, a frame, in dots (1.4732143 units, DOT_Y) */
export const BLOW_FALL = 1.4732143 * 7 / 15;
/** pl_sub.c pl_lever_drift: 0.052083332 units a frame */
const DRIFT = 0.052083332 * 0.6;
const X_MAX = 19, Y_MAX = 32, RECOVER_FALL = 6, JUMP_FALL = 0.375, FALL_LIMIT = 10;

export interface BlowIn {
  /** the attack's hit record (hex, 28 bytes) */
  rec: string;
  /** character ids (weight_tbl) */
  def: number; att: number;
  /** the defender's stance at the contact */
  air: boolean; crouch?: boolean;
  /** the attacker's speed at the contact (its step that frame), dots a frame: x toward the
   *  defender, y up; attSjump: in a super jump (half its rise counts) */
  attVx?: number; attVy?: number; attSjump?: boolean;
  /** the defender has no life left, or the hit is an air combo's finish (no recovery) */
  noRecover?: boolean;
  /** the defender's height at the contact, dots (for the landing) */
  y0?: number;
  /** the way he holds his stick, 1 away from the attacker, -1 toward him: in a flight he can't recover from it
   *  speeds him up that way (pl_lever_drift: recover_ng_flag) */
  drift?: number;
  /** game frames of the defender's 13/30 (the air recovery), for its end (recoverLen) */
  recoverLen?: number;
  /** a punch pressed as he recovers in the air: the air normal of row k's frame (null: nothing pressed on it), and the
   *  most he moves back at from then on, dots a frame (jump_back_limit) */
  press?: (k: number) => [g: number, i: number, limit: number] | null;
}
/** an air normal that has met no one sinks this far past the floor before he lands (pl_act.c pl_land_ck), dots */
export const SINK = 20;
export type BlowRow = [g: number, i: number, e: number, x: number, y: number];
export interface Blow { rows: BlowRow[]; kind: 'recover' | 'down' | 'open'; fly: boolean; vx: number; vy: number }

/** dm_back_no_get: the record's power moved by the weights (unless NO_WEIGHT), 0 to 15 */
export function blowLevel(rec: string, def: number, att: number) {
  let no = byte(rec, 9);
  if (!(byte(rec, 0x12) & 0x04)) {
    const w = T.weight_diff_tbl[((T.weight_tbl[def] ?? 3) - (T.weight_tbl[att] ?? 3) + 7) & 15];
    no = Math.max(0, Math.min(15, no + w));
  }
  return no;
}
/** dm_spd_get: the speed of vector dir at strength no, dots a frame (x away from the attacker) */
export function blowSpeed(dir: number, no: number) {
  const pow = T.dm_pow_tbl[no], a = (((40 - dir) & 31) << 11) / 65536 * 2 * Math.PI;
  // (straight up is exactly 0 across in the game's table)
  const x = -pow * Math.cos(a) / 150;
  return { x: Math.abs(x) < 1e-6 ? 0 : x, y: pow * Math.sin(a) / 125 };
}

/** the defender's flight, from the contact frame (its hit stop first: the place doesn't move; the
 *  hit stop's shake is hitsim.ts's) until he lands lying, recovers and lands, or maxFrames */
export function blowPath(b: BlowIn, maxFrames = 120): Blow | null {
  const { rec } = b, dmNo = byte(rec, 1) & 31, H = byte(rec, 5);
  // (on the ground, reactions 0 and 13 are dm_zuri: a slide, not a flight; 1, 2 and 21 fly)
  const flies = b.air ? [0, 1, 2, 4, 17, 18, 21].includes(dmNo) : [1, 2, 21].includes(dmNo);
  if (!flies) return null;
  const ng = !!b.noRecover || (b.air ? [2, 4, 18, 21].includes(dmNo) : [2, 21].includes(dmNo));
  const dir = sbyte(rec, 8) & 31, no = blowLevel(rec, b.def, b.att);
  const s = blowSpeed(dir, no);
  // the attacker's speed (blow_spd_nml): across unless it goes the other way, then no faster than 19
  let vx = s.x;
  const ax = b.attVx ?? 0;
  if (vx && ((vx < 0 && ax < 1) || (vx > 0 && ax > -1))) vx += ax;
  vx = Math.max(-X_MAX, Math.min(X_MAX, vx));
  let vy = s.y + (b.attSjump ? (b.attVy ?? 0) / 2 : (b.attVy ?? 0));
  const vx0 = vx, vy0 = vy;
  // the animations
  const kind = byte(rec, 3) & 0x70, blowNo = 16 + Math.floor(((dir > 16 ? (32 - dir) & 31 : dir) + 2) / 4), fallNo = blowNo + 5;
  let anim = b.air ? (kind === 0x10 ? 10 : kind === 0x20 ? 11 : 12) : groundAnim(rec, !!b.crouch);
  let timer0 = b.air ? 10 : 2, timer1 = false, since = 0;
  let recover = ng ? Infinity : byte(rec, 6) || 16;
  const rows: BlowRow[] = [];
  let g = 13;
  const push = (x: number, y: number) => rows.push([g, anim, since, x, y]);
  // the hit stop: dm_ko_shake moves him a dot a frame, and the flight goes on from there
  for (let j = 0; j <= H; j++) push(-shakeOffset(H, j), 0);
  let x = -shakeOffset(H, H), y = 0, out: Blow['kind'] = 'open', recovering = false, fall = BLOW_FALL, played = 0;
  const floor = -(b.y0 ?? 0);
  let jumping = false, topFall = 0;
  const move = () => {
    x += vx; y += vy;
    if (ng && b.drift) vx += b.drift * DRIFT;
    if (!jumping) { vy = Math.max(-Y_MAX, Math.min(Y_MAX, vy - fall)); return; }
    // (pl_jump_move, pl_fall_limit, pl_sjump_top_ck)
    vy -= fall;
    if (vy < -FALL_LIMIT) vy = -FALL_LIMIT;
    if (topFall && vy <= 0) { fall = topFall; topFall = 0; }
  };
  const set = (no: number) => { anim = no; since = 0; if (no === 30) played = 1; };
  while (rows.length < maxFrames) {
    since++;
    move();
    if (!recovering) {
      if (!ng && --recover < 0) {
        recover = 0;
        if (vy < -RECOVER_FALL) { recovering = true; set(30); move(); }
      }
      if (!recovering) {
        if (timer0 && --timer0 === 0) set(blowNo);
        if (!timer1 && vy < 0 && !timer0) { timer1 = true; set(fallNo); }
        if (vy < 0 && y <= floor) {
          if (!ng) { vy = -vy / 2; recovering = true; set(30); move(); }
          else { y = floor; set(26); push(x, y); out = 'down'; break; }
        }
      }
    } else {
      // (13/30 played: pl_char_move ends it after this frame's move, then the jump's fall)
      const pr = g === 13 && b.press?.(rows.length);
      if (pr) {
        // (pl_jump_move from here: the fall is the flight's until its top, then his jump's)
        [g, anim] = pr; since = 0; jumping = true; vx = Math.max(-pr[2], Math.min(pr[2], vx));
        if (vy > 0) topFall = sjumpFall(b.def); else fall = sjumpFall(b.def);
      } else if (g === 13 && b.recoverLen && ++played >= b.recoverLen) {
        g = 1; anim = 11; since = 0; fall = JUMP_FALL; jumping = true;
        if (vy > 0) topFall = sjumpFall(b.def);
      }
      // landing: pl_land_set's 1/3 (jump_ret_set left jump_dir -1)
      if (vy < 0 && y <= floor - (g === 11 ? SINK : 0)) { y = floor; g = 1; anim = 3; since = 0; push(x, y); out = 'recover'; break; }
      push(x, y); continue;
    }
    push(x, y);
  }
  return { rows, kind: out, fly: true, vx: vx0, vy: vy0 };
}

/** a super jump's fall past its top (sjump_fall_tbl), dots a frame each frame */
const sjumpFall = (id: number) => -(T.sjump_fall_tbl[id] ?? -80) * 2.142857 / 256 * 7 / 15;

/** dm_char_set: the ground reaction a launch from the ground shows for its first 2 frames */
function groundAnim(rec: string, crouch: boolean) {
  const kind = byte(rec, 3), power = byte(rec, 9), lv = kind & 0x70;
  let no = crouch ? 6 : lv && !(kind & 0x80) ? 0 : 3;
  if (lv) no += lv === 0x30 ? 2 : lv === 0x20 ? 1 : 0;
  else no += Number(power >= 5) + Number(power >= 12);
  return no;
}

/* The wake-up explorer (engine.ts) for every character: the same 13 setups and 11 wake-up
   options, for any attacker against any defender, with each character's own numbers read from
   the disc data (docs/sprites/PLxx.js, and MVC2_NORMALS and MVC2_MOVE_LIST beside them) where
   engine.ts uses Magneto's and Ryu's.

   The rules are engine.ts's (each cites the game code it comes from there). What changes per
   character: the normals' start-up, active frames and guard type; the reach and height of their
   hit boxes against the other side's hurt boxes; throw reach; the jump's pre-jump frames and its
   hurt box; the best invincible special; the stepping →+HP and the jab; the get-up and the roll.

   Each cell says what settled it:
     data      a comparison of this pair's own frame or box data
     rule      a rule of the game's code that holds the same for every character
     inferred  a guess: data that is missing, a spacing the setup only assumes, or a rule
               carried over from Magneto and Ryu that the code doesn't show holds here
   Distances are box units: a box's x is scaled by 5/3 like a sprite dot (hit.c box_ck), so
   they are sprite dots, the unit the explorer's spacing uses. */
import { animAt, chain, dur, fbox, fxFrame, moveFx, playTimeline, type CharData, type FxLayer, type ListMove, type NormalPlay } from '../moves/model';
import { guardStunOf, readRec, type Rec } from './frames';
import GT from './game_tables.json';
import TL from './truelow.json';
import CASTM from './cast_measured.json';
import UPM from './up_measured.json';
import { BLOCK_ADV, type Side } from './engine';
import { shortMove } from './labels';
import { WALK_SPD, jumpHeight, jumpX, type JumpDir } from './profile';
export { jumpHeight, jumpX, type JumpDir };

/** a box, forward of the fighter positive: front and back edge, bottom and top (up positive) */
export interface Box { f: number; b: number; lo: number; hi: number }
/** a pad input: numpad stick and buttons; a medium is the light pressed twice (a chain) */
export interface Input { stick: number; btns: string[]; chain?: boolean }
export interface MoveInfo {
  name: string; anim: [number, number][]; rec?: Rec; guard: Rec['guard'] | null;
  /** first active frame counted from the press (1: active on the frame it is pressed) */
  startup: number; active: number; total: number;
  /** frames its code runs it sooner than the animation's lengths (CODE_STEPS) */
  steps?: number;
  /** its attack boxes are a projectile's (fxMove), not the body's */
  fx?: boolean;
  /** frames from the start with neither a hurt box nor a box a throw takes hold of */
  inv: number;
  /** attack boxes of every active frame; hurt boxes on the first frame and on the first active one */
  hit: Box[]; hurt0: Box[]; hurtA: Box[];
  /** per game frame from the first active one, the hit boxes out then (indices into hit) */
  hitK?: number[][];
  /** per game frame from the press (0 = the press), the front edge of the boxes a throw takes
   *  hold of (null: none) */
  catchF: (number | null)[];
  /** each frame's catch boxes' back edge, dots ahead (negative: behind his position); null where none.
   *  box_ck needs both edges: a box moved off the body (Silver Samurai's s.HP) can sit past the thrower */
  catchB: (number | null)[];
  /** per game frame from the press (0 = the press), the hurt boxes (the first 12 frames) */
  hurtF?: Box[][];
  /** the down time and reaction its hit record gives (reaction 4: knocked down) */
  down: number; react: number;
  /** what one hit adds to an armour's count (HIT_DATA jug, byte 0x0f): armour takes hits until the
   *  count reaches its limit (armor_ck, pl_dmg.c) */
  jug?: number;
  input?: Input; multi?: boolean;
}
export interface Reversal { name: string; input: string; kind: 'special' | 'hyper'; m: MoveInfo }
export interface Profile {
  id: number; name: string; slug: string;
  /** the jumping LP's and HP's animations */
  jLP?: [number, number]; jHP?: [number, number];
  low: MoveInfo | null; sLP: MoveInfo | null; sHK: MoveInfo | null; sHP: MoveInfo | null; jLK: MoveInfo | null; jHK: MoveInfo | null;
  /** Jump LK with ↓ held, where it plays its own animation (Magneto's: group 12/3, its box 23 dots lower) */
  jDLK?: MoveInfo | null;
  crLP: MoveInfo | null; crHP: MoveInfo | null; stepHP: MoveInfo | null; sweep: MoveInfo | null;
  /** frames of the standing guard's first picture (Char_Guard 0): act_guard_start holds the guard
   *  through it; then act_guard_hold, with nothing blocked yet, starts a jump if up is held (pl_jump_ck) */
  guardStart: number | null;
  /** →+HK: a command normal where he has one, else the s.HK (an HK thrower's throw input out of reach) */
  stepHK: MoveInfo | null;
  stand: Box[]; crouch: Box[]; crouchIn: Box[]; sGuard: Box[]; cGuard: Box[]; jump: Box[];
  catchBox: Box[]; reach: Box | null;
  /** his standing push box (hit_box_tbl[PUSH_BOX + stance], pl_data.h): two fighters walking into
   *  each other stop with their push boxes' fronts touching (two Ryus 48 dots, 80 units apart) */
  push: Box | null;
  /** the air push box (hit_box_tbl + STANCE_AIR + PUSH_BOX): its y is up from the feet, as [lo, hi] */
  pushAir: Box | null;
  /** each jump's hurt boxes from frame 1 (the pre-jump's first), as [first frame, boxes] where they change */
  jumpF: Record<JumpDir, [number, Box[]][]>;
  /** the pre-jump's catch boxes (catch_box and unk_0e of the jump's first picture) */
  jumpCatch: Box[];
  /** the catch boxes of the settled crouch (3/1) and the crouching guard (5/4) */
  crouchCatch?: Box[]; cGuardCatch?: Box[];
  /** the button of his ground throw (→ or ← + it, close; the move list's Throws), null: no normal throw */
  throwBtn: 'HP' | 'HK' | null;
  preJump: number; jumpTotal: number; dashTotal: number;
  getUp: number; rollF: { total: number; inv: number } | null;
  airDash: '8way' | 'fwd' | null;
  /** the instant overhead: the air normal (guarded overhead) whose hit box comes lowest, pressed
   *  on the jump's first frame in the air; at = frames in the air when it is first active, h =
   *  the feet's height then, hit0 = its first active frame's hit boxes (not raised) */
  ioh: { m: MoveInfo; at: number; h: number; hit0: Box[] } | null;
  /** a ground normal (any stick) guarded overhead: the fastest */
  ovh: MoveInfo | null;
  rev: Reversal | null;
  /** with no reversal: the ground special on →↓↘ + P that True Reversals brings out on frame 1 even without an
   *  attack box of its own (a projectile, a grab, a warp) */
  dpTR: MoveInfo | null;
  /** what was not found in the data */
  gaps: string[];
  /** measured in the game (tests/autotest/wakeup_free.json, test_wakeup_probe.py): after his sweep,
   *  free = frames from the defender's get-up start to the attacker's first free frame; lies = the
   *  defender lies down first; starts = each setup's first attacker input (the matrix's frames) */
  kd?: { free: number; lies: boolean; starts: Record<string, number>; ground: Record<string, number>;
    /** frames from the defender's get-up start to frame 1 after this knockdown: 29 from lying down,
     *  30 straight from a hit or a landing; slamRise: the same after Magneto's slam (measured) */
    rise?: number; slamRise?: number;
    /** Magneto only: his air-combo slam (test_wakeup.py's knockdown), per defender, frames from the
     *  get-up start to his first free frame in the air and on the ground; null: the combo misses */
    slam?: Record<string, { air: number; ground: number } | null> } | null;
}
/** the frame (the matrix's count: 1 = the defender's first frame up) on which A is first free after
 *  his sweep against D; null when not measured. The probe's anchor is the get-up's first frame seen
 *  by the runner, one frame late like the tests' (test_wakeup_all.py ANCHOR_LATE), so frame =
 *  from-anchor - getUp + 2 (Ryu: frame 1 is 29 frames after the anchor) */
/** the attacker's first free frame after his knockdown, as the matrix counts frames. Rising straight
 *  from a hit (or a landing) takes a frame longer than from lying down: rise 30, not 29 (measured) */
export const kdFreeAt = (A: Profile, D: Profile) => A.kd ? A.kd.free - D.getUp + 2 - ((A.kd.rise ?? 29) - 29) : null;

export const PSYLOCKE = 0x08;
const NAMES = ('Ryu Zangief Guile Morrigan Anakaris Strider Cyclops Wolverine Psylocke Iceman Rogue Captain_America '
  + 'Spider-Man Hulk Venom Doom Tron Jill Hayato Ruby_Heart SonSon Amingo Marrow Cable Abyss_1 Abyss_2 Abyss_3 '
  + 'Chun-Li Mega_Man Roll Akuma B.B._Hood Felicia Charlie Sakura Dan Cammy Dhalsim M._Bison Ken Gambit '
  + 'Juggernaut Storm Sabretooth Magneto Shuma-Gorath War_Machine Silver_Samurai Omega_Red Spiral Colossus '
  + 'Iron_Man Sentinel Blackheart Thanos Jin Captain_Commando Bone_Wolverine Servbot').split(' ').map(n => n.replace(/_/g, ' '));
/** the 56 playable characters (Abyss, 0x18 to 0x1A, is the boss) */
export const PLAYABLE = NAMES.map((_, i) => i).filter(i => i < 0x18 || i > 0x1A);
export const nameOf = (id: number) => NAMES[id] ?? `PL${id.toString(16)}`;
/** as tools/magic_rom_gen.py's slug(): the name quick_start takes */
export const slugOf = (id: number) => nameOf(id).toLowerCase().replace(/[ -]/g, '_').replace(/[^a-z0-9_]/g, '');

/* Who can air dash, from the decompilation's command checks (s_plXX.c): pl_air_dash_sw_ck takes
   the stick's direction with both punches (any of 8 ways; War Machine and Iron Man also through
   pl_air_dash_ck, DASH8_CK). pl_air_dash_ck alone dashes forward only; tools/magic_rom_gen.py's
   FORWARD_DASH lists Morrigan, Anakaris, Rogue, Tron, Chun-Li and Omega Red so, though Morrigan
   and Anakaris call both. Spider-Man, Venom and SonSon call pl_air_dash_ck too (not checked in
   the game). Only an 8-way dash makes a tri-jump (down-forward). */
const AIR8 = new Set([0x0F, 0x25, 0x2A, 0x2C, 0x2E, 0x33, 0x35]);
const AIRF = new Set([0x03, 0x04, 0x0A, 0x0C, 0x0E, 0x10, 0x14, 0x1B, 0x30]);

/** the frame a straight-up jump from frame 1 lands: its pre-jump, then the frames until the feet come back down */
export const landsOn = (P: Profile) => { if (jumpHeight(P.id, 1) == null) return null; let n = 1; while (n < 200 && (jumpHeight(P.id, n) ?? 0) > 0) n++; return P.preJump + n; };

/* ---------- reading the data ---------- */
const boxOf = (r: number[] | undefined): Box | null => r ? { f: r[1] - r[0], b: -r[0] - r[1], lo: -r[2] - r[3], hi: -r[2] + r[3] } : null;
export function slots(C: CharData, f: [number, number, string]) {
  const b = fbox(C, f), get = (n: number) => (n & 0x1fff ? boxOf(C.boxes[n & 0x1fff]) : null);
  const keep = (l: (Box | null)[]) => l.filter((x): x is Box => !!x);
  return {
    atk: keep([get(b[0]), b[1] & 0x8000 ? null : get(b[1])]),
    reach: b[1] & 0x8000 ? get(b[1]) : null,
    hurt: keep([get(b[2]), get(b[3]), get(b[4]), get(b[5])]),
    // the boxes a throw takes hold of: catch_box and unk_0e (hit.c catch_ck)
    catch: keep([get(b[6]), b[7] > 0 ? get(b[7]) : null]),
  };
}
export const framesOf = (C: CharData, anims: [number, number][]) => {
  if (anims.length === 1) { const p = animAt(C, anims[0][0], anims[0][1]); return p ? chain(C, p).frames : null; }
  const out: [number, number, string][] = [];
  for (const [g, i] of anims) { const p = animAt(C, g, i); if (!p || !C.anims[p]) return null; out.push(...C.anims[p][0]); }
  return out;
};
/** an animation's first frame's boxes */
function firstSlots(C: CharData, g: number, i: number) {
  const p = animAt(C, g, i); if (!p || !C.anims[p]) return null;
  return slots(C, C.anims[p][0][0]);
}
const recBytes = (hex: string | undefined) => hex ? hex.match(/../g)!.map(x => parseInt(x, 16)) : null;

export function moveOf(C: CharData, name: string, anims: [number, number][], recNo: number, input?: Input): MoveInfo | null {
  const fr = framesOf(C, anims); if (!fr || !fr.length) return null;
  let t = 0, first = -1, last = -1, inv = 0, open = true;
  const hit: Box[] = [], catchF: (number | null)[] = [], catchB: (number | null)[] = [], hitK: number[][] = [], hurtF: Box[][] = []; let hurt0: Box[] = [], hurtA: Box[] = [];
  fr.forEach((f, k) => {
    const d = dur(f), s = slots(C, f);
    if (k === 0) hurt0 = s.hurt;
    if (s.atk.length) {
      if (first < 0) { first = t; hurtA = s.hurt; }
      last = t + d;
      const ks: number[] = [];
      for (const x of s.atk) {
        let i = hit.findIndex(y => y.f === x.f && y.b === x.b && y.lo === x.lo && y.hi === x.hi);
        if (i < 0) { i = hit.length; hit.push(x); }
        ks.push(i);
      }
      while (hitK.length < t - first) hitK.push([]);
      for (let j = 0; j < d; j++) hitK.push(ks);
    } else if (first >= 0 && hitK.length < 60) for (let j = 0; j < d; j++) hitK.push([]);
    if (open && !s.hurt.length && !s.catch.length) inv += d; else open = false;
    for (let j = 0; j < d && hurtF.length < 12; j++) hurtF.push(s.hurt);
    for (let j = 0; j < d && catchF.length < 10; j++) {   // the rules look at the first few
      catchF.push(s.catch.length ? maxF(s.catch) : null); catchB.push(s.catch.length ? Math.min(...s.catch.map(x => x.b)) : null);
    }
    t += d;
  });
  const hex = recNo >= 0 ? C.records[recNo] : undefined, rec = readRec(hex), b = recBytes(hex);
  return {
    name, anim: anims, rec, guard: rec?.guard ?? null,
    startup: first < 0 ? 0 : first + 1, active: first < 0 ? 0 : last - first, total: t, inv,
    hit, hitK: hitK.slice(0, last - first), hurt0, hurtA: first < 0 ? hurt0 : hurtA, catchF, catchB, hurtF, down: b ? b[7] : 0, react: b ? b[1] & 0x1f : 0, jug: b ? b[15] : 0, input, multi: anims.length > 1 || undefined,
  };
}

const BTN = [['LP', 'LP', 'HP'], ['LK', 'LK', 'HK']];
const ROWN = ['s.', 'cr.', 'j.'], BN = ['LP', 'MP', 'HP', 'LK', 'MK', 'HK'];
function normal(C: CharData, N: Record<string, NormalPlay[]>, key: string, stick = ''): MoveInfo | null {
  const l = N[key]; if (!l) return null;
  const n = (stick ? l.find(x => x[0] === stick) : l[0]); if (!n) return null;
  const [r, pk, st] = key.split('/').map(Number);
  const nm = (stick && stick !== '↓' ? stick + '+' : '') + ROWN[r] + BN[pk * 3 + st];
  const pad: Record<string, number> = { '←': 4, '↙': 1, '↓': 2, '↘': 3, '→': 6, '↗': 9, '↑': 8, '↖': 7 };
  const input: Input = { stick: pad[n[0]] ?? (r === 1 ? 2 : 5), btns: [BTN[pk][st]], ...(st === 1 ? { chain: true } : {}) };
  return moveOf(C, nm, [[n[1], n[2]]], n[3], input);
}

/** a normal whose attack is an effect (a beam, a shot): the attack boxes are the effect's, each game frame
 *  where the effect run places it (docs/move_effects.js, played by moveFx: its spawn frame, its place and
 *  speed, its own animation's boxes). Null when the effects data isn't loaded or the move makes no
 *  projectile. A projectile is followed for FX_FRAMES frames at most */
const FX_FRAMES = 40;
/** a shot's timeline with its boxes on every frame its code steps it: hit_work_set takes a piece whether it
 *  is shown or not (EM Disruptor's: shl2c_00_disrupt clears disp_flag from its second frame on, and the
 *  beam to be seen is another piece) */
function hitSeq(C: CharData, l: FxLayer): FxLayer['seq'] {
  const tl = l.e.tl; if (!l.seq || !tl) return l.seq;
  const steps = Math.max(0, ...tl.e.map(e => e[0] + (e.length === 2 ? -e[1] : 1)));
  // (only one hidden while it runs: one shown to its end has nothing to add)
  if (steps <= Math.max(0, ...tl.v.map(r => r[1])) + 1) return l.seq;
  return playTimeline(C, { ...tl, v: [[0, steps]] }, Math.max(l.seq.length, steps));
}
export function fxMove(C: CharData, m: MoveInfo): MoveInfo | null {
  if (typeof window === 'undefined' || !window.MVC2_EFFECTS?.[C.id]) return null;
  const fr = framesOf(C, m.anim); if (!fr?.length) return null;
  let t = 0; const st = fr.map(f => { const s = t; t += dur(f); return s; });
  const [g, i] = m.anim[0];
  const L = moveFx(C, fr, st, t, [{ g, i, at: 0, n: fr.length }]).filter(l => l.kind === 'projectile' && l.placed)
    .map(l => ({ ...l, seq: hitSeq(C, l) }));
  if (!L.length) return null;
  const hit: Box[] = [], hitK: number[][] = []; let first = -1;
  for (let k = 0; k < t + FX_FRAMES && (first < 0 || k < first + FX_FRAMES); k++) {
    const ks: number[] = [];
    for (const l of L) {
      const x = fxFrame(l, k); if (!x) continue;
      // the effect's own animation, stepped from its spawn, while it plays (a timeline can hold its
      // first picture: Iceman's ice); after it, what the timeline shows (Cyclops's beam flies on)
      const e = k - l.at, n = l.loops && l.total ? e % l.total : e;
      let f0 = x.fr;
      if (l.loops || e < l.total) { let j0 = 0; l.starts.forEach((s0, j) => { if (n >= s0) j0 = j; }); f0 = l.frames[j0] ?? x.fr; }
      else if (!l.seq) continue;
      for (const b of slots(C, f0).atk) {
        const y = { f: Math.round(b.f + x.x), b: Math.round(b.b + x.x), lo: Math.round(b.lo + x.y), hi: Math.round(b.hi + x.y) };
        let q = hit.findIndex(z => z.f === y.f && z.b === y.b && z.lo === y.lo && z.hi === y.hi);
        if (q < 0) { q = hit.length; hit.push(y); }
        if (!ks.includes(q)) ks.push(q);
      }
    }
    if (ks.length && first < 0) first = k;
    if (first >= 0) hitK.push(ks);
  }
  while (hitK.length && !hitK[hitK.length - 1].length) hitK.pop();
  if (first < 0) return null;
  // the body's hurt boxes on the first active frame
  const at = st.reduce((n, s, k) => (s <= first ? k : n), 0);
  return { ...m, startup: first + 1, active: hitK.length, hit, hitK, hurtA: slots(C, fr[at]).hurt, fx: true };
}

/** a meaty shot's press, from `gap` dots: the latest frame its button can come so that on frame 1 its boxes
 *  are on the defender's standing guard and on his crouching one (a beam grows: EM Disruptor's first boxes
 *  pass over a crouch), or on the standing one alone when none reach the crouch; null when none reach him.
 *  A special's animation is set and stepped in one frame, so its second game frame is the first one shown
 *  (measured: EM Disruptor's 21/16 is on its second sprite on the press's frame) */
export function shotPress(m: MoveInfo, D: Profile, gap: number): number | null {
  if (!m.hitK) return null;
  const meets = (k: number, hurt: Box[]) => m.hitK![k].some(q => { const a = m.hit[q]; return hurt.some(h => a.lo < h.hi && h.lo < a.hi && a.f + h.f > gap && a.b - h.b < gap); });
  const on = m.hitK.map((_, k) => [meets(k, D.sGuard.length ? D.sGuard : D.stand), meets(k, D.cGuard)] as const);
  let k = on.findIndex(([s, c]) => s && c); if (k < 0) k = on.findIndex(([s]) => s);
  return k < 0 ? null : 3 - (m.startup + k);
}

const maxF = (l: Box[]) => l.length ? Math.max(...l.map(b => b.f)) : -Infinity;
/** the most a hit box set can reach into a hurt box set (front to front), where they overlap
 *  in height; -Infinity when they never do. Boxes that only touch in height don't count (box_ck allows an
 *  equal distance, but the ×2.142857 float scale decides it; measured: Akuma's s.LP, 68 dots up at its
 *  bottom, misses Ryu's crouch, 68 at its top) */
export function reachOf(hit: Box[], hurt: Box[]) {
  let r = -Infinity;
  for (const a of hit) for (const h of hurt) if (a.lo < h.hi && h.lo < a.hi) r = Math.max(r, a.f + h.f);
  return r;
}
/** a hit box set against a hurt box set `gap` dots ahead and facing back, both sides of the overlap: the
 *  hurt box's front within the attack's reach, and the defender not past the attack's back edge (a jump
 *  that has crossed over is behind the attack) */
export const meets = (hit: Box[], hurt: Box[], gap: number) =>
  hit.some(a => hurt.some(h => a.lo < h.hi && h.lo < a.hi && a.f + h.f >= gap && gap >= a.b + h.b));
/** a shot's frame (from its first active one) whose boxes first meet `hurt` at `gap`: a projectile out on
 *  frame 1 meets the defender only once it has travelled; -1 when it never does. `close`: dots the
 *  defender comes in a frame (walking toward it) */
export const reachK = (m: MoveInfo, hurt: Box[], gap: number, close = 0) => {
  const K = m.hitK ?? [];
  for (let k = 0; k < K.length; k++) if (K[k].length && meets(K[k].map(i => m.hit[i]), hurt, gap - close * (k + 1))) return k;
  return -1;
};
/** the move from its frame k on (counted from the first active one): a shot that hasn't reached yet */
export function fromK(m: MoveInfo, k: number): MoveInfo {
  const map = new Map<number, number>(), hit: Box[] = [];
  const hitK = (m.hitK ?? []).slice(k).map(l => l.map(i => { if (!map.has(i)) { map.set(i, hit.length); hit.push(m.hit[i]); } return map.get(i)!; }));
  const hf = m.hurtF ?? [];
  return { ...m, startup: m.startup + k, active: Math.max(1, hitK.length), hit, hitK, hurtA: hf[Math.min(m.startup - 1 + k, hf.length - 1)] ?? m.hurtA };
}
const vOverlap = (hit: Box[], hurt: Box[]) => hit.some(a => hurt.some(h => a.lo <= h.hi && h.lo <= a.hi));

/** a character's numbers, from its data */
export function profileOf(C: CharData, N: Record<string, NormalPlay[]> | undefined, list: ListMove[] | undefined): Profile {
  const gaps: string[] = [];
  const thrIn = (list ?? []).filter(m => m.section === 'Throws' && !/\) in the air$/.test(m.input ?? '')).map(m => m.input ?? '').join(' ');
  const throwBtn = /HP/.test(thrIn) ? 'HP' as const : /HK/.test(thrIn) ? 'HK' as const : null;
  if (list && !throwBtn) gaps.push('no normal ground throw in the move list');
  const NN = N ?? {};
  if (!N) gaps.push('no MVC2_NORMALS: normals taken from the usual numbering');
  const nml = (k: string, stick = '') => {
    const m = N ? normal(C, NN, k, stick) : (() => {
      const [r, pk, st] = k.split('/').map(Number), g = 7 + r * 2 + pk;
      return animAt(C, g, st) ? moveOf(C, ROWN[r] + BN[pk * 3 + st], [[g, st]], r * 6 + pk * 3 + st, { stick: r === 1 ? 2 : 5, btns: [BTN[pk][st]], ...(st === 1 ? { chain: true } : {}) }) : null;
    })();
    if (!m && !stick) gaps.push(`no ${k}`);
    // a normal whose attack is an effect (a beam, a projectile) has no attack box of the body's
    if (m && !m.startup) {
      const fx = fxMove(C, m);
      if (fx) { gaps.push(`${m.name}: its attack is an effect's (a projectile), placed as the effect run has it`); return fx; }
      gaps.push(`${m.name}: no attack box on the body (a projectile or effect), not modelled`); return null;
    }
    return m;
  };
  // the meaty low: cr.LK, or the first crouching kick (then punch) that is guarded low
  const crouching = ['1/1/0', '1/1/2', '1/1/1', '1/0/0', '1/0/2', '1/0/1'].map(k => nml(k)).filter((m): m is MoveInfo => !!m && m.startup > 0);
  const low = crouching.find(m => m.guard === 'low') ?? crouching[0] ?? null;
  if (low && low.guard !== 'low') gaps.push(`no crouching normal is guarded low: ${low.name} (${low.guard}) stands in`);
  // the tests' knockdown: a normal (any button and stick) whose hit knocks down (reaction 4),
  // heavies first; else one with a down time
  const all: MoveInfo[] = [];
  for (const k of ['1/1/2', '0/1/2', '1/0/2', '0/0/2', '1/1/1', '0/1/1', '1/0/1', '0/0/1']) for (const n of NN[k] ?? []) {
    if (n[0].startsWith('super jump')) continue;
    const m = normal(C, NN, k, n[0]); if (m) all.push(m);   // its attack may be an effect's
  }
  const sweep = all.find(m => m.react === 4) ?? all.find(m => m.down > 0) ?? null;
  // a ground overhead: any stand or crouch normal, any stick, guarded overhead (guard type 2)
  const ground: MoveInfo[] = [];
  for (const k of Object.keys(NN)) {
    if (!/^[01]\//.test(k)) continue;
    for (const n of NN[k] ?? []) { if (n[0].startsWith('super jump')) continue; const m = normal(C, NN, k, n[0]); if (m && m.startup > 0) ground.push(m); }
  }
  const ovh = ground.filter(m => m.guard === 'overhead').sort((x, y) => x.startup - y.startup)[0] ?? null;
  // the instant overhead: each air normal pressed on the first frame in the air
  let ioh: Profile['ioh'] = null;
  if (jumpHeight(C.id, 1) == null) gaps.push('no jump speed: no instant overhead looked for');
  else for (const k of ['2/0/0', '2/1/0', '2/0/1', '2/1/1', '2/0/2', '2/1/2']) {
    const l = NN[k]; if (!l) continue;
    const n = l.find(x => !x[0].startsWith('super jump')) ?? l[0];
    const m = normal(C, NN, k, n[0]); if (!m || !m.startup || m.guard !== 'overhead') continue;
    const fr = framesOf(C, m.anim); if (!fr) continue;
    let hit0: Box[] = [];
    for (const f of fr) { const sl = slots(C, f); if (sl.atk.length) { hit0 = sl.atk; break; } }
    const at = m.startup, h = jumpHeight(C.id, at)!;
    const low = h + Math.min(...hit0.map(b => b.lo));
    if (!ioh || low < ioh.h + Math.min(...ioh.hit0.map(b => b.lo))) ioh = { m, at, h, hit0 };
  }
  if (!sweep) gaps.push('no normal knocks down: the tests knock down with the launcher, his air recovery held off');
  const step = NN['0/0/2']?.some(x => x[0] === '→') ? normal(C, NN, '0/0/2', '→') : null;
  const stepK = NN['0/1/2']?.some(x => x[0] === '→') ? normal(C, NN, '0/1/2', '→') : null;
  const boxes = (g: number, i: number, k: 'hurt' | 'catch') => {
    const s = firstSlots(C, g, i); if (!s) { gaps.push(`no animation ${g}/${i}`); return []; }
    return s[k];
  };
  const stand = boxes(0, 0, 'hurt'), s00 = firstSlots(C, 0, 0);
  // the jump's first (pre-jump) frames: byte 1 set (act_jump keeps STANCE_STAND while cg_type is set)
  const jp = animAt(C, 1, 0), jf = jp ? chain(C, jp).frames : [];
  let preJump = 0; for (const f of jf) { if (parseInt(f[2].substr(2, 2), 16) & 1) preJump += dur(f); else break; }
  if (!preJump) gaps.push('no pre-jump frames found in 1/0');
  const jump = [...boxes(1, 0, 'hurt'), ...boxes(1, 1, 'hurt')];
  const jumpOf = (i: number) => {
    const out: [number, Box[]][] = []; let t = 1;
    for (const f of framesOf(C, [[1, i]]) ?? []) {
      const h = slots(C, f).hurt, last = out[out.length - 1]?.[1];
      if (!last || JSON.stringify(last) !== JSON.stringify(h)) out.push([t, h]);
      t += dur(f); if (t > 80) break;
    }
    return out;
  };
  // push boxes' y counts up from the feet the other way round from the hurt boxes' (pl_push: pb->y + pos.y)
  const pushUp = (r: number[] | undefined): Box | null => r ? { f: r[1] - r[0], b: -r[0] - r[1], lo: r[2] - r[3], hi: r[2] + r[3] } : null;
  const len = (g: number, i: number) => { const p = animAt(C, g, i); return p ? chain(C, p).frames.reduce((s, f) => s + dur(f), 0) : 0; };
  // to the end of the frame marked END (byte 3 & 0x80), where pl_char_move returns < 0 and the code moves on
  // (the get-up: act_get_up_rise, pl_main.c, stands him up then; what the animation goes on to never plays)
  const toEnd = (g: number, i: number) => {
    const p = animAt(C, g, i); if (!p) return 0;
    let n = 0;
    for (const f of chain(C, p).frames) { n += dur(f); if (parseInt(f[2].substr(6, 2), 16) & 0x80) break; }
    return n;
  };
  const roll = moveOf(C, 'forward roll', [[17, 2]], -1);
  // the reversal: the ground special with the most invincibility for its start-up (no hyper: it needs meter)
  let rev: Reversal | null = null;
  const cands: Reversal[] = [];
  for (const m of list ?? []) {
    const kind = m.section === 'Special moves' ? 'special' : null;
    if (!kind || m.air || !m.anims.length) continue;
    const vs = m.variants?.length ? m.variants : [{ label: '', anims: m.anims }];
    for (const v of vs) {
      if (/\bair\b/i.test(v.label) || /stolen/i.test(m.name)) continue;
      const mv = moveOf(C, m.name + (v.label ? ` (${v.label})` : ''), [played(C.id, v.anims[0] as [number, number])], -1);
      if (mv && mv.startup > 0 && mv.inv > 0) cands.push({ name: mv.name, input: m.input ?? '', kind, m: mv });
    }
  }
  for (const r of cands) codeSteps(C.id, r.m);
  const score = (r: Reversal) => (r.kind === 'special' ? 0 : 1000) + (r.m.inv >= r.m.startup ? r.m.startup : 100 + r.m.startup - r.m.inv);
  // Cammy's two Cannon Spikes tie: the H one, which her recordings press (the tests read the button off the name)
  const heavy = (r: Reversal) => +(C.id === CAMMY_ID && /\(H\b/.test(r.name));
  cands.sort((x, y) => score(x) - score(y) || heavy(y) - heavy(x));
  rev = cands[0] ?? null;
  // Sakura's →↓↘ + LP brings out nothing on frame 1, True Reversals or not (measured: no attack of hers in
  // any all-pairs reversal cell)
  if (!rev && C.id !== SAKURA_ID) {
    // nothing starts free of hurt boxes: the wake-up input is →↓↘ + LP, and with True Reversals the special on
    // that motion comes out on frame 1 (measured: Captain America's Stars & Stripes, Wolverine's Tornado Claw,
    // Sonson's Seiten Rengeki). Its invincibility set in code (CODE_INV) is added where it is measured
    const dp = (list ?? []).find(m => m.section === 'Special moves' && !m.air && /^→↓↘ \+ P$/.test(m.input ?? '') && m.anims.length);
    if (dp) {
      const v = dp.variants?.find(x => /^L\b/.test(x.label) && !/air/i.test(x.label)) ?? { label: '', anims: dp.anims };
      const mv = moveOf(C, dp.name + (v.label ? ` (${v.label})` : ''), [played(C.id, v.anims[0] as [number, number])], -1);
      if (mv && mv.startup > 0) {
        const ci = CODE_INV.find(([cid, name]) => cid === C.id && name === dp.name);
        if (ci) mv.inv = Math.max(mv.inv, ci[2]);
        codeSteps(C.id, mv);
        rev = { name: mv.name, input: dp.input ?? '', kind: 'special', m: mv };
      }
    }
  }
  // no reversal, but a →↓↘ + P special all the same: True Reversals brings it out on frame 1 (measured: B.B. Hood,
  // Jill, Roll, Sentinel, Spiral, Strider and Tron attack on 1 in the bait cell, M. Bison warps)
  let dpTR: MoveInfo | null = null;
  if (!rev && C.id !== SAKURA_ID) {
    const dp = (list ?? []).find(m => m.section === 'Special moves' && !m.air && /^→↓↘ \+ P( or K)?$/.test(m.input ?? '') && m.anims.length);
    if (dp) {
      const v = dp.variants?.find(x => /^L\b/.test(x.label) && !/air/i.test(x.label)) ?? { label: '', anims: dp.anims };
      dpTR = moveOf(C, dp.name + (v.label ? ` (${v.label})` : ''), [played(C.id, v.anims[0] as [number, number])], -1);
    }
  }
  if (!list) gaps.push('no move list: no reversal looked for');
  else if (!rev) gaps.push('no ground special or hyper starts with frames free of hurt boxes');
  return {
    id: C.id, name: nameOf(C.id), slug: slugOf(C.id),
    low, sLP: nml('0/0/0'), sHK: nml('0/1/2'), sHP: nml('0/0/2'), jLK: nml('2/1/0'), jHK: nml('2/1/2'), jLP: nml('2/0/0')?.anim[0], jHP: nml('2/0/2')?.anim[0],
    jDLK: (m => m && { ...m, name: 'j.↓+LK' })(N?.['2/1/0']?.some(x => x[0] === '↓') ? nml('2/1/0', '↓') : null), crLP: nml('1/0/0'), crHP: nml('1/0/2'),
    guardStart: framesOf(C, [[5, 0]])?.[0]?.[0] ?? null,
    stepHP: step ?? nml('0/0/2'), stepHK: stepK ?? nml('0/1/2'), sweep,
    // crouchIn: the crouch's first picture (3/0), where a crouch that isn't a guard starts on frame 1
    stand, crouch: boxes(3, 1, 'hurt'), crouchIn: boxes(3, 0, 'hurt'), sGuard: boxes(5, 0, 'hurt'), cGuard: boxes(5, 4, 'hurt'), jump,
    catchBox: s00?.catch ?? [], reach: s00?.reach ?? null, throwBtn, push: boxOf(C.boxes[0x7e0 / 8]), pushAir: pushUp(C.boxes[0x7e0 / 8 + 2]), jumpF: { nj: jumpOf(0), fj: jumpOf(1), ub: jumpOf(2) }, jumpCatch: boxes(1, 0, 'catch'), crouchCatch: boxes(3, 1, 'catch'), cGuardCatch: boxes(5, 4, 'catch'),
    preJump, jumpTotal: len(1, 1), dashTotal: len(2, 0), getUp: toEnd(17, 0),
    rollF: roll ? { total: roll.total, inv: roll.inv } : null,
    airDash: AIR8.has(C.id) ? '8way' : AIRF.has(C.id) ? 'fwd' : null,
    ioh, ovh, rev, dpTR, gaps,
  };
}

/* ---------- the options ---------- */
export interface Opt { id: string; name: string; short: string; bad?: boolean; /** after another knockdown than the sweep */ kd?: 'slam' }
/** an option of the catalogue this attacker doesn't have, and why */
export interface Lack { id: string; name: string; why: string }
/** every setup any attacker might have; attacksOf picks the ones a character's data gives it */
export const ATTACK_IDS = ['meaty', 'shk', 'crhp', 'slp', 'ovh', 'ioh', 'tjf', 'tjx', 'thr4', 'bait', 'dashpsy', 'late', 'tje', 'thr1'] as const;
/** the bad options, late or mistimed, at the end as in engine.ts's ATTACKS: the mistimed low, the
 *  empty tri-jump's late low, and the throw on frame 1, which can't throw yet */
const BAD = new Set(['late', 'tje', 'thr1']);
export const DEFENCE_IDS = ['sg', 'cg', 'xg', 'ub', 'nj', 'fj', 'tech', 'pb', 'srk', 'mash', 'tag', 'roll'] as const;
/** the defences True Reversals changes: each has a cell with it on */
export const TR_ROWS: ReadonlySet<string> = new Set(['srk', 'tag']);
/* ---- up on frame 1, then a move ----
   The jump's start-up has no hurt box near the floor, so a low passes under it, and a special, a hyper or a
   command throw may start from it (act_jump has no check for normals; sp_ng_act_tbl allows N_JUMP). The rows are
   the moves that beat a low so in the game (truelow.json, tools/true_low.py matrix): one a move, the button on
   frame 2 with up still held. Magneto's cells are played (cast_measured.json, which ownsets.ts puts over these), and
   so are everyone's against Ryu's rows (up_measured.json); the rest are worked out from them (upCell). */
export interface UpRow { id: string; move: string; input: string; strength: string; also: string[]; hyper: boolean; cls: string; starts: number;
  steps: [number, number, string[]][]; charge?: number; chargeBtn?: string[]; lie?: number; gap?: number;
  meaty: { side: Side; short: string; at: number; back?: number; how?: string | null } | null }
export const upRowsOf = (D: Profile): UpRow[] => (TL.rows as unknown as Record<string, UpRow[]>)[D.slug] ?? [];
export const isUp = (d: string) => d.startsWith('up_');
/** a cell with no verdict yet: neither worked out nor played */
export const PENDING = '…';
/** an attacker's cell of an up row. nj: his setup against ↑ alone, the same jump start on frame 1 */
export function upCell(a: string, d: string, A: Profile, D: Profile, nj?: Cell): Cell {
  const r = upRowsOf(D).find(x => x.id === d)!, an = A.name;
  type Seen = { side: Side; short: string; title: string; ev: Ev };
  const played = (CASTM as unknown as Record<string, Record<string, Seen | 1>>)[D.slug] ?? {}, by = (id: string) => { const v = played[`${id}|${d}|0`]; return v && v !== 1 ? v : null; };
  const base = { a, d, tr: false, uses: [] as string[], basis: 'inferred' as Basis }, m = by(a);
  const none: Cell = { ...base, side: 'N', short: PENDING, title: 'Not worked out or tested yet', why: [], ev: { k: 'none' } };
  const up = `Up on frame 1 starts the jump, with no hurt box near the floor: a low passes under it. The ${r.move} starts out of it on frame ${r.starts}.`;
  const from = (v: Seen) => `Worked out from Magneto's, played in Flycast: ${v.title.charAt(0).toLowerCase()}${v.title.slice(1)}.`;
  // (a punish, and who is free first, are Magneto's own: his normals and his guard)
  const copy = (v0: Seen, why: string[] = []): Cell => {
    const own = v0.short === 'punished' || v0.short.startsWith('block'), b = (v0.ev as { blocked?: number }).blocked;
    const v: Seen = own ? { side: 'N', short: b ? 'block' : 'whiffs', title: v0.title.split(/; | and is free/)[0], ev: { k: 'none', ...(b ? { blocked: b } : {}) } } : v0;
    return { ...base, side: v.side, short: v.short, title: v.title.replaceAll('Magneto', an), ev: v.ev, why: [up, ...why, from(v0), ...(own ? [`What ${an} can punish it with isn't tested.`] : [])] };
  };
  const hits = (t: number, why: string[]): Cell => ({ ...base, side: 'R', short: 'reversal', title: `The ${r.move} hits ${an} on frame ${t}`, ev: { k: 'hitM', at: t, by: 'rev' }, why: [up, ...why] });
  const hit = (at: number, what: string, why: string[]): Cell => ({ ...base, side: 'M', short: 'hit', title: `The ${what} hits on frame ${at}, ${at < r.starts ? 'in the jump\'s start-up' : `out of the ${r.move}`}`, ev: { k: 'hitR', at, how: 'hi', by: 'att' }, why: [up, ...why] });
  // (the attacker's own cells, played from his real knockdown, go over these: ownsets.ts)
  const G = globalThis as { MVC2_NO_OWN_MEASURED?: boolean; window?: { MVC2_ATT?: Record<string, Record<string, unknown>> } };
  const own = A.slug === 'magneto' || G.MVC2_NO_OWN_MEASURED || G.window?.MVC2_ATT?.[A.slug]?.[D.slug] ? undefined : (UPM as unknown as Record<string, Record<string, Seen>>)[`${A.slug}|${D.slug}`]?.[`${a}|${d}`];
  if (own) return { ...base, basis: 'measured', side: own.side, short: own.short, title: own.title, ev: own.ev, why: [up, `Played in Flycast: ${own.title.charAt(0).toLowerCase()}${own.title.slice(1)}.`] };
  // what reaches the jump's start-up on frame 1 comes before any move can start
  const e = nj?.ev;
  if (e && (e.k === 'hitR' || e.k === 'arm') && e.at <= 1) {
    const g = by('crhp');
    if (g?.short === 'armour') return copy({ ...g, title: g.title.replace(/^Armour takes the .*? on frame/, 'Armour takes the attack on frame') }, ['Armour from frame 1.']);
    return hit(1, 'attack', ['It is active on frame 1 and reaches the jump\'s start-up.']);
  }
  if (e?.k === 'thrR' && e.at < r.starts) return none;
  /** the first frame the move reaches a fighter standing still at the low's spacing, and at the throw's */
  const reach = (UPM as unknown as { first: Record<string, Partial<Record<string, [number, 'hit' | 'throw']>>> }).first[`${D.slug}|${d}`] ?? {}, t = reach.late?.[0] ?? null;
  if (a === 'meaty') {
    if (!m) return none;
    const n = A.low?.active ?? 4, lo = A.low?.name ?? 'low';
    if (r.cls !== 'C' || n >= r.starts) return copy(m, r.cls === 'C' ? [`The ${lo} is still active on frame ${r.starts}, and the move has no protection as it starts.`] : []);
    return t ? hits(t, [`The ${lo} is active on frame 1 only, so it is over when the move starts.`]) : none;
  }
  if (a === 'late' || a === 'thr1') {
    // a race: his attack's first active frame against the move's
    const w = a === 'late' ? A.low : A.throwBtn === 'HK' ? A.sHK : A.sHP;
    if (!m || !w) return none;
    const at = (a === 'late' ? 4 : 0) + w.startup, his = 6, say = `${an}'s ${w.name} is active on frame ${at}.`, [f, how] = reach[a] ?? [null, 'hit'];
    if (m.short === 'armour' && !(f && f < at))
      return copy({ ...m, title: m.title.replace(/^Armour takes the .*? on frame \d+/, `Armour takes the ${w.name} on frame ${at}`), ev: { ...m.ev, at } as Ev }, [say]);
    if (f && f < at) return how === 'throw' ? { ...hits(f, [say]), short: 'throws', title: `The ${r.move} throws ${an} on frame ${f}`, ev: { k: 'thrM', at: f } } : hits(f, [say]);
    // as Magneto's attack, active on 6: it came out ahead, or missed him altogether
    if (m.ev.k === 'hitM' || m.ev.k === 'thrM' || (m.ev.k === 'none' && f == null)) return copy(m, [say]);
    if (f === at) return how === 'throw' ? (at === his ? copy(m, [say]) : none) : { ...base, side: 'N', short: 'trade', title: `The ${w.name} and the ${r.move} hit each other on frame ${at}`, ev: { k: 'trade', at, then: at }, why: [up, say, `The ${r.move} reaches a fighter standing there on frame ${f} (measured).`] };
    return hit(at, w.name, [say, f ? `The ${r.move} reaches a fighter standing there on frame ${f} (measured).` : `The ${r.move} doesn't reach a fighter standing there (measured).`]);
  }
  return m && (a === 'thr4' || a === 'bait' || a === 'dashpsy') ? copy(m) : none;
}
/** the partner a raw tag brings in: Captain Commando, the partner of every wake-up here (Ryu for himself) */
export const TAG_PARTNER = 0x38, tagPartnerOf = (id: number) => id === TAG_PARTNER ? 0x00 : TAG_PARTNER;
/** the recovery roll: ukemi_flag, which sjump_ukemi_ck needs, is set by the throws' catches and by
 *  every knock-flying or slam reaction (dm_blow_set, dm_down_set; dm_buttobi_ukemi_ng clears it), and
 *  the roll is taken as the defender lands from the knockdown (dm_buttobi_down, dm_slam_down,
 *  dm_sweep_move). After a sweep he rolls as he lands, before the attacker recovers */
export const ROLL_LACK: Lack = { id: 'roll', name: 'Recovery roll', why: 'he rolls as he lands from the sweep, before the attacker recovers: no setup is ready for it (measured)' };
/** the attacker's options against this defender, and the catalogue's options it lacks */
export function optionsOf(A: Profile, D: Profile): { has: Opt[]; lacks: Lack[] } {
  const all = attacksOf(A), has: Opt[] = [], lacks: Lack[] = [];
  const P = pairOf(A, D, null);
  const why = (id: string): string | null => {
    // the setup can only start once the attacker is free after his knockdown, as in a match (the
    // tests hold the defender down for the spacing and timing, never for extra time)
    const at = kdFreeAt(A, D), st = A.kd?.starts[id];
    if (at != null && st != null && st < at)
      return `n/a after a sweep: ${A.name} is free on frame ${at} after his ${A.sweep?.name ?? 'sweep'} against ${D.name} (measured); this setup starts on frame ${st}`;
    // a meaty whose hit boxes reach no part of the standing defender, at any spacing
    const g = ({ meaty: P.gLow, late: P.gLow, shk: P.gShk, crhp: P.gCrhp, slp: P.gSlp, ovh: P.gOvh } as Record<string, number | null | undefined>)[id];
    const m = ({ meaty: A.low, late: A.low, shk: A.sHK, crhp: A.crHP, slp: A.sLP, ovh: A.ovh } as Record<string, MoveInfo | null>)[id];
    if (m && g != null && !Number.isFinite(g)) return `${m.name}'s hit boxes don't reach ${D.name} standing at any spacing`;
    switch (id) {
      case 'tjf': case 'tjx': case 'tje':
        if (A.airDash !== '8way') return `a tri-jump is a super jump with an air dash down-forward: ${A.name} has ${A.airDash === 'fwd' ? 'only a forward air dash' : 'no air dash'}`;
        // Blackheart's air dash (pl_fly.c fly_start5) keeps only forward or back and rises: no dash down. The cross-up
        // (tjx) needs only the forward dash
        if (id !== 'tjx' && A.slug === 'blackheart') return `a tri-jump is a super jump with an air dash down-forward: ${A.name}'s air dash goes only forward or back, rising 3 dots a frame (fly_start5; measured: every direction gives the same path)`;
        if (id === 'tje' && TJE_NO_LAND[A.slug]) return TJE_NO_LAND[A.slug];
        if (id === 'tjx' && NO_CROSS.has(A.slug)) return `${A.name}'s forward air dash barely moves him: from 50 dots he is still 43-53 units in front on frame 0, so no spacing the push boxes allow ends behind ${D.name} (measured)`;
        return null;
      case 'dashpsy':
        if (A.id === PSYLOCKE) return 'Psylocke can\'t call herself';
        if (NO_CROSS.has(A.slug)) return `${A.name}'s forward air dash barely moves him: called and dashed as Magneto does, he is still 36 units in front on frame 0 and 5 on frame 2 (measured): he never crosses over before the blade`;
        return A.airDash === '8way' ? null : 'a cross-up: drawn only for 8-way air dashers; which plain jumps cross up isn\'t in the data';
      case 'psy': return A.id === PSYLOCKE ? 'Psylocke can\'t call herself' : null;
      case 'thr4': case 'thr1':
        if (!A.throwBtn) return `${A.name} has no normal throw (only special or hyper throws)`;
        if (P.thrReach != null && P.touch != null && P.touch > P.thrReach) return `the push boxes stop ${A.name} ${P.touch} dots from ${D.name}, past his throw's reach (${P.thrReach})`;
        if (A.slug === 'guile') return `n/a after a sweep: Guile's cr.HK slides the lying defender 10 units a frame into the corner, about 200 units away on frame 0: out of walking reach by frame ${id === 'thr4' ? 4 : 1} (measured)`;
        return null;
      case 'ovh': return A.ovh ? null : `none of ${A.name}'s ground normals is guarded overhead`;
      case 'ioh': {
        if (!A.ioh) return `none of ${A.name}'s air normals is guarded overhead${A.gaps.some(g => g.startsWith('no jump speed')) ? ' (or no jump speed)' : ''}`;
        // four attack buttons: a medium comes only from pressing the light twice (a chain), after the light itself
        if (A.ioh.m.input?.chain) return `${A.name}'s overhead air normal is ${A.ioh.m.name}, a medium: it comes only from a chain after the ${A.ioh.m.name.replace('M', 'L')}, never first off the jump`;
        if (!P.ioh.c) return `${A.ioh.m.name} comes out ${A.ioh.at} frames into the jump, its hit box ${Math.round(P.iohLow ?? 0)} dots up: above ${D.name}'s crouching guard (top ${P.cTop ?? '?'})${P.gIoh == null ? ', or out of reach' : ''}`;
        return null;
      }
    }
    return null;
  };
  // a setup that starts too soon after the sweep, done after the slam instead where that gives the
  // time (Magneto: he is free in the air before the get-up, lands about 4 frames after it starts)
  const slamOk = (id: string) => {
    const sl = A.kd?.slam?.[D.slug], st = A.kd?.starts[id], gr = A.kd?.ground[id];
    if (!sl || st == null) return false;
    const at = (n: number) => n - D.getUp + 2 - ((A.kd?.slamRise ?? 29) - 29);
    return st >= at(sl.air) && (gr == null || gr >= at(sl.ground));
  };
  for (const o of all) {
    const w = why(o.id);
    if (w && w.startsWith('n/a after a sweep') && slamOk(o.id)) has.push({ ...o, kd: 'slam' });
    else if (w) {
      const sl = A.kd?.slam;
      const more = !w.startsWith('n/a after a sweep') || !sl ? ''
        : sl[D.slug] === null ? `; the air-combo slam (test_wakeup.py's knockdown) doesn't knock ${D.name} down (measured: the combo drops)`
        : sl[D.slug] ? `; after the air-combo slam he lands on frame ${sl[D.slug]!.ground - D.getUp + 2 - ((A.kd?.slamRise ?? 29) - 29)} (measured), still too late` : '';
      lacks.push({ id: o.id, name: o.name, why: w + more });
    }
    else has.push(o);
  }
  return { has, lacks };
}
export function attacksOf(A: Profile): Opt[] {
  const lo = A.low?.name ?? 'low';
  const list: Opt[] = [
    { id: 'meaty', name: `Meaty ${lo}`, short: lo },
    // Magneto's heavy meaty is his launcher, as on his page against Ryu (engine.ts crhp); the others' the s.HK
    A.id === 44 ? { id: 'crhp', name: `Meaty ${A.crHP?.name ?? 'cr.HP'} (the launcher)`, short: A.crHP?.name ?? 'cr.HP' }
      : { id: 'shk', name: `Meaty ${A.sHK?.name ?? 's.HK'}`, short: A.sHK?.name ?? 's.HK' },
    { id: 'slp', name: `Meaty ${A.sLP?.name ?? 's.LP'}`, short: A.sLP?.name ?? 's.LP' },
    { id: 'late', name: `Mistimed meaty: ${lo} pressed on frame 5`, short: 'Late f5' },
    { id: 'ovh', name: `Meaty overhead: ${A.ovh?.name ?? 'none'}`, short: A.ovh?.name ?? 'Overhead' },
    { id: 'ioh', name: `Instant overhead: ${A.ioh?.m.name ?? 'none'} on the way up`, short: 'Inst. OH' },
    { id: 'tjf', name: `Tri-jump ${A.jLK?.name ?? 'j.LK'}, in front`, short: 'TJ front' },
    { id: 'tjx', name: `Tri-jump ${crossMove(A)?.name ?? 'j.LK'}, cross-up`, short: 'TJ cross' },
    { id: 'tje', name: `Empty tri-jump, ${lo} on landing`, short: 'Late low' },
    { id: 'thr4', name: `Throw on frame ${THR}, the first one`, short: `Throw f${THR}` },
    { id: 'thr1', name: `Throw on frame 1 (comes out as ${A.throwBtn === 'HK' ? A.stepHK?.name ?? 's.HK' : A.sHP?.name ?? 's.HP'})`, short: 'Throw f1' },
    { id: 'bait', name: 'Shimmy (back off and block)', short: 'Shimmy' },
    { id: 'dashpsy', name: 'Dash, assist, jump over', short: 'Dash+A' },
  ];
  const at = (id: string) => (ATTACK_IDS as readonly string[]).indexOf(id);
  return list.map(o => BAD.has(o.id) ? { ...o, bad: true } : o).sort((x, y) => at(x.id) - at(y.id));
}
export function defencesOf(D: Profile): Opt[] {
  return [
    { id: 'sg', name: 'Hold ← (stand guard)', short: '← guard' },
    { id: 'cg', name: 'Hold ↙ (crouch guard)', short: '↙ guard' },
    { id: 'xg', name: 'Hold → (guard the cross-up)', short: '→ guard' },
    { id: 'ub', name: 'Hold ↖ (guard or jump back)', short: '↖ OS' },
    { id: 'nj', name: 'Jump straight up', short: '↑ jump' },
    { id: 'fj', name: 'Jump forward', short: '↗ jump' },
    { id: 'tech', name: `Throw attempt (→+HP mashed; out of reach, ${D.stepHP?.name ?? 's.HP'})`, short: 'Throw' },
    { id: 'pb', name: 'Hold ↙, press LP+HP (push block)', short: '↙ PP' },
    { id: 'srk', name: D.rev ? `Reversal: ${D.rev.name}` : 'Reversal (none found)', short: D.rev ? 'Reversal' : 'No rev.' },
    ...upRowsOf(D).map(r => ({ id: r.id, name: `↑ on frame 1, then ${r.move} on frame 2 (${r.input})`, short: `↑ ${shortMove(r.move)}` })),
    { id: 'mash', name: MASH_SP[D.slug] ? `Mash LP: ${MASH_SP[D.slug].name}` : `Mash ${D.crLP?.name ?? 'cr.LP'}`, short: 'Mash' },
    { id: 'tag', name: 'Raw tag (LP+LK: partner 1)', short: 'Raw tag' },
    { id: 'roll', name: 'Roll (as he lands from the sweep)', short: 'Roll' },
  ];
}

/* ---------- the verdicts ---------- */
export type Ev =
  | { k: 'hitR'; at: number; how: 'hi' | 'lo' | 'cr' | 'air'; by: 'att' | 'psy' }
  | { k: 'blk'; at: number; from: number; crouch: boolean; by: 'att' | 'psy'; pb?: boolean; then?: number; why?: string }
  | { k: 'thrR'; at: number } | { k: 'tech'; at: number; grab: number; hit?: number } | { k: 'thrM'; at: number }
  | { k: 'hitM'; at: number; air?: boolean; by: 'rev' | 'jab' | 'chp' | 'tag' | 'cap' | 'step' }
  | { k: 'hitPsy'; at: number; then: number; why?: string } | { k: 'trade'; at: number; /** the defender's hit (a measured trade names none: on `at`) */ then?: number }
  | { k: 'punish'; at: number; blocked?: number; /** the punisher's first frame, past a whiffed move */ from?: number } | { k: 'esc' } | { k: 'race'; at: number } | { k: 'none'; why?: string; blocked?: number }
  /** the defender's armour takes the hit at `at`: no flinch, and what he was doing goes on, 6 frames
   *  late; `back` is his attack hitting the attacker after it, `jump` his jump going on */
  | { k: 'arm'; at: number; how: 'hi' | 'lo' | 'cr'; by: 'att' | 'psy'; back?: { at: number; by: 'jab' | 'step' | 'rev' }; jump?: boolean;
      /** the frame a second hit of the move breaks the armour: hitstun from there */
      brk?: number };
export type Basis = 'data' | 'rule' | 'inferred' | 'measured';
export interface Cell {
  /** the frames its scene shows after the wake-up (70), more where the punish comes later (pairplay.ts) */
  span?: number;
  /** (roll) after a knockdown with no roll: he gets up where he lies (ownsets.ts noRoll) */
  rises?: boolean;
  /** played with the defender's assist called (called.ts) */
  call?: boolean; a: string; d: string; tr: boolean; side: Side; short: string; title: string; why: string[]; ev: Ev; basis: Basis; uses: string[]; kd?: 'slam' }

const fmt = (n: number) => (n > 0 ? '+' : '') + n;
const stunOf = (m: MoveInfo) => guardStunOf(m.rec);
/** the frame (from the press) its last hit makes contact: a hit box after a gap in the active frames is a hit of its
 *  own, and its guard sets the stun again (Magneto's s.HK is blocked twice and is -9, not -17: measured) */
const lastContact = (m: MoveInfo) => { const k = m.hitK ?? []; let l = 0; for (let i = 1; i < k.length; i++) if (k[i].length && !k[i - 1].length) l = i; return m.startup + l; };
/** measured where the rule is off: a contact frame with a jump code loops in the hit stop (pl_frame_jump), so the
 *  move ends sooner (engine.ts BLOCK_ADV: Magneto's s.LP is +2, not 0) */
const MEASURED_ADV: Record<string, number> = { [`44:s.LP`]: BLOCK_ADV.magSLP, [`44:s.HK`]: BLOCK_ADV.magSHK, [`44:cr.LK`]: BLOCK_ADV.magCrLK };
/** the attacker's frame advantage when blocked */
const blockAdv = (m: MoveInfo, id?: number) => MEASURED_ADV[`${id}:${m.name}`] ?? stunOf(m) - (m.total - lastContact(m));
const LAND = 4;
/** the empty tri-jump can't land by frame 4 (LAND) after a sweep, however early it starts (measured in
 *  test_wakeup.py and test_wakeup_all.py) */
const TJE_NO_LAND: Record<string, string> = {
  magneto: "Magneto's air dash comes out 10 frames into the super jump at the earliest and lasts 23 frames, 16 dots up; he falls for 10 more: the earliest empty tri-jump after a knockdown lands on frame 19 (measured)",
  storm: "the air dash comes out 10 frames into the super jump at the earliest: even from her first free frame after her sweep, Storm lands about frame 9 (measured)",
  dhalsim: "the air dash comes out 10 frames into the super jump at the earliest (on -14 from his first free frame, -24) and lasts to frame 3; Dhalsim lands on 8 (measured)",
  doom: "the air dash comes out 10 frames into the super jump at the earliest (on -14 from his first free frame, -24) and lasts to frame 3, holding him about 34 units up: a low pressed on 4 comes out in the air (measured)",
  iron_man: "the air dash comes out 10 frames into the super jump at the earliest (on -14 from his first free frame, -24) and lasts to frame 3, holding him about 34 units up: a low pressed on 4 comes out in the air (measured)",
  war_machine: "the air dash comes out 10 frames into the super jump at the earliest (on -14 from his first free frame, -24) and lasts to frame 3, holding him about 34 units up: a low pressed on 4 comes out in the air (measured)",
};
/** the frame of the move his throw input gives (→+HP out of throw reach) from which he is off the
 *  ground: catch_stance_ck refuses a ground throw on a fighter in the air. Measured in the all-pairs
 *  frame-1 throw setups: only Hayato's leaves the ground before frame 5 (y 8.6 units on its 3rd frame) */
const SHP_AIR: Record<string, number> = { hayato: 3 };
/** the frame of a True Reversal from which the fighter is off the ground (catch_stance_ck: no ground throw takes
 *  him). Measured in the all-pairs frame-4 throw setups: Psylocke's Psy-Blade (L, ground) is airborne on frame 2 */
const REV_AIR: Record<string, number> = { 'Psy-Blade (L, ground)': 2 };
/** no tri-jump cross-up: the forward air dash barely moves them (measured) */
const NO_CROSS = new Set(['doom', 'iron_man', 'war_machine']);
/** the first frame a throw is sure to take the defender. nml_catch_ng_timer reaches 0 on frame 4,
 *  during the defender's own move; pl_list_set (pl_team.c) moves side game_timer0 & 1 first and
 *  the order swaps every frame, so a throw on frame 4 grabs only when the defender's side moved
 *  first that frame, and comes out as the button's normal otherwise (measured in test_wakeup.py,
 *  Magneto throwing Ryu). The setups line the move order up so that the defender's side moves first
 *  on frame 4 (the knockdown is done on an even game_timer0, as the game tests do), so frame 4 grabs:
 *  measured. The same order puts a 4-frame pre-jump in the air before the throw is checked */
export const THR = 4;
/** a throw tech's break, frames after the grab: the 10-frame freeze, the 4-frame window, the break
 *  (measured with Ryu: grabbed on frame 4, knocked apart on 27) */
export const TECH_AFTER = 23;
/** Throwers whose break comes on another frame than TECH_AFTER after the grab (measured against Ryu's frame-4 break
 *  and push block: 13 frames for Wolverine, Bone Wolverine, Servbot and Silver Samurai, 28 for Roll) */
export const TECH_AFTER_BY: Record<string, number> = { wolverine: 13, bone_wolverine: 13, servbot: 13, silver_samurai: 13, roll: 28 };
/** Throws that hit before they can be broken: the frame Ryu takes damage, grabbed on frame 4 (measured) */
export const THROW_HIT_BY: Record<string, number> = { juggernaut: 26, roll: 25 };
/** a reversal whose input ends in an up direction (Guile's and Charlie's charge ↓ ↑ + K): the stick
 *  is up as the get-up ends, so frame 1 is the jump's start, with the jump's hurt boxes and no guard,
 *  and the special, refused during the get-up (sp_ok_ck, N_GET_UP), starts on frame 2 from the
 *  pre-jump (sp_ng_act_tbl allows N_JUMP). A charge counts during the knockdown: the command check
 *  runs every frame whatever the state (pl_wait_com_ck, com_tame_hold), and the knockdown is longer
 *  than the 40 frames Guile's needs */
/** Moves whose code steps the animation more than once a frame, so its frames come sooner than their lengths add up
 *  to: [character, animation group, numbers, frames sooner from the take-off]. Guile's Somersault Kick (s_pl02.c):
 *  smr_init sets the animation and runs smr_start, whose pl_char_move counts the first frame at once; on the take-off
 *  frame smr_start runs smr_jump, which steps it, and then steps it again. Its first hit box is on its 7th frame, not
 *  the 9th (measured: started on frame 2, hit on 8). Cable's Psimitar (L) (s_pl17.c): psimitar_init sets the animation
 *  and runs psimitar_move, whose pl_char_move counts the first frame at once; his hurt boxes come back and his hit
 *  lands on frame 4, not 5 (measured: a trade with Magneto's tri-jump on frame 4). Omega Red's Omega Strike (s_pl30.c):
 *  strike_init sets the animation (21/0x2A-0x2C) and runs strike_throw, whose pl_char_move counts the first frame at
 *  once; as a True Reversal his hurt boxes come back on frame 4 and his first hit box is on 14, not 5 and 15
 *  (measured: hit by Magneto's meaty cr.LK and thrown on 4; blocked by Magneto on 14). Mega Man's Mega Uppercut
 *  (s_pl1c.c): upper_init sets the animation (21/3-5) and runs upper_rise, whose pl_char_move counts the first frame
 *  at once; its first hit box is on 12, not 13 (measured: a trade with Magneto's s.HP on 12, blocked on 12). */
const CODE_STEPS: [number, number, number[], number][] = [[2, 21, [2, 3], 2], [0x17, 21, [10], 1], [0x30, 21, [0x2A, 0x2B, 0x2C], 1], [0x1C, 21, [3, 4, 5], 1]];
/** Specials whose init sets one animation and then another in the same pass, so the second plays from the first
 *  frame: [character, animation set first, animation that plays]. Dan's Kouryuuken (s_pl23.c kouryuu_init, 0x8CE31B34):
 *  21/37 (L) or 21/39 (H), then kouryuu_cnt (tlocal +1, char +0x2A5) counts the use, wrapping at 4, and on three uses
 *  of four sets 21/3 (L) or 21/5 (H). A wake-up reversal is a first use: 21/3, with hurt boxes from its first frame
 *  (measured: Dan's True Reversal is hit on frame 1 by Magneto's meaty cr.LK, s.HK and tri-jump, by the Psy-Blade
 *  on 2, and hits on 5) */
const CODE_ANIM: [number, [number, number], [number, number]][] = [[0x23, [21, 37], [21, 3]], [0x23, [21, 39], [21, 5]]];
const played = (id: number, a: [number, number]): [number, number] => CODE_ANIM.find(([cid, [g, i]]) => cid === id && g === a[0] && i === a[1])?.[2] ?? a;
/** Specials whose code makes the fighter invincible (dm_flag 0: catch_ck and the hit check refuse him), which
 *  the frame data doesn't show: [character, move, through frame]. Wolverine's and Bone Wolverine's Tornado Claw:
 *  dm_flag 0 on frames 1–4 of a True Reversal, so neither is thrown on frame 4 (measured, all-pairs trace) */
const SAKURA_ID = 0x22;
const CAMMY_ID = 0x24;
const CODE_INV: [number, string, number][] = [[0x07, 'Tornado Claw', 4], [0x39, 'Tornado Claw', 4]];
function codeSteps(id: number, m: MoveInfo) {
  const [g, i] = m.anim[0] ?? [];
  const c = CODE_STEPS.find(([cid, cg, ns]) => cid === id && cg === g && ns.includes(i));
  if (!c) return;
  const n = c[3];
  m.startup -= n; m.total -= n; if (m.inv > 0) m.inv = Math.max(1, m.inv - n);
  m.hurtF = m.hurtF?.slice(n); m.catchF = m.catchF.slice(n); m.catchB = m.catchB.slice(n);
  m.steps = n;
}

/** a charge command ([↓] ↑ + K): its button is read held (com_tame_sw, pl_sw_new) and the charge counts through the
 *  knockdown, so the command is still whole on frame 1 and the special comes out then, as a True Reversal would
 *  (measured with Charlie's Somersault Shell: the special on frame 1, the hit on its 7th frame) */
export const isCharge = (input: string) => /^\s*\[/.test(input);
/** two buttons together and no motion (Zangief's Double Lariat): nothing to buffer. With True Reversals a
 *  press that reaches the game on frame 1 brings it out then; without, it is read as a normal (his s.HP);
 *  a press during the get-up is lost (measured) */
export const isTwoButton = (input: string) => /^\s*2[PK]\s*(\(.*\))?\s*$/.test(input);
/** the Psy-Blade's first active frame: called as the attacker lands from the knockdown, frame 2 is
 *  the earliest (measured with Magneto's slam, engine.ts PSY_AT; other attackers assumed the same) */
export const PSY_AT = 2;
/** After Magneto's air-combo slam, the frames the blade comes later than PSY_AT, by defender: he presses the call in
 *  the air on -26 and it comes out as he lands, 1 to 4 frames later, as the slam leaves each defender (measured: the
 *  frame the blade is blocked or hits in each defender's standing-guard, crouching-guard and mash cells, the same in
 *  all three and with the dash-in; Akuma's call comes out on -25, Anakaris's on -22). Not listed: on time */
export const PSY_LATE: Record<string, number> = { amingo: 1, anakaris: 3, cable: 3, captain_america: 1, charlie: 1, colossus: 1, cyclops: 1, dhalsim: 1,
  doom: 2, guile: 1, hayato: 1, iron_man: 1, m_bison: 1, magneto: 1, marrow: 3, omega_red: 1, ruby_heart: 1, sabretooth: 3, shuma_gorath: 3,
  silver_samurai: 3, storm: 1, thanos: 2, tron: 1, venom: 2, war_machine: 1, zangief: 2 };
/** Magneto's tri-jump (tjf, test_wakeup_all.py TRI_JUMP): ↓+LK 2 frames after the air dash down-forward, its box out
 *  from before frame 1. Timed for Ryu, his height above the floor in dots on frames 1 to 3 (measured, a_y ÷ 2.142857;
 *  the dash skims below the floor line); he lands on frame 4 */
// Four punch presses, each within 10 frames of the last, start a special (com_renda_ck), so the mash plays it, not the cr.LP: Silver
// Samurai's Hyakuretsutou (s_pl2f.c com_rapid_rapid), first box on 11, standing; SonSon's Fuusetsu Zan (s_pl14.c
// com_fuusetsu), first box on 6 (measured: the mash's 4th press, on frame 2, starts it, act 21). `hit`: the
// frame each of Magneto's attacks hits Silver Samurai first (measured)
/** cells whose verdict is measured because the box model gets them wrong: the cell, and why the model is off. Each is a
 *  model gap to fix (sections.tsx lists them) */
export const MODEL_GAPS: { cells: string; gap: string }[] = [
  { cells: "psylocke ryu srk shk TR", gap: "The boxes put the Shoryuken's hit on Psylocke on 4, during her meaty s.HK; it lands on 8. Not traced: her s.HK's hurt boxes aren't checked frame by frame against the Shoryuken's." },
  { cells: "storm ryu mash tjx", gap: "The model puts the cross-up j.LK on frame 1; Storm's comes down later, and the jab trades with it on 5. Her cross-up's landing time isn't modelled." },
  { cells: "dhalsim ryu mash tjx", gap: "The model puts the cross-up j.LK on frame 1; Dhalsim's comes down later, and the jab hits first on 5. His cross-up's landing time isn't modelled." },
  { cells: "magneto roll srk thr1 TR", gap: "The model has Magneto's s.HP pass over Roll as she starts her reversal (not invincible); it hits her on 6. Her start-up's hurt box isn't the crouch box the model uses (not traced)." },
  { cells: "magneto bb_hood srk slp TR", gap: "The model doesn't let a reversal without invincibility hit back once the attack passes over the crouch; B.B. Hood's hits Magneto on 10." },
  { cells: "magneto cable srk psy TR", gap: "The model has Cable's reversal meet Psylocke first; her blade hits him on 5. The assist's arrival against his reversal isn't checked frame by frame." },
  { cells: "magneto sonson srk dashpsy TR", gap: "The model has the blade hit SonSon's reversal start-up on 2; it rises (airborne on 6) and hits Magneto on 6. Its rising hurt boxes aren't modelled." },
  { cells: "magneto zangief srk meaty TR", gap: "The model's punish assumes the Double Lariat is over when it misses; it is still out and hits the punisher on 18. Its active frames against the punish's walk-in aren't modelled." },
  { cells: "magneto m_bison srk late TR", gap: "M. Bison has no reversal in the data: the reversal input brings out the Bison Warp (no hurt box from 6, back down on 40), which isn't in the move data." },
  { cells: "magneto m_bison srk thr1 TR", gap: "As above: the Bison Warp isn't in the move data." },
  { cells: "magneto spiral sg late", gap: "The model raises the guard at once; holding back walks Spiral 20 units away by frame 4, out of the late cr.LK's reach." },
  { cells: "magneto shuma_gorath pb dashpsy", gap: "The model takes ↙ + LP+HP as a crouch's cr.HP; from Shuma-Gorath's walk it is a back dash (act 11)." },
  { cells: "magneto magneto ub thr4", gap: "The model has the s.HP reach the up-back jump; the jump carries him out of its reach." },
  { cells: "magneto servbot pb bait", gap: "The model has the walking-back Magneto block Servbot's cr.HP; it hits him on 15 (not traced)." },
  { cells: "magneto silver_samurai tech bait", gap: "The model has the walking-back Magneto block Silver Samurai's s.HP; he is out of its reach, and punishes the whiff." },
  { cells: "sentinel ryu tech bait", gap: "The bait's distance assumes an even walk; Sentinel's walks in steps with still frames, so he is still in Ryu's throw reach on 5." },
  { cells: "magneto juggernaut mash late", gap: "The model has the late cr.LK reach Juggernaut's crouching jab on 6; it lands on 9 (not traced)." },
  { cells: "servbot ryu mash bait", gap: "The model has Servbot block the jabs; walking back he is out of their reach, and his punish walks into them on 21." },
  { cells: "bb_hood ryu srk bait TR", gap: "The Shoryuken's reach and the walk-back distance are within 3 dots: the boxes can't settle it. Measured: a miss." },
  { cells: "cammy ryu srk bait TR", gap: "Within 3 dots, as above. Measured: a miss." },
  { cells: "roll ryu srk bait TR", gap: "Within 3 dots, as above. Measured: a miss." },
  { cells: "sentinel ryu sg thr1", gap: "Sentinel's s.HP is the rocket arm (shl34_03.c): a head 88 dots out and 104 up, then parts 32 dots further each. The modelled boxes are right (RAM: the head's box 72 to 104 dots out, 89 to 119 up, over Ryu's head box, 74 to 94). The head enters the hit check (hit_work_set) only in its init, before it has a box; the parts only while the head's b is set, on even frames. At throw spacing only the head overlaps Ryu, so nothing connects; the parts reach the walking-back Magneto. The model doesn't know which pieces are checked." },
  { cells: "sentinel ryu xg thr1", gap: "Sentinel's s.HP is the rocket arm (shl34_03.c): a head 88 dots out and 104 up, then parts 32 dots further each. The modelled boxes are right (RAM: the head's box 72 to 104 dots out, 89 to 119 up, over Ryu's head box, 74 to 94). The head enters the hit check (hit_work_set) only in its init, before it has a box; the parts only while the head's b is set, on even frames. At throw spacing only the head overlaps Ryu, so nothing connects; the parts reach the walking-back Magneto. The model doesn't know which pieces are checked." },
  { cells: "sentinel ryu ub thr1", gap: "Sentinel's s.HP is the rocket arm (shl34_03.c): a head 88 dots out and 104 up, then parts 32 dots further each. The modelled boxes are right (RAM: the head's box 72 to 104 dots out, 89 to 119 up, over Ryu's head box, 74 to 94). The head enters the hit check (hit_work_set) only in its init, before it has a box; the parts only while the head's b is set, on even frames. At throw spacing only the head overlaps Ryu, so nothing connects; the parts reach the walking-back Magneto. The model doesn't know which pieces are checked." },
  { cells: "sentinel ryu ub thr4", gap: "Sentinel's s.HP is the rocket arm (shl34_03.c): a head 88 dots out and 104 up, then parts 32 dots further each. The modelled boxes are right (RAM: the head's box 72 to 104 dots out, 89 to 119 up, over Ryu's head box, 74 to 94). The head enters the hit check (hit_work_set) only in its init, before it has a box; the parts only while the head's b is set, on even frames. At throw spacing only the head overlaps Ryu, so nothing connects; the parts reach the walking-back Magneto. The model doesn't know which pieces are checked." },
  { cells: "sentinel ryu nj thr1", gap: "Sentinel's s.HP is the rocket arm (shl34_03.c): a head 88 dots out and 104 up, then parts 32 dots further each. The modelled boxes are right (RAM: the head's box 72 to 104 dots out, 89 to 119 up, over Ryu's head box, 74 to 94). The head enters the hit check (hit_work_set) only in its init, before it has a box; the parts only while the head's b is set, on even frames. At throw spacing only the head overlaps Ryu, so nothing connects; the parts reach the walking-back Magneto. The model doesn't know which pieces are checked." },
  { cells: "sentinel ryu nj thr4", gap: "Sentinel's s.HP is the rocket arm (shl34_03.c): a head 88 dots out and 104 up, then parts 32 dots further each. The modelled boxes are right (RAM: the head's box 72 to 104 dots out, 89 to 119 up, over Ryu's head box, 74 to 94). The head enters the hit check (hit_work_set) only in its init, before it has a box; the parts only while the head's b is set, on even frames. At throw spacing only the head overlaps Ryu, so nothing connects; the parts reach the walking-back Magneto. The model doesn't know which pieces are checked." },
  { cells: "magneto sentinel tech bait", gap: "The model has the walking-back Magneto block Sentinel's s.HP on 19; only the arm's parts, checked on even frames while the head's b is set (shl34_03.c), reach him, on 27." },
  { cells: "magneto cyclops pb slp", gap: "The model has Cyclops's cr.HP beam hit Magneto on 12; Magneto, out of his s.LP, blocks it on 13. His recovery against the beam's arrival isn't checked frame by frame." },
  { cells: "magneto war_machine pb slp", gap: "The model has War Machine's cr.HP hit Magneto on 7; he blocks it on 26. The effect's spawn timing (a timer in its code) isn't modelled right (not traced)." },
  { cells: "magneto mega_man pb thr1", gap: "The model has the s.HP pass over the crouching Mega Man; it hits him on 6 (not traced)." },
  { cells: "magneto iceman pb bait", gap: "The model has the walking-back Magneto block Iceman's cr.HP; its ice reaches and hits him on 11." },
  { cells: "bb_hood ryu xg shk", gap: "Holding toward, Ryu walks into B.B. Hood's travelling s.HK shot on 9; the model walks him in at full speed from frame 1 and meets it on 6. His walk's first frames cover less ground (not traced)." },
  { cells: "bb_hood ryu nj shk", gap: "The model follows the shot for 40 frames and has the neutral jump clear it; the shot is still out when Ryu lands, and hits him on 50." },
  { cells: "dan ryu srk bait TR", gap: "Within 3 dots, as above (2 dots inside). Measured: Dan blocks it late, on 13." },
  { cells: "ryu ryu srk bait TR", gap: "Within 3 dots, as above. Measured: a miss." },
  { cells: "magneto zangief ub late", gap: "The model has Zangief's jump off the ground before the late cr.LK on 6; it still hits him then. His pre-jump hurt boxes aren't traced." },
  { cells: "Mash LP (Silver Samurai, SonSon)", gap: "Four punch presses, each within 10 frames of the last, start Hyakuretsutou and Fuusetsu Zan (com_renda_ck). The model keys them by character (MASH_SP); the command tables aren't read." },
  { cells: "Chun-Li's →+HP and ↙+cr.HK (vs Ryu)", gap: "The →+HP's hit box is in an effect (shl1b_00), not her frames, and the ↙+cr.HK hop's arrival isn't modelled: the frames come from measurements." },
  { cells: "Shuma-Gorath's s.HK (vs a crouching Ryu)", gap: "The model takes the move's hit boxes together; the first passes over the crouch and the second hits on 5." },
  { cells: "Omega Red vs Magneto (pb thr1, srk tjx)", gap: "The s.HP's hit on his cr.HP start-up and the cross-up landing before his turn are measured, not modelled." },
  { cells: "s.HK vs a jump from frame 1 (Hayato, Silver Samurai vs Ryu)", gap: "The jump-start reach takes all the move's boxes together and ignores the get-up's last hurt box on frame 1." },
  { cells: "Escapes that gain nothing (Jin, Venom, Spiral vs Ryu)", gap: "The landing's distance and the attacker's guard aren't modelled (ESC_NONE)." },
  { cells: "Walking-back bait blocks (Mega Man, Hayato vs Magneto)", gap: "The bait's distance doesn't stop when Magneto guards on frame 2, and Mega Man's uppercut steps forward (BAIT_BLOCK)." },
  { cells: "Blackheart vs Ryu (fiends, tri-jump cross-up)", gap: "His s.HP fiends and the cross-up's misses are measured (BH_FIENDS, bhRyu)." },
];
const GAP_OF = new Map(MODEL_GAPS.map(g => [g.cells, g.gap]));
/** reversals Magneto's walking-back bait blocks though the boxes put him out of reach: the frame he blocks (measured) */
const BAIT_BLOCK: Record<string, number> = { mega_man: 12, hayato: 13 };
/** the specials a punch mash starts: the command tables com_renda_ck reads (4 presses, 10 frames
 *  apart): s_pl2f.c com_rapid_rapid and s_pl14.c com_fuusetsu; Chun-Li's (s_pl1b.c com_hyakuretsu)
 *  takes kicks. Where each has its first box and the frames it hits on are measured */
export const MASH_SP: Record<string, { name: string; box: number; hit?: Record<string, number> }> = {
  silver_samurai: { name: 'Hyakuretsutou', box: 11, hit: { late: 6, slp: 2, thr1: 6 } },
  sonson: { name: 'Fuusetsu Zan', box: 6 },
};
// Blackheart's s.HP fiends hitting Ryu after the throw setup's s.HP whiffs: frame by Ryu's option and the setup
// (measured; shl35_04 hp fiends)
export const BH_FIENDS: Record<string, number> = { 'nj thr1': 38, 'nj thr4': 39, 'srk thr1': 46, 'xg thr1': 31 };
// Ryu's Shoryuken (L) against the dash-and-assist cross-up: the frame it hits the attacker behind (measured vs Ryu)
export const DASHPSY_REV_HIT: Record<string, number> = { blackheart: 9 };
export const TJF_UP = [-2.1, -10.3, -18.8], TJF_LAND = 4;
/** frames Magneto's tri-jumps come sooner for a defender (test_wakeup_all.py TRI_K, measured: the smallest shift
 *  whose box meets the crouching guard on frame 1): Servbot's crouch (42 dots) is first met on frame 2 when timed for Ryu */
export const TRI_K_F: Record<string, number> = { servbot: 1 };
export const tjfK = (D: Profile) => TRI_K_F[D.slug] ?? 0;
/** the bottom of a tri-jump box lo dots above Magneto's feet on frame f, the jump k frames sooner; null: he has landed */
export const tjfBot = (lo: number, f: number, k: number) => { const u = TJF_UP[f - 1 + k]; return u == null ? null : lo + u; };
/** the push block's press, LP+HP, with nothing blocked: in a crouch the game checks normals before
 *  the dash (act_crouching), so it is the cr.HP. Measured on Ryu: the press on frame 1 is lost in
 *  the get-up, the next (frame 3) starts it */
export const PB_PRESS = 3;

/** numbers of a pair that several cells use */
export function pairOf(A: Profile, D: Profile, psy: MoveInfo | null) {
  const thrA = A.reach ? A.reach.f + maxF(D.catchBox) : null, thrD = D.reach ? D.reach.f + maxF(A.catchBox) : null;
  /** dots apart when the bodies touch: the throw setups walk in until the push boxes stop them (measured:
   *  Silver Samurai on Ryu 56, Magneto on Anakaris 62, the fronts of the two push boxes added) */
  const touch = A.push && D.push ? A.push.f + D.push.f : null;
  /** where the throw setups stand: touching, if that is inside the attacker's throw reach */
  const thrAt = thrA != null && touch != null ? (touch <= thrA ? touch : null) : thrA;
  /** what the throw input gives out of throw reach (cells' shp): his →+HP normal, or the s.HK for an HK thrower */
  const thrM = A.throwBtn === 'HK' ? A.stepHK ?? A.sHK : A.stepHP ?? A.sHP;
  /** the spacing a meaty is done from: just outside the attacker's throw reach when the move
   *  reaches the standing defender from there, else as far as it does reach */
  const gapOf = (m: MoveInfo | null) => {
    if (!m) return null;
    const r = reachOf(m.hit, D.stand), want = thrA != null ? thrA + 1 : r;
    return r >= want ? want : r;
  };
  // both edges: a box that starts beyond the defender misses him (measured: Silver Samurai's s.LP, its last
  // active box 92 to 152 dots out, passes Ryu 69 dots off)
  const at = (m: MoveInfo | null, hurt: Box[], gap: number | null) => !!m && gap != null && meets(m.hit, hurt, gap);
  const gLow = gapOf(A.low), gShk = gapOf(A.sHK), gSlp = gapOf(A.sLP), gOvh = gapOf(A.ovh), gCrhp = gapOf(A.crHP);
  // the instant overhead's first active hit boxes, raised to the height the jump has reached
  const iohHit = A.ioh ? A.ioh.hit0.map(b => ({ ...b, lo: b.lo + A.ioh!.h, hi: b.hi + A.ioh!.h })) : [];
  const iohR = reachOf(iohHit, D.stand), gIoh = A.ioh && iohR > -Infinity ? (thrA != null && iohR >= thrA + 1 ? thrA + 1 : iohR) : null;
  const iohAt = (hurt: Box[]) => !!A.ioh && gIoh != null && reachOf(iohHit, hurt) >= gIoh;
  return {
    thrA: thrAt, thrReach: thrA, touch, thrD, gLow, gShk, gSlp, gOvh, gIoh, gCrhp,
    /** how low the instant overhead's hit box comes, and the top of the crouching guard */
    iohLow: A.ioh ? Math.min(...iohHit.map(b => b.lo)) : null, cTop: D.cGuard.length ? Math.max(...D.cGuard.map(b => b.hi)) : null,
    ioh: { s: iohAt(D.sGuard), c: iohAt(D.cGuard), j: iohAt(D.jump), cr: iohAt(D.crouch) },
    ovh: { s: at(A.ovh, D.sGuard, gOvh), c: at(A.ovh, D.cGuard, gOvh), j: at(A.ovh, D.jump, gOvh), cr: at(A.ovh, D.crouch, gOvh), ci: at(A.ovh, D.crouchIn, gOvh) },
    low: { s: at(A.low, D.sGuard, gLow), c: at(A.low, D.cGuard, gLow), j: at(A.low, D.jump, gLow), cr: at(A.low, D.crouch, gLow) },
    shk: { s: at(A.sHK, D.sGuard, gShk), c: at(A.sHK, D.cGuard, gShk), j: at(A.sHK, D.jump, gShk), cr: at(A.sHK, D.crouch, gShk), ci: at(A.sHK, D.crouchIn, gShk) },
    crhp: { s: at(A.crHP, D.sGuard, gCrhp), c: at(A.crHP, D.cGuard, gCrhp), j: at(A.crHP, D.jump, gCrhp), cr: at(A.crHP, D.crouch, gCrhp), ci: at(A.crHP, D.crouchIn, gCrhp) },
    slp: { s: at(A.sLP, D.sGuard, gSlp), c: at(A.sLP, D.cGuard, gSlp), j: at(A.sLP, D.jump, gSlp), cr: at(A.sLP, D.crouch, gSlp), ci: at(A.sLP, D.crouchIn, gSlp) },
    shp: { s: at(thrM, D.sGuard, thrAt), c: at(thrM, D.cGuard, thrAt), j: at(thrM, D.jump, thrAt), cr: at(thrM, D.crouch, thrAt) },
    psy: { c: !!psy && vOverlap(psy.hit, D.cGuard), cr: !!psy && vOverlap(psy.hit, D.crouch), j: !!psy && vOverlap(psy.hit, D.jump) },
  };
}
export type Pair = ReturnType<typeof pairOf>;

/** walk_spd_tbl (chrmove.c): per character, forward and back walking speed, 256ths of a dot a frame (pl_walk_spd_set) */
/** forward walking speed, game units a frame (walk_spd_tbl) */
/** walking back, in the same units (the spacing check's): walk_spd_tbl's second entry */
export const walkBackSpeed = (id: number) => Math.abs(WALK_SPD[id]?.[1] ?? 0) * (5 / 3) / 256;
export const walkSpeed = (id: number) => Math.abs(WALK_SPD[id]?.[0] ?? 0) * (5 / 3) / 256;

/** when a raw tag can't be hit. held: his armour took a hit as it started, whose hit stop holds the tag's own animation back */
export const tagSafe = (dn: string, held: boolean) => held
  ? `The hit stop holds the tag back: until it ends the move's later hits can still land. After it ${dn} can't be hit or thrown (measured).`
  : `From the tag's first frame ${dn} can't be hit or thrown (measured).`;
/** a raw tag against a setup, from what the setup does to a defender standing on frame 1 (x: his → row).
 *  pl_change_ck refuses it in the get-up, so without True Reversals it starts on 2, too late for anything that
 *  touches him on 1. From the first frame of the tag's own animation (24/0) he can't be hit or thrown; a hit his armour
 *  takes holds that back for its hit stop, and a move's later hits can land in it. The partner's kick arrives about 30
 *  frames on: it hits an attacker still recovering, else he blocks it and is free long before the partner
 *  (measured: Ryu to Captain Commando against Magneto, test_wakeup_tag.py; every defender against Magneto,
 *  test_pair_tag.py, whose verdicts ownsets.ts puts over these) */
export function tagCellOf(x: Cell, a: string, tr: boolean, A: Profile, D: Profile, psy: boolean): Cell {
  const at = (x.ev as { at?: number }).at, dn = D.name, an = A.name, pn = nameOf(tagPartnerOf(D.id));
  const rule = `LP+LK can't be entered in the get-up: ${tr ? 'with True Reversals a press on exactly frame 1 starts the tag there' : 'the earliest press that counts is frame 2'} (pl_change_ck, measured).`;
  const base = { a, d: 'tag', tr, uses: [...x.uses], basis: 'inferred' as Basis };
  // armour takes a hit on frame 1 and the tag still starts on 2, held by the hit stop: the kick is about 16 frames later (measured: Hulk, Juggernaut)
  const thrown = x.ev.k === 'thrR', held = !tr && at === 1 && !thrown && !!ARMOUR[D.id] ? 16 : 0, safe = tagSafe(dn, held > 0);
  if (!tr && !held && (x.ev.k === 'hitR' || x.ev.k === 'blk' || x.ev.k === 'thrR') && at === 1)
    return { ...base, side: 'M', short: x.ev.k === 'thrR' ? 'grabbed' : 'hit', title: `${x.ev.k === 'thrR' ? 'Grabbed' : 'Hit'} on frame 1, before the tag can start`, why: [rule], ev: x.ev.k === 'thrR' ? x.ev : { k: 'hitR', at: 1, how: 'hi', by: x.ev.by } };
  if (psy) return { ...base, side: 'R', short: 'hits Psylocke', title: `${pn}'s kick hits Psylocke`, why: [rule, safe], ev: { k: 'hitPsy', at: tr ? 22 : 23, then: 0 } };
  if ((['crhp', 'shk', 'ovh', 'proj', 'ioh', 'ioh2', 'thr4', 'thr1'].includes(a) || thrown) && !(held && a === 'crhp'))
    return { ...base, side: 'R', short: 'tag hits', title: `${pn}'s kick hits ${an}, still recovering`, why: [rule, safe], ev: { k: 'hitM', at: ['thr4', 'thr1'].includes(a) ? 26 : 31 + held, by: 'tag' } };
  return { ...base, side: 'M', short: 'punished', title: `${an} blocks ${pn}'s kick and punishes him`, why: [rule, safe, `${pn} lands on about ${49 + held} and is free on ${89 + held}; ${an} is free about 30 frames sooner (measured with Magneto).`], ev: { k: 'punish', at: 61 + held, blocked: 31 + held, from: 59 + held } };
}
export function judgeAll(a: string, d: string, tr: boolean, A: Profile, D: Profile, psy: MoveInfo | null, P0: Pair): Cell {
  const an = A.name, dn = D.name, uses: string[] = [];
  /* a ground overhead and Magneto's cr.HP are judged as the meaty s.HK is, with their own move and reach; an instant
     overhead as the tri-jump's air attack in front, with its own move (and, against a crouching
     guard, whether it comes down low enough). `a` stays the cell's own id. */
  const isIOH = a === 'ioh', A0 = A;
  if (a === 'ovh') { A = { ...A0, sHK: A0.ovh }; }
  if (a === 'crhp') { A = { ...A0, sHK: A0.crHP }; }
  if (isIOH) { A = { ...A0, jLK: A0.ioh?.m ?? null }; }
  // the cross-up is the game test's: super jump forward, air dash down-forward, j.HK (it reaches a
  // little behind the attacker); j.LK for a character without one, and for Storm (crossMove)
  if (a === 'tjx') { A = { ...A0, jLK: crossMove(A0) }; }
  // Magneto's tri-jump in front is ↓+LK (its own move, 23 dots lower than the j.LK)
  if (a === 'tjf' && A0.id === 44 && A0.jDLK) { A = { ...A0, jLK: A0.jDLK }; }
  const P1 = a === 'ovh' ? { ...P0, shk: P0.ovh, gShk: P0.gOvh } : a === 'crhp' ? { ...P0, shk: P0.crhp, gShk: P0.gCrhp } : P0;
  const aa = a === 'ovh' || a === 'crhp' ? 'shk' : isIOH ? 'tjf' : a;
  // a shot (fxMove) out on frame 1 meets the defender only once it has travelled: at the setup's spacing its
  // boxes first reach him standing shkK frames on (B.B. Hood's s.HK, from her feet). The s.HK cells take the
  // move from then on, arriving on shkAt; holding toward, he walks into it sooner (shkToward)
  const shkK = a === 'shk' && A.sHK?.fx && P1.gShk != null ? Math.max(0, reachK(A.sHK, D.stand, P1.gShk)) : 0;
  const shkM = shkK ? fromK(A.sHK!, shkK) : A.sHK, shkAt = 1 + shkK;
  const shkToward = shkK && P1.gShk != null ? 1 + Math.max(0, reachK(A.sHK!, D.stand, P1.gShk, walkSpeed(D.id) * 3 / 5)) : shkAt;
  const P = shkK && shkM && P1.gShk != null ? { ...P1, shk: { s: meets(shkM.hit, D.sGuard, P1.gShk), c: meets(shkM.hit, D.cGuard, P1.gShk), j: meets(shkM.hit, D.jump, P1.gShk), cr: meets(shkM.hit, D.crouch, P1.gShk), ci: meets(shkM.hit, D.crouchIn, P1.gShk) } } : P1;
  /** the blade's first active frame in this cell: later after Magneto's slam for some defenders (PSY_LATE) */
  /** a broken frame-4 throw: knocked apart TECH_AFTER frames after the grab, or the thrower's own measured frames */
  const techEv = (): Ev => ({ k: 'tech', at: THR + (TECH_AFTER_BY[A0.slug] ?? TECH_AFTER), grab: THR, ...(THROW_HIT_BY[A0.slug] ? { hit: THROW_HIT_BY[A0.slug] } : {}) });
  const psyAt = PSY_AT + (A0.id === 44 && (aa === 'psy' || aa === 'dashpsy') ? PSY_LATE[D.slug] ?? 0 : 0);
  let basis: Basis = 'rule';
  const data = (...u: string[]) => { if (basis === 'rule') basis = 'data'; uses.push(...u); };
  const guess = (...u: string[]) => { basis = 'inferred'; uses.push(...u); };
  const V = (side: Side, short: string, title: string, why: string[], ev: Ev): Cell => ({ a, d, tr, side, short, title, why, ev, basis, uses });
  const hit = (at: number, how: 'hi' | 'lo' | 'cr' | 'air', by: 'att' | 'psy' = 'att'): Ev => ({ k: 'hitR', at, how, by });
  const blk = (at: number, crouch: boolean, by: 'att' | 'psy' = 'att', from = at, pb?: boolean): Ev => ({ k: 'blk', at, from, crouch, by, ...(pb ? { pb } : {}) });
  const none: Ev = { k: 'none' }, esc: Ev = { k: 'esc' };
  // shp: what the attacker's throw input gives out of throw reach: his →+HP normal (a command normal
  // where he has one: Ryu's and Akuma's stepping punches, active on 23 and 27; else the s.HP), or for an
  // HK thrower (Cable) his →+HK
  const L = A.low, shk = shkM, slp = A.sLP, shp = A.throwBtn === 'HK' ? A.stepHK ?? A.sHK : A.stepHP ?? A.sHP, jlk = A.jLK, jab = D.crLP, step = D.stepHP, rev = D.rev?.m ?? null;
  if (shkK) data(`${A.sHK!.name} is a shot: out on frame 1, it reaches ${D.name} at ${P1.gShk} dots on ${shkAt} (${shkToward} walking toward it)`);
  /* The cross-up's reach. Past the defender the attacker still faces the old way, so the air
     normal's box runs away from him; it touches only if the turned defender's front edge (F dots)
     reaches its back edge (b dots ahead of the attacker) from more than the 14-dot dead zone behind:
     14 < F - b. Magneto's j.HK (b 3) vs Ryu's crouch (F 32): up to 29 dots, and it hit on frame 3 at
     28.8; Storm's j.HK (b 25): 7, and it never touched. */
  const crossReach = (stand: boolean) => {
    const m = jlk; if (!m || !m.hit.length) return null;
    const F = Math.max(...(stand ? D.stand : D.crouch).map(h => h.f)), b = Math.min(...m.hit.map(h => h.b));
    return { F, b, max: F - b, ok: F - b > 14 };
  };
  /** a crouching defender is thrown only where the throw-reach box meets his crouch's catch boxes from the walk-in
   *  spacing; else →+HP is the attacker's s.HP (measured: Silver Samurai's crouch catch box, 14 dots in front, isn't
   *  reached by Magneto's throw from 62: his s.HP hits on 9, or the crouching guard blocks it) */
  const crMiss = (guard: boolean): Cell | null => {
    const r = A.reach, cc = D.crouchCatch ?? [];
    if (!r || P.thrA == null || !cc.length || !shp) return null;
    const ok = cc.some(c => r.lo < c.hi && c.lo < r.hi && r.f + c.f >= P.thrA!);
    data(`the throw-reach box meets ${dn}'s crouching catch boxes from ${P.thrA}: ${ok}`);
    if (ok) return null;
    const at = THR + shp.startup - 1, why = [W.thrProt, `${dn}'s crouching catch box reaches ${Math.max(...cc.map(c => c.f))} dots in front: ${an}'s throw reach (${r.f}) doesn't meet it from ${P.thrA}, so →+HP is his ${shp.name} (pl_nml_atck_ck), active on ${at}.`];
    if (guard) return P.shp.c ? V('N', 'block', `Not thrown; blocks the ${shp.name} crouching`, why, blk(at, true, 'att', THR)) : V('N', 'whiffs', `Not thrown; the ${shp.name} misses`, why, none);
    return P.shp.cr ? V('M', 'hit', `Not thrown; the ${shp.name} hits`, why, hit(at, 'cr')) : V('N', 'whiffs', `Not thrown; the ${shp.name} misses`, why, none);
  };
  const missing = (what: string) => { guess(`${what}: not in the data`); return V('N', '?', `${what} not found`, [`${what} is missing from the data: not worked out.`], none); };
  /** how far D's throw reaches A when A is k frames into move m (its catch boxes then) */
  const thrDvs = (m: MoveInfo, k: number) => D.reach ? D.reach.f + (m.catchF[Math.min(k, m.catchF.length - 1)] ?? -Infinity) : null;
  /** the nearest the points can be for D's throw box to still meet A's catch boxes on frame k of m (box_ck
   *  checks both edges: closer than this, a catch box moved forward off the body is past the thrower) */
  const thrNear = (m: MoveInfo, k: number) => D.reach ? D.reach.b + (m.catchB?.[Math.min(k, m.catchB.length - 1)] ?? -Infinity) : null;
  /** the tech's →+HP is a throw only for a fighter whose ground throw is on HP */
  const techThrow = D.throwBtn === 'HP';
  /** a comparison of distances within 2 units: too close to call from box data alone */
  const edge = (x: number, y: number, what: string) => { if (Math.abs(x - y) <= 2) guess(`${what}: ${x} against ${y}, within 2 units`); };
  const lowAt = 1, tjeAt = L ? LAND + L.startup - 1 : 0, lateAt = L ? 5 + L.startup - 1 : 0, hp1At = shp?.startup ?? 0;
  /** D's jump in direction dir, started on frame `from` with the two `gap0` dots apart (front to front, as
   *  reachOf counts): on frame f its hurt boxes for that frame's picture, raised to the jump's height, and
   *  the gap then. The jump carries him jumpX a frame; a forward jump stops where his air push box meets A's
   *  standing one while they overlap in height (pl_push: the airborne one is pushed out; measured: Akuma's
   *  forward jump holds 46 dots from Magneto on frames 6 to 9, then goes on above his push box). D moves
   *  first, so on frame f he has had f - (from - 1) - preJump + 1 frames in the air; `lag` 1 when A moves first. */
  const jumpAt = (dir: JumpDir, from: number, gap0: number, lag = 0) => (f: number) => {
    const t = f - from + 1, n = t - D.preJump + 1 - lag, pics = D.jumpF?.[dir] ?? [];
    let pic = D.jump; for (const [s0, h] of pics) if (s0 <= t) pic = h;
    const airT = A.push && D.pushAir ? A.push.f + D.pushAir.f : null, aLo = A.push ? -A.push.hi : 0, aHi = A.push ? -A.push.lo : 0;
    let gap = gap0;
    for (let k = 1; k <= n; k++) {
      gap -= jumpX(D.id, dir);
      const up = jumpHeight(D.id, k, dir) ?? 0;
      // pushed out on the side he is on, at most 16 dots a frame (push_one)
      if (dir === 'fj' && airT != null && Math.abs(gap) < airT && D.pushAir!.lo + up <= aHi && aLo <= D.pushAir!.hi + up) gap = gap >= 0 ? Math.min(airT, gap + 16) : Math.max(-airT, gap - 16);
    }
    const up = n > 0 ? jumpHeight(D.id, n, dir) ?? 0 : 0;
    return { up, gap, hurt: pic.map(b => ({ ...b, lo: b.lo + up, hi: b.hi + up })) };
  };
  /** the s.HP pressed on `press` against a jump started on frame 1: the first active frame whose boxes
   *  reach the rising jump, its hurt boxes lifted by the jump's height then (jump_spd_tbl), at throw
   *  range; null if none does; undefined without per-frame boxes. The defender moves first (the setup
   *  pins the order), so on frame f he has had f - preJump + 1 frames in the air when they're checked. */
  const shpVsJump = (press: number, from = 1, dir: JumpDir = 'nj'): number | null | undefined => {
    if (!shp?.hitK || P.thrA == null) return undefined;
    const J = jumpAt(dir, from, P.thrA);
    for (let k = 0; k < shp.hitK.length; k++) {
      const f = press + shp.startup - 1 + k, j = J(f);
      if (meets(shp.hitK[k].map(i => shp.hit[i]), j.hurt, j.gap)) return f;
    }
    return null;
  };
  const W = {
    prox: `${dn} only guards once an attack of ${an}'s side is out (proximity guard, pl_guard_req_ck): holding back with nothing out is a walk.`,
    low: 'A low (guard type 4) is only blocked crouching (guard_ck).', ovh: 'An overhead (guard type 2) is only blocked standing (guard_ck).',
    mid: 'A mid is blocked standing or crouching.',
    thrProt: `${dn} can't be thrown during the get-up or before nml_catch_ng_timer reaches 0, on frame 4 of his own move. Which side moves first swaps every frame (pl_list_set, game_timer0 & 1): a throw on frame 4 grabs only when ${dn}'s side moves first, and the setup arranges that (measured).`,
    thrFirst: 'Throws are settled before the frame\'s hit check (play_move), so a throw beats an attack that becomes active that frame.',
    thrToHP: `No throw comes out before frame 4 (nor on frame 4 when ${an}'s side moves first): the →+HP is ${an}'s ${shp?.name ?? 's.HP'} (pl_nml_atck_ck).`,
    jumpF1: `Up held as the get-up ends starts the jump on frame 1; its ${D.preJump} pre-jump frames are on the ground but have the jump's hurt boxes.`,
    guardFirst: 'pl_stand_ret checks guard before jump: with an attack out, ↖ is a standing guard.',
    ubGuard: `${dn}'s standing guard lasts only its first picture with ↖ held: then, with nothing blocked, act_guard_hold starts the jump (pl_jump_ck) as an air guard.`,
    two: `${dn}'s reversal is two buttons together (${D.rev?.input ?? ''}), no motion. With True Reversals a press on frame 1 brings it out then, but frame 1 is still the get-up's last, so it runs a frame late; a press during the get-up is lost (measured with Zangief).`,
    chg: `${dn}'s reversal is a charge (${D.rev?.input ?? ''}). The charge counts through the knockdown (pl_wait_com_ck runs com_tame_hold every frame) and its last step reads the button as held (com_tame_sw, pl_sw_new), so the command is still whole on frame 1, the first frame a special is allowed (sp_ok_ck refuses N_GET_UP): it comes out then, True Reversals or not (measured with Charlie).`,
    van: `In the original game a special pressed during the get-up is refused (sp_ok_ck, N_GET_UP) and the earliest one starts on frame 2: ${dn} stands up holding the motion's last direction, not guarding.`,
    tr: 'True Reversals keeps the press from the get-up\'s last 10 frames and starts the special on frame 1.',
    asst: 'An assist\'s attack counts for proximity guard like the point\'s own.',
    cross: `${an} lands behind ${dn}: back is the other way.`,
    reread: `${dn} turns to face ${an} as the get-up ends, and the stick is read from the new facing (pl_guard_req_ck takes back from the opposing point): a held ↗ becomes up-back and a held ↘ becomes ↙ (measured with Ryu).`,
    rollNone: `${dn} can roll after a sweep: ← ↙ ↓ + a button during the knockdown rolls him forward (42 frames) as he lands, with no lying state (the sweep's reaction sets ukemi_flag, as a throw does; measured after Ken's and Magneto's sweeps on Ryu). The attacker is still recovering from his sweep, so no setup is ready for it.`,
  };
  /** guard against a ground attack m whose reach at this spacing is given per posture */
  const guarded = (m: MoveInfo, stand: boolean) => m.guard === 'low' ? !stand : m.guard === 'overhead' ? stand : m.guard !== 'unblockable';
  /** a blocked attack gains the defender something only if his punish lands: the guard's pushback isn't modelled,
   *  and in the game it leaves a minus meaty out of reach (Magneto's s.HK blocked: about 255 units apart when Ryu is
   *  free, 10 frames first, and nothing of his reaches: measured). So the cell is even, and inferred */
  const blockSide = (m: MoveInfo): Side => { if (blockAdv(m, A.id) <= -3) guess(`a punish reaches ${an} after the ${m.name}'s pushback (not modelled; measured with Magneto's s.HK: out of reach)`); return 'N'; };
  /** a punish needs a move that starts inside the lead, on a defender who isn't free yet (measured: Ryu's blocked
   *  stepping punch leaves Magneto 6 frames first, and only his s.LP, 3 frames, lands; the s.HK, 7, is too slow) */
  const quick = [A.sLP, A.crLP, A.low].filter((m): m is MoveInfo => !!m && m.startup > 0).sort((x, y) => x.startup - y.startup)[0] ?? null;
  /* Dots between the points on frame 5 of the bait: measured 135.8 units with Magneto backing off
     Ryu, then each side's walk (walk_spd_tbl): the attacker backs off for about 10 frames, the
     defender walks in for about 4. Matches every pair measured: Zangief and Juggernaut
     thrown by Ryu, Magneto by Zangief; Venom (81 against 86.5), Spider-Man, Ken not, nor Magneto by Hulk. */
  const walk = (id: number, back: boolean) => Math.abs(WALK_SPD[id]?.[back ? 1 : 0] ?? 0) * (5 / 3) / 256;
  /** dots the tech defender walks in (→ held) on frames 1-4, before his throw on 5 */
  const techWalk = walk(D.id, false) * 4 * 0.6;
  const REC_RYU = 56;                 // dots Ryu's stepping punch recovery reaches forward (from Magneto's s.LP hitting it at 158)
  const APART = 153;                  // dots apart after the tech's stepping punch is blocked twice (Magneto vs Ryu, measured)
  const BAIT_AT5 = Math.round((135.8 + (walk(A.id, true) - walk(44, true)) * 10 - (walk(D.id, false) - walk(0, false)) * 4) * 0.6 * 10) / 10;   // units to dots: 3/5
  const punishes = (adv: number) => {
    if (adv > -3) return false;
    data(`${an}'s fastest normal: ${quick ? `${quick.name}, ${quick.startup} frames` : 'none'}, against a lead of ${-adv}`);
    guess(`the ${quick?.name ?? 'punish'} reaches ${dn} after the pushback`);
    return !!quick && quick.startup < -adv;
  };
  const blockTitle = (m: MoveInfo) => { const a = blockAdv(m, A.id); return `${an} ${fmt(a)}${a <= -3 ? ', out of reach' : ''}`; };

  // ---- holding a direction ----
  const hold = (stand: boolean, toward: boolean): Cell => {
    const groundMeaty = (m: MoveInfo | null, nm: string, reach: { s: boolean; c: boolean }, at: number, from = at) => {
      if (!m) return missing(nm);
      if (toward) { data(`${m.name} reaches the standing ${dn}: ${reach.s}`); return V('M', 'hit', `Holding toward ${an} is no guard`, [W.prox], hit(m === shk && shkK ? shkToward : at, m.guard === 'low' ? 'lo' : 'hi')); }
      const r = stand ? reach.s : reach.c;
      data(`${m.name} (${m.guard}) reaches ${dn}'s ${stand ? 'standing' : 'crouching'} guard: ${r}`);
      if (!r) return V('N', 'whiffs', `The ${m.name} misses the ${stand ? 'standing' : 'crouching'} guard`, [`Its hit box doesn't reach ${dn}'s ${stand ? 'standing' : 'crouching'} guard boxes at this spacing.`], none);
      if (guarded(m, stand)) { data(`${m.name} on block ${fmt(blockAdv(m, A.id))}`); return V(blockSide(m), 'block', `Blocked ${stand ? 'standing' : 'crouching'}: ${blockTitle(m)}`, [m.guard === 'low' ? W.low : m.guard === 'overhead' ? W.ovh : W.mid], blk(at, !stand, 'att', from)); }
      return V('M', 'hit', `The ${m.guard} hits a ${stand ? 'standing' : 'crouching'} guard`, [m.guard === 'low' ? W.low : W.ovh], hit(at, stand ? 'lo' : 'cr'));
    };
    switch (aa) {
      case 'meaty': return groundMeaty(L, 'low', P.low, lowAt);
      case 'shk': return groundMeaty(shk, 's.HK', P.shk, shkAt);
      case 'slp': return groundMeaty(slp, 's.LP', P.slp, 1);
      case 'late': return groundMeaty(L, 'low', P.low, lateAt, 5);
      case 'tje': guess('where the empty jump lands'); return groundMeaty(L, 'low', { s: true, c: true }, tjeAt, LAND);
      case 'tjf': case 'tjx': {
        if (!jlk) return missing('j.LK');
        const g = jlk.guard ?? 'overhead', back = aa === 'tjx';
        data(`${jlk.name} guard: ${g}`);
        if (isIOH && A0.ioh) {
          // pressed on the first frame in the air: how high the hit box is when it comes out
          const r = toward || stand ? P.ioh.s : P.ioh.c, rise = (jumpHeight(A0.id, A0.ioh.at) ?? 0) - (jumpHeight(A0.id, A0.ioh.at - 1) ?? 0);
          data(`${jlk.name} active ${A0.ioh.at} frames into ${an}'s jump (jump_spd_tbl), hit box from ${Math.round(P.iohLow ?? 0)} dots up; ${dn}'s crouching guard tops out at ${P.cTop}`);
          guess(`the press is taken on the first frame in the air: a frame either way moves the hit box ${Math.round(rise)} dots`);
          if (!r) return V('N', 'whiffs', `The ${jlk.name} passes over the ${stand ? 'standing' : 'crouching'} guard`, [`At ${P.gIoh} units its hit box doesn't reach ${dn}'s guard boxes from that height.`], none);
        }
        const guards = back ? toward : !toward;
        if (back) {
          const x = crossReach(stand);
          if (x) {
            data(`${jlk.name}'s box starts ${x.b} dots ahead of ${an}; ${dn}'s ${stand ? 'standing' : 'crouching'} front edge is ${x.F} dots out: it touches from up to ${x.max} dots behind, and the cross-up needs more than 14`);
            if (!x.ok) return V('N', 'whiffs', `The ${jlk.name} can't reach behind ${an}`, [W.cross, `Past ${dn}, ${an}'s ${jlk.name} box starts ${x.b} dots ahead and runs away from him; his front edge reaches it only from ${x.max} dots behind, inside the 14-dot dead zone, so nothing touches (measured with Storm's j.HK vs Ryu).`], none);
          }
        }
        if (!guards) return V('M', 'hit', back ? 'The cross-up turns the guard around' : `Holding toward ${an} is no guard`, [back ? W.cross : W.prox], hit(1, stand ? 'hi' : 'cr'));
        return g === 'overhead' && !stand ? V('M', 'hit', 'The overhead hits a crouching guard', [W.ovh], hit(1, 'cr'))
          : V('N', 'block', `Blocked ${stand ? 'standing' : 'crouching'}; ${an} lands with the turn`, [g === 'overhead' ? W.ovh : W.mid], blk(1, !stand));
      }
      case 'thr4': if (!A.reach) return missing('the throw-reach box'); if (!stand) { const cm = crMiss(true); if (cm) return cm; } return V('M', 'thrown', `Thrown on frame ${THR}`, [W.thrProt, `With nothing out ${dn} isn't guarding, and can be thrown (catch_ck refuses only N_GUARD).`], { k: 'thrR', at: THR });
      case 'thr1': {
        if (!shp) return missing('s.HP');
        if (toward) { data(`${shp.name} active on ${hp1At}`); return V('M', 'hit', `No throw yet: ${shp.name} hits`, [W.thrProt, W.thrToHP, W.prox], hit(hp1At, stand ? 'hi' : 'cr')); }
        const r = stand ? P.shp.s : P.shp.c; data(`${shp.name} reaches the ${stand ? 'standing' : 'crouching'} guard at throw range: ${r}`);
        if (!r) return V('N', 'whiffs', `No throw yet; ${shp.name} misses`, [W.thrProt, W.thrToHP], none);
        return guarded(shp, stand) ? V('N', 'block', `No throw yet: ${shp.name} is blocked`, [W.thrProt, W.thrToHP], blk(hp1At, !stand, 'att', 2))
          : V('M', 'hit', `No throw yet: ${shp.name} hits`, [W.thrProt, W.thrToHP], hit(hp1At, stand ? 'hi' : 'cr'));
      }
      case 'bait': return V('N', '—', 'Nothing happens', ['Neither side does anything the other can punish.'], none);
      case 'psy': case 'dashpsy': {
        if (A.id === PSYLOCKE) { guess('Psylocke can\'t be her own assist'); return V('N', 'n/a', 'Psylocke can\'t call herself', [], none); }
        const guards = aa === 'dashpsy' ? toward : !toward;
        if (aa === 'dashpsy') guess('the dash and jump over put the attacker behind on frame 1 (drawn, not measured)');
        if (!guards) return V('M', 'hit', aa === 'dashpsy' ? 'The cross-up turns the guard around: the blade hits' : 'Holding toward the assist is no guard', [W.asst], hit(psyAt, stand ? 'hi' : 'cr', 'psy'));
        if (!stand) { data(`the Psy-Blade reaches the height of ${dn}'s crouching guard: ${P.psy.c}`); if (!P.psy.c) return V('N', 'whiffs', 'The blade passes over the crouch', [], none); }
        return V('N', 'block', aa === 'dashpsy' ? 'Holding toward the blade guards it' : 'Blocks the assist', [W.asst, W.mid], blk(psyAt, !stand, 'psy'));
      }
    }
    return V('N', '?', '?', [], none);
  };

  if (isIOH && !['sg', 'cg', 'xg'].includes(d)) guess('the instant overhead is judged as a jump-in active on frame 1, though the attacker is rising, not falling');
  if (a === 'ovh' && A0.ovh) data(`${A0.ovh.name}: guarded ${A0.ovh.guard}, active on ${A0.ovh.startup}`);
  /* a ground overhead frame by frame from frame 1, its first active frame: the boxes out on each frame, moved by
     the measured arc of one that leaves the floor (OVH_ARC), and the first frame they meet the defender's */
  const arc = a === 'ovh' ? OVH_ARC[A0.slug] : undefined;
  const arcAt = (f: number) => arc ? { up: arc.up[Math.min(f, arc.up.length) - 1], x: arc.x[Math.min(f, arc.x.length) - 1] } : { up: 0, x: 0 };
  const moved = (bs: Box[], f: number) => { const { up, x } = arcAt(f); return bs.map(b => ({ ...b, lo: b.lo + up, hi: b.hi + up, f: b.f + x, b: b.b + x })); };
  const ovhOut = (f: number) => { const m = A0.ovh!; return moved(m.hitK ? (m.hitK[f - 1] ?? []).map(i => m.hit[i]) : m.hit, f); };
  const ovhT = (hurtAt: (f: number) => { hurt: Box[]; gap: number }) => {
    const n = A0.ovh ? A0.ovh.hitK?.length ?? A0.ovh.active : 0;
    for (let f = 1; f <= n; f++) { const { hurt, gap } = hurtAt(f); if (meets(ovhOut(f), hurt, gap)) return f; }
    return 0;
  };
  /** the frame-1 throw input's normal, frame by frame from its first active frame: the first frame its boxes meet
   *  the defender's on both edges (measured: Omega Red's s.HP opens with a box 101 to 169 dots out that passes
   *  Ryu 54 away, and hits with the next, 52 to 222, on 15; a guard blocks it on 15) */
  const lateHP = (c: Cell): Cell => {
    const ev = c.ev as Ev & { at?: number; by?: string; how?: string; crouch?: boolean };
    const blocked = ev.k === 'blk';
    if (a !== 'thr1' || tr || !shp?.hitK || P.thrA == null || (ev.k !== 'hitR' && !blocked) || ev.by !== 'att' || ev.at !== hp1At || (!blocked && ev.how !== 'hi' && ev.how !== 'cr')) return c;
    const hurt = blocked ? (ev.crouch ? D.cGuard : D.sGuard) : ev.how === 'cr' ? D.crouch : D.stand;
    let t = 0;
    for (let k = 0; k < shp.hitK.length; k++) if (meets(shp.hitK[k].map(i => shp.hit[i]), hurt, P.thrA)) { t = hp1At + k; break; }
    if (t === hp1At) return c;
    data(`the ${shp.name}'s boxes first meet ${dn} on frame ${t || 'none'} (from ${P.thrA})`);
    if (!t) return V('N', 'whiffs', `The ${shp.name} misses`, [...c.why, `None of its active frames' boxes meet ${dn} from ${P.thrA} dots.`], none);
    return { ...c, why: [...c.why, `Its first boxes miss ${dn}; those on frame ${t} ${blocked ? 'are blocked' : 'hit'}.`], ev: { ...c.ev, at: t } as Ev };
  };
  /** Magneto's tri-jump ↓+LK against a standing defender: out from before frame 1, it meets him on the first frame
   *  its bottom, at Magneto's measured height then (TJF_UP), is below his top; after that he has landed */
  const lateTjf = (c: Cell): Cell => {
    const ev = c.ev as Ev & { at?: number; by?: string; how?: string };
    if (a !== 'tjf' || A0.id !== 44 || !jlk || (ev.k !== 'hitR' && ev.k !== 'blk') || ev.by !== 'att' || ev.at !== 1 || !['sg', 'xg', 'tech', 'ub'].includes(d)) return c;
    const hurt = d === 'sg' || d === 'ub' ? D.sGuard : D.stand, top = Math.max(...hurt.map(b => b.hi)), lo = Math.min(...jlk.hit.map(b => b.lo)), k = tjfK(D);
    let t = 0;
    for (let f = 1; tjfBot(lo, f, k) != null; f++) if (tjfBot(lo, f, k)! < top) { t = f; break; }
    if (t === 1) return c;
    data(`${jlk.name} from ${lo} dots above his feet; ${dn} stands ${top} dots high: it meets him on frame ${t || `none before the landing on ${TJF_LAND - k}`}`);
    if (!t) return V('N', 'whiffs', `The ${jlk.name} passes over ${dn}`, [`${an} lands on ${TJF_LAND - k}: the ${jlk.name}'s bottom, ${lo} dots above his feet, never gets below ${dn}'s top (${top}).`], none);
    return { ...c, why: [...c.why, `The ${jlk.name}'s bottom comes below ${dn}'s top (${top}) on frame ${t}.`], ev: { ...c.ev, at: t } as Ev };
  };
  /** a cross-up whose box can't reach behind the attacker (crossReach) touches nothing whatever the defender
   *  does: not his jump or his push block (measured: Dhalsim's and Storm's j.HK); the tech's →+HP then hits him */
  const xupMiss = (c: Cell): Cell => {
    if (a !== 'tjx' || !jlk || !['nj', 'ub', 'fj', 'pb', 'tech'].includes(d)) return c;
    const xs = crossReach(true), xc = crossReach(false);
    if (!xs || !xc || xs.ok || xc.ok) return c;
    data(`${jlk.name} touches ${dn} from up to ${Math.max(xs.max, xc.max)} dots behind: inside the 14-dot dead zone`);
    const why = [W.cross, `Past ${dn}, ${an}'s ${jlk.name} box starts ${xs.b} dots ahead and runs away from him: nothing of ${dn}'s reaches it.`];
    if (d === 'tech' && step) {
      // the tech's first HP, on 5, is his →+HP: it comes out after the landing (measured: Ryu's, active on 27,
      // hits Dhalsim and Storm)
      const sAt = 5 + step.startup - 1; data(`${step.name} pressed on 5, active on ${sAt}`);
      return V('R', 'hit', `The ${jlk.name} misses; the ${step.name} hits ${an} after the landing`, [...why, `The tech's first HP, on frame 5, is a ${step.name}: active on ${sAt}, it reaches ${an}, landed behind.`], { k: 'hitM', at: sAt, by: 'jab' });
    }
    return V('N', 'whiffs', `The ${jlk.name} can't reach behind ${an}`, why, none);
  };
  /** Magneto's cross-up timed for the crouching guard on frame 1 (test_wakeup_all.py TRI_DEF) against another of the
   *  defender's postures: what the game does (XUP_POSTURE, measured), where the box data doesn't say */
  const xupPosture = (c: Cell): Cell => {
    const m = a === 'tjx' && A0.id === 44 ? XUP_POSTURE[D.slug]?.[d] : undefined;
    if (m == null) return c;
    const w = d === 'srk' ? `the →↓↘ motion's crouch` : `the pre-jump`;
    data(`${an}'s cross-up against ${dn}'s ${w}: ${m === 0 ? 'no contact' : `hit on frame ${m}`} (measured)`);
    if (m === 0) return V('N', 'whiffs', `The ${jlk?.name ?? 'j.HK'} misses ${w}`, [`Timed to meet ${dn}'s crouching guard on frame 1, ${an}'s cross-up touches nothing of ${w} (measured).`], none);
    return V('M', 'hit', `The ${jlk?.name ?? 'j.HK'} hits ${w} on frame ${m}`, [`Timed to meet ${dn}'s crouching guard on frame 1, ${an}'s cross-up meets ${w} only on frame ${m} (measured).`], hit(m, 'cr'));
  };
  /** Blackheart's s.HP sends five fiends (shl35_04, the hp kind) that fly out, sway about 34 frames and then dive at
   *  the opponent wherever he is: a whiffed s.HP in the throw setups still hits a defender who isn't guarding then
   *  (measured vs Ryu; a crouching or standing guard blocks them on 36-46) */
  const bhFiends = (c: Cell): Cell => {
    const m = A0.slug === 'blackheart' && D.slug === 'ryu' && (aa === 'thr1' || aa === 'thr4') ? BH_FIENDS[`${d} ${aa}`] : undefined;
    if (m == null || (c.short !== 'whiffs' && c.short !== 'escapes')) return c;
    data(`${an}'s s.HP fiends reach ${dn} on frame ${m} (measured)`);
    return V('M', 'hit', `${c.title}; his fiends come down on ${dn}`, [...c.why, `The s.HP's five fiends fly out, sway, then dive at ${dn} wherever he is: they hit on frame ${m}, with no guard up (measured).`], hit(m, 'hi'));
  };
  /** Chun-Li's →+HP (pl1b_at_fwd_hp) plays animation 21 and sends an effect (shl1b_00_set(5)) that carries its hit
   *  box, so the data finds no box in her own frames. In the frame-1 throw setup it hits Ryu on 12 (measured): his
   *  throw on 5 comes first, and his cr.HP trades with it */
  const chunFwd = (c: Cell): Cell => {
    if (A0.slug !== 'chun_li' || D.slug !== 'ryu') return c;
    // her ↙+cr.HK overhead hops: Ryu's up-back is in the air when it reaches him, on 8, and his Shoryuken (L) meets her
    // body on 8 too (measured)
    if (a === 'ovh' && d === 'ub' && !tr && c.short === 'block') { data(`${an}'s ↙+cr.HK reaches ${dn}'s jump on 8 (measured)`); return { ...c, title: `Jumps; air-guards the ↙+cr.HK on frame 8`, why: [...c.why, `${dn} is in the air from 7, and the hop's box reaches him on 8 (measured).`], ev: { ...(c.ev as Ev), at: 8 } as Ev }; }
    if (a === 'ovh' && d === 'srk' && tr && c.short === 'reversal') { data(`${D.rev?.name ?? 'the reversal'} meets ${an}'s hop on 8 (measured)`); return { ...c, title: `${c.title} on frame 8`, why: [...c.why, `${an} hops in the ↙+cr.HK: it meets her body on frame 8 (measured).`], ev: { ...(c.ev as Ev), at: 8 } as Ev }; }
    if (aa !== 'thr1' || tr) return c;
    const why = [`Her →+HP sends a palm blast (an effect with its own hit box, shl1b_00): it hits ${dn} on frame 12 (measured).`];
    if (d === 'xg' || d === 'srk') { data(`${an}'s →+HP blast hits ${dn} on 12 (measured)`); return V('M', 'hit', `No throw yet: the →+HP's blast hits`, why, hit(12, 'hi')); }
    if (d === 'pb') { data(`${dn}'s cr.HP and ${an}'s →+HP blast both hit on 12 (measured)`); return V('N', 'trade', 'The cr.HP and the →+HP\'s blast trade', why, { k: 'trade', at: 12, then: 12 }); }
    if (d === 'tech') { data(`${dn}'s throw on 5 comes before the blast (measured)`); return V('R', 'throws', `${dn}'s throw beats the →+HP`, [...why, `${dn}'s throw lands on 5, before it.`], { k: 'thrM', at: 5 }); }
    return c;
  };
  /** Shuma-Gorath's meaty s.HK against Ryu crouching: its first box (frame_box 30, frames 1-4) passes over the crouch
   *  and the second (31) reaches it on 5 (measured); his True Reversal Shoryuken (L) meets the jump-in on 13 */
  const shumaShk = (c: Cell): Cell => {
    if (A0.slug !== 'shuma_gorath' || D.slug !== 'ryu') return c;
    if (a === 'ioh' && d === 'srk' && tr && c.short === 'reversal') { data(`${D.rev?.name ?? 'the reversal'} meets ${an}'s jump-in on 13 (measured)`); return { ...c, ev: { ...(c.ev as Ev), at: 13 } as Ev, why: [...c.why, `It meets ${an} on frame 13 (measured).`] }; }
    if (aa !== 'shk' || tr || !['cg', 'srk', 'mash', 'pb'].includes(d)) return c;
    const why = [`The s.HK's first box (frames 1-4) passes over the crouching ${dn}; its second reaches him on 5 (measured).`];
    data(`${an}'s s.HK reaches ${dn}'s crouch on 5 (measured)`);
    if (d === 'cg') return V('N', 'block', 'Blocked crouching, on frame 5', why, { k: 'blk', at: 5, from: 5, crouch: true, by: 'att' });
    if (d === 'mash') return V('N', 'trade', 'The jab and the s.HK\'s second box trade', [...why, 'The jab, out from 2, trades with it on 5.'], { k: 'trade', at: 5, then: 5 });
    if (d === 'pb') return V('M', 'hit', 'Nothing to push: his cr.HP comes out and the s.HK hits', [...why, `With nothing touching him, ↙+LP+HP gives a cr.HP on 3, and the s.HK hits him in it.`], hit(5, 'cr'));
    return V('M', 'hit', 'No reversal: the s.HK hits on frame 5', why, hit(5, 'cr'));
  };
  /** Omega Red against Magneto, measured: the s.HP reaches his push block's cr.HP start-up on 6 (the boxes meet then,
   *  and unlike Morrigan's the hit lands); the cross-up j.HK lands on frame 1, before he turns, so the reversal's held
   *  ↘ still points away from Magneto and guards it */
  const omegaMag = (c: Cell): Cell => {
    if (D.slug !== 'omega_red' || A0.slug !== 'magneto' || tr) return c;
    if (d === 'pb' && aa === 'thr1' && c.short === 'cr.HP') { data(`the s.HP hits ${dn}'s cr.HP start-up on 6 (measured)`); return V('M', 'hit', `The s.HP hits the cr.HP's start-up`, [...c.why, `The s.HP's boxes meet the cr.HP's rising start-up on frame 6, and it hits (measured).`], hit(6, 'cr')); }
    if (d === 'srk' && a === 'tjx') { data(`the j.HK lands on frame 1, before ${dn} turns (measured)`); return V('N', 'block', 'The ↘ still guards: blocked on frame 1', [`The j.HK reaches ${dn} on frame 1, before he turns to face ${an}: the held ↘ still points away from ${an} and guards it crouching (measured).`], { k: 'blk', at: 1, from: 1, crouch: true, by: 'att' }); }
    return c;
  };
  /** the meaty s.HK against Ryu's jump from frame 1, measured. Hayato's: its first box (9-29 dots up, frames 1-4) stays
   *  under the pre-jump's hurt box (30-90) and its high box comes out on 22, after Ryu has left the ground, so the jump
   *  clears it. Silver Samurai's, active on frame 1 only, meets Ryu's last get-up hurt box then (trace: hurt box 1
   *  on frame 0) and hits before the jump's boxes take over */
  const shkJump = (c: Cell): Cell => {
    if (D.slug !== 'ryu' || aa !== 'shk' || a === 'ovh' || tr || (d !== 'nj' && d !== 'fj')) return c;
    if (A0.slug === 'hayato') { data(`${an}'s s.HK: box 9-29 up on frames 1-4, under the pre-jump's 30-90 (measured: no hit)`); return V('N', 'escapes', 'The s.HK passes under the jump', [W.jumpF1, `The s.HK's first box (frames 1-4) stays under the pre-jump's hurt box, and its high box comes out on 22, after ${dn} has left the ground (measured).`], { k: 'esc' }); }
    if (A0.slug === 'silver_samurai') { data(`${an}'s s.HK meets ${dn}'s last get-up hurt box on frame 1 (measured)`); return V('M', 'hit', 'The s.HK hits the get-up\'s last hurt box', [W.jumpF1, `The s.HK is active on frame 1 only and meets ${dn}'s last get-up hurt box then, before the jump's boxes take over (measured: hit on 1).`], hit(1, 'hi')); }
    return c;
  };
  /** escapes that gain Ryu nothing, measured: his punish from the landing misses or is blocked */
  const ESC_NONE: Record<string, Record<string, string>> = {
    jin: { 'fj thr4': 'lands about 380 units from Jin, and his attack from the landing misses', 'ub late': 'lands about 440 units from Jin, and his attack from the landing misses' },
    venom: { 'fj thr4': 'attacks from the landing, and Venom, free by then, blocks it on 57' },
    spiral: { 'fj thr1': 'attacks from the landing, and Spiral, free by then, blocks it on 62' },
  };
  const escNone = (c: Cell): Cell => {
    const w = D.slug === 'ryu' && !tr && c.ev.k === 'esc' && c.side === 'R' ? ESC_NONE[A0.slug]?.[`${d} ${a}`] : undefined;
    if (!w) return c;
    data(`${dn} ${w} (measured)`);
    return { ...c, side: 'N', why: [...c.why, `${dn} ${w} (measured): escaping gains nothing.`] };
  };
  /** single cells the boxes get wrong, as measured: `attacker defender option attack` (True Reversals marked TR) */
  const MEASURED: Record<string, () => Cell> = {
    'psylocke ryu srk shk TR': () => ({ ...c0(), ev: { k: 'hitM', at: 8, by: 'rev' } }),
    'storm ryu mash tjx': () => V('N', 'trade', 'The jab and the jump-in trade on frame 5', [`The cross-up comes down late: the jab, out from 2, and ${an}'s jump-in hit each other on 5 (measured).`], { k: 'trade', at: 5, then: 5 }),
    'dhalsim ryu mash tjx': () => V('R', 'jab', 'The jab hits the late cross-up', [`The cross-up comes down late, and the jab hits ${an} on 5 first (measured).`], { k: 'hitM', at: 5, by: 'jab' }),
    'magneto roll srk thr1 TR': () => V('M', 'hit', 'No invincible reversal: the s.HP hits', [`The s.HP hits ${dn} on 6 (measured).`], hit(6, 'cr')),
    'magneto bb_hood srk slp TR': () => V('R', 'reversal', `Under the s.LP, ${D.rev?.name ?? 'the reversal'} hits`, [`The s.LP passes over the crouching ${dn}, and her reversal hits ${an} on 10 (measured).`], { k: 'hitM', at: 10, by: 'rev' }),
    'magneto cable srk psy TR': () => V('M', 'hit', 'The blade hits first', [`Psylocke's blade hits ${dn} on 5, before his reversal meets her (measured).`], hit(5, 'cr')),
    'magneto sonson srk dashpsy TR': () => V('R', 'reversal', `${D.rev?.name ?? 'The reversal'} hits ${an}`, [`Her reversal rises clear of the blade and hits ${an} on 6 (measured).`], { k: 'hitM', at: 6, by: 'rev' }),
    'magneto zangief srk meaty TR': () => V('N', 'whiffs', `${D.rev?.name ?? 'The reversal'} misses, but stays out`, [`It goes through the cr.LK and misses ${an}, but it is still out when he comes in to punish: his punish walks into it on 18 (measured).`], none),
    'magneto m_bison srk late TR': () => V('N', 'whiffs', 'The Bison Warp takes him away; nothing connects', [`The reversal input brings out the Bison Warp: from frame 6 ${dn} has no hurt box, and the late low finds nothing; he comes back down on 40 (measured).`], none),
    'magneto m_bison srk thr1 TR': () => V('N', 'whiffs', 'The Bison Warp takes him away; nothing connects', [`The reversal input brings out the Bison Warp: from frame 6 ${dn} has no hurt box, and the s.HP finds nothing; he comes back down on 40 (measured).`], none),
    'magneto spiral sg late': () => V('N', 'whiffs', 'Holding back walks her out of reach', [`${dn} walks back from frame 1 (20 units by 4) and guards on 5; the late cr.LK, on 6, falls short (measured).`], none),
    'magneto shuma_gorath pb dashpsy': () => V('N', 'whiffs', 'LP+HP is a back dash, out of reach', [`With nothing to block, ↙ + LP+HP from a walk is a back dash (act 11): ${dn} is 285 units away by frame 3, and nothing reaches him (measured).`], none),
    'magneto magneto ub thr4': () => V('N', 'whiffs', 'Jumps clear; the s.HP misses', [`${dn}'s up-back jump carries him away (155 units by frame 14), and the s.HP, out from 9, doesn't reach him (measured).`], none),
    'magneto servbot pb bait': () => V('R', 'cr.HP', 'The cr.HP hits the shimmying Magneto', [`Nothing was blocked, so LP+HP is ${dn}'s cr.HP: it reaches the walking-back ${an} on 15 (measured).`], { k: 'hitM', at: 15, by: 'chp' }),
    'magneto silver_samurai tech bait': () => V('M', 'punished', 'The s.HP misses the shimmying Magneto: punished', [`→+HP is ${dn}'s s.HP: it misses the walking-back ${an}, who punishes with his cr.LK on 26 (measured: the s.HP, pressed on 5, is active on 20 only).`], { k: 'punish', at: 26, from: 21 }),
    'sentinel ryu tech bait': () => V('R', 'throws', `${dn}'s throw grabs the shimmying ${an}`, [`${an} is still in ${dn}'s throw reach as he walks back: thrown on 5 (measured).`], { k: 'thrM', at: 5 }),
    'magneto juggernaut mash late': () => { const c = c0(); return { ...c, why: [...c.why, `The late cr.LK reaches him on 9 (measured).`], ev: { ...c.ev, at: 9 } as Ev }; },
    'servbot ryu mash bait': () => V('R', 'jab', `${an}'s punish walks into the jabs`, [`The jabs miss the walking-back ${an}; free first, he walks in to punish and the jab hits him on 21 (measured).`], { k: 'punish', at: 21 }),
    'bb_hood ryu srk bait TR': () => V('M', 'punished', `${D.rev?.name ?? 'The reversal'} misses the shimmying ${an}: punished`, [`At the edge of its reach: the walking-back ${an} is out of it, and punishes the landing on 44 (measured).`], { k: 'punish', at: 36 }),
    'cammy ryu srk bait TR': () => V('M', 'punished', `${D.rev?.name ?? 'The reversal'} misses the shimmying ${an}: punished`, [`At the edge of its reach: the walking-back ${an} is out of it, and punishes the landing on 44 (measured).`], { k: 'punish', at: 36 }),
    'roll ryu srk bait TR': () => V('M', 'punished', `${D.rev?.name ?? 'The reversal'} misses the shimmying ${an}: punished`, [`At the edge of its reach: the walking-back ${an} is out of it, and punishes the landing on 42 (measured).`], { k: 'punish', at: 36 }),
    'ryu ryu srk bait TR': () => V('M', 'punished', `${D.rev?.name ?? 'The reversal'} misses the shimmying ${an}: punished`, [`At the edge of its reach: the walking-back ${an} is out of it, and punishes the landing on 44 (measured).`], { k: 'punish', at: 36 }),
    'dan ryu srk bait TR': () => V('M', 'punished', `Blocked late: ${dn} punished`, [`The Shoryuken reaches the walking-back ${an} only as it comes down: he blocks it on 13, and punishes the landing with a walked-in cr.LK on 60 (measured).`], { k: 'punish', at: 56, blocked: 13 }),
    'sentinel ryu sg thr1': () => V('N', 'whiffs', `The s.HP's arm misses`, [`The throw input on frame 1 comes out as the s.HP; its arm connects with nothing (measured).`], { k: 'none' }),
    'sentinel ryu xg thr1': () => V('N', 'whiffs', `The s.HP's arm misses`, [`The throw input on frame 1 comes out as the s.HP; its arm connects with nothing (measured).`], { k: 'none' }),
    'sentinel ryu ub thr1': () => V('N', 'escapes', `Jumps clear; the arm misses`, [`${dn} is in the air from 7; the s.HP's arm connects with nothing (measured).`], { k: 'esc' }),
    'sentinel ryu ub thr4': () => V('N', 'escapes', `Jumps clear; the arm misses`, [`${dn} is in the air from 4; the s.HP's arm connects with nothing (measured).`], { k: 'esc' }),
    'sentinel ryu nj thr1': () => V('N', 'escapes', `Jumps clear; the arm misses`, [`${dn} is in the air from 4; the s.HP's arm connects with nothing (measured).`], { k: 'esc' }),
    'sentinel ryu nj thr4': () => V('N', 'escapes', `Jumps clear; the arm misses`, [`${dn} is in the air from 4; the s.HP's arm connects with nothing (measured).`], { k: 'esc' }),
    'magneto sentinel tech bait': () => V('N', 'blocked', `The arm is blocked late, on 27: Magneto +22, out of reach`, [`→+HP is ${dn}'s s.HP: its arm reaches the walking-back ${an} only on 27, and he blocks it. He is free on 57 and ${dn} on 79, but too far away to punish (measured). Attacking from 23, before the block, he is hit by the arm on 39.`], { k: 'none' }),
    'magneto cyclops pb slp': () => V('N', 'blocked', `Magneto blocks the cr.HP's beam`, [`The s.LP passes over ${dn}; his cr.HP's beam comes out, and ${an}, free again, blocks it on 13 (measured).`], { k: 'none' }),
    'magneto war_machine pb slp': () => V('N', 'blocked', `Magneto blocks the cr.HP`, [`The s.LP passes over ${dn}; ${an}, free again, blocks his cr.HP on 26 (measured).`], { k: 'none' }),
    'magneto mega_man pb thr1': () => V('M', 'hit', `The s.HP hits him first`, [`The s.HP hits ${dn} on 6, before his cr.HP's shot comes out (measured).`], { k: 'hitR', at: 6, how: 'cr', by: 'att' }),
    'magneto iceman pb bait': () => V('R', 'cr.HP', `The cr.HP hits the shimmying Magneto`, [`Nothing was blocked, so LP+HP is ${dn}'s cr.HP: its ice hits the walking-back ${an} on 11 (measured).`], { k: 'hitM', at: 11, by: 'chp' }),
    'bb_hood ryu xg shk': () => V('M', 'hit', `Walking in, he meets the shot on 9`, [`Holding toward is no guard: ${dn} walks into the travelling shot, which hits him on 9 (measured).`], { k: 'hitR', at: 9, how: 'hi', by: 'att' }),
    'bb_hood ryu nj shk': () => V('M', 'hit', `The shot catches him landing`, [`${dn} jumps on 4; the travelling shot is still out when he lands, and hits him on 50 (measured).`], { k: 'hitR', at: 50, how: 'hi', by: 'att' }),
    'magneto zangief ub late': () => V('M', 'hit', 'The cr.LK catches the jump start', [`${dn}'s jump is still low when the late cr.LK comes out: it hits him on 6 (measured).`], hit(6, 'lo')),
  };
  let c0: () => Cell = () => { throw new Error('unset'); };
  const measured = (c: Cell): Cell => {
    const key = `${A0.slug} ${D.slug} ${d} ${a}${tr ? ' TR' : ''}`, f = MEASURED[key];
    if (!f) return c;
    c0 = () => c; data('measured cell'); const r = f(), g = GAP_OF.get(key);
    return { ...r, why: g ? [...r.why, `Model gap: ${g}`] : r.why, basis: 'measured' };
  };
  /** a mash that starts a special (MASH_SP): where it has no box before the attack, the attack hits him standing */
  const mashSp = (c: Cell): Cell => {
    const sp = d === 'mash' ? MASH_SP[D.slug] : undefined, m = sp?.hit?.[aa];
    if (!sp || m == null || c.short !== 'jab') return c;
    data(`${dn}'s mash starts ${sp.name}, first box on ${sp.box}; ${an}'s attack hits on ${m} (measured)`);
    return V('M', 'hit', `The mash starts ${sp.name}; the attack hits first`, [`Four punch presses, each within 10 frames of the last, start ${sp.name}, not the cr.LP: its first box comes on ${sp.box}, and ${dn} stands in it. ${an}'s attack hits him on ${m} (measured).`], hit(m, 'hi'));
  };
  /** Blackheart against Ryu, measured where the box model has no answer. His cross-up (tjx) passes high over Ryu: his
   *  j.LK can't reach behind, and nothing of Ryu's reaches him either. Ryu's Shoryuken (L) on Blackheart's s.HK
   *  goes through it, but meets his body only on frame 8 */
  const bhRyu = (c: Cell): Cell => {
    if (A0.slug !== 'blackheart' || D.slug !== 'ryu') return c;
    if (aa === 'tjx' && (d === 'mash' || d === 'tech' || (d === 'srk' && tr))) {
      data(`${dn}'s ${d === 'mash' ? 'jab' : d === 'tech' ? '→+HP' : 'Shoryuken (L)'} against ${an}'s cross-up: no contact (measured)`);
      return V('N', 'whiffs', `Nothing connects: ${an} passes high over ${dn}`, [`${an}'s j.LK can't reach behind ${dn}, and ${dn}'s ${d === 'mash' ? 'jabs' : d === 'tech' ? '→+HP' : 'Shoryuken (L)'} doesn't reach him either (measured: no contact to frame 70).`], none);
    }
    if (aa === 'shk' && d === 'srk' && tr && c.short === 'reversal') {
      data(`${D.rev?.name ?? "the reversal"} meets ${an}'s s.HK on frame 8 (measured)`);
      return { ...c, title: `${c.title} on frame 8`, why: [...c.why, `Its first active boxes miss ${an}'s body in his s.HK; it hits on frame 8 (measured).`], ev: { ...(c.ev as Ev), at: 8 } as Ev };
    }
    return c;
  };
  /** a ground overhead that meets the defender after frame 1 (a later box, or coming down from a hop): its hit
   *  or block on that frame */
  const lateOvh = (c: Cell): Cell => {
    const ev = c.ev as Ev & { at?: number; by?: string; how?: string; crouch?: boolean };
    if (a !== 'ovh' || !A0.ovh || P0.gOvh == null || ev.by !== 'att' || ev.at !== 1 || (ev.k !== 'hitR' && ev.k !== 'blk')) return c;
    const g = P0.gOvh, still = (h: Box[]) => () => ({ hurt: h, gap: g });
    const jd: JumpDir | null = d === 'nj' ? 'nj' : d === 'fj' ? 'fj' : d === 'ub' ? 'ub' : null;
    const hurtAt = jd ? (f: number) => { const j = jumpAt(jd, 1, g)(f); return { hurt: j.hurt, gap: j.gap }; }
      : ev.k === 'blk' ? still(ev.crouch ? D.cGuard : D.sGuard)
      : ev.how === 'cr' ? still(d === 'cg' || d === 'pb' ? D.cGuard : D.crouch) : still(D.stand);
    const t = ovhT(hurtAt);
    if (t === 1) return c;
    data(`the ${A0.ovh.name} first meets ${dn} on frame ${t || 'none'} (${g} dots apart on frame 0${arc ? '; its measured arc' : ''})`);
    if (!t) return { ...c, basis: 'inferred', why: [...c.why, `Its boxes don't meet ${dn}'s within the measured frames; judged as on frame 1.`] };
    const how = arc ? `${an} hops forward in it and comes down onto ${dn} (measured: ${arc.up[0]} dots up on frame 1, ${arc.up[arc.up.length - 1]} on ${arc.up.length})` : `its box low enough to reach ${dn} comes out on its active frame ${t}`;
    return { ...c, title: `${c.title} on frame ${t}`, why: [...c.why, `The ${A0.ovh.name} meets ${dn} on frame ${t}: ${how}.`], ev: { ...c.ev, at: t } as Ev };
  };
  // Magneto's tri-jump ↓+LK, timed per defender, meets every crouching guard on frame 1 (measured); one whose top it
  // can't get below before he lands is passed over
  if (a === 'tjf' && A0.id === 44 && jlk && ['cg', 'pb', 'mash'].includes(d)) {
    const top = Math.max(...D.cGuard.map(b => b.hi)), lo = Math.min(...jlk.hit.map(b => b.lo)), k = tjfK(D), b1 = tjfBot(lo, 1, k);
    data(`${D.name}'s crouching guard is ${top} dots high; the ${jlk.name}'s bottom is ${b1} on frame 1`);
    if (b1 == null || b1 >= top) return V('N', 'whiffs', `The ${jlk.name} passes over ${D.name}'s crouch`, [`The ${jlk.name}'s bottom is ${b1} dots up on frame 1, ${D.name}'s crouching guard ${top}.`], none);
  }
  const res = ((): Cell => { switch (d) {
    // (judged before its attacker's stand-in moves: a, not aa)
    case 'tag': return tagCellOf(judgeAll(a, 'xg', false, A0, D, psy, P0), a, tr, A0, D, a === 'dashpsy' || a === 'psy');
    case 'sg': return hold(true, false);
    case 'cg': return hold(false, false);
    case 'xg': return hold(true, true);
    case 'ub': case 'nj': case 'fj': {
      /** an escape is a gain only if a hit of the jumper's lands before the attacker has recovered, else he
       *  guards it: the first input after the landing is on land + 2, so the quickest normal is active on
       *  land + 1 + its start-up (measured: Ryu lands on 50, his cr.LP starts on 52 and hits on 55; Akuma,
       *  free on 51 after the →+s.HP, blocks it crouching) */
      const quick = [D.crLP, D.sLP].filter((x): x is MoveInfo => !!x).sort((x, y) => x.startup - y.startup)[0] ?? null;
      const escaped = (m: MoveInfo, press: number, title: string, why: string[]): Cell => {
        const free = press + m.total, land = landsOn(D), hitAt = land != null && quick ? land + 1 + quick.startup : null;
        data(`${an} free on ${free}; ${dn} lands on ${land ?? '?'}${quick ? `, his ${quick.name} active on ${hitAt ?? '?'}` : ''}`);
        if (land != null && free < land) return V('N', 'escapes', title, [...why, `${an} is free on ${free} and ${dn} lands only on about ${land}: escaping gains nothing.`], esc);
        if (hitAt != null && hitAt >= free) return V('N', 'escapes', title, [...why, `${dn} lands on ${land}, but his quickest hit (${quick!.name}) is active on ${hitAt}, and ${an} is free on ${free} to guard it: escaping gains nothing.`], esc);
        return V('R', 'escapes', title, why, esc);
      };
      const ub = d === 'ub', jd: JumpDir = d === 'fj' ? 'fj' : ub ? 'ub' : 'nj';
      data(`${dn}'s pre-jump: ${D.preJump} frames`);
      /** a ground attack m from frame `at` against a jump from frame 1 (or ↖'s guard) */
      const vsJump = (m: MoveInfo | null, nm: string, reach: { s: boolean; j: boolean }, at: number, press: number) => {
        if (!m) return missing(nm);
        // ↖ is a standing guard when an attack starts before the last pre-jump frame (pl_stand_ret's
        // guard check; engine.ts: Throw f1's s.HP from frame 1 turns it, the landing low on frame 4 doesn't)
        // (a shot far off when it comes out doesn't turn it: measured, Ryu jumps from B.B. Hood's s.HK shot,
        // out on 1 and reaching him on 18; it counts from when it reaches him)
        if (ub && (m === shk && shkK ? shkAt : press) < D.preJump) {
          if (!reach.s) { data(`${m.name} reaches the standing guard: false`); return V('N', 'whiffs', `Guards standing; the ${m.name} misses`, [W.guardFirst], none); }
          return guarded(m, true) ? V(blockSide(m), 'block', `Guards standing: blocks the ${m.name}, ${blockTitle(m)}`, [W.guardFirst, W.mid], blk(at, false, 'att', press))
            : V('M', 'hit', `Guards standing: the ${m.guard} hits`, [W.guardFirst, W.low], hit(at, 'lo'));
        }
        // active only once the jump has left the ground: against the jump's boxes at its height then (measured:
        // the late cr.LK on 6 misses Hulk's, Roll's and Servbot's jumps, off the ground from 4)
        const g = m === L ? P.gLow : m === shk ? P.gShk : m === slp ? P.gSlp : null;
        if (at > D.preJump && g != null && jumpHeight(D.id, 1) != null) {
          const j = jumpAt(jd, 1, g, 1)(at), up = j.up, r = meets(m.hit, j.hurt, j.gap);
          data(`${m.name} active on ${at}, ${at - D.preJump} frames into the jump (${up.toFixed(0)} dots up, ${j.gap.toFixed(0)} dots apart): it reaches the jump: ${r}`);
          return r ? V('M', 'hit', `The ${m.name} catches the rising jump`, [W.jumpF1, 'Its hit box overlaps the jump\'s hurt box.'], hit(at, 'hi'))
            : escaped(m, press, `The ${m.name} passes under the jump`, [W.jumpF1, `By frame ${at} the jump has risen ${up.toFixed(0)} dots, clear of the ${m.name}'s hit box.`]);
        }
        data(`${m.name} reaches ${dn}'s jump-start hurt box: ${reach.j}`);
        // out for several frames, it can meet the jump as it comes in, short of him on the first (measured: Magneto's
        // cr.HP, out on 1-8, takes Sentinel's forward jump on 6)
        if (!reach.j && at === 1 && g != null && m.hitK && jumpHeight(D.id, 1) != null) for (let k = 1; k < m.hitK.length; k++) {
          const j = jumpAt(jd, 1, g)(at + k), out = m.hitK[k].map(i => m.hit[i]);
          if (!out.length || !meets(out, j.hurt, j.gap)) continue;
          data(`${m.name}, still out on ${at + k}, meets the jump there (${j.up.toFixed(0)} dots up, ${j.gap.toFixed(0)} dots apart)`);
          return V('M', 'hit', `The ${m.name} catches the jump on frame ${at + k}`, [W.jumpF1, `It falls short on frame 1, but it is still out as ${dn} jumps into it.`], hit(at + k, at + k >= D.preJump ? 'air' : 'hi'));
        }
        return reach.j ? V('M', 'hit', `The ${m.name} catches the jump start`, [W.jumpF1, 'Its hit box overlaps the jump\'s hurt box.'], hit(at, 'hi'))
          : escaped(m, press, `The ${m.name} passes under the jump`, [W.jumpF1, `The jump's hurt box doesn't come down to the ${m.name}'s hit box.`]);
      };
      switch (aa) {
        case 'meaty': return vsJump(L, 'low', P.low, lowAt, 1 - (L?.startup ?? 1) + 1);
        case 'shk': return vsJump(shk, 's.HK', P.shk, shkAt, shkAt - (shk?.startup ?? 1) + 1);
        case 'slp': return vsJump(slp, 's.LP', P.slp, 1, 1 - (slp?.startup ?? 1) + 1);
        case 'late': return vsJump(L, 'low', P.low, lateAt, 5);
        case 'tje': guess('where the empty jump lands'); return vsJump(L, 'low', P.low, tjeAt, LAND);
        case 'tjf': case 'tjx':
          if (!jlk) return missing('j.LK');
          if (ub && aa === 'tjf') return V('N', 'block', 'Guards standing: blocks the air attack', [W.guardFirst, W.ovh], blk(1, false));
          if (d === 'fj' && aa === 'tjx') return V('N', 'block', '↗ reads as up-back: guards standing', [W.reread, W.guardFirst], blk(1, false));
          guess('an air attack falling onto the jump start reaches its hurt box (engine.ts\'s rule for Ryu)');
          return V('M', 'hit', ub ? '↖ points at the attacker: no guard' : 'The air attack hits the jump start', [W.jumpF1], hit(1, 'hi'));
        case 'thr4': {
          if (!A.reach) return missing('the throw-reach box');
          data(`${dn} is on the ground through frame ${D.preJump}`);
          // the defender moves first on frame THR: his last pre-jump frame is already over when the throw is checked
          // catch_ck needs the throw-reach box to meet a catch box: a pre-jump whose catch box is above the
          // reach box isn't thrown (measured: Magneto's reach box tops out at 49 dots, Zangief's pre-jump catch
          // box starts at 63, and Zangief isn't thrown on frame 4)
          const preCatch = D.preJump > THR && !(D.jumpCatch ?? []).some(c => A.reach!.lo <= c.hi && c.lo <= A.reach!.hi && A.reach!.f + c.f >= (P.thrA ?? Infinity));
          if (D.preJump > THR) data(`the throw-reach box (${A.reach.lo}–${A.reach.hi} dots up) meets the pre-jump's catch boxes (${(D.jumpCatch ?? []).map(c => `${c.lo}–${c.hi}`).join(', ')}): ${!preCatch}`);
          if (D.preJump > THR && !preCatch) return V('M', 'thrown', 'Thrown before the jump leaves the ground', [W.thrProt, `${dn} is still on the ground on frame ${THR} (pre-jump ${D.preJump}), and a pre-jump can be thrown.`], { k: 'thrR', at: THR });
          const air = preCatch ? `${dn} is still in the pre-jump on frame ${THR}, but its catch box is above the throw-reach box (catch_ck), so →+HP comes out as ${an}'s ${shp?.name ?? 's.HP'} (pl_nml_atck_ck).`
            : `${dn} leaves the ground on frame ${D.preJump + 1}: a ground throw can't take an airborne fighter (catch_stance_ck), so →+HP comes out as ${an}'s ${shp?.name ?? 's.HP'} (pl_nml_atck_ck).`;
          if (!shp) return missing('s.HP');
          // still in the pre-jump as the s.HP starts: ↖ is a standing guard (pl_stand_ret checks guard first)
          if (ub && preCatch && THR < D.preJump) return P.shp.s ? V('N', 'block', `Not thrown; guards the ${shp.name} standing`, [W.thrProt, air, W.guardFirst], blk(THR + shp.startup - 1, false, 'att', THR))
            : V('N', 'whiffs', `Not thrown; the ${shp.name} misses the guard`, [W.thrProt, air, W.guardFirst], none);
          const h4 = shpVsJump(THR, 1, jd), hAt = h4 ?? THR + shp.startup - 1;
          if (h4 === null) {
            data(`${shp.name} active on ${THR + shp.startup - 1}: no active frame's boxes reach the rising jump`);
            return ub ? V('N', 'whiffs', `Jumps clear of the throw; the ${shp.name} misses`, [W.thrProt, air], none)
              : escaped(shp, THR, `Jumps clear of the throw and the ${shp.name}`, [W.thrProt, air]);
          }
          data(`${shp.name} active on ${THR + shp.startup - 1}; its boxes first reach the rising jump on ${hAt}`);
          if (ub) return V('N', 'block', 'Jumps clear of the throw; air-guards the normal', [W.thrProt, air, `Holding up-back, ${dn} guards it in the air (measured with Ryu).`], blk(hAt, false, 'att', THR));
          if (h4 !== undefined) return V('M', 'hit', `Jumps clear of the throw; the ${shp.name} catches the jump`, [W.thrProt, air], hit(hAt, 'air'));
          guess(`whether the ${shp.name} reaches the rising jump (its box against the jump-start hurt box: ${P.shp.j}; measured with Ryu: it does)`);
          return P.shp.j ? V('M', 'hit', `Jumps clear of the throw; the ${shp.name} catches the jump`, [W.thrProt, air], hit(hAt, 'air'))
            : escaped(shp, THR, `Jumps clear of the throw and the ${shp.name}`, [W.thrProt, air]);
        }
        case 'thr1': {
          if (!shp) return missing('s.HP');
          if (ub) {
            // ↖ guards on frame 1 (the attack is out), but only through the guard's first picture: then
            // act_guard_hold, with nothing blocked yet, starts the jump as an air guard (pl_jump_ck)
            const G = D.guardStart ?? 2, ground = G + D.preJump;
            data(`${dn} guards on 1 to ${G}, jumps from ${G + 1} and is on the ground through ${ground}; ${shp.name} active on ${hp1At}, reaches the standing guard: ${P.shp.s}`);
            if (hp1At === ground + 1) guess(`the ${shp.name} is active the frame ${dn} leaves the ground`);
            if (hp1At <= ground) return P.shp.s ? V('N', 'block', 'Guards standing before the jump leaves', [W.thrToHP, W.guardFirst, W.ubGuard], blk(hp1At, false, 'att', 2)) : V('N', 'whiffs', 'Guards; the normal misses', [W.thrToHP], none);
            const hj = shpVsJump(1, G + 1, 'ub');
            data(hj == null ? `${shp.name}: no active frame reaches the rising jump` : `${shp.name} reaches the rising jump on ${hj}`);
            return hj != null ? V('N', 'block', 'Jumps out of the guard; air-guards the normal', [W.thrToHP, W.ubGuard], blk(hj, false, 'att', 2))
              : V('N', 'whiffs', `Jumps out of the guard; the ${shp.name} misses`, [W.thrToHP, W.ubGuard], none);
          }
          const h1 = shpVsJump(1, 1, jd);
          if (h1 !== undefined) {
            data(h1 === null ? `${shp.name}: no active frame's boxes reach the rising jump` : `${shp.name}'s boxes first reach the rising jump on ${h1}`);
            return h1 !== null ? V('M', 'hit', `${shp.name} catches the jump`, [W.thrProt, W.thrToHP], hit(h1, 'air'))
              : escaped(shp, 1, `${shp.name} misses the jump`, [W.thrToHP]);
          }
          data(`${shp.name} reaches the jump's hurt box: ${P.shp.j}`);
          return P.shp.j ? V('M', 'hit', `${shp.name} catches the jump`, [W.thrProt, W.thrToHP], hit(hp1At, 'air'))
            : escaped(shp, 1, `${shp.name} misses the jump`, [W.thrToHP]);
        }
        case 'bait': return V('N', '—', d === 'fj' ? `${dn} jumps in on ${an}` : `${dn} jumps out; neutral`, ['Nothing is out, so the jump comes out.'], esc);
        case 'psy': case 'dashpsy':
          if (A.id === PSYLOCKE) { guess('Psylocke can\'t be her own assist'); return V('N', 'n/a', 'Psylocke can\'t call herself', [], none); }
          if (ub && aa === 'psy') return V('N', 'block', 'Blocks the assist standing', [W.asst, W.guardFirst], blk(psyAt, false, 'psy'));
          if (d === 'fj' && aa === 'dashpsy') { guess('the dash and jump over put the attacker behind on frame 1'); return V('N', 'block', '↗ reads as up-back: guards the blade standing', [W.reread, W.guardFirst, W.asst], blk(psyAt, false, 'psy')); }
          data(`the Psy-Blade reaches the height of the jump's box: ${P.psy.j}`);
          return P.psy.j ? V('M', 'hit', ub && aa === 'dashpsy' ? '↖ points at the attacker: the blade hits the jump' : 'The blade hits the jump start', [...(ub && aa === 'dashpsy' ? [W.reread] : []), W.jumpF1, W.asst], hit(psyAt, 'hi', 'psy')) : V('R', 'escapes', 'The jump clears the blade', [W.jumpF1], esc);
      }
      break;
    }
    case 'tech': {
      const sName = step?.name ?? '→+HP';
      /** an attack that lands on `at`, later than the throw on 5: he throws the attacker if he stands inside
       *  his throw reach (catch boxes of the attacker's move on its frame k as the throw comes), else his
       *  →+HP normal races it */
      const techLate = (m: MoveInfo, nm: string, at: number, gap: number, k: number, how: 'hi' | 'lo') => {
        const tD0 = thrDvs(m, k);
        if (tD0 == null) return missing(`${dn}'s throw-reach box`);
        // holding → from his first free frame, he walks in for 4 frames before the HP on 5 (measured in the
        // all-pairs tech cells against the late low and the frame-1 throw)
        const tD = Math.round((tD0 + techWalk) * 10) / 10;
        data(`${an} at ${gap} for the ${nm}; ${dn}'s throw reaches ${tD0} then, ${tD} with his 4 frames' walk in`); edge(gap, tD, `${dn}'s throw reach`);
        const nD = thrNear(m, k);
        if (!techThrow) data(`${dn}'s ground throw isn't on HP: →+HP is his ${sName}`);
        if (techThrow && gap <= tD && (nD == null || gap >= nD) && at >= 5) return V('R', 'throws', `${an} stands inside ${dn}'s throw reach: thrown on frame 5`, [W.thrFirst, `${an} is at ${gap}, inside ${dn}'s throw reach (${tD}), in the middle of his ${m.name} on frame 5: a fighter in an attack can be thrown.`], { k: 'thrM', at: 5 });
        if (!step) return missing('→+HP');
        const sAt = 5 + step.startup - 1; data(`${sName} active on ${sAt}, the ${nm} on ${at}`);
        return sAt < at ? V('R', 'hit', `The ${sName} is out first`, [], { k: 'hitM', at: sAt, by: 'jab' })
          : V('M', 'hit', `The ${sName} is too slow`, [`Out of throw reach, →+HP is the ${sName}.`, W.prox], hit(at, how));
      };
      switch (aa) {
        // the s.HK's shot reaches him only after the throw on 5: as a late attack, from where the attacker stands
        case 'shk': if (shkK && shk && P.gShk != null) return techLate(shk, 's.HK', shkAt, P.gShk, 5 - (shkAt - shk.startup + 1), 'hi');
        // falls through
        case 'meaty': case 'slp': case 'tjf': {
          const need = ({ meaty: [L, 'low'], shk: [shk, 's.HK'], slp: [slp, 's.LP'], tjf: [jlk, 'j.LK'] } as Record<string, [MoveInfo | null, string]>)[aa];
          if (!need[0]) return missing(need[1]);
          return V('M', 'hit', 'Holding → is no guard', [W.prox], hit(1, aa === 'meaty' ? 'lo' : 'hi'));
        }
        case 'tjx': return V('N', 'block', '→ happens to guard the cross-up', [W.cross], blk(1, false));
        case 'tje': {
          if (!L) return missing('low');
          guess(`${an} lands within ${dn}'s throw reach (the landing spot is drawn, not measured)`);
          data(`${an}'s low active on ${tjeAt}`);
          return tjeAt >= 5 ? V('R', 'throws', `${dn} throws ${an} as he lands`, [W.thrFirst, 'A fighter starting an attack can be thrown.'], { k: 'thrM', at: 5 })
            : V('M', 'hit', 'The landing low is active before the throw', [], hit(tjeAt, 'lo'));
        }
        case 'late': return L && P.gLow != null ? techLate(L, 'low', lateAt, P.gLow, 0, 'lo') : missing('low');
        case 'thr4': if (!A.reach) return missing('the throw-reach box'); return V('N', 'tech', 'Throw broken: both knocked apart', [W.thrProt, 'After the 10-frame freeze, ← or → with HP or HK breaks the throw for 4 frames (pl_catch_escape).', `Grabbed on frame ${THR}, knocked apart on ${THR + (TECH_AFTER_BY[A0.slug] ?? TECH_AFTER)} (measured with Ryu)${THROW_HIT_BY[A0.slug] ? `; ${an}'s throw hits on ${THROW_HIT_BY[A0.slug]}, before it can be broken` : ''}.`], techEv());
        case 'thr1': {
          if (!shp) return missing('s.HP');
          const tD0 = thrDvs(shp, 4);
          if (P.thrA == null || tD0 == null) return missing('a throw-reach box');
          const tD = Math.round((tD0 + techWalk) * 10) / 10;     // and his walk in from frame 1 (as 'late')
          data(`${an} stands at ${P.thrA} (the bodies touch); ${dn}'s reaches ${tD0} on frame 5, ${tD} with his 4 frames' walk in; ${shp.name} active on ${hp1At}`); edge(P.thrA, tD, `${dn}'s throw reach`);
          const nD = thrNear(shp, 4), air = (SHP_AIR[A.slug] ?? 99) <= 5;
          if (nD != null) { data(`${dn}'s throw box meets ${an}'s catch boxes from ${nD} to ${tD}`); edge(P.thrA, nD, `the near edge of ${dn}'s throw`); }
          if (air) data(`${an}'s ${shp.name} is off the ground from its frame ${SHP_AIR[A.slug]} (measured): no ground throw takes him`);
          if (!techThrow) data(`${dn}'s ground throw isn't on HP: →+HP is his ${sName}`);
          const inReach = tD >= P.thrA && (nD == null || P.thrA >= nD);
          if (techThrow && inReach && !air && hp1At >= 5) return V('R', 'throws', `${dn}'s throw beats the ${shp.name}`, [W.thrToHP, W.thrFirst], { k: 'thrM', at: 5 });
          const why = !techThrow ? `${dn} has no throw on →+HP: the ${shp.name} hits` : air ? `${an} is off the ground: the ${shp.name} hits`
            : !inReach ? `${an} is out of ${dn}'s throw reach: the ${shp.name} hits` : `The ${shp.name} is active before frame 5`;
          return V('M', 'hit', why, [W.thrToHP], hit(hp1At, 'hi'));
        }
        case 'bait': {
          // →+HP on frame 5 is a throw if the walking-back attacker is still in reach: measured with
          // Magneto against Ryu, 135 units (81 dots) apart on frame 5; Zangief's reach (101 dots) threw him there
          const tD = P.thrD;                // he is walking back, not attacking: his standing catch box
          if (!techThrow) data(`${dn}'s ground throw isn't on HP: →+HP is his ${sName}`);
          if (tD != null && techThrow) {
            data(`${dn}'s throw reaches ${tD} dots; the shimmying ${an} is about ${BAIT_AT5} dots away on frame 5 (walk_spd_tbl, from the Magneto vs Ryu measurement)`);
            if (tD >= BAIT_AT5) { return V('R', 'throws', `${dn}'s →+HP throws ${an} as he backs off`, [W.thrFirst, `${dn}'s throw reaches ${tD} dots, past the ${BAIT_AT5} the bait leaves on frame 5 (measured: Zangief throws Magneto on 5).`], { k: 'thrM', at: 5 }); }
          }
          if (!step) return missing('→+HP'); const adv = blockAdv(step); data(`${sName} on block: ${fmt(adv)}`);
          // measured mid-screen (all-pairs tests, Magneto and Ken against Ryu): the attacker's
          // guard stun starts again about 13 frames after the block on 27, and the two pushes leave him
          // about 255 units away when he is free on 71 (Ryu on 77); his s.LP, mashed from the block on, never reached
          // About 153 dots apart once both are free (Magneto vs Ryu: free on 71 against Ryu's 77). The punish
          // hits the stepping punch's recovery, whose hurt boxes reach further forward than its first active
          // frame's: Magneto's s.LP (box 102 dots) hits Ryu on 74 from 264 units, 158 dots (test_wakeup.py,
          // settled from its clip), so the recovery reaches about 56 dots forward. The all-pairs
          // tests' first follow-up walked in instead of pressing on the first free frame and missed it.
          const far = [A.sLP, A.crLP, A.low].filter((m): m is MoveInfo => !!m && m.startup > 0 && m.startup < -adv)
            .sort((x, y) => maxF(y.hit) - maxF(x.hit))[0] ?? null;
          if (far) {
            const ryu = D.slug === 'ryu', recF = ryu ? REC_RYU : Math.max(...step.hurtA.map(b => b.f));
            const r = Math.round(maxF(far.hit) + recF);
            data(`${an}'s ${far.name} reaches ${r} dots into ${dn}'s stepping punch recovery; about ${APART} apart once both are free`);
            if (!(A.id === 44 && ryu)) guess(`the two blocks push ${an} about as far as Magneto from Ryu${ryu ? '' : `, and ${dn}'s recovery reaches as far as his ${sName}'s first active frame`}`);
            const why = `Measured with Magneto against Ryu: the attacker blocks twice (27 and about 40) and ends about 255 units (${APART} dots) away, free 6 frames before ${dn}; the punish must reach ${dn}'s recovery from there. Magneto's s.LP does: it hits Ryu on 74 from 264 units.`;
            if (r < APART) return V('N', 'block', `${sName} blocked: ${dn} ${fmt(adv)}, out of reach`, [why, `${an}'s ${far.name} reaches ${r}.`], none);
            return V('M', 'punished', `${sName} blocked: ${dn} ${fmt(adv)}; the ${far.name} reaches his recovery`, [why, `${an}'s ${far.name} reaches ${r}.`], { k: 'punish', at: A.id === 44 && ryu ? 74 : THR + step.total - 6, blocked: THR + step.startup });
          }
          return punishes(adv) ? V('M', 'punished', `${sName} blocked: ${dn} ${fmt(adv)}`, [`${an}'s ${quick!.name} starts in ${quick!.startup}, inside the ${-adv}-frame lead.`], { k: 'punish', at: THR + step.total - 6, blocked: THR + step.startup }) : V('N', 'block', `${sName} blocked: ${dn} ${fmt(adv)}`, [], none); }
        case 'psy': if (A.id === PSYLOCKE) { guess('Psylocke can\'t be her own assist'); return V('N', 'n/a', 'Psylocke can\'t call herself', [], none); } return V('M', 'hit', 'Holding → is no guard', [W.asst], hit(psyAt, 'hi', 'psy'));
        case 'dashpsy': if (A.id === PSYLOCKE) { guess('Psylocke can\'t be her own assist'); return V('N', 'n/a', 'Psylocke can\'t call herself', [], none); } guess('the dash and jump over put the attacker behind on frame 1');
          // the HP is pressed on 5: a blade on 5 meets its start-up (measured: Anakaris, Cable, Marrow, Sabretooth, Shuma-Gorath, Silver Samurai)
          if (psyAt >= 5) return V('M', 'hit', `The blade comes as the ${sName} starts`, [W.asst, `→ guards the cross-up until HP is pressed on 5; the blade is active on ${psyAt} after ${A.name}'s slam (measured).`], hit(psyAt, 'hi', 'psy'));
          return V('N', 'block', '→ happens to guard the cross-up', [W.asst], blk(psyAt, false, 'psy'));
      }
      break;
    }
    case 'pb': {
      // a two-button LP+HP special takes the press instead of the cr.HP (measured: Zangief's Double Lariat, pressed
      // on 3, hits Magneto on 7, its first 3 frames without hurt or throw boxes)
      const lar = D.rev && isTwoButton(D.rev.input) && /P/.test(D.rev.input) ? D.rev.m : null;
      const ch = lar ?? D.crHP, chAt = ch ? PB_PRESS + ch.startup - 1 : 0;
      const chWhy = lar ? `Nothing was blocked, so LP+HP isn't a push block: it is ${dn}'s ${lar.name} (both punches), pressed on frame ${PB_PRESS} and active on ${chAt} (measured).` : `Nothing was blocked, so LP+HP isn't a push block: in a crouch normals are checked before the dash (act_crouching), so it is ${dn}'s ${ch?.name ?? 'cr.HP'}, pressed on frame ${PB_PRESS} (frame 1's press is lost in the get-up; measured with Ryu) and active on ${chAt}.`;
      /** nothing blocked: A's move m, active from `at` and reaching the crouch or not, against the cr.HP */
      const vsCrHP = (m: MoveInfo | null, nm: string, at: number, reaches: boolean, hurtA: Box[], gap: number | null): Cell => {
        if (!m) return missing(nm); if (!ch) return missing('cr.HP');
        data(`${ch.name} active on ${chAt}; the ${m.name} on ${at}, reaching the crouch: ${reaches}`);
        // frame by frame from the press: the attack's boxes out on each frame against the cr.HP's hurt boxes on that
        // frame (measured: Magneto's s.HP passes over Wolverine's, Bone Wolverine's, Spider-Man's and Zangief's cr.HP
        // start-up, which then hits him; Chun-Li's, Gambit's and Psylocke's s.HP still out on 12 trade with Ryu's)
        if (m.hitK && ch.hurtF?.length && gap != null && at + m.hitK.length > PB_PRESS) {
          let t = 0;
          for (let f = Math.max(at, PB_PRESS); f <= chAt && f - at < m.hitK.length; f++) {
            const out = (m.hitK[f - at] ?? []).map(i => m.hit[i]), hurt = ch.hurtF[Math.min(f - PB_PRESS, ch.hurtF.length - 1)];
            if (out.length && hurt?.length && meets(out, hurt, gap)) { t = f; break; }
          }
          data(`the ${m.name} first reaches the ${ch.name}'s hurt boxes on frame ${t || 'none'} of ${Math.max(at, PB_PRESS)}-${chAt}`);
          // an earlier hit only where the attack reaches the settled crouch too (Morrigan's cr.HP start-up isn't hit
          // by the s.HP that the boxes put in reach on 7: not settled)
          if (t && t < chAt && !reaches) t = 0;
          if (t && t < chAt) return V('M', 'hit', `The ${m.name} hits the ${ch.name}'s start-up`, [chWhy, `An attack's start-up is no guard.`], hit(t, 'cr'));
          if (t === chAt) {
            const r = reachOf(ch.hit, hurtA) >= gap; data(`${ch.name} reaches ${an} at ${gap}: ${r}`);
            return r ? V('N', 'trade', `The ${m.name} and the ${ch.name} trade`, [chWhy], { k: 'trade', at: t, then: t }) : V('M', 'hit', `The ${m.name} hits the ${ch.name} as it becomes active`, [chWhy], hit(t, 'cr'));
          }
          if (at <= chAt) reaches = false;
        }
        if (reaches && at <= chAt) return V('M', 'hit', `The ${m.name} hits the ${ch.name}'s start-up`, [chWhy, `An attack's start-up is no guard.`], hit(at, 'cr'));
        // over the crouch, it can still catch the cr.HP's first picture if it is out on the press frame (measured:
        // Magneto's s.LP passes over Omega Red's crouch and hits his cr.HP's start-up on frame 3)
        if (!reaches && gap != null && at <= PB_PRESS && PB_PRESS < at + m.active) {
          const out = m.hitK ? (m.hitK[PB_PRESS - at] ?? []).map(i => m.hit[i]) : m.hit, r = out.length > 0 && meets(out, ch.hurt0, gap);
          data(`the ${m.name} reaches the ${ch.name}'s first picture on frame ${PB_PRESS}: ${r}`);
          if (r) return V('M', 'hit', `The ${m.name} passes over the crouch and hits the ${ch.name}'s start-up`, [chWhy, `Its first picture stands higher than the crouch, and the ${m.name} is still out on frame ${PB_PRESS}.`], hit(PB_PRESS, 'cr'));
        }
        // measured: Cyclops's, Guile's and Ruby Heart's s.LP leave Ryu's cr.HP (active on 12) blocked, free on 12;
        // Magneto's leaves it hitting (free on 13)
        const free = at - m.startup + 1 + m.total; data(`${an} free after the ${m.name} on ${free}`);
        if (chAt >= free) {
          const rs = gap != null && reachOf(ch.hit, A.stand) >= gap;
          return V('N', rs ? 'block' : 'whiffs', `The ${m.name} passes over; ${an} is free on ${free}${rs ? ` and blocks the ${ch.name}` : `, out of the ${ch.name}'s reach`}`, [chWhy], none);
        }
        const r = gap != null && reachOf(ch.hit, hurtA) >= gap; data(`${ch.name} reaches ${an} at ${gap}: ${r}`);
        // an armoured attacker takes the cr.HP in his start-up and his move goes on: it lands 16 frames after its own
        // first active frame, the hit stop and armor_hit_wait's 6 (measured: Hulk's s.HP, active on 14, on 30;
        // Juggernaut's →+s.HP, on 13, on 29)
        const arA = ARMOUR[A.id];
        if (r && arA && reaches && at > chAt && jugOf(ch) < arA.max) {
          const land = at + 16; data(`${ch.name} adds ${jugOf(ch)} to ${an}'s armour count; it breaks at ${arA.max}`);
          return V('N', 'trade', `Armour takes the ${ch.name}; the ${m.name} lands on ${land}`, [chWhy, `${an} has armour all the time: the ${ch.name} does its damage with no flinch, and his ${m.name} goes on, frozen for the hit stop and 6 more frames (armor_hit_wait), then hits ${dn}.`], { k: 'trade', at: chAt, then: land });
        }
        return r ? V('R', 'cr.HP', reaches ? `The ${ch.name} is out first` : `The ${m.name} passes over; the ${ch.name} hits`, [chWhy], { k: 'hitM', at: chAt, by: 'chp' })
          : V('N', 'whiffs', `The ${m.name} passes over; the ${ch.name} misses`, [chWhy], none);
      };
      const pushIf = (m: MoveInfo | null, nm: string, c: boolean, hurtA: Box[], gap: number | null) => {
        if (!m) return missing(nm);
        data(`${m.name} reaches the crouching guard: ${c}`);
        if (!c) return vsCrHP(m, nm, 1, false, hurtA, gap);
        if (m.guard === 'overhead') return V('M', 'hit', 'The overhead hits the crouch', [W.ovh], hit(1, 'cr'));
        // even: the push alone gains nothing that a follow-up can land on (test_wakeup.py, measured
        // against Magneto's meaty cr.LK and s.HK)
        return V('N', 'push', `Blocks, then push-blocks ${an} away`, ['In guard, LP+HP within 20 frames of a blocked hit is a push block (dash_cancel_ck, act_guard_back).', `The push alone is even: nothing of ${dn}'s lands on ${an} after it (measured with Magneto against Ryu).`], blk(1, true, 'att', 1, true));
      };
      switch (aa) {
        case 'meaty': return pushIf(L, 'low', P.low.c, L?.hurtA ?? [], P.gLow);
        case 'shk': return shkK && shk ? vsCrHP(shk, 's.HK', shkAt, P.shk.cr, shk.hurtA, P.gShk) : pushIf(shk, 's.HK', P.shk.c, shk?.hurtA ?? [], P.gShk);
        case 'slp': return pushIf(slp, 's.LP', P.slp.c, slp?.hurtA ?? [], P.gSlp);
        case 'tjf': case 'tjx':
          if (!jlk) return missing('j.LK'); data(`${jlk.name} guard: ${jlk.guard}`);
          return jlk.guard === 'overhead' || aa === 'tjx' ? V('M', 'hit', aa === 'tjx' ? 'The cross-up: ↙ points at the attacker' : 'The overhead hits the crouch', [W.ovh], hit(1, 'cr'))
            : V('N', 'push', 'Blocks low, then push-blocks', ['The push alone is even (measured with Magneto against Ryu).'], blk(1, true, 'att', 1, true));
        case 'late': return vsCrHP(L, 'low', lateAt, P.low.cr, L?.hurt0 ?? [], P.gLow);
        case 'tje': guess('where the empty jump lands'); return vsCrHP(L, 'low', tjeAt, true, L?.hurt0 ?? [], P.gLow);
        case 'thr4': {
          if (!A.reach) return missing('the throw-reach box'); if (!ch) return missing('cr.HP');
          data(`${ch.name} active on ${chAt}`);
          { const cm = crMiss(false); if (cm) return cm; }
          if (lar && !lar.catchF?.[THR - PB_PRESS]) { data(`${lar.name}: no throw box on frame ${THR}`); return V('R', 'reversal', `The ${lar.name} can't be thrown on ${THR}, and hits`, [chWhy, `On frame ${THR} it has no throw box, so the throw comes out as ${an}'s s.HP.`], { k: 'hitM', at: chAt, by: 'chp' }); }
          if (chAt < THR) { const r = P.thrA != null && reachOf(ch.hit, A.stand) >= P.thrA; data(`${ch.name} reaches ${an} at throw range: ${r}`); if (r) return V('R', 'cr.HP', `The ${ch.name} hits ${an} as he walks in`, [chWhy], { k: 'hitM', at: chAt, by: 'chp' }); }
          // a cr.HP with no catch box on the throw's frame can't be thrown: →+HP comes out as the s.HP (measured:
          // Thanos's cr.HP has none, and Magneto's s.HP hits its start-up on 9)
          if (!lar && shp && Array.isArray(ch.catchF) && ch.catchF.length > THR - PB_PRESS && ch.catchF[THR - PB_PRESS] == null) {
            const at = THR + shp.startup - 1; data(`${ch.name}: no catch box on frame ${THR}; ${an}'s ${shp.name} active on ${at}`);
            const why = [chWhy, `On frame ${THR} the ${ch.name} has no catch box, so the throw can't take ${dn} and →+HP comes out as ${an}'s ${shp.name} (pl_nml_atck_ck), active on ${at}.`];
            if (at < chAt && P.shp.cr) return V('M', 'hit', `Not thrown; the ${shp.name} hits the ${ch.name}'s start-up`, why, hit(at, 'cr'));
          }
          return V('N', 'tech', 'Thrown, but the mash breaks it', [chWhy, W.thrProt, `A fighter starting an attack can be thrown, but ↙ holds back, so an HP pressed in the 4 frames after the throw's freeze breaks it (pl_catch_escape: ← or → with HP or HK). Grabbed on ${THR}, apart on ${THR + (TECH_AFTER_BY[A0.slug] ?? TECH_AFTER)} (measured with Ryu)${THROW_HIT_BY[A0.slug] ? `; ${an}'s throw hits on ${THROW_HIT_BY[A0.slug]}, before it can be broken` : ''}.`], techEv());
        }
        case 'thr1': guess(`the ${shp?.name ?? 's.HP'}'s start-up makes ${dn} crouch-guard first, and the press after the guard is the cr.HP (measured with Ryu)`); return vsCrHP(shp, 's.HP', hp1At, P.shp.cr, shp?.hurtA ?? [], P.thrA);
        case 'bait': {
          if (!ch) return missing('cr.HP');
          const adv = blockAdv(ch, D.id); data(`${ch.name} on block: ${fmt(adv)}`);
          guess(`${an}'s punish doesn't reach after the ${ch.name}'s pushback (measured with Ryu's cr.HP: about 285 units)`);
          return V('N', 'block', `${an} blocks the ${ch.name}, pushed out of reach`, [chWhy, `Blocked, it leaves ${dn} ${fmt(adv)}, but the block pushes ${an} away: nothing of his reaches before ${dn} recovers.`], none);
        }
        case 'psy':
          if (A.id === PSYLOCKE) { guess('Psylocke can\'t be her own assist'); return V('N', 'n/a', 'Psylocke can\'t call herself', [], none); }
          data(`the Psy-Blade reaches the crouching guard's height: ${P.psy.c}`);
          if (P.psy.c && psyAt >= PB_PRESS) { data(`the blade is active on ${psyAt}, the press on ${PB_PRESS}`); return V('M', 'hit', `The blade comes after the press: it hits the ${D.crHP?.name ?? 'cr.HP'}'s start-up`, [W.asst, `Nothing is blocked by frame ${PB_PRESS}, so LP+HP is ${D.name}'s ${D.crHP?.name ?? 'cr.HP'} (an attack's start-up is no guard), and the blade is active on ${psyAt} after ${A.name}'s slam (measured).`], hit(psyAt, 'cr', 'psy')); }
          return P.psy.c ? V('N', 'push', 'Blocks; the push block moves Psylocke', ['A push block moves the fighter whose attack was blocked (dm_at_w).'], blk(psyAt, true, 'psy', psyAt, true)) : V('N', 'whiffs', 'The blade passes over', [], none);
        case 'dashpsy': if (A.id === PSYLOCKE) { guess('Psylocke can\'t be her own assist'); return V('N', 'n/a', 'Psylocke can\'t call herself', [], none); } guess('the dash and jump over put the attacker behind on frame 1'); return V('M', 'hit', 'The cross-up: ↙ points at the attacker', [W.reread, W.asst], hit(psyAt, 'cr', 'psy'));
      }
      break;
    }
    case 'srk': {
      if (A.id === PSYLOCKE && (aa === 'psy' || aa === 'dashpsy')) { guess('Psylocke can\'t be her own assist'); return V('N', 'n/a', 'Psylocke can\'t call herself', [], none); }
      /** what an attack active on frames from..to (or a throw) does to a defender that is
       *  crouching and not guarding (no reversal) */
      const plain = (): Cell => {
        // a refused motion ending on → leaves him walking forward, standing, on frame 1 (measured: Psylocke's and
        // Omega Red's ↓↘→+K, hit on 1 by the s.LP that passes over their crouch; Omega Red's by the walk-in s.HP on 6)
        const up = !tr && !!rev && /→\s*\+/.test(D.rev!.input);
        const W_UP = `The motion ends on →: ${dn} stands on frame 1, walking forward.`;
        if (up) {
          if (aa === 'shk' || aa === 'slp') {
            const m = aa === 'shk' ? shk : slp, r = aa === 'shk' ? P.shk.s : P.slp.s; if (!m) return missing(a);
            data(`${m.name} reaches ${dn} standing: ${r}`);
            if (r) return V('M', 'hit', `No reversal: ${dn} stands, and the ${m.name} hits`, [W.van, W_UP], hit(1, 'hi'));
          }
          if (aa === 'thr1') { if (!shp) return missing('s.HP'); data(`${shp.name} reaches ${dn} standing: ${P.shp.s}`); if (P.shp.s) return V('M', 'hit', `No reversal: ${dn} stands, and the ${shp.name} hits`, [W.van, W_UP, W.thrToHP], hit(hp1At, 'hi')); }
          if (aa === 'tjf' && jlk) return V('M', 'hit', `No reversal: ${dn} stands, and the jump-in hits`, [W.van, W_UP], hit(1, 'hi'));
        }
        switch (aa) {
          case 'bait': return V('N', '—', 'Nothing happens', [W.van], none);
          case 'thr4': return crMiss(false) ?? V('M', 'thrown', `No reversal: thrown on frame ${THR}`, [W.van, W.thrProt], { k: 'thrR', at: THR });
          case 'thr1': if (!shp) return missing('s.HP'); data(`${shp.name} reaches the crouch: ${P.shp.cr}`); return P.shp.cr ? V('M', 'hit', `No reversal: the ${shp.name} hits`, [W.van, W.thrToHP], hit(hp1At, 'cr')) : V('N', 'whiffs', 'No reversal; the normal misses the crouch', [W.van], none);
          case 'meaty': case 'late': case 'tje': {
            if (!L) return missing('low'); const at = aa === 'meaty' ? 1 : aa === 'late' ? lateAt : tjeAt;
            if (aa === 'tje') guess('where the empty jump lands');
            data(`${L.name} reaches the crouch: ${P.low.cr}`); return P.low.cr ? V('M', 'hit', 'No reversal: the low hits', [W.van], hit(at, 'cr')) : V('N', 'whiffs', 'No reversal; the low misses', [W.van], none);
          }
          case 'shk': case 'slp': {
            const m = aa === 'shk' ? shk : slp, r = aa === 'shk' ? P.shk.cr : P.slp.cr; if (!m) return missing(a);
            const ci = aa === 'shk' ? P.shk.ci : P.slp.ci;
            data(`${m.name} reaches the crouch: ${r}; its first picture: ${ci}`);
            if (!r && ci) return V('M', 'hit', `No reversal: the ${m.name} hits the crouch as it starts`, [W.van, `${dn}'s crouch starts on frame 1 with a picture that stands taller than the crouch (animation 3/0), and the ${m.name} reaches it (measured: Amingo's and Dan's).`], hit(1, 'cr'));
            return r ? V('M', 'hit', `No reversal: the ${m.name} hits`, [W.van], hit(aa === 'shk' ? shkAt : 1, 'cr')) : V('N', 'whiffs', `No reversal, but the ${m.name} passes over`, [W.van], none);
          }
          case 'tjf': {
            if (!jlk) return missing('j.LK');
            // the motion ends crouched: Magneto's tri-jump passes over a crouch its box can't get below on frame 1
            const top = Math.max(...D.cGuard.map(b => b.hi)), b1 = tjfBot(Math.min(...jlk.hit.map(b => b.lo)), 1, tjfK(D));
            if (A.id === 44 && (b1 == null || b1 >= top)) { data(`${dn}'s crouch is ${top} dots high`); return V('N', 'whiffs', `No reversal; the ${jlk.name} passes over the crouch`, [W.van, `The ${jlk.name}'s bottom is ${b1} dots up on frame 1, ${dn}'s crouch ${top}.`], none); }
            return V('M', 'hit', 'No reversal: the jump-in hits', [W.van], hit(1, 'cr'));
          }
          case 'tjx':
            // the motion leaves ↘ held; facing the attacker behind, it reads as ↙: a crouching guard
            if (!jlk) return missing('j.LK'); data(`${jlk.name} guard: ${jlk.guard}`);
            // an air normal is an overhead (its hit data's guard), so the crouching guard can't stop it. Past
            // him the kick's box faces away and clips only the front of his turned crouch, from up to F - b
            // dots behind: Magneto's j.HK vs Ryu, 29. Measured: test_wakeup.py's tri-jump (15 dots behind)
            // hits on frame 2, the all-pairs placement (28 units behind on frame 0) on frame 3, 13 damage
            // both; from about 30 at contact it misses by under a dot
            { const x = crossReach(false); if (!x) return missing('j.LK');
              data(`${jlk.name} touches the turned crouch from up to ${x.max} dots behind`);
              if (!x.ok) return V('N', 'whiffs', `No reversal; the ${jlk.name} can't reach behind ${an}`, [W.van, `Past ${dn}, the ${jlk.name} box runs away from him: it touches only from ${x.max} dots behind, inside the 14-dot dead zone.`], none);
              return V('M', 'hit', `No reversal; ↘ reads as a crouching guard, and the ${jlk.name} is an overhead`, [W.van, W.reread, `The ${jlk.name} is an overhead: a crouching guard can't stop it. Its box faces away from ${dn} and reaches the front of his turned crouch from up to ${x.max} dots behind, so the spacing decides it (measured with Magneto's j.HK vs Ryu: hit on frame 2 from 15 dots behind, a miss by under a dot from about 30).`], hit(2, 'cr')); }
          case 'psy': data(`the blade reaches the crouch: ${P.psy.cr}`); if (!P.psy.cr) return V('N', 'whiffs', 'No reversal; the blade passes over', [W.van], none); return V('M', 'hit', 'No reversal: the blade hits', [W.van, W.asst], hit(psyAt, 'cr', 'psy'));
          case 'dashpsy': guess('the dash and jump over put the attacker behind on frame 1'); return V('N', 'block', 'No reversal; ↘ reads as a crouching guard', [W.van, W.reread, W.asst, W.mid], blk(psyAt, true, 'psy'));
        }
        return V('N', '?', '?', [], none);
      };
      const two = !!rev && isTwoButton(D.rev!.input);
      // without True Reversals the press on frame 1 is read as a normal: Zangief's LP+HP is his s.HP (measured:
      // act 20 on frame 1, blocked by the shimmying Magneto on 17; frame 1 is the get-up's last, dm_flag 0, and he
      // is hit from frame 2 standing by the meaty cr.LK, s.LP, s.HK and the tri-jump)
      if (!tr && two && D.sHP && ['meaty', 'shk', 'slp', 'late', 'tjf', 'thr4', 'thr1', 'bait'].includes(aa)) {
        const hp = D.sHP, why = [`Without True Reversals, ${D.rev!.input} on frame 1 is read as ${dn}'s ${hp.name}, not the ${D.rev!.name}: he stands, and frame 1 is still the get-up's last, so he can be hit from frame 2 (measured with Zangief).`];
        data(`${hp.name} pressed on frame 1, active on ${hp.startup}`);
        const vsHP = (m: MoveInfo | null, nm: string, gap: number | null, at = 2) => {
          if (!m) return missing(nm); const r = gap != null && reachOf(m.hit, hp.hurt0) >= gap; data(`${m.name} reaches the ${hp.name}'s start-up at ${gap}: ${r}`);
          return r ? V('M', 'hit', `No reversal: the ${m.name} hits the ${hp.name}'s start-up`, why, hit(at, 'hi')) : V('N', 'whiffs', `No reversal; the ${m.name} misses`, why, none);
        };
        switch (aa) {
          case 'meaty': return vsHP(L, 'low', P.gLow);
          case 'shk': return vsHP(shk, 's.HK', P.gShk, shkK ? shkAt : 2);
          case 'slp': return vsHP(slp, 's.LP', P.gSlp);
          case 'late': return vsHP(L, 'low', P.gLow, lateAt);
          case 'thr1': return vsHP(shp, 's.HP', P.thrA, hp1At);
          case 'tjf': return jlk ? V('M', 'hit', `No reversal: the ${jlk.name} hits the ${hp.name}'s start-up`, why, hit(2, 'hi')) : missing('j.LK');
          case 'thr4': return shp ? V('M', 'hit', `No reversal; still throw-protected on ${THR}, so the throw comes out as ${an}'s ${shp.name} and hits the ${hp.name}'s start-up`, [...why, W.thrProt, W.thrToHP], hit(THR + shp.startup - 1, 'hi')) : missing('s.HP');
          case 'bait': {
            const far = BAIT_AT5 + walk(A.id, true) * 0.6 * Math.max(0, hp.startup - 5), rr = reachOf(hp.hit, A.stand);
            data(`${hp.name} reaches ${Math.round(rr)} dots; the shimmying ${an} is about ${Math.round(far)} dots away on frame ${hp.startup}`);
            if (rr < far) return V('N', 'whiffs', `No reversal; the ${hp.name} misses the shimmying ${an}`, why, none);
            const adv = stunOf(hp) - (hp.total - hp.startup); data(`${hp.name} blocked: ${fmt(adv)} (${stunOf(hp)} frames of guard stun, its record's)`);
            return punishes(adv) ? V('M', 'punished', `No reversal; the ${hp.name} is blocked: ${dn} ${fmt(adv)}`, why, { k: 'punish', at: hp.total - 4, blocked: hp.startup }) : V('N', 'block', `No reversal; the ${hp.name} is blocked: ${dn} ${fmt(adv)}`, why, none);
          }
        }
      }
      const chg = !tr && !!rev && (isCharge(D.rev!.input) || two);
      if (!tr && !chg) return plain();
      // no reversal, but True Reversals brings out the →↓↘ + P special on frame 1: not crouching, not guarding
      if (!rev && tr && D.dpTR && ['slp', 'shk', 'psy', 'dashpsy'].includes(aa)) {
        const sp = D.dpTR, hf = sp.hurtF ?? [], h = (f: number) => hf[Math.min(f - 1, hf.length - 1)] ?? [];
        const WT = `With True Reversals the →↓↘ + LP brings out ${dn}'s ${sp.name} on frame 1. Nothing of it is invincible, and ${dn} neither crouches nor guards (measured: B.B. Hood, Jill, Roll, Sentinel, Spiral, Strider and Tron attack on 1, M. Bison warps).`;
        if (aa === 'slp' || aa === 'shk') {
          const m = aa === 'slp' ? slp : shk, g = aa === 'slp' ? P.gSlp : P.gShk; if (!m) return missing(a);
          const r = g != null && reachOf(m.hit, h(1)) >= g; data(`${m.name} reaches the ${sp.name}'s first picture: ${r}`);
          if (r) return V('M', 'hit', `No reversal: the ${sp.name} comes out, and the ${m.name} hits it`, [WT], hit(1, 'hi'));
        } else {
          if (!psy) return missing('the Psy-Blade');
          const r = vOverlap(psy.hit, h(psyAt)); data(`the Psy-Blade meets the ${sp.name}'s picture on frame ${psyAt}: ${r}`);
          if (r) return V('M', 'hit', `No reversal: the ${sp.name} comes out, and the blade hits it`, [W.asst, WT], hit(psyAt, 'hi', 'psy'));
        }
      }
      if (!rev) { guess(`${dn} has no special starting with frames free of hurt boxes (invincibility set in code is not read)`); const c = plain(); return { ...c, title: c.title.replace('No reversal', 'No invincible reversal'), why: [`No ground special or hyper of ${dn}'s starts without hurt boxes.`], basis, uses }; }
      // o: the frame the special starts on (True Reversals, or a charge kept through the knockdown); a two-button
      // special is read on frame 1 itself, still the get-up's last, and runs from frame 2 (measured: Zangief's
      // Double Lariat, its hurt boxes a frame later than its frame data)
      const o = two ? 2 : 1, s = o + rev.startup - 1, inv = o + rev.inv - 1, end = o - 1 + rev.total, rn = D.rev!.name, WR = tr ? W.tr : isTwoButton(D.rev!.input) ? W.two : W.chg;
      data(`${rn}: starts on frame ${o}, active on ${s}, no hurt or throw box on ${o}–${inv}, ${rev.total} frames${rev.multi ? ' (several animations: timing inferred)' : ''}`);
      if (rev.multi) guess('the reversal is made of several animations');
      if (D.rev!.kind === 'hyper') guess('a hyper: the super flash stops both, not modelled');
      const revReach = (hurt: Box[], gap: number | null) => gap != null && reachOf(rev.hit, hurt) >= gap;
      /** the attack (first active on frame from), gap dots off, reaches the reversal's hurt boxes on frame f with the
       *  hit boxes it has out then (no data: assumed) */
      const hitsRev = (f: number, from: number, atk?: MoveInfo, gap?: number | null) => {
        const h = rev.hurtF?.[f - o]; if (!h || !atk || gap == null) return true;
        const out = atk.hitK ? (atk.hitK[f - from] ?? []).map(i => atk.hit[i]) : atk.hit;
        return h.length > 0 && reachOf(out, h) >= gap;
      };
      /** the reversal against an attack active on frames from..to (atk: the attack, gap dots off; reach: for an
       *  air attack, whether it reaches the reversal on a frame) */
      const vs = (from: number, to: number, hurtA: Box[], gap: number | null, air = false, atk?: MoveInfo, reach?: (f: number) => boolean): Cell => {
        let t = 0; for (let f = Math.max(from, o); f <= to; f++) if (f > inv && (reach ? reach(f) : hitsRev(f, from, atk, gap))) { t = f; break; }
        if (atk || reach) data(`the attack first reaches ${rn}'s hurt boxes on frame ${t || 'none'} of ${Math.max(from, o)}-${to}`);
        if (t && t < s) return V('M', 'hit', `${rn} is hit before it is active`, [WR, `Its hurt boxes come back on frame ${inv + 1}${t > inv + 1 ? `, and the attack reaches them on ${t}` : ''}, while the attack is still active; it is active only on ${s}.`], hit(t, 'cr'));
        if (t && t === s && (air || revReach(hurtA, gap))) return V('N', 'trade', 'Trade', [WR], { k: 'trade', at: s, then: s });
        if (t && t === s) return V('M', 'hit', `${rn} is hit as it becomes active, out of reach`, [WR, `Its hurt boxes are back and the attack reaches them on ${t}, the frame it is first active; its hit box doesn't reach ${an} at this spacing.`], hit(t, 'cr'));
        // the attack whiffs and ends before the reversal is active (`from` is its first active frame): the attacker
        // guards it (measured: Magneto's s.LP ends on 12, before Omega Strike (L), active on 14, and he blocks it on 14)
        if (!t && atk && !air && !reach && from - atk.startup + atk.total < s) {
          data(`${an}'s ${atk.name} ends on ${from - atk.startup + atk.total}, before ${rn} is active on ${s}`);
          return V('M', 'punished', `${an} recovers and blocks; punished`, [WR, `The ${atk.name} misses and ends on frame ${from - atk.startup + atk.total}; ${rn} is active only on ${s}, and ${an} blocks it.`], { k: 'punish', at: end - 4, blocked: s });
        }
        if (!air) { const r = revReach(hurtA, gap); data(`${rn} reaches ${an} at ${gap}: ${r}`); if (!r) return V('M', 'punished', `${rn} goes through but misses; punished`, [WR, `Its hit box doesn't reach ${an} at this spacing.`], { k: 'punish', at: end - 4 }); }
        else guess(`${rn} reaches ${an} in the air`);
        return V('R', 'reversal', `${rn} goes through and hits`, [WR, `No hurt box on frames ${o}–${inv}; active on ${s}.`], { k: 'hitM', at: s, by: 'rev', ...(air ? { air } : {}) });
      };
      switch (aa) {
        case 'meaty': return L ? vs(1, L.active, L.hurtA, P.gLow, false, L) : missing('low');
        case 'shk': return shk ? vs(shkAt, shkAt + shk.active - 1, shk.hurtA, P.gShk, false, shk) : missing('s.HK');
        case 'slp': return slp ? vs(1, slp.active, slp.hurtA, P.gSlp, false, slp) : missing('s.LP');
        case 'late': return L ? vs(lateAt, lateAt + L.active - 1, L.hurt0, P.gLow, false, L) : missing('low');
        case 'tje': if (!L) return missing('low'); guess('where the empty jump lands'); return vs(tjeAt, tjeAt + L.active - 1, L.hurt0, P.gLow, true, L);
        case 'tjf': {
          if (!jlk) return missing('j.LK');
          if (isIOH && A0.ioh && rev.hitK && P.gIoh != null) {
            // the instant overhead rises straight up from frame 1, its air normal active then: the reversal
            // hits on the first frame its hit boxes meet the normal's hurt boxes at the jump's height (each
            // frame's boxes, both x extents)
            const io = A0.ioh, g = P.gIoh;
            const hurtAt = (f: number) => { const h = io.m.hurtF ?? [], k = Math.min(io.at - 1 + f - 1, h.length - 1), up = jumpHeight(A0.id, io.at + f - 1) ?? 0; return (h[k] ?? []).map(b => ({ ...b, lo: b.lo + up, hi: b.hi + up })); };
            let t = 0; for (let f = s; f < s + rev.hitK.length && f < 40; f++) if (meets((rev.hitK[f - s] ?? []).map(i => rev.hit[i]), hurtAt(f), g)) { t = f; break; }
            data(`${rn}'s hit boxes first meet ${an}'s rising jump on frame ${t || 'none'} (${g} dots apart)`);
            const c = vs(1, jlk.active, [], null, true);
            if (c.short === 'reversal' && t > s) return { ...c, title: `${rn} goes through and hits later`, why: [...c.why, `Its first active boxes pass ${an}'s rising ${io.m.name}; it hits on frame ${t}.`], ev: { k: 'hitM', at: t, by: 'rev', air: true } };
            return c;
          }
          if (A.id !== 44) return vs(1, jlk.active, [], null, true);
          // Magneto's tri-jump is timed per defender, so the ↓+LK meets the crouch on frame 1; he lands, and the kick
          // ends, on TJF_LAND less the frames it is sooner (TRI_K_F)
          const k = tjfK(D), land = TJF_LAND - k, jlo = Math.min(...jlk.hit.map(b => b.lo));
          const top = (f: number) => { const h = rev.hurtF?.[f - o]; return h?.length ? Math.max(...h.map(b => b.hi)) : -Infinity; };
          data(`the tri-jump is timed ${k} frame${k === 1 ? '' : 's'} early; ${an} lands on frame ${land}`);
          const c = vs(1, land - 1, [], null, true, undefined, f => !rev.hurtF?.[f - o] || top(f) > (tjfBot(jlo, f, k) ?? Infinity));
          if (c.short !== 'reversal' || s <= land) return c;
          const gs = D.rev!.m ? stunOf(D.rev!.m) : 18, adv = gs - (end - s); data(`${rn} blocked: ${fmt(adv)} (${gs} frames of guard stun${D.rev!.m ? ', its record\'s' : ' assumed'})`);
          const why = [WR, `The ${jlk.name} never reaches ${rn}'s hurt boxes before ${an} lands on frame ${land}; ${rn} is active only on ${s}, and ${an} blocks it on the ground (measured: Magneto blocks Cammy's, Guile's and Spider-Man's).`];
          return punishes(adv) ? V('M', 'punished', `${an} lands and blocks; ${dn} ${fmt(adv)}`, why, { k: 'punish', at: end - 4, blocked: s }) : V('N', 'block', `${an} lands and blocks: ${dn} ${fmt(adv)}`, why, none);
        }
        case 'tjx': if (!jlk) return missing('j.LK'); { const c = vs(1, jlk.active, [], null, true); return { ...c, title: c.title.replace(rn, `${rn} turns to ${an} and`).replace('and goes', 'goes'), why: [`${dn} turns to face ${an}, behind him, as the get-up ends: the special comes out toward him (measured with Ryu's Shoryuken).`, ...c.why] }; }
        case 'thr4':
          // catch_ck needs a catch box on the frame (frame f shows the special's f-th picture: measured, Sonson's
          // Seiten Rengeki has its first on its 5th and is caught on 5, not 4) and dm_flag set (CODE_INV)
          const box4 = (rev.catchF?.[THR - 1] ?? null) != null;
          const up = REV_AIR[rn];
          if (up != null && up <= THR) return V('R', 'reversal', `${rn} is off the ground: no ground throw takes it`, [WR, W.thrProt, `${dn} leaves the ground on frame ${up} (measured): catch_stance_ck refuses a ground throw on an airborne fighter, so the throw input comes out as ${an}'s ${shp?.name ?? 's.HP'}.`], { k: 'hitM', at: s, by: 'rev' });
          // a two-button special is read on frame 1 itself, so frame 1 is still the get-up's last: its
          // nml_catch_ng_timer (4 on every get-up frame) reads 1 on frame 4 (measured: Zangief's Double Lariat,
          // thrown on no frame before 5; its hit lands on 6)
          if (isTwoButton(D.rev!.input)) return V('R', 'reversal', `${rn} is still throw-protected on frame ${THR}`, [WR, W.thrProt, `${rn} is read on frame 1 itself, so frame 1 is still ${dn}'s get-up and its throw protection runs a frame later: it reads 1 on frame ${THR} (measured).`], { k: 'hitM', at: s, by: 'rev' });
          data(`no hurt or throw box through frame ${inv}; a catch box on frame ${THR}: ${box4}`);
          // a reversal first active on frame 4 itself is thrown: the throw is taken before the hit (measured: Morrigan's
          // Shadow Blade and Rogue's Rising Repeating Punches, active on 4, thrown on 4; Ken's and Captain America's,
          // active on 3, hit first)
          if (inv < THR && s >= THR && box4) return V('M', 'thrown', `${rn} can be thrown on frame ${THR}`, [WR, W.thrProt, W.thrFirst], { k: 'thrR', at: THR });
          if (inv < THR && s >= THR) return V('R', 'reversal', `${rn} has nothing to grab on frame ${THR}`, [WR, W.thrProt, `${rn} has no catch box on frame ${THR} (catch_ck): the throw input comes out as ${an}'s ${shp?.name ?? 's.HP'}, and ${rn} is active on ${s}.`], { k: 'hitM', at: s, by: 'rev' });
          return V('R', 'reversal', `${rn} can't be thrown`, [WR, W.thrProt], { k: 'hitM', at: s, by: 'rev' });
        case 'thr1': return shp ? vs(hp1At, hp1At + shp.active - 1, shp.hurtA, P.thrA, false, shp) : missing('s.HP');
        case 'bait': {
          // the bait walks back from frame -5: on the reversal's first active frame he is BAIT_AT5 plus
          // his back walk since frame 5 away. Out of its reach it whiffs, and he punishes the recovery
          // (measured: Ryu's Shoryuken missed the shimmying Ken, Sakura and Chun-Li, who hit him on 15-33;
          // Magneto, slower, blocks it)
          const far = BAIT_AT5 + walk(A.id, true) * 0.6 * Math.max(0, s - 5), rr = reachOf(rev.hit, A.stand);
          data(`${rn} reaches ${Math.round(rr)} dots; the shimmying ${an} is about ${Math.round(far)} dots away on frame ${s}`);
          if (Math.abs(rr - far) < 4) guess(`within a few dots: measured, Ryu's Shoryuken (L) misses Ken and is blocked by Akuma at the same 86 against 87`);
          // reaching by 3 dots or less can't be told from the boxes: measured, Ryu's Shoryuken (L) missed the baiting
          // B.B. Hood, Cammy, Roll and Ryu that its box reaches by 0-3 dots and Dan blocked it 2 dots in, while Akuma,
          // 1 dot out, blocked it
          if (rr >= far && rr - far <= 3) return V('N', '?', `Too close to call: ${rn} reaches ${Math.round(rr)} dots, ${an} about ${Math.round(far)} away`, [WR, `At the edge of its reach the boxes can't settle whether ${rn} meets the shimmying ${an}. Measured: Ryu's Shoryuken (L) misses B.B. Hood, Cammy, Roll and Ryu, whom its box reaches by 0-3 dots; Dan blocks it 2 dots in, Akuma 1 dot out.`], none);
          // Magneto guards from frame 2, as the reversal starts, and stops walking back (measured: act 18 from 2); Mega
          // Man's Mega Uppercut (L, ground) steps him forward (upper_rise 8 dots, upper_step 40 units: 53 units by
          // frame 7) and Magneto blocks it on 12; Hayato's Guren (L) is blocked on 13, its first active frame (measured)
          const bb = A.id === 44 ? BAIT_BLOCK[D.slug] : undefined;
          if (bb) {
            const gs = D.rev!.m ? stunOf(D.rev!.m) : 18, adv = gs - (end - bb); data(`${an} blocks ${rn} on ${bb} (measured): ${fmt(adv)}`);
            if (punishes(adv)) return V('M', 'punished', `Blocked: ${dn} ${fmt(adv)}`, [WR, `${an} guards from frame 2, as ${rn} starts, and blocks it on ${bb} (measured).`], { k: 'punish', at: end - 4, blocked: bb });
          }
          if (rr < far) return V('M', 'punished', `${rn} misses the shimmying ${an}: punished`, [WR, `${an} backs off out of its reach, and is free long before ${dn} lands.`], { k: 'punish', at: end - 4 });
          const gs = D.rev!.m ? stunOf(D.rev!.m) : 18, adv = gs - (end - s); data(`${rn} blocked: ${fmt(adv)} (${gs} frames of guard stun${D.rev!.m ? ', its record\'s' : ' assumed'})`);
          return punishes(adv) ? V('M', 'punished', `Blocked: ${dn} ${fmt(adv)}`, [WR, `The block pushes ${an} away (about 220 units after Ryu's Shoryuken: measured), so he walks in, then his ${quick!.name}.`], { k: 'punish', at: A.id === 44 && D.id === 0 ? 35 : end - 4, blocked: s }) : V('N', 'block', `Blocked: ${dn} ${fmt(adv)}`, [WR], none);
        }
        case 'psy': case 'dashpsy': {
          if (!psy) return missing('the Psy-Blade');
          if (aa === 'dashpsy') {
            // a reversal with hurt boxes before it is active is hit by the blade first (measured: Dan's Kouryuuken on 2)
            // the blade still hits 6 frames from its first active frame (measured: Cyclops on 8 after a blade on 3) and no
            // longer by 14 (Ryu's Shoryuken, invincible to 13, misses it; Akuma and Ken are invincible past it)
            let tb = 0; for (let f = psyAt; f < psyAt + 6; f++) if (f > inv) { tb = f; break; }
            // and on or after the frame it becomes active: it misses the attacker behind, or hits him and is hit
            // all the same (measured: Captain America's on 3, Charlie's on 7, Cyclops's on 8; Cable's Psimitar hits Magneto on 4 and is hit on 5)
            if (tb) return V('M', 'hit', tb < s ? `The blade hits ${rn} before it is active` : tb === s ? `The blade hits ${rn} as it becomes active` : `The blade is still out when ${rn}'s invincibility ends`, [WR, W.asst], hit(tb, 'cr', 'psy'));
            // Ryu's Shoryuken (L) does reach Blackheart behind him: it hits on 9, 15 damage (measured, the all-pairs
            // 'srk vs dashpsy' with his dash 88 units behind on frame 0); Magneto it misses
            const late = D.slug === 'ryu' ? DASHPSY_REV_HIT[A.slug] : undefined;
            if (late) return V('R', 'reversal', `${rn} turns toward ${an} and hits him coming down`, [WR, W.reread, `${dn} faces ${an}, in the air behind, so ${rn} goes toward him; it hits on frame ${late} (measured with Ryu).`], { k: 'hitM', at: late, by: 'rev', air: true });
            guess(`whether ${rn} reaches ${an} in the air behind (measured with Ryu's Shoryuken: it misses both)`);
            return V('N', 'whiffs', `${rn} turns toward ${an} and misses`, [WR, W.reread, `${dn} faces ${an}, in the air behind, so ${rn} goes toward him and away from the blade; ${an} lands far off (about 240 units with Ryu: measured), and nothing punishes it.`], none);
          }
          let t = 0; for (let f = psyAt; f < psyAt + psy.active; f++) if (f > inv) { t = f; break; }
          if (t && t < s) return V('M', 'hit', `The blade hits ${rn} before it is active`, [WR, W.asst], hit(t, 'cr', 'psy'));
          guess(`${rn} reaches Psylocke`);
          if (!(A.id === 44 && D.id === 0)) guess(`${an} answers from afar with something that reaches (Magneto's s.LP blast, measured against Ryu), and ${rn} on Psylocke outdamages it`);
          return V('R', 'trade', `Hits Psylocke; ${an} answers from afar`, [WR, 'The point is free while Psylocke attacks, but far away.', 'Measured with Magneto against Ryu: Magneto\'s s.LP blast hits Ryu on frame 42. A trade the defender wins.'],
            { k: 'hitPsy', at: s, then: end - 4, why: `A trade in ${dn}'s favour: Psylocke loses far more than ${dn} (measured with Magneto against Ryu: 23 against 4).` } as Ev);
        }
      }
      break;
    }
    case 'mash': {
      if (!jab) return missing('cr.LP');
      // normals aren't held over from the get-up. The mash (test_wakeup.py's) presses LP every other
      // frame from -4, so its presses fall on the even frames: the first jab starts on frame 2 (measured:
      // every one of 567 all-pairs mash cells that jabbed). A press on frame 1 itself would
      // start it a frame sooner (sections.tsx, 'The first free frames')
      const s = jab.startup + 1; data(`${jab.name} pressed on frame 2 (the mash presses on even frames), active on ${s}`);
      const jabReach = (hurt: Box[], gap: number | null) => gap != null && reachOf(jab.hit, hurt) >= gap;
      /** the first frame from s to the attack's first active frame `at` on which the jab's boxes then meet the
       *  attacker's boxes then (m's start-up pictures; standing before m starts): 0 if none (measured: Morrigan's
       *  cr.LP reaches Magneto only with its second box, on 7, and his late cr.LK hits her on 6) */
      const jabFirst = (m: MoveInfo, at: number, gap: number | null) => {
        if (gap == null || !jab.hitK) return jabReach(A.stand, gap) ? s : 0;
        const m0 = at - m.startup + 1, hf = m.hurtF ?? [];
        for (let f = s; f <= at && f - s < jab.hitK.length; f++) {
          const out = (jab.hitK[f - s] ?? []).map(i => jab.hit[i]), hurt = f < m0 ? A.stand : hf[Math.min(f - m0, hf.length - 1)] ?? m.hurtA;
          if (out.length && meets(out, hurt, gap)) return f;
        }
        return 0;
      };
      const first = (m: MoveInfo, at: number, crouchReach: boolean, hurtA: Box[], gap: number | null, ci = false): Cell => {
        data(`${m.name} reaches the crouch: ${crouchReach}`);
        if (!crouchReach && ci && at === 1) { data(`${m.name} reaches the crouch's first picture: true`); return V('M', 'hit', `The ${m.name} hits the crouch as it starts`, [`${dn}'s crouch starts on frame 1 with a picture that stands taller than the crouch (animation 3/0), and the ${m.name} reaches it (measured: Amingo's and Dan's).`], hit(1, 'cr')); }
        if (!crouchReach) {
          const r = jabReach(hurtA, gap); data(`${jab.name} reaches ${an} at ${gap}: ${r}`);
          return r ? V('R', 'jab', `Under the ${m.name}, the jab hits`, [`The ${m.name} passes over the crouching ${dn}.`], { k: 'hitM', at: Math.max(s, 1), by: 'jab' }) : V('N', 'whiffs', 'Both miss', [], none);
        }
        if (s < at) {
          const t = jabFirst(m, at, gap); data(`${jab.name} reaches ${an} at ${gap}: first on frame ${t || 'none'} (the attack active on ${at})`);
          if (t && t < at) return V('R', 'jab', 'The jab hits first', [`The jab is active on ${s} and reaches ${an} on ${t}, the attack on ${at}.`], { k: 'hitM', at: t, by: 'jab' });
          if (t === at) return V('N', 'trade', 'Trade', [`The jab reaches ${an} on ${t}, as the attack becomes active.`], { k: 'trade', at, then: at }); return V('M', 'hit', 'The jab is short; the attack hits', [], hit(at, 'cr')); }
        if (s === at) return V('N', 'trade', 'Trade', [], { k: 'trade', at, then: at });
        return V('M', 'hit', 'The attack is active first', ['Normals aren\'t held over from the get-up: the jab must be pressed on frame 1 itself, as a mash does.', `It is active on frame ${s}.`], hit(at, 'cr'));
      };
      switch (aa) {
        case 'meaty': return L ? first(L, 1, P.low.cr, L.hurtA, P.gLow) : missing('low');
        case 'shk': {
          // a ground overhead that meets the crouch late: the jab, frame by frame, against the attacker's hurt boxes
          // where its arc has taken them (measured: the jab hits Anakaris and Charlie on 5; Chun-Li is above it)
          const t = a === 'ovh' && shk && P.gShk != null ? ovhT(() => ({ hurt: D.crouch, gap: P.gShk! })) : 0;
          if (shk && t > 1 && jab.hitK) {
            let j = 0;
            for (let f = s; f < t && f - s < jab.hitK.length; f++) { const out = (jab.hitK[f - s] ?? []).map(i => jab.hit[i]); if (out.length && meets(out, moved(shk.hurtA, f), P.gShk!)) { j = f; break; } }
            data(`the ${shk.name} first meets the crouch on ${t}; the ${jab.name} reaches ${an} on ${j || 'none'}`);
            return j ? V('R', 'jab', `The jab hits ${an} before the ${shk.name} reaches the crouch`, [`The ${shk.name} meets the crouch on ${t}; the jab reaches ${an} on ${j}.`], { k: 'hitM', at: j, by: 'jab' })
              : V('M', 'hit', `The ${shk.name} comes down on the crouch over the jab`, [`The jab doesn't reach ${an}, up in the ${shk.name}, before it meets the crouch on ${t}.`], hit(t, 'cr'));
          }
          return shk ? first(shk, shkAt, P.shk.cr, shk.hurtA, P.gShk, P.shk.ci) : missing('s.HK');
        }
        case 'slp': return slp ? first(slp, 1, P.slp.cr, slp.hurtA, P.gSlp, P.slp.ci) : missing('s.LP');
        case 'late': return L ? first(L, lateAt, P.low.cr, L.hurt0, P.gLow) : missing('low');
        case 'tje': if (!L) return missing('low'); guess(`${an} lands within the jab's reach`); return s < tjeAt ? V('R', 'jab', `The jab hits ${an} as he lands`, [], { k: 'hitM', at: s, by: 'jab' }) : s === tjeAt ? V('N', 'trade', 'Trade', [], { k: 'trade', at: s, then: s }) : V('M', 'hit', 'The landing low is first', [], hit(tjeAt, 'cr'));
        case 'tjf': case 'tjx': if (!jlk) return missing('j.LK'); return s <= 1 ? V('N', 'trade', 'Trade', [], { k: 'trade', at: 1, then: 1 }) : V('M', 'hit', 'The jump-in is active first', [W.ovh], hit(1, 'cr'));
        case 'thr4': {
          if (!A.reach) return missing('the throw-reach box');
          if (s < THR) { const r = jabReach(A.stand, P.thrA); data(`${jab.name} reaches ${an} at throw range: ${r}`); if (r) return V('R', 'jab', `The jab hits ${an} as he walks in`, [], { k: 'hitM', at: s, by: 'jab' }); }
          // a jab with no catch box on the throw's frame can't be thrown: →+HP is the s.HP, and the jab, out first,
          // hits (measured: Thanos's cr.LP has none and hits Magneto on 6)
          if (shp && Array.isArray(jab.catchF) && jab.catchF.length > THR - 2 && jab.catchF[THR - 2] == null) {
            const at = THR + shp.startup - 1, r = jabReach(A.stand, P.thrA); data(`${jab.name}: no catch box on frame ${THR}; it reaches ${an} at throw range: ${r}; ${an}'s ${shp.name} active on ${at}`);
            if (r && s < at) return V('R', 'jab', `Not thrown; the jab hits`, [W.thrProt, `On frame ${THR} the ${jab.name} has no catch box, so the throw can't take ${dn} and →+HP comes out as ${an}'s ${shp.name} (pl_nml_atck_ck), active on ${at}; the jab is active on ${s}.`], { k: 'hitM', at: s, by: 'jab' });
          }
          return V('M', 'thrown', 'Thrown as the jab comes out', [W.thrProt, W.thrFirst], { k: 'thrR', at: THR });
        }
        case 'thr1': return shp ? first(shp, hp1At, P.shp.cr, shp.hurtA, P.thrA) : missing('s.HP');
        case 'bait': {
          // test_wakeup.py: Magneto blocks Ryu's jabs (frame 5), is free on 26, 10 frames before Ryu stops
          // jabbing, and a dash and his cr.LK hit Ryu on 35 (9 damage)
          const r = jabReach(A.stand, BAIT_AT5);
          data(`${jab.name} reaches the shimmying ${an} (about ${BAIT_AT5} dots away on frame 5): ${r}`);
          if (!r) return V('N', 'whiffs', 'The jabs miss', [`${an} backs off out of the jab's reach.`], none);
          if (!L) return V('N', 'block', 'The jabs are blocked', [], none);
          if (!(A.id === 44 && D.id === 0)) guess(`${an} is free while ${dn} still jabs, and something of his reaches the crouching jabber (measured with Magneto: so against Ryu and 22 of 53 others, the rest guard in time)`);
          return V('M', 'punished', `The jabs are blocked; ${an} punishes the crouching jabber`, [`${an} blocks the jab and is free before ${dn} stops jabbing. ${dn} crouches as he jabs, so the follow-up is the quickest normal that reaches a crouch (measured with Magneto against Ryu: free on 26, his cr.LP reaches the crouching Ryu from 222 units and hits on 30 with no dash; the s.LP blast passes over a crouch).`], { k: 'punish', at: 30, blocked: 1 + jab.startup });
        }
        case 'psy': case 'dashpsy':
          if (A.id === PSYLOCKE) { guess('Psylocke can\'t be her own assist'); return V('N', 'n/a', 'Psylocke can\'t call herself', [], none); }
          data(`the blade reaches the crouch: ${P.psy.cr}`);
          if (!P.psy.cr) return V('N', 'whiffs', 'The blade passes over the crouch', [], none);
          if (s < psyAt) { const r = jabReach(A.stand, P.thrA); data(`${jab.name} reaches ${an}: ${r}`); if (r) return V('R', 'jab', 'The jab hits first', [`The jab is active on ${s}, the blade on ${psyAt}.`], { k: 'hitM', at: s, by: 'jab' }); }
          // a jab out with the blade misses Psylocke (measured: Anakaris's, Cable's, Marrow's, Shuma-Gorath's and Silver Samurai's cr.LP on 5 after the slam)
          return V('M', 'hit', s === psyAt ? `The blade hits; the ${jab.name} out with it misses Psylocke` : 'The blade is active first', [W.asst], hit(psyAt, 'cr', 'psy'));
      }
      break;
    }
    case 'roll': {
      // Measured (all-pairs tests, Ken's and Magneto's sweeps on Ryu): ← ↙ ↓ + a button
      // during the sweep's knockdown makes him roll forward as he lands (dm_sweep sets ukemi_flag, as
      // the throws do), with no lying state, while the attacker is still recovering from the sweep.
      // So none of these setups can be in place against it: the cells are not applicable.
      data('he rolls as he lands from the sweep, before the attacker recovers');
      return V('N', 'n/a', 'After a sweep he rolls as he lands: no setup is ready', [W.rollNone, 'These cells follow the all-pairs knockdown: the attacker\'s sweep (for Hulk, Spiral and Blackheart, the launcher, held down). The explorer\'s Magneto vs Ryu knocks down with the air-combo slam, which gives no roll.'], none);
    }
  }
  return V('N', '?', 'Not worked out', [], none); })();
  /** a measured wrapper: a cell it changes is measured */
  const ms = (f: (c: Cell) => Cell) => (c: Cell): Cell => { const r = f(c); return r === c ? c : { ...r, basis: 'measured' }; };
  /** a shot (shkK) already out keeps going when the attacker is hit: a hit on her before it arrives
   *  trades (measured: the jab on 5 and the cr.HP on 12 against B.B. Hood, the shot hits Ryu on 18) */
  const shotTrade = (c: Cell): Cell => {
    // (not a reversal: its invincibility and rise carry him past it, measured: the Shoryuken hits her on 4)
    if (!shkK || aa !== 'shk' || c.ev.k !== 'hitM' || c.ev.by === 'rev' || c.ev.at >= shkAt) return c;
    return V('N', 'trade', `${c.title}; the shot, already out, hits ${dn} on ${shkAt}`, [...c.why, `The ${A.sHK!.name}'s shot is out from frame 1 and keeps going when ${an} is hit: it reaches ${dn} on ${shkAt}.`], { k: 'trade', at: c.ev.at, then: shkAt });
  };
  return measured(shotTrade(ms(escNone)(ms(shkJump)(ms(omegaMag)(ms(shumaShk)(ms(chunFwd)(ms(mashSp)(ms(bhRyu)(ms(bhFiends)(xupPosture(lateTjf(lateOvh(xupMiss(lateHP(res)))))))))))))));
}

/** a whole matrix: every setup of A against every wake-up option of D, with True Reversals off,
 *  and the reversal row again with it on */
/* ---- armour ---- */
/** the characters whose armour is always on: their main routine sets armor_timer = 2 every frame
 *  (Hulk s_pl0d.c pl0d_main, Juggernaut s_pl29.c pl29_main, Sentinel s_pl34.c pl34_main), so
 *  armor_timer_flag stays set (pl_main.c). time: frames with no hit before the count clears
 *  (armor_wait); max: the count that breaks it. Both from armor_tbl (chrdef.c), {50, 60} for
 *  everyone. Zangief, Rogue, Silver Samurai and Jin have armour only during particular moves, and
 *  Mega Man, Roll, Captain America, Sakura and Colossus shield with some moves (armor_guard): none
 *  of those is a wake-up option here */
/** ground overheads that leave the floor (measured, test_wakeup_all.py traces): per frame from frame 1, the
 *  attacker's height above the floor in dots (a_y ÷ 2.142857) and how far he has come toward the defender since
 *  frame 0 (dots), up to the frame it hits a crouching Ryu (the hit stop holds it there) */
/** Magneto's cross-up against postures other than the crouching guard it is timed for (test_wakeup_all.py TRI_DEF,
 *  measured: 'srk vs tjx' with and without True Reversals, 'nj vs tjx'): the frame the j.HK hits, 0 for no contact */
const XUP_POSTURE: Record<string, Record<string, number>> = {
  captain_commando: { srk: 0, nj: 0 }, iron_man: { srk: 4, nj: 0 }, war_machine: { srk: 4, nj: 0 },
};
export const OVH_ARC: Record<string, { up: number[]; x: number[] }> = {
  charlie: { up: [18.9, 18.2, 17.1, 15.4, 13.3, 10.8, 7.7], x: [3, 6, 9, 12, 15, 16, 16] },
  chun_li: { up: [139.5, 136.0, 132.0, 127.5, 122.5, 117.0, 111.0, 104.5, 97.5, 90.0, 82.0, 73.5], x: [2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24] },
};
/** who has armour (armor_timer set in his own code) and its values: armor_tbl (chrdef.c, read by
 *  tools/game_tables.py; pl_dmg.c sets armor_time and armor_max from it) */
const ARMOR_TBL = (GT as unknown as { armor_tbl: [number, number][] }).armor_tbl;
const armour = (id: number, src: string) => ({ time: ARMOR_TBL[id][0], max: ARMOR_TBL[id][1], src });
export const ARMOUR: Record<number, { time: number; max: number; src: string }> = {
  0x0D: armour(0x0D, 's_pl0d.c pl0d_main'),
  0x29: armour(0x29, 's_pl29.c pl29_main'),
  0x34: armour(0x34, 's_pl34.c pl34_main'),
};
/** what one hit adds to the armour's count: its record's jug byte (0x0f; every move of the bundled
 *  profiles carries it). A profile made before the byte was read gets the disc's usual values by
 *  strength (lights 20, heavies 50: 218 and 122 of the normals) */
/** frames between a two-hit move's first hit on armour and its second, beyond the frames between
 *  their boxes: the attacker's hit stop on a hit the armour takes (measured: Magneto's s.HK, second
 *  box 8 frames after the first, lands 12 frames after it on Hulk, Juggernaut and Sentinel) */
const ARMOUR_2ND = 4;
/** frames a hit the armour takes holds up the armoured fighter's own move: the hit stop and armor_hit_wait's 6 more
 *  (measured: the mash's jab, due on 9, comes out on 25 after the tri-jump's ↓+LK on 1, blocked: Hulk, Sentinel;
 *  Juggernaut's on 27. Hulk's s.HP, active on 14, lands on 30 through Ryu's cr.HP) */
const ARMOUR_FREEZE = 16;
export const jugOf = (m: MoveInfo) => m.jug ?? ((m.rec?.level ?? 1) >= 3 ? 50 : 20);
/** the cross-up's air normal: j.HK, or j.LK for a character without one. Storm's j.HK (9 frames) has to be pressed before
 *  she is past him, so it runs away from him; her j.LK (4) can wait until she is, and an air normal pressed there turns her to him (measured) */
export const crossMove = (A: Profile) => A.slug === 'storm' ? A.jLK : A.jHK ?? A.jLK;
/** the move each option attacks with */
function optionMove(a: string, A: Profile, psy: MoveInfo | null): MoveInfo | null {
  switch (a) {
    case 'meaty': case 'late': case 'tje': return A.low;
    case 'shk': return A.sHK; case 'crhp': return A.crHP; case 'slp': return A.sLP; case 'ovh': return A.ovh; case 'ioh': return A.ioh?.m ?? null;
    case 'tjf': return A.jLK; case 'tjx': return crossMove(A); case 'thr1': case 'thr4': return A.sHP;
    case 'psy': case 'dashpsy': return psy;
  }
  return null;
}
/** a hit on an armoured defender (pl_damage, pl_dmg.c): after the guard check, a hit on the ground
 *  outside hitstun (armor_ck: routine_1 PL_NORM, not in the air, not down) adds its jug to the count;
 *  under the limit the armour takes it: the damage and the hit mark, no hitstun, a 5-frame slide
 *  back (armor_back_set) and 6 more frames of hit stop than the attacker (armor_hit_wait). Then
 *  what the defender was doing goes on. A pre-jump frame counts as standing (act_jump) */
/** m: the attack, where it isn't one of the matrix's own options (ownsets.ts) */
export function armoured(c: Cell, A: Profile, D: Profile, psy: MoveInfo | null, own?: MoveInfo | null): Cell {
  const ar = ARMOUR[D.id], ev = c.ev;
  if (!ar || ev.k !== 'hitR' || ev.how === 'air' || c.d === 'tag') return c;
  const m = own ?? (ev.by === 'psy' ? psy : optionMove(c.a, A, psy)); if (!m) return c;
  const j = jugOf(m), dn = D.name, an = A.name;
  const uses = [...c.uses, `${m.name} adds ${j}${m.jug == null ? ' (by its strength: the bundled profile has no jug)' : ''} to ${dn}'s armour count; it breaks at ${ar.max}`];
  if (j >= ar.max) return { ...c, why: [...c.why, `${dn}'s armour doesn't take it: ${m.name} adds ${j}, at or over the ${ar.max} that breaks it.`], uses };
  const W0 = `${dn} has armour all the time (${ar.src} refreshes armor_timer every frame): a hit on the ground, outside hitstun, is taken while the count stays under ${ar.max} (armor_ck, pl_dmg.c).`;
  const W1 = `The ${m.name} still does its damage, with no hitstun: ${dn} slides back for 5 frames and freezes 6 frames longer than ${an} (armor_hit_wait), then carries on.`;
  const at = ev.at, base = { ...c, short: 'armour', uses, basis: c.basis === 'inferred' ? 'inferred' as Basis : 'rule' as Basis };
  const arm = (o: Partial<Extract<Ev, { k: 'arm' }>> = {}): Ev => ({ k: 'arm', at, how: ev.how as 'hi' | 'lo' | 'cr', by: ev.by, ...o });
  // a second hit of the same move (a later box after a gap: Magneto's s.HK, 6 active frames, 2 empty,
  // then a second box) adds its jug again: two heavies make 100, past the limit, so the second breaks
  // the armour and hits whatever the defender was doing. It lands ARMOUR_2ND frames after its place
  // in the move (measured: Magneto's s.HK on Hulk, Juggernaut and Sentinel, second hit on 13 in every
  // option they took; other moves' frame inferred from it)
  const k2 = m.hitK ? m.hitK.findIndex((g, k) => k > 0 && g.length > 0 && !m.hitK![k - 1].length && m.hitK!.slice(0, k).some(x => x.length)) : -1;
  if (k2 > 0 && 2 * j >= ar.max) {
    const f2 = at + k2 + ARMOUR_2ND;
    return { ...c, short: 'armour', side: 'M', basis: A.id === 44 ? 'rule' : 'inferred', uses: [...uses, `${m.name}'s second hit: active frame ${k2 + 1}, landing on ${f2}`],
      title: `Armour takes the first ${m.name} hit; the second breaks it`,
      why: [W0, W1, `The ${m.name} hits twice: each adds ${j}, ${2 * j} in all, at or over the ${ar.max} that breaks the armour. The second hit lands on frame ${f2}, before anything ${dn} started can beat it${A.id === 44 ? ' (measured)' : ''}.`],
      ev: arm({ brk: f2 }) };
  }
  // the attacker's last frame of the move: it is active from the hit (the first active frame, for these setups),
  // held up by his own hit stop, the armour's freeze less armor_hit_wait's 6 (measured: the mash's jab, frozen to
  // 25, hits Magneto after his late cr.LK on Hulk and Sentinel, 27 on Juggernaut)
  // an air attack ends with the landing: the tri-jump's (THEN_LOW, measured with Magneto) and the hit stop (measured:
  // the jab, frozen to 25, is blocked after the j.LK on Hulk and Sentinel)
  const land = c.a === 'tjf' || c.a === 'tjx' ? THEN_LOW[c.a]?.free : undefined;
  const attEnd = (land ?? at - 1 + (m.total - m.startup + 1)) + ARMOUR_FREEZE - 6;
  /** the defender's attack, active on `s` without the hit: ARMOUR_FREEZE frames late if the hit came first */
  const back = (dm: MoveInfo | null, s: number, by: 'jab' | 'step' | 'rev'): Cell | null => {
    if (!dm) return null;
    const s2 = s > at ? s + ARMOUR_FREEZE : at + 1 + ARMOUR_FREEZE;
    if (ev.by === 'psy') return { ...base, side: 'N', title: `Armour takes the blade; ${an} is free to block the ${dm.name}`, why: [W0, W1, `The ${dm.name} comes out on frame ${s2}; ${an}, the point, isn't attacking.`], ev: arm() };
    // a crouching attack recovers crouching: a move whose boxes are all above that passes over (measured:
    // Sentinel's s.HP, 89-119 dots up, over Magneto in his cr.HP)
    if (s2 <= attEnd && m.input?.stick === 2 && dm.hit.length && !vOverlap(dm.hit, [...A.crouch, ...m.hurt0]))
      return { ...base, side: 'N', title: `Armour takes the ${m.name}; the ${dm.name} passes over ${an}`, why: [W0, W1, `The ${dm.name} is active on frame ${s2}, above ${an}, still crouching in the ${m.name}.`], uses: [...uses, `${dm.name}'s boxes meet ${an}'s crouch in height: false`], ev: arm() };
    if (s2 > attEnd) return { ...base, side: 'N', title: `Armour takes the ${m.name}; ${an} recovers before the ${dm.name}`, why: [W0, W1, `The ${dm.name} is active on frame ${s2}; ${an}'s ${m.name} ends on ${attEnd}.`], ev: arm() };
    return { ...base, side: 'R', basis: 'inferred', title: `Armour takes the ${m.name}; the ${dm.name} hits back`, why: [W0, W1, `The ${dm.name} is active on frame ${s2}, while the ${m.name} recovers (to frame ${attEnd}). Its reach after the slide is assumed.`], ev: arm({ back: { at: s2, by } }) };
  };
  let out: Cell | null = null;
  switch (c.d) {
    case 'ub': case 'nj': case 'fj': out = { ...base, side: 'R', title: `Armour takes the ${m.name}; the jump goes on`, why: [W0, W1, 'A pre-jump frame counts as standing (act_jump), so the armour takes it and the jump carries on, 6 frames late.'], ev: arm({ jump: true }) }; break;
    case 'mash': out = back(D.crLP, (D.crLP?.startup ?? 0) + 1, 'jab'); break;
    case 'tech': out = back(D.stepHP, 5 + (D.stepHP?.startup ?? 1) - 1, 'step'); break;
    case 'srk': if (D.rev && (c.tr || isCharge(D.rev.input) || isTwoButton(D.rev.input))) out = back(D.rev.m, D.rev.m.startup, 'rev'); break;
  }
  return out ?? { ...base, side: 'N', title: `Armour takes the ${m.name}: damage, no flinch`, why: [W0, W1], ev: arm() };
}

/** The follow-up after a standing block, test_wakeup.py's swept rule (measured with Magneto against
 *  Ryu): blocking the tri-jump's air attack or the assist standing leaves the attacker free first,
 *  and his low hits the guard that still stands. Magneto lands from the tri-jump j.LK on 12 (cr.LK
 *  on 15), is free on 16 after the blocked cross-up (cr.LK on 19), and dashes in under the Psy-Blade
 *  from frame 3 (cr.LK on 28). Other attackers: the same landing frames, their own low (inferred). */
const THEN_LOW: Record<string, { free: number; text: (an: string) => string; mag: number }> = {
  tjf: { free: 12, mag: 15, text: an => `Blocked high; ${an} lands first and goes low` },
  tjx: { free: 16, mag: 19, text: an => `Blocked the cross-up; ${an} goes low` },
  psy: { free: 25, mag: 28, text: an => `Blocks the assist; ${an} dashes in low` },
};
function thenLow(c: Cell, A: Profile, D: Profile, P: Pair): Cell {
  const ev = c.ev, rule = THEN_LOW[c.a], L = A.low;
  if (c.side === 'N' && !(ev as { why?: string }).why) {
    // why a side that is ahead gains nothing: test_wakeup.py's follow-up sweep (Magneto against Ryu,
    // measured), carried as ev.why as the explorer does
    const an = A.name, dn = D.name, ref = A.id === 44 && D.id === 0 ? '(measured)' : '(measured with Magneto against Ryu)';
    let why: string | null = null;
    if (ev.k === 'blk' && ['shk', 'crhp', 'ovh', 'thr1', 'thr4'].includes(c.a))
      why = `${dn} is ahead, but ${an} is about 217–255 units away: nothing of ${dn}'s reaches him before he is free, and a walk-up throw comes long after ${ref}.`;
    else if (ev.k === 'blk' && c.a === 'psy' && (ev.crouch || ev.pb))
      why = `${an} is ahead, but ${dn} is crouch-guarding: his lows are blocked and no overhead of his is fast enough ${ref}.`;
    else if (ev.k === 'blk' && (c.a === 'dashpsy' || (c.a === 'meaty' && ev.pb)))
      why = `${an} is ahead, but nothing he has reaches ${dn} in time ${ref}.`;
    else if (c.a === 'bait' && c.d === 'pb')
      why = `${an} is ahead, but the push leaves him about 285 units away: nothing of his reaches ${ref}.`;
    if (why) c = { ...c, ev: { ...ev, why } as Ev };
  }
  if (c.a === 'slp' && c.side === 'N' && ev.k === 'blk' && !ev.crouch && !ev.pb && L && P.low.s && A.sLP && (c.d === 'sg' || c.d === 'ub')) {
    // a blocked s.LP leaves the attacker ahead (Magneto +2, measured): his low, pressed as soon as he
    // can, is active on frame 21, inside Ryu's guard stun, and beats the standing guard (5 damage).
    // Against up-back it must come before the jump leaves the ground (Ryu's on 23: measured)
    const adv = blockAdv(A.sLP, A.id), mag = A.id === 44 && D.id === 0;
    const then = mag ? 21 : 19 + L.startup, jumpAt = 19 + adv + D.preJump - 2;
    if (adv > 0 && (c.d === 'sg' || then < jumpAt)) {
      const uses = [...c.uses, `${A.sLP.name} blocked: ${A.name} ${adv > 0 ? '+' : ''}${adv}; ${L.name} (low, start-up ${L.startup}) reaches the standing guard`];
      if (!mag) uses.push(`the low's frame from Magneto's (measured against Ryu): 19 + its start-up${c.d === 'ub' ? `; ${D.name}'s jump leaves the ground about frame ${jumpAt}` : ''}`);
      return { ...c, side: 'M', short: 'blocked, then low', basis: mag ? c.basis : 'inferred', uses,
        title: c.d === 'ub' ? `Guards standing; ${A.name} goes low before the jump` : `Blocked standing: ${adv > 0 ? '+' : ''}${adv}, then low`,
        why: [...c.why, `${A.name} is ${adv} frames ahead: his ${L.name}, a low, is active on frame ${then}, inside ${D.name}'s guard stun${mag ? ' (measured)' : ''}.`],
        ev: { ...ev, then } };
    }
  }
  if (!rule || c.side !== 'N' || ev.k !== 'blk' || ev.crouch || ev.pb || !L || !P.low.s) return c;
  const mag = A.id === 44 && D.id === 0, then = mag ? rule.mag : rule.free + L.startup + 1;
  const uses = [...c.uses, `${L.name} (low, start-up ${L.startup}) reaches ${D.name}'s standing guard: true`];
  if (!mag) uses.push(`${A.name} is free first by Magneto's margin (${c.a === 'psy' ? 'a forward dash under the Psy-Blade' : 'the tri-jump\'s landing'}), measured only with Magneto against Ryu`);
  return {
    ...c, side: 'M', short: 'blocked, then low', title: rule.text(A.name), uses, basis: mag ? c.basis : 'inferred',
    why: [...c.why, `${A.name} is free while ${D.name} still guards standing: his ${L.name}, a low, hits on frame ${then}${mag ? ' (measured)' : ''}.`],
    ev: { ...ev, then },
  };
}

/** measured in the game where the matrix's verdict wasn't enough (tests/autotest/wakeup_measured.json,
 *  from the all-pairs tests' records): a side free first that punished (the cell becomes its gain), or
 *  the measured why of a lead that can't be used. Keyed "attacker|defender", then "a|d|tr" (tr 0/1). */
export type Measured = Record<string, Record<string, { side: Side; short: string; ev: Ev }>>;
export function withMeasured(m: ReturnType<typeof matrixOf>, measured: Measured | null | undefined) {
  const mine = measured?.[`${m.attacker}|${m.defender}`];
  if (!mine) return m;
  return { ...m, cells: m.cells.map(c => {
    const x = mine[`${c.a}|${c.d}|${c.tr ? 1 : 0}`];
    if (!x) return c;
    const changed = x.side !== c.side;
    const why = (x.ev as any).why as string | undefined;
    return { ...c, side: x.side, short: x.short, ev: x.ev, basis: changed ? 'measured' as Basis : c.basis,
      why: why ? [...c.why, why] : c.why };
  }) };
}
export function matrixOf(A: Profile, D: Profile, psy: MoveInfo | null) {
  const P = pairOf(A, D, psy), cells: Cell[] = [], { has, lacks } = optionsOf(A, D);
  const defences = defencesOf(D);
  for (const tr of [false, true]) for (const { id: d } of defences) for (const o of has) {
    if (tr && !TR_ROWS.has(d)) continue;
    const c = isUp(d) ? upCell(o.id, d, A, D, cells.find(x => x.a === o.id && x.d === 'nj' && !x.tr)) : thenLow(armoured(judgeAll(o.id, d, tr, A, D, psy, P), A, D, psy), A, D, P);
    cells.push(o.kd ? { ...c, kd: o.kd } : c);
  }
  return { attacker: A.slug, defender: D.slug, pair: P, attacks: has, lacks, defences, dLacks: [] as Lack[], cells };
}

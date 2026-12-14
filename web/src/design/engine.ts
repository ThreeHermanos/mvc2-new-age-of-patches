/* The wake-up explorer's rules. Ryu has been knocked down; Magneto has an option ready for Ryu's
   first free frame (frame 1). Every pair of options is settled here from the game's own rules
   (the decompilation: guard, throw, get-up and command code) and the frame data (frames.ts), and
   scripted as a short scene for the Duel canvas. Times are game frames counted from Ryu's first
   free frame: 1 is the first frame he can act, 0 the last frame of his get-up. */
import type { Actor, Scene, Seg, Spark } from './Duel';
import { CAPTAIN_COMMANDO, MAGNETO, PSYLOCKE, RYU, type Loaded, type MoveData, type MoveKey } from './frames';
import CALL from './wakeup_call.json';

/** bad: a mistake (a late or mistimed option), grouped apart at the matrix's right */
export interface Option { id: string; name: string; short: string; desc: string; bad?: boolean }
export type Side = 'R' | 'M' | 'N';
export type SpanKind = 'su' | 'ac' | 're' | 'iv' | 'gu' | 'ai' | 'wk';
export interface Span { a: number; b: number; k: SpanKind; t: string }
export interface Row { label: string; spans: Span[] }
type Moves = Record<MoveKey, MoveData>;

export const ATTACKS: Option[] = [
  { id: 'meaty', name: 'Meaty cr.LK', short: 'cr.LK', desc: 'Magneto stands just outside throw reach and times his crouching LK (a low) to be active on Ryu\'s frame 1.' },
  { id: 'shk', name: 'Meaty s.HK (a mid)', short: 's.HK', desc: 'Magneto stands where he does for the cr.LK and times his standing HK to be active on frame 1. It is guarded high or low, and its hit box spans 54 to 134 dots up: it reaches Ryu standing, crouching or jumping.' },
  { id: 'slp', name: 'Meaty s.LP (hits high)', short: 's.LP', desc: 'The same, with his standing LP. It is guarded high or low too, but its hit box sits 88 to 102 dots up, over a crouching Ryu (whose boxes stop at 68): it hits him standing or jumping and passes over a crouch.' },
  { id: 'tjf', name: 'Tri-jump j.LK, in front', short: 'TJ front', desc: 'Super jump, air dash down-forward, j.LK (an overhead) that hits on frame 1 and lands in front of Ryu.' },
  { id: 'tjx', name: 'Tri-jump j.HK, cross-up', short: 'TJ cross', desc: 'A super jump forward and an air dash down-forward carry Magneto over Ryu: he is more than 14 dots behind Ryu before Ryu\'s frame 1 runs, and his j.HK, which reaches a little behind him, hits on frame 1. Any less far and Ryu\'s frame 1 still sees him in front (Ryu moves before Magneto that frame), so it is an ordinary jump-in.' },
  { id: 'thr4', name: 'Throw on frame 4', short: 'Throw f4', desc: 'Magneto walks up and presses →+HP on frame 4, the first frame Ryu can be thrown.' },
  { id: 'bait', name: 'Wait and block', short: 'Bait', desc: 'Magneto stands just outside throw reach and does nothing: he blocks whatever Ryu does and punishes it. A shimmy (walking in as if to throw, then back out to punish a throw-break attempt, from games like Street Fighter III) comes to the same thing here: Ryu commits to his wake-up blind, during the get-up, so the walk-in changes nothing, and in MvC2 a throw-break press that finds no throw is the same stepping punch this blocks.' },
  { id: 'psy', name: 'Psylocke α assist alone', short: 'Assist', desc: 'Magneto calls Psylocke\'s Psy-Blade (a mid) as he lands from the slam and walks back himself. Called on his first frame back on the ground, the blade is active on frame 2: from this knockdown it can\'t be on frame 1 (measured).' },
  { id: 'dashpsy', name: 'Dash, assist, jump over', short: 'Dash+A', desc: 'Magneto dashes in calling Psylocke, then jumps over Ryu without attacking. On frame 1 he is in the air behind Ryu while the Psy-Blade (a mid) hits from the front: "back" is measured from Magneto, so the guard that blocks the blade is toward the assist.' },
  { id: 'late', bad: true, name: 'Mistimed meaty: nothing until frame 5', short: 'Late f5', desc: 'Magneto, at the meaty spacing, gets the timing wrong: he does nothing on frames 1 to 4 and presses his cr.LK on frame 5, so it is active on frame 6. Those 4 frames are Ryu\'s: a jab, a reversal or a jump gets in first, and guarding still has to be low.' },
  { id: 'thr1', bad: true, name: 'Throw on frame 1 (option select)', short: 'Throw f1', desc: 'Magneto presses →+HP on frame 1. No throw comes out: Ryu can\'t be thrown until frame 4, and a throw input that finds nothing to throw is the button\'s normal, so Magneto does his standing HP. If Ryu had been throwable it would have been a throw: one input, two outcomes.' },
];

export const DEFENCES: Option[] = [
  { id: 'sg', name: 'Hold ← (stand guard)', short: '← guard', desc: 'Hold back, away from Magneto. It is a standing guard once one of Magneto\'s attacks is out, a walk back until then.' },
  { id: 'cg', name: 'Hold ↙ (crouch guard)', short: '↙ guard', desc: 'Hold down-back: a crouching guard once an attack is out, a crouch until then.' },
  { id: 'xg', name: 'Hold → (guard the cross-up)', short: '→ guard', desc: 'Hold toward the side Magneto started on: the guard for a Magneto who lands behind, a walk toward him otherwise.' },
  { id: 'ub', name: 'Hold ↖ (guard or jump back)', short: '↖ OS', desc: 'An option select: with an attack out the guard check comes first and Ryu blocks standing, so he never gets the jump\'s low-proof start and a meaty low hits him; with none he jumps back, and on his 4 pre-jump frames an attack still turns the jump into a guard.' },
  { id: 'nj', name: 'Jump straight up', short: '↑ jump', desc: 'Hold up. The jump starts on frame 1 and takes 4 frames to leave the ground, but from its first frame Ryu has the jump\'s hurt box, which doesn\'t reach the floor: lows pass under him. Highs, mids and throws can still get him on the ground frames.' },
  { id: 'fj', name: 'Jump forward', short: '↗ jump', desc: 'Hold up-forward: the same low-proof jump start as ↑, carrying Ryu toward and over Magneto. Up-back is not the same: with an attack out it is a standing guard first (the ↖ row).' },
  { id: 'tech', name: 'Hold →, mash HP (tech)', short: '→+HP', desc: 'Hold forward and mash HP from frame 5 to 29, the way players tech: that covers the latest throw (frame 5) and its break window (a break registers by 27). Then stop and hold back to guard. If Magneto has thrown Ryu, a press in the 4 frames after the throw\'s 10-frame freeze breaks it; if not, the press is Ryu\'s own throw when Magneto is in reach, else his stepping punch.' },
  { id: 'pb', name: 'Hold ↙, press LP+HP (push block)', short: '↙ PP', desc: 'With an attack out on frame 1 Ryu crouch-guards, and LP+HP during the blockstun is a push block. With none he only crouches, and in a crouch LP+HP is his cr.HP (normals are checked before the dash there), not a back dash (measured).' },
  { id: 'srk', name: 'Shoryuken', short: 'DP', desc: 'Ryu enters →↓↘ + LP while getting up. With True Reversals it comes out on frame 1. In the original game the press during the get-up is refused; the earliest a special can come out is frame 2, pressed on exactly that frame.' },
  { id: 'mash', name: 'Mash cr.LP', short: 'Mash', desc: 'Hold ↓ and press LP again and again from before frame 1. Normals are never held over from the get-up, and a press on frame 1 itself is lost, so the first jab starts on frame 2 (measured).' },
  { id: 'roll', name: 'Roll attempt (no roll after a slam)', short: 'Roll?', desc: 'Enter ← ↙ ↓ + a button while knocked down, the forward roll\'s input. The roll check (sjump_ukemi_ck) needs ukemi_flag, which a throw sets and so does a sweep\'s hit reaction: after a sweep Ryu rolls about 500 units forward straight from the hit, never lying down (measured in the all-pairs tests). An air hit\'s slam, like this one, doesn\'t set it, so the input does nothing: Ryu rises as usual and stands on frame 1, holding nothing, so every setup lands as it would on a Ryu who does nothing (measured).' },
];

/** what happens between them, from Ryu's side; `why`: the measured reason a cell's verdict
 *  stands although the frame advantage afterwards points the other way (or anywhere, when even) */
type Ev = { why?: string } & (
  | { k: 'hitR'; at: number; how: 'hi' | 'lo' | 'cr' | 'air'; by: 'mag' | 'psy'; pre?: number }
  | { k: 'blk'; at: number; from: number; crouch: boolean; by: 'mag' | 'psy'; more?: number; pb?: boolean; then?: number }
  | { k: 'thrR'; at: number }
  | { k: 'tech'; at: number }
  | { k: 'thrM'; at: number }
  | { k: 'hitM'; at: number; air?: boolean; by: 'srk' | 'jab' | 'chp' | 'cap' | 'step' }
  | { k: 'hitPsy'; at: number; then: number }
  | { k: 'trade'; at: number; then: number }
  | { k: 'punish'; at: number; blocked?: number }
  | { k: 'esc' }
  | { k: 'race'; at: number }
  | { k: 'none' });

/** cap: with Ryu's assist call, what Captain Commando's Corridor did (measured, wakeup_call.json) */
export type CapFate = 'leave' | 'hit' | 'block' | 'whiff';
interface Verdict { side: Side; short: string; title: string; why: string[]; ev: Ev; cap?: CapFate }

export interface Outcome extends Verdict { rows: Row[]; plan: Plan }

/* ---------- the rules, in words: each line cites the code that does it ---------- */
const W = {
  prox: 'Ryu only guards once one of Magneto\'s side\'s attacks is out (proximity guard: pl_guard_req_ck asks em_atck_out_ck, which looks for any attacking frame in the last frame\'s hit list). Holding back with nothing out is a walk.',
  proxOn: 'The attack\'s frames are flagged as an attack from its first start-up frame (cg_atck_flag 0x80), so Ryu is already guarding on the frame it becomes active.',
  low: 'A low (guard type 4) is only blocked crouching with down held (guard_ck).',
  ovh: 'An overhead (guard type 2) is only blocked standing (guard_ck).',
  mid: 'A mid is blocked standing or crouching.',
  noDir: 'guard_ck never asks where the attack comes from, only how Ryu stands: the direction matters only for whether his stick counts as "back".',
  cross: 'Magneto is more than 14 dots behind Ryu before Ryu\'s frame 1 runs (Ryu moves first that frame, so where Magneto goes on frame 1 itself is too late): Ryu turns to face him as the get-up ends (pl_turn_ck\'s DOT_X(14)), and back is now the other way: Ryu has to hold toward where Magneto started (measured).',
  thrProt: 'Ryu can\'t be thrown during the get-up (catch_ng_timer each frame) nor on his first 3 free frames (nml_catch_ng_timer counts 3, 2, 1), so frame 4 is the first throwable one, if Ryu\'s side moves first that frame (the order swaps every frame, pl_list_set); else frame 5. The tests line it up so Ryu moves first on frame 4 (measured).',
  thrGuard: 'A fighter in guard can\'t be thrown (catch_ck refuses N_GUARD), but with no attack out Ryu isn\'t guarding: he is walking or crouching, and can be thrown.',
  thrFirst: 'Throws are settled in the fighters\' own moves, before the frame\'s hit check (play_move: all_work_move, then hit_ck0), so a throw on a frame beats an attack that becomes active on that frame.',
  thrToHP: 'So Magneto\'s throw doesn\'t happen: catch_ck finds nothing it may throw, and a throw input that fails is not lost but comes out as the button\'s normal (pl_nml_atck_ck), here Magneto\'s standing HP.',
  tech: 'The thrower freezes for 10 frames as he grabs (hit_stop = 10); then, for 4 frames, ← or → held with HP or HK pressed breaks the throw (pl_catch_escape). Both are knocked apart.',
  jumpGround: 'A jump spends its first 4 frames on the ground (the pre-jump: act_jump keeps STANCE_STAND while the frame\'s cg_type is set), so Ryu can still be thrown, and hit by anything that reaches his jump\'s hurt box, until frame 5.',
  jumpLow: 'From the jump\'s first frame Ryu\'s hurt box is the jump\'s: one box 30 to 90 dots above the floor (the frame\'s box set 6), where standing his lowest box reaches the floor. Magneto\'s cr.LK hit box spans 0 to 16 dots up, so it passes under him.',
  jumpF1: 'Up held as the get-up ends starts the jump on frame 1 itself (pl_stand_ret, then the second pass that frame), so the jump\'s box is in place before frame 1\'s hit check.',
  jumpHigh: 'The j.LK comes down from above and reaches the jump\'s box: only lows are crushed.',
  ubNoCrush: 'With ↖ and an attack out, pl_stand_ret\'s guard check (back held) comes before the jump, so Ryu stands guarding instead of jumping, and a standing guard loses to a low. ↑ and ↗ hold no back, so they jump.',
  jumpGuard: 'During the pre-jump the guard check still runs, so an attack that comes out then turns ↖ into a standing guard.',
  guardFirst: 'The standing checks run in the order super jump, dash, attacks, guard, turn, jump, crouch, walk: with an attack out, ↖ is a guard before it is a jump.',
  pbIn: 'In guard, LP+HP goes to dash_cancel_ck: within 20 frames of a blocked hit (guard_back_flag) it is a push block, which pushes the attacker back about 212 dots over 27 frames (act_guard_back).',
  pbDash: '↙ makes Ryu crouch on frame 1, or crouch-guard if an attack is out (proximity guard). In a crouch the game checks normals before the dash (act_crouching), so LP+HP is his cr.HP, not a back dash; only in guard does LP+HP go to dash_cancel_ck and push-block. Measured: the press on frame 1 is lost in the get-up, the next (frame 3) starts the cr.HP, active from about frame 12.',
  pbWho: 'A push block moves the fighter whose attack was blocked (dm_at_w): against an assist it pushes Psylocke, not Magneto.',
  tr: 'True Reversals keeps the button pressed in the last 10 frames of the get-up and feeds it to the command reader on frame 1 (tools/true_reversal.py), so the Shoryuken starts on frame 1.',
  van: 'In the original game the Shoryuken pressed during the get-up is refused (sp_ok_ck refuses specials in N_GET_UP) and the press is gone by frame 1, so Ryu stands up holding ↘: crouching, not guarding.',
  van2: 'Even a press on exactly the right frame is late: on frame 1 the command is read while Ryu is still getting up (pl_wait_com_ck runs before the act, and the second pass that frame sees no new press), so the earliest a special can start is frame 2.',
  van2lose: 'So even a perfect press loses here: the attack is active on frame 1, before the Shoryuken can start.',
  f2: 'So the best Ryu can do without True Reversals is the motion as the get-up ends and LP on exactly frame 2 (a one-frame window): the Shoryuken starts on frame 2, a frame after the True Reversals one, with the same invincibility (measured).',
  tjfCrouch: 'Against a fighter crouching on frame 1 the tri-jump is timed a frame earlier, so the j.LK meets the crouch on frame 1 (timed for a standing one it reaches a crouch on frame 2, inside the Shoryuken\'s invincibility).',
  van2win: 'A press on exactly frame 2 would beat this, as the True Reversals Shoryuken does.',
  facing: 'Ryu still faces the way he fell, and the motion was read that way (pl_sw_new is turned by the facing), so the Shoryuken goes up in front of him, away from Magneto.',
  jabNot: 'Normals are not held over from the get-up (the command buffer is for specials), and on frame 1 the buttons are read while Ryu is still getting up, so a press then is lost too: the earliest a jab starts is frame 2 (measured: a single press on each frame from -4 to 1 starts nothing; on 2 it starts).',
  rollNone: 'No roll here: the roll check (sjump_ukemi_ck) needs ukemi_flag, which a throw or a sweep sets but this air-combo slam doesn\'t, so the input does nothing. Ryu rises as usual and stands on frame 1 with nothing held (measured).',
  shkMid: 'The s.HK\'s hit box (box 40) spans 54 to 134 dots up and reaches 83 dots in front of Magneto: Ryu standing (his top box is 74 to 94 up), crouching (up to 68) and in a jump (30 to 90) are all in it.',
  slpHigh: 'The s.LP\'s hit box (box 17) sits 88 to 102 dots up. Crouching, Ryu\'s boxes stop at 68 (box sets 4 and 5), so it passes over him; standing, his top box reaches 94, so it hits.',
  slpJump: 'The jump\'s box reaches 90 dots up and the s.LP\'s starts at 88: they overlap on the pre-jump frames, so it hits, and once Ryu rises more of him is in reach. A jump only escapes what stays under 30 dots.',
  asst: 'An assist\'s attack counts for proximity guard like Magneto\'s own (em_atck_out_ck checks every work on his side).',
  crossAsst: 'On frame 1 Magneto is in the air more than 14 dots behind Ryu. pl_guard_req_ck decides which way is back from target_w, the opposing point (Magneto), wherever he is and whoever attacks, so back is now away from Magneto: toward Psylocke and her blade. guard_ck never asks where the attack comes from.',
  asstFree: 'Magneto is free while Psylocke attacks: he can punish whatever Ryu does with it.',
  capIn: 'An assist press is kept for 16 frames (partner_ck), and the get-up doesn\'t refuse it: pressed anywhere from frame -12 to -2, Captain Commando jumps in on frame 1 (measured; pressed on frame 1 he comes on 4). Calling him doesn\'t stop Ryu guarding.',
  capLand: 'Captain Commando lands on frame 23 and starts the Captain Corridor, which reaches Magneto on frame 37 (measured).',
  capLeave: 'Captain Commando lands on frame 23 to find Ryu hit or thrown, and leaves without attacking: an assist only attacks while his point is free (act_change_assist_move checks routine_1 against PL_CAUGHT).',
  capBlock: 'Magneto is free and guards: he blocks the Corridor on frame 37 (measured). Captain Commando was in reach from his landing on 23, and an assist can\'t guard (guard_ng_ck): that is Magneto\'s chance to hit him instead (the assist kill).',
};

const blockAdv = (stun: number, m: MoveData, contact: number) => stun - (m.total - contact);
/** Magneto's wake-up normals blocked on their first active frame, measured in the game
 *  (tests/autotest/test_framedata.py). The cr.LK agrees with blockAdv. The s.LP is 2 better:
 *  its contact frame has a jump code, and during the hitstop pl_frame_jump keeps running that
 *  frame's timer and loops it (pl_sub.c), so the move ends 2 frames sooner. The s.HK hits twice
 *  when blocked (again on its 19th frame, after the first hitstop) and the guard stun starts over. */
export const BLOCK_ADV = { magCrLK: -1, magSLP: 2, magSHK: -9 } as const;
/** the Shoryuken's frames to landing: the animation (40) and the fall (measured) */
export const SRK_LAND = 55;
const fmt = (n: number) => (n > 0 ? '+' : '') + n;

/** a cr.LK leaves the one it touches 1 frame ahead (2 against a jab mash): too few to use */
const ONE_FRAME = (who: 'hit' | 'block') => `After the ${who === 'hit' ? 'hit' : 'block'} Ryu is 1–2 frames ahead, too few to use: his fastest attack, the cr.LP, is active only on its 4th frame, by when Magneto is guarding (measured: jabbing at once, as in the jab mash, he is blocked on frame 27; the tech mash\'s stepping punch is blocked too).${who === 'hit' ? ' The hit itself is the gain.' : ''}`;

/** the cell's verdict, with the measured reason where one side is a frame or two ahead of what
 *  the verdict says: after a cr.LK, whether it hit or was blocked */
function judge(a: string, d: string, tr: boolean, F: Moves): Verdict {
  const v = judgeCell(a, d, tr, F);
  // the cells measured with Ryu 1-2 frames ahead afterwards (the wake-up tests' advantage)
  const after: Record<string, string[]> = { meaty: ['sg', 'xg', 'srk', 'roll', 'tech', 'mash', 'cg'], late: ['sg', 'xg', 'roll', 'pb', 'cg'], shk: ['pb'], slp: ['sg'], tjf: ['sg'], tjx: ['xg', 'tech'], psy: ['sg'] };
  const hitFirst = v.ev.k === 'hitR' || (v.ev.k === 'blk' && v.ev.then !== undefined);
  if (!tr && !v.ev.why && after[a]?.includes(d)) v.ev.why = ONE_FRAME(hitFirst ? 'hit' : 'block');
  return v;
}

type CallCell = { fate: CapFate; ryu_hit?: number; mag_hit_after?: number; damage?: Record<string, number> };
const CALLS = (CALL as { cells: Record<string, CallCell> }).cells;
/** the measured call cell: Magneto's option, Ryu's, True Reversals (which only changes the Shoryuken) */
export const callCell = (a: string, d: string, tr: boolean): CallCell | undefined => CALLS[`${a}.${d}${tr && d === 'srk' ? '.tr' : ''}`];

/** Ryu's assist call: the cell without it, then what Captain Commando does (measured in every
 *  cell, tests/autotest/test_wakeup_assist.py 'call:'). He is in from frame 1 whatever Ryu does;
 *  he leaves if Ryu is hit or thrown when he lands (23); else his Corridor reaches Magneto on 37 */
function judgeCall(a: string, d: string, tr: boolean, F: Moves): Verdict {
  const g = judge(a, d, tr, F), c = callCell(a, d, tr);
  const V = (side: Side, short: string, title: string, why: string[], ev: Ev, cap: CapFate): Verdict => ({ side, short, title, why: [...g.why, W.capIn, ...why], ev, cap });
  if (!c) return { ...g, cap: undefined };
  const dmg = c.damage?.magneto;
  const BUSY: Record<string, string> = {
    shk: 'Magneto is still recovering from the twice-blocked s.HK when it arrives.',
    thr1: 'Magneto is still recovering from the s.HP when it arrives.',
    thr4: 'Magneto\'s throw found Ryu in the air, so it came out as his s.HP, and he is still recovering from it when the Corridor arrives.',
    psy: 'Captain Commando lands between them on frame 23, and his body pushes Magneto back about 35 units as Magneto dashes in: the dash cr.LK misses (measured). The Corridor then hits Magneto and Psylocke.',
  };
  switch (c.fate) {
    case 'leave':
      return V(g.side, g.short, `${g.title}; Captain Commando leaves`, [W.capLeave], g.ev, 'leave');
    case 'hit':
      if (c.ryu_hit !== undefined)
        return V('R', 'Corridor', 'Magneto\'s punish is cut short: the Corridor hits him', [W.capLand, `Magneto punishes, but Captain Commando has already started the Corridor: Magneto's hit lands on frame ${c.ryu_hit}, the Corridor hits him on 37 in the middle of his combo (measured: ${dmg} damage to Magneto, ${c.damage?.ryu} to Ryu).`], { k: 'trade', at: c.ryu_hit, then: 37 }, 'hit');
      return V('R', 'Corridor', `${g.ev.k === 'blk' ? 'Blocks' : g.title}; the Corridor hits Magneto`, [W.capLand, BUSY[a] ?? 'Magneto is busy when it arrives.', `Measured: ${dmg} damage to Magneto.`], { k: 'hitM', at: 37, by: 'cap' }, 'hit');
    case 'block':
      if (c.mag_hit_after !== undefined)
        return V('R', 'Corridor', 'Magneto blocks the Corridor; the stepping punch hits him in its guard stun', [W.capLand, W.capBlock, `Ryu's tech mash ends in a stepping punch, and it reaches Magneto while the Corridor holds him in guard: it hits him on frame ${c.mag_hit_after} (measured).`], { k: 'hitM', at: c.mag_hit_after, by: 'step' }, 'block');
      return V(g.side, g.short, `${g.title}; Magneto blocks the Corridor`, [W.capLand, W.capBlock], g.ev, 'block');
    case 'whiff':
      return V(g.side, g.short, `${g.title}; the Corridor misses`, [W.capLand, a === 'bait' ? 'The block pushed Magneto out of the Corridor\'s reach (measured).' : 'Magneto is down or being thrown when it arrives: it misses him (measured).'], g.ev, 'whiff');
  }
}

function judgeCell(a: string, d: string, tr: boolean, F: Moves): Verdict {
  const lk = F.magCrLK, hp = F.magSHP, srk = F.ryuSrkL, jab = F.ryuCrLP;
  const PSY_AT = 2;   // the Psy-Blade's first active frame: called as Magneto lands, frame 2 is the earliest (measured)
  const jabAt = jab.startup + 1;   // started on frame 2 at the earliest (W.jabNot)
  const lkAt = 1, hp1At = 1 + hp.startup - 1, lateAt = 5 + lk.startup - 1;
  const srkAt = srk.startup, srkInv = srk.inv ?? 13;
  const W_srk = `The Shoryuken has no hurt box or throw box on frames 1–${srkInv} (its frames' box sets) and is active from frame ${srk.startup}; its animation lasts ${srk.total} frames and the fall makes it ${SRK_LAND} to landing (measured).`;
  const lkAdv = BLOCK_ADV.magCrLK, shk = F.magSHK, slp = F.magSLP;
  const shkAdv = BLOCK_ADV.magSHK, slpAdv = BLOCK_ADV.magSLP;
  const shkBlk = `Blocked on its first active frame the s.HK leaves Magneto at ${fmt(shkAdv)} (measured): it hits twice when blocked, on its ${shk.startup}th frame and again on its 19th, and each block sets 18 frames of guard stun; ${shk.total} frames in all. Ryu has the turn. Magneto would rather time it later or cancel it.`;
  const srkAdv = blockAdv(18, srk, srk.startup);
  const hit = (at: number, how: 'hi' | 'lo' | 'cr' | 'air', by: 'mag' | 'psy' = 'mag', pre?: number): Ev => ({ k: 'hitR', at, how, by, pre });
  const blk = (at: number, crouch: boolean, by: 'mag' | 'psy' = 'mag', o: { from?: number; more?: number; pb?: boolean; then?: number; why?: string } = {}): Ev => ({ k: 'blk', at, from: o.from ?? at, crouch, by, more: o.more, pb: o.pb, then: o.then, why: o.why });
  // why an even cell stays even although one side is ahead: the follow-ups tried, measured
  const R_FAR = 'Ryu is ahead, but Magneto is about 217–255 units away: Ryu\'s jab, s.HP and a walk-in cr.LK don\'t reach before Magneto can guard, a Hadouken is blocked, and a walk-up throw comes long after Magneto is free (measured, Magneto guarding).';
  const M_MISS = 'Magneto is ahead, but nothing he has reaches Ryu in time: cr.LK, the s.LP blast and a dash cr.LK all miss (measured).';
  const M_CG = 'Magneto is ahead, but Ryu is crouch-guarding: cr.LK, the s.LP blast and a dash cr.LK are blocked or miss, and no overhead of his is fast enough (measured).';
  const LO15 = 'Magneto lands on frame 12, 11 frames ahead after the block (measured): his cr.LK, a low, hits the standing guard on frame 15, inside Ryu\'s guard stun (measured: 4 damage).';
  const LO19 = 'Magneto is free on frame 16, 10 frames ahead after the block (measured): his cr.LK hits on frame 19 (measured: 4 damage).';
  const DASH28 = 'Psylocke keeps Ryu guarding while Magneto, free from frame 3 and 29 frames ahead after the block (measured), dashes in: his cr.LK, a low, hits the standing guard on frame 28 (measured: 6 damage with the chip).';
  const V = (side: Side, short: string, title: string, why: string[], ev: Ev): Verdict => ({ side, short, title, why, ev });

  // Ryu's options that only hold a direction
  const hold = (stand: boolean, toward: boolean): Verdict => {
    // stand: ← or →; toward: holding toward the side Magneto starts on (→)
    const guardsFront = !toward, guardsBack = toward;
    switch (a) {
      case 'meaty': return guardsFront
        ? (stand ? V('M', 'hit', 'The low hits a standing guard', [W.proxOn, W.low], hit(lkAt, 'lo'))
          : V('N', 'block', `Blocked low: Magneto ${fmt(lkAdv)} and keeps his turn`, [W.proxOn, W.low, `cr.LK blocked on its first active frame leaves Magneto at ${fmt(lkAdv)} (11 frames of guard stun for a light, guard_char_set; measured); a later active frame is better for him.`], blk(lkAt, true)))
        : V('M', 'hit', 'Holding toward Magneto is no guard', [W.prox, 'Holding → walks Ryu into the cr.LK.'], hit(lkAt, stand ? 'lo' : 'cr'));
      case 'shk': return guardsFront ? V('N', 'block', `Blocked ${stand ? 'standing' : 'crouching'}: Magneto ${fmt(shkAdv)}, out of reach`, [W.proxOn, W.mid, shkBlk, R_FAR, 'Measured: after the two blocks Magneto is about 255 units (150 dots) away when Ryu is free, 10 frames before him: nothing Ryu has reaches him in time, so the advantage gains him nothing.'], blk(1, !stand, 'mag', { why: R_FAR }))
        : V('M', 'hit', 'Holding toward Magneto is no guard', [W.prox, 'Holding → walks Ryu into the s.HK.'], hit(1, 'hi'));
      case 'slp': return guardsFront
        ? (stand ? V('M', 'blocked, then low', `Blocked standing: ${fmt(slpAdv)}, then low`, [W.proxOn, W.mid, `A light blocked on its first active frame: 11 frames of guard stun against ${slp.total - slp.startup} still to run, and the move ends 2 frames early after contact (its contact frame loops during the hitstop, pl_frame_jump), so Magneto is ${fmt(slpAdv)} (measured).`, ' Magneto is 2 frames ahead: his cr.LK, pressed as soon as he can, is active on frame 21, still inside Ryu\'s guard stun, and a low beats the standing guard (measured: hits on frame 21, 5 damage).'], blk(1, false, 'mag', { then: 21 }))
          : V('N', 'whiffs', 'The s.LP passes over the crouch', [W.proxOn, W.slpHigh, 'Ryu crouch-guards through it; nobody gains.'], { k: 'none' }))
        : V('M', 'hit', 'Holding toward Magneto is no guard', [W.prox], hit(1, 'hi'));
      case 'tjf': return guardsFront && stand ? V('M', 'blocked, then low', 'Blocked high; Magneto lands first and goes low', [W.proxOn, W.ovh, LO15], blk(1, false, 'mag', { then: 15 }))
        : V('M', 'hit', guardsFront ? 'The overhead hits a crouching guard' : 'Holding toward Magneto is no guard', [guardsFront ? W.ovh : W.prox], hit(1, stand ? 'hi' : 'cr'));
      case 'tjx': return guardsBack ? V('M', 'blocked, then low', 'Blocked the cross-up; Magneto goes low', [W.cross, W.ovh, W.noDir, LO19], blk(1, false, 'mag', { then: 19 }))
        : V('M', 'hit', 'The cross-up turns his guard around', [W.cross, stand ? 'Ryu\'s ← now points at Magneto: not a guard.' : '↙ now points at Magneto, and an overhead beats a crouch anyway.'], hit(1, stand ? 'hi' : 'cr'));
      case 'late': return guardsFront && !stand ? V('N', 'block', 'Blocked the late low', ['Nothing is out on frames 1 to 4, so Ryu just crouches; the cr.LK\'s start-up on frame 5 puts him in guard.', W.low], blk(lateAt, true, 'mag', { from: 5 }))
        : V('M', 'hit', guardsFront ? 'The late low still hits a standing guard' : 'Holding toward Magneto is no guard', [guardsFront ? 'Nothing is out on frames 1 to 4, so ← is a walk back; from frame 5 it is a standing guard, and the cr.LK is a low.' : W.prox, W.low], hit(lateAt, stand ? 'lo' : 'cr'));
      case 'thr4': return V('M', 'thrown', 'Thrown on frame 4', [W.thrProt, W.thrGuard], { k: 'thrR', at: 4 });
      case 'thr1': return guardsFront ? V('N', 'block', 'No throw yet, so Magneto does s.HP: blocked', [W.thrProt, W.thrToHP, 'The s.HP\'s start-up is an attack, so Ryu guards and blocks the mid.'], blk(hp1At, !stand, 'mag', { from: 2, why: R_FAR }))
        : V('M', 'hit', 'No throw yet, so Magneto does s.HP: it hits', [W.thrProt, W.thrToHP, 'Holding → is no guard.'], hit(hp1At, stand ? 'hi' : 'cr'));
      case 'bait': return V('N', '—', 'Nothing happens', ['Ryu does nothing for Magneto to punish, and Magneto nothing to block. Back to neutral, Magneto still close.'], { k: 'none' });
      case 'psy': return guardsFront ? (stand ? V('M', 'blocked, then low', 'Blocks the assist; Magneto dashes in low', [W.asst, W.mid, DASH28], blk(PSY_AT, false, 'psy', { then: 28 })) : V('N', 'block', 'Blocks the assist', [W.asst, W.mid, M_CG], blk(PSY_AT, true, 'psy', { why: M_CG })))
        : V('M', 'hit', 'Holding toward the assist is no guard', [W.asst], hit(PSY_AT, stand ? 'hi' : 'cr', 'psy'));
      case 'dashpsy': return guardsBack ? V('N', 'block', 'Holding toward the blade guards it', [W.crossAsst, W.asst, W.mid, 'Magneto lands behind Ryu with the turn.', M_MISS], blk(PSY_AT, false, 'psy', { why: M_MISS }))
        : V('M', 'hit', 'The cross-up turns his guard around: the blade hits', [W.crossAsst, stand ? 'Ryu\'s ← now points at Magneto: not a guard.' : '↙ now points at Magneto: not a guard.', W.asst], hit(PSY_AT, stand ? 'hi' : 'cr', 'psy'));
    }
    return V('N', '?', '?', [], { k: 'none' });
  };

  switch (d) {
    case 'sg': return hold(true, false);
    case 'cg': return hold(false, false);
    case 'xg': return hold(true, true);
    case 'ub': case 'nj': case 'fj': {
      const ub = d === 'ub', fj = d === 'fj';
      switch (a) {
        case 'meaty': return ub ? V('M', 'hit', 'Guards standing: the low hits', [W.guardFirst, W.ubNoCrush, W.low], hit(1, 'lo'))
          : V('N', 'escapes', 'The low passes under the jump', [W.jumpF1, W.jumpLow, 'Measured: Magneto\'s cr.LK has recovered by about frame 14 and Ryu only lands on about frame 52, so Magneto is ready to guard the jump-in or anti-air it: escaping the low gains Ryu nothing.', fj ? 'Ryu goes over Magneto and lands behind him while the cr.LK recovers.' : 'Ryu lands next to a Magneto who has recovered: he escaped the low, nothing more.'], { k: 'esc' });
        case 'shk': return ub ? V('N', 'block', `Guards standing: blocks the mid, Magneto ${fmt(shkAdv)}, out of reach`, [W.guardFirst, W.mid, shkBlk, R_FAR, 'Measured: after the two blocks Magneto is about 255 units (150 dots) away when Ryu is free, 10 frames before him: nothing Ryu has reaches him in time, so the advantage gains him nothing.'], blk(1, false, 'mag', { why: R_FAR }))
          : V('M', 'hit', 'The mid s.HK reaches the jump', [W.jumpF1, W.shkMid, 'The jump only passes over hit boxes that stay under 30 dots.'], hit(1, 'hi'));
        case 'slp': return ub ? V('M', 'blocked, then low', 'Guards standing; Magneto goes low before the jump', [W.guardFirst, W.mid, ' Magneto is 2 frames ahead: his cr.LK, pressed as soon as he can, is active on frame 21, still inside Ryu\'s guard stun, and a low beats the standing guard (measured: hits on frame 21, 5 damage). Ryu\'s jump would leave the ground on frame 23: pressed 2 frames later, the cr.LK misses him (measured).'], blk(1, false, 'mag', { then: 21 }))
          : V('M', 'hit', 'The high s.LP catches the jump', [W.jumpF1, W.slpJump], hit(1, 'hi'));
        case 'tjf': return ub ? V('M', 'blocked, then low', 'Guards standing; Magneto lands first and goes low', [W.guardFirst, W.ovh, LO15], blk(1, false, 'mag', { then: 15 })) : V('M', 'hit', 'The overhead hits the jump start', [W.jumpF1, W.jumpHigh, W.jumpGround], hit(1, 'hi'));
        case 'tjx': return fj ? V('M', 'blocked, then low', '↗ is up-back now: Ryu guards, then Magneto goes low', [W.cross, 'Ryu has turned to face Magneto, so ↗ (toward where Magneto started) points away from him: with the j.HK out, the guard check comes before the jump and he blocks standing (measured).', LO19], blk(1, false, 'mag', { then: 19 }))
          : V('M', 'hit', ub ? '↖ points at Magneto now: no guard' : 'The overhead hits the jump start', ub ? [W.cross, 'With no guard Ryu starts his jump; the j.HK comes from above and reaches the jump\'s box.'] : [W.jumpF1, W.jumpHigh], hit(1, 'hi'));
        case 'late': return V('N', 'escapes', ub ? 'Nothing out on frame 1: ↖ jumps away' : 'Ryu is gone before the low', ['Measured: Magneto\'s late cr.LK has recovered by about frame 18 and Ryu only lands on about frame 52, so Magneto is ready to guard the jump-in or anti-air it: escaping the low gains Ryu nothing.', ub ? 'With nothing out on frame 1, ↖ is a jump, and the cr.LK only starts on frame 5, as Ryu leaves the ground.' : W.jumpF1, W.jumpLow], { k: 'esc' });
        case 'thr4': return ub ? V('N', 'block', 'Jumps clear of the throw; air-guards the s.HP', [W.thrProt, W.jumpGround, 'Ryu moves first on frame 4 and is already off the ground when Magneto\'s throw is checked, so →+HP comes out as s.HP; holding up-back he guards it in the air (measured: frame 12).', R_FAR], blk(12, false, 'mag', { why: R_FAR }))
          : V('M', 'hit', 'Jumps clear of the throw; the s.HP catches him', [W.thrProt, W.jumpGround, 'Frame 4 is both the first throwable frame and the last pre-jump frame, and Ryu moves first: he is already off the ground when Magneto\'s throw is checked, so →+HP comes out as s.HP, and it hits him rising (measured: frame 12). With Magneto moving first on frame 4 the throw would take him instead.'], hit(12, 'air'));
        case 'thr1': return ub ? V('N', 'block', 'The jump turns into a guard', [W.thrProt, W.thrToHP, W.jumpGuard, 'So Ryu blocks the s.HP: this is the game\'s own option select.', R_FAR], blk(hp1At, false, 'mag', { from: 2, why: R_FAR }))
          : V('M', 'hit', 's.HP catches the jump', [W.thrProt, W.thrToHP, `Ryu leaves the ground on frame 5; the s.HP, a mid, is active from frame ${hp1At} and reaches him rising.`], hit(hp1At, 'air'));
        case 'bait': return V('N', '—', fj ? 'Ryu jumps in on a waiting Magneto' : 'Ryu jumps out; neutral', [fj ? 'Nothing is out, so Ryu jumps at Magneto, who is ready to block or anti-air it.' : 'Nothing is out, so Ryu jumps. Neither side gets anything.'], { k: 'esc' });
        case 'psy': return ub ? V('M', 'blocked, then low', 'Blocks the assist standing; Magneto dashes in low', [W.asst, W.guardFirst, W.mid, DASH28], blk(PSY_AT, false, 'psy', { then: 28 })) : V('M', 'hit', 'The rising blade hits the jump start', [W.jumpF1, 'The Psy-Blade is a mid that slashes upward: it reaches the jump\'s box.', W.asst], hit(PSY_AT, 'hi', 'psy'));
        case 'dashpsy': return fj ? V('N', 'block', '↗ is up-back now: Ryu guards the blade', [W.crossAsst, 'Ryu has turned to face Magneto behind him, so ↗ points away from him: with the blade out, the guard check comes before the jump and he blocks standing (measured).', M_MISS], blk(PSY_AT, false, 'psy', { why: M_MISS }))
          : V('M', 'hit', ub ? '↖ points at Magneto now: no guard' : 'The blade hits the jump start', [...(ub ? [W.crossAsst, 'With no guard Ryu starts his jump.'] : [W.jumpF1]), 'The Psy-Blade is a mid that slashes upward: it reaches the jump\'s box.', W.asst], hit(PSY_AT, 'hi', 'psy'));
      }
      break;
    }
    case 'tech':
      switch (a) {
        case 'meaty': return V('M', 'hit', 'Holding → is no guard', [W.prox, 'The cr.LK hits before the HP.'], hit(1, 'lo'));
        case 'tjf': case 'shk': case 'slp': return V('M', 'hit', 'Holding → is no guard', [W.prox], hit(1, 'hi'));
        case 'tjx': return V('M', 'blocked, then low', '→ happens to guard; Magneto goes low', [W.cross, 'An HP pressed in blockstun does nothing.', LO19 + ' Left standing there, Magneto was thrown by the tech mash on frame 29 instead: the low beats it.'], blk(1, false, 'mag', { then: 19 }));
        case 'late': return V('R', 'throws', 'Ryu throws Magneto as his cr.LK starts', ['Magneto is still in reach on frame 5, and a fighter starting an attack can be thrown: Ryu\'s →+HP is a throw, before the cr.LK is active (measured).', W.thrFirst], { k: 'thrM', at: 5 });
        case 'thr4': return V('N', 'tech', 'Throw broken: both knocked apart', [W.thrProt, W.tech, 'Mashing HP puts a press in the window; the first press, during the freeze, does nothing. Measured: thrown on frame 4, broken apart on frame 27.'], { k: 'tech', at: 27 });
        case 'thr1': return V('R', 'throws', 'Ryu\'s throw beats the s.HP', [W.thrProt, W.thrToHP, `Ryu's →+HP on frame 5 throws Magneto, still in reach, before the s.HP is active on frame ${hp1At}.`, W.thrFirst], { k: 'thrM', at: 5 });
        case 'bait': return V('M', 'punished', 'Stepping punch blocked; the s.LP blast reaches', ['Magneto is out of throw reach, so →+HP is the stepping punch, and its start-up makes him guard.', 'Measured: it is blocked twice (frame 27 on), and the pushback leaves Magneto about 264 units away, mid-screen. The stepping punch, stretched by the two blocks\' hitstop, keeps Ryu busy until frame 72, and he is free on 77; Magneto is free on 71.', 'Magneto\'s s.LP throws a magnetic blast (3 frames, as fast as his jab) whose hit box runs 102 dots ahead of him, on the move itself, not a projectile. Ryu\'s arm stays out through the stepping punch\'s recovery (his hurt box reaches 97 dots in front of him from its frame 27 to its end, against 30 standing), so it crosses the gap and hits Ryu on frame 74 for 4 damage, before he can guard (measured, seen in the clip). Nothing else Magneto has reaches that far in time, and walking in first is too slow.', 'Mashing longer changes nothing: the stepping punch\'s recovery is what gets hit.'], { k: 'punish', at: 74, blocked: 27 });
        case 'psy': return V('M', 'hit', 'Holding → is no guard', [W.asst], hit(PSY_AT, 'hi', 'psy'));
        case 'dashpsy': return V('N', 'block', '→ happens to guard the cross-up', [W.crossAsst, 'So holding → blocks the blade; an HP pressed in blockstun does nothing.', M_MISS], blk(PSY_AT, false, 'psy', { why: M_MISS }));
      }
      break;
    case 'pb':
      switch (a) {
        case 'meaty': return V('N', 'push', 'Blocks, then push-blocks Magneto away', [W.pbDash, W.low, W.pbIn, 'Magneto\'s pressure is over: he is out of range. That is all the push block gains: it hands Ryu no hit of his own (measured: no damage either way), so the cell is even.'], blk(1, true, 'mag', { pb: true, why: M_MISS }));
        case 'shk': return V('N', 'push', 'Blocks, then push-blocks Magneto away', [W.pbDash, W.mid, W.pbIn, 'Magneto\'s pressure is over: he is out of range. That is all the push block gains: it hands Ryu no hit of his own (measured: no damage either way), so the cell is even.'], blk(1, true, 'mag', { pb: true }));
        case 'slp': return V('R', 'cr.HP', 'The s.LP passes over; his cr.HP hits', [W.pbDash, W.slpHigh, 'Nothing was blocked, so there is nothing to push: the press is a cr.HP, and it hits Magneto at the end of his s.LP (measured).'], { k: 'hitM', at: 12, by: 'chp' });
        case 'tjf': return V('M', 'hit', 'The overhead hits the crouch', [W.ovh], hit(1, 'cr'));
        case 'tjx': return V('M', 'hit', 'The cross-up: ↙ points at Magneto', [W.cross, W.ovh], hit(1, 'cr'));
        case 'late': return V('M', 'hit', 'The late low hits the cr.HP\'s start-up', [W.pbDash, `Nothing is out on frame 1, so LP+HP is a cr.HP from frame 3; the cr.LK on frame ${lateAt} hits its start-up (measured).`, W.low], hit(lateAt, 'cr'));
        case 'thr4': return V('N', 'tech', 'Thrown, but the mash breaks it', [W.pbDash, W.thrProt, W.tech, 'A fighter starting an attack can be thrown: Magneto takes him on frame 4, during the cr.HP\'s start-up. But Ryu is holding ↙, a back direction, and mashing LP+HP: HP with back held breaks the throw, and they are knocked apart on frame 27 (measured), as for the tech row.'], { k: 'tech', at: 27 });
        case 'thr1': return V('M', 'hit', 'The s.HP hits the cr.HP\'s start-up', [W.pbDash, W.thrProt, W.thrToHP, 'The s.HP\'s start-up is out on frame 1, so Ryu crouch-guards first; the press on frame 3, after the guard ends, is a cr.HP, and the s.HP hits it (measured).'], hit(hp1At, 'cr'));
        case 'bait': return V('N', 'block', 'Magneto blocks the cr.HP, pushed out of reach', [W.pbDash, 'Nothing is out, so LP+HP is a cr.HP. A waiting Magneto blocks it (measured: frame 12) and the block pushes him about 285 units (170 dots) away; he is free first but nothing of his reaches Ryu before Ryu recovers (measured), so neither side gains.'], { k: 'none', why: 'Magneto is ahead, but 285 units away: the s.LP blast doesn\'t reach, and a dash cr.LK arrives as Ryu guards (blocked, measured).' });
        case 'psy': return V('N', 'push', 'Blocks; push block moves Psylocke', [W.pbDash, W.pbIn, W.pbWho, M_CG], blk(PSY_AT, true, 'psy', { why: M_CG }));
        case 'dashpsy': return V('M', 'hit', 'The cross-up: ↙ points at Magneto', [W.crossAsst, '↙ is not a guard now, and the blade is active on frame 2, before anything LP+HP starts.'], hit(PSY_AT, 'cr', 'psy'));
      }
      break;
    case 'srk':
      if (!tr) switch (a) {
        // the original game's best: the motion as the get-up ends and LP on frame 2, the first frame a special can start
        case 'meaty': return V('M', 'hit', 'Too late: the meaty hits on frame 1', [W.van, W.van2, W.f2, W.van2lose], hit(1, 'cr'));
        case 'shk': return V('M', 'hit', 'Too late: the s.HK hits on frame 1', [W.van, W.van2, W.f2, W.van2lose], hit(1, 'cr'));
        case 'tjf': return V('M', 'hit', 'Too late: the j.LK hits on frame 1', [W.van, W.van2, W.f2, W.van2lose, W.tjfCrouch], hit(1, 'cr'));
        case 'tjx': return V('M', 'hit', 'Too late: the j.HK hits on frame 1', [W.van, W.van2, W.f2, W.van2lose], hit(1, 'cr'));
        case 'slp': return V('R', 'DP f2', 'The s.LP passes over; the Shoryuken on frame 2 hits', [W.van2, W.f2, W.slpHigh, `The Shoryuken starts on frame 2 with no hurt box and hits Magneto on frame ${srkAt + 1} (measured).`], { k: 'hitM', at: srkAt + 1, by: 'srk' });
        case 'thr4': return V('R', 'DP f2', 'The Shoryuken on frame 2 can\'t be thrown', [W.van2, W.f2, W.thrProt, `From frame 2 the Shoryuken has no throw box, so the throw on frame 4 fails, and it hits Magneto on frame ${srkAt + 1} (measured).`], { k: 'hitM', at: srkAt + 1, by: 'srk' });
        case 'late': return V('R', 'DP f2', 'The Shoryuken on frame 2 hits before Magneto moves', [W.van2, W.f2, `Magneto does nothing until frame 5; the Shoryuken hits him on frame ${srkAt + 1} (measured).`], { k: 'hitM', at: srkAt + 1, by: 'srk' });
        case 'thr1': return V('R', 'DP f2', 'The Shoryuken on frame 2 beats the s.HP', [W.van2, W.f2, W.thrToHP, `The Shoryuken goes through the s.HP and hits Magneto on frame ${srkAt + 1} (measured).`], { k: 'hitM', at: srkAt + 1, by: 'srk' });
        case 'bait': return V('M', 'punished', `Blocked: Ryu ${fmt(srkAdv)}`, [W.van2, W.f2, 'Its start-up is an attack, so Magneto guards (measured: blocked on frame 5).', `Blocked on its first active frame Ryu is ${fmt(srkAdv)}; Magneto punishes: free on frame 34, his s.LP hits Ryu as he lands (measured).`], { k: 'punish', at: 36, blocked: srkAt + 1 });
        case 'psy': return V('R', 'trade', 'The Shoryuken on frame 2 hits Psylocke; Magneto answers from afar', [W.van2, W.f2, 'The blade is active from frame 2, the Shoryuken\'s first frame, which has no hurt box: it goes through and hits Psylocke on frame 9 (measured: 21 damage).', W.asstFree, 'Magneto, free from frame 11 far away, hits the falling Shoryuken with the s.LP blast (measured). A trade that Ryu wins.'], { k: 'hitPsy', at: 9, then: 43 });
        case 'dashpsy': return V('M', 'hit', 'The turn reverses the motion: the blade hits', [W.van, W.crossAsst, 'Ryu turns to face Magneto as the get-up ends, so the →↓↘ he entered reads the other way: no Shoryuken. With LP pressed on frame 2 he does not guard, and the blade hits on frame 2 (measured).'], hit(PSY_AT, 'cr', 'psy'));
      }
      switch (a) {
        case 'meaty': case 'shk': case 'slp': return V('R', 'DP', 'The Shoryuken goes through and hits', [W.tr, W_srk], { k: 'hitM', at: srkAt, by: 'srk' });
        case 'tjf': return V('R', 'DP', 'The Shoryuken beats the jump-in', [W.tr, W_srk], { k: 'hitM', at: srkAt, by: 'srk', air: true });
        case 'tjx': return V('R', 'DP', 'The Shoryuken turns and hits Magneto', [W.tr, 'Magneto is more than 14 dots behind before frame 1, so Ryu turns to face him as the get-up ends, and the Shoryuken comes out toward him: it goes through the j.HK and hits on frame 4 (measured).'], { k: 'hitM', at: 4, by: 'srk', air: true });
        case 'late': return V('R', 'DP', 'The Shoryuken hits before Magneto moves', [W.tr, W_srk, `Magneto does nothing until frame 5; the Shoryuken is active on frame ${srkAt}.`], { k: 'hitM', at: srkAt, by: 'srk' });
        case 'thr4': return V('R', 'DP', 'The Shoryuken can\'t be thrown', [W.tr, W_srk, 'With no throw box the throw fails and the Shoryuken is already active.'], { k: 'hitM', at: srkAt, by: 'srk' });
        case 'thr1': return V('R', 'DP', 'The Shoryuken beats the s.HP', [W.tr, W.thrToHP, W_srk], { k: 'hitM', at: srkAt, by: 'srk' });
        case 'bait': return V('M', 'punished', `Blocked: Ryu ${fmt(srkAdv)}`, [W.tr, 'Its start-up is an attack, so Magneto guards.', `Blocked on its first active frame Ryu is ${fmt(srkAdv)} (18 frames of blockstun); Magneto punishes.`, 'Measured: the block pushes Magneto about 220 units away; he is free on frame 33 while Ryu is still rising, and an s.LP pressed then hits him in the air on frame 35 (2 damage), the earliest punish. Ryu lands on frame 49 and is free on 59; walking in for a cr.LK on the landing hits on 51 instead, for 11.'], { k: 'punish', at: 35, blocked: srkAt });
        case 'psy': return V('R', 'trade', 'Hits Psylocke; Magneto answers from afar', [W.tr, W_srk, 'It goes through the blade and hits Psylocke.', W.asstFree, 'Measured: Psylocke takes 23; Magneto, free from frame 3 far away, hits Ryu\'s Shoryuken with the s.LP blast on frame 42 (4 damage). A trade that Ryu wins.'], { k: 'hitPsy', at: srkAt, then: 42, why: 'A trade in Ryu\'s favour: Psylocke loses 23, Ryu 4. Magneto is 2 frames ahead after his blast, but from that far only the blast reaches, and a second one doesn\'t hit (measured), so the 2 frames are no use.' });
        case 'dashpsy': return V('N', 'whiffs', 'The Shoryuken turns toward Magneto and misses', [W.tr, 'Ryu turns to face Magneto, who is behind him in the air, and the Shoryuken goes up toward him: it hits neither Magneto nor Psylocke (measured). Magneto lands about 240 units (145 dots) behind Ryu, too far to punish its recovery (measured), so neither side gains.'], { k: 'none' });
      }
      break;
    case 'mash':
      switch (a) {
        case 'meaty': return V('M', 'hit', 'The meaty is active first', [W.jabNot, `The jab is active from frame ${jabAt} at the earliest; the cr.LK is active on frame 1.`], hit(1, 'cr'));
        case 'shk': return V('M', 'hit', 'The meaty is active first', [W.jabNot, `The jab is active from frame ${jabAt} at the earliest; the s.HK is active on frame 1, and low enough to hit a crouch.`], hit(1, 'cr'));
        case 'slp': return V('R', 'jab', 'Under the s.LP, the jab hits', [W.slpHigh, W.jabNot, `So the crouching jab, active from frame ${jabAt}, hits Magneto during his s.LP.`], { k: 'hitM', at: jabAt, by: 'jab' });
        case 'tjf': case 'tjx': return V('M', 'hit', 'The jump-in is active first', [W.jabNot, `The jab is active from frame ${jabAt} at the earliest.`, W.ovh], hit(1, 'cr'));
        case 'late': return V('R', 'jab', 'The jab hits first', [W.jabNot, `The jab is active on frame ${jabAt}; Magneto's late cr.LK only on ${lateAt}.`], { k: 'hitM', at: jabAt, by: 'jab' });
        case 'thr4': return V('M', 'thrown', 'Thrown as the jab comes out', [W.thrProt, W.thrFirst], { k: 'thrR', at: 4 });
        case 'thr1': return V('R', 'jab', 'The jab beats the s.HP', [W.thrToHP, W.jabNot, `The jab is active on frame ${jabAt}, the s.HP on ${hp1At}.`], { k: 'hitM', at: jabAt, by: 'jab' });
        case 'bait': return V('M', 'punished', 'The jabs are blocked; Magneto\'s cr.LP reaches', ['The jab is short and Magneto is just outside throw reach; he blocks it (frame 5).', 'Measured: Magneto is free on frame 27, 9 before Ryu stops jabbing. Ryu is crouching as he jabs, about 195 units away: Magneto\'s cr.LP reaches a crouching Ryu from 133 dots (222 units), so pressed on 27 it hits on frame 30 without a dash; Ryu\'s jab reaches only 70 dots, so it can\'t trade. His s.LP blast would miss: its boxes pass over a crouch.'], { k: 'punish', at: 30, blocked: 5 });
        case 'psy': case 'dashpsy': return V('M', 'hit', 'The blade is active first', [W.jabNot, W.asst], hit(PSY_AT, 'cr', 'psy'));
      }
      break;
    case 'roll':
      // no roll after a hit knockdown: Ryu stands on frame 1 with nothing held
      switch (a) {
        case 'bait': return V('N', '—', 'Nothing happens', [W.rollNone], { k: 'none' });
        case 'thr4': return V('M', 'thrown', 'No roll: thrown on frame 4', [W.rollNone, W.thrProt], { k: 'thrR', at: 4 });
        case 'meaty': return V('M', 'hit', 'No roll: the meaty hits', [W.rollNone], hit(lkAt, 'lo'));
        case 'late': return V('M', 'hit', 'No roll: the late low hits', [W.rollNone], hit(lateAt, 'lo'));
        case 'thr1': return V('M', 'hit', 'No roll: the s.HP hits', [W.rollNone, W.thrToHP], hit(hp1At, 'hi'));
        case 'psy': case 'dashpsy': return V('M', 'hit', 'No roll: the blade hits', [W.rollNone], hit(PSY_AT, 'hi', 'psy'));
        default: return V('M', 'hit', 'No roll: the meaty hits', [W.rollNone], hit(1, 'hi'));
      }
  }
  return V('N', '?', 'Not worked out', [], { k: 'none' });
}

/* ---------- the scene ---------- */

type Who = 'ryu' | 'mag' | 'psy' | 'cap';
/** the animations used: group and index (the move viewer's names, docs/anim_groups.js). 13/27 is
 *  not used: its data is the air recovery's */
export const ANIM: Record<Who, Record<string, [number, number]>> = {
  ryu: { floor: [13, 26], lying: [13, 31], getup: [17, 0], rollF: [17, 2], stand: [0, 0], walkF: [0, 2], walkB: [0, 3], crouch: [3, 1], guard: [5, 0], guardHit: [5, 3], cguard: [5, 4], cguardHit: [5, 7], jumpN: [1, 0], jumpF: [1, 1], jumpB: [1, 2], hitHi: [13, 0], hitLo: [13, 3], hitCr: [13, 6], knock: [13, 17], fallK: [13, 22], airRec: [13, 30], held: [16, 0], tech: [13, 33], srk: [21, 2], jab: [9, 0], stepHP: [20, 0], throw: [15, 1], backdash: [2, 1],
    // the second step's (second.ts)
    sHP: [7, 2], crMP: [9, 1], crHP: [9, 2], swept: [13, 9], airGuard: [6, 0], airGuardHit: [6, 2], landB: [1, 5] },
  mag: { stand: [0, 0], walkF: [0, 2], walkB: [0, 3], crLK: [10, 0], jLK: [12, 0], sHP: [7, 2], sLP: [7, 0], sHK: [8, 2], jumpF: [1, 1], launch: [20, 7], throw: [15, 0], dash: [2, 0], sjump: [1, 7], airdash: [26, 2], fall: [1, 9], guard: [5, 0], guardHit: [5, 3], hitHi: [13, 0], hitLo: [13, 3], knock: [13, 17], fallK: [13, 22], floor: [13, 26], lying: [13, 31], held: [16, 0], tech: [13, 33],
    // the second step's (second.ts)
    sLK: [8, 0], sMK: [8, 1], crMK: [10, 1], crHK: [10, 2], crHKEnd: [10, 3], crHP: [9, 2], crouch: [3, 1], cguard: [5, 4], cguardHit: [5, 7], sjumpUp: [1, 6], land: [1, 3] },
  cap: { jumpIn: [1, 1], corridor: [22, 8], stand: [0, 0], leave: [24, 4], knock: [13, 17], fallK: [13, 22], floor: [13, 26], lying: [13, 31] },
  psy: { jumpIn: [1, 1], blade: [21, 12], fall: [1, 9], land: [21, 14], leave: [24, 4], knock: [13, 17], fallK: [13, 22], floor: [13, 26], lying: [13, 31] },
};
/** the animations that repeat while they last (standing, walking, guarding, held, flying poses);
 *  every other one plays once and holds its last frame */
export const LOOPING = new Set(['stand', 'walkF', 'walkB', 'crouch', 'guard', 'cguard', 'guardHit', 'cguardHit', 'held', 'knock', 'fall', 'lying', 'sjump', 'airdash', 'jumpIn', 'leave', 'sjumpUp', 'airGuard', 'airGuardHit']);

interface Step { at: number; n: number; a: string; x0: number; x1?: number; y0?: number; y1?: number; arc?: number; face: 1 | -1; tint?: Seg['tint']; tintN?: number; from?: number }
type Pos = { x: number; y: number };

export class Track {
  steps: Step[] = []; spans: Span[] = [];
  constructor(public face: 1 | -1) {}
  put(at: number, n: number, a: string, x0: number, o: Partial<Step> = {}) { if (n > 0) this.steps.push({ at, n, a, x0, face: this.face, ...o }); return this; }
  span(a: number, b: number, k: SpanKind, t: string) { if (b > a) this.spans.push({ a, b, k, t }); return this; }
  /** an attack: its animation, and its start-up, active and recovery frames */
  move(at: number, m: MoveData, a: string, x0: number, name: string, o: Partial<Step> = {}) {
    this.put(at, m.total, a, x0, o);
    if (m.startup) {
      const s = at + m.startup - 1;
      this.span(at, s, 'su', `${name}: start-up`).span(s, s + m.active, 'ac', `${name}: active`).span(s + m.active, at + m.total, 're', `${name}: recovery`);
    } else this.span(at, at + m.total, 're', name);
    if (m.inv) this.span(at, at + m.inv, 'iv', `${name}: can't be hit or thrown`);
    return this;
  }
  /** where it is at frame t */
  pos(t: number): Pos {
    let s: Step | null = null;
    for (const q of this.steps) if (q.at <= t) s = q;
    if (!s) return { x: 0, y: 0 };
    const k = Math.min(1, Math.max(0, (t - s.at) / Math.max(1, s.n)));
    return { x: s.x0 + ((s.x1 ?? s.x0) - s.x0) * k, y: (s.y0 ?? 0) + ((s.y1 ?? s.y0 ?? 0) - (s.y0 ?? 0)) * k + (s.arc ? 4 * s.arc * k * (1 - k) : 0) };
  }
  /** everything from frame t on is dropped (what was moving stops where it is) */
  cut(t: number) {
    const p = this.pos(t);
    this.steps = this.steps.filter(s => s.at < t).map(s => s.at + s.n > t ? { ...s, n: t - s.at, x1: p.x, y1: p.y, arc: 0, ...(s.arc ? { x0: this.pos(s.at).x } : {}) } : s);
    this.spans = this.spans.filter(s => s.a < t).map(s => s.b > t ? { ...s, b: t } : s);
    return p;
  }
  /** knocked away (reaction 1 or 2): up and away in direction dir, facing the attacker, then down
   *  on the floor and lying there; or, with recover, an air recovery onto the feet */
  knock(at: number, p: Pos, dir: 1 | -1, face: 1 | -1, o: { h?: number; d?: number; recover?: boolean } = {}) {
    const h = o.h ?? 40, d = o.d ?? 70, up = 10, xm = p.x + dir * d * 0.45, xe = p.x + dir * d, peak = p.y + h;
    this.put(at, up, 'knock', p.x, { x1: xm, y0: p.y, y1: peak, face, tint: 'hit' });
    if (o.recover) return this.put(at + up, 14, 'airRec', xm, { x1: xe, y0: peak, y1: 0, face }).put(at + up + 14, 60, 'stand', xe, { face });
    const fall = Math.round(8 + peak / 12);
    return this.put(at + up, fall, 'fallK', xm, { x1: xe, y0: peak, y1: 0, face })
      .put(at + up + fall, 12, 'floor', xe, { face }).put(at + up + fall + 12, 80, 'lying', xe, { face });
  }
  /** a hit reaction (reaction 0) for its hitstun, pushed back from the attacker, then standing */
  react(at: number, anim: string, p: Pos, dir: 1 | -1, face: 1 | -1, n: number) {
    return this.put(at, n, anim, p.x, { x1: p.x + dir * 16, face, tint: 'hit' }).put(at + n, 60, anim === 'hitCr' ? 'crouch' : 'stand', p.x + dir * 16, { face });
  }
}

export interface Plan { ryu: Track; mag: Track; psy: Track | null; cap: Track | null; sparks: Spark[]; labels: { at: number; n: number; text: string }[] }

const RX = -40;
/** the stepping punch's step is in its sprites (the body moves about 64 dots forward), not its position */
const STEP = 64;
/** Magneto's own plan, before anything Ryu does: where he is, and the frame an attack is first out */
function magneto(a: string, F: Moves, ev: Ev): { M: Track; P: Track | null; out: number | null } {
  const M = new Track(-1), lk = F.magCrLK;
  let P: Track | null = null, out: number | null = null;
  const tri = (land: number, attack: boolean, cross: boolean) => {
    const top = cross ? 40 : 100;
    M.put(-40, 6, 'stand', 150).span(-40, -34, 'wk', 'walks')
      .put(-34, 20, 'sjump', 150, { x1: top, y1: 150 }).span(-34, -14, 'ai', 'super jump')
      .put(-14, attack ? 13 : 16, 'airdash', top, { x1: land + (cross ? 35 : -8), y0: 150, y1: attack ? 44 : 30 }).span(-14, attack ? -1 : 2, 'ai', 'air dash down-forward');
    if (attack) {
      M.move(-1, F.magJLK, 'jLK', land + (cross ? 35 : -8), 'j.LK (overhead)', { x1: land, y0: 44, y1: 0 });
      M.steps[M.steps.length - 1].n = 7;
      M.spans = M.spans.map(s => s.a >= -1 && s.b > 6 ? { ...s, b: Math.max(s.a + 1, 6) } : s);
      M.put(6, 50, 'stand', land, cross ? { face: 1 } : {});
    } else {
      M.put(2, 2, 'fall', land + (cross ? 35 : -8), { x1: land, y0: 30, y1: 0 }).span(2, 4, 'ai', 'lands on frame 4');
      M.move(4, lk, 'crLK', land, 'cr.LK (low)').put(4 + lk.total, 40, 'stand', land);
    }
  };
  const psylocke = (x: number) => {
    const b = F.psyBlade, at = 2 - b.startup;
    P = new Track(-1)
      .put(at - 20, 20, 'jumpIn', x + 200, { x1: x, y0: 64, y1: 0, arc: 20 }).span(at - 20, at, 'ai', 'Psylocke comes in (20 frames, pl_assist_in_set)')
      .move(at, b, 'blade', x, 'Psy-Blade (mid)', { arc: 50 })
      .put(at + b.total, 10, 'land', x).put(at + b.total + 10, 30, 'leave', x, { x1: x + 300, y1: 120 });
  };
  switch (a) {
    case 'meaty': M.put(-40, 42 - lk.startup, 'stand', 25).move(2 - lk.startup, lk, 'crLK', 25, 'cr.LK (low)').put(2 - lk.startup + lk.total, 50, 'stand', 25); out = 1; break;
    case 'shk': case 'slp': {
      const m = a === 'shk' ? F.magSHK : F.magSLP, at = 2 - m.startup;
      M.put(-40, at + 40, 'stand', 25).move(at, m, a === 'shk' ? 'sHK' : 'sLP', 25, a === 'shk' ? 's.HK (mid)' : 's.LP (hits high)').put(at + m.total, 80, 'stand', 25); out = 1; break;
    }
    case 'late': M.put(-40, 45, 'stand', 25).span(1, 5, 'wk', 'mistimed: nothing until frame 5').move(5, lk, 'crLK', 25, 'cr.LK (low), late').put(5 + lk.total, 60, 'stand', 25); out = 5; break;
    case 'tjf': tri(20, true, false); out = 1; break;
    case 'tjx': tri(-80, true, true); out = 1; break;
    case 'thr4': {
      M.put(-40, 30, 'stand', 60).put(-10, 14, 'walkF', 60, { x1: 8 }).span(-10, 4, 'wk', 'walks in');
      if (ev.k === 'thrR' || ev.k === 'tech') M.put(4, 72, 'throw', 8).span(4, 5, 'ac', 'throw: catch_ck succeeds');
      else { M.move(4, F.magSHP, 'sHP', 8, 'the throw fails: s.HP').put(4 + F.magSHP.total, 30, 'stand', 8); out = 5; }
      break;
    }
    case 'thr1': M.put(-40, 41, 'stand', 8).span(1, 2, 'ac', 'no throw yet: →+HP comes out as s.HP').move(1, F.magSHP, 'sHP', 8, 's.HP').put(1 + F.magSHP.total, 30, 'stand', 8); out = 2; break;
    case 'bait': M.put(-40, 110, 'stand', 30); break;
    case 'psy': M.put(-40, 110, 'stand', 110); psylocke(22); out = 1; break;
    case 'dashpsy': {
      // a short dash calling Psylocke, then a forward jump over Ryu (at RX): behind him, in the air, by frame 1
      // the jump starts so that on frame 1 he is 65% of the way over: about 40 dots behind Ryu
      const j = F.magJump.total, js = Math.min(-14, Math.round(1 - 0.65 * j)), ds = js - 10;
      M.put(Math.min(-40, ds - 2), Math.max(2, ds + 40), 'stand', 160).put(ds, 10, 'dash', 160, { x1: 50 }).span(ds, js, 'wk', 'dash, calling Psylocke')
        .put(js, j, 'jumpF', 50, { x1: RX - 110, arc: 90 }).span(js, js + j, 'ai', 'jumps over Ryu: behind him from frame 1, no attack')
        .put(js + j, 60, 'stand', RX - 110, { face: 1 });
      psylocke(26); out = 1; break;
    }
  }
  return { M, P, out };
}

/** the whole plan of a cell */
function plan(aid: string, did: string, v: Verdict, F: Moves, tr: boolean): Plan {
  const ev = v.ev, { M, P, out } = magneto(aid, F, ev);
  const R = new Track(1), sparks: Spark[] = [], labels: Plan['labels'] = [];
  let x = RX;
  R.put(-40, 11, 'floor', RX);
  R.put(-29, 30, 'getup', RX, { tint: 'inv' }).span(-29, 1, 'wk', did === 'roll' ? 'getting up: the roll input does nothing after a slam' : 'getting up: can\'t be hit or thrown');
  labels.push({ at: -29, n: 29, text: did === 'roll' ? 'No roll after a slam: Ryu just gets up.' : 'Ryu gets up: he can\'t be hit or thrown.' });
  labels.push({ at: 1, n: 12, text: aid === 'dashpsy' ? 'Frame 1: Magneto is behind Ryu now, in the air, so "back" is toward the blade.' : aid === 'thr1' ? 'Frame 1: Ryu can\'t be thrown until frame 4, so Magneto\'s →+HP is no throw: it comes out as his standing HP.' : 'Frame 1: Ryu\'s first free frame.' });
  const cross = aid === 'tjx' || aid === 'dashpsy';
  /** which way Ryu faces once a hit or a block turns him to Magneto (pl_dir_set: target_w is
   *  always the opposing point, even when Psylocke is the one attacking) */
  const toM = (t: number): 1 | -1 => M.pos(t).x >= R.pos(t).x ? 1 : -1;
  const away = (t: number, by: Track): 1 | -1 => by.pos(t).x >= R.pos(t).x ? -1 : 1;
  const guardFrom = (from: number, crouch: boolean, upto = 70, face: 1 | -1 = R.face) => {
    R.put(from, upto - from, crouch ? 'cguard' : 'guard', R.pos(from).x || x, { face }).span(from, upto, 'gu', crouch ? 'crouching guard' : 'standing guard');
  };
  /** a jump from frame 1: dir 0 up, 1 forward, -1 back; its pre-jump frames already have the jump's
   *  hurt box (no legs), marked on the timeline */
  const jump = (dir: 0 | 1 | -1) => {
    const an = dir === 0 ? 'jumpN' : dir > 0 ? 'jumpF' : 'jumpB', dx = dir * 140, end = x + dx;
    R.put(1, 4, an, x).span(1, 5, 'su', 'pre-jump: on the ground, but with the jump\'s hurt box (lows pass under)')
      .put(5, F.ryuJump.total - 4, an, x, { from: 1, x1: end, arc: 100 }).span(5, 1 + F.ryuJump.total, 'ai', 'in the air')
      .put(1 + F.ryuJump.total, 40, 'stand', end, { face: M.pos(1 + F.ryuJump.total).x >= end ? 1 : -1 });
  };
  // what Ryu does from frame 1, until the event changes it
  switch (did) {
    case 'sg': out ? (out > 1 && R.put(1, out - 1, 'walkB', x, { x1: x - (out - 1) * 0.8 }), guardFrom(out, false)) : R.put(1, 70, 'walkB', x, { x1: x - 45 }); break;
    case 'cg': out ? (out > 1 && R.put(1, out - 1, 'crouch', x), guardFrom(out, true)) : R.put(1, 70, 'crouch', x); break;
    case 'xg': cross ? guardFrom(1, false) : R.put(1, 70, 'walkF', x, { x1: x + 45 }); break;
    case 'ub': out && out <= 4 ? (out > 1 && R.put(1, out - 1, 'jumpB', x).span(1, out, 'su', 'pre-jump'), guardFrom(out, false)) : jump(-1); break;
    case 'nj': jump(0); break;
    case 'fj': jump(1); break;
    case 'tech': R.put(1, 4, 'walkF', x, { x1: x + 3 }).move(5, F.ryuStepHP, 'stepHP', x + 3, 'stepping punch (→+HP)').put(5 + F.ryuStepHP.total, 40, 'stand', x + 3 + STEP); break;
    case 'pb': out === 1 ? guardFrom(1, true) : R.put(1, 70, 'crouch', x).span(3, 30, 'ac', 'LP+HP in a crouch: cr.HP'); break;
    case 'srk': tr ? R.move(1, F.ryuSrkL, 'srk', x, 'Shoryuken (LP)', { x1: x + 24, tint: 'inv', tintN: F.ryuSrkL.inv ?? 13 }).put(1 + F.ryuSrkL.total, 40, 'stand', x + 24)
      : aid === 'dashpsy' ? R.put(1, 70, 'crouch', x).span(1, 70, 'wk', 'turned: the motion reads the other way, no Shoryuken')
        : R.put(1, 1, 'crouch', x).span(1, 2, 'wk', 'frame 1: holding ↓, the motion\'s middle').move(2, F.ryuSrkL, 'srk', x, 'Shoryuken (LP on frame 2)', { x1: x + 24, tint: 'inv', tintN: F.ryuSrkL.inv ?? 13 }).put(2 + F.ryuSrkL.total, 40, 'stand', x + 24); break;
    case 'mash': { let t = 1; for (; t + F.ryuCrLP.total < 70; t += F.ryuCrLP.total) R.move(t, F.ryuCrLP, 'jab', x, 'cr.LP'); R.put(t, 40, 'crouch', x); break; }
    case 'roll': R.put(1, 70, 'stand', x); break;
  }
  const mid = (t: number, by: Track = M) => (R.pos(t).x + by.pos(t).x) / 2;
  const assist = v.cap !== undefined;
  const capHit = v.cap === 'hit';
  // calling Captain Commando: the cell without the call comes first, then the Corridor
  if (assist && (capHit || (ev.k === 'hitM' && ev.by === 'step'))) {
    const g = judge(aid, did, tr, F);
    if (g.ev.k === 'blk') draw({ ...g.ev, then: undefined }, g.title);
    else if (g.ev.k !== 'hitM' || g.ev.by !== 'cap') draw(g.ev, g.title);
    if (ev.k === 'trade') draw({ k: 'hitM', at: 37, by: 'cap' }, v.title);
    else if (capHit) draw(ev, v.title);   // the stepping punch's hit is drawn with the guard below
  } else draw(ev, v.title);
  function draw(ev: Ev, title: string) {
  switch (ev.k) {
    case 'hitR': {
      const by = ev.by === 'psy' && P ? P : M;
      if (ev.pre) {
        R.cut(ev.pre); guardFrom(ev.pre, false, ev.at, toM(ev.pre));
        R.put(ev.pre, 14, 'guardHit', R.pos(ev.pre).x, { tint: 'guard', face: toM(ev.pre) });
        sparks.push({ at: ev.pre, n: 10, x: mid(ev.pre, P ?? M), y: 60, kind: 'guard' });
      }
      const dir = away(ev.at, by), face = toM(ev.at), p = R.cut(ev.at);
      if (aid === 'thr1' || ev.how === 'air') R.knock(ev.at, p, dir, face, { h: ev.how === 'air' ? 30 : 45 });   // s.HP: reaction 1, knocked away
      else if (aid === 'shk') R.knock(ev.at, p, dir, face, { h: 45, recover: true });                // s.HK: reaction 1, with the air recovery
      else if (ev.by === 'psy') R.react(ev.at, 'hitHi', p, dir, face, 24);                          // the heavy Psy-Blade: 24 frames
      else R.react(ev.at, ev.how === 'lo' ? 'hitLo' : ev.how === 'cr' ? 'hitCr' : 'hitHi', p, dir, face, 11);   // a light normal: 11
      R.span(ev.at, ev.at + 24, 'wk', 'hit');
      sparks.push({ at: ev.at, n: 12, x: mid(ev.at, by), y: aid === 'slp' ? 92 : ev.how === 'lo' || ev.how === 'cr' ? 22 : 64, kind: 'hit' });
      labels.push({ at: ev.at, n: 30, text: title });
      break;
    }
    case 'blk': {
      const by = ev.by === 'psy' && P ? P : M;
      const p = R.cut(ev.from), face = toM(ev.at);
      guardFrom(ev.from, ev.crouch, 70, face);
      const hits = [ev.at, ...(ev.more ? [ev.more] : [])];
      for (const h of hits) {
        R.cut(h); R.put(h, 16, ev.crouch ? 'cguardHit' : 'guardHit', p.x, { tint: 'guard', face }).put(h + 16, 50, ev.crouch ? 'cguard' : 'guard', p.x, { face }).span(h, h + 16, 'gu', 'blockstun');
        sparks.push({ at: h, n: 10, x: mid(h, h === ev.at ? by : M), y: ev.crouch ? 30 : 60, kind: 'guard' });
      }
      if (ev.pb) {
        const t = hits[hits.length - 1] + 10, who = ev.more ? M : by, q = who.pos(t);
        who.cut(t);
        if (who === P) who.put(t, 30, 'leave', q.x, { x1: q.x + 300, y1: 120 });
        else who.put(t, 27, 'guardHit', q.x, { x1: Math.min(205, q.x + 140) }).put(t + 27, 50, 'stand', Math.min(205, q.x + 140));
        if (who === M && P) { const pq = P.pos(ev.at + 10); P.cut(ev.at + 10); P.put(ev.at + 10, 30, 'leave', pq.x, { x1: pq.x + 300, y1: 120 }); }
        R.span(t, t + 27, 'gu', 'push block');
        labels.push({ at: t, n: 27, text: 'Push block: the attacker slides away (act_guard_back).' });
      } else labels.push({ at: ev.at, n: 30, text: title });
      if (ev.then !== undefined) low(ev.then);
      break;
    }
    case 'thrR': case 'tech': {
      const p = R.cut(ev.at), mx = M.pos(ev.at).x;
      R.put(ev.at, 10, 'held', p.x, { tint: 'hit' }).span(ev.at, ev.at + 10, 'wk', 'grabbed: the thrower freezes 10 frames');
      if (ev.k === 'thrR') {
        // →+HP throws the victim the way Magneto holds: on, past where Ryu stood, knocked down
        R.put(ev.at + 10, 14, 'held', p.x, { x1: p.x - 10, y1: 20 }).knock(ev.at + 24, { x: p.x - 10, y: 20 }, -1, 1, { h: 40, d: 80 }).span(ev.at + 10, 70, 'wk', 'thrown: knocked down');
        labels.push({ at: ev.at, n: 40, text: title });
      } else {
        const t = ev.at + 12; M.cut(t);
        R.put(ev.at + 10, t - ev.at - 10, 'held', p.x).put(t, 24, 'tech', p.x, { x1: p.x - 50 }).put(t + 24, 40, 'stand', p.x - 50).span(ev.at + 10, ev.at + 14, 'ac', 'tech window: 4 frames');
        M.put(t, 26, 'tech', mx, { x1: mx + 50 }).put(t + 26, 40, 'stand', mx + 50);
        sparks.push({ at: t, n: 12, x: (p.x + mx) / 2, y: 60, kind: 'tech' });
        labels.push({ at: t, n: 30, text: 'Teched: both knocked apart (pl_catch_escape).' });
      }
      break;
    }
    case 'thrM': {
      const p = R.cut(ev.at), q = M.cut(ev.at);
      R.put(ev.at, 52, 'throw', p.x).span(ev.at, ev.at + 1, 'ac', 'throw').span(ev.at + 1, ev.at + 50, 're', 'throwing').put(ev.at + 52, 40, 'stand', p.x);
      // Ryu's punch throw is reaction 2 (no air recovery): Magneto goes over and down, away from Ryu
      M.put(ev.at, 10, 'held', q.x, { tint: 'hit', y0: q.y, y1: 0 }).put(ev.at + 10, 14, 'held', q.x, { x1: q.x + 10, y1: 30 })
        .knock(ev.at + 24, { x: q.x + 10, y: 30 }, 1, -1, { h: 40, d: 80 }).span(ev.at, 70, 'wk', 'thrown: knocked down');
      if (P) P.cut(ev.at);
      labels.push({ at: ev.at, n: 40, text: title });
      break;
    }
    case 'hitM': case 'trade': {
      const q = M.cut(ev.at), by = ev.k === 'hitM' ? ev.by : 'srk';
      if (by === 'jab') { const e = ev.at - F.ryuCrLP.startup + 1 + F.ryuCrLP.total; R.cut(e); R.put(e, 60, 'crouch', R.pos(e).x); }   // one jab hit: Ryu stops mashing
      if (by === 'jab' && q.y < 8) M.react(ev.at, 'hitHi', q, 1, -1, 11);        // cr.LP: reaction 0, 11 frames
      else M.knock(ev.at, q, 1, -1, { h: by === 'srk' ? 70 : 25, d: 60 });        // the Shoryuken: reaction 1
      M.span(ev.at, 70, 'wk', 'hit');
      sparks.push({ at: ev.at, n: 12, x: by === 'cap' ? q.x - 8 : mid(ev.at), y: Math.max(40, q.y + 40), kind: 'hit' });
      if (by === 'cap' && P && P.steps.some(s => s.at <= ev.at && ev.at < s.at + s.n && s.a !== 'leave')) {
        const pq = P.cut(ev.at); P.knock(ev.at, pq, 1, -1, { h: 50, d: 50 }).span(ev.at, 70, 'wk', 'hit');
      }
      if (ev.k === 'trade' && P) {
        const p = R.cut(ev.then);
        R.knock(ev.then, p, away(ev.then, P), toM(ev.then), { h: 20, d: 50 }).span(ev.then, 70, 'wk', 'hit');
        sparks.push({ at: ev.then, n: 12, x: mid(ev.then, P), y: Math.max(40, p.y), kind: 'hit' });
        labels.push({ at: ev.then, n: 30, text: 'The blade, still active, hits Ryu after his invincibility.' });
      }
      labels.push({ at: ev.at, n: 30, text: ev.k === 'trade' ? 'The Shoryuken hits Magneto…' : v.title });
      break;
    }
    case 'hitPsy': {
      if (P) {
        const q = P.cut(ev.at);
        P.knock(ev.at, q, 1, -1, { h: 50, d: 50 }).span(ev.at, 70, 'wk', 'hit');
        sparks.push({ at: ev.at, n: 12, x: mid(ev.at, P), y: 60, kind: 'hit' });
      }
      punish(ev.then);
      labels.push({ at: ev.at, n: 26, text: 'The Shoryuken hits Psylocke…' });
      break;
    }
    case 'punish': {
      if (ev.blocked != null) {
        const b = ev.blocked, q = M.cut(b - 2);
        M.put(b - 2, 2, 'guard', q.x).put(b, 18, 'guardHit', q.x, { tint: 'guard' }).put(b + 18, 30, 'stand', q.x).span(b - 2, b + 18, 'gu', 'guard');
        sparks.push({ at: b, n: 10, x: mid(b), y: 60, kind: 'guard' });
        labels.push({ at: b, n: 20, text: 'Magneto blocks.' });
      } else labels.push({ at: 6, n: Math.max(10, ev.at - 14), text: title });
      punish(ev.at);
      break;
    }
    case 'race': labels.push({ at: 4, n: 30, text: 'Frame 4: the throw and the jump\'s take-off meet.' }); break;
    case 'esc': case 'none': labels.push({ at: 6, n: 30, text: title }); break;
  }
  }
  /** Magneto, ahead after the block, goes low: a cr.LK (dashing in first if he is far) that hits on frame t */
  function low(t: number) {
    const L = F.magCrLK, s0 = t - L.startup + 1, rx = R.pos(t).x, q = M.pos(s0);
    // the cr.LK reaches about 70 dots: from further he dashes in first
    const side = q.x >= rx ? 1 : -1, far = Math.abs(q.x - rx) > 70, tx = far ? rx + side * 55 : q.x, mf: 1 | -1 = side > 0 ? -1 : 1;
    const n = far ? Math.min(20, Math.max(4, Math.round(Math.abs(q.x - tx) / 6))) : 0;
    M.cut(s0 - n);
    if (far) M.put(s0 - n, n, 'dash', q.x, { x1: tx, face: mf }).span(s0 - n, s0, 'wk', 'dash in');
    M.move(s0, L, 'crLK', far ? tx : q.x, 'cr.LK (low)', { face: mf }).put(s0 + L.total, 40, 'stand', far ? tx : q.x, { face: mf });
    const p = R.cut(t);
    R.react(t, 'hitLo', p, side > 0 ? -1 : 1, side > 0 ? 1 : -1, 11).span(t, t + 24, 'wk', 'hit');
    sparks.push({ at: t, n: 12, x: (rx + (far ? tx : q.x)) / 2, y: 22, kind: 'hit' });
    labels.push({ at: t, n: 30, text: 'Magneto, ahead, goes low: the cr.LK hits the standing guard.' });
  }
  /** Ryu's assist call: Captain Commando jumps in on frame 1 and lands between them on 23. With Ryu
   *  hit or thrown by then he leaves; else the Corridor reaches Magneto on 37, a hit or a block */
  let C: Track | null = null;
  if (assist) {
    const land = (R.pos(23).x + M.pos(23).x) / 2;
    C = new Track(1).put(1, 22, 'jumpIn', R.pos(1).x - 140, { x1: land, y0: 80, y1: 0, arc: 40 }).span(1, 23, 'ai', 'Captain Commando comes in (A1 in the get-up)');
    if (v.cap === 'leave') {
      C.put(23, 8, 'stand', land).put(31, 30, 'leave', land, { x1: land - 300, y1: 120 }).span(23, 31, 'wk', 'Ryu is hit: Captain Commando leaves without attacking');
      labels.push({ at: 23, n: 20, text: 'Captain Commando lands to find Ryu hit, and leaves.' });
    } else {
      C.put(23, 50, 'corridor', land).span(23, 37, 'su', 'Captain Corridor: start-up').span(37, 45, 'ac', 'Captain Corridor').put(73, 30, 'leave', land, { x1: land - 300, y1: 120 });
      if (v.cap === 'block') {
        const q = M.cut(35), step = ev.k === 'hitM' && ev.by === 'step' ? ev.at : 0;
        M.put(35, 2, 'guard', q.x).put(37, (step || 55) - 37, 'guardHit', q.x, { tint: 'guard' }).span(35, step || 55, 'gu', 'guards the Corridor');
        if (step) {
          M.knock(step, M.pos(step), 1, -1, { h: 25, d: 60 }).span(step, 70, 'wk', 'hit');
          sparks.push({ at: step, n: 12, x: mid(step), y: 60, kind: 'hit' });
          labels.push({ at: step, n: 30, text: 'Held in guard by the Corridor, Magneto takes the stepping punch.' });
        } else M.put(55, 40, 'stand', q.x);
        sparks.push({ at: 37, n: 10, x: q.x - 8, y: 50, kind: 'guard' });
        labels.push({ at: 37, n: 24, text: 'Magneto blocks the Corridor.' });
      }
    }
  }
  /** Magneto dashes in and launches Ryu as his move recovers */
  function punish(t: number) {
    const L = F.magLaunch, start = t - L.startup + 1, q = M.pos(start - 10);
    const stepping = R.steps.some(s => s.a === 'stepHP' && s.at <= t && t < s.at + s.n), rx = R.pos(t).x + (stepping ? STEP : 0);
    const tx = rx + (cross ? -95 : 95), mf: 1 | -1 = tx > rx ? -1 : 1;
    M.cut(start - 10);
    M.put(start - 10, 10, 'dash', q.x, { x1: tx, face: mf }).move(start, L, 'launch', tx, 'launcher', { face: mf }).put(start + L.total, 40, 'stand', tx, { face: mf });
    const p = R.cut(t); if (stepping) p.x += STEP;
    R.knock(t, p, mf === -1 ? -1 : 1, mf === -1 ? 1 : -1, { h: 110, d: 30 }).span(t, 70, 'wk', 'launched');
    sparks.push({ at: t, n: 12, x: (rx + tx) / 2, y: 60, kind: 'hit' });
    labels.push({ at: t, n: 30, text: 'Magneto punishes: the launcher, and an air combo after it.' });
  }
  return { ryu: R, mag: M, psy: P, cap: C, sparks, labels };
}

/** a cell's outcome: the verdict, its timeline rows, and its scene plan */
export function resolve(a: Option, d: Option, o: { tr: boolean; F: Moves; call?: boolean }): Outcome {
  const v = o.call ? judgeCall(a.id, d.id, o.tr, o.F) : judge(a.id, d.id, o.tr, o.F);
  const p = plan(a.id, d.id, v, o.F, o.tr);
  const clip = (s: Span[]) => s.map(x => ({ ...x, a: Math.max(-10, x.a), b: Math.min(60, x.b) })).filter(x => x.b > x.a);
  const rows: Row[] = [{ label: 'Ryu', spans: clip(p.ryu.spans) }, { label: 'Magneto', spans: clip(p.mag.spans) }];
  if (p.psy) rows.push({ label: 'Psylocke', spans: clip(p.psy.spans) });
  if (p.cap) rows.push({ label: 'Captain Commando', spans: clip(p.cap.spans) });
  return { ...v, rows, plan: p };
}

const LEAD = 42;
/** the outcome as a scene for the Duel canvas; `free` is the scene frame of Ryu's frame 1 */
export function sceneOf(_a: Option, _d: Option, out: Outcome, L: Loaded): Scene & { free: number } {
  return planScene(out.plan, L, LEAD, 70);
}

/** any plan as a scene: plan frame 1 is scene frame `lead`, and the scene runs to plan frame
 *  `last` (the second step's scenes use it too, second.ts) */
export function planScene(p: Plan, L: Loaded, lead: number, last: number): Scene & { free: number } {
  const actors: Actor[] = [];
  const add = (who: Who, id: number, tr: Track | null, colour: number, front?: boolean) => {
    const c = L.chars[id]; if (!c || !tr) return;
    const segs: Seg[] = tr.steps.map(s => {
      const [g, i] = ANIM[who][s.a];
      return { at: s.at + lead - 1, n: s.n, g, i, from: s.from, hold: !LOOPING.has(s.a), x0: s.x0, x1: s.x1, y0: s.y0, y1: s.y1, arc: s.arc, face: s.face, tint: s.tint, tintN: s.tintN };
    }).sort((x, y) => x.at - y.at);
    actors.push({ C: c.C, pix: c.pix, segs, colour, front });
  };
  add('psy', PSYLOCKE, p.psy, 0);
  add('cap', CAPTAIN_COMMANDO, p.cap, 0);
  add('mag', MAGNETO, p.mag, 0);
  add('ryu', RYU, p.ryu, 0, true);
  const total = lead + last;
  return {
    actors, total, free: lead,
    sparks: p.sparks.map(s => ({ ...s, at: s.at + lead - 1 })),
    labels: p.labels.map(l => ({ ...l, at: l.at + lead - 1 })),
  };
}

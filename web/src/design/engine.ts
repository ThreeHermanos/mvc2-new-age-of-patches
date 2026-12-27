/* The wake-up explorer's rules. Ryu has been knocked down; Magneto has an option ready for Ryu's
   first free frame (frame 1). Every pair of options is settled here from the game's own rules
   (the decompilation: guard, throw, get-up and command code) and the frame data (frames.ts), and
   scripted as a short scene for the Duel canvas. Times are game frames counted from Ryu's first
   free frame: 1 is the first frame he can act, 0 the last frame of his get-up. */
import type { Actor, Scene, Seg, Spark } from './Duel';
import { CAPTAIN_COMMANDO, MAGNETO, PSYLOCKE, RYU, guardHeldOf, guardStunOf, type Loaded, type MoveData, type MoveKey } from './frames';
import CALL from './wakeup_call.json';
import TAGS from './wakeup_tag.json';
import TRUELOW from './truelow.json';
import CASTM from './cast_measured.json';
import { callWhy, calledCell } from './called';
import { MARK_DELAY, playRules, recordOf, type Contact } from './hitsim';
import { playMeasured } from './measured';
import { GUARD_BACK, assistInFrames, guardBackAt, guardBackFrom, jumpAir, jumpHeight, jumpX, landWaitFlight, landWaitOf, walkPace, type LandWait } from './profile';
import { playPush } from './push';
import { playWalls } from './camera';
import { VIEW, poseAt } from './scene';
import { animAt, chain, dur, type CharData, type Frame } from '../moves/model';
import { playHold, type Hold } from './holdback';

/** bad: a mistake (a late or mistimed option), grouped apart at the matrix's right */
/** stepOnly: a choice the matrix doesn't show as a row of its own, only inside another's second
 *  step (the jumps with no air guard, inside the jumps that guard: Explorer.tsx); off: measured but
 *  not a row (the roll: the wake-up assumes Ryu can't roll) */
export interface Option { id: string; name: string; short: string; desc: string; bad?: boolean; stepOnly?: boolean; off?: boolean }
export type Side = 'R' | 'M' | 'N';
export type SpanKind = 'su' | 'ac' | 're' | 'iv' | 'gu' | 'ai' | 'wk';
export interface Span { a: number; b: number; k: SpanKind; t: string }
export interface Row { label: string; spans: Span[] }
type Moves = Record<MoveKey, MoveData>;

export const ATTACKS: Option[] = [
  { id: 'meaty', name: 'Meaty cr.LK', short: 'cr.LK', desc: 'Magneto stands just outside throw reach and times his crouching LK (a low) to be active on Ryu\'s frame 1.' },
  { id: 'crhp', name: 'Meaty cr.HP (a mid, the launcher)', short: 'cr.HP', desc: 'At the cr.LK spacing, Magneto times his crouching HP, the launcher, to be active on frame 1. A mid: guarded standing or crouching. On hit it launches Ryu for an air combo.' },
  { id: 'slp', name: 'Meaty s.LP (hits high)', short: 's.LP', desc: 'The same with his standing LP. Also guarded standing or crouching, but its hit box sits 88 to 102 dots up, above a crouching Ryu (his boxes stop at 68): it hits him standing or jumping only.' },
  { id: 'tjf', name: 'Tri-jump ↓+LK, in front', short: 'TJ front', desc: 'Super jump, air dash down-forward, ↓+LK (j.LK with ↓ held: its own kick, an overhead lower than the j.LK) that hits on frame 1 and lands in front of Ryu.' },
  { id: 'tjx', name: 'Tri-jump j.HK, cross-up', short: 'TJ cross', desc: 'A super jump forward and an air dash down-forward carry Magneto more than 14 dots behind Ryu before Ryu\'s frame 1 runs; his j.HK reaches a little behind him and hits on frame 1. Any less far and Ryu, who moves first that frame, still sees him in front: an ordinary jump-in.' },
  { id: 'thr4', name: 'Throw on frame 4', short: 'Throw f4', desc: 'Magneto walks up and presses →+HP on frame 4, the first frame Ryu can be thrown.' },
  { id: 'bait', name: 'Shimmy (back off and block)', short: 'Shimmy', desc: 'Magneto lands just outside throw reach and backs off (← held), the shimmy\'s walk out: he blocks whatever Ryu does and punishes it. Walking in first, as if to throw, changes nothing here: Ryu commits blind during the get-up, and his throw attempt, finding no one in reach, is the stepping punch this blocks.' },
  { id: 'dashpsy', name: 'Dash, assist, jump over', short: 'Dash+A', desc: 'Magneto lands calling Psylocke, jumps forward and air dashes across, over Ryu, without attacking. On frame 1 he is in the air behind Ryu as the Psy-Blade (a mid) comes from the front; "back" is away from Magneto, so the guard that blocks the blade is toward the assist.' },
  { id: 'late', bad: true, name: 'Mistimed meaty: nothing until frame 5', short: 'Late f5', desc: 'At the meaty spacing, Magneto does nothing on frames 1 to 4 and presses cr.LK on frame 5, active on frame 6. Those 4 frames are Ryu\'s: a jab, a reversal or a jump gets in first; a guard still has to be low.' },
  { id: 'thr1', bad: true, name: 'Throw on frame 1 (option select)', short: 'Throw f1', desc: 'Magneto presses →+HP on frame 1. Ryu can\'t be thrown until frame 4, and a throw input with nothing to throw is the button\'s normal: Magneto does his standing HP. Against a throwable Ryu it is a throw: one input, two outcomes.' },
];

export const DEFENCES: Option[] = [
  { id: 'sg', name: 'Hold ← (stand guard)', short: '← guard', desc: 'Hold back, away from Magneto: a standing guard once one of his attacks is out, a walk back until then.' },
  { id: 'cg', name: 'Hold ↙ (crouch guard)', short: '↙ guard', desc: 'Hold down-back: a crouching guard once an attack is out, a crouch until then.' },
  { id: 'xg', name: 'Hold → (guard the cross-up)', short: '→ guard', desc: 'Hold toward the side Magneto started on: the guard for a Magneto who lands behind, a walk toward him otherwise.' },
  { id: 'ub', name: 'Hold ↖ (guard or jump back)', short: '↖ OS', desc: 'An option select: with an attack out the guard check comes first, so Ryu blocks standing and a meaty low hits him; with none he jumps back, and an attack during his 4 pre-jump frames still turns the jump into a guard.' },
  { id: 'cnj', name: 'Jump straight up', short: '↑ jump', desc: 'Hold up, then guard in the air (the chicken guard). The jump starts on frame 1 and leaves the ground after 4 frames, but from its first frame Ryu has the jump\'s hurt box, clear of the floor: lows pass under him. Highs, mids and throws still get him on the ground frames. ← is held from frame 5, his first frame off the ground: an attack that reaches him in the air is air-guarded, and he lands ready to act, a Shoryuken on landing if Magneto is still recovering. ← any earlier, in the pre-jump, is the ↖ row: with an attack out it turns into a standing guard. The same jump with no air guard is a second-step choice.' },
  { id: 'cfj', name: 'Jump forward', short: '↗ jump', desc: 'Hold up-forward, then guard in the air: the same low-proof jump start as ↑, carrying Ryu toward and over Magneto, and ← (away from Magneto, wherever he is) from frame 5. Up-back is not the same: with an attack out it is a standing guard first (the ↖ row). The same jump with no air guard is a second-step choice.' },
  { id: 'nj', name: 'Jump straight up, no air guard', short: '↑ no guard', stepOnly: true, desc: 'Hold up. The jump starts on frame 1 and leaves the ground after 4 frames, but from its first frame Ryu has the jump\'s hurt box, clear of the floor: lows pass under him. Highs, mids and throws still get him on the ground frames.' },
  { id: 'fj', name: 'Jump forward, no air guard', short: '↗ no guard', stepOnly: true, desc: 'Hold up-forward: the same low-proof jump start as ↑, carrying Ryu toward and over Magneto. Up-back is not the same: with an attack out it is a standing guard first (the ↖ row).' },
  { id: 'tech', name: 'Throw attempt (→ held, HP mashed)', short: 'Throw', desc: 'Ryu goes for a throw: hold forward and mash HP from frame 5 to 29, then hold back to guard. With Magneto in reach it throws him. If Magneto throws first, a press in the 4 frames after the throw\'s 10-frame freeze breaks it (the presses cover the latest throw, frame 5, and its break window: a break registers by 27). With no one in reach, the →+HP comes out as his stepping punch.' },
  { id: 'pb', name: 'Hold ↙, press LP+HP (push block)', short: '↙ PP', desc: 'With an attack out on frame 1 Ryu crouch-guards, and LP+HP during the blockstun is a push block. With none he only crouches, and in a crouch LP+HP is his cr.HP (normals are checked before the dash there), not a back dash (measured).' },
  { id: 'srk', name: 'Shoryuken', short: 'DP', desc: 'Ryu enters →↓↘ + LP while getting up. With True Reversals it comes out on frame 1. In the original game the press during the get-up is refused; the earliest a special can come out is frame 2, pressed on exactly that frame.' },
  { id: 'mash', name: 'Mash cr.LP', short: 'Mash', desc: 'Hold ↓ and press LP again and again from before frame 1. Normals are never held over from the get-up, and a press on frame 1 itself is lost, so the first jab starts on frame 2 (measured).' },
  { id: 'tag', name: 'Raw tag (LP+LK: partner 1)', short: 'Raw tag', desc: 'LP+LK on the same frame: Ryu leaves and his first partner, here Captain Commando, jumps in attacking (HP+HK brings the second). Only on the ground, free, and with no partner on screen: never once an assist has been called. In the original game the earliest press that counts is frame 2, so the tag is mashed or timed; with True Reversals one pressed on exactly frame 1 starts there. From its first frame Ryu can\'t be hit or thrown.' },
  { id: 'roll', off: true, name: 'Roll attempt (no roll after a slam)', short: 'Roll?', desc: 'Enter ← ↙ ↓ + a button while knocked down, the forward roll\'s input. The game reads it only as he lands (dm_buttobi_down, dm_slam_down: the roll needs ukemi_flag, which every knock-flying and slam reaction sets, dm_blow_set and dm_down_set, and the input made before that frame). Entered while he lies there it does nothing: Ryu stands on frame 1 holding nothing, and every setup lands as on a Ryu who does nothing (measured).' },
];
/** Ryu's rows in the matrix (the jumps with no air guard are second-step choices of the jumps that
 *  guard; the roll isn't one: after this knockdown there is none) */
/* Up on frame 1, then a move on frame 2 (truelow.json): the jump's start-up passes over a low, and a special
   may start out of it. First step only, its verdicts and scenes the recordings' (cast_measured.json, traced.ts) */
interface UpMove { id: string; move: string; input: string; starts: string }
const UP_MOVES = TRUELOW.rows.ryu as unknown as UpMove[];
export const isUpRow = (d: string) => d.startsWith('up_');
/** which up directions a row's input takes (measured: Magneto's cr.LK from the front, and crossing up) */
export const upInput = (input: string) => (input.startsWith('360°') ? 'It has to be straight up: with up-forward the throw doesn\'t come out.' : 'Up-forward works as well as up.')
  + ' When the attacker crosses up with a low, only straight up gets over it, and the motion goes toward the side he faced as he fell.';
const UP_ROWS: Option[] = UP_MOVES.map(m => ({ id: m.id, name: `↑ on frame 1, then ${m.move} on frame 2 (${m.input})`, short: `↑ ${m.move}`,
  desc: `Ryu enters the motion while getting up, holds ↑ on frame 1 and presses the button on frame 2. A low passes under the jump's start-up, and the ${m.move} comes out of it. ${upInput(m.input)}` }));
export const ROWS = DEFENCES.filter(d => !d.stepOnly && !d.off).flatMap(d => d.id === 'srk' ? [d, ...UP_ROWS] : [d]);

/** what happens between them, from Ryu's side; `why`: the measured reason a cell's verdict
 *  stands although the frame advantage afterwards points the other way (or anywhere, when even) */
type Ev = { why?: string } & (
  | { k: 'hitR'; at: number; how: 'hi' | 'lo' | 'cr' | 'air'; by: 'mag' | 'psy'; pre?: number; confirm?: number }
  | { k: 'blk'; at: number; from: number; crouch: boolean; by: 'mag' | 'psy'; more?: number; pb?: boolean; then?: number; miss?: number; air?: boolean; land?: number }
  | { k: 'thrR'; at: number }
  | { k: 'tech'; at: number }
  | { k: 'thrM'; at: number }
  | { k: 'hitM'; at: number; air?: boolean; by: 'srk' | 'jab' | 'chp' | 'cap' | 'step' }
  | { k: 'hitPsy'; at: number; then: number }
  | { k: 'trade'; at: number; then: number }
  | { k: 'punish'; at: number; blocked?: number; by?: 'slp' | 'crlp' }
  | { k: 'esc' }
  | { k: 'race'; at: number }
  | { k: 'tag'; at: number; how: 'hit' | 'block' | 'psy'; start: number; in: number }
  | { k: 'none'; blocked?: number });

/** cap: with Ryu's assist call, what Captain Commando's Corridor did (measured, wakeup_call.json) */
export type CapFate = 'leave' | 'hit' | 'block' | 'whiff';
/** lead: the side is only who is free first, by that many frames (+ Magneto), nothing landing */
interface Verdict { side: Side; short: string; title: string; why: string[]; ev: Ev; cap?: CapFate; lead?: number }

export interface Outcome extends Verdict { rows: Row[]; plan: Plan }

/* ---------- the rules, in words: each line cites the code that does it ---------- */
const W = {
  prox: 'Ryu only guards once one of Magneto\'s side\'s attacks is out (proximity guard: pl_guard_req_ck asks em_atck_out_ck, which looks for any attacking frame in the last frame\'s hit list). Holding back with nothing out is a walk.',
  proxOn: 'The attack\'s frames are flagged as an attack from its first start-up frame (cg_atck_flag 0x80), so Ryu is already guarding on the frame it becomes active.',
  low: 'A low (guard type 4) is only blocked crouching with down held (guard_ck).',
  ovh: 'An overhead (guard type 2) is only blocked standing (guard_ck).',
  mid: 'A mid is blocked standing or crouching.',
  noDir: 'guard_ck never asks where the attack comes from, only how Ryu stands: the direction matters only for whether his stick counts as "back".',
  cross: 'Magneto is more than 14 dots behind Ryu before Ryu\'s frame 1 runs (Ryu moves first that frame), so Ryu turns to face him as the get-up ends (pl_turn_ck\'s DOT_X(14)): back is the other way, toward where Magneto started (measured).',
  thrProt: 'Ryu can\'t be thrown during the get-up (catch_ng_timer each frame) nor on his first 3 free frames (nml_catch_ng_timer counts 3, 2, 1), so frame 4 is the first throwable one if Ryu\'s side moves first that frame (the order swaps every frame, pl_list_set), else frame 5. Here Ryu moves first on frame 4 (measured).',
  thrGuard: 'A fighter in guard can\'t be thrown (catch_ck refuses N_GUARD), but with no attack out Ryu isn\'t guarding: he is walking or crouching, and can be thrown.',
  thrFirst: 'Throws are settled in the fighters\' own moves, before the frame\'s hit check (play_move: all_work_move, then hit_ck0), so a throw on a frame beats an attack that becomes active on that frame.',
  thrToHP: 'So no throw: catch_ck finds nothing it may throw, and the failed throw input comes out as the button\'s normal (pl_nml_atck_ck), Magneto\'s standing HP.',
  tech: 'The thrower freezes for 10 frames as he grabs (hit_stop = 10); then, for 4 frames, ← or → held with HP or HK pressed breaks the throw (pl_catch_escape). Both are knocked apart.',
  jumpGround: 'A jump spends its first 4 frames on the ground (the pre-jump: act_jump keeps STANCE_STAND while the frame\'s cg_type is set), so Ryu can still be thrown, and hit by anything that reaches his jump\'s hurt box, until frame 5.',
  jumpLow: 'From the jump\'s first frame Ryu\'s hurt box is one box 30 to 90 dots above the floor (box set 6); standing, his lowest box reaches the floor. Magneto\'s cr.LK hit box spans 0 to 16 dots up and passes under him.',
  jumpF1: 'Up held as the get-up ends starts the jump on frame 1 itself (pl_stand_ret, then the second pass that frame), so the jump\'s box is in place before frame 1\'s hit check.',
  jumpHigh: 'The ↓+LK comes down from above and reaches the jump\'s box: only lows are crushed.',
  ubNoCrush: 'With ↖ and an attack out, pl_stand_ret\'s guard check (back held) comes before the jump: Ryu guards standing, which loses to a low. ↑ and ↗ hold no back, so they jump.',
  chickenLand: 'A chicken guard: the air guard cuts the jump short. Ryu drops and is free on frame 41 after a guard on 12, and on 28 after one on 6, while the blocked s.HP keeps Magneto busy until 50 and 44. A Shoryuken on landing starts on 45 and 32 (its motion entered on the ground: one entered in the air is gone on landing), still inside Magneto\'s recovery, but the guard has pushed them apart and it misses (measured).',
  jumpGuard: 'During the pre-jump the guard check still runs, so an attack that comes out then turns ↖ into a standing guard.',
  guardFirst: 'The standing checks run in the order super jump, dash, attacks, guard, turn, jump, crouch, walk: with an attack out, ↖ is a guard before it is a jump.',
  pbIn: 'In guard, LP+HP goes to dash_cancel_ck: within 20 frames of a blocked hit (guard_back_flag) it is a push block, which pushes the attacker back about 212 dots over 27 frames (act_guard_back).',
  pbDash: '↙ makes Ryu crouch on frame 1, or crouch-guard if an attack is out. In a crouch normals are checked before the dash (act_crouching), so LP+HP is his cr.HP, not a back dash; only in guard does it go to dash_cancel_ck and push-block. LP+HP goes in from frame 3 (a press on frame 1 is lost, or a back dash with an assist called, measured), and the cr.HP it starts there is active from about frame 12.',
  pbWho: 'A push block moves the fighter whose attack was blocked (dm_at_w): against an assist it pushes Psylocke, not Magneto.',
  tr: 'True Reversals keeps the button pressed in the last 10 frames of the get-up and feeds it to the command reader on frame 1 (tools/true_reversal.py), so the Shoryuken starts on frame 1.',
  van: 'In the original game the Shoryuken pressed during the get-up is refused (sp_ok_ck refuses specials in N_GET_UP) and the press is gone by frame 1, so Ryu stands up holding ↘: crouching, not guarding.',
  van2: 'Even a press on frame 1 is late: the command is read while Ryu is still getting up (pl_wait_com_ck runs before the act, and the second pass that frame sees no new press), so the earliest a special can start is frame 2.',
  van2lose: 'So even a perfect press loses here: the attack is active on frame 1, before the Shoryuken can start.',
  f2: 'Without True Reversals Ryu\'s best is the motion as the get-up ends and LP on exactly frame 2 (a one-frame window): the Shoryuken starts on frame 2, a frame after the True Reversals one, with the same invincibility (measured).',
  turnStand: 'The get-up ends standing, so the turn on frame 1 is the standing one (pl_turn_ck: N_TURN), and the act ends there, before it reads the stick: whatever he holds, the j.HK hits him standing (measured: the standing reaction in every cell).',
  tjfCrouch: 'Against a fighter crouching on frame 1 the tri-jump is timed a frame earlier, so the ↓+LK meets the crouch on frame 1 (timed for a standing one it reaches a crouch on frame 2, inside the Shoryuken\'s invincibility).',
  van2win: 'A press on exactly frame 2 would beat this, as the True Reversals Shoryuken does.',
  facing: 'Ryu still faces the way he fell, and the motion was read that way (pl_sw_new is turned by the facing), so the Shoryuken goes up in front of him, away from Magneto.',
  jabNot: 'Normals are not held over from the get-up (the command buffer is for specials), and a press on frame 1 is read while Ryu is still getting up, so it is lost too: the earliest jab starts on frame 2 (measured: a single press on any frame from -4 to 1 starts nothing; on 2 it starts).',
  rollNone: 'No roll here: the roll is taken only as he lands from the knockdown (dm_buttobi_down, dm_slam_down, once sjump_ukemi_ck has read the input), and this one is entered while he lies there, so it does nothing. Ryu rises as usual and stands on frame 1 with nothing held (measured).',
  crhpUp: 'The cr.HP is the launcher: its hit box swings up from the floor, so it reaches a jump\'s first frames, before Ryu leaves the ground.',
  slpHigh: 'The s.LP\'s hit box (box 17) sits 88 to 102 dots up. Crouching, Ryu\'s boxes stop at 68 (box sets 4 and 5), so it passes over him; standing, his top box reaches 94, so it hits.',
  slpJump: 'The jump\'s box reaches 90 dots up and the s.LP\'s starts at 88: they overlap on the pre-jump frames, so it hits, and once Ryu rises more of him is in reach. A jump only escapes what stays under 30 dots.',
  asst: 'An assist\'s attack counts for proximity guard like Magneto\'s own (em_atck_out_ck checks every work on his side).',
  crossAsst: 'On frame 1 Magneto is in the air more than 14 dots behind Ryu. pl_guard_req_ck takes back from target_w, the opposing point (Magneto), whoever attacks: back is away from Magneto, toward Psylocke and her blade. guard_ck never asks where the attack comes from.',
  asstFree: 'Magneto is free while Psylocke attacks: he can punish whatever Ryu does with it.',
  capIn: 'An assist press is kept for 16 frames (partner_ck), which carries the call through the get-up to frame 1: pressed anywhere from frame -13 to -2, Captain Commando jumps in on frame 1 (measured; pressed on -14 the count runs out and he doesn\'t come; pressed on frame 1 he comes on 4). Calling him doesn\'t stop Ryu guarding.',
  capLand: 'Captain Commando lands on frame 23 and starts the Captain Corridor, which reaches Magneto on frame 37 (measured).',
  capFree: 'Ryu is hit before Captain Commando lands, but a single light hit\'s stun ends on frame 22, so Ryu is free on 23, the frame Captain Commando lands (measured): an assist looks at its point only on that frame, so he attacks.',
  capHeld: 'Blocking the Corridor holds Magneto in guard until frame 68 (measured), long after Ryu is free: nobody is hit, and Ryu is ahead on block.',
  tagRule: 'LP+LK on the same frame is the raw tag to the first partner, HP+HK to the second (pl_change_ck): on the ground, free to act, the partner alive and none of the team\'s partners on screen.',
  tagOne: 'The raw tag needs every partner off the screen (pl_change_ck: be_cnt), so once an assist has been called the press does nothing until he has left (measured, with and without True Reversals).',
  tagF2: 'The get-up refuses it, and a press is not kept: the earliest that counts is frame 2 (measured: a press on any frame from -6 to 0 does nothing, one on 1 is a normal, one on 2 is the tag). Mashing LP+LK every other frame gets it.',
  tagTR: 'With True Reversals LP+LK pressed on exactly frame 1 starts the tag on frame 1. One pressed earlier in the get-up is not kept, and holding the buttons does nothing (measured).',
  tagSafe: 'From the tag\'s first frame Ryu can\'t be hit or thrown (measured: the attacks and the throw pass through him).',
  next: 'The first decision ends at the first block or hit: what either side does after it is the second step\'s.',
  launch: 'A hit confirm: the launcher\'s hit is seen in time to act on. Magneto, holding ↑ through the hit stop, super jumps after him (on the ground 12 to 15, in the air from 16): his j.HK, pressed on 17, hits Ryu on 23 and knocks him away, and Magneto air dashes ↘ (LP+HP) out of its hit stop, landing on 67 while Ryu is still in the air: the infinite\'s setup (measured). The cell is Magneto\'s, with no second step.',
  capLeave: 'Captain Commando lands on frame 23 to find Ryu still hit or thrown, and leaves without attacking. An assist looks at its point once, on the frame it lands (act_change_assist_move): a point being thrown or hit (in hit stun, launched or knocked down) sends it away; anything else, guarding included, starts its attack, which then plays out whatever happens to the point.',
  capBlock: 'Magneto is free and guards: he blocks the Corridor on frame 37 (measured). Captain Commando is in reach from his landing on 23 and, as an assist, can\'t guard (guard_ng_ck): Magneto could hit him instead (the assist kill).',
};

/** Ryu's raw tag against each of Magneto's setups, as measured (tests/autotest/test_wakeup_tag.py):
 *  the frame the tag starts, the partner's first frame on screen, the frame his attack meets someone and
 *  how, the frames Magneto and he are free on. Key: the setup, '.tr' with True Reversals. The
 *  setups missing hit Ryu on frame 1, before the press on 2 counts */
const TAG_CELLS: Record<string, { start: number; in: number; at: number; how: 'hit' | 'block' | 'psy'; mag?: number; cap: number }> = {
  thr4: { start: 2, in: 19, at: 28, how: 'hit', cap: 89 }, thr1: { start: 2, in: 19, at: 28, how: 'hit', cap: 89 },
  bait: { start: 2, in: 19, at: 33, how: 'block', mag: 61, cap: 89 }, late: { start: 2, in: 19, at: 31, how: 'block', mag: 59, cap: 89 },
  dashpsy: { start: 2, in: 19, at: 23, how: 'psy', mag: 38, cap: 89 },
  'meaty.tr': { start: 1, in: 19, at: 31, how: 'block', mag: 59, cap: 89 }, 'slp.tr': { start: 1, in: 19, at: 31, how: 'block', mag: 59, cap: 89 },
  'crhp.tr': { start: 1, in: 19, at: 32, how: 'hit', cap: 89 }, 'tjf.tr': { start: 1, in: 19, at: 31, how: 'block', mag: 59, cap: 89 },
  'tjx.tr': { start: 1, in: 18, at: 30, how: 'block', mag: 58, cap: 88 }, 'thr4.tr': { start: 1, in: 19, at: 28, how: 'hit', cap: 89 },
  'thr1.tr': { start: 1, in: 19, at: 28, how: 'hit', cap: 89 }, 'bait.tr': { start: 1, in: 19, at: 33, how: 'block', mag: 61, cap: 89 },
  'late.tr': { start: 1, in: 19, at: 31, how: 'block', mag: 59, cap: 89 }, 'dashpsy.tr': { start: 1, in: 18, at: 22, how: 'psy', mag: 38, cap: 88 },
};
const tagCell = (a: string, tr: boolean) => TAG_CELLS[a + (tr ? '.tr' : '')];

const blockAdv = (stun: number, m: MoveData, contact: number) => stun - (m.total - contact);
/** Magneto's wake-up normals blocked on their first active frame, measured in the game
 *  (tests/autotest/test_framedata.py). The cr.LK agrees with blockAdv. The s.LP is 2 better:
 *  its contact frame has a jump code, and during the hitstop pl_frame_jump keeps running that
 *  frame's timer and loops it (pl_sub.c), so the move ends 2 frames sooner. The s.HK hits twice
 *  when blocked (again on its 19th frame, after the first hitstop) and the guard stun starts over. */
export const BLOCK_ADV = { magCrLK: -1, magSLP: 2, magSHK: -9 } as const;
/** the Shoryuken's frames to landing: the animation (40) and its wait for the ground (profile.ts landWaitOf) */
export const SRK_LAND = 55;
/** how far forward the Shoryuken lands, dots (its act's speeds: 44) */
export const SRK_X = Math.round(landWaitFlight(landWaitOf(RYU, 21, 2)!).x);
/** acts whose fall steps the animation only while its frame has no mark (cg_type 0), so the first
 *  marked frame it reaches in the air waits there for the ground, then plays on (s_pl00.c
 *  shouryu_fall). Their start-up plays on to the first unmarked frame (shouryu_start), which leaves
 *  the ground with the act's speeds, in dots a frame (shouryu_init: x slows until its speed would
 *  turn, shouryu_jump; shouryu_gravity: from the top the fall's gravity). Of the cast only Ryu's
 *  Shoryuken does this; the same code is in Ken's and Akuma's Shoryuken and some 30 other acts. A
 *  fighter's jump-ins step every frame and go back to the jump's pose at their end (pl_jump_ret),
 *  and the knock-downs hold by their animation's loop (CG_END), so neither needs it. */
// (the acts and their speeds, by character and animation: profile.ts landWaitOf; Ryu's, Ken's and
// Akuma's Shoryuken)
/** a land-wait act's segments (profile.ts landWaitOf) from at, n frames (cut there): on the ground to its first unmarked
 *  frame, the rise to its first marked frame after that, that frame held (still) to the landing,
 *  then the rest of the animation; the motion is the act's own (traced: measured.ts keeps it) */
export function landWait(C: CharData, g: number, i: number, w: LandWait, at: number, n: number, base: Seg): Seg[] {
  const fr = chain(C, animAt(C, g, i)).frames, mark = (f: Frame) => parseInt(f[2].substr(2, 2), 16) !== 0;
  let e = 0, lift = -1, hold = -1;
  for (const f of fr) {
    if (lift < 0 && !mark(f)) lift = e;
    else if (lift >= 0 && hold < 0 && mark(f)) hold = e;
    e += dur(f);
  }
  if (lift < 0 || hold < 0) return [{ ...base, at, n }];
  // the act's motion from the frame it leaves the ground, until it lands
  const ys = [0], xs = [0];
  for (let vy = w.vy, ay = w.ay, vx = w.vx, x = 0, y = 0; ys.length < 200;) {
    y += vy; const old = vy; vy += ay; if (old >= 0 && vy < 0) ay = w.fall;
    if (vx * w.vx > 0) { x += vx; vx += w.ax; }
    ys.push(Math.max(0, y)); xs.push(x);
    if (y <= 0) break;
  }
  const land = lift + ys.length - 1, X = (t: number) => base.x0 + base.face * xs[Math.min(xs.length - 1, Math.max(0, t - lift))];
  const Y = (t: number) => { const k = Math.min(ys.length - 1, Math.max(0, t - lift)), j = Math.floor(k); return ys[j] + (ys[Math.min(ys.length - 1, j + 1)] - ys[j]) * (k - j); };
  const part = (a: number, b: number, o: Partial<Seg>): Seg => {
    const y0 = Y(a), y1 = Y(b);
    return { ...base, at: at + a, n: b - a, x0: X(a), x1: X(b), y0, y1, arc: Y((a + b) / 2) - (y0 + y1) / 2, ...o };
  };
  const tint = base.tint && base.tintN != null ? (a: number) => ({ tintN: Math.max(0, base.tintN! - a) }) : () => ({});
  // (the rise in fours: across it slows as it rises)
  const rise = Array.from({ length: Math.ceil((hold - lift) / 4) }, (_, k) => lift + 4 * k).map(a => part(a, Math.min(hold, a + 4), { e0: a, ...tint(a) }));
  const segs = [part(0, lift, { e0: 0 }), ...rise, part(hold, land, { e0: hold, still: true, ...tint(hold) }),
    { ...base, at: at + land, n: Math.max(1, e - hold), x0: X(land), x1: undefined, y0: 0, y1: 0, arc: 0, e0: hold, ...tint(land) }];
  // (one the cut ends goes as far as its motion has come by then: the fall isn't hurried)
  return segs.filter(z => z.at < at + n && z.n > 0).map(z => z.at + z.n <= at + n ? z
    : z.at - at >= land ? { ...z, n: at + n - z.at } : { ...z, ...part(z.at - at, n, {}), e0: z.e0, still: z.still, ...tint(z.at - at) });
}
const fmt = (n: number) => (n > 0 ? '+' : '') + n;

/** a cr.LK leaves the one it touches 1 frame ahead (2 against a jab mash): too few to use */
const ONE_FRAME = (who: 'hit' | 'block') => `After the ${who === 'hit' ? 'hit' : 'block'} Ryu is 1–2 frames ahead, too few to use: his fastest attack, the cr.LP, is active on its 4th frame, by when Magneto is guarding (measured: an immediate jab is blocked on frame 27, and so is the stepping punch a throw attempt turns into).${who === 'hit' ? ' The hit itself is the gain.' : ''}`;

/** who is free first after a cell where nothing else lands: Magneto's frames ahead (negative:
 *  Ryu's), measured by the wake-up tests (tests/autotest/wakeup_results/magneto_ryu.json, adv).
 *  Even means both back in neutral on the same frame: any lead makes that side ahead */
const LEAD_AFTER: Record<string, number> = {
  'meaty.cg': -1, 'late.cg': -1, 'psy.cg': 22, 'thr1.cg': -9, 'thr1.sg': -9,
  'thr1.ub': -9, 'thr4.ub': -9, 'bait.pb': 5, 'meaty.pb': 16, 'psy.pb': 32,
  'dashpsy.fj': 17, 'dashpsy.srk': 10, 'dashpsy.tech': 17, 'dashpsy.xg': 17,
  'crhp.sg': -14, 'crhp.cg': -14, 'crhp.ub': -14, 'crhp.pb': 20, 'dashpsy.cfj': 17,
  'thr4.cnj': -9, 'thr4.cfj': -9, 'thr1.cnj': -16, 'thr1.cfj': -16,
};
/** a lead in words, for a cell's colour */
const W_LEAD = (n: number) => `Measured: ${n > 0 ? 'Magneto' : 'Ryu'} is free ${Math.abs(n)} frame${Math.abs(n) === 1 ? '' : 's'} first. Nobody is hit, so the cell is neutral; the lead is ${n > 0 ? 'his' : 'Ryu\'s'} frame advantage on block.`;

/** the cell's verdict, with the measured reason where one side is a frame or two ahead of what
 *  the verdict says: after a cr.LK, whether it hit or was blocked */
function judge(a: string, d: string, tr: boolean, F: Moves): Verdict {
  if (isUpRow(d)) return upVerdict(a, d);
  const v = judgeCell(a, d, tr, F);
  if (d === 'tag') return v;
  // the cells measured with Ryu 1-2 frames ahead afterwards (the wake-up tests' advantage)
  const after: Record<string, string[]> = { meaty: ['sg', 'xg', 'srk', 'roll', 'tech', 'mash', 'cg'], late: ['sg', 'xg', 'roll', 'pb', 'cg'], slp: ['sg'], tjf: ['sg'], tjx: ['xg', 'tech'], psy: ['sg'] };
  const hitFirst = v.ev.k === 'hitR' || (v.ev.k === 'blk' && v.ev.then !== undefined);
  if (!tr && !v.ev.why && after[a]?.includes(d)) v.ev.why = ONE_FRAME(hitFirst ? 'hit' : 'block');
  // nothing lands, but one side is free first: that side is ahead
  const lead = v.side === 'N' && !(tr && d === 'srk') ? LEAD_AFTER[`${a}.${d}`] : undefined;
  if (lead) return firstLevel({ ...v, short: `${v.short}, ${lead > 0 ? 'Magneto' : 'Ryu'} +${Math.abs(lead)}`, why: [...v.why, W_LEAD(lead)], lead });
  return firstLevel(v);
}

/** an up row's cell, as Flycast played it */
function upVerdict(a: string, d: string): Verdict {
  const m = UP_MOVES.find(x => x.id === d)!, v = (CASTM as unknown as { ryu?: Record<string, { side: Side; short: string; title: string; ev: unknown; why?: string[] }> }).ryu?.[`${a}|${d}|0`];
  if (!v) return { side: 'N', short: '…', title: 'Not tested yet', why: [], ev: { k: 'none' } };
  return { side: v.side, short: v.short, title: v.title, ev: v.ev as Ev, why: [`Up on frame 1 starts the jump: its hurt box is clear of the floor, so a low passes under it. The ${m.move} starts out of it on frame ${m.starts}.`, ...(v.why ?? [])] };
}

/** with the call, Magneto's cr.LK after a dash starts on its sixth frame (measured) */
const DASH_LOW = 6;

/** the first decision ends at its first block or hit: a follow-up after it (Magneto's low after a
 *  block, his punish after Ryu's blocked attack, his answer after Ryu hits Psylocke) is the
 *  second step's. A block followed by Magneto's attack is a block, with him ahead */
function firstLevel(v: Verdict): Verdict {
  const e = v.ev, block = (e.k === 'blk' && e.then !== undefined) || (e.k === 'punish' && e.blocked !== undefined);
  if (!block && !((e.k === 'hitPsy' || e.k === 'trade') && e.then !== undefined)) return v;
  return { ...v, title: v.title.split(/; |, then /)[0], ...(block ? { side: 'N' as Side, short: 'block, Magneto ahead' } : {}),
    why: [...v.why, W.next] };
}

/** the frame of a verdict's first block or hit, where it has one before the Corridor can matter */
function firstAt(e: Ev): [number, string] | undefined {
  switch (e.k) {
    case 'hitR': return [e.at, 'Ryu is hit'];
    case 'blk': return [e.at, e.by === 'psy' ? 'Ryu blocks the Psy-Blade' : 'Ryu blocks'];
    case 'punish': return e.blocked !== undefined ? [e.blocked, 'Magneto blocks'] : undefined;
    case 'hitPsy': case 'trade': return [e.at, 'Ryu hits Psylocke'];
  }
  return undefined;
}

type CallCell = { fate: CapFate; ryu_hit?: number; mag_hit_after?: number; damage?: Record<string, number>; events?: [number, string][] };
const CALLS = (CALL as unknown as { cells: Record<string, CallCell> }).cells;
/** the measured call cell: Magneto's option, Ryu's, True Reversals (which only changes the Shoryuken) */
export const callCell = (a: string, d: string, tr: boolean): CallCell | undefined => CALLS[`${a}.${d}${tr && d === 'srk' ? '.tr' : ''}`];

/** Ryu's assist call: the cell without it, then what Captain Commando does (measured in every
 *  cell, tests/autotest/test_wakeup_assist.py 'call:'). He is in from frame 1 whatever Ryu does;
 *  he leaves if Ryu is hit or thrown when he lands (23); else his Corridor reaches Magneto on 37 */
function judgeCall(a: string, d: string, tr: boolean, F: Moves): Verdict {
  // (the assist on screen refuses the tag: not a choice with the call on, Explorer.tsx)
  if (isUpRow(d)) {
    const u = calledCell('magneto', 'ryu', a, d, false);
    if (!u) return { side: 'N', short: '…', title: 'Not tested with the assist call', why: [], ev: { k: 'none' } };
    return { side: u.side, short: u.short, title: u.title, ev: u.ev as Ev, why: [`Played in Flycast: ${u.title}.`, ...callWhy(u, 'Ryu', false)] };
  }
  if (d === 'tag') return { side: 'N', short: 'not possible', title: 'No raw tag while the assist is on screen', why: [W.tagOne], ev: { k: 'none' } };
  const g = judge(a, d, tr, F), c = callCell(a, d, tr);
  const V = (side: Side, short: string, title: string, why: string[], ev: Ev, cap: CapFate): Verdict => ({ side, short, title, why: [...g.why, W.capIn, ...why], ev, cap });
  if (!c) return { ...g, cap: undefined };
  const BUSY: Record<string, string> = {
    crhp: 'Magneto is still recovering from the blocked cr.HP when it arrives.',
    thr1: 'Magneto is still recovering from the s.HP when it arrives.',
    thr4: 'Magneto\'s throw found Ryu in the air and came out as s.HP; he is still recovering from it when the Corridor arrives.',
    psy: 'Captain Commando lands between them on frame 23, and his body pushes Magneto back about 35 units as Magneto dashes in: the dash cr.LK misses (measured). The Corridor then hits Magneto and Psylocke.',
  };
  // a block or hit before the Corridor reaches Magneto (37) is the first decision's outcome, as
  // without the call; what the Corridor (or a later hit of Ryu's) does then is the second step's.
  // Except a Corridor that hits Magneto after Ryu only blocked: Magneto is punished unless he
  // cancels his move, so the cell is Ryu's (the cancel is the second step's, SecondStep.tsx)
  const ryuHit = (c.events ?? []).filter(([f, k]) => (k === 'ryu_hit' || k === 'ryu_thrown') && f < 37).map(([f]) => f)[0];
  const first: [number, string] | undefined = ryuHit !== undefined ? [ryuHit, 'Ryu is hit'] : firstAt(g.ev);
  const punished = c.fate === 'hit' && ryuHit === undefined && g.ev.k !== 'hitR';
  if (first && first[0] < 37 && !punished && g.ev.k !== 'thrR' && g.ev.k !== 'tech' && g.ev.k !== 'thrM')
    return V(g.side, g.short, g.title, [c.fate === 'leave' ? W.capLeave : W.capLand, `${first[1]} on frame ${first[0]}, before the Corridor reaches Magneto on 37: what follows is the second step's.`], g.ev, c.fate);
  switch (c.fate) {
    case 'leave':
      return V(g.side, g.short, `${g.title}; Captain Commando leaves`, [W.capLeave], g.ev, 'leave');
    case 'hit':
      if (c.ryu_hit !== undefined)
        return V('R', 'Corridor', 'Magneto\'s punish is cut short: the Corridor hits him', [W.capLand, `Magneto's punish lands on frame ${c.ryu_hit}, but the Corridor has already started and hits him on 37, mid-combo (measured).`], { k: 'trade', at: c.ryu_hit, then: 37 }, 'hit');
      // (Ryu's own hit came first: the cell is that hit's)
      if (g.ev.k === 'hitM') return V(g.side, g.short, `${g.title}; the Corridor hits Magneto too`, [W.capLand], g.ev, 'hit');
      return V('R', 'Corridor', `${g.ev.k === 'blk' ? 'Blocks' : g.title}; the Corridor hits Magneto`, [W.capLand, BUSY[a] ?? 'Magneto is busy when it arrives.', 'Measured in the game.'], { k: 'hitM', at: 37, by: 'cap' }, 'hit');
    case 'block':
      if (c.mag_hit_after !== undefined)
        return V('R', 'Corridor', 'Magneto blocks the Corridor; the stepping punch hits him in its guard stun', [W.capLand, W.capBlock, `Ryu's throw attempt finds no one and ends in a stepping punch, which hits Magneto on frame ${c.mag_hit_after} while the Corridor holds him in guard (measured).`], { k: 'hitM', at: c.mag_hit_after, by: 'step' }, 'block');
      // held in guard until 68, Magneto falls behind; a cell stays his or Ryu's only where one of them was hit or thrown
      return g.side !== 'N' ? V(g.side, g.short, `${g.title}; Magneto blocks the Corridor`, [W.capLand, ...(g.ev.k === 'hitR' && g.ev.at < 23 ? [W.capFree] : []), W.capBlock], g.ev, 'block')
        : V('N', 'block, Ryu ahead', `${g.title}; Magneto blocks the Corridor, held in guard until 68`, [W.capLand, W.capBlock, W.capHeld], g.ev, 'block');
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
  const lkAdv = BLOCK_ADV.magCrLK, crhp = F.magLaunch, slp = F.magSLP;
  const slpAdv = BLOCK_ADV.magSLP, crhpAdv = blockAdv(18, crhp, crhp.startup);
  const crhpBlk = `Blocked on its first active frame the cr.HP leaves Magneto at ${fmt(crhpAdv)} (measured: Ryu free on 30, Magneto on 44): 18 frames of guard stun for a heavy against ${crhp.total - crhp.startup} still to run.`;
  const srkAdv = blockAdv(18, srk, srk.startup);
  const hit = (at: number, how: 'hi' | 'lo' | 'cr' | 'air', by: 'mag' | 'psy' = 'mag', pre?: number): Ev => ({ k: 'hitR', at, how, by, pre });
  const blk = (at: number, crouch: boolean, by: 'mag' | 'psy' = 'mag', o: { from?: number; more?: number; pb?: boolean; then?: number; why?: string; air?: boolean; land?: number } = {}): Ev => ({ k: 'blk', at, from: o.from ?? at, crouch, by, more: o.more, pb: o.pb, then: o.then, why: o.why, air: o.air, land: o.land });
  // why an even cell stays even although one side is ahead: the follow-ups tried, measured
  const R_FAR = 'Ryu is ahead, but Magneto is about 217–255 units away: Ryu\'s jab, s.HP and a walk-in cr.LK don\'t reach before Magneto can guard, a Hadouken is blocked, and a walk-up throw comes long after Magneto is free (measured, Magneto guarding).';
  const M_MISS = 'Magneto is ahead, but nothing he has reaches Ryu in time: cr.LK, the s.LP blast and a dash cr.LK all miss (measured).';
  const LO15 = 'Magneto lands on frame 12, 11 frames ahead after the block (measured): his cr.LK, a low, hits the standing guard on frame 15, inside Ryu\'s guard stun (measured).';
  const LO19 = 'Magneto is free on frame 16, 10 frames ahead after the block (measured): his cr.LK hits on frame 19 (measured).';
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
      case 'crhp': return guardsFront ? V('N', 'block', `Blocked ${stand ? 'standing' : 'crouching'}: Magneto ${fmt(crhpAdv)}`, [W.proxOn, W.mid, crhpBlk], blk(1, !stand))
        : V('M', 'hit', 'Holding toward Magneto is no guard: launched', [W.prox, 'Holding → walks Ryu into the cr.HP, which launches him.'], hit(1, 'hi'));
      case 'slp': return guardsFront
        ? (stand ? V('M', 'blocked, then low', `Blocked standing: ${fmt(slpAdv)}, then low`, [W.proxOn, W.mid, `A light blocked on its first active frame: 11 frames of guard stun against ${slp.total - slp.startup} still to run, and the move ends 2 frames early after contact (its contact frame loops during the hitstop, pl_frame_jump), so Magneto is ${fmt(slpAdv)} (measured).`, 'Magneto, 2 frames ahead, presses ↓+LK at once: with the s.LP still able to chain, it comes out as the chain\'s cr.MK, which hits on frame 21, inside Ryu\'s guard stun, as a low beats the standing guard (measured).'], blk(1, false, 'mag', { then: 21 }))
          : V('N', 'whiffs', 'The s.LP passes over the crouch', [W.proxOn, W.slpHigh, 'Ryu crouch-guards through it; nobody gains.'], { k: 'none' }))
        : V('M', 'hit', 'Holding toward Magneto is no guard', [W.prox], hit(1, 'hi'));
      case 'tjf': return guardsFront && stand ? V('M', 'blocked, then low', 'Blocked high; Magneto lands first and goes low', [W.proxOn, W.ovh, LO15], blk(1, false, 'mag', { then: 15 }))
        : V('M', 'hit', guardsFront ? 'The overhead hits a crouching guard' : 'Holding toward Magneto is no guard', [guardsFront ? W.ovh : W.prox], hit(1, stand ? 'hi' : 'cr'));
      case 'tjx': return guardsBack ? V('M', 'blocked, then low', 'Blocked the cross-up; Magneto goes low', [W.cross, W.ovh, W.noDir, LO19], blk(1, false, 'mag', { then: 19 }))
        : V('M', 'hit', 'The cross-up turns his guard around', [W.cross, stand ? 'Ryu\'s ← now points at Magneto: not a guard.' : '↙ now points at Magneto: not a guard.', W.turnStand], hit(1, 'hi'));
      case 'late': return guardsFront && !stand ? V('N', 'block', 'Blocked the late low', ['Nothing is out on frames 1 to 4, so Ryu just crouches; the cr.LK\'s start-up on frame 5 puts him in guard.', W.low], blk(lateAt, true, 'mag', { from: 5 }))
        : V('M', 'hit', guardsFront ? 'The late low still hits a standing guard' : 'Holding toward Magneto is no guard', [guardsFront ? 'Nothing is out on frames 1 to 4, so ← is a walk back; from frame 5 it is a standing guard, and the cr.LK is a low.' : W.prox, W.low], hit(lateAt, stand ? 'lo' : 'cr'));
      case 'thr4': return V('M', 'thrown', 'Thrown on frame 4', [W.thrProt, W.thrGuard], { k: 'thrR', at: 4 });
      case 'thr1': return guardsFront ? V('N', 'block', 'No throw yet, so Magneto does s.HP: blocked', [W.thrProt, W.thrToHP, 'The s.HP\'s start-up is an attack, so Ryu guards and blocks the mid.'], blk(hp1At, !stand, 'mag', { from: 2, why: R_FAR }))
        : V('M', 'hit', 'No throw yet, so Magneto does s.HP: it hits', [W.thrProt, W.thrToHP, 'Holding → is no guard.'], hit(hp1At, stand ? 'hi' : 'cr'));
      case 'bait': return V('N', '—', 'Nothing happens', ['Ryu does nothing for Magneto to punish, and Magneto nothing to block. Back to neutral, Magneto still close.'], { k: 'none' });
      case 'dashpsy': return guardsBack ? V('N', 'block', 'Holding toward the blade guards it', [W.crossAsst, W.asst, W.mid, 'Magneto lands behind Ryu with the turn.', M_MISS], blk(PSY_AT, false, 'psy', { why: M_MISS }))
        : V('M', 'hit', 'The cross-up turns his guard around: the blade hits', [W.crossAsst, stand ? 'Ryu\'s ← now points at Magneto: not a guard.' : '↙ now points at Magneto: not a guard.', W.asst], hit(PSY_AT, stand ? 'hi' : 'cr', 'psy'));
    }
    return V('N', '?', '?', [], { k: 'none' });
  };

  switch (d) {
    case 'sg': return hold(true, false);
    case 'cg': return hold(false, false);
    case 'xg': return hold(true, true);
    case 'ub': case 'nj': case 'fj': case 'cnj': case 'cfj': {
      const ub = d === 'ub', fj = d === 'fj' || d === 'cfj', ck = d === 'cnj' || d === 'cfj';
      switch (a) {
        case 'meaty': return ub ? V('M', 'hit', 'Guards standing: the low hits', [W.guardFirst, W.ubNoCrush, W.low], hit(1, 'lo'))
          : V('N', 'escapes', 'The low passes under the jump', [W.jumpF1, W.jumpLow, 'Measured: Magneto\'s cr.LK has recovered by about frame 14 and Ryu lands on about frame 52, so Magneto is ready to guard or anti-air the jump-in.', fj ? 'Ryu goes over Magneto and lands behind him while the cr.LK recovers.' : 'Ryu lands next to a recovered Magneto.'], { k: 'esc' });
        case 'crhp': return ub ? V('N', 'block', `Guards standing: blocks the mid, Magneto ${fmt(crhpAdv)}`, [W.guardFirst, W.mid, crhpBlk], blk(1, false))
          : V('M', 'hit', 'The launcher catches the jump start', [W.jumpF1, W.crhpUp], hit(1, 'hi'));
        case 'slp': return ub ? V('M', 'blocked, then low', 'Guards standing; Magneto goes low before the jump', [W.guardFirst, W.mid, 'Magneto, 2 frames ahead, presses ↓+LK at once: with the s.LP still able to chain, it comes out as the chain\'s cr.MK, which hits on frame 21, inside Ryu\'s guard stun, as a low beats the standing guard (measured). Ryu\'s jump would leave the ground on frame 23: pressed 2 frames later, the cr.MK misses (measured).'], blk(1, false, 'mag', { then: 21 }))
          : V('M', 'hit', 'The high s.LP catches the jump', [W.jumpF1, W.slpJump], hit(1, 'hi'));
        case 'tjf': return ub ? V('M', 'blocked, then low', 'Guards standing; Magneto lands first and goes low', [W.guardFirst, W.ovh, LO15], blk(1, false, 'mag', { then: 15 })) : V('M', 'hit', 'The overhead hits the jump start', [W.jumpF1, W.jumpHigh, W.jumpGround], hit(1, 'hi'));
        case 'tjx': return fj ? V('M', 'blocked, then low', '↗ is up-back now: Ryu guards, then Magneto goes low', [W.cross, 'Ryu has turned to face Magneto, so ↗ (toward where Magneto started) points away from him: with the j.HK out, the guard check comes before the jump and he blocks standing (measured).', LO19], blk(1, false, 'mag', { then: 19 }))
          : V('M', 'hit', ub ? '↖ points at Magneto now: no guard' : 'The overhead hits the jump start', ub ? [W.cross, 'With no guard Ryu starts his jump; the j.HK comes from above and reaches the jump\'s box.'] : [W.jumpF1, W.jumpHigh], hit(1, 'hi'));
        case 'late': return V('N', 'escapes', ub ? 'Nothing out on frame 1: ↖ jumps away' : 'Ryu is gone before the low', ['Measured: Magneto\'s late cr.LK has recovered by about frame 18 and Ryu lands on about frame 52, so Magneto is ready to guard or anti-air the jump-in.', ub ? 'With nothing out on frame 1, ↖ is a jump, and the cr.LK only starts on frame 5, as Ryu leaves the ground.' : W.jumpF1, W.jumpLow], { k: 'esc' });
        case 'thr4': return ub ? V('N', 'block', 'Jumps clear of the throw; air-guards the s.HP', [W.thrProt, W.jumpGround, 'Ryu moves first on frame 4 and is already off the ground when Magneto\'s throw is checked, so →+HP comes out as s.HP; holding up-back he guards it in the air (measured: frame 12).', R_FAR], blk(12, false, 'mag', { why: R_FAR, air: true }))
          : ck ? V('N', 'air guard', 'Jumps clear of the throw; air-guards the s.HP', [W.thrProt, W.jumpGround, 'Off the ground when Magneto\'s throw is checked, Ryu meets the →+HP as an s.HP, and ← held in the air guards it (frame 12).', W.chickenLand], blk(12, false, 'mag', { air: true, land: 41 }))
          : V('M', 'hit', 'Jumps clear of the throw; the s.HP catches him', [W.thrProt, W.jumpGround, 'Frame 4 is the first throwable frame and the last pre-jump frame, and Ryu moves first: he is off the ground when Magneto\'s throw is checked, so →+HP comes out as s.HP and hits him rising (measured: frame 12). With Magneto moving first on frame 4 the throw would take him.'], hit(12, 'air'));
        case 'thr1': return ub ? V('N', 'block', 'The jump turns into a guard', [W.thrProt, W.thrToHP, W.jumpGuard, 'So Ryu blocks the s.HP: this is the game\'s own option select.', R_FAR], blk(hp1At, false, 'mag', { from: 2, why: R_FAR }))
          : ck ? V('N', 'air guard', 'The s.HP meets the jump; Ryu air-guards it', [W.thrProt, W.thrToHP, `Ryu leaves the ground on frame 5 and holds ← from then: the s.HP, active from frame ${hp1At}, is guarded in the air.`, W.chickenLand], blk(hp1At, false, 'mag', { air: true, land: 28 }))
          : V('M', 'hit', 's.HP catches the jump', [W.thrProt, W.thrToHP, `Ryu leaves the ground on frame 5; the s.HP, a mid, is active from frame ${hp1At} and reaches him rising.`], hit(hp1At, 'air'));
        case 'bait': return V('N', '—', fj ? 'Ryu jumps in on a waiting Magneto' : 'Ryu jumps out; neutral', [fj ? 'Nothing is out, so Ryu jumps at Magneto, who is ready to block or anti-air it.' : 'Nothing is out, so Ryu jumps. Neither side gets anything.'], { k: 'esc' });
        case 'dashpsy': return fj ? V('N', 'block', '↗ is up-back now: Ryu guards the blade', [W.crossAsst, 'Ryu has turned to face Magneto behind him, so ↗ points away from him: with the blade out, the guard check comes before the jump and he blocks standing (measured).', M_MISS], blk(PSY_AT, false, 'psy', { why: M_MISS }))
          : V('M', 'hit', ub ? '↖ points at Magneto now: no guard' : 'The blade hits the jump start', [...(ub ? [W.crossAsst, 'With no guard Ryu starts his jump.'] : [W.jumpF1]), 'The Psy-Blade is a mid that slashes upward: it reaches the jump\'s box.', W.asst], hit(PSY_AT, 'hi', 'psy'));
      }
      break;
    }
    case 'tech':
      switch (a) {
        case 'meaty': return V('M', 'hit', 'Holding → is no guard', [W.prox, 'The cr.LK hits before the HP.'], hit(1, 'lo'));
        case 'tjf': case 'crhp': case 'slp': return V('M', 'hit', 'Holding → is no guard', [W.prox], hit(1, 'hi'));
        case 'tjx': return V('M', 'blocked, then low', '→ happens to guard; Magneto goes low', [W.cross, 'An HP pressed in blockstun does nothing.', LO19 + ' Standing still instead, Magneto is thrown by Ryu\'s throw attempt on frame 29.'], blk(1, false, 'mag', { then: 19 }));
        case 'late': return V('R', 'throws', 'Ryu throws Magneto as his cr.LK starts', ['Magneto is still in reach on frame 5, and a fighter starting an attack can be thrown: Ryu\'s →+HP is a throw, before the cr.LK is active (measured).', W.thrFirst], { k: 'thrM', at: 5 });
        case 'thr4': return V('N', 'tech', 'Throw broken: both knocked apart', [W.thrProt, W.tech, 'Mashing HP puts a press in the window; the first press, during the freeze, does nothing. Measured: thrown on frame 4, broken apart on frame 27.'], { k: 'tech', at: 27 });
        case 'thr1': return V('R', 'throws', 'Ryu\'s throw beats the s.HP', [W.thrProt, W.thrToHP, `Ryu's →+HP on frame 5 throws Magneto, still in reach, before the s.HP is active on frame ${hp1At}.`, W.thrFirst], { k: 'thrM', at: 5 });
        case 'bait': return V('M', 'punished', 'The throw attempt finds no one: its stepping punch is blocked, the s.LP blast reaches', ['Magneto is out of throw reach, so Ryu\'s throw attempt comes out as the stepping punch, and its start-up makes him guard.', 'Measured: it is blocked twice (frame 27 on), and the pushback leaves Magneto about 264 units away. Stretched by the two blocks\' hitstop, the stepping punch keeps Ryu busy until frame 72; he is free on 77, Magneto on 71.', 'Magneto\'s s.LP is a magnetic blast (3 frames, as fast as his jab) whose hit box runs 102 dots ahead of him: part of the move, not a projectile. Ryu\'s arm stays out through the stepping punch\'s recovery (his hurt box reaches 97 dots in front of him from its frame 27 to its end, against 30 standing), so the blast hits him on frame 74, before he can guard (measured). Nothing else of Magneto\'s reaches that far in time; walking in first is too slow.', 'Mashing longer changes nothing: the stepping punch\'s recovery is what gets hit.'], { k: 'punish', at: 74, blocked: 27, by: 'slp' });
        case 'dashpsy': return V('N', 'block', '→ happens to guard the cross-up', [W.crossAsst, 'So holding → blocks the blade; an HP pressed in blockstun does nothing.', M_MISS], blk(PSY_AT, false, 'psy', { why: M_MISS }));
      }
      break;
    case 'pb':
      switch (a) {
        case 'meaty': return V('N', 'push', 'Blocks, then push-blocks Magneto away', [W.pbDash, W.low, W.pbIn, 'Magneto is pushed out of range, ending his pressure, but Ryu gets no hit of his own (measured).'], blk(1, true, 'mag', { pb: true, why: M_MISS }));
        case 'crhp': return V('N', 'push', 'Blocks, then push-blocks Magneto away', [W.pbDash, W.mid, W.pbIn], blk(1, true, 'mag', { pb: true }));
        case 'slp': return V('R', 'cr.HP', 'The s.LP passes over; his cr.HP hits', [W.pbDash, W.slpHigh, 'Nothing was blocked, so there is nothing to push: the press is a cr.HP, and it hits Magneto at the end of his s.LP (measured).'], { k: 'hitM', at: 12, by: 'chp' });
        case 'tjf': return V('M', 'hit', 'The overhead hits the crouch', [W.ovh], hit(1, 'cr'));
        case 'tjx': return V('M', 'hit', 'The cross-up: ↙ points at Magneto', [W.cross, W.turnStand], hit(1, 'hi'));
        case 'late': return V('M', 'hit', 'The late low hits the cr.HP\'s start-up', [W.pbDash, `Nothing is out on frame 1, so LP+HP is a cr.HP from frame 3; the cr.LK on frame ${lateAt} hits its start-up (measured).`, W.low], hit(lateAt, 'cr'));
        case 'thr4': return V('N', 'tech', 'Thrown, but the mash breaks it', [W.pbDash, W.thrProt, W.tech, 'A fighter starting an attack can be thrown: Magneto takes him on frame 4, during the cr.HP\'s start-up. But ↙ is a back direction, and HP with back held breaks the throw: they are knocked apart on frame 27 (measured), as in the tech row.'], { k: 'tech', at: 27 });
        case 'thr1': return V('M', 'hit', 'The s.HP hits the cr.HP\'s start-up', [W.pbDash, W.thrProt, W.thrToHP, 'The s.HP\'s start-up is out on frame 1, so Ryu crouch-guards first; the press on frame 3, after the guard ends, is a cr.HP, and the s.HP hits it (measured).'], hit(hp1At, 'cr'));
        case 'bait': return V('N', 'block', 'Magneto blocks the cr.HP, pushed out of reach', [W.pbDash, 'Nothing is out, so LP+HP is a cr.HP. Magneto blocks it (measured: frame 12), pushed about 285 units (170 dots) away; he is free first, but nothing of his reaches Ryu before Ryu recovers (measured).'], { k: 'none', blocked: 12, why: 'Magneto is ahead, but 285 units away: the s.LP blast doesn\'t reach, and a dash cr.LK arrives as Ryu guards (blocked, measured).' });
        case 'dashpsy': return V('M', 'hit', 'The cross-up: ↙ points at Magneto', [W.crossAsst, '↙ is not a guard now, and the blade is active on frame 2, before anything LP+HP starts.'], hit(PSY_AT, 'cr', 'psy'));
      }
      break;
    case 'srk':
      if (!tr) switch (a) {
        // the original game's best: the motion as the get-up ends and LP on frame 2, the first frame a special can start
        case 'meaty': return V('M', 'hit', 'Too late: the meaty hits on frame 1', [W.van, W.van2, W.f2, W.van2lose], hit(1, 'cr'));
        case 'crhp': return V('M', 'hit', 'Too late: the cr.HP hits on frame 1', [W.van, W.van2, W.f2, W.van2lose], hit(1, 'cr'));
        case 'tjf': return V('M', 'hit', 'Too late: the ↓+LK hits on frame 1', [W.van, W.van2, W.f2, W.van2lose, W.tjfCrouch], hit(1, 'cr'));
        case 'tjx': return V('M', 'hit', 'Too late: the j.HK hits on frame 1', [W.van, W.van2, W.f2, W.van2lose, W.turnStand], hit(1, 'hi'));
        case 'slp': return V('R', 'DP f2', 'The s.LP passes over; the Shoryuken on frame 2 hits', [W.van2, W.f2, W.slpHigh, `The Shoryuken starts on frame 2 with no hurt box and hits Magneto on frame ${srkAt + 1} (measured).`], { k: 'hitM', at: srkAt + 1, by: 'srk' });
        case 'thr4': return V('R', 'DP f2', 'The Shoryuken on frame 2 can\'t be thrown', [W.van2, W.f2, W.thrProt, `From frame 2 the Shoryuken has no throw box, so the throw on frame 4 fails, and it hits Magneto on frame ${srkAt + 1} (measured).`], { k: 'hitM', at: srkAt + 1, by: 'srk' });
        case 'late': return V('R', 'DP f2', 'The Shoryuken on frame 2 hits before Magneto moves', [W.van2, W.f2, `Magneto does nothing until frame 5; the Shoryuken hits him on frame ${srkAt + 1} (measured).`], { k: 'hitM', at: srkAt + 1, by: 'srk' });
        case 'thr1': return V('R', 'DP f2', 'The Shoryuken on frame 2 beats the s.HP', [W.van2, W.f2, W.thrToHP, `The Shoryuken goes through the s.HP and hits Magneto on frame ${srkAt + 1} (measured).`], { k: 'hitM', at: srkAt + 1, by: 'srk' });
        case 'bait': return V('M', 'punished', `Blocked: Ryu ${fmt(srkAdv)}`, [W.van2, W.f2, 'Its start-up is an attack, so Magneto guards (measured: blocked on frame 5).', `Blocked on its first active frame Ryu is ${fmt(srkAdv)}; Magneto punishes: free on frame 34, his s.LP hits Ryu at the top of his rise on 36 (measured), and he falls from there.`], { k: 'punish', at: 36, blocked: srkAt + 1, by: 'slp' });
        case 'dashpsy': return V('M', 'hit', 'The turn reverses the motion: the blade hits', [W.van, W.crossAsst, 'Ryu turns to face Magneto as the get-up ends, so the →↓↘ he entered reads the other way: no Shoryuken. With LP pressed on frame 2 he does not guard, and the blade hits on frame 2 (measured).'], hit(PSY_AT, 'cr', 'psy'));
      }
      switch (a) {
        case 'meaty': case 'crhp': case 'slp': return V('R', 'DP', 'The Shoryuken goes through and hits', [W.tr, W_srk], { k: 'hitM', at: srkAt, by: 'srk' });
        case 'tjf': return V('R', 'DP', 'The Shoryuken beats the jump-in', [W.tr, W_srk], { k: 'hitM', at: srkAt, by: 'srk', air: true });
        case 'tjx': return V('R', 'DP', 'The Shoryuken turns and hits Magneto', [W.tr, 'Magneto is more than 14 dots behind before frame 1, so Ryu turns to face him as the get-up ends, and the Shoryuken comes out toward him: it goes through the j.HK and hits on frame 4 (measured).'], { k: 'hitM', at: 4, by: 'srk', air: true });
        case 'late': return V('R', 'DP', 'The Shoryuken hits before Magneto moves', [W.tr, W_srk, `Magneto does nothing until frame 5; the Shoryuken is active on frame ${srkAt}.`], { k: 'hitM', at: srkAt, by: 'srk' });
        case 'thr4': return V('R', 'DP', 'The Shoryuken can\'t be thrown', [W.tr, W_srk, 'With no throw box the throw fails and the Shoryuken is already active.'], { k: 'hitM', at: srkAt, by: 'srk' });
        case 'thr1': return V('R', 'DP', 'The Shoryuken beats the s.HP', [W.tr, W.thrToHP, W_srk], { k: 'hitM', at: srkAt, by: 'srk' });
        case 'bait': return V('M', 'punished', `Blocked: Ryu ${fmt(srkAdv)}`, [W.tr, 'Its start-up is an attack, so Magneto guards.', `Blocked on its first active frame Ryu is ${fmt(srkAdv)} (18 frames of blockstun); Magneto punishes.`, 'Measured: the block pushes Magneto about 220 units away; he is free on frame 33 while Ryu is still rising, and an s.LP pressed then hits him in the air on frame 35, the earliest punish. Ryu lands on frame 49 and is free on 59; walking in for a cr.LK on the landing hits on 51 instead.'], { k: 'punish', at: 35, blocked: srkAt, by: 'slp' });
        case 'dashpsy': return V('N', 'whiffs', 'The Shoryuken turns toward Magneto and misses', [W.tr, 'Ryu turns to face Magneto, who is behind him in the air, and the Shoryuken goes up toward him: it hits neither Magneto nor Psylocke (measured). Magneto lands on frame 36, about 258 units (155 dots) behind Ryu; Ryu lands on 39 and recovers until 56, and Magneto\'s s.HP from where he lands reaches him and hits on 45 (measured: the second step).'], { k: 'none' });
      }
      break;
    case 'mash':
      switch (a) {
        case 'meaty': return V('M', 'hit', 'The meaty is active first', [W.jabNot, `The jab is active from frame ${jabAt} at the earliest; the cr.LK is active on frame 1.`], hit(1, 'cr'));
        case 'crhp': return V('M', 'hit', 'The meaty is active first', [W.jabNot, `The jab is active from frame ${jabAt} at the earliest; the cr.HP is active on frame 1, and a mid hits the crouch.`], hit(1, 'cr'));
        case 'slp': return V('R', 'jab', 'Under the s.LP, the jab hits', [W.slpHigh, W.jabNot, `So the crouching jab, active from frame ${jabAt}, hits Magneto during his s.LP.`], { k: 'hitM', at: jabAt, by: 'jab' });
        case 'tjf': return V('M', 'hit', 'The jump-in is active first', [W.jabNot, `The jab is active from frame ${jabAt} at the earliest.`, W.ovh], hit(1, 'cr'));
        case 'tjx': return V('M', 'hit', 'The jump-in is active first', [W.jabNot, `The jab is active from frame ${jabAt} at the earliest.`, W.turnStand], hit(1, 'hi'));
        case 'late': return V('R', 'jab', 'The jab hits first', [W.jabNot, `The jab is active on frame ${jabAt}; Magneto's late cr.LK only on ${lateAt}.`], { k: 'hitM', at: jabAt, by: 'jab' });
        case 'thr4': return V('M', 'thrown', 'Thrown as the jab comes out', [W.thrProt, W.thrFirst], { k: 'thrR', at: 4 });
        case 'thr1': return V('R', 'jab', 'The jab beats the s.HP', [W.thrToHP, W.jabNot, `The jab is active on frame ${jabAt}, the s.HP on ${hp1At}.`], { k: 'hitM', at: jabAt, by: 'jab' });
        case 'bait': return V('M', 'punished', 'The jabs are blocked; Magneto\'s cr.LP reaches', ['The jab is short and Magneto is just outside throw reach; he blocks it (frame 5).', 'Measured: Magneto is free on frame 27, 9 before Ryu stops jabbing, with Ryu crouching about 195 units away. His cr.LP reaches a crouching Ryu from 133 dots (222 units): pressed on 27 it hits on frame 30 without a dash, and Ryu\'s jab (70 dots) can\'t trade. The s.LP blast would pass over the crouch.'], { k: 'punish', at: 30, blocked: 5, by: 'crlp' });
        case 'dashpsy': return V('M', 'hit', 'The blade is active first', [W.jabNot, W.asst], hit(PSY_AT, 'cr', 'psy'));
      }
      break;
    case 'tag': {
      const T = tagCell(a, tr), when = tr ? W.tagTR : W.tagF2;
      if (!T) return V('M', 'hit', 'Hit on frame 1, before the tag can start', [W.tagRule, W.tagF2, 'With True Reversals and a press on exactly frame 1 the tag goes through this.'], hit(1, a === 'meaty' ? 'lo' : 'hi'));
      const ev: Ev = { k: 'tag', at: T.at, how: T.how, start: T.start, in: T.in }, why = [W.tagRule, when, W.tagSafe];
      const PUN = 'Magneto\'s s.LP blast, s.HP, s.HK, dash cr.LK and dash launcher all reach Captain Commando before he is free (measured).';
      if (T.how === 'hit') return V('R', 'tag hits', `The tag goes through; Captain Commando's kick hits Magneto`, [...why,
        a === 'crhp' ? 'Magneto\'s cr.HP meets no one, and he is still recovering from it when the kick arrives.' : 'The →+HP finds no one to throw and comes out as his s.HP, which misses Ryu too; the kick hits him as he recovers.',
        `Captain Commando is in on frame ${T.in} and hits Magneto on ${T.at} (measured: knocked down).`], ev);
      if (T.how === 'psy') return V('R', 'hits Psylocke', 'The tag goes through the blade; Captain Commando\'s kick hits Psylocke', [...why,
        `Captain Commando is in on frame ${T.in} and hits Psylocke on ${T.at} (measured).`,
        `He is not safe: Magneto has jumped over and lands on about ${T.mag}, and Captain Commando is only free on ${T.cap}. ${PUN}`], ev);
      return { ...V('N', 'block, Magneto ahead', 'The tag gets out; Magneto blocks the kick and is free first', [...why,
        `Captain Commando is in on frame ${T.in} and Magneto, guarding, blocks his kick on ${T.at}: Magneto is free on ${T.mag}, Captain Commando on ${T.cap} (measured).`,
        `So he can be punished: ${PUN}`, ...(a === 'late' ? ['If Magneto doesn\'t guard after his cr.LK, the kick hits him (measured).'] : [])], ev), lead: T.cap - T.mag! };
    }
    case 'roll':
      // no roll after a hit knockdown: Ryu stands on frame 1 with nothing held
      switch (a) {
        case 'bait': return V('N', '—', 'Nothing happens', [W.rollNone], { k: 'none' });
        case 'thr4': return V('M', 'thrown', 'No roll: thrown on frame 4', [W.rollNone, W.thrProt], { k: 'thrR', at: 4 });
        case 'meaty': return V('M', 'hit', 'No roll: the meaty hits', [W.rollNone], hit(lkAt, 'lo'));
        case 'late': return V('M', 'hit', 'No roll: the late low hits', [W.rollNone], hit(lateAt, 'lo'));
        case 'thr1': return V('M', 'hit', 'No roll: the s.HP hits', [W.rollNone, W.thrToHP], hit(hp1At, 'hi'));
        case 'dashpsy': return V('M', 'hit', 'No roll: the blade hits', [W.rollNone], hit(PSY_AT, 'hi', 'psy'));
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
  ryu: { launchS: [13, 2], launchA: [13, 12], launchL: [13, 10], snapFly: [13, 34], snapDown: [13, 13], techAir: [13, 32], knockS: [13, 16], fallS: [13, 21], floor: [13, 26], lying: [13, 31], getup: [17, 0], rollF: [17, 2], stand: [0, 0], walkF: [0, 2], walkB: [0, 3], crouch: [3, 1], crouchIn: [3, 0], guard: [5, 0], guardHit: [5, 3], guardEnd: [5, 2], cguard: [5, 4], cguardHit: [5, 7], jumpN: [1, 0], jumpF: [1, 1], jumpB: [1, 2], hitHi: [13, 0], hitLo: [13, 3], hitCr: [13, 6], knock: [13, 17], fallK: [13, 22], airRec: [13, 30], held: [16, 0], tech: [13, 33], srk: [21, 2], jab: [9, 0], stepHP: [20, 0], throw: [15, 1], backdash: [2, 1],
    // the second step's (second.ts)
    sHP: [7, 2], crMP: [9, 1], crHP: [9, 2], fireH: [21, 1], swept: [13, 9], airGuard: [6, 0], airGuardHit: [6, 2], landB: [1, 5], jHK: [20, 5] },
  mag: { stand: [0, 0], walkF: [0, 2], walkB: [0, 3], crLK: [10, 0], jLK: [12, 0], jDLK: [12, 3], jHK: [12, 2], sHP: [7, 2], sLP: [7, 0], crLP: [9, 0], sHK: [8, 2], jumpF: [1, 1], launch: [20, 7], throw: [15, 0], dash: [2, 0], sjump: [1, 7], airdash: [26, 2], fall: [1, 9], guard: [5, 0], guardHit: [5, 3], hitHi: [13, 0], hitLo: [13, 3], hitCr: [13, 6], knock: [13, 17], fallK: [13, 22], floor: [13, 26], lying: [13, 31], held: [16, 0], tech: [13, 33],
    // the second step's (second.ts)
    sLK: [8, 0], sMK: [8, 1], crMK: [10, 1], crHK: [10, 2], crHKEnd: [10, 3], crHP: [9, 2], crouch: [3, 1], cguard: [5, 4], cguardHit: [5, 7], fallJ: [1, 10], airdashF: [26, 8], guardHold: [5, 1], cguardHold: [5, 5], guardEnd: [5, 6], sjumpUp: [1, 6], land: [1, 3], airdashDF: [26, 7], landJ: [1, 4], crouchIn: [3, 0], idle: [0, 4],
    // his answers to Ryu's assist call: EM Disruptor (L), Magnetic Shockwave (its three parts), snapback
    em: [21, 16], shock0: [22, 0], shock1: [22, 1], shock2: [22, 2], snap: [21, 22],
    // the happy birthday's cr.MP, Flight (its take-off 26/0, then flying 26/1: Char_Fly)
    crMP: [9, 1], fly: [26, 0], flyRise: [26, 2], flyUp: [26, 10] },
  cap: { jumpIn: [1, 1], corridor: [22, 8], stand: [0, 0], leave: [24, 4], hitHi: [13, 0], hitUp: [13, 2], knock: [13, 17], fallK: [13, 22], floor: [13, 26], lying: [13, 31],
    launchS: [13, 2], launchA: [13, 12], launchL: [13, 10], getup: [17, 0], knockS: [13, 16], fallS: [13, 21] },
  psy: { jumpIn: [1, 1], blade: [21, 12], fall: [1, 9], land: [21, 14], stand: [0, 0], leave: [24, 4], knock: [13, 17], fallK: [13, 22], floor: [13, 26], lying: [13, 31] },
};
/** the animations that repeat while they last (standing, walking, guarding, held, flying poses);
 *  every other one plays once and holds its last frame */
export const LOOPING = new Set(['stand', 'walkF', 'walkB', 'crouch', 'guard', 'cguard', 'guardHit', 'cguardHit', 'held', 'knock', 'fall', 'lying', 'sjump', 'airdash', 'jumpIn', 'leave', 'sjumpUp', 'airGuard', 'airGuardHit']);

export interface Step { at: number; n: number; a: string; x0: number; walk?: [number, number, number]; x1?: number; y0?: number; y1?: number; arc?: number; face: 1 | -1; tint?: Seg['tint']; tintN?: number; from?: number; fz?: Seg['fz']; e0?: number; traced?: boolean; pushed?: boolean; follow?: number }
type Pos = { x: number; y: number };

export class Track {
  steps: Step[] = []; spans: Span[] = [];
  constructor(public face: 1 | -1) {}
  put(at: number, n: number, a: string, x0: number, o: Partial<Step> = {}) { if (n > 0) this.steps.push({ at, n, a, x0, face: this.face, ...o }); return this; }
  span(a: number, b: number, k: SpanKind, t: string) { if (b > a) this.spans.push({ a, b, k, t }); return this; }
  /** an attack: its animation, and its start-up, active and recovery frames */
  /** the last step lasts n frames (a move longer than its animation: a land-wait act) */
  long(n: number) { this.steps[this.steps.length - 1].n = n; return this; }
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
    const w = s.walk ? s.face * s.walk[2] * Math.min(s.walk[1], Math.max(0, t - s.at - s.walk[0] + 1)) : 0;
    return { x: s.x0 + ((s.x1 ?? s.x0) - s.x0) * k + w, y: (s.y0 ?? 0) + ((s.y1 ?? s.y0 ?? 0) - (s.y0 ?? 0)) * k + (s.arc ? 4 * s.arc * k * (1 - k) : 0) };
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
/** the Psy-Blade's rise: PSY_TOP dots up over PSY_RISE frames from its start, then a PSY_DROP-frame fall (1/9) (measured, whiffed) */
export const PSY_TOP = 85, PSY_RISE = 23, PSY_DROP = 21;
/** how far the throws' walk-in pushes Ryu back before frame 1 (measured: 29 dots) */
const THR_PUSH = 29;
/** the Psy-Blade's second hit, frames after its first: a standing guard or a hit, not a crouch (measured) */
const PSY_AGAIN = 7;
/** a light normal's hit: Ryu is free 22 frames after it lands (measured: hit on frame 1, free on 23) */
const LIGHT_HIT = 22;
/** the launcher's hit confirm, the infinite's setup (measured, test_wakeup.py LAUNCH): Magneto's
 *  super jump starts on 12 (on the ground to 15, in the air from 16), his j.HK is pressed on 17 and
 *  hits Ryu on 23, 112 dots up; the air dash ↘ (LP+HP on 25, in the j.HK's hit stop) moves from 32,
 *  down to 17 dots on 47 and along at that height to 57; he falls to the floor on 67 */
export const LAUNCH_SJ = 12, LAUNCH_UP = 16, LAUNCH_HK = 17, LAUNCH_HIT = 23, LAUNCH_LAND = 67;
/** the plan's frames before the hit stop: the cr.HP's hit stop holds Magneto LAUNCH_STOP frames
 *  (hitsim.ts), so the super jump is planned that much earlier */
const LAUNCH_STOP = 10;
/** the frame the Corridor reaches Magneto (measured) */
const CORRIDOR_AT = 37;
/** the stepping punch's second hit, frames after its first (measured) */
const STEP_SECOND = 14;
/** the records its two hits play by: its animation (20/0) names none in move_sequences.js; Ryu's
 *  records 1 and 2 have the measured hit stops (10, then 12), reactions (13/7, 13/8) and slides */
const STEP_RECS = [1, 2];
/** the stepping punch's step is mostly in its sprites (the body moves about 64 dots forward) */
const STEP = 64;
/** and partly in his place: its frames whose cg_type is 1 (sprites 270 to 272, its 19th to 30th
 *  frames) move him 2 dots a frame, not in a hit stop, 24 in all (traces *_tech: s_pl00.c's code) */
const STEP_FROM = 18, STEP_N = 12, STEP_X = 24;
/** the stepping punch from frame at, from x, facing f: its step in his place, then standing there */
function stepPunch(R: Track, m: MoveData, at: number, x: number, f: 1 | -1) {
  R.move(at, m, 'stepHP', x, 'throw attempt (→+HP): no one in reach, the stepping punch', { face: f, walk: [STEP_FROM, STEP_N, STEP_X / STEP_N] })
    .put(at + m.total, 40, 'stand', x + STEP_X * f, { face: f });
}
/** Magneto's own plan, before anything Ryu does: where he is, and the frame an attack is first out */
function magneto(a: string, F: Moves, ev: Ev, did = '', call = false): { M: Track; P: Track | null; out: number | null } {
  const M = new Track(-1), lk = F.magCrLK;
  let P: Track | null = null, out: number | null = null;
  /** every cell opens as the knockdown leaves Magneto (the traces): coming down from (91, 131)
   *  (the knockdown's j.HP, 11/2, then 1/10: drawn as the fall, an option showing no attack but its
   *  own) to land (1/3) at 31 on -25, for n frames */
  const comeDown = (n: number) => M.put(-40, 15, 'fallJ', 91, { x1: 31, y0: 131, y1: 0 }).put(-25, n, 'land', 31);
  /** the ground meaties: landed, a walk in (0/2, 3 dots a frame) to x, standing; a crouching
   *  attack goes through 3/0 for its 2 frames before; between, he floats in 0/4, sinking 6 dots
   *  (the traces) */
  const ground = (x: number, at: number, crouch: boolean) => {
    comeDown(1).put(-24, 2, 'walkF', 31, { x1: x }).span(-24, -22, 'wk', 'walks in').put(-22, at + 22 - (crouch ? 2 : 0), 'idle', x, { y1: -6 });
    if (crouch) M.put(at - 2, 2, 'crouchIn', x);
  };
  /** the tri-jumps, as the traces play them: landed, a crouch (3/0) for 2 frames, the super jump
   *  (its first 4 frames on the floor; 1/6 straight up in front, 1/7 forward for the cross-up),
   *  the air dash down-forward (26/7) and the ↓+LK (in front, 12/3) or j.HK (the cross-up), meeting Ryu
   *  on frame 1; in front it is timed a frame earlier against a fighter crouching on frame 1
   *  (W.tjfCrouch). measured.ts gives the jump and the dash their paths */
  const tri = (land: number, attack: boolean, cross: boolean, early = 0) => {
    // (land: where he stands after it)
    const jm = cross ? F.magJHK : F.magJDLK, e = cross ? 0 : early;
    let t0: number, jx: number, jy: number, x1: number, y1: number;
    if (cross) {
      comeDown(1).put(-24, 2, 'crouchIn', 31).put(-22, 4, 'sjump', 31).span(-22, -18, 'su', 'super jump: its first frames on the floor')
        .put(-18, 8, 'sjump', 28, { e0: 4, x1: 4, y0: 16, y1: 125 }).span(-18, -10, 'ai', 'super jump')
        .put(-10, 3, 'airdashDF', -10, { x1: -27.3, y0: 104, y1: 90 }).span(-10, -7, 'ai', 'air dash down-forward');
      // (as traced: the dash ends 12.7 dots in front of Ryu, the j.HK holds that a frame and is 19.3
      // behind him on frame 1; measured.ts moves what follows the dash by its last step, as below)
      const carry = (-27.3 - -10) / 3;
      t0 = -7; jx = -27.3 - carry; jy = 90; x1 = -59.3 - carry; y1 = 31; land -= carry;
    } else {
      comeDown(8 - e).put(-17 - e, 2, 'crouchIn', 31).put(-15 - e, 4, 'sjumpUp', 31).span(-15 - e, -11 - e, 'su', 'super jump: its first frames on the floor')
        .put(-11 - e, 4, 'sjumpUp', 31, { e0: 4, y0: 16, y1: 76 }).span(-11 - e, -7 - e, 'ai', 'super jump, straight up')
        .put(-7 - e, 5, 'airdashDF', 14, { x1: -20, y0: 48, y1: 21 }).span(-7 - e, -2 - e, 'ai', 'air dash down-forward');
      // (measured.ts eases the dash's path onto its end, -20, on its last frame and moves what
      // follows by that frame's difference from the plan, (-20 - 14) / 5: the ↓+LK starts where
      // the dash ends, as in the game, so its plan is set back by it)
      const carry = (-20 - 14) / 5;
      t0 = -2 - e; jx = -20 - carry; jy = 21; x1 = 3 - carry; y1 = 2; land -= carry;
    }
    if (attack && !cross) {
      // the ↓+LK lands on him on frame 1 (pushed out of him: the scene keeps the traced place),
      // holds through the hit stop, and lands (1/4) at once after it, crouching (3/0)
      M.move(t0, jm, 'jDLK', jx, '↓+LK (overhead)', { x1, y0: jy, y1, pushed: true });
      M.steps[M.steps.length - 1].n = 1 - t0;
      M.put(1, 1, 'jDLK', x1, { e0: 1 - t0, x1: land, y0: y1, y1: 0, pushed: true });
      M.spans = M.spans.map(s => s.a >= -1 && s.b > 6 ? { ...s, b: Math.max(s.a + 1, 6) } : s);
      M.put(2, 2, 'landJ', land).put(4, 50, 'crouchIn', land);
    } else if (attack) {
      // (pushed out of Ryu as it lands on him: the scene keeps the traced place)
      M.move(t0, jm, 'jHK', jx, 'j.HK (overhead)', { x1, y0: jy, y1, pushed: true });
      M.steps[M.steps.length - 1].n = 1 - t0;
      M.put(1, 5, 'jHK', x1, { e0: 1 - t0, x1: land, y0: y1, y1: 0, pushed: true });
      M.spans = M.spans.map(s => s.a >= -1 && s.b > 6 ? { ...s, b: Math.max(s.a + 1, 6) } : s);
      M.put(6, 50, 'stand', land, cross ? { face: 1 } : {});
    } else {
      M.put(t0, 4, 'fall', jx, { x1: land, y0: jy, y1: 0 }).span(t0, t0 + 4, 'ai', 'lands on frame 4');
      M.move(4, lk, 'crLK', land, 'cr.LK (low)').put(4 + lk.total, 40, 'stand', land);
    }
  };
  // measured, whiffed: she rises to 85 until frame 21, falls (1/9) on 22 to 42, lands (21/14) on 43
  // to 57, stands on 58 and leaves (24/4) from 59; a hit or a guard holds it all by its hit stop
  const PSY_FALL = 22, PSY_LAND = 43, PSY_STAND = 58, PSY_LEAVE = 59;
  /** the throws' opening, as the traces play it: coming down (the knockdown's j.HP, drawn as the
   *  fall), landing on -25 and walking in (0/2, 3 dots a frame) until his push box meets Ryu's on
   *  -16; from there the walk pushes Ryu as he gets up, each moving half the overlap (pl_push_ck
   *  push_both): Magneto goes on at about 1.5 a frame to x on frame `to`, Ryu back THR_PUSH dots */
  const walkIn = (to: number, x: number) => {
    M.put(-40, 15, 'fallJ', 91, { x1: 31, y0: 131, y1: 0 }).put(-25, 1, 'land', 31)
      .put(-24, 8, 'walkF', 28, { x1: 9 }).put(-16, to + 16, 'walkF', 9, { x1: x, pushed: true }).span(-24, to, 'wk', 'walks in, pushing Ryu as he gets up');
  };
  /** after the throws' s.HP: → is still held (test_wakeup.py holds it from his landing), so free he
   *  walks on at his measured pace; ↙ instead once he holds it: from 2 frames after his hit (the
   *  test's guard after a hit), or from frame 20 with Ryu's call (his guard against the assist) */
  const holdOn = (t: number, x: number) => {
    const down = call ? 20 : ev.k === 'hitR' ? ev.at + 2 : Infinity;
    if (t >= down) M.put(t, 60, 'crouch', x);
    else M.put(t, 60, 'walkF', x, { x1: x - 60 * walkPace(MAGNETO, 'f') }).span(t, t + 60, 'wk', 'still holding →: walks in');
  };
  const psylocke = (x: number) => {
    // she comes in over 20 frames, lands (0/0) for a frame, and the blade starts the frame after
    // (measured: in 1/1 to frame -3, 0/0 on -2, 21/12 from -1)
    const b = F.psyBlade, at = 3 - b.startup;
    P = new Track(-1)
      .put(at - IN_AIR, IN_AIR - 1, 'jumpIn', x + 200, { x1: x, y0: 64, y1: 0, arc: 20 }).span(at - IN_AIR, at - 1, 'ai', `Psylocke comes in (${IN_AIR - 1} frames, pl_assist_in_set)`)
      .put(at - 1, 1, 'stand', x)
      .move(at, b, 'blade', x, 'Psy-Blade (mid)', { arc: 50 });
    P.steps[P.steps.length - 1] = { ...P.steps[P.steps.length - 1], n: PSY_FALL - at, arc: 0, y0: 0, y1: PSY_TOP };
    P.put(PSY_FALL, PSY_LAND - PSY_FALL, 'fall', x, { y0: PSY_TOP, y1: 0 }).put(PSY_LAND, PSY_STAND - PSY_LAND, 'land', x)
      .put(PSY_STAND, PSY_LEAVE - PSY_STAND, 'stand', x).put(PSY_LEAVE, 30, 'leave', x, { x1: x + 300, y1: 120 });
  };
  switch (a) {
    case 'meaty': ground(25, 2 - lk.startup, true); M.move(2 - lk.startup, lk, 'crLK', 25, 'cr.LK (low)').put(2 - lk.startup + lk.total, 50, 'stand', 25); out = 1; break;
    case 'crhp': case 'slp': {
      const m = a === 'crhp' ? F.magLaunch : F.magSLP, at = 2 - m.startup;
      ground(25, at, a === 'crhp');
      if (ev.k === 'hitR' && ev.confirm) {
        // the hit confirm: the cr.HP up to its hit (its hit stop holds it there), then the super
        // jump straight up, the j.HK and the air dash ↘ out of its hit stop (planned before the hit
        // stops: hitsim.ts adds them). Measured, in dots: the j.HK rises 17 to 112 from 17 to its hit
        // (23); the dash goes 118 forward and down to 17 dots in 15 frames, then 61 along at that
        // height in 10; the fall to the floor takes 10
        const sj = LAUNCH_SJ - LAUNCH_STOP, up = LAUNCH_UP - LAUNCH_STOP, j = F.magJHK, hit = LAUNCH_HIT, fw = -1;
        const ad = hit + 1, x1 = 25 + fw * 118, x2 = x1 + fw * 61;
        M.move(at, m, 'crHP', 25, 'cr.HP (mid, the launcher)').long(sj - at)
          .put(sj, up - sj, 'sjumpUp', 25).span(sj, up, 'su', 'super jump: its first frames on the floor')
          .put(up, LAUNCH_HK - up, 'sjumpUp', 25, { e0: up - sj, y0: 8, y1: 17 }).span(up, LAUNCH_HK, 'ai', 'super jump, straight up')
          // (the segment's last frame, 23, is 6/7 of the way: 112 there)
          .put(LAUNCH_HK, hit + 1 - LAUNCH_HK, 'jHK', 25, { y0: 17, y1: 128 })
          .span(LAUNCH_HK, LAUNCH_HK + j.startup - 1, 'su', 'j.HK: start-up').span(hit, hit + 1, 'ac', 'j.HK: active')
          // (after the j.HK's hit stop: the dash on 34, two frames after the game's 32, down by 47;
          // the fall and the landing traced: the plan's path, not the jump animation's measured one)
          .put(ad, 13, 'airdashDF', 25, { x1, y0: 104, y1: 17 }).span(ad, ad + 23, 'ai', 'air dash ↘ (LP+HP)')
          .put(ad + 13, 10, 'airdashDF', x1, { e0: 13, x1: x2, y0: 17, y1: 17 })
          .put(ad + 23, 10, 'fall', x2, { y0: 17, y1: 0, traced: true }).put(ad + 33, 30, 'landJ', x2, { traced: true });
      } else M.move(at, m, a === 'crhp' ? 'crHP' : 'sLP', 25, a === 'crhp' ? 'cr.HP (mid, the launcher)' : 's.LP (hits high)').put(at + m.total, 80, 'stand', 25);
      out = 1; break;
    }
    case 'late': ground(25, 5, true); M.span(1, 5, 'wk', 'mistimed: nothing until frame 5').move(5, lk, 'crLK', 25, 'cr.LK (low), late').put(5 + lk.total, 60, 'stand', 25); out = 5; break;
    case 'tjf': tri(9, true, false, ['cg', 'srk', 'mash', 'pb'].includes(did) ? 1 : 0); out = 1; break;
    case 'tjx': tri(-80, true, true); out = 1; break;
    case 'thr4': {
      walkIn(4, -19);
      if (ev.k === 'thrR' || ev.k === 'tech') M.put(4, 72, 'throw', -19).span(4, 5, 'ac', 'throw: catch_ck succeeds');
      else { M.move(4, F.magSHP, 'sHP', -19, 'the throw fails: s.HP'); holdOn(4 + F.magSHP.total, -19); out = 5; }
      break;
    }
    case 'thr1': walkIn(1, -15); M.span(1, 2, 'ac', 'no throw yet: →+HP comes out as s.HP').move(1, F.magSHP, 'sHP', -15, 's.HP'); holdOn(1 + F.magSHP.total, -15); out = 2; break;
    case 'bait': comeDown(19).put(-6, 106, 'stand', 31); break;
    case 'dashpsy': {
      // as the trace plays it (test_wakeup.py: A1 as he lands, ↗ on -22, the air dash → on -8):
      // coming down (the knockdown's j.HP, 11/2, drawn as the fall), landing (1/3) on -25, a forward jump (1/1, its 3 pre-jump frames
      // on the floor), the forward air dash (26/8) over Ryu at the jump's height from -8 to 15, then
      // falling straight down (1/10) to land on 36 behind him and crouch (measured.ts gives the paths)
      const LAND = 31, TOP = 75, BEHIND = RX - 170;
      M.put(-40, 15, 'fallJ', 91, { x1: LAND, y0: 131, y1: 0 })
        .put(-25, 3, 'land', LAND).span(-26, -24, 'wk', 'lands, calling Psylocke')
        .put(-22, 14, 'jumpF', LAND, { x1: LAND - 33, y0: 0, y1: TOP }).span(-22, -8, 'ai', 'jumps forward')
        .put(-8, 24, 'airdashF', LAND - 33, { x1: BEHIND, y0: TOP, y1: TOP }).span(-8, 16, 'ai', 'air dashes over Ryu: behind him from frame 1, no attack')
        .put(16, 20, 'fallJ', BEHIND, { y0: TOP, y1: 0, face: 1 }).put(36, 2, 'land', BEHIND, { face: 1 }).put(38, 60, 'crouch', BEHIND, { face: 1 });
      psylocke(26); out = 1; break;
    }
  }
  return { M, P, out };
}

/** the whole plan of a cell */
/** where Magneto's throw holds Ryu, in dots from him (forward) and up: his hold table (PL2C section 3,
 *  catch_pos_tbl, pl_dm.c catch_pos_set) for Ryu, at grip 13, the one his throw's first frame (15/0,
 *  held through the 10-frame freeze) names in its cg_rival byte; the thr4 tech trace agrees */
const HELD_X = 65, HELD_Y = 54;
/** the move of Magneto's that each attack has Ryu block */
/** the frames an assist called in is in the air (pl_assist_in_set: 21) */
const IN_AIR = assistInFrames();
export const GUARDED: Record<string, MoveKey> = { meaty: 'magCrLK', late: 'magCrLK', dashpsy: 'magCrLK', crhp: 'magLaunch', slp: 'magSLP', tjf: 'magJDLK', tjx: 'magJHK' };

function plan(aid: string, did: string, v: Verdict, F: Moves, tr: boolean, call = false): Plan {
  const ev = v.ev, { M, P, out } = magneto(aid, F, ev, did, call);
  const R = new Track(1), sparks: Spark[] = [], labels: Plan['labels'] = [];
  // the throws' walk-in pushes Ryu back as he gets up (magneto() walkIn)
  const shoved = aid === 'thr1' || aid === 'thr4';
  let x = shoved ? RX - THR_PUSH : RX;
  R.put(-40, 11, 'floor', RX);
  if (shoved) R.put(-29, 13, 'getup', RX, { tint: 'inv' }).put(-16, 17, 'getup', RX, { x1: x, e0: 13, pushed: true, tint: 'inv' });
  else R.put(-29, 30, 'getup', RX, { tint: 'inv' });
  R.span(-29, 1, 'wk', did === 'roll' ? 'getting up: the roll input does nothing after a slam' : 'getting up: can\'t be hit or thrown');
  labels.push({ at: -29, n: 29, text: did === 'roll' ? 'No roll after a slam: Ryu just gets up.' : 'Ryu gets up: he can\'t be hit or thrown.' });
  labels.push({ at: 1, n: 12, text: aid === 'dashpsy' ? 'Frame 1: Magneto is in the air behind Ryu, so "back" is toward the blade.' : aid === 'thr1' ? 'Frame 1: Ryu can\'t be thrown until frame 4, so Magneto\'s →+HP comes out as his standing HP.' : 'Frame 1: Ryu\'s first free frame.' });
  if (ev.k === 'tag') return tagPlan(aid, ev, tr, { M, P, R, sparks, labels });
  const cross = aid === 'tjx' || aid === 'dashpsy';
  /** which way Ryu faces once a hit or a block turns him to Magneto (pl_dir_set: target_w is
   *  always the opposing point, even when Psylocke is the one attacking) */
  const toM = (t: number): 1 | -1 => M.pos(t).x >= R.pos(t).x ? 1 : -1;
  const away = (t: number, by: Track): 1 | -1 => by.pos(t).x >= R.pos(t).x ? -1 : 1;
  const guardFrom = (from: number, crouch: boolean, upto = 70, face: 1 | -1 = R.face) => {
    R.put(from, upto - from, crouch ? 'cguard' : 'guard', R.pos(from).x || x, { face }).span(from, upto, 'gu', crouch ? 'crouching guard' : 'standing guard');
  };
  /** a jump from frame 1: dir 0 up, 1 forward, -1 back; its pre-jump frames already have the jump's
   *  hurt box (no legs), marked on the timeline. It flies by jump_spd_tbl (profile.ts jumpHeight,
   *  jumpX): in the air from frame 4 until the feet are down, landing on frame 4 + jumpAir */
  const jump = (dir: 0 | 1 | -1) => {
    const an = dir === 0 ? 'jumpN' : dir > 0 ? 'jumpF' : 'jumpB', jd = dir === 0 ? 'nj' : dir > 0 ? 'fj' : 'ub';
    const air = jumpAir(RYU, jd), land = 4 + air, end = x + R.face * jumpX(RYU, jd) * air;
    let top = 0; for (let n = 1; n <= air; n++) top = Math.max(top, jumpHeight(RYU, n, jd) ?? 0);
    R.put(1, 4, an, x).span(1, 5, 'su', 'pre-jump: on the ground, but with the jump\'s hurt box (lows pass under)')
      .put(5, land - 5, an, x, { from: 1, x1: end, arc: top }).span(5, land, 'ai', 'in the air')
      .put(land, 40, 'stand', end, { face: M.pos(land).x >= end ? 1 : -1 });
  };
  // what Ryu does from frame 1, until the event changes it
  switch (did) {
    case 'sg': out ? (out > 1 && R.put(1, out - 1, 'walkB', x, { x1: x - (out - 1) * 0.8 }), guardFrom(out, false)) : R.put(1, 70, 'walkB', x, { x1: x - 45 }); break;
    case 'cg': out ? (out > 1 && R.put(1, out - 1, 'crouch', x), guardFrom(out, true)) : R.put(1, 70, 'crouch', x); break;
    case 'xg': cross ? guardFrom(1, false) : R.put(1, 70, 'walkF', x, { x1: x + 45 }); break;
    case 'ub': out && out <= 4 ? (out > 1 && R.put(1, out - 1, 'jumpB', x).span(1, out, 'su', 'pre-jump'), guardFrom(out, false)) : jump(-1); break;
    case 'nj': jump(0); break;
    case 'fj': case 'cfj': jump(1); break;
    case 'cnj': jump(0); break;
    case 'tech': {
      // (→ held from frame 1: he walks at his pace until the press comes out)
      const w = 4 * walkPace(RYU, 'f');
      R.put(1, 4, 'walkF', x, { x1: x + w });
      stepPunch(R, F.ryuStepHP, 5, x + w, 1);
      break;
    }
    // (nothing to block: LP+HP in a crouch is a cr.HP)
    case 'pb': out === 1 ? guardFrom(1, true) : R.put(1, 2, 'crouch', x).move(3, F.ryuCrHP, 'crHP', x, 'LP+HP in a crouch: cr.HP').put(3 + F.ryuCrHP.total, 40, 'crouch', x); break;
    // (the animation and its wait for the ground: SRK_LAND, profile.ts landWaitOf; SRK_X forward)
    // (against the cross-ups the get-up turns him first, pl_turn_ck: the Shoryuken goes toward Magneto, measured)
    case 'srk': tr ? (sf => R.move(1, F.ryuSrkL, 'srk', x, 'Shoryuken (LP)', { tint: 'inv', tintN: F.ryuSrkL.inv ?? 13, face: sf as 1 | -1 }).long(SRK_LAND).put(1 + SRK_LAND, 40, 'stand', x + sf * SRK_X, { face: sf as 1 | -1 }))(cross ? -1 : 1)
      : aid === 'dashpsy' ? R.put(1, 70, 'crouch', x).span(1, 70, 'wk', 'turned: the motion reads the other way, no Shoryuken')
        : R.put(1, 1, 'crouch', x).span(1, 2, 'wk', 'frame 1: holding ↓, the motion\'s middle').move(2, F.ryuSrkL, 'srk', x, 'Shoryuken (LP on frame 2)', { tint: 'inv', tintN: F.ryuSrkL.inv ?? 13 }).long(SRK_LAND).put(2 + SRK_LAND, 40, 'stand', x + SRK_X); break;
    // (the press on frame 1 is lost, W.jabNot: he crouches (3/0) on frame 1 and the first jab starts on 2, measured)
    case 'mash': {
      // the mash presses LP on the even frames: he crouches on 1 and the first jab starts on 2. One
      // that whiffs is followed by the next after a frame crouched (3/1), every 16 frames (trace
      // hit2_meaty_lo+call_shimmy_mash: 24, 40, 56). One blocked is followed by the chain's cr.MP
      // (LP pressed again while the jab can chain), the first press after its hit stop: planned the
      // frame after the block, the hit stop puts it on 16 (trace bait_mash). A jab that hits: hitM
      R.put(1, 1, 'crouchIn', x);
      let t = 2;
      if (ev.k === 'punish' && ev.blocked != null) {
        R.move(t, F.ryuCrLP, 'jab', x, 'cr.LP').move(ev.blocked + 1, F.ryuCrMP, 'crMP', x, 'cr.MP: the chain, LP pressed again');
        t = ev.blocked + 1 + F.ryuCrMP.total;
      } else for (; t + F.ryuCrLP.total < 70; t += F.ryuCrLP.total + 1) R.move(t, F.ryuCrLP, 'jab', x, 'cr.LP').put(t + F.ryuCrLP.total, 1, 'crouch', x);
      R.put(t, 40, 'crouch', x); break;
    }
    case 'roll': case 'tag': R.put(1, 70, 'stand', x); break;
    default: {
      const up = UP_MOVES.find(m => m.id === did);
      R.put(1, 70, 'stand', x);
      if (up) R.span(1, 2, 'ai', '↑: the jump\'s start-up').span(2, 3, 'su', `the ${up.move} starts`);
    }
  }
  const mid = (t: number, by: Track = M) => (R.pos(t).x + by.pos(t).x) / 2;
  const assist = v.cap !== undefined;
  const capHit = v.cap === 'hit';
  // calling Captain Commando: the cell without the call comes first, then the Corridor
  if (assist && (capHit || (ev.k === 'hitM' && ev.by === 'step'))) {
    const g = judge(aid, did, tr, F);
    // the verdict an earlier hit on Ryu decides: the Corridor still hits Magneto on 37 after it
    const after = capHit && !(ev.k === 'hitM' && ev.by === 'cap') && ev.k !== 'trade';
    // (the Psy-Blade blocked: Magneto still dashes in mashing cr.LK, which Captain Commando's
    // landing pushes out of reach: dashLows)
    if (g.ev.k === 'blk' && !after) draw({ ...g.ev, then: undefined }, g.title);
    else if (g.ev.k !== 'hitM' || g.ev.by !== 'cap') draw(g.ev, g.title);
    if (ev.k === 'trade' || after) draw({ k: 'hitM', at: 37, by: 'cap' }, v.title);
    else if (capHit) draw(ev, v.title);   // the stepping punch's hit is drawn with the guard below
    if (ev.k === 'hitM' && ev.by === 'step' && did === 'tech') {
      // hit on 1, Ryu is free on 23 while still mashing: a step forward, and the stepping punch from 25 (measured)
      const s0 = ev.at - F.ryuStepHP.startup + 1, p = R.cut(s0 - 2), f = toM(s0 - 2);
      R.put(s0 - 2, 2, 'walkF', p.x, { x1: p.x + 4 * f, face: f });
      stepPunch(R, F.ryuStepHP, s0, p.x + 4 * f, f);
    }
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
      else if (aid === 'crhp' && ev.confirm) {
        // launched (measured.ts plays the game's launch up to the j.HK), then the j.HK knocks him
        // away out of the air; the scene ends once Magneto has landed (endOf). Measured, in dots: 157
        // up when the j.HK hits; out of its hit stop down to the floor in 16 frames, 126 back; he
        // rights himself (act 15, 13/30) on 50 and lands on 81, 172 further back, 52 up at the top
        const hy = 157, lx = p.x + dir * 2, l2 = lx + dir * 126;
        R.put(ev.at, ev.confirm - ev.at, 'knock', p.x, { x1: lx, y0: p.y, y1: hy, face, tint: 'hit' })
          .put(ev.confirm, 16, 'fallK', lx, { x1: l2, y0: hy, y1: 0, face, tint: 'hit', traced: true })
          .put(ev.confirm + 16, 31, 'airRec', l2, { x1: l2 + dir * 172, y0: 0, y1: 0, arc: 52, face, traced: true })
          .put(ev.confirm + 47, 40, 'stand', l2 + dir * 172, { face, traced: true });
        R.span(ev.confirm, ev.confirm + 16, 'wk', 'hit: knocked away');
        sparks.push({ at: ev.confirm, n: 12, x: mid(ev.confirm), y: hy, kind: 'hit' });
        labels.push({ at: ev.confirm, n: 20, text: 'Hit confirm: Magneto super jumps after him, his j.HK knocks him away, and he air dashes ↘ to the floor: the infinite\'s setup.' });
      }
      else if (aid === 'crhp') R.knock(ev.at, p, dir, face, { h: 110, d: 30 });                       // the cr.HP launches
      else if (ev.by === 'psy') {
        // the heavy Psy-Blade: 24 frames (13/6 on a crouch), hit again PSY_AGAIN on (measured.ts
        // plays the game's lift from the first hit, the second's hit stop in it)
        const an = ev.how === 'cr' ? 'hitCr' : 'hitHi';
        R.react(ev.at, an, p, dir, face, 24);
        const t2 = ev.at + PSY_AGAIN, q = R.cut(t2);
        R.put(t2, 24 - PSY_AGAIN, an, q.x, { x1: p.x + dir * 16, face, tint: 'hit' }).put(ev.at + 24, 60, an === 'hitCr' ? 'crouch' : 'stand', p.x + dir * 16, { face });
      }
      else R.react(ev.at, ev.how === 'lo' ? 'hitLo' : ev.how === 'cr' ? 'hitCr' : 'hitHi', p, dir, face, 11);   // a light normal: 11
      // a light normal's hit on frame 1 leaves Ryu free on 23 (measured, the hit stop and the stun)
      R.span(ev.at, ev.at + (ev.by === 'psy' || aid === 'thr1' || aid === 'crhp' || ev.how === 'air' ? 24 : LIGHT_HIT), 'wk', 'hit');
      sparks.push({ at: ev.at, n: 12, x: mid(ev.at, by), y: aid === 'slp' ? 92 : ev.how === 'lo' || ev.how === 'cr' ? 22 : 64, kind: 'hit' });
      // the blade's first hit lifts him, crouching or not, and its second (PSY_AGAIN on) hits him in
      // the air (measured: every cell)
      if (ev.by === 'psy') sparks.push({ at: ev.at + PSY_AGAIN, n: 12, x: mid(ev.at + PSY_AGAIN, by), y: 70, kind: 'hit' });
      labels.push({ at: ev.at, n: 30, text: title });
      break;
    }
    case 'blk': {
      const by = ev.by === 'psy' && P ? P : M;
      if (ev.air) {
        // guarded in the air: the jump goes on, in the air guard, to its landing
        const land = ev.land ?? 1 + F.ryuJump.total, end = R.pos(land - 1).x, p = R.cut(ev.at), face = toM(ev.at);
        // (the guard stun of the attack blocked, its record's, guard_char_set; act_air_guard_hold
        // counts it down, then he falls guarding while ← is held)
        const k = Math.min(guardStunOf(F[ev.by === 'psy' ? 'psyBlade' : GUARDED[aid] ?? 'magCrLK']?.rec), land - ev.at - 1), q = { x: p.x + (end - p.x) * k / (land - ev.at), y: p.y * 0.8 };
        R.put(ev.at, k, 'airGuardHit', p.x, { x1: q.x, y0: p.y, y1: q.y, tint: 'guard', face }).span(ev.at, ev.at + k, 'gu', 'air guard')
          .put(ev.at + k, land - ev.at - k, 'airGuard', q.x, { x1: end, y0: q.y, y1: 0, face }).span(ev.at + k, land, 'ai', 'falling, guarding')
          .put(land, 40, 'stand', end, { face: toM(land) });
        sparks.push({ at: ev.at, n: 10, x: mid(ev.at), y: p.y + 60, kind: 'guard' });
        labels.push({ at: ev.at, n: 30, text: title });
        break;
      }
      const p = R.cut(ev.from), face = toM(ev.at);
      guardFrom(ev.from, ev.crouch, 70, face);
      // the blade hits a standing guard a second time PSY_AGAIN frames on (it passes over a crouch);
      // on frame 9: its 0x81 frames step back through the first hit stop (hitsim.ts jumpCodes)
      const again = ev.by === 'psy' && !ev.crouch && !ev.more ? ev.at + PSY_AGAIN : null;
      const hits: [number, Track][] = [[ev.at, by], ...(ev.more ? [[ev.more, M] as [number, Track]] : []), ...(again != null ? [[again, by] as [number, Track]] : [])];
      for (const [h, who] of hits) {
        // the guard stun of the attack blocked (its record, guard_char_set), after its hit stop
        const n = guardStunOf(F[who === M ? GUARDED[aid] ?? 'magCrLK' : 'psyBlade']?.rec);
        R.cut(h); R.put(h, n, ev.crouch ? 'cguardHit' : 'guardHit', p.x, { tint: 'guard', face }).put(h + n, 50, ev.crouch ? 'cguard' : 'guard', p.x, { face }).span(h, h + n, 'gu', 'blockstun');
        sparks.push({ at: h, n: 10, x: mid(h, who), y: ev.crouch ? 30 : 60, kind: 'guard' });
      }
      if (ev.pb) {
        // (from the second frame after the guard's hit stop, guard_back_tbl's 27 frames, 212 dots)
        const t = guardBackFrom(hits[hits.length - 1][0], 10), who = ev.more ? M : by, q = who.pos(t);
        const xe = Math.min(205, q.x + guardBackAt(GUARD_BACK.length));
        who.cut(t);
        if (who === P) who.put(t, 30, 'leave', q.x, { x1: q.x + 300, y1: 120 });
        else who.put(t, GUARD_BACK.length, 'guardHit', q.x, { x1: xe }).put(t + GUARD_BACK.length, 50, 'stand', xe);
        if (who === M && P) { const pq = P.pos(ev.at + 10); P.cut(ev.at + 10); P.put(ev.at + 10, 30, 'leave', pq.x, { x1: pq.x + 300, y1: 120 }); }
        R.span(t, t + GUARD_BACK.length, 'gu', 'push block');
        labels.push({ at: t, n: GUARD_BACK.length, text: 'Push block: the attacker slides away (act_guard_back).' });
      } else labels.push({ at: ev.at, n: 30, text: title });
      if (ev.then !== undefined) low(ev.then);
      if (ev.miss !== undefined) dashLows(ev.miss);
      break;
    }
    case 'thrR': case 'tech': {
      if (ev.k === 'thrR') {
        const p = R.cut(ev.at);
        R.put(ev.at, 10, 'held', p.x, { tint: 'hit' }).span(ev.at, ev.at + 10, 'wk', 'grabbed: the thrower freezes 10 frames');
        // →+HP throws the victim the way Magneto holds: on, past where Ryu stood, knocked down
        R.put(ev.at + 10, 14, 'held', p.x, { x1: p.x - 10, y1: 20 }).knock(ev.at + 24, { x: p.x - 10, y: 20 }, -1, 1, { h: 40, d: 80 }).span(ev.at + 10, 70, 'wk', 'thrown: knocked down');
        labels.push({ at: ev.at, n: 40, text: title });
      } else {
        // the tech: Ryu is grabbed on Magneto's throw's first frame g and held up in his grip (16/0,
        // measured: HELD_X in front of him, HELD_Y up) through the 10-frame freeze, his break and its
        // 10-frame wait (pl_catch_escape: escape_first_ck, escape_delay); on ev.at both are let go
        // (escape_first): Magneto drops where he stands (pl_jump_ret: 1/10, landing 1/3), and Ryu,
        // held off the ground, hops back (act_escape type 0: 13/32, 7 dots a frame away, 5.5 up,
        // 0.25 a frame less) to the ground
        const g = [...M.steps].reverse().find(s => s.a === 'throw' && s.at <= ev.at)?.at ?? ev.at - 23;
        const q = M.cut(g), dir = R.pos(g).x < q.x ? -1 : 1, hx = q.x + dir * HELD_X;
        R.steps = R.steps.filter(s => s.at < g).map(s => s.at + s.n > g ? { ...s, n: g - s.at } : s);
        R.put(g, ev.at - g, 'held', hx, { y0: HELD_Y, y1: HELD_Y, tint: 'hit' }).span(g, g + 10, 'wk', 'grabbed: the thrower freezes 10 frames').span(g + 10, g + 14, 'ac', 'tech window: 4 frames');
        M.put(g, ev.at - g, 'throw', q.x).put(ev.at, 1, 'fallJ', q.x).put(ev.at + 1, 6, 'land', q.x).put(ev.at + 7, 40, 'stand', q.x);
        let x = hx, y = HELD_Y, vy = 5.5, t = ev.at;
        for (; y > 0 && t < ev.at + 80; t++, x += dir * 7, y += vy, vy -= 0.25) R.put(t, 1, 'techAir', x, { y0: y, y1: y, face: (-dir) as 1 | -1, e0: t - ev.at, traced: true });
        R.put(t, 6, 'landB', x, { face: (-dir) as 1 | -1 }).put(t + 6, 40, 'stand', x, { face: (-dir) as 1 | -1 });
        sparks.push({ at: ev.at, n: 12, x: (hx + q.x) / 2, y: 60, kind: 'tech' });
        labels.push({ at: ev.at, n: 30, text: 'Teched: both knocked apart (pl_catch_escape).' });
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
      // (crouching as it hits, the crouching reactions: 13/6, then 13/7, trace late_mash)
    const crouched = ['crouchIn', 'crouch', 'crLK', 'crMK', 'crLP', 'crHP'].includes([...M.steps].reverse().find(q => q.at <= ev.at - 1)?.a ?? '');
    const q = M.cut(ev.at), by = ev.k === 'hitM' ? ev.by : 'srk';
      if (by === 'jab') {
        // the jab hits: the next press after its hit stop chains the cr.MP, which hits him again
        // (traces late_mash, slp_mash, thr1_mash: cr.MP from 16, hitting on 22), then he crouches
        const m0 = ev.at + (F.ryuCrLP.rec?.hitstop ?? 10) + 1, h2 = m0 + F.ryuCrMP.startup - 1, rx = R.cut(m0).x;
        R.move(m0, F.ryuCrMP, 'crMP', rx, 'cr.MP: the chain, LP pressed again').put(m0 + F.ryuCrMP.total, 60, 'crouch', rx);
        sparks.push({ at: h2, n: 12, x: mid(h2), y: 40, kind: 'hit' });
      }
      if (by === 'chp') {
        // LP+HP with nothing blocked: the crouching guard, then the cr.HP from frame 3 (measured)
        const s0 = ev.at - F.ryuCrHP.startup + 1, rx = R.cut(s0).x;
        R.move(s0, F.ryuCrHP, 'crHP', rx, 'LP+HP: cr.HP').put(s0 + F.ryuCrHP.total, 40, 'crouch', rx);
      }
      if (by === 'jab' && q.y < 8) {
        M.react(ev.at, crouched ? 'hitCr' : 'hitHi', q, 1, -1, 11);        // cr.LP: reaction 0, 11 frames
        // and the chained cr.MP's, still in that stun (hit stops and lengths: hitsim.ts)
        const h2 = ev.at + (F.ryuCrLP.rec?.hitstop ?? 10) + F.ryuCrMP.startup;
        M.react(h2, crouched ? 'hitCr' : 'hitHi', M.cut(h2), 1, -1, 18);
      }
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
        // the stepping punch is blocked twice, STEP_SECOND frames apart, by its two records
        const step = R.steps.some(s => s.a === 'stepHP' && s.at <= b && b < s.at + s.n), b2 = b + STEP_SECOND;
        M.put(b - 2, 2, 'guard', q.x).put(b, 18, 'guardHit', q.x, { tint: 'guard' });
        if (step) M.put(b2, 18, 'guardHit', q.x, { tint: 'guard' });
        M.put((step ? b2 : b) + 18, 30, 'stand', q.x).span(b - 2, (step ? b2 : b) + 18, 'gu', 'guard');
        // (Ryu's attack: a called assist nearer the spark is not what he blocks)
        sparks.push({ at: b, n: 10, x: mid(b), y: 60, kind: 'guard', by: 'point', ...(step ? { rec: STEP_RECS[0] } : {}) });
        if (step) sparks.push({ at: b2, n: 10, x: mid(b2), y: 60, kind: 'guard', by: 'point', rec: STEP_RECS[1] });
        labels.push({ at: b, n: 20, text: 'Magneto blocks.' });
      } else labels.push({ at: 6, n: Math.max(10, ev.at - 14), text: title });
      punish(ev.at, ev.by);
      break;
    }
    case 'race': labels.push({ at: 4, n: 30, text: 'Frame 4: the throw and the jump\'s take-off meet.' }); break;
    case 'esc': case 'none':
      if (ev.k === 'none' && ev.blocked != null && !call) {
        // Magneto blocks Ryu's attack (the shimmy's guard: a cr.HP); the block's push is the contact's
        // (hitsim.ts: Magneto against the edge, Ryu slides back)
        const b = ev.blocked, q = M.cut(b - 2);
        M.put(b - 2, 2, 'guard', q.x).put(b, 18, 'guardHit', q.x, { tint: 'guard' }).put(b + 18, 40, 'stand', q.x).span(b - 2, b + 18, 'gu', 'guard');
        sparks.push({ at: b, n: 10, x: mid(b), y: 40, kind: 'guard', by: 'point' });
        labels.push({ at: b, n: 20, text: title });
      } else labels.push({ at: 6, n: 30, text: title });
      break;
  }
  }
  /** Magneto, ahead after the block, goes low: a cr.LK (dashing in first if he is far) that hits on frame t */
  function low(t: number) {
    // (LK pressed while the blocked s.LP can still chain comes out as the chain's medium, cr.MK
    // (10/1), on 19; after a landing it is cr.LK (traces slp_sg, tjf_sg, tjx_xg))
    const chained = aid === 'slp', L = chained ? F.magCrMK : F.magCrLK, s0 = t - L.startup + 1, rx = R.pos(t).x, q = M.pos(s0);
    // the cr.LK reaches about 70 dots: from further he dashes in first
    const side = q.x >= rx ? 1 : -1, far = Math.abs(q.x - rx) > 70, tx = far ? rx + side * 55 : q.x, mf: 1 | -1 = side > 0 ? -1 : 1;
    const n = far ? Math.min(20, Math.max(4, Math.round(Math.abs(q.x - tx) / 6))) : 0;
    M.cut(s0 - n);
    if (far) M.put(s0 - n, n, 'dash', q.x, { x1: tx, face: mf }).span(s0 - n, s0, 'wk', 'dash in');
    M.move(s0, L, chained ? 'crMK' : 'crLK', far ? tx : q.x, chained ? 'cr.MK (low, chained)' : 'cr.LK (low)', { face: mf }).put(s0 + L.total, 40, 'stand', far ? tx : q.x, { face: mf });
    const p = R.cut(t);
    R.react(t, 'hitLo', p, side > 0 ? -1 : 1, side > 0 ? 1 : -1, 11).span(t, t + 24, 'wk', 'hit');
    sparks.push({ at: t, n: 12, x: (rx + (far ? tx : q.x)) / 2, y: 22, kind: 'hit' });
    labels.push({ at: t, n: 30, text: `Magneto, ahead, goes low: the ${chained ? 'cr.MK' : 'cr.LK'} hits the standing guard.` });
  }
  /** with the call, after the blocked Psy-Blade: Magneto dashes in from frame t mashing cr.LK, the
   *  first out of the dash on its sixth frame (its slide, measured.ts '10/0/dash'), the next two
   *  frames after each ends; Captain Commando, landing between them on 23, pushes him back
   *  (push.ts), and the cr.LKs miss until the Corridor hits him (measured: psy ← and ↖ with the
   *  call, the dash on 6, cr.LK on 12 and 28) */
  function dashLows(t: number) {
    const L = F.magCrLK, q = M.pos(t), side = q.x >= R.pos(t).x ? 1 : -1, mf: 1 | -1 = side > 0 ? -1 : 1;
    M.cut(t); M.put(t, DASH_LOW, 'dash', q.x, { face: mf }).span(t, t + DASH_LOW, 'wk', 'dash in');
    for (let s0 = t + DASH_LOW; s0 < t + 120; s0 += L.total + 2)
      M.move(s0, L, 'crLK', q.x, 'cr.LK (mashed)', { face: mf }).put(s0 + L.total, 2, 'crouch', q.x, { face: mf });
  }
  /** Ryu's assist call: Captain Commando jumps in on frame 1 and lands between them on 23. With Ryu
   *  hit or thrown by then he leaves; else the Corridor reaches Magneto on 37, a hit or a block */
  let C: Track | null = null;
  if (assist) {
    const land = (R.pos(23).x + M.pos(23).x) / 2;
    // measured: in the air from frame 2, on the floor on 23, his Corridor or his exit from 24
    // (his height measured: 64 dots up on frame 2, 78.5 at the top on 8, 7.5 on 22, landing on 23: the plan's
    // height on 22 is where measured.ts sets the measured path)
    C = new Track(1).put(2, IN_AIR, 'jumpIn', R.pos(1).x - 140, { x1: land, y0: 64, y1: 0, arc: 24.5 }).span(2, 2 + IN_AIR, 'ai', 'Captain Commando comes in (A1 in the get-up)');
    if (v.cap === 'leave') {
      C.put(23, 1, 'stand', land).put(24, 30, 'leave', land, { x1: land - 300, y1: 120 }).span(23, 31, 'wk', 'Ryu is hit: Captain Commando leaves without attacking');
      labels.push({ at: 23, n: 20, text: 'Captain Commando lands to find Ryu hit, and leaves.' });
    } else {
      C.put(23, 1, 'stand', land).put(24, 49, 'corridor', land).span(24, 37, 'su', 'Captain Corridor: start-up').span(37, 45, 'ac', 'Captain Corridor').put(73, 30, 'leave', land, { x1: land - 300, y1: 120 });
      // hit before he lands, Ryu is free again by then: an assist only leaves a point still hit or thrown
      if (ev.k === 'hitR' && ev.at < 23)
        labels.push({ at: 23, n: 14, text: 'Frame 23: Ryu is free again as Captain Commando lands, so he attacks.' });
      if (v.cap === 'block') {
        // measured: he guards from the Corridor's first frame (24), or as soon as he is free on the
        // floor; crouching unless he was walking back or standing (the bait and the Psy-Blade)
        const step = ev.k === 'hitM' && ev.by === 'step' ? ev.at : 0, low = aid !== 'bait';
        const free = (t: number) => { const s = [...M.steps].reverse().find(q => q.at <= t); return !s || (['stand', 'crouch', 'walkB', 'walkF', 'guard'].includes(s.a) && M.pos(t).y < 1); };
        let g0 = 24; while (g0 < 37 && !free(g0)) g0++;
        const q = M.cut(g0), hold = g0 + (low ? 9 : 7);
        if (g0 < 37) M.put(g0, Math.min(hold, 37) - g0, low ? 'cguard' : 'guard', q.x).put(hold, 37 - hold, low ? 'cguardHold' : 'guardHold', q.x);
        // the guard stun holds him until 68 (the hit stop's 13 frames are added by hitsim.ts), the
        // standing guard turning to a crouching one on 62; then he crouches, from 74
        // (its record: 12 frames of hit stop and 18 of guard stun, so free on 68, as measured)
        const cr = F.capCorridor.rec, guardEnd = CORRIDOR_AT + guardHeldOf(cr);
        const gEnd = (step || guardEnd) - (step ? 0 : (cr?.hitstop ?? 12) + 1);
        M.put(37, (low || step ? gEnd : gEnd - 6) - 37, low ? 'cguardHit' : 'guardHit', q.x, { tint: 'guard' }).span(g0, step || guardEnd, 'gu', 'guards the Corridor');
        if (step) {
          // the stepping punch's two hits, on the crouching guard the Corridor still holds (measured)
          for (const t of [step, step + STEP_SECOND]) {
            M.put(t, t === step ? STEP_SECOND : 40, 'hitCr', q.x, { tint: 'hit' });
            sparks.push({ at: t, n: 12, x: q.x - 12, y: 40, kind: 'hit', by: 'point', rec: t === step ? STEP_RECS[0] : STEP_RECS[1] });
          }
          M.put(step + STEP_SECOND + 40, 40, 'crouch', q.x).span(step, 70, 'wk', 'hit');
          labels.push({ at: step, n: 30, text: 'Held in guard by the Corridor, Magneto takes both hits of the stepping punch.' });
        } else {
          if (!low) M.put(gEnd - 6, 6, 'cguardHold', q.x);
          M.put(gEnd, 6, 'guardEnd', q.x).put(gEnd + 6, 40, 'crouch', q.x);
        }
        sparks.push({ at: 37, n: 10, x: q.x - 8, y: 50, kind: 'guard', by: 'assist' });
        labels.push({ at: 37, n: 24, text: 'Magneto blocks the Corridor.' });
      }
    }
  }
  /** Magneto punishes Ryu's recovery on frame t: with the measured move from where he is (the
   *  s.LP blast, whose box runs 102 dots ahead, or the cr.LP into a crouch), else dashing in to
   *  launch him */
  function punish(t: number, by?: 'slp' | 'crlp') {
    if (by) {
      const L = by === 'slp' ? F.magSLP : F.magCrLP, start = t - L.startup + 1, q = M.pos(start), p = R.pos(t);
      const mf: 1 | -1 = q.x > p.x ? -1 : 1, dir: 1 | -1 = mf === -1 ? -1 : 1;
      M.cut(start);
      M.move(start, L, by === 'slp' ? 'sLP' : 'crLP', q.x, by === 'slp' ? 's.LP (the magnetic blast)' : 'cr.LP', { face: mf })
        .put(start + L.total, 40, by === 'slp' ? 'stand' : 'crouch', q.x, { face: mf });
      R.cut(t);
      if (p.y > 8) R.knock(t, p, dir, mf === -1 ? 1 : -1, { h: 10, d: 70 }).span(t, 70, 'wk', 'hit');
      else R.react(t, by === 'crlp' ? 'hitCr' : 'hitHi', p, dir, mf === -1 ? 1 : -1, 11).span(t, t + 24, 'wk', 'hit');
      sparks.push({ at: t, n: 12, x: p.x + (q.x > p.x ? 12 : -12), y: p.y + (by === 'crlp' ? 30 : 60), kind: 'hit' });
      labels.push({ at: t, n: 30, text: by === 'slp' ? 'Magneto punishes: the s.LP blast reaches from where he is.' : 'Magneto punishes: the cr.LP reaches the crouching Ryu.' });
      return;
    }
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

/** the raw tag's timeline and words: the scene itself is the trace's (tagScene) */
function tagPlan(aid: string, ev: Extract<Ev, { k: 'tag' }>, tr: boolean, o: { M: Track; P: Track | null; R: Track; sparks: Spark[]; labels: Plan['labels'] }): Plan {
  const { M, P, R, sparks, labels } = o, T = tagCell(aid, tr), C = new Track(1);
  // (measured: he turns to hop off on 29, a frame sooner where he starts it turned round, and is off the screen by 64)
  const hop = ev.in + 10;
  R.put(1, 70, 'stand', RX).span(ev.start, 64, 'iv', 'the raw tag: can\'t be hit or thrown').span(ev.start, hop, 'wk', 'calls his partner in')
    .span(hop, 64, 'ai', 'hops off the screen');
  C.span(ev.in, ev.in + 1, 'ai', 'comes in').span(ev.in + 1, ev.in + TAG_KICK, 'ac', 'the tag\'s kick').span(ev.in + TAG_KICK, T.cap, 're', `landed, free on ${T.cap}`);
  if (ev.how === 'psy') { if (P) { P.cut(ev.at); P.span(ev.at, 70, 'wk', 'hit, launched'); } }
  else {
    M.cut(ev.at);
    if (ev.how === 'hit') M.span(ev.at, 70, 'wk', 'hit, launched');
    else M.span(ev.at, T.mag!, 'gu', `guards the kick, free on ${T.mag}`);
  }
  labels.push({ at: ev.start, n: ev.at - ev.start, text: `LP+LK on frame ${ev.start}: Ryu tags out. He can't be hit or thrown.` });
  labels.push({ at: ev.at, n: 26, text: ev.how === 'hit' ? 'Captain Commando\'s kick hits Magneto.' : ev.how === 'psy' ? 'Captain Commando\'s kick hits Psylocke.' : 'Magneto blocks Captain Commando\'s kick.' });
  if (T.mag) labels.push({ at: Math.max(ev.at + 26, T.mag - 4), n: 30, text: `Magneto is free on ${T.mag}, Captain Commando only on ${T.cap}: he can be punished.` });
  return { ryu: R, mag: M, psy: P, cap: C, sparks, labels };
}
/** the tag's kick, frames from the partner's first to his landing (Captain Commando, measured) */
const TAG_KICK = 30;

/** a cell's outcome: the verdict, its timeline rows, and its scene plan */
export function resolve(a: Option, d: Option, o: { tr: boolean; F: Moves; call?: boolean }): Outcome {
  const v0 = o.call ? judgeCall(a.id, d.id, o.tr, o.F) : judge(a.id, d.id, o.tr, o.F);
  const v = confirmed(a.id, v0);
  // (an up row's scene is its recording: nothing of its verdict is planned)
  const p = plan(a.id, d.id, isUpRow(d.id) ? { ...v, ev: { k: 'none' } } : v, o.F, o.tr, !!o.call);
  // the rows cover the scene's frames (sceneOf): from LEAD - 1 frames before frame 1 to frame LAST
  const clip = (s: Span[]) => s.map(x => ({ ...x, a: Math.max(1 - LEAD, x.a), b: Math.min(LAST + 1, x.b) })).filter(x => x.b > x.a);
  const rows: Row[] = [{ label: 'Ryu', spans: clip(p.ryu.spans) }, { label: 'Magneto', spans: clip(p.mag.spans) }];
  if (p.psy) rows.push({ label: 'Psylocke', spans: clip(p.psy.spans) });
  if (p.cap) rows.push({ label: 'Captain Commando', spans: clip(p.cap.spans) });
  return { ...v, rows, plan: p };
}

/** the attacks whose hit Magneto confirms: the scenario ends on it (no second step after the hit) */
export const CONFIRMS = new Set(['crhp']);
/** the launcher's hit on Ryu ends the scenario: Magneto's (W.launch) */
function confirmed(a: string, v: Verdict): Verdict {
  if (!CONFIRMS.has(a) || v.side !== 'M' || v.ev.k !== 'hitR' || v.ev.by !== 'mag') return v;
  return { ...v, short: 'hit confirm', why: [...v.why, W.launch], ev: { ...v.ev, confirm: LAUNCH_HIT } };
}

/** a cell's scene: plan frame 1 is scene frame LEAD, and it runs to plan frame LAST */
export const LEAD = 42, LAST = 70;
/** the outcome as a scene for the Duel canvas; `free` is the scene frame of Ryu's frame 1 */
/** atDecision: end on the decision itself, never on the verdict's later hit (the second step's join) */
export function sceneOf(_a: Option, d: Option, out: Outcome, L: Loaded, whole = false, decide: number | null = null, atDecision = false): Scene & { free: number } {
  if (out.ev.k === 'tag') return tagScene(_a.id, out, L);
  // (a hit confirm runs on to Magneto's landing: confirmEnd)
  const P = planScene(out.plan, L, LEAD, out.ev.k === 'hitR' && out.ev.confirm ? Math.max(LAST, LAUNCH_LAND + HIT_SHOWN + 1) : LAST);
  const S = playWalls(playPush(playMeasured(playRules(playHold(P, holdsOf(_a.id, d.id, P)), { pushBlock: d.id === 'pb' }), d.id)));
  if (whole) return S;   // the cell played to LAST, past its first decision (the scorer's and the camera's checks)
  const E = endOf(S, out, decide);
  return atDecision ? E : showsVerdict(S, out, E);
}
type TagRun = [number, number, number, number, number, 0 | 1, 1 | -1, number, number, number, number];
type TagTrace = Partial<Record<'r' | 'c' | 'm' | 'p', TagRun[]>> & { cam: [number, number][] };
const TAG_SCENES = TAGS as unknown as { first: number; cells: Record<string, TagTrace> };
/** the raw tag's scene, as Flycast played the cell (wakeup_tag.json): every fighter's animation and
 *  place and the camera's eye are the trace's, its hit stops and pushes in them, so none of the
 *  contact rules are played over it. It runs to LAST; the one contact is the partner's kick */
function tagScene(a: string, out: Outcome, L: Loaded): Scene & { free: number } {
  const ev = out.ev as Extract<Ev, { k: 'tag' }>, T = TAG_SCENES.cells[a + (ev.start === 1 ? '.tr' : '')], total = LEAD + LAST;
  const actors: Actor[] = [], at = new Map<string, number>();
  const add = (w: 'r' | 'c' | 'm' | 'p', id: number, team: 0 | 1, o: Partial<Actor>) => {
    const c = L.chars[id], rows = T?.[w]; if (!c || !rows) return;
    at.set(w, actors.length);
    // (scene frame 0 shows its first frame: poseAt)
    const segs: Seg[] = rows.filter(q => q[0] + LEAD - 1 < total).map(([t, n, g, i, e, still, face, x0, x1, y0, y1]) =>
      ({ at: t + LEAD - 1, n, g, i, hold: false, e0: e, ...(still ? { still: true } : {}), x0, x1, y0, y1, face, traced: true }));
    actors.push({ C: c.C, pix: c.pix, segs, colour: 0, team, ...o });
  };
  add('p', PSYLOCKE, 1, { point: false, assist: true });
  add('c', CAPTAIN_COMMANDO, 0, { point: false, assist: true });
  add('m', MAGNETO, 1, { point: true, assist: false });
  add('r', RYU, 0, { point: true, assist: false, front: true });
  const t = ev.at + LEAD - 1, C = actors[at.get('c')!], who = at.get(ev.how === 'psy' ? 'p' : 'm')!, kind = ev.how === 'block' ? 'guard' as const : 'hit' as const;
  const contacts: Contact[] = [], sparks: Spark[] = [], c = C && poseAt(C, t), d = actors[who] && poseAt(actors[who], t);
  if (c && d) {
    const r = recordOf(C.C, c.s.g, c.s.i), b = (n: number) => r ? parseInt(r[1].substr(2 * n, 2), 16) : 0, vector = (b(8) ^ 0x80) - 0x80, right = c.s.face > 0;
    contacts.push({ at: t, att: at.get('c')!, def: who, kind, rec: r?.[0] ?? null, H: b(5), mark: b(0x0B), se: r ? b(0x0D) : 0xff, vector, steps: null });
    sparks.push({ at: t + MARK_DELAY, n: 12, x: d.x + (c.x > d.x ? 12 : -12), y: Math.max(30, Math.min(75, c.y + 25)), kind, by: 'assist', mark: b(0x0B), vector: right ? 32 - vector & 31 : vector & 31 });
  }
  const cam = Array.from({ length: total }, (_, k) => { const [x, rise] = T.cam[Math.max(0, Math.min(T.cam.length - 1, k + 1 - LEAD - TAG_SCENES.first))]; return { x, rise }; });
  return { actors, sparks, contacts, cam, total, free: LEAD, rules: true, labels: out.plan.labels.map(l => ({ ...l, at: l.at + LEAD - 1 })) };
}
function endOf(S: Scene & { free: number }, out: Outcome, decide: number | null) {
  const cf = confirmEnd(S, out);
  if (cf) return cf;
  if (decide != null) { const f = followOf(S); return endAt(S, Math.min(decide, f ? f.start - S.free : Infinity)); }
  const h = endAtFollow(S) ?? (hitFirst(out) ? endAtHit(S) : S);
  return h !== S ? h : endAtFree(S) ?? S;
}
/** a hit confirm's scene: through the follow-up (the launcher's j.HK and the air dash ↘) to
 *  Magneto's landing and HIT_SHOWN frames after; the scenario ends there */
function confirmEnd(S: Scene & { free: number }, out: Outcome) {
  const f = out.ev.k === 'hitR' ? out.ev.confirm : undefined;
  if (f == null) return undefined;
  const c = (S.contacts ?? []).find(c => c.kind === 'hit' && Math.abs(c.at - (S.free - 1 + f)) <= 1);
  return c ? endAt(S, LAUNCH_LAND + HIT_SHOWN) : undefined;
}

/** a first-level scene always shows the hit its verdict names (Ryu's or Magneto's, a trade, a
 *  punish, the Corridor hitting Magneto): it runs at least to that contact, its hit stop and
 *  HIT_SHOWN frames of the reaction, whatever its decision frame. A punish after a block is named
 *  as the block (firstLevel), so it adds nothing. The Corridor's hit is shown even where the cell
 *  has a second step that decides it earlier (Magneto's cancel of the blocked move,
 *  test_wakeup_cancel.py): the one first level that plays past its second decision */
function showsVerdict(S: Scene & { free: number }, out: Outcome, E: Scene & { free: number }): Scene & { free: number } {
  const cs = (S.contacts ?? []).filter(c => c.kind === 'hit'), ev = out.ev, named: typeof cs = [];
  // a punish after a block names the block (firstLevel): the punish is the second step's
  const relabelled = ev.k === 'punish' && ev.blocked != null;
  if ('at' in ev && ['hitR', 'hitM', 'trade', 'punish', 'hitPsy'].includes(ev.k) && !relabelled) {
    const c = cs.filter(c => Math.abs(c.at - (S.free - 1 + ev.at)) <= 3).sort((p, q) => Math.abs(p.at - (S.free - 1 + ev.at)) - Math.abs(q.at - (S.free - 1 + ev.at)))[0];
    if (c) named.push(c);
  }
  if (out.cap === 'hit') { const c = cs.find(c => S.actors[c.att]?.assist && S.actors[c.def]?.point); if (c) named.push(c); }
  const need = Math.max(-1, ...named.map(c => c.at + c.H + 1 + HIT_SHOWN), assistOut(S, E.total - 1), ...movesOut(S, E.total - 1));
  return need > E.total - 1 && need < S.total ? endAt(S, need - S.free + 1) : E;
}
/** a point's attack already started by the scene's end that connects after it (Ryu's cr.HP from
 *  ↙ LP+HP, blocked on 12 with the decision on 9): the first level shows its contact, the hit stop
 *  and HIT_SHOWN frames after */
function movesOut(S: Scene, end: number) {
  return (S.contacts ?? []).filter(c => c.at > end && (c.kind === 'hit' || c.kind === 'guard') && S.actors[c.att]?.point).flatMap(c => {
    const A = S.actors[c.att], p = poseAt(A, end), q = poseAt(A, c.at);
    if (!p || !q || p.s.g !== q.s.g || p.s.i !== q.s.i || p.s.g < 7) return [];
    for (let t = end + 1; t < c.at; t++) { const r = poseAt(A, t); if (!r || r.s.g !== p.s.g || r.s.i !== p.s.i) return []; }
    return [c.at + c.H + 1 + HIT_SHOWN];
  });
}
/** the last frame of an assist's attack that hit or was guarded by the scene's end (Psylocke's
 *  Psy-Blade, 21/12): a first-level scene shows it to its end. Nothing else decides in it (the
 *  points are in its hit or guard stun, or in the air) */
function assistOut(S: Scene, end: number) {
  let out = -1;
  for (const c of S.contacts ?? []) {
    const A = S.actors[c.att];
    if (c.at > end || !A || A.point || (c.kind !== 'hit' && c.kind !== 'guard')) continue;
    const p = poseAt(A, end);
    if (!p || p.s.g !== 21) continue;
    let t = end;
    for (let q = poseAt(A, t + 1); t < S.total - 1 && q && q.s.g === p.s.g && q.s.i === p.s.i; q = poseAt(A, ++t + 1));
    out = Math.max(out, t);
  }
  return out;
}

/** a point on the floor with nothing to finish: standing, crouching or walking (groups 0 and 3),
 *  or holding a guard with no guard stun (5/0, 5/4) */
function freeAt(S: Scene, k: number, t: number) {
  const p = poseAt(S.actors[k], t);
  return !!p && (p.s.g === 0 || p.s.g === 3 || (p.s.g === 5 && (p.s.i === 0 || p.s.i === 4))) && p.y <= 0.5;
}
/** a first-level scene with no measured second decision (no second step for the cell) ends where
 *  the next decision is anyway: the first frame, after the first contact (or frame 1 if none),
 *  on which both points are free, shown for HIT_SHOWN frames */
export function endAtFree(S: Scene & { free: number }): (Scene & { free: number; hitEnd: number }) | undefined {
  const pts = [0, 1].map(team => S.actors.findIndex(a => a.point && a.team === team));
  if (pts.some(k => k < 0)) return undefined;
  const c = (S.contacts ?? [])[0], from = c ? c.at + 1 : S.free;
  for (let t = from; t < S.total; t++)
    if (pts.every(k => freeAt(S, k, t))) return t + HIT_SHOWN < S.total - 1 ? endAt(S, t + HIT_SHOWN - S.free + 1) : undefined;
  return undefined;
}

/** HOLD_FROM: Magneto's first frame holding ← when he waits (the bait): he lands from the
 *  knockdown's jump and walks back (0/3) from frame -6, the hold's frame before (measured) */
const HOLD_FROM = -5;
/** who holds back in a cell, frame by frame (holdback.ts): Magneto when he waits, Ryu holding ← or
 *  ↙ from his first free frame */
export function holdsOf(a: string, d: string, S: Scene): Hold[] {
  const pt = (team: number) => S.actors.findIndex(x => x.point && x.team === team), out: Hold[] = [];
  if (a === 'bait' && pt(1) >= 0) out.push({ k: pt(1), from: HOLD_FROM, to: LAST });
  if ((d === 'sg' || d === 'cg') && pt(0) >= 0) out.push({ k: pt(0), from: 1, to: LAST, low: d === 'cg' });
  return out;
}

/** a first-level scene ends on its second decision's frame (decision.ts decisionAt), holding it:
 *  what the second step decides (Captain's Corridor, a follow-up) never plays in it. A follow-up
 *  the plan starts before that frame ends it the frame before (endAtFollow) */
export function endAt(S: Scene & { free: number }, frame: number): Scene & { free: number; hitEnd: number } {
  const end = Math.max(0, Math.min(S.total - 1, S.free - 1 + frame));
  return { ...S, total: end + 1, hitEnd: end - S.free + 1 };
}

/** the scene of a cell whose first block or hit is followed by another move (anyone's) ends before
 *  it: the contact, its hit stop and HIT_SHOWN frames after, or the frame before the next move
 *  starts if that comes first. A move's own later hits (the Psy-Blade's second, a mashed jab's)
 *  are not a follow-up. Undefined where nothing follows */
export function endAtFollow(S: Scene & { free: number }): (Scene & { free: number; hitEnd: number }) | undefined {
  const f = followOf(S);
  if (!f) return undefined;
  return endAt(S, Math.min(f.first.at + f.first.H + 1 + HIT_SHOWN, f.start - 1) - S.free + 1);
}

/** the first block or hit, and the scene frame the next move (anyone's) after it starts: where its
 *  attacker's animation at its contact starts */
function followOf(S: Scene & { free: number }) {
  const cs = S.contacts ?? [], first = cs.find(c => c.kind === 'hit' || c.kind === 'guard' || c.kind === 'throw');
  if (!first || first.kind === 'throw') return undefined;
  const move = (c: typeof first) => { const p = poseAt(S.actors[c.att], c.at); return p ? `${c.att}/${p.s.g}/${p.s.i}` : `${c.att}`; };
  const next = cs.find(c => c.at > first.at && c.at < S.total - 1 && move(c) !== move(first));
  if (!next) return undefined;
  const a = S.actors[next.att], k = move(next).split('/').slice(1).join('/');
  let start = next.at;
  while (start > first.at + 1) { const p = poseAt(a, start - 1); if (!p || `${p.s.g}/${p.s.i}` !== k) break; start--; }
  return { first, start };
}

/** a cell whose first decision ends in Ryu being hit by Magneto's side (with the call, the tech
 *  row's hit before the Corridor's stepping punch too); a block (a punish after it included), a
 *  throw, a tech or nothing keeps its scene whole */
export function hitFirst(v: Verdict) {
  return v.ev.k === 'hitR' || (v.ev.k === 'hitM' && v.ev.by === 'step');
}
/** frames of Ryu's hit reaction a first-level scene shows after his hit stop */
export const HIT_SHOWN = 8;
/** a first-level scene where Ryu is hit (before any throw of his or of him) stops there: the
 *  contact, his hit stop (H + 1 frames) and HIT_SHOWN frames of his reaction, or the frame before
 *  anyone else's next contact if that comes first (the Corridor's); what follows is the second
 *  decision's. Its last frame, in plan frames, is hitEnd */
export function endAtHit<S extends Scene & { free: number }>(S: S): S & { hitEnd?: number } {
  const r = S.actors.findIndex(a => a.point && a.team === 0), cs = S.contacts ?? [];
  const first = cs.find(c => c.def === r && c.kind !== 'guard');
  if (!first || first.kind !== 'hit') return S;
  const later = cs.find(c => c.at > first.at && c.att !== first.att);
  const end = Math.min(first.at + first.H + 1 + HIT_SHOWN, later ? later.at - 1 : Infinity, S.total - 1);
  return { ...S, total: end + 1, hitEnd: end - S.free + 1 };
}

/** an assist leaving from x, y (act_change_assist_end, then act_change_out): its end pose
 *  (Char_Change 4, 24/4) where it stands for 42 frames (timer0 40, counted below zero, then the
 *  change; measured: Captain Commando 24 to 65), then hops backwards off the screen
 *  (act_change_out_bound, 24/2): 10 dots a frame back and 8 up, falling 0.375 a frame, so a hop of
 *  about 43 frames and 85 dots high, bounding again if it lands on the screen. Psylocke, after her
 *  Psy-Blade, stays in 24/4 for as long as the traces run (at least 68 frames): no hop */
export const LEAVE_END = 42, HOP_N = 43, HOP_UP = 85, HOP_X = 10, STAYS = 400;
function leaving(at: number, x: number, y: number, face: 1 | -1, hop = true): Seg[] {
  const back = -face, segs: Seg[] = [{ at, n: hop ? LEAVE_END : STAYS, g: 24, i: 4, hold: false, x0: x, y0: y, face }];
  if (!hop) return segs;
  for (let k = 0, t = at + LEAVE_END, x0 = x; k < 3; k++, t += HOP_N, x0 += back * HOP_X * HOP_N)
    segs.push({ at: t, n: HOP_N, g: 24, i: 2, hold: false, x0, x1: x0 + back * HOP_X * HOP_N, y0: 0, y1: 0, arc: HOP_UP, face });
  return segs;
}

/** any plan as a scene: plan frame 1 is scene frame `lead`, and the scene runs to plan frame
 *  `last` (the second step's scenes use it too, second.ts) */
export function planScene(p: Plan, L: Loaded, lead: number, last: number): Scene & { free: number } {
  const actors: Actor[] = [];
  const add = (who: Who, id: number, tr: Track | null, colour: number, front?: boolean) => {
    const c = L.chars[id]; if (!c || !tr) return;
    const segs: Seg[] = tr.steps.flatMap(s => {
      const at = s.at + lead - 1;
      // the stand and hops up to his next step (a hit on him as he goes)
      // ('hops': the hops alone, his leave already begun, measured after a hit on him)
      if (s.a === 'leave' || s.a === 'hops') {
        const next = Math.min(...tr.steps.filter(z => z.at > s.at).map(z => z.at + lead - 1)), t0 = s.a === 'hops' ? at - LEAVE_END : at;
        // (a hop his next step cuts ends there, where the hop has him)
        return leaving(t0, s.x0, s.y0 ?? 0, s.face, who !== 'psy').filter(z => z.at >= at && z.at < next).map(z => {
          if (z.at + z.n <= next || z.x1 == null) return z;
          const k = (next - z.at) / z.n;
          return { ...z, n: next - z.at, x1: z.x0 + (z.x1 - z.x0) * k, y1: 4 * (z.arc ?? 0) * k * (1 - k), arc: (z.arc ?? 0) * k * k };
        });
      }
      const [g, i] = ANIM[who][s.a];
      const w = landWaitOf(c.C.id, g, i);
      if (w) return landWait(c.C, g, i, w, at, s.n, { at, n: s.n, g, i, hold: true, x0: s.x0, face: s.face, tint: s.tint, tintN: s.tintN, traced: true });
      return [{ at, n: s.n, g, i, from: s.from, hold: !LOOPING.has(s.a), x0: s.x0, x1: s.x1, y0: s.y0, y1: s.y1, arc: s.arc, face: s.face, tint: s.tint, tintN: s.tintN,
        ...(s.e0 != null ? { e0: s.e0 } : {}), ...(s.traced ? { traced: true } : {}), ...(s.pushed ? { pushed: true } : {}), ...(s.follow != null ? { follow: s.follow } : {}), ...(s.walk ? { walk: s.walk } : {}), ...(s.fz ? { fz: s.fz.map(([f, L, k]): [number, number, boolean] => [f + lead - 1, L, k]) } : {}) }];
    }).sort((x, y) => x.at - y.at);
    const team = who === 'ryu' || who === 'cap' ? 0 : 1;
    actors.push({ C: c.C, pix: c.pix, segs, colour, front, team, point: who === 'ryu' || who === 'mag', assist: who === 'psy' || who === 'cap' });
  };
  add('psy', PSYLOCKE, p.psy, 0);
  add('cap', CAPTAIN_COMMANDO, p.cap, 0);
  add('mag', MAGNETO, p.mag, 0);
  add('ryu', RYU, p.ryu, 0, true);
  // a scene with an assist leaving runs on until the assist's hop has taken it off the view
  let total = lead + last;
  for (const a of actors) {
    const hop = a.segs.find(s => s.g === 24 && s.i === 2); if (!hop || hop.at >= lead + last + LEAVE_END) continue;
    const back = (hop.x1 ?? hop.x0) > hop.x0 ? 1 : -1, edge = back > 0 ? VIEW.x1 + 70 : VIEW.x0 - 70;
    total = Math.max(total, hop.at + Math.ceil(Math.abs(edge - hop.x0) / HOP_X) + 1);
  }
  return {
    actors, total, free: lead,
    sparks: p.sparks.map(s => ({ ...s, at: s.at + lead - 1 })),
    labels: p.labels.map(l => ({ ...l, at: l.at + lead - 1 })),
  };
}

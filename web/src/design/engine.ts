/* The wake-up explorer's rules. Ryu has been knocked down; Magneto has an option ready for Ryu's
   first free frame (frame 1). Every pair of options is settled here from the game's own rules
   (the decompilation: guard, throw, get-up and command code) and the frame data (frames.ts), and
   scripted as a short scene for the Duel canvas. Times are game frames counted from Ryu's first
   free frame: 1 is the first frame he can act, 0 the last frame of his get-up. */
import type { Actor, Scene, Seg, Spark } from './Duel';
import { MAGNETO, PSYLOCKE, RYU, type Loaded, type MoveData, type MoveKey } from './frames';

export interface Option { id: string; name: string; short: string; desc: string }
export type Side = 'R' | 'M' | 'N';
export type SpanKind = 'su' | 'ac' | 're' | 'iv' | 'gu' | 'ai' | 'wk';
export interface Span { a: number; b: number; k: SpanKind; t: string }
export interface Row { label: string; spans: Span[] }
type Moves = Record<MoveKey, MoveData>;

export const ATTACKS: Option[] = [
  { id: 'meaty', name: 'Meaty cr.LK', short: 'cr.LK', desc: 'Magneto stands just outside throw reach and times his crouching LK (a low) to be active on Ryu\'s frame 1.' },
  { id: 'shk', name: 'Meaty s.HK (a mid)', short: 's.HK', desc: 'Magneto stands where he does for the cr.LK and times his standing HK to be active on frame 1. It is guarded high or low, and its hit box spans 54 to 134 dots up: it reaches Ryu standing, crouching or jumping.' },
  { id: 'slp', name: 'Meaty s.LP (hits high)', short: 's.LP', desc: 'The same, with his standing LP. It is guarded high or low too, but its hit box sits 88 to 102 dots up, over a crouching Ryu (whose boxes stop at 68): it hits him standing or jumping and passes over a crouch.' },
  { id: 'late', name: 'Mistimed meaty: nothing until frame 5', short: 'Late f5', desc: 'Magneto, at the meaty spacing, gets the timing wrong: he does nothing on frames 1 to 4 and presses his cr.LK on frame 5, so it is active on frame 6. Those 4 frames are Ryu\'s: a jab, a reversal or a jump gets in first, and guarding still has to be low.' },
  { id: 'tjf', name: 'Tri-jump j.LK, in front', short: 'TJ front', desc: 'Super jump, air dash down-forward, j.LK (an overhead) that hits on frame 1 and lands in front of Ryu.' },
  { id: 'tjx', name: 'Tri-jump j.LK, cross-up', short: 'TJ cross', desc: 'The same tri-jump, a little further, so the j.LK hits on frame 1 and Magneto lands more than 14 dots behind Ryu.' },
  { id: 'tje', name: 'Empty tri-jump, late low', short: 'Late low', desc: 'The tri-jump with no attack in the air: Magneto lands on frame 4 and his cr.LK is active on frame 5. It stands for any low that comes a few frames after frame 1 (the Late f5 column is the same from the ground): nothing is out on frame 1, so Ryu isn\'t guarding yet, and a throw or a fast button can get in first.' },
  { id: 'thr4', name: 'Throw on frame 4', short: 'Throw f4', desc: 'Magneto walks up and presses →+HP on frame 4, the first frame Ryu can be thrown.' },
  { id: 'thr1', name: 'Throw on frame 1 (option select)', short: 'Throw f1', desc: 'Magneto presses →+HP on frame 1. No throw comes out: Ryu can\'t be thrown until frame 4, and a throw input that finds nothing to throw is the button\'s normal, so Magneto does his standing HP. If Ryu had been throwable it would have been a throw: one input, two outcomes.' },
  { id: 'shimmy', name: 'Shimmy', short: 'Shimmy', desc: 'Magneto walks in, then steps back out of reach on frame 1 to make Ryu\'s button or reversal miss, and punishes it.' },
  { id: 'bait', name: 'Wait and block', short: 'Bait', desc: 'Magneto stands just outside throw reach and does nothing: he blocks whatever Ryu does and punishes it.' },
  { id: 'psy', name: 'Psylocke α assist alone', short: 'Assist', desc: 'Magneto calls Psylocke\'s Psy-Blade (a mid) so that it is active on frame 1, and stays back himself.' },
  { id: 'dashpsy', name: 'Dash, assist, jump over', short: 'Dash+A', desc: 'Magneto dashes in calling Psylocke, then jumps over Ryu without attacking. On frame 1 he is in the air behind Ryu while the Psy-Blade (a mid) hits from the front: "back" is measured from Magneto, so the guard that blocks the blade is toward the assist.' },
];

export const DEFENCES: Option[] = [
  { id: 'sg', name: 'Hold ← (stand guard)', short: '← guard', desc: 'Hold back, away from Magneto. It is a standing guard once one of Magneto\'s attacks is out, a walk back until then.' },
  { id: 'cg', name: 'Hold ↙ (crouch guard)', short: '↙ guard', desc: 'Hold down-back: a crouching guard once an attack is out, a crouch until then.' },
  { id: 'xg', name: 'Hold → (guard the cross-up)', short: '→ guard', desc: 'Hold toward the side Magneto started on: the guard for a Magneto who lands behind, a walk toward him otherwise.' },
  { id: 'ub', name: 'Hold ↖ (guard or jump back)', short: '↖ OS', desc: 'An option select: with an attack out the guard check comes first and Ryu blocks standing, so he never gets the jump\'s low-proof start and a meaty low hits him; with none he jumps back, and on his 4 pre-jump frames an attack still turns the jump into a guard.' },
  { id: 'nj', name: 'Jump straight up', short: '↑ jump', desc: 'Hold up. The jump starts on frame 1 and takes 4 frames to leave the ground, but from its first frame Ryu has the jump\'s hurt box, which doesn\'t reach the floor: lows pass under him. Highs, mids and throws can still get him on the ground frames.' },
  { id: 'fj', name: 'Jump forward', short: '↗ jump', desc: 'Hold up-forward: the same low-proof jump start as ↑, carrying Ryu toward and over Magneto. Up-back is not the same: with an attack out it is a standing guard first (the ↖ row).' },
  { id: 'tech', name: 'Hold →, mash HP (tech)', short: '→+HP', desc: 'Hold forward and press HP from frame 5. If Magneto has thrown Ryu, a press in the 4 frames after the throw\'s 10-frame freeze breaks it; if not, the press is Ryu\'s own throw when Magneto is in reach, else his stepping punch.' },
  { id: 'pb', name: 'Hold ↙, press LP+HP (push block)', short: '↙ PP', desc: 'An option select: with a blocked hit LP+HP is a push block; with no attack out on frame 1 it is a back dash; while an attack is out a dash is refused, so Ryu just guards.' },
  { id: 'srk', name: 'Shoryuken', short: 'DP', desc: 'Ryu enters →↓↘ + LP while getting up. With True Reversals it comes out on frame 1. In the original game the press during the get-up is refused; the earliest a special can come out is frame 2, pressed on exactly that frame.' },
  { id: 'mash', name: 'Mash cr.LP', short: 'Mash', desc: 'Hold ↓ and press LP on frame 1 and again as each one ends. Normals are never held over from the get-up, but a mash lands on frame 1.' },
  { id: 'roll', name: 'Recovery roll (forward)', short: 'Roll', desc: 'Enter ← ↙ ↓ + a button while knocked down: Ryu rolls forward instead of rising, 42 frames (12 more than the rise), invincible all the way and passing through Magneto.' },
];

/** what happens between them, from Ryu's side */
type Ev =
  | { k: 'hitR'; at: number; how: 'hi' | 'lo' | 'cr' | 'air'; by: 'mag' | 'psy'; pre?: number }
  | { k: 'blk'; at: number; from: number; crouch: boolean; by: 'mag' | 'psy'; more?: number; pb?: boolean }
  | { k: 'thrR'; at: number }
  | { k: 'tech'; at: number }
  | { k: 'thrM'; at: number }
  | { k: 'hitM'; at: number; air?: boolean; by: 'srk' | 'jab' }
  | { k: 'hitPsy'; at: number; then: number }
  | { k: 'trade'; at: number; then: number }
  | { k: 'punish'; at: number; blocked?: number }
  | { k: 'esc' }
  | { k: 'race'; at: number }
  | { k: 'none' };

interface Verdict { side: Side; short: string; title: string; why: string[]; ev: Ev }

export interface Outcome extends Verdict { rows: Row[]; plan: Plan }

/* ---------- the rules, in words: each line cites the code that does it ---------- */
const W = {
  prox: 'Ryu only guards once one of Magneto\'s side\'s attacks is out (proximity guard: pl_guard_req_ck asks em_atck_out_ck, which looks for any attacking frame in the last frame\'s hit list). Holding back with nothing out is a walk.',
  proxOn: 'The attack\'s frames are flagged as an attack from its first start-up frame (cg_atck_flag 0x80), so Ryu is already guarding on the frame it becomes active.',
  low: 'A low (guard type 4) is only blocked crouching with down held (guard_ck).',
  ovh: 'An overhead (guard type 2) is only blocked standing (guard_ck).',
  mid: 'A mid is blocked standing or crouching.',
  noDir: 'guard_ck never asks where the attack comes from, only how Ryu stands: the direction matters only for whether his stick counts as "back".',
  cross: 'Magneto lands more than 14 dots behind Ryu (pl_guard_req_ck\'s DOT_X(14) offset), so back is now the other way: Ryu has to hold toward where Magneto started.',
  thrProt: 'Ryu can\'t be thrown during the get-up (catch_ng_timer each frame) nor on his first 3 free frames (nml_catch_ng_timer counts 3, 2, 1), so frame 4 is the first throwable one.',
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
  pbDash: 'With nothing out on frame 1, LP+HP with back held is a back dash; while an attack is out the dash input is wiped (proximity guard), so Ryu guards instead.',
  pbWho: 'A push block moves the fighter whose attack was blocked (dm_at_w): against an assist it pushes Psylocke, not Magneto.',
  tr: 'True Reversals keeps the button pressed in the last 10 frames of the get-up and feeds it to the command reader on frame 1 (tools/true_reversal.py), so the Shoryuken starts on frame 1.',
  van: 'In the original game the Shoryuken pressed during the get-up is refused (sp_ok_ck refuses specials in N_GET_UP) and the press is gone by frame 1, so Ryu stands up holding ↘: crouching, not guarding.',
  van2: 'Even a press on exactly the right frame is late: on frame 1 the command is read while Ryu is still getting up (pl_wait_com_ck runs before the act, and the second pass that frame sees no new press), so the earliest a special can start is frame 2.',
  van2lose: 'So even a perfect press loses here: the attack is active on frame 1, before the Shoryuken can start.',
  van2win: 'A press on exactly frame 2 would beat this, as the True Reversals Shoryuken does.',
  facing: 'Ryu still faces the way he fell, and the motion was read that way (pl_sw_new is turned by the facing), so the Shoryuken goes up in front of him, away from Magneto.',
  jabNot: 'Normals are not held over from the get-up (the command buffer is for specials), so the jab has to be pressed on frame 1 itself; a mash does that.',
  rollInv: 'The roll lasts 42 frames instead of 30, is invincible on every frame (catch_ng_timer), and carries Ryu forward 15 units a frame without pushing (push_ng_timer), through Magneto: a setup timed and placed for the plain get-up misses.',
  rollSee: 'The roll is entered during the knockdown (sjump_ukemi_ck), so a Magneto who sees it can re-time his setup, and Ryu wakes up next to or behind him: a new mix-up, not an escape.',
  shkMid: 'The s.HK\'s hit box (box 40) spans 54 to 134 dots up and reaches 83 dots in front of Magneto: Ryu standing (his top box is 74 to 94 up), crouching (up to 68) and in a jump (30 to 90) are all in it.',
  slpHigh: 'The s.LP\'s hit box (box 17) sits 88 to 102 dots up. Crouching, Ryu\'s boxes stop at 68 (box sets 4 and 5), so it passes over him; standing, his top box reaches 94, so it hits.',
  slpJump: 'The jump\'s box reaches 90 dots up and the s.LP\'s starts at 88: they overlap on the pre-jump frames, so it hits, and once Ryu rises more of him is in reach. A jump only escapes what stays under 30 dots.',
  asst: 'An assist\'s attack counts for proximity guard like Magneto\'s own (em_atck_out_ck checks every work on his side).',
  crossAsst: 'On frame 1 Magneto is in the air more than 14 dots behind Ryu. pl_guard_req_ck decides which way is back from target_w, the opposing point (Magneto), wherever he is and whoever attacks, so back is now away from Magneto: toward Psylocke and her blade. guard_ck never asks where the attack comes from.',
  asstFree: 'Magneto is free while Psylocke attacks: he can punish whatever Ryu does with it.',
};

const blockAdv = (stun: number, m: MoveData, contact: number) => stun - (m.total - contact);
const fmt = (n: number) => (n > 0 ? '+' : '') + n;
const stunOf = (m: MoveData) => m.rec?.guardStun ?? (m.rec ? ({ 1: 11, 2: 14 } as Record<number, number>)[m.rec.level] ?? 18 : 18);

/** the cell's verdict */
function judge(a: string, d: string, tr: boolean, F: Moves): Verdict {
  const lk = F.magCrLK, hp = F.magSHP, srk = F.ryuSrkL, jab = F.ryuCrLP, step = F.ryuStepHP;
  const lkAt = 1, tjeAt = 4 + lk.startup - 1, hp1At = 1 + hp.startup - 1, lateAt = 5 + lk.startup - 1;
  const srkAt = srk.startup, srkInv = srk.inv ?? 13;
  const W_srk = `The Shoryuken has no hurt box or throw box on frames 1–${srkInv} (its frames' box sets) and is active from frame ${srk.startup}; it lasts ${srk.total} frames.`;
  const lkAdv = blockAdv(stunOf(lk), lk, lk.startup), shk = F.magSHK, slp = F.magSLP;
  const shkAdv = blockAdv(stunOf(shk), shk, shk.startup), slpAdv = blockAdv(stunOf(slp), slp, slp.startup);
  const shkBlk = `Blocked on its first active frame the s.HK leaves Magneto at ${fmt(shkAdv)} (18 frames of blockstun for a heavy against ${shk.total - shk.startup} frames still to run): Ryu has the turn. Magneto would rather time it later or cancel it.`;
  const stepAdv = blockAdv(18, step, step.startup), srkAdv = blockAdv(18, srk, srk.startup);
  const hit = (at: number, how: 'hi' | 'lo' | 'cr' | 'air', by: 'mag' | 'psy' = 'mag', pre?: number): Ev => ({ k: 'hitR', at, how, by, pre });
  const blk = (at: number, crouch: boolean, by: 'mag' | 'psy' = 'mag', o: { from?: number; more?: number; pb?: boolean } = {}): Ev => ({ k: 'blk', at, from: o.from ?? at, crouch, by, more: o.more, pb: o.pb });
  const V = (side: Side, short: string, title: string, why: string[], ev: Ev): Verdict => ({ side, short, title, why, ev });

  // Ryu's options that only hold a direction
  const hold = (stand: boolean, toward: boolean): Verdict => {
    // stand: ← or →; toward: holding toward the side Magneto starts on (→)
    const guardsFront = !toward, guardsBack = toward;
    switch (a) {
      case 'meaty': return guardsFront
        ? (stand ? V('M', 'hit', 'The low hits a standing guard', [W.proxOn, W.low], hit(lkAt, 'lo'))
          : V('N', 'block', `Blocked low: Magneto ${fmt(lkAdv)} and keeps his turn`, [W.proxOn, W.low, `cr.LK blocked on its first active frame leaves Magneto at ${fmt(lkAdv)} (11 frames of blockstun for a light, guard_char_set); a later active frame is better for him.`], blk(lkAt, true)))
        : V('M', 'hit', 'Holding toward Magneto is no guard', [W.prox, 'Holding → walks Ryu into the cr.LK.'], hit(lkAt, stand ? 'lo' : 'cr'));
      case 'shk': return guardsFront ? V('R', 'block', `Blocked ${stand ? 'standing' : 'crouching'}: Magneto ${fmt(shkAdv)}`, [W.proxOn, W.mid, shkBlk], blk(1, !stand))
        : V('M', 'hit', 'Holding toward Magneto is no guard', [W.prox, 'Holding → walks Ryu into the s.HK.'], hit(1, 'hi'));
      case 'slp': return guardsFront
        ? (stand ? V('N', 'block', `Blocked standing: ${fmt(slpAdv)}`, [W.proxOn, W.mid, `A light blocked on its first active frame: 11 frames of blockstun against ${slp.total - slp.startup} still to run.`], blk(1, false))
          : V('N', 'whiffs', 'The s.LP passes over the crouch', [W.proxOn, W.slpHigh, 'Ryu crouch-guards through it; nobody gains.'], { k: 'none' }))
        : V('M', 'hit', 'Holding toward Magneto is no guard', [W.prox], hit(1, 'hi'));
      case 'tjf': return guardsFront && stand ? V('N', 'block', 'Blocked high; Magneto lands with his turn', [W.proxOn, W.ovh, 'Magneto lands right after and goes on.'], blk(1, false))
        : V('M', 'hit', guardsFront ? 'The overhead hits a crouching guard' : 'Holding toward Magneto is no guard', [guardsFront ? W.ovh : W.prox], hit(1, stand ? 'hi' : 'cr'));
      case 'tjx': return guardsBack ? V('N', 'block', 'Blocked the cross-up', [W.cross, W.ovh, W.noDir], blk(1, false))
        : V('M', 'hit', 'The cross-up turns his guard around', [W.cross, stand ? 'Ryu\'s ← now points at Magneto: not a guard.' : '↙ now points at Magneto, and an overhead beats a crouch anyway.'], hit(1, stand ? 'hi' : 'cr'));
      case 'tje': return guardsFront && !stand ? V('N', 'block', 'Blocked the low', ['Nothing is out while Magneto falls, so Ryu just crouches; the cr.LK\'s start-up puts him in guard.', W.low], blk(tjeAt, true, 'mag', { from: tjeAt }))
        : V('M', 'hit', guardsFront ? 'The low after the empty jump' : 'Holding toward Magneto is no guard', [guardsFront ? 'Nothing is out while Magneto falls, so ← is a walk back; the cr.LK after he lands is a low.' : W.prox, W.low], hit(tjeAt, stand ? 'lo' : 'cr'));
      case 'late': return guardsFront && !stand ? V('N', 'block', 'Blocked the late low', ['Nothing is out on frames 1 to 4, so Ryu just crouches; the cr.LK\'s start-up on frame 5 puts him in guard.', W.low], blk(lateAt, true, 'mag', { from: 5 }))
        : V('M', 'hit', guardsFront ? 'The late low still hits a standing guard' : 'Holding toward Magneto is no guard', [guardsFront ? 'Nothing is out on frames 1 to 4, so ← is a walk back; from frame 5 it is a standing guard, and the cr.LK is a low.' : W.prox, W.low], hit(lateAt, stand ? 'lo' : 'cr'));
      case 'thr4': return V('M', 'thrown', 'Thrown on frame 4', [W.thrProt, W.thrGuard], { k: 'thrR', at: 4 });
      case 'thr1': return guardsFront ? V('N', 'block', 'No throw yet, so Magneto does s.HP: blocked', [W.thrProt, W.thrToHP, 'The s.HP\'s start-up is an attack, so Ryu guards and blocks the mid.'], blk(hp1At, !stand, 'mag', { from: 2 }))
        : V('M', 'hit', 'No throw yet, so Magneto does s.HP: it hits', [W.thrProt, W.thrToHP, 'Holding → is no guard.'], hit(hp1At, stand ? 'hi' : 'cr'));
      case 'shimmy': case 'bait': return V('N', '—', 'Nothing happens', ['Ryu does nothing for Magneto to punish, and Magneto nothing to block. Back to neutral, Magneto still close.'], { k: 'none' });
      case 'psy': return guardsFront ? V('N', 'block', 'Blocks the assist', [W.asst, W.mid], blk(1, !stand, 'psy'))
        : V('M', 'hit', 'Holding toward the assist is no guard', [W.asst], hit(1, stand ? 'hi' : 'cr', 'psy'));
      case 'dashpsy': return guardsBack ? V('N', 'block', 'Holding toward the blade guards it', [W.crossAsst, W.asst, W.mid, 'Magneto lands behind Ryu with the turn.'], blk(1, false, 'psy'))
        : V('M', 'hit', 'The cross-up turns his guard around: the blade hits', [W.crossAsst, stand ? 'Ryu\'s ← now points at Magneto: not a guard.' : '↙ now points at Magneto: not a guard.', W.asst], hit(1, stand ? 'hi' : 'cr', 'psy'));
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
          : V('R', 'escapes', 'The low passes under the jump', [W.jumpF1, W.jumpLow, fj ? 'Ryu goes over Magneto and lands behind him while the cr.LK recovers.' : 'Ryu lands next to a Magneto who has recovered: he escaped the low, nothing more.'], { k: 'esc' });
        case 'shk': return ub ? V('R', 'block', `Guards standing: blocks the mid, Magneto ${fmt(shkAdv)}`, [W.guardFirst, W.mid, shkBlk], blk(1, false))
          : V('M', 'hit', 'The mid s.HK reaches the jump', [W.jumpF1, W.shkMid, 'The jump only passes over hit boxes that stay under 30 dots.'], hit(1, 'hi'));
        case 'slp': return ub ? V('N', 'block', 'Guards standing: blocks the s.LP', [W.guardFirst, W.mid], blk(1, false))
          : V('M', 'hit', 'The high s.LP catches the jump', [W.jumpF1, W.slpJump], hit(1, 'hi'));
        case 'tjf': return ub ? V('N', 'block', 'Guards standing: blocks the overhead', [W.guardFirst, W.ovh], blk(1, false)) : V('M', 'hit', 'The overhead hits the jump start', [W.jumpF1, W.jumpHigh, W.jumpGround], hit(1, 'hi'));
        case 'tjx': return V('M', 'hit', ub ? '↖ points at Magneto now: no guard' : 'The overhead hits the jump start', ub ? [W.cross, 'With no guard Ryu starts his jump; the j.LK comes from above and reaches the jump\'s box.'] : [W.jumpF1, W.jumpHigh], hit(1, 'hi'));
        case 'tje': return V('R', 'escapes', 'Ryu is gone before the low', ['Nothing is out on frame 1, so Ryu jumps; he leaves the ground on frame 5 as the cr.LK becomes active.', W.jumpLow, 'So it doesn\'t even depend on the timing: a low on any of the pre-jump frames passes under too.'], { k: 'esc' });
        case 'late': return V('R', 'escapes', ub ? 'Nothing out on frame 1: ↖ jumps away' : 'Ryu is gone before the low', [ub ? 'With nothing out on frame 1, ↖ is a jump, and the cr.LK only starts on frame 5, as Ryu leaves the ground.' : W.jumpF1, W.jumpLow], { k: 'esc' });
        case 'thr4': return V('N', 'race', 'A one-frame race', [W.thrProt, W.jumpGround, 'Frame 4 is both the first throwable frame and the last pre-jump frame, and whether Ryu\'s throw protection has counted down when Magneto\'s throw is checked depends on which fighter moves first in the frame. A frame later Ryu is in the air.'], { k: 'race', at: 4 });
        case 'thr1': return ub ? V('N', 'block', 'The jump turns into a guard', [W.thrProt, W.thrToHP, W.jumpGuard, 'So Ryu blocks the s.HP: this is the game\'s own option select.'], blk(hp1At, false, 'mag', { from: 2 }))
          : V('M', 'hit', 's.HP catches the jump', [W.thrProt, W.thrToHP, `Ryu leaves the ground on frame 5; the s.HP, a mid, is active from frame ${hp1At} and reaches him rising.`], hit(hp1At, 'air'));
        case 'shimmy': return V('N', '—', fj ? 'Ryu jumps in at a Magneto who walked away' : 'Ryu jumps out; neutral', ['Nothing is out, so Ryu jumps. Neither side gets anything.'], { k: 'esc' });
        case 'bait': return V('N', '—', fj ? 'Ryu jumps in on a waiting Magneto' : 'Ryu jumps out; neutral', [fj ? 'Nothing is out, so Ryu jumps at Magneto, who is ready to block or anti-air it.' : 'Nothing is out, so Ryu jumps. Neither side gets anything.'], { k: 'esc' });
        case 'psy': return ub ? V('N', 'block', 'Blocks the assist standing', [W.asst, W.guardFirst, W.mid], blk(1, false, 'psy')) : V('M', 'hit', 'The rising blade hits the jump start', [W.jumpF1, 'The Psy-Blade is a mid that slashes upward: it reaches the jump\'s box.', W.asst], hit(1, 'hi', 'psy'));
        case 'dashpsy': return V('M', 'hit', ub ? '↖ points at Magneto now: no guard' : 'The blade hits the jump start', [...(ub ? [W.crossAsst, 'With no guard Ryu starts his jump.'] : [W.jumpF1]), 'The Psy-Blade is a mid that slashes upward: it reaches the jump\'s box.', W.asst], hit(1, 'hi', 'psy'));
      }
      break;
    }
    case 'tech':
      switch (a) {
        case 'meaty': return V('M', 'hit', 'Holding → is no guard', [W.prox, 'The cr.LK hits before the HP.'], hit(1, 'lo'));
        case 'tjf': case 'shk': case 'slp': return V('M', 'hit', 'Holding → is no guard', [W.prox], hit(1, 'hi'));
        case 'tjx': return V('N', 'block', '→ happens to guard the cross-up', [W.cross, 'An HP pressed in blockstun does nothing.'], blk(1, false));
        case 'tje': return V('R', 'throws', 'Ryu throws Magneto as he lands', ['Magneto lands on frame 4 within reach. Ryu\'s →+HP on frame 5 is a throw: a fighter starting an attack can be thrown.', W.thrFirst, 'It depends on Magneto landing within Ryu\'s throw reach.'], { k: 'thrM', at: 5 });
        case 'late': return V('M', 'hit', 'The stepping punch is too slow', ['Magneto is just outside throw reach, so →+HP on frame 5 is the stepping punch (catch_ck fails, then pl_nml_atck_ck).', `It needs ${step.startup} frames; the cr.LK is active on frame ${lateAt}, and holding → is no guard.`], hit(lateAt, 'lo'));
        case 'thr4': return V('N', 'tech', 'Throw broken: both knocked apart', [W.thrProt, W.tech, 'Mashing HP puts a press in the window; the first press, during the freeze, does nothing.'], { k: 'tech', at: 4 });
        case 'thr1': return V('R', 'throws', 'Ryu\'s throw beats the s.HP', [W.thrProt, W.thrToHP, `Ryu's →+HP on frame 5 throws Magneto, still in reach, before the s.HP is active on frame ${hp1At}.`, W.thrFirst], { k: 'thrM', at: 5 });
        case 'shimmy': return V('M', 'punished', 'The stepping punch misses and is punished', ['Magneto has stepped out of throw reach, so →+HP is Ryu\'s stepping punch (catch_ck fails, then pl_nml_atck_ck).', `It is active from frame ${4 + step.startup} and lasts ${step.total} frames: Magneto punishes it.`], { k: 'punish', at: 4 + step.total - 6 });
        case 'bait': return V('M', 'punished', `Stepping punch blocked: Ryu ${fmt(stepAdv)}`, ['Magneto is out of throw reach, so →+HP is the stepping punch, and its start-up makes him guard.', `Blocked (18 frames of blockstun for a heavy), Ryu is ${fmt(stepAdv)}: Magneto's cr.LK (${lk.startup} frames to be active) punishes.`], { k: 'punish', at: 4 + step.total - 6, blocked: 4 + step.startup });
        case 'psy': return V('M', 'hit', 'Holding → is no guard', [W.asst], hit(1, 'hi', 'psy'));
        case 'dashpsy': return V('N', 'block', '→ happens to guard the cross-up', [W.crossAsst, 'So holding → blocks the blade; an HP pressed in blockstun does nothing.'], blk(1, false, 'psy'));
      }
      break;
    case 'pb':
      switch (a) {
        case 'meaty': return V('R', 'push', 'Blocks, then push-blocks Magneto away', [W.pbDash, W.low, W.pbIn, 'Magneto\'s pressure is over: he is out of range.'], blk(1, true, 'mag', { pb: true }));
        case 'shk': return V('R', 'push', 'Blocks, then push-blocks Magneto away', [W.pbDash, W.mid, W.pbIn, 'Magneto\'s pressure is over: he is out of range.'], blk(1, true, 'mag', { pb: true }));
        case 'slp': return V('N', 'whiffs', 'Crouch-guards under the s.LP', [W.pbDash, W.slpHigh, 'Nothing was blocked, so there is nothing to push, and while the s.LP is out the back dash is refused.'], { k: 'none' });
        case 'tjf': return V('M', 'hit', 'The overhead hits the crouch', [W.ovh], hit(1, 'cr'));
        case 'tjx': return V('M', 'hit', 'The cross-up: ↙ points at Magneto', [W.cross, W.ovh], hit(1, 'cr'));
        case 'tje': return V('R', 'escapes', 'Back-dashes away from the low', [W.pbDash, 'Ryu is moving back from frame 1 and the short cr.LK most likely misses. The back dash has hurt boxes all through, so this is distance, not invincibility.'], { k: 'esc' });
        case 'late': return V('R', 'escapes', 'Back-dashes away from the late low', [W.pbDash, `Nothing is out on frame 1, so LP+HP is a back dash; by frame ${lateAt} the short cr.LK can't reach. Distance, not invincibility.`], { k: 'esc' });
        case 'thr4': return V('N', 'escapes?', 'Back dash: probably out of reach', [W.pbDash, W.thrProt, 'The back dash can be thrown (it has a throw box) but moves Ryu away from frame 1; if he is out of reach on frame 4 the throw comes out as s.HP. The walking and dash speeds are set in code not read for this page.'], { k: 'esc' });
        case 'thr1': return V('N', 'escapes?', 'Back dash, maybe out of the s.HP', [W.thrProt, W.thrToHP, 'The s.HP starts on frame 1 itself, so on frame 1 nothing is out yet and LP+HP is a back dash. Whether the s.HP\'s reach catches it isn\'t worked out here.'], { k: 'esc' });
        case 'shimmy': case 'bait': return V('N', '—', 'Back dash; neutral', [W.pbDash], { k: 'esc' });
        case 'psy': return V('N', 'push', 'Blocks; push block moves Psylocke', [W.pbDash, W.pbIn, W.pbWho], blk(1, true, 'psy', { pb: true }));
        case 'dashpsy': return V('M', 'hit', 'The cross-up: ↙ points at Magneto', [W.crossAsst, '↙ is not a guard now, and the blade is active on frame 1, before anything LP+HP starts.'], hit(1, 'cr', 'psy'));
      }
      break;
    case 'srk':
      if (!tr) switch (a) {
        case 'shimmy': case 'bait': return V('N', '—', 'Nothing happens', [W.van, 'Nothing came out, so there is nothing for Magneto to punish.'], { k: 'none' });
        case 'slp': return V('N', 'whiffs', 'No reversal, but the s.LP passes over', [W.van, W.slpHigh], { k: 'none' });
        case 'thr4': return V('M', 'thrown', 'No reversal: thrown on frame 4', [W.van, W.thrProt, W.van2, W.van2win], { k: 'thrR', at: 4 });
        case 'thr1': return V('M', 'hit', 'No reversal: the s.HP hits', [W.van, W.thrToHP, W.van2, W.van2win], hit(hp1At, 'cr'));
        case 'tje': return V('M', 'hit', 'No reversal: the low hits', [W.van, W.van2, W.van2win], hit(tjeAt, 'cr'));
        case 'late': return V('M', 'hit', 'No reversal: the late low hits', [W.van, W.van2, W.van2win], hit(lateAt, 'cr'));
        case 'psy': return V('M', 'hit', 'No reversal: the blade hits', [W.van, W.van2, W.van2lose], hit(1, 'cr', 'psy'));
        case 'dashpsy': return V('M', 'hit', 'No reversal: the blade hits', [W.van, W.van2, W.van2lose], hit(1, 'cr', 'psy'));
        default: return V('M', 'hit', 'No reversal: the meaty hits', [W.van, W.van2, W.van2lose], hit(1, 'cr'));
      }
      switch (a) {
        case 'meaty': case 'shk': case 'slp': return V('R', 'DP', 'The Shoryuken goes through and hits', [W.tr, W_srk], { k: 'hitM', at: srkAt, by: 'srk' });
        case 'tjf': return V('R', 'DP', 'The Shoryuken beats the jump-in', [W.tr, W_srk], { k: 'hitM', at: srkAt, by: 'srk', air: true });
        case 'tjx': return V('M', 'punished', 'The Shoryuken goes the wrong way', [W.tr, W.facing, `The j.LK passes through its first frames; Magneto lands behind Ryu and punishes the ${srk.total}-frame move.`, 'Likely rather than certain: it depends on the Shoryuken\'s reach behind Ryu.'], { k: 'punish', at: srk.total - 4 });
        case 'tje': return V('R', 'DP', 'The Shoryuken hits Magneto coming down', [W.tr, W_srk, 'Magneto is in the air in front of Ryu from frame 1 to 4.'], { k: 'hitM', at: srkAt, by: 'srk', air: true });
        case 'late': return V('R', 'DP', 'The Shoryuken hits before Magneto moves', [W.tr, W_srk, `Magneto does nothing until frame 5; the Shoryuken is active on frame ${srkAt}.`], { k: 'hitM', at: srkAt, by: 'srk' });
        case 'thr4': return V('R', 'DP', 'The Shoryuken can\'t be thrown', [W.tr, W_srk, 'With no throw box the throw fails and the Shoryuken is already active.'], { k: 'hitM', at: srkAt, by: 'srk' });
        case 'thr1': return V('R', 'DP', 'The Shoryuken beats the s.HP', [W.tr, W.thrToHP, W_srk], { k: 'hitM', at: srkAt, by: 'srk' });
        case 'shimmy': return V('M', 'punished', 'The Shoryuken misses and is punished', [W.tr, 'Magneto has stepped out of its reach.', `It lasts ${srk.total} frames; Magneto punishes the landing.`], { k: 'punish', at: srk.total - 4 });
        case 'bait': return V('M', 'punished', `Blocked: Ryu ${fmt(srkAdv)}`, [W.tr, 'Its start-up is an attack, so Magneto guards.', `Blocked on its first active frame Ryu is ${fmt(srkAdv)} (18 frames of blockstun); Magneto punishes.`], { k: 'punish', at: srk.total - 4, blocked: srkAt });
        case 'psy': return V('N', 'trade', 'Hits Psylocke; Magneto punishes', [W.tr, W_srk, 'It goes through the blade and hits Psylocke.', W.asstFree], { k: 'hitPsy', at: srkAt, then: srk.total - 4 });
        case 'dashpsy': return V('N', 'trade', 'Hits Psylocke; Magneto punishes from behind', [W.tr, W_srk, 'It goes up in front of Ryu, the way he fell: through the blade and into Psylocke. Magneto, behind him, is out of it.', W.asstFree], { k: 'hitPsy', at: srkAt, then: srk.total - 4 });
      }
      break;
    case 'mash':
      switch (a) {
        case 'meaty': return V('M', 'hit', 'The meaty is active first', [W.jabNot, `The jab needs ${jab.startup} frames; the cr.LK is active on frame 1.`], hit(1, 'cr'));
        case 'shk': return V('M', 'hit', 'The meaty is active first', [W.jabNot, `The jab needs ${jab.startup} frames; the s.HK is active on frame 1, and low enough to hit a crouch.`], hit(1, 'cr'));
        case 'slp': return V('R', 'jab', 'Under the s.LP, the jab hits', [W.slpHigh, `So the crouching jab, active from frame ${jab.startup}, hits Magneto during his s.LP.`], { k: 'hitM', at: jab.startup, by: 'jab' });
        case 'tjf': case 'tjx': return V('M', 'hit', 'The jump-in is active first', [W.jabNot, `The jab needs ${jab.startup} frames.`, W.ovh], hit(1, 'cr'));
        case 'tje': return V('R', 'jab', 'The jab hits Magneto as he lands', [W.jabNot, `The jab is active from frame ${jab.startup}; Magneto lands on frame 4 and his cr.LK is active on ${tjeAt}.`, 'It depends on Magneto landing within the jab\'s reach.'], { k: 'hitM', at: jab.startup, by: 'jab' });
        case 'late': return V('R', 'jab', 'The jab hits first', [W.jabNot, `The jab is active on frame ${jab.startup}; Magneto only presses on frame 5.`], { k: 'hitM', at: jab.startup, by: 'jab' });
        case 'thr4': return V('M', 'thrown', 'Thrown as the jab comes out', [W.thrProt, W.thrFirst], { k: 'thrR', at: 4 });
        case 'thr1': return V('R', 'jab', 'The jab beats the s.HP', [W.thrToHP, `The jab is active on frame ${jab.startup}, the s.HP on ${hp1At}.`], { k: 'hitM', at: jab.startup, by: 'jab' });
        case 'shimmy': return V('M', 'punished', 'The jabs miss; Magneto punishes', ['Magneto stepped back out of reach as the jab came out.', `Each jab lasts ${jab.total} frames: Magneto dashes in as one is active, out of its reach, and launches Ryu in its recovery.`], { k: 'punish', at: 1 + 2 * jab.total + jab.startup + jab.active + 5 });
        case 'bait': return V('N', '—', 'The jabs miss or are blocked', ['The jab is short and Magneto is just outside throw reach; blocked, a jab leaves Ryu about even.'], { k: 'none' });
        case 'psy': case 'dashpsy': return V('M', 'hit', 'The blade is active first', [W.jabNot, W.asst], hit(1, 'cr', 'psy'));
      }
      break;
    case 'roll':
      return a === 'shimmy' || a === 'bait' ? V('N', '—', 'Nothing happens', [W.rollInv], { k: 'none' })
        : V('N', 'misses', 'The setup misses the roll', [W.rollInv, W.rollSee], { k: 'esc' });
  }
  return V('N', '?', 'Not worked out', [], { k: 'none' });
}

/* ---------- the scene ---------- */

type Who = 'ryu' | 'mag' | 'psy';
/** the animations used: group and index (the move viewer's names, docs/anim_groups.js). 13/27 is
 *  not used: its data is the air recovery's */
export const ANIM: Record<Who, Record<string, [number, number]>> = {
  ryu: { floor: [13, 26], lying: [13, 31], getup: [17, 0], rollF: [17, 2], stand: [0, 0], walkF: [0, 2], walkB: [0, 3], crouch: [3, 1], guard: [5, 0], guardHit: [5, 3], cguard: [5, 4], cguardHit: [5, 7], jumpN: [1, 0], jumpF: [1, 1], jumpB: [1, 2], hitHi: [13, 0], hitLo: [13, 3], hitCr: [13, 6], knock: [13, 17], fallK: [13, 22], airRec: [13, 30], held: [16, 0], tech: [13, 33], srk: [21, 2], jab: [9, 0], stepHP: [20, 0], throw: [15, 1], backdash: [2, 1] },
  mag: { stand: [0, 0], walkF: [0, 2], walkB: [0, 3], crLK: [10, 0], jLK: [12, 0], sHP: [7, 2], sLP: [7, 0], sHK: [8, 2], jumpF: [1, 1], launch: [20, 7], throw: [15, 0], dash: [2, 0], sjump: [1, 7], airdash: [26, 2], fall: [1, 9], guard: [5, 0], guardHit: [5, 3], hitHi: [13, 0], hitLo: [13, 3], knock: [13, 17], fallK: [13, 22], floor: [13, 26], lying: [13, 31], held: [16, 0], tech: [13, 33] },
  psy: { jumpIn: [1, 1], blade: [21, 12], fall: [1, 9], land: [21, 14], leave: [24, 4], knock: [13, 17], fallK: [13, 22], floor: [13, 26], lying: [13, 31] },
};
/** the animations that repeat while they last (standing, walking, guarding, held, flying poses);
 *  every other one plays once and holds its last frame */
export const LOOPING = new Set(['stand', 'walkF', 'walkB', 'crouch', 'guard', 'cguard', 'guardHit', 'cguardHit', 'held', 'knock', 'fall', 'lying', 'sjump', 'airdash', 'jumpIn', 'leave']);

interface Step { at: number; n: number; a: string; x0: number; x1?: number; y0?: number; y1?: number; arc?: number; face: 1 | -1; tint?: Seg['tint']; tintN?: number; from?: number }
type Pos = { x: number; y: number };

class Track {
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

export interface Plan { ryu: Track; mag: Track; psy: Track | null; sparks: Spark[]; labels: { at: number; n: number; text: string }[] }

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
    case 'tje': tri(18, false, false); out = 5; break;
    case 'thr4': {
      M.put(-40, 30, 'stand', 60).put(-10, 14, 'walkF', 60, { x1: 8 }).span(-10, 4, 'wk', 'walks in');
      if (ev.k === 'thrR' || ev.k === 'tech') M.put(4, 72, 'throw', 8).span(4, 5, 'ac', 'throw: catch_ck succeeds');
      else { M.move(4, F.magSHP, 'sHP', 8, 'the throw fails: s.HP').put(4 + F.magSHP.total, 30, 'stand', 8); out = 5; }
      break;
    }
    case 'thr1': M.put(-40, 41, 'stand', 8).span(1, 2, 'ac', 'no throw yet: →+HP comes out as s.HP').move(1, F.magSHP, 'sHP', 8, 's.HP').put(1 + F.magSHP.total, 30, 'stand', 8); out = 2; break;
    case 'shimmy':
      // close in to throw range, then walk back out (Magneto walks back 2.5 dots a frame) so that by
      // Ryu's frame 1 he is clear of the reach of anything Ryu can do on waking
      M.put(-40, 14, 'stand', 90).put(-26, 18, 'walkF', 90, { x1: 30 }).span(-26, -8, 'wk', 'walks in')
        .put(-8, 26, 'walkB', 30, { x1: 138 }).span(-8, 18, 'wk', 'walks back out of reach').put(18, 70, 'stand', 138);
      break;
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
  if (did === 'roll') { R.put(-29, 42, 'rollF', RX, { x1: RX + 190, tint: 'inv' }).span(-29, 13, 'iv', 'forward roll: invincible, passes through').span(-29, 13, 'wk', 'rolling (42 frames)'); x = RX + 190; }
  else R.put(-29, 30, 'getup', RX, { tint: 'inv' }).span(-29, 1, 'wk', 'getting up: can\'t be hit or thrown');
  labels.push({ at: -29, n: 29, text: did === 'roll' ? 'Ryu rolls forward: invincible, through Magneto.' : 'Ryu gets up: he can\'t be hit or thrown.' });
  labels.push({ at: 1, n: 12, text: aid === 'dashpsy' ? 'Frame 1: Magneto is behind Ryu now, in the air, so "back" is toward the blade.' : aid === 'thr1' ? 'Frame 1: Ryu can\'t be thrown until frame 4, so Magneto\'s →+HP is no throw: it comes out as his standing HP.' : 'Frame 1: Ryu\'s first free frame.' });
  // after a forward roll Ryu is behind Magneto, and Magneto turns to him (pl_turn_ck) before what he does next
  if (did === 'roll') M.steps.forEach(s => { if (s.at >= 1 && s.x0 < x) s.face = 1; });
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
    case 'pb': out === 1 ? guardFrom(1, true) : R.put(1, 12, 'backdash', x, { x1: x - 60 }).span(1, 13, 'wk', 'back dash').put(13, 60, 'crouch', x - 60); break;
    case 'srk': tr ? R.move(1, F.ryuSrkL, 'srk', x, 'Shoryuken (LP)', { x1: x + 24, tint: 'inv', tintN: F.ryuSrkL.inv ?? 13 }).put(1 + F.ryuSrkL.total, 40, 'stand', x + 24)
      : R.put(1, 70, 'crouch', x).span(1, 70, 'wk', 'holding ↘: crouching, not guarding'); break;
    case 'mash': { let t = 1; for (; t + F.ryuCrLP.total < 70; t += F.ryuCrLP.total) R.move(t, F.ryuCrLP, 'jab', x, 'cr.LP'); R.put(t, 40, 'crouch', x); break; }
    case 'roll': R.put(13, 60, 'stand', x, { face: -1 }); break;
  }
  const mid = (t: number, by: Track = M) => (R.pos(t).x + by.pos(t).x) / 2;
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
      labels.push({ at: ev.at, n: 30, text: v.title });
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
      } else labels.push({ at: ev.at, n: 30, text: v.title });
      break;
    }
    case 'thrR': case 'tech': {
      const p = R.cut(ev.at), mx = M.pos(ev.at).x;
      R.put(ev.at, 10, 'held', p.x, { tint: 'hit' }).span(ev.at, ev.at + 10, 'wk', 'grabbed: the thrower freezes 10 frames');
      if (ev.k === 'thrR') {
        // →+HP throws the victim the way Magneto holds: on, past where Ryu stood, knocked down
        R.put(ev.at + 10, 14, 'held', p.x, { x1: p.x - 10, y1: 20 }).knock(ev.at + 24, { x: p.x - 10, y: 20 }, -1, 1, { h: 40, d: 80 }).span(ev.at + 10, 70, 'wk', 'thrown: knocked down');
        labels.push({ at: ev.at, n: 40, text: v.title });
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
      labels.push({ at: ev.at, n: 40, text: v.title });
      break;
    }
    case 'hitM': case 'trade': {
      const q = M.cut(ev.at), by = ev.k === 'hitM' ? ev.by : 'srk';
      if (by === 'jab') { const e = ev.at - F.ryuCrLP.startup + 1 + F.ryuCrLP.total; R.cut(e); R.put(e, 60, 'crouch', R.pos(e).x); }   // one jab hit: Ryu stops mashing
      if (by === 'jab' && q.y < 8) M.react(ev.at, 'hitHi', q, 1, -1, 11);        // cr.LP: reaction 0, 11 frames
      else M.knock(ev.at, q, 1, -1, { h: by === 'srk' ? 70 : 25, d: 60 });        // the Shoryuken: reaction 1
      M.span(ev.at, 70, 'wk', 'hit');
      sparks.push({ at: ev.at, n: 12, x: mid(ev.at), y: Math.max(40, q.y + 40), kind: 'hit' });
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
      } else labels.push({ at: 6, n: Math.max(10, ev.at - 14), text: v.title });
      punish(ev.at);
      break;
    }
    case 'race': labels.push({ at: 4, n: 30, text: 'Frame 4: the throw and the jump\'s take-off meet.' }); break;
    case 'esc': case 'none': labels.push({ at: 6, n: 30, text: v.title }); break;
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
  return { ryu: R, mag: M, psy: P, sparks, labels };
}

/** a cell's outcome: the verdict, its timeline rows, and its scene plan */
export function resolve(a: Option, d: Option, o: { tr: boolean; F: Moves }): Outcome {
  const v = judge(a.id, d.id, o.tr, o.F);
  const p = plan(a.id, d.id, v, o.F, o.tr);
  const clip = (s: Span[]) => s.map(x => ({ ...x, a: Math.max(-10, x.a), b: Math.min(60, x.b) })).filter(x => x.b > x.a);
  const rows: Row[] = [{ label: 'Ryu', spans: clip(p.ryu.spans) }, { label: 'Magneto', spans: clip(p.mag.spans) }];
  if (p.psy) rows.push({ label: 'Psylocke', spans: clip(p.psy.spans) });
  return { ...v, rows, plan: p };
}

const LEAD = 42;
/** the outcome as a scene for the Duel canvas; `free` is the scene frame of Ryu's frame 1 */
export function sceneOf(_a: Option, _d: Option, out: Outcome, L: Loaded): Scene & { free: number } {
  const p = out.plan, actors: Actor[] = [];
  const add = (who: Who, id: number, tr: Track | null, colour: number, front?: boolean) => {
    const c = L.chars[id]; if (!c || !tr) return;
    const segs: Seg[] = tr.steps.map(s => {
      const [g, i] = ANIM[who][s.a];
      return { at: s.at + LEAD - 1, n: s.n, g, i, from: s.from, hold: !LOOPING.has(s.a), x0: s.x0, x1: s.x1, y0: s.y0, y1: s.y1, arc: s.arc, face: s.face, tint: s.tint, tintN: s.tintN };
    }).sort((x, y) => x.at - y.at);
    actors.push({ C: c.C, pix: c.pix, segs, colour, front });
  };
  add('psy', PSYLOCKE, p.psy, 0);
  add('mag', MAGNETO, p.mag, 0);
  add('ryu', RYU, p.ryu, 0, true);
  const total = LEAD + 70;
  return {
    actors, total, free: LEAD,
    sparks: p.sparks.map(s => ({ ...s, at: s.at + LEAD - 1 })),
    labels: p.labels.map(l => ({ ...l, at: l.at + LEAD - 1 })),
  };
}

/* Sentinel's wake-up options against Magneto, worked out like engine.ts's Magneto against Ryu:
   Sentinel has knocked Magneto down and has an option ready for Magneto's first free frame
   (frame 1). The numbers are the disc's (web/src/design/profiles.json, made by
   tests/autotest/wakeup_all.ts; tests/autotest/sentinel_matrix.ts checks they still agree) and
   the code's (the decompilation: s_pl34.c for Sentinel's flight, pl_fly.c, pl_dmg.c for his
   armour). Every verdict says how it is known; the Flycast tests (tests/autotest/test_sentinel.py)
   settle the guesses. */
import type { AttackerSet, XBasis, XCell, XEv, XKnockdown, XLack, XOption } from './attackers';
import type { Side } from './engine';

/** a normal's frames and boxes, from profiles.json (dots; lo/hi above the floor, f/b in front) */
interface Mv { name: string; st: number; act: number; tot: number; dmg: number; guard: 'low' | 'mid' | 'overhead'; level: number; jug: number; hit: { f: number; lo: number; hi: number }[] }
const mv = (name: string, st: number, act: number, tot: number, dmg: number, guard: Mv['guard'], level: number, jug: number, hit: Mv['hit']): Mv => ({ name, st, act, tot, dmg, guard, level, jug, hit });

/** Sentinel's normals (profiles.json, sentinel) */
export const S = {
  crLK: mv('cr.LK', 9, 3, 31, 6, 'low', 1, 20, [{ f: 94, lo: 12, hi: 52 }]),
  sLP: mv('s.LP', 9, 4, 24, 6, 'mid', 1, 20, [{ f: 121, lo: 61, hi: 91 }]),
  sHK: mv('s.HK', 13, 6, 56, 18, 'mid', 3, 60, [{ f: 141, lo: 29, hi: 174 }]),
  crLP: mv('cr.LP', 8, 2, 25, 6, 'mid', 1, 20, [{ f: 125, lo: 30, hi: 54 }]),
  jLK: mv('j.LK', 6, 5, 31, 5, 'overhead', 1, 20, [{ f: 181, lo: 1, hi: 47 }, { f: 134, lo: 35, hi: 73 }]),
  jHK: mv('j.HK', 11, 5, 38, 15, 'overhead', 3, 60, [{ f: 157, lo: -40, hi: 8 }, { f: 105, lo: 4, hi: 58 }]),
  sweep: mv('cr.HK', 12, 19, 66, 6, 'low', 3, 50, [{ f: 185, lo: 12, hi: 52 }]),
};
/** Magneto's normals and boxes (profiles.json, magneto) */
export const M = {
  crLK: mv('cr.LK', 2, 4, 14, 4, 'low', 1, 20, [{ f: 62, lo: 0, hi: 16 }]),
  sLP: mv('s.LP', 3, 3, 14, 4, 'mid', 1, 20, [{ f: 102, lo: 88, hi: 102 }]),
  sHK: mv('s.HK', 7, 20, 42, 9, 'mid', 3, 50, [{ f: 83, lo: 54, hi: 134 }]),
  sHP: mv('s.HP', 6, 7, 36, 13, 'mid', 3, 50, [{ f: 140, lo: 86, hi: 122 }]),
  crHP: mv('cr.HP', 7, 8, 39, 13, 'mid', 3, 50, [{ f: 64, lo: 34, hi: 94 }]),
  jHK: mv('j.HK', 7, 6, 27, 13, 'overhead', 2, 60, [{ f: 83, lo: 29, hi: 79 }]),
};
/** Magneto's hurt boxes: standing (its lowest), crouching (its top) and the jump's (dots) */
const MAG_BOX = { stand: { f: 36, lo: -18, hi: 130 }, crouch: { f: 43, lo: -5, hi: 68 }, jump: { f: 38, lo: 43, hi: 111 } };
/** guard stun and hit stun by the hit's level (blockstun 11/14/18: frames.ts readRec; hitstun 11/18/24) */
export const BS: Record<number, number> = { 1: 11, 2: 14, 3: 18 };
export const HS: Record<number, number> = { 1: 11, 2: 18, 3: 24 };
/** the attacker's advantage after a hit or block on the move's first active frame */
export const advOf = (m: Mv, stun: Record<number, number>) => stun[m.level] - (m.tot - m.st);

/** after his sweep Sentinel is free on Magneto's frame -20 (measured on Magneto: Sentinel's act
 *  leaves the sweep 20 frames before Magneto's get-up ends; the same as on Ryu, wakeup_free.json) */
export const FREE = -20;
/** the sweep's three hits push Magneto far back: from 120 units apart they end 290 units (174
 *  dots) apart, and Magneto gets up there (measured). Every setup starts from that distance */
export const KD_GAP = 290;
export const GAP = Math.round(KD_GAP * 3 / 5);
/** armour: always on for Sentinel (s_pl34.c pl34_main sets armor_timer each frame); a hit taken
 *  adds its jug, and at 60 it breaks (armor_ck, pl_dmg.c; armor_tbl) */
export const ARM_MAX = 60;
/** a hit taken on the armour freezes him 6 frames longer than the hitter (armor_hit_wait) */
export const ARM_WAIT = 6;
/** Sentinel's flight (measured): ↓↙← + LK+HK, both kicks (com_fly has COM_ALL_SW: one kick
 *  does nothing); the take-off shows on the frame the kicks are pressed, lasts 16 frames and rises
 *  to 59 units (35 dots); a button pressed from its 9th frame ends it and starts nothing, a second
 *  press is the air normal */
export const TAKEOFF = 16, TAKEOFF_CUT = 9;
/** where each setup's first input goes and when it lands (measured on Magneto) */
export const AT = {
  sweep: 3,        // down on -20 (his first free frame), HK on -19 (a press on -20 is lost): its far end reaches on frame 3
  slp: 1,          // walked forward from -20 to -9 (to 250 units), s.LP pressed on -8
  shk: 1,          // s.HK pressed on -13 from where he stands: it reaches 296 units
  flk: 1,          // flight on -20, LK on -12 ends the take-off, LK on -4
  fhk: 1,          // flight on -20, HK on -12, HK on -9
  psy: 8,          // Psylocke called on -20, Sentinel walking back: the blade hits on 8
  late: 13,        // the walk, then s.LP pressed on 5
  unfly: 20,       // flight on -20, forward from -11, unfly (kicks on 1), lands on 11, cr.LK pressed on 12
};
export const UNFLY_AT = AT.unfly, LATE_AT = AT.late, PSY_AT = AT.psy;

const W = {
  prox: 'Magneto only guards once one of Sentinel\'s side\'s attacks is out (proximity guard, pl_guard_req_ck): holding back with nothing out is a walk.',
  low: 'A low is only blocked crouching with down held (guard_ck).',
  ovh: 'An overhead is only blocked standing (guard_ck).',
  mid: 'A mid is blocked standing or crouching.',
  jumpBox: `From the jump's first frame Magneto has the jump's hurt box, ${MAG_BOX.jump.lo} to ${MAG_BOX.jump.hi} dots up. Sentinel's cr.LK reaches ${S.crLK.hit[0].hi} dots up, so unlike Ryu's jump (which starts at 30 against Magneto's 16-dot cr.LK) Magneto's doesn't clear the low: ${MAG_BOX.jump.lo}–${S.crLK.hit[0].hi} overlap.`,
  preJump: 'A jump spends its first 4 frames on the ground (the pre-jump), throwable and in reach of anything that reaches the jump\'s box.',
  armour: `Sentinel's armour is always on (s_pl34.c pl34_main): a hit on him on the ground, not in hitstun, adds its jug (lights 20, heavies 50) and is taken while the count stays under ${ARM_MAX}. A taken hit does its damage with no hitstun; he freezes ${ARM_WAIT} frames longer than the hitter and carries on (pl_dmg.c armor_ck, armor_hit_wait).`,
  armourAir: 'In the air the armour does nothing (armor_ck wants him on the ground).',
  twoHit: `So one hit never punishes him on the ground: it takes a light (20) and a heavy (50), or three lights. Magneto's cr.LK (taken, ${ARM_WAIT} frames longer frozen) chained into his cr.HP (count 70) is the punish.`,
  fly: `Flight is ↓↙← + LK+HK for Sentinel, both kicks (s_pl34.c com_fly; one kick does nothing, measured) and lasts 900 frames. The take-off is ${TAKEOFF} frames, rising to 35 dots; a button from its ${TAKEOFF_CUT}th frame ends it (flight_move) and starts nothing: the next press is the air normal. He steers at 800 (everyone else 600, pl_fly.c).`,
  far: `His sweep leaves Magneto ${GAP} dots away (${KD_GAP} units, measured): out of every throw and of Magneto's cr.LK (109 dots into Sentinel's standing box), but inside Magneto's s.HP (197) and, a step in, his s.LP (159).`,
  getUp: 'Specials pressed during the get-up are refused (sp_ok_ck); without True Reversals the earliest is frame 2, pressed exactly then.',
  tr: 'True Reversals keeps the press made in the get-up\'s last 10 frames and starts the move on frame 1.',
  noInv: 'Magneto has no special or hyper whose first frames are free of hurt boxes (the disc\'s animations): nothing he starts on frame 1 goes through an attack active on frame 1.',
  thrProt: 'Magneto can\'t be thrown during the get-up nor on his first 3 free frames: frame 4 is the first (nml_catch_ng_timer).',
  pb: 'In guard, LP+HP within 20 frames of a blocked hit is a push block: Sentinel is pushed about 212 dots away, out of anything Magneto could punish with.',
  pbCrouch: 'With nothing out, ↙ is a crouch and LP+HP there is Magneto\'s cr.HP (normals come before the dash in a crouch): the first press that counts is on frame 3, active on 9.',
  techOut: `At ${GAP} dots Sentinel is out of Magneto's throw reach (83), so →+HP is his stepping s.HP (reaches ${M.sHP.hit[0].f} in front), active 6 frames after the press.`,
  mashLost: 'A normal pressed on frame 1 is lost (Magneto is still finishing the get-up when it is read); the mash\'s first cr.LK starts on frame 2, active on 3.',
};

const ATTACKS: XOption[] = [
  { id: 'sweep', name: 'Meaty sweep (low)', short: 'Sweep', desc: `Sentinel's cr.HK again, pressed as he recovers (down on ${FREE}, HK on the next frame) from where he stands: its far end reaches Magneto ${GAP} dots away on frame ${AT.sweep}. His cr.LK only reaches 131 dots: the sweep is his low from here.` },
  { id: 'slp', name: 'Walk, meaty s.LP (mid)', short: 's.LP', desc: `He walks forward 11 frames (to 150 dots) and presses s.LP (start-up ${S.sLP.st}) on -8, active on frame 1. A mid whose arm sits ${S.sLP.hit[0].lo}–${S.sLP.hit[0].hi} dots up.` },
  { id: 'shk', name: 'Meaty s.HK (launcher)', short: 's.HK', desc: `His s.HK (start-up ${S.sHK.st}, ${S.sHK.dmg} damage) from where he stands, pressed on -13: it reaches ${GAP} dots and is active on frame 1. On hit it launches.` },
  { id: 'flk', name: 'Fly j.LK (fast overhead)', short: 'Fly LK', desc: `The fast fly: ↓↙← + LK+HK on ${FREE}, LK on -12 to end the take-off (35 dots up), and LK again on -4: the j.LK reaches him on frame 1. An overhead.` },
  { id: 'fhk', name: 'Fly j.HK (fast heavy overhead)', short: 'Fly HK', desc: `The same flight with j.HK (start-up ${S.jHK.st}, ${S.jHK.dmg} damage): HK on -12, HK on -9, active on frame 1.` },
  { id: 'unfly', name: 'Fly in, unfly, low', short: 'Unfly low', desc: `The flight, forward through the air (fast: about 11 units a frame), the flight command again to drop, and a cr.LK as he lands. It can't be on frame 1: about frame ${AT.unfly}.` },
  { id: 'bait', name: 'Shimmy (hold and block)', short: 'Shimmy', desc: `Sentinel crouch-guards where he stands, ${GAP} dots out, and punishes what Magneto does.` },
  { id: 'psy', name: 'Psylocke α assist', short: 'Assist', desc: `Sentinel calls Psylocke's Psy-Blade (a mid) on his first free frame and walks back: the blade hits on frame ${AT.psy}.` },
  { id: 'late', bad: true, name: 'Mistimed meaty: s.LP on frame 5', short: 'Late f5', desc: `The walk, then the s.LP pressed on frame 5, active on ${AT.late}: Magneto has 12 frames before it.` },
];

const DEFENCES: XOption[] = [
  { id: 'sg', name: 'Hold ← (stand guard)', short: '← guard', desc: 'Hold back: a standing guard once an attack is out, a walk back until then.' },
  { id: 'cg', name: 'Hold ↙ (crouch guard)', short: '↙ guard', desc: 'Hold down-back: a crouching guard once an attack is out, a crouch until then.' },
  { id: 'xg', name: 'Hold → (toward Sentinel)', short: '→ guard', desc: 'Hold toward Sentinel: the guard against a cross-up, a walk toward him otherwise. Sentinel has no cross-up here, so this is a walk in.' },
  { id: 'ub', name: 'Hold ↖ (guard or jump back)', short: '↖ OS', desc: 'With an attack out Magneto stand-guards (the guard check comes first); with none he jumps back.' },
  { id: 'nj', name: 'Jump straight up', short: '↑ jump', desc: 'Up held: the jump starts on frame 1, 4 frames on the ground, with the jump\'s hurt box from the first.' },
  { id: 'fj', name: 'Jump forward', short: '↗ jump', desc: 'The same jump, toward and over Sentinel.' },
  { id: 'fly', tr: true, name: 'Flight (↓↙← + LK+HK)', short: 'Flight', desc: 'Magneto\'s own flight as a wake-up escape. Without True Reversals the press during the get-up is refused and he stands holding ←, which is the stand guard; with it the flight starts on frame 1.' },
  { id: 'tech', name: 'Throw attempt (→ held, HP mashed)', short: 'Throw', desc: 'A throw attempt: forward held and HP mashed from frame 5 to 29, then ← to guard, which also breaks a throw. Out of throw reach the press is his stepping s.HP.' },
  { id: 'pb', name: 'Hold ↙, press LP+HP (push block)', short: '↙ PP', desc: 'Crouch-guard and push block what he blocks; with nothing out it is his cr.HP.' },
  { id: 'hyp', tr: true, name: 'Magnetic Shockwave (↓↘→ + LP+HP)', short: 'Hyper', desc: 'His hyper as a reversal. Without True Reversals the press is refused and he stands holding →, walking in; with it the Shockwave starts on frame 1, with no invincible frames on the disc.' },
  { id: 'mash', name: 'Mash cr.LK', short: 'Mash', desc: 'Down held, LK on every other frame from frame 1: his fastest normal (start-up 2).' },
];

const LACKS: XLack[] = [
  { id: 'throw', name: 'Throws', why: `his sweep leaves Magneto ${GAP} dots away (measured) and his throw reaches 49: his walk covers about 2 units a frame, his dash lasts 36 frames and pushes Magneto back, so no throw is ready on frame 4` },
  { id: 'xup', name: 'Fly or jump cross-up', why: `from his sweep Sentinel is free on frame ${FREE}; to cross over a 144-dot-tall Magneto he would fly up and over at about 2.2 dots a frame each way (800 on a diagonal, pl_fly.c), some 60 frames, so no cross-up is ready by frame 1 (theory, to be measured)` },
  { id: 'ovh', name: 'Ground overhead', why: 'none of Sentinel\'s ground normals is guarded overhead (the disc\'s hit records): his overheads are the fly attacks' },
];
const D_LACKS: XLack[] = [
  { id: 'roll', name: 'Recovery roll', why: 'after Sentinel\'s sweep Magneto gets up straight from the hit, with no lying down, and a roll starts there, before Sentinel has recovered: no setup can be ready for it (measured on every sweep that sets the roll, wakeup_all)' },
];

/** a cell's verdict */
const V = (side: Side, short: string, title: string, why: string[], ev: XEv, basis: XBasis = 'rule') => ({ side, short, title, why, ev, basis });
type Verdict = ReturnType<typeof V>;

/** where Magneto is free first after a hit (frames, measured): the hit is the gain; the reason the
 *  loser's earlier freedom gives him nothing */
const W2 = {
  flyNoTR: [W.getUp, 'The motion ends on ←, so he stands holding back: the stand guard.'],
  hypNoTR: [W.getUp, 'The motion ends on →, so he walks toward Sentinel: no guard.'],
  flyTR: [W.tr, 'Magneto takes off on frame 1.'],
  hypTR: [W.tr, `The Magnetic Shockwave starts on frame 1 (act 0x1D). ${W.noInv} Its freeze stops both, and the wave crosses the ${GAP} dots slowly: it reaches Sentinel about frame 90 (measured).`],
  walkAway: `With nothing of Sentinel's out, holding back is a walk back (the proximity guard needs an attack out): Magneto walks out of reach before it comes (measured).`,
  pbHp: 'With nothing to push block, ↙+LP+HP is his cr.HP: from frame 3 he is attacking, not guarding.',
  shkCrouch: `From ${GAP} dots the s.HK reaches a standing Magneto (178 dots into his standing box) but not a crouching one (133): it passes over him (measured).`,
  bladeCrouch: 'Psylocke dashes in from behind Sentinel and swings about 100 dots in front of Magneto: her blade passes over him crouching (measured), and hits him standing, jumping or flying.',
  jhkJump: `The j.HK's far box (157 dots out) sits ${S.jHK.hit[0].lo}–${S.jHK.hit[0].hi} dots about Sentinel's feet, below the jump's hurt box (${MAG_BOX.jump.lo} up); its high box only reaches 105: the jump rises clear of it (measured).`,
  jlkJump: `The j.LK's box reaches ${S.jLK.hit[0].f} dots out at the jump box's height: it hits the pre-jump on frame 1.`,
  knock: 'The sweep knocks him down again: Sentinel is free 20 frames before he is, as at the start.',
  airAfter: (land: number, free: number) => `Magneto is free on ${free}, before Sentinel lands on ${land}, but ${GAP} dots away: the hit is the gain, and Sentinel lands before anything of Magneto's could reach him.`,
  /** a lead out of reach: the distance, the longest reach, and each approach's first active frame
   *  (the punish runner's count from the measured approaches), each played out */
  far: (who: string, n: number, apart: number, other: string, by: number, ways: string) =>
    `${who} is free ${n} frames first, ${apart} units away: past ${who === 'Magneto' ? 'his longest reach (s.HP, 328 units)' : 'his longest reach (cr.HK, 368 units)'}. ${ways} ${other} is free on ${by}: played out, no approach lands before it (measured).`,
  armourTook: `Magneto's cr.LK reaches the sweep's outstretched leg; the armour takes it (3 damage, no hitstun) and the sweep goes on. ${W.armour}`,
};

/** the approaches a lead is played out with: Sentinel walks, dashes or flies in; Magneto walks,
 *  dashes, flies or jumps and air-dashes */
const TRY = { M: ['walk', 'dash', 'fly'], R: ['walk', 'dash', 'fly', 'airdash'] };
const standG = (d: string, tr: boolean) => d === 'sg' || d === 'ub' || (d === 'fly' && !tr);
const pre = (d: string, tr: boolean) => d === 'fly' ? (tr ? W2.flyTR : W2.flyNoTR) : d === 'hyp' ? (tr ? W2.hypTR : W2.hypNoTR) : [];
const M_ = (title: string, why: string[], at: number, how: 'hi' | 'lo' | 'cr' | 'air', by: 'att' | 'psy' = 'att', evWhy?: string) =>
  V('M', 'hit', title, why, { k: 'hitD', at, how, by, ...(evWhy ? { why: evWhy } : {}) }, 'measured');
const none = (title: string, why: string[]) => V('N', '—', title, why, { k: 'none' }, 'measured');
const esc = (title: string, why: string[]) => V('N', 'escapes', title, why, { k: 'esc' }, 'measured');

function judgeCell(a: string, d: string, tr: boolean): Verdict {
  const p = pre(d, tr), jump = d === 'nj' || d === 'fj';
  switch (a) {
    case 'sweep': {
      const hit = (title: string, why: string[]) => M_(title, [...p, ...why, W2.knock], AT.sweep, 'lo');
      if (d === 'cg') return V('N', 'block', 'Blocked low; Magneto 19 ahead, too far away',
        [W.low, `The sweep's three blocked hits push Magneto far back. He is free on 61, Sentinel, in the sweep's long recovery, on 80.`, W2.far('Magneto', 19, 503, 'Sentinel', 80, 'His quickest way in, a dash into s.LP, meets Sentinel\'s guard on 82 and the air dash\'s j.HK on 91; a walk into s.HP would be out on 106, the flight\'s j.HK on 124.')],
        { k: 'blk', at: AT.sweep, crouch: true, by: 'att', why: W2.far('Magneto', 19, 503, 'Sentinel', 80, 'His quickest way in, a dash into s.LP, meets Sentinel\'s guard on 82 and the air dash\'s j.HK on 91; a walk into s.HP would be out on 106, the flight\'s j.HK on 124.'), follow: { side: 'R', start: AT.sweep + 2, by: 80, miss: true, try: TRY.R, apart: 503 } }, 'measured');
      if (d === 'fly' && tr) return esc('Magneto flies over the sweep', [...p, 'He is off the floor before the sweep\'s far end arrives on frame 3.']);
      if (d === 'pb') return hit('He presses into the low', [W2.pbHp, W.low]);
      if (d === 'mash') return M_('The mash meets the armour; the sweep hits', [W.mashLost, W2.armourTook, W2.knock], AT.sweep, 'lo', 'att',
        'Magneto\'s cr.LK lands on the sweep\'s leg and Sentinel\'s armour absorbs it (3 damage, no hitstun); the sweep goes on and knocks Magneto down (18). Sentinel then has the knockdown, as at the start (measured).');
      if (jump) return hit('The pre-jump is swept', [W.preJump, `The sweep's box (12–52 dots up) meets the jump's (${MAG_BOX.jump.lo} up) on its 4 ground frames.`]);
      return hit(standG(d, tr) ? 'The low hits a standing guard' : 'No guard: the sweep hits', [d === 'tech' ? 'His stepping s.HP comes on 11; the sweep hits on 3.' : standG(d, tr) ? W.low : W.prox]);
    }
    case 'slp': {
      if (standG(d, tr)) return V('N', 'block', 'Blocked; Sentinel 4 ahead, too slow to land', [...p, W.mid, 'Sentinel is free on 26, Magneto on 30 (measured).', 'Sentinel is free 4 frames first, 300 units away: inside his cr.HK\'s reach (368 units) from where he stands, but its 12 frames put it out on 39, and a dash into it on 42, the flight\'s j.LK on 46. Magneto is free on 30 and blocks each: played out, nothing lands before it (measured).'],
        { k: 'blk', at: 1, crouch: false, by: 'att', why: 'Sentinel is free 4 frames first, 300 units away: inside his cr.HK\'s reach (368 units) from where he stands, but its 12 frames put it out on 39, and a dash into it on 42, the flight\'s j.LK on 46. Magneto is free on 30 and blocks each: played out, nothing lands before it (measured).', follow: { side: 'M', start: 3, by: 30, miss: true, try: TRY.M, apart: 300 } }, 'measured');
      if (d === 'cg') return V('N', 'block', 'Blocked; Sentinel 4 ahead, nothing gets through',
        [W.mid, 'Sentinel is free 4 frames first, but the crouch guard blocks his mids and lows and his overheads need the flight.'],
        { k: 'blk', at: 1, crouch: true, by: 'att', why: 'Sentinel is free 4 frames first (26, Magneto 30): his s.LP (9 frames) and lows are blocked by the crouch guard, and only the flight gives an overhead.' }, 'measured');
      if (d === 'pb') return V('N', 'push', 'Pushed away; Sentinel 14 ahead, too far away', [W.pb, 'The push block costs Magneto frames: Sentinel is free on 26, Magneto on 40 (measured), but it pushes Sentinel away.'],
        { k: 'blk', at: 1, crouch: true, by: 'att', pb: true, why: W2.far('Sentinel', 14, 520, 'Magneto', 40, 'His quickest way in, a dash into cr.HK, is out on 55, the flight\'s j.LK on 58, a walk on 96.'), follow: { side: 'M', start: 30, by: 40, miss: true, try: TRY.M, apart: 520 } }, 'measured');
      const why = d === 'mash' ? [W.mashLost, 'His cr.LK can\'t reach 150 dots: he crouches unguarded.'] : d === 'tech' ? ['→ is no guard.'] : jump ? [W.preJump] : d === 'xg' ? ['→ is toward Sentinel: no guard.'] : [];
      return M_(jump ? 'The pre-jump is hit' : 'The s.LP hits', [...p, ...why], 1, d === 'mash' ? 'cr' : 'hi', 'att',
        d === 'tech' ? 'Magneto is free on 23, Sentinel on 26: his stepping s.HP comes out on 25 and reaches Sentinel on 33, and the armour absorbs it (9 damage, no hitstun): one hit, which doesn\'t stop him (measured).' : 'Magneto is free on 23, Sentinel on 26: Magneto is 3 first, too few to reach him with more than one hit, which the armour takes.');
    }
    case 'shk': {
      if (standG(d, tr)) return V('N', 'block', 'Blocked; Magneto 14 ahead, too far away', [...p, W.mid, 'The block pushes Magneto back; he is free on 32 and Sentinel, in the s.HK\'s 56 frames, on 46 (measured).', W2.far('Magneto', 14, 415, 'Sentinel', 46, 'His quickest way in, a dash into s.LP, meets Sentinel\'s guard on 49 and the air dash\'s j.HK on 57; a walk into s.HP would be out on 55, the flight\'s j.HK on 84.')],
        { k: 'blk', at: 1, crouch: false, by: 'att', why: W2.far('Magneto', 14, 415, 'Sentinel', 46, 'His quickest way in, a dash into s.LP, meets Sentinel\'s guard on 49 and the air dash\'s j.HK on 57; a walk into s.HP would be out on 55, the flight\'s j.HK on 84.'), follow: { side: 'R', start: 3, by: 46, miss: true, try: TRY.R, apart: 415 } }, 'measured');
      if (d === 'cg' || d === 'mash' || d === 'pb') return none('The s.HK passes over him', [...(d === 'pb' ? [W2.pbHp] : d === 'mash' ? [W.mashLost] : []), W2.shkCrouch]);
      return M_(jump ? 'The pre-jump is launched' : 'The s.HK launches him', [...p, ...(jump ? [W.preJump] : d === 'tech' ? ['→ is no guard.'] : [])], 1, 'hi');
    }
    case 'flk': {
      if (standG(d, tr)) return V('N', 'block', 'Blocked standing; even', [...p, W.ovh, 'Both are free on 30 (measured).'], { k: 'blk', at: 1, crouch: false, by: 'att' }, 'measured');
      return M_(d === 'cg' || d === 'pb' || d === 'mash' ? 'The overhead hits a crouch' : jump ? 'The pre-jump is hit' : 'The j.LK hits',
        [...p, ...(d === 'cg' ? [W.ovh] : d === 'pb' ? [W2.pbHp] : d === 'mash' ? [W.mashLost] : jump ? [W2.jlkJump] : [])], 1, 'air', 'att', W2.airAfter(30, 23));
    }
    case 'fhk': {
      if (standG(d, tr)) return V('N', 'block', 'Blocked standing; Magneto 9 ahead, too far away', [...p, W.ovh, 'Magneto is free on 32; Sentinel, still in the air, lands on 41 (measured).', W2.far('Magneto', 9, 415, 'Sentinel', 41, 'His quickest way in, a dash into s.LP, would be out on 49, the air dash\'s j.HK on 55, a walk into s.HP on 68, the flight\'s j.HK on 84; played, the dash and the air dash miss him.')],
        { k: 'blk', at: 1, crouch: false, by: 'att', why: W2.far('Magneto', 9, 415, 'Sentinel', 41, 'His quickest way in, a dash into s.LP, would be out on 49, the air dash\'s j.HK on 55, a walk into s.HP on 68, the flight\'s j.HK on 84; played, the dash and the air dash miss him.'), follow: { side: 'R', start: 3, by: 41, miss: true, try: TRY.R, apart: 415 } }, 'measured');
      if (jump || (d === 'fly' && tr)) return esc(d === 'fly' ? 'Magneto flies clear of the j.HK' : 'The jump rises clear of the j.HK', [...p, W2.jhkJump]);
      return M_(d === 'cg' || d === 'pb' || d === 'mash' ? 'The overhead hits a crouch' : 'The j.HK hits',
        [...p, ...(d === 'cg' ? [W.ovh] : d === 'pb' ? [W2.pbHp] : d === 'mash' ? [W.mashLost] : [])], 1, 'air', 'att', W2.airAfter(41, 38));
    }
    case 'unfly': {
      if (d === 'sg' || (d === 'fly' && !tr)) return none('Magneto walks out of reach', [...p, W2.walkAway]);
      if (d === 'cg') return V('N', 'block', 'Blocked low; Magneto 4 ahead', [W.low, 'Magneto is free on 49, Sentinel on 53 (measured): 4 frames, and Sentinel\'s armour takes the one hit that could land.'],
        { k: 'blk', at: AT.unfly, crouch: true, by: 'att', why: 'Magneto is free 4 frames first (49, Sentinel 53); one hit is all that fits, and the armour takes it.' }, 'measured');
      if (d === 'ub' || jump || (d === 'fly' && tr)) return esc('Magneto is in the air before the low', [...p, `Nothing is out until Sentinel lands on 11; Magneto is already up.`]);
      if (d === 'tech') return V('N', 'armour', 'The s.HP meets the armour; nothing else lands', ['His stepping s.HP hits Sentinel on 13, just landed: the armour takes it (9 damage, no hitstun), and the cr.LK, pressed in the freeze, never comes.', W.armour],
        { k: 'none', why: 'Magneto\'s s.HP hits Sentinel on 13, just landed: the armour absorbs it (9 damage, no hitstun) and the cr.LK pressed in the freeze never comes. Magneto is then free 8 frames first (51, Sentinel 59), but the armour has taken a heavy (50): his next hit would break it, and nothing of his is out by then (measured).' }, 'measured');
      if (d === 'hyp' && tr) return V('R', 'trade', 'Both hit; the Shockwave does more', [...p, 'In the freeze Sentinel\'s cr.LK hits Magneto (6); then the wave hits Sentinel, breaking the armour (24).'],
        { k: 'trade', at: 75, by: 'Shockwave', why: 'The Shockwave\'s 24 against the cr.LK\'s 6.' }, 'measured');
      return M_(d === 'mash' ? 'The low hits the mash' : 'The low hits', [...p, ...(d === 'mash' ? [W.mashLost, 'Once Sentinel lands, the mash\'s cr.LK reaches him: the armour takes it.'] : d === 'pb' ? [W2.pbHp] : ['→ is no guard.'])],
        AT.unfly, 'lo', 'att', d === 'mash' ? 'Magneto\'s mash cr.LK reaches Sentinel as he lands: the armour absorbs it on 20 (3 damage, no hitstun) and Sentinel\'s cr.LK hits on the same frame. Magneto is free first after it (42, Sentinel 53) but on the floor from the low; the hit is the gain (measured).' : 'Magneto is free first (42, Sentinel 53): the hit is the gain; he is 11 ahead after it but on the floor from the low, and Sentinel\'s armour takes his first hit.');
    }
    case 'late': {
      if (d === 'sg' || (d === 'fly' && !tr)) return none('Magneto walks out of reach', [...p, W2.walkAway]);
      if (d === 'cg') return V('N', 'block', 'Blocked; even', [W.mid, 'Sentinel is free on 39, Magneto on 42 (measured).'],
        { k: 'blk', at: AT.late, crouch: true, by: 'att', why: 'Sentinel is 3 first: his next attack is blocked by the same crouch guard.' }, 'measured');
      if (d === 'ub' || jump || (d === 'fly' && tr)) return esc('Magneto jumps before it', [...p, `Nothing is out on frame 1, so he jumps; by frame ${AT.late} he is well up.`]);
      if (d === 'pb' || d === 'tech') return V('M', 'armour', 'The armour takes his hit; the s.LP lands', [d === 'pb' ? W2.pbHp : W.techOut, `His hit lands on Sentinel on 13, the s.LP's frame: the armour takes it and the s.LP goes on. ${W.armour}`],
        { k: 'arm', at: AT.late, by: d === 'pb' ? 'cr.HP' : 's.HP', then: AT.late, why: `Magneto's ${d === 'pb' ? 'cr.HP' : 's.HP'} hits Sentinel on 13: the armour absorbs it (9 damage, no hitstun) and the s.LP goes on and hits him the same frame. Sentinel is free 9 frames after Magneto (45, 36): the armour hit froze him longer (armor_hit_wait), and Magneto is on the floor from the s.LP (measured).` }, 'measured');
      return M_('The late s.LP still hits', [...p, ...(d === 'mash' ? [W.mashLost, 'The mash keeps him crouching, unguarded.'] : ['→ is no guard.'])], d === 'mash' ? 16 : AT.late, d === 'mash' ? 'cr' : 'hi', 'att',
        'Magneto is free a few frames first after it (35-38, Sentinel 39), too few against the armour.');
    }
    case 'psy': {
      if (d === 'sg' || d === 'ub' || (d === 'fly' && !tr)) {
        const ub = d === 'ub', by = ub ? 38 : 31;
        const far = ub
          ? 'Sentinel is free 29 frames first, but Magneto blocks the blade in the air and is pushed 380 units away, still rising: a dash into cr.LP, out on 27, passes under him, and the flight\'s j.LK meets his air guard. He is free on 38: played out, no approach lands before it (measured).'
          : 'Sentinel is free 22 frames first, 376 units away: a dash into cr.HK is out on 24 and the flight\'s j.LK on 28, before Magneto is free on 31, but he is still in the blade\'s block stun and blocks them (the low crouching, the j.LK standing). Played out, no approach lands (measured).';
        return V('N', 'block', ub ? 'Blocks the blade in the air; nothing reaches him' : 'Blocks the blade; the follow-up is blocked too', [...p, 'The blade is a mid: blocked standing (↖ blocks it in the air), and pushed back.', `Sentinel, walking back, is free on 9; Magneto on ${by} (measured).`, far],
          { k: 'blk', at: AT.psy, crouch: false, by: 'psy', why: far, follow: { side: 'M', start: 10, by, miss: true, try: TRY.M, apart: ub ? 380 : 376 } }, 'measured');
      }
      if (d === 'cg' || d === 'mash') return none('The blade passes over him', [...(d === 'mash' ? [W.mashLost] : []), W2.bladeCrouch]);
      return M_(jump || (d === 'fly' && tr) ? 'The blade hits him in the air' : 'The blade hits', [...p, ...(d === 'pb' ? [W2.pbHp, 'His cr.HP stands him up into the blade.'] : []), W2.bladeCrouch],
        d === 'pb' ? 9 : AT.psy, jump || (d === 'fly' && tr) ? 'air' : 'hi', 'psy');
    }
    case 'bait': {
      if (d === 'tech') {
        const far = W2.far('Sentinel', 9, 395, 'Magneto', 51, 'His quickest way in, a dash into cr.HK, meets Magneto\'s guard on 68; the flight\'s j.LK reaches nothing.');
        return V('N', 'block', 'Sentinel blocks the stepping s.HP; 9 ahead, too far away', [W.techOut, 'Sentinel crouch-blocks it on 13 and is free on 42; Magneto on 51 (measured).', far],
          { k: 'blkA', at: 13, by: 's.HP', why: far, follow: { side: 'M', start: 15, by: 51, miss: true, try: TRY.M, apart: 395 } }, 'measured');
      }
      if (d === 'hyp' && tr) {
        const far = W2.far('Sentinel', 16, 493, 'Magneto', 158, 'His quickest way in, a dash into cr.HK, would be out on 164 and is blocked; the flight\'s j.LK, out on 167, reaches nothing.');
        return V('N', 'block', 'Sentinel blocks the Shockwave; 16 ahead, too far away', [...p, 'Crouch-guarding, Sentinel blocks the wave on 93 (3 damage) and is free on 142, Magneto, in the hyper\'s recovery, on 158 (measured).', far],
          { k: 'blkA', at: 93, by: 'Shockwave', why: far, follow: { side: 'M', start: 95, by: 158, miss: true, try: TRY.M, apart: 493 } }, 'measured');
      }
      return none(jump || d === 'ub' ? 'Magneto jumps; nothing happens' : 'Nothing happens', [...p, W.far, 'Nothing Magneto does here reaches Sentinel, and Sentinel waits.']);
    }
  }
  throw new Error(`${a} ${d}`);
}

function judge(a: string, d: string, tr: boolean): XCell {
  return { a, d, tr, ...judgeCell(a, d, tr) };
}

const KNOCKDOWNS: XKnockdown[] = [
  { id: 'sweep', name: 'cr.HK (sweep)', free: FREE, lies: false, roll: true, basis: 'measured', note: `Three hits that push Magneto back: from 120 units apart they end ${KD_GAP} units (${GAP} dots) apart. He gets up straight from the hit, no lying down, and Sentinel is free 20 frames before frame 1 (measured on Magneto). A roll starts from the hit itself.` },
  { id: 'throw', name: 'Throw (→+HP)', free: null, lies: null, roll: true, basis: 'rule', note: 'A throw sets ukemi_flag, so Magneto can roll as he lands (to measure: his free frame and where each lands).' },
  { id: 'air', name: 'Launcher and air combo', free: null, lies: null, roll: false, basis: 'inferred', note: 'His s.HP and cr.HP are stretching arms the disc data has no body box for; the air combo\'s slam is to measure.' },
];

export const SENTINEL_MAGNETO: AttackerSet = {
  slug: 'sentinel_magneto',
  attacker: { id: 0x34, name: 'Sentinel' },
  defender: { id: 0x2C, name: 'Magneto' },
  knockdowns: KNOCKDOWNS, kd: 'sweep',
  attacks: ATTACKS, defences: DEFENCES, lacks: LACKS, dLacks: D_LACKS,
  judge,
};

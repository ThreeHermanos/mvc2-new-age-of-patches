/* Every attacker's own wake-up setups (theory). allchars.ts gives every attacker the same generic
   columns (meaty cr.LK, s.HK, s.LP, tri-jumps, throws, bait, the Psylocke assist); here each
   character gets the setups he really has after a knockdown, from his move list and data:

     ji      a jump-in: forward jump, his j.HK (or j.LK) active on frame 1   every character
     flyhi   flight, an air normal active on frame 1 (an overhead)           the flyers
     flylo   flight, unfly, his low on frame 1 (flyhi's other half)          the flyers
     dj      jump, double jump, an air normal on frame 1                     Felicia
     tele    teleport (or Ashura Senkuu) behind, his low on frame 1          the teleporters
     grab    a command grab taking him on frame 1                            the grapplers
     proj    a projectile or beam meaty, fired from range                    the zoners
   plus the generic columns his data allows (allchars.ts optionsOf).

   A column is kept only when the knockdown the attacker really has gives him the time: his first
   free frame after it (wakeup_free.json: his sweep, or the launcher or Omega Strike when his sweep
   doesn't knock down; Magneto's air-combo slam per defender) must come no later than the setup's
   first input. A setup that can't make it is listed with the frames as the reason.

   The cells are judged by allchars.ts's judgeAll wherever the setup ends in a situation it already
   knows (a ground normal, an air normal in front or a cross-up, active on frame 1), with this
   setup's move put in place of the generic one, and by the rules below for the rest (grabs,
   teleports, projectiles). A rule here is marked 'inferred' unless it is a rule of the code that
   holds for everyone. The setups are theory except where a cell says measured: wakeup_results
   holds what the game showed. */
import { ARMOUR, TR_ROWS, isUp, upCell, tagCellOf, armoured, defencesOf, isCharge, isTwoButton, jumpHeight, judgeAll, kdFreeAt, landsOn, matrixOf, optionsOf, pairOf, PSYLOCKE,
  type Basis, type Box, type Cell, type Ev, type Lack, type Measured, type MoveInfo, type Opt, type Profile } from './allchars';
import { PENDING, tagSafe } from './allchars';
import type { Side } from './engine';
import { loadScript } from '../moves/model';
import ATT_SETUPS from './att_setups.json';
import OWNM from './own_measured.json';
import CASTM from './cast_measured.json';

/** what a setup is, for the judge */
export type Kind = 'low' | 'mid' | 'high' | 'ovh' | 'ioh' | 'ioh2' | 'ji' | 'dive' | 'adj' | 'tjf' | 'tjx' | 'tje' | 'dj' | 'flyhi' | 'flylo'
  | 'grab' | 'tele' | 'proj' | 'thr4' | 'thr1' | 'bait' | 'psy' | 'dashpsy' | 'late';
/** how the setup's first input was found */
export type Timing = 'measured' | 'data' | 'inferred' | 'assumed' | 'unknown';
export interface OwnOpt extends Opt {
  kind: Kind; desc: string;
  /** the generic column (allchars.ts) whose judgement this setup reuses, with its own move */
  via?: string;
  /** the move it attacks with (a key of the bundled extra moves, or a profile field) */
  move?: string;
  /** the first input, as the matrix counts frames (1 = the defender's first free frame); null: unknown */
  first: number | null; timing: Timing; timingWhy: string;
  /** the values its timing or approach takes on trust (not measured for this attacker): shown as such */
  assumed?: string[];
  /** profile fields put in place for the judgement (an instant overhead from a command normal) */
  swapIn?: Partial<Profile>;
  /** the knockdown it is done after, and the attacker's first free frame after it */
  after?: Kd;
}
export interface OwnLack extends Lack { kind: Kind }

/* ---------- the move-list entries each character's setups use ---------- */
/** command grabs: specials that take hold through the special catch (pl_sp_catch_ck) or a hit box
 *  that only catches (HIT_PL_ONLY), not catch_ck. The Launching Throw, Jigoku Guruma and Yoga Noogie
 *  go through catch_com_ck, the normal throw's check, so they are throws on frame 4, not here */
export const GRABS: Record<string, string[]> = {
  zangief: ['Spinning Pile Driver', 'Flying Power Bomb'], morrigan: ['Vector Drain'], felicia: ['Hell Cat'],
  amingo: ['Child of the Ground (grab)'], spider_man: ['Web Throw'], venom: ['Web Throw'], spiral: ['Spiral Catch'], colossus: ['Giant Swing'],
};
/** teleports, and Ashura Senkuu (an invincible glide that passes through) */
export const TELES: Record<string, string> = {
  akuma: 'Ashura Senkuu forward', sakura: 'Ashura Senkuu forward', dhalsim: 'Yoga Teleport', m_bison: 'Bison Warp', strider: 'Teleport', spiral: 'Teleport',
};
/** flight (↓↙← + 2K) */
/** flight timing, measured with Sentinel against Magneto: the take-off is cut
 *  by a button on its 9th frame; the air normal is the next press, 3 frames later; unflying, he lands the
 *  low 15 frames after the take-off's end, plus its start-up */
export const FLY_CUT = 9, FLY_GAP = 3, FLY_UNFLY = 15;
/** how high a take-off carries a flier in n frames, in dots (up at 6, slowed 0.125 a frame: fly_init of
 *  every flier but Sentinel), and how far ↓ brings him down a frame (pl_fly.c fly_pos_move at 600) */
const flyRise = (n: number) => (n * 6 - 0.125 * n * (n - 1) / 2) * 15 / 7 * 7 / 15, FLY_DOWN = 4.8;
/** air command normals known to carry on along the jump they are pressed in (jump_atck's pl_jump_move;
 *  measured): one whose jump would start before he is free can't be done from a plain jump */
const ALONG_JUMP: Record<string, string[]> = { magneto: ['air0'] };
/** the earliest air dash, frames into the jump: measured for Magneto's and Storm's super jumps
 *  (allchars TJE_NO_LAND), assumed for the forward dashers' plain jumps */
export const ADASH_AT = 10;
/** the air specials that dive down onto a standing opponent (their names in the move list); the other
 *  air specials rise or travel level and are no wake-up setup */
export const DIVE_SPECIALS = ['Cannon Drill', 'Cannon Strike', 'Tenma Kuujinkyaku', 'Dankuukyaku in the air'];
export const FLIERS: Record<string, string> = {
  magneto: 'Flight', storm: 'Flight', sentinel: 'Flight', iron_man: 'Flight', war_machine: 'Flight', doom: 'Flight', m_bison: 'Flight', dhalsim: 'Yoga Flight',
};
export const DOUBLE_JUMP: Record<string, string> = { felicia: 'Double jump' };
/** the ground projectile or beam each uses as a meaty, and the guard its hit data gives when the
 *  bundle has none (low: guarded crouching only) */
export const PROJ: Record<string, { name: string; low?: boolean }> = {
  ryu: { name: 'Hadouken' }, ken: { name: 'Hadouken' }, akuma: { name: 'Gou Hadouken' }, sakura: { name: 'Hadouken' }, dan: { name: 'Gadouken' },
  guile: { name: 'Sonic Boom' }, charlie: { name: 'Sonic Boom' }, chun_li: { name: 'Kikou Ken' }, morrigan: { name: 'Soul Fist' },
  cyclops: { name: 'Optic Blast' }, iceman: { name: 'Ice Beam' }, cable: { name: 'Viper Beam' }, doom: { name: 'Plasma Beam' }, iron_man: { name: 'Unibeam' },
  war_machine: { name: 'Shoulder Cannon (low)', low: true }, spider_man: { name: 'Web Ball' }, marrow: { name: 'Bone-merang' },
  mega_man: { name: 'Charged Mega Buster' }, roll: { name: 'Roll Buster' }, bb_hood: { name: 'Smile & Missile (low; Happy & Missile)', low: true },
  gambit: { name: 'Kinetic Card' }, magneto: { name: 'EM Disruptor' }, psylocke: { name: 'Psy-Blast' }, captain_commando: { name: 'Captain Fire' },
  silver_samurai: { name: 'Shuriken' }, shuma_gorath: { name: 'Mystic Stare' }, jin: { name: 'Saotome Typhoon' }, thanos: { name: 'Bubble Trap' },
  hulk: { name: 'Gamma Slam' }, blackheart: { name: 'Dark Thunder' }, dhalsim: { name: 'Yoga Fire' }, m_bison: { name: 'Psycho Shot' },
  felicia: { name: 'Sand Splash' }, captain_america: { name: 'Shield Slash' }, storm: { name: 'Typhoon' }, sentinel: { name: 'Rocket Punch' },
  omega_red: { name: 'Carbonadium Coil' }, ruby_heart: { name: 'Rafale Cannon' }, spiral: { name: 'Sword Throw (Circle Throw, Expanding Circle, Six-Way Throw)' },
  sabretooth: { name: 'Birdie Call' }, jill: { name: 'Grenade Launcher' },
};
/** what the move lists have that no column here covers yet, per character: the known gaps */
export const NOT_COVERED: Record<string, string[]> = {
  anakaris: ['Coffin Drop and Mummy Drop as meaties (effects)', 'the dives only from a super jump: the move code\'s height rule'],
  storm: ['Lightning Attack out of an air dash, to come down behind him'],
  wolverine: ['Drill Claw (↓ + HP + LK) as a dive'], bone_wolverine: ['Drill Claw (↓ + HP + LK) as a dive'],
  iceman: ['Ice Avalanche'], cammy: ['Hooligan Combination (its throw)'],
  m_bison: ['Head Press and Somersault Skull Diver (charge dives)'], strider: ['Formations and Vajra (wall cling) as meaties', 'Excalibur in the air (a dive; the push is off 16 frames after its hit): not judged as a dive'],
  spider_man: ['Web Swing (push off)', 'the wall crawl'], sonson: ['Wall Walk (push off)'], rogue: ['Screw Piledriver: only after stealing Zangief\'s power'],
  zangief: ['Banishing Flat as an overhead-like lunge', 'Final Atomic Buster (a hyper grab)'], juggernaut: ['Earthquake Punch (a ground wave)'],
  tron: ['Beacon Bomb, Bonne Strike'], servbot: ['Fire Breath, Mech Attack'], jill: ['Return Fire'], amingo: ['Rule of the Plants; Shout of the Wind and Joy of Green (push off)'],
  omega_red: ['Omega Strike as a meaty (the probe used it to knock down)'], magneto: ['Hyper Grav, Magnetic Blast (air)'], sentinel: ['Sentinel Force (drones) as a meaty: the hand-made Sentinel set (sentinel.ts) covers his flight'],
  psylocke: ['Ninjutsu (push off while she vanishes)'], ruby_heart: ['Schwarzaile (push off)'],
};
/** the specials that turn the push off while they travel (push_ng_timer each frame, pl_push skips the
 *  pair), so they go through a standing or rising opponent: an attack that passes through */
export const PASS_ATTACK: Record<string, string> = {
  sabretooth: 'Berserker Claw', wolverine: 'Berserker Slash', bone_wolverine: 'Berserker Slash', venom: 'Venom Fang', shuma_gorath: 'Mystic Smash',
};
/** ... and movement that passes through without attacking, to end behind him */
export const PASS_CROSS: Record<string, string> = { captain_america: 'Cartwheel', ken: 'Zenpou Tenshin (roll)', sonson: 'Hofuku Zenshin' };

/* ---------- the bundled extra moves (ownsets.json, made by tests/autotest/wakeup_own.ts) ---------- */
export interface Extra { name: string; m: MoveInfo | null; why?: string;
  /** air moves: the first active frame's hit boxes, the move list's section and input */
  hit0?: Box[]; sec?: string; input?: string }
export type Extras = Record<string, Record<string, Extra>>;

/* ---------- each attacker's setups ---------- */
const OK_FREE = (A: Profile, D: Profile) => kdFreeAt(A, D);
/** the knockdowns the attacker has against D: his measured one (sweep, or launcher / Omega Strike),
 *  and Magneto's slam (on the ground) */
/** free: his first free frame on the ground; air: in the air, where he falls free from the knockdown
 *  (Magneto's slam: he can fly or call an assist before he lands) */
export interface Kd { name: string; free: number; air?: number }
/** the frame Magneto lands on after his slam against D (the matrix's count), null where it isn't measured */
export const slamLands = (A: Profile, D: Profile): number | null => { const sl = A.kd?.slam?.[D.slug]; return sl ? sl.ground - D.getUp + 2 - ((A.kd?.slamRise ?? 29) - 29) : null; };
function knockdowns(A: Profile, D: Profile): Kd[] {
  const out: Kd[] = [];
  const f = OK_FREE(A, D), kdName = A.kd?.lies === false && !A.sweep ? 'launcher' : (A.sweep?.name ?? 'sweep');
  if (f != null) out.push({ name: KD_NAME[A.slug] ?? kdName, free: f });
  // Magneto's slam first: the explorer's knockdown, measured against Ryu, and no roll after it
  const sl = A.kd?.slam?.[D.slug];
  const at = (n: number) => n - D.getUp + 2 - ((A.kd?.slamRise ?? 29) - 29);
  if (sl) out.unshift({ name: 'air-combo slam', free: at(sl.ground), air: at(sl.air) });
  return out;
}
/** the knockdown the all-pairs probe used where it isn't the sweep (test_wakeup_all.py LAUNCHER) */
const KD_NAME: Record<string, string> = { hulk: 'launcher (↘ + HP)', spiral: 'launcher (↘ + HK)', blackheart: 'launcher (↘ + HP)', shuma_gorath: 'cr.HP (launches)', omega_red: 'Omega Strike' };
/** knockdowns after which he can't roll: ukemi_flag, which the roll needs, is set only by the throws'
 *  catch setters and a sweep's hit reaction (dm_sweep). Measured after the slam (Magneto vs Ryu); the
 *  launchers and Omega Strike are inferred from the code */
export const NO_ROLL: Record<string, Basis> = { 'air-combo slam': 'measured', 'launcher (↘ + HP)': 'inferred', 'launcher (↘ + HK)': 'inferred', 'cr.HP (launches)': 'inferred', 'Omega Strike': 'inferred' };

/** the frame of a grab, from its input, on which it takes hold: its first box, or, when the code does
 *  the catch with no box, the frame after its start animation */
export const grabAt = (g: MoveInfo) => g.startup || g.total + 1;
/** the forward jump-in: the first air frame on the way down at which the air normal, pressed so it is
 *  active then, reaches the standing defender's top (its hit box's bottom at or under it) */
export function jumpInAt(A: Profile, D: Profile, m: MoveInfo) {
  if (!m.hit.length || !D.stand.length) return null;
  const lo = Math.min(...m.hit.map(b => b.lo)), top = Math.max(...D.stand.map(b => b.hi));
  let apex = 1; while ((jumpHeight(A.id, apex + 1) ?? -1) > (jumpHeight(A.id, apex) ?? 0)) apex++;
  for (let k = apex; k < 200; k++) { const h = jumpHeight(A.id, k); if (h == null || h <= 0) break; if (h + lo <= top) return { k, lo: Math.round(lo), top: Math.round(top) }; }
  return null;
}
/** a profile with one move swapped in */
const swap = (A: Profile, k: keyof Profile, m: MoveInfo | null): Profile => ({ ...A, [k]: m });
/** the air normal a jump-in or flight attack uses: j.HK if it is an overhead (reaches lower, hits
 *  later), else j.LK */
const airNormal = (A: Profile) => (A.jHK?.guard === 'overhead' ? A.jHK : null) ?? A.jLK ?? A.jHK;

/** what the tests found for a setup on one defender (tests/autotest/att_tune.py, from the real knockdown): why it can't
 *  land, or its timing there, the knockdown it needs and the frame it lands on where that isn't 1 */
interface Found { why?: string; how?: string; shift?: number; kd?: 'slam'; at?: number }
const FOUND = ATT_SETUPS as Record<string, Record<string, Record<string, Found>>>;
export function ownOptionsOf(A: Profile, D: Profile, X: Extras | null): { has: OwnOpt[]; lacks: OwnLack[]; kds: Kd[] } {
  const r = ruleOptionsOf(A, D, X), found = FOUND[A.slug]?.[D.slug];
  if (!found) return r;
  // (a setup whose usual timing starts before he is free, with a later one that lands in the game)
  const later = r.lacks.filter(l => found[l.id]?.how).flatMap(l => {
    const A2 = A.kd ? { ...A, kd: { ...A.kd, starts: { ...A.kd.starts, [l.id]: 0 } } } : A, o = ruleOptionsOf(A2, D, X).has.find(x => x.id === l.id);
    return o ? [{ ...o, after: r.kds.find(k => k.name === 'air-combo slam') ?? o.after }] : [];
  });
  const has: OwnOpt[] = [], lacks = r.lacks.filter(l => !later.some(o => o.id === l.id));
  for (const o of [...r.has, ...later]) {
    const f = found[o.id];
    if (f?.why) { lacks.push({ id: o.id, name: o.name, kind: o.kind, why: f.why }); continue; }
    if (!f) { has.push(o); continue; }
    const how = f.how ? `Against ${D.name}: ${f.how}${f.at ? `. It lands on frame ${f.at}, the earliest found` : ''} (tested).` : o.timingWhy;
    has.push({ ...o, ...(f.how?.includes('straight up') ? { desc: o.desc.replace('A plain forward jump', 'A jump straight up') } : {}), assumed: undefined, timing: 'measured', timingWhy: how, ...(f.kd ? { after: r.kds.find(k => k.name === 'air-combo slam') ?? o.after } : {}) });
  }
  // (each setup after the knockdown it was played from: test_pair_att.py kd_of. The rest of Magneto's are after his sweep)
  const slam = r.kds.find(k => k.name === 'air-combo slam'), sweep = r.kds.find(k => k !== slam);
  if (slam && sweep) for (const o of has) o.after = ['tjx', 'dashpsy', 'ji'].includes(o.id) || found[o.id]?.kd === 'slam' ? slam : sweep;
  return { ...r, has, lacks };
}
function ruleOptionsOf(A: Profile, D: Profile, X: Extras | null): { has: OwnOpt[]; lacks: OwnLack[]; kds: Kd[] } {
  const gen = optionsOf(A, D), kds = knockdowns(A, D), ex = X?.[A.slug] ?? {};
  const has: OwnOpt[] = [], lacks: OwnLack[] = [];
  // the first knockdown in kds's order (the measured one) that gives the time
  // (a flight started in the air, as he falls free from the slam (k.air), gains nothing: he is still about 74
  // dots up there (measured), and its take-off carries him up from that)
  const best = (first: number | null) => first == null ? kds[0] : kds.find(k => k.free <= first) ?? null;
  const tooLate = (first: number) => kds.length
    ? kds.map(k => `free on frame ${k.free} after his ${k.name} against ${D.name}`).join('; ') + ` (measured), and this setup's first input is on frame ${first}`
    : `no knockdown of ${A.name}'s is measured`;
  /** keep a setup if a real knockdown gives its time, else list it */
  const add = (o: OwnOpt) => {
    if (o.first != null && kds.length) {
      const k = best(o.first);
      if (!k) { lacks.push({ id: o.id, name: o.name, kind: o.kind, why: `n/a: ${tooLate(o.first)}. ${o.timingWhy}` }); return; }
      o.after = k;
    } else if (kds.length) o.after = kds[0];
    has.push(o);
  };
  const lo = A.low, an = A.name;
  // the generic columns allchars allows (its own timing rules, measured starts), with descriptions
  const GEN: Record<string, { kind: Kind; desc: string }> = {
    meaty: { kind: 'low', desc: `${an} stands just outside throw reach and times his ${lo?.name ?? 'low'} to be active on frame 1.` },
    shk: { kind: 'mid', desc: `His ${A.sHK?.name ?? 's.HK'} active on frame 1 from the meaty spacing.` },
    crhp: { kind: 'mid', desc: `His ${A.crHP?.name ?? 'cr.HP'}, the launcher, active on frame 1 from the meaty spacing.` },
    slp: { kind: 'high', desc: `His ${A.sLP?.name ?? 's.LP'} active on frame 1: it hits standing or jumping, and may pass over a crouch.` },
    ovh: { kind: 'ovh', desc: `His ground overhead (${A.ovh?.name ?? '—'}) active on frame 1: only a standing guard blocks it.` },
    ioh: { kind: 'ioh', desc: `A jump straight up with ${A.ioh?.m.name ?? 'an air normal'} pressed on the first frame in the air (an instant overhead).` },
    tjf: { kind: 'tjf', desc: 'Super jump, air dash down-forward, an air normal active on frame 1 in front.' },
    tjx: { kind: 'tjx', desc: 'Super jump forward, air dash down-forward over him: more than 14 dots behind before his frame 1, an air normal that reaches behind.' },
    tje: { kind: 'tje', desc: 'The empty tri-jump: the air dash lands and his low comes late.' },
    thr4: { kind: 'thr4', desc: `${A.slug === 'sentinel' ? 'Dash in, stop and throw' : 'Walk up and throw'} (→ + ${A.throwBtn === 'HK' ? 'HK' : 'HP'}) on frame 4, the first frame he can be thrown.` },
    thr1: { kind: 'thr1', desc: `→ + ${A.throwBtn === 'HK' ? 'HK' : 'HP'} on frame 1: no throw yet, so it is his ${A.throwBtn === 'HK' ? A.stepHK?.name ?? 's.HK' : A.sHP?.name ?? 's.HP'}.` },
    bait: { kind: 'bait', desc: 'Stand just outside throw reach, do nothing, block and punish.' },
    psy: { kind: 'psy', desc: 'Call Psylocke\'s Psy-Blade (α) as he lands; it is active on frame 2.' },
    dashpsy: { kind: 'dashpsy', desc: 'Dash in calling Psylocke, jump over him without attacking: the blade hits from the front while he is behind.' },
    late: { kind: 'late', desc: `The meaty, mistimed: his ${lo?.name ?? 'low'} pressed on frame 5.` },
  };
  for (const o of gen.has) {
    const g = GEN[o.id]; if (!g) continue;
    const st = A.kd?.starts[o.id];
    const free = o.id === 'bait';
    has.push({ ...o, kind: g.kind, desc: g.desc, via: o.id, first: st ?? null, timing: st != null || free ? 'measured' : 'unknown',
      timingWhy: free ? 'Nothing to time: he only has to be free and stand there.' : st != null ? `First input on frame ${st} (measured: test_wakeup_probe.py).` : 'Its first input isn\'t measured.',
      after: o.kd === 'slam' ? kds.find(k => k.name === 'air-combo slam') : (st != null ? best(st) : null) ?? kds[0] });
  }
  for (const l of gen.lacks) if (!(A.slug === 'iron_man' && l.id === 'tjx')) lacks.push({ ...l, kind: GEN[l.id]?.kind ?? 'low' });
  // Iron Man's cross-up: his air dash is slow, but his sweep leaves the time for it (tested on every defender). His j.LK is the
  // one that hits as he comes down behind
  if (A.slug === 'iron_man' && A.jLK) has.splice(has.findIndex(o => o.id === 'tjf') + 1, 0, { id: 'tjx', name: `Tri-jump ${A.jLK.name}, cross-up`, short: 'TJ cross', ...GEN.tjx, via: 'tjx', swapIn: { jHK: A.jLK },
    first: -26, timing: 'measured', timingWhy: `Super jump ↗, the air dash ↘ after 10 frames or more, and the ${A.jLK.name} on frame -2.`, after: kds[0],
    desc: `Super jump forward, air dash down-forward over him, and ${A.jLK.name} as ${an} comes down more than 14 dots behind him.` });

  // the jump-in: forward jump, the air normal active on frame 1 at the first frame of the descent
  // its hit box reaches the top of the standing defender
  const air = airNormal(A), land = landsOn(A), ji = air ? jumpInAt(A, D, air) : null;
  if (air && land != null && ji) {
    const first = 1 - (A.preJump + ji.k - 1);
    add({ id: 'ji', name: `Jump-in ${air.name}`, short: `J ${air.name}`, kind: 'ji', via: 'tjf', move: air === A.jHK ? 'jHK' : 'jLK', first, timing: 'data',
      timingWhy: `After ${A.preJump} pre-jump frames, ${an}'s jump (jump_spd_tbl) comes down so that the ${air.name}'s hit box (its bottom ${Math.abs(ji.lo)} dots ${ji.lo < 0 ? 'below' : 'above'} his feet) first reaches ${D.name}'s standing top (${ji.top} dots) ${ji.k} frames into the air: the jump starts on frame ${first}. That a forward jump from the meaty spacing carries him there is assumed.`,
      assumed: ['a forward jump from the meaty spacing carries him over the defender\'s front at that height'],
      desc: `A plain forward jump with ${air.name} timed to hit on frame 1 as ${an} comes down. Most characters' only way in from the air.` });
  } else lacks.push({ id: 'ji', name: 'Jump-in', kind: 'ji', why: !air ? 'no air normal found' : land == null ? 'no jump speed in the data' : `the ${air.name}'s hit box never comes down to ${D.name}'s height` });

  // flight: up, then the air normal on frame 1 (high), or unfly and the low (low)
  if (FLIERS[A.slug]) {
    const fly = ex.fly?.m, F = fly?.total ?? null, an2 = airNormal(A);
    if (F == null || !an2) lacks.push({ id: 'flyhi', name: 'Flight', kind: 'flyhi', why: `${FLIERS[A.slug]}: its start animation${an2 ? '' : ' or an air normal'} isn't in the data` });
    else {
      // Sentinel's take-off reads the buttons from its 9th frame (s_pl34.c flight_move: timer0 <= 8 and
      // pl_sw_now) and a press ends it, starting nothing; the next press, 3 frames later, is the air
      // normal (measured: on frame 1 from his sweep's distance with no drift). Every other flier's
      // take-off (fly_move) ends only with its animation, rising at 6 less 0.125 a frame all the while
      // (measured with Magneto: buttons on its 9th and 12th frames do nothing); then he can attack, and
      // ↓ brings him down 10.3 units a frame (pl_fly.c fly_pos_move)
      const sentinel = A.slug === 'sentinel', cut = sentinel ? Math.min(FLY_CUT, F) : F;
      const rise = sentinel ? 0 : flyRise(F - 1), lowest = an2.hit.length ? Math.min(...an2.hit.map(b => b.lo)) : 0, top2 = D.stand.length ? Math.max(...D.stand.map(b => b.hi)) : 90;
      const down = sentinel ? 0 : Math.max(0, Math.ceil((rise + lowest - top2) / FLY_DOWN));
      const hi = sentinel ? 2 - an2.startup - FLY_GAP - (cut - 1) : 2 - an2.startup - down - (F - 1);
      add({ id: 'flyhi', name: `${FLIERS[A.slug]}, ${an2.name} on frame 1`, short: `Fly ${an2.name}`, kind: 'flyhi', via: 'tjf', move: an2 === A.jHK ? 'jHK' : 'jLK', first: hi, timing: sentinel ? 'measured' : 'data',
        timingWhy: sentinel ? `${FLIERS[A.slug]} needs both kicks (com_fly checks all the kick buttons). A button on the take-off's ${cut}th frame ends it and starts nothing; ${FLY_GAP} frames later the ${an2.name} (${an2.startup} frames) is pressed for frame 1: the flight input is on frame ${hi}. Measured with Sentinel against Magneto: kicks on -20, HK on -12, HK on -9, hit on 1, with no drift from his sweep's distance.`
          : `${FLIERS[A.slug]} needs both kicks (com_fly checks all the kick buttons). Its take-off can't be cut short (only Sentinel's code reads the buttons in it): it plays its ${F - 1} frames and carries him ${Math.round(rise)} dots up. From there the ${an2.name}'s hit box needs ${down} frames of flying down to reach ${D.name}'s standing top (${Math.round(top2)} dots), then its own ${an2.startup}.`,
        desc: `↓↙← + 2K, ${sentinel ? 'cut the take-off with a button' : 'fly down to him'}, and time ${an2.name} (${an2.guard ?? 'guard unknown'}) for frame 1. In flight he stays in the air after it, so a blocked attack leaves him above the guard.` });
      if (lo) {
        const lw = 1 - F - FLY_UNFLY - (lo.startup - 1);
        add({ id: 'flylo', name: `${FLIERS[A.slug]}, unfly, ${lo.name}`, short: `Unfly ${lo.name}`, kind: 'flylo', via: 'meaty', move: 'low', first: lw,
          timingWhy: `${FLIERS[A.slug]} (${F} frames), then the flight command again drops him (fly flag off) and he falls about 10 frames before the ${lo.name} (${lo.startup}): ${FLY_UNFLY} frames from the take-off's end to the low's first frame, measured with Sentinel (flight on -20, his cr.LK lands about 19, a late low). The input is on frame ${lw}${sentinel ? '' : `; the fall from ${an}'s own flight height is assumed the same`}.`,
          ...(sentinel ? { timing: 'measured' as Timing } : { timing: 'assumed' as Timing, assumed: [`${FLY_UNFLY} frames from the take-off's end to the low's first frame: unfly input and about 10 frames of fall (measured on Sentinel only)`] }),
          desc: `The low half of the flight mix-up: the same approach, then unfly and ${lo.name} on frame 1. On frame 1 it is the meaty low, so it is judged as one.` });
      }
    }
  }
  // Sentinel's two others from where his sweep leaves them, 260 to 300 units apart: the sweep again, which reaches with no dash, and the
  // flight with his faster air normal (measured against Magneto: test_sentinel.py)
  if (A.slug === 'sentinel' && A.sweep && A.jLK) {
    add({ id: 'swp', name: `Meaty ${A.sweep.name}`, short: A.sweep.name, kind: 'low', via: 'meaty', swapIn: { low: A.sweep }, move: 'sweep', first: -20, timing: 'measured',
      timingWhy: `Down on his first free frame, HK on the next. It needs ${A.sweep.startup} frames, so it comes out a little after frame 1.`,
      desc: `His ${A.sweep.name} again from where he stands: it reaches ${D.name} without the dash his other close setups need.` });
    add({ id: 'flk', name: `Flight, ${A.jLK.name} on frame 1`, short: `Fly ${A.jLK.name}`, kind: 'flyhi', via: 'tjf', move: 'jLK', first: -20, timing: 'measured',
      timingWhy: `The flight on frame -20, a button on -12 that ends its take-off, and the ${A.jLK.name} on -4.`, desc: 'The same flight with his faster air normal.' });
  }
  // Cable's jump clears the two tallest, and his j.HK meets them from behind on the way over (test_att_tune.py cable)
  if (A.slug === 'cable' && A.jHK && ['sentinel', 'blackheart'].includes(D.slug))
    add({ id: 'jx', name: `Jump over him, ${A.jHK.name}, cross-up`, short: `X ${A.jHK.name}`, kind: 'tjx', via: 'tjx', move: 'jHK', first: -28, timing: 'measured',
      timingWhy: `The jump forward on frame -28, the ${A.jHK.name} on -11.`,
      desc: `A plain forward jump from where his sweep leaves them carries ${an} over ${D.name} and more than 14 dots behind before frame 1; the ${A.jHK.name} reaches his head from there. Only ${D.name}'s height makes it possible.` });
  // Storm's Lightning Attack out of a forward jump: a dive down-forward (measured on every defender: test_att_tune.py storm)
  if (A.slug === 'storm' && ex.la?.m) {
    add({ id: 'la', name: 'Lightning Attack on frame 1', short: 'L. Attack', kind: 'dive', via: 'tjf', move: 'la', first: -27, timing: 'measured',
      timingWhy: 'A forward jump on frame -27, then ↘ + HP + LK on -16. The dive starts 10 frames after the press and falls about 17 units a frame.',
      desc: `Jump forward and dive on ${D.name} with Lightning Attack. It is guarded high or low, and a guard takes chip damage. Off a guard Storm bounces up and away.` });
  }
  // the double jump
  if (DOUBLE_JUMP[A.slug] && air && ji) {
    const dj = ex.dj?.m, n = dj?.total ?? null;
    if (n == null) lacks.push({ id: 'dj', name: 'Double jump', kind: 'dj', why: 'the double jump\'s animation isn\'t in the data' });
    else {
      const first = 1 - (A.preJump + ji.k - 1) - n;
      add({ id: 'dj', name: `Double jump, ${air.name}`, short: `DJ ${air.name}`, kind: 'dj', via: 'tjf', move: air === A.jHK ? 'jHK' : 'jLK', first, timing: 'inferred',
        timingWhy: `The jump-in's ${A.preJump + ji.k - 1} frames, and the second jump adds its ${n}-frame animation (assumed to add as much air time): the input is on frame ${first}.`, assumed: ['the second jump adds its animation\'s length of air time'],
        desc: `Jump, ↑ again in the air, and ${air.name} on frame 1: the second jump changes the arc the defender sees, but on frame 1 it is a jump-in.` });
    }
  }
  // the teleport behind, and the low
  if (TELES[A.slug] && lo) {
    const t = ex.tele?.m;
    if (!t) lacks.push({ id: 'tele', name: TELES[A.slug], kind: 'tele', why: `${TELES[A.slug]}: its animation isn't in the data` });
    else {
      const first = 1 - t.total - (lo.startup - 1);
      add({ id: 'tele', name: `${TELES[A.slug]} behind, ${lo.name}`, short: `Tele ${lo.name}`, kind: 'tele', move: 'low', first, timing: 'data',
        timingWhy: `${TELES[A.slug]} lasts ${t.total} frames (its animation${t.multi ? 's, several: inferred' : ''}), then the ${lo.name} needs ${lo.startup}: the input is on frame ${first}. Where it ends (behind him) is assumed.`, assumed: [`${TELES[A.slug]} ends more than 14 dots behind him, in reach of the ${lo.name}`],
        desc: `${TELES[A.slug]} to end more than 14 dots behind him before his frame 1, then ${lo.name}: he turns to face ${an} as he gets up, so every held direction means its mirror.` });
    }
  }
  // through him: the push is off (push_ng_timer) while these move, so they end behind him; an attack
  // that passes through hits on frame 1 as a meaty mid with its own boxes
  if (PASS_CROSS[A.slug] && lo) {
    const t = ex.cross?.m, nm = PASS_CROSS[A.slug];
    if (!t) lacks.push({ id: 'cross', name: nm, kind: 'tele', why: `${nm}: its animation isn't in the data` });
    else {
      const first = 1 - t.total - (lo.startup - 1);
      add({ id: 'cross', name: `${nm} through him, ${lo.name}`, short: `${nm.split(' ')[0]} ${lo.name}`, kind: 'tele', move: 'low', first, timing: 'data',
        timingWhy: `${nm} lasts ${t.total} frames (its animation), then the ${lo.name} needs ${lo.startup}: the input is on frame ${first}. The push is off while it moves (push_ng_timer, the move code), so it can end behind him.`,
        assumed: [`${nm} carries him more than 14 dots past him from the meaty spacing (its speed is in the move code)`],
        desc: `${nm} through him before his frame 1 (the push is off while it moves), then ${lo.name} from behind: he turns as he gets up, so every held direction means its mirror.` });
    }
  }
  if (PASS_ATTACK[A.slug]) {
    const p = ex.pass?.m, nm = PASS_ATTACK[A.slug];
    if (!p || !p.hit.length) lacks.push({ id: 'pass', name: nm, kind: 'mid', why: `${nm}: no hit box of its own in the data` });
    else has.push({ id: 'pass', name: `${nm} through him`, short: nm.split(' ').map(w => w[0]).join(''), kind: 'mid', via: 'shk', swapIn: { sHK: p }, move: 'pass', first: null, timing: 'unknown', after: kds[0],
      timingWhy: `${nm}: active ${p.startup} frames after the input; how fast it travels is the move code's table (e.g. berserk_spd), not the disc data, so the frame it must start on isn't known.`,
      assumed: [`it reaches him on frame 1 from the knockdown's range`, 'on frame 1 it is judged as a meaty mid with its own hit boxes'],
      desc: `${nm}: the push is off while it travels (push_ng_timer), so it goes through him. Judged as a mid on frame 1; if it whiffs (a jump, an invincible reversal) it carries ${an} through and ends behind him.` });
  }
  // the command grabs
  for (const [k, nm] of (GRABS[A.slug] ?? []).entries()) {
    const g = ex[`grab${k}`]?.m;
    if (!g) { lacks.push({ id: `grab${k}`, name: nm, kind: 'grab', why: `${nm}: ${ex[`grab${k}`]?.why ?? 'not in the data'}` }); continue; }
    const at = grabAt(g), st = A.kd?.starts.meaty ?? null, first = st != null ? Math.min(st - 3, 2 - at) : 2 - at;
    add({ id: `grab${k}`, name: `${nm} on frame 1`, short: nm.split(' (')[0].split(' ').map(w => w[0]).join('').toUpperCase(), kind: 'grab', move: `grab${k}`, first, timing: 'inferred',
      timingWhy: `${g.startup ? `Its catch box is out ${at} frames after the input (the disc data)` : `Its catch is checked as its ${g.total}-frame start animation ends, on its ${at}th frame (inferred: the data has no box for it; the move code's catch state follows the start)`}, so it is pressed on frame ${2 - at}; ${an} first has to walk from the meaty spacing into its reach, about 3 frames after the meaty's start${st != null ? ` (${st}, measured)` : ''}: frame ${first}.`,
      assumed: [...(g.startup ? [] : [`the catch on the frame after its ${g.total}-frame start animation (no catch box in the data)`]), 'about 3 frames of walk from the meaty spacing into its reach'],
      desc: `${nm}, a command grab: it takes him on frame 1. The get-up's normal-throw protection (nml_catch_ng_timer, 3 frames) is for throws through catch_ck only; a special catch is refused only while he is invincible (dm_flag), which ends with the get-up (inferred from the code).` });
  }
  // the air command normals and air specials (ownsets.json air*): an instant overhead the plain air
  // normals miss, and the dives, drills and drops, each on frame 1
  const airs = Object.entries(ex).filter(([k, v]) => k.startsWith('air') && v.m && v.hit0?.length) as [string, Extra & { m: MoveInfo; hit0: Box[] }][];
  // the instant overhead: the command normal whose first boxes reach lowest on its first active frame,
  // pressed on the first air frame of a jump straight up (allchars' rule for the six plain normals)
  if (A.preJump && jumpHeight(A.id, 1) != null) {
    const low = (m: MoveInfo, hit0: Box[]) => (jumpHeight(A.id, m.startup) ?? Infinity) + Math.min(...hit0.map(b => b.lo));
    const cands = airs.filter(([, v]) => v.sec === 'Command normals' && v.m.guard === 'overhead').sort((x, y) => low(x[1].m, x[1].hit0) - low(y[1].m, y[1].hit0));
    const best = cands[0], plain = A.ioh ? (A.ioh.h + Math.min(...A.ioh.hit0.map(b => b.lo))) : Infinity;
    if (best && low(best[1].m, best[1].hit0) < plain) {
      const [, v] = best, at = v.m.startup, h = jumpHeight(A.id, at)!;
      const A2: Profile = { ...A, ioh: { m: v.m, at, h, hit0: v.hit0 } };
      const why = optionsOf(A2, D).lacks.find(l => l.id === 'ioh')?.why;
      const first = 2 - A.preJump - at;
      if (why) lacks.push({ id: 'ioh2', name: `Instant overhead: ${v.name}`, kind: 'ioh2', why });
      else add({ id: 'ioh2', name: `Instant overhead: ${v.name}`, short: `Inst. ${v.name.replace(/^Jumping /, 'j.').replace(/ \(.*\)$/, '').replace(/ \+ /g, '+')}`, kind: 'ioh2', via: 'ioh', swapIn: { ioh: A2.ioh }, first, timing: 'assumed',
        assumed: ['the command normal can be pressed on the first air frame (a minimum height for it would be in the move code, not the disc data)', ...(v.m.startup <= 2 ? [`its first hit box is on its ${v.m.startup === 1 ? 'first' : 'second'} frame in the data: worth a check`] : [])],
        timingWhy: `Jump straight up (${A.preJump} pre-jump frames) and ${v.name} (${v.input}) on the first air frame: active ${at} frames into the jump, its hit box ${Math.round(h + Math.min(...v.hit0.map(b => b.lo)))} dots up, lower than any plain air normal's. The jump starts on frame ${first}.`,
        desc: `An instant overhead with a command normal: ${v.name} pressed the moment ${an} leaves the ground, guarded overhead.` });
    }
  }
  // the dives, drills and drops: on frame 1 they are an air attack in front, judged as the jump-in. How
  // they travel is set by their move code, not the disc data: along the plain jump's fall they give a
  // bound (a dive that falls faster comes sooner)
  // one per stick direction (the variant that reaches him soonest), and the air specials that dive
  const pick = new Map<string, [string, Extra & { m: MoveInfo; hit0: Box[] }]>();
  for (const [k, v] of airs) {
    const key = v.sec === 'Command normals' ? (v.input ?? '').charAt(0) : DIVE_SPECIALS.includes(v.name) ? v.name : null;
    if (!key) continue;
    const j = jumpInAt(A, D, v.m), had = pick.get(key), hj = had ? jumpInAt(A, D, had[1].m) : null;
    if (!had || (j && (!hj || j.k < hj.k || (j.k === hj.k && v.m.startup < had[1].m.startup)))) pick.set(key, [k, v]);
  }
  for (const [k, v] of pick.values()) {
    const j = jumpInAt(A, D, v.m), nm = v.name.replace(/^Jumping /, 'j.');
    if (!j) { lacks.push({ id: k, name: nm, kind: 'dive', why: `its hit boxes don't come down to ${D.name}'s standing top on the jump's fall` }); continue; }
    const bound = 2 - A.preJump - j.k, fits = kds.some(x => x.free <= bound);
    if (!fits && kds.length && ALONG_JUMP[A.slug]?.includes(k)) {
      lacks.push({ id: k, name: `${nm} out of a jump`, kind: 'dive', why: `n/a: it carries on along the jump's own arc (measured), so the jump would have to start on frame ${bound}: ${tooLate(bound)}.${A.slug === 'magneto' ? ' Out of his tri-jump it fits: that is the TJ front column.' : ''}` });
      continue;
    }
    const short = nm.replace(/ \(.*\)$/, '').replace(/ \+ /g, '+').replace(/ in the air$| \(air\)$/, '');
    const o: OwnOpt = { id: k, name: `${nm} on frame 1`, short: short.length > 14 ? short.split(' ').map(w => w[0]).join('') : short, kind: 'dive', via: 'tjf', move: k,
      first: fits ? bound : null, timing: fits ? 'assumed' : 'unknown',
      timingWhy: `${v.name} (${v.input}), active ${v.m.startup} frames after the press. Along the plain jump's fall its hit box first reaches ${D.name}'s standing top ${j.k} frames into the air, a jump on frame ${bound}; ${fits ? 'the knockdown gives that time' : `the knockdown doesn't give that (${kds.map(x => `free on ${x.free}`).join(', ') || 'no knockdown measured'}), so it fits only if the move falls faster than the jump`}. Its own travel is set by its move code, not the disc data.`,
      assumed: ['the move falls along the plain jump\'s arc (its own speed is in the move code)', 'a forward jump from the meaty spacing carries him over the defender\'s front'],
      desc: A.slug === 'iron_man' ? `Super jump straight up, air dash ↓, and ${nm} as he drops, timed to hit on frame 1 (${v.m.guard ?? 'guard unknown'}).`
        : `${v.name}: jump and ${(v.input ?? '').replace(/ \(in the air\)/, '')}, timed to hit on frame 1 (${v.m.guard ?? 'guard unknown'}).` };
    if (fits) add(o); else has.push({ ...o, after: kds[0] });
  }
  // the forward air dash (pl_air_dash_ck only): jump, dash, the air normal on frame 1
  if (A.airDash === 'fwd' && air) {
    const dsh = ex.adash?.m, T = ADASH_AT, h = jumpHeight(A.id, T);
    const lo = air.hit.length ? Math.min(...air.hit.map(b => b.lo)) : null, top = D.stand.length ? Math.max(...D.stand.map(b => b.hi)) : null;
    if (!dsh || h == null || lo == null || top == null) lacks.push({ id: 'adj', name: 'Forward air dash', kind: 'adj', why: !dsh ? 'its air dash isn\'t in the move list' : 'no jump speed or boxes in the data' });
    else if (h + lo > top) lacks.push({ id: 'adj', name: `Forward air dash, ${air.name}`, kind: 'adj', why: `the dash is about ${Math.round(h)} dots up ${T} frames into the jump: the ${air.name}'s hit box bottom (${Math.round(h + lo)}) stays above ${D.name}'s standing top (${Math.round(top)})` });
    else {
      const first = 2 - A.preJump - T - air.startup;
      add({ id: 'adj', name: `Forward air dash, ${air.name}`, short: `AD ${air.name}`, kind: 'adj', via: 'tjf', move: air === A.jHK ? 'jHK' : 'jLK', first, timing: 'assumed',
        timingWhy: `Jump (${A.preJump} pre-jump frames), air dash forward ${T} frames into the jump, about ${Math.round(h)} dots up, and the ${air.name} (${air.startup}) the frame after: its hit box bottom (${Math.round(h + lo)}) reaches ${D.name}'s standing top (${Math.round(top)}). The jump starts on frame ${first}.`,
        assumed: [`the air dash comes out ${T} frames into the jump (measured for Magneto's and Storm's super jumps only)`, 'the air normal can be pressed the frame after the dash', 'the dash keeps his height'],
        desc: `Jump, air dash forward (→ → or 2P in the air), and ${air.name} on frame 1: the forward dash covers the distance a plain jump can't.` });
    }
  }
  // the projectile meaty
  if (PROJ[A.slug]) {
    const p = ex.proj?.m, low = p?.guard ? p.guard === 'low' : !!PROJ[A.slug].low;
    has.push({ id: 'proj', name: `${PROJ[A.slug].name} meaty`, short: PROJ[A.slug].name.split(' (')[0], kind: 'proj', move: 'proj', first: null, timing: 'unknown',
      timingWhy: A.slug === 'magneto' ? 'The beam\'s boxes are on another piece, out 5 frames after the press and growing: from about 150 dots it is pressed so that they are on a standing and a crouching guard on frame 1, as his sweep leaves time for.'
        : 'The projectile is an effect: when it leaves and how fast it travels aren\'t in the data, so the frame it must be fired on isn\'t known. Assumed possible from the knockdown\'s range; the column stays until measured.',
      desc: A.slug === 'iron_man' ? `${PROJ[A.slug].name} fired from where his sweep leaves them, to reach him on frame 1 (guarded high or low).` : `${PROJ[A.slug].name} ${A.slug === 'cable' ? 'timed' : 'fired from range'} to reach him on frame 1 (${low ? 'a low' : 'guarded high or low'}); ${an} ${A.slug === 'cable' ? 'fires it from where his sweep leaves them, 130 units apart' : 'recovers far away'}.`, after: kds[0] });
  }
  // the generic ones first, in allchars' order, then the new ones before the bad options
  const bad = (o: OwnOpt) => !!o.bad;
  return { has: [...has.filter(o => !bad(o)), ...has.filter(bad)], lacks, kds };
}

/** Magneto's own setups as Flycast played them (tests/autotest/pair_own_measured.py) */
const OWN_MEASURED = OWNM as unknown as Record<string, Record<string, 1 | { side: Side; short: string; title: string; ev: Ev }>>;
const MAGNETO = 0x2C;
/** every other cell of his against every defender, the raw tag's row among them, as Flycast played them
 *  (tests/autotest/cast_measured.py): 1 where it came out as judged, else its verdict */
const CAST_MEASURED = CASTM as unknown as typeof OWN_MEASURED;
/** an attacker's cells from his real knockdown (tests/autotest/att_measured.py), in docs/wakeup/<attacker>_cells.js:
 *  loadAttCells brings them in before his matrix is made. Magneto against Ryu keeps his own page's recordings, but for
 *  the EM Disruptor, a column of these setups only; the two tables above stand in where the file isn't there */
/** what a played raw tag's words add: the rule of the press, and when he is safe, unless he was hit before it started */
const tagWhy = (rule: string, v: { title: string }, dn: string) => /before the tag can start/.test(v.title) ? [rule] : [rule, tagSafe(dn, /armour takes the hit/i.test(v.title))];
type AttCells = typeof OWN_MEASURED;
declare global { interface Window { MVC2_ATT?: Record<string, AttCells> } }
export async function loadAttCells(slug: string) { if (!window.MVC2_ATT?.[slug]) await loadScript(`wakeup/${slug}_cells.js`); }
const attCells = (A: string, D: string, a: string) => A === 'magneto' && D === 'ryu' && a !== 'proj' ? undefined : (globalThis as { window?: Window }).window?.MVC2_ATT?.[A]?.[D];
/** (the tests' setups are made from the rules alone: pair_own_setups.ts) */
const noOwnMeasured = () => !!(globalThis as { MVC2_NO_OWN_MEASURED?: boolean }).MVC2_NO_OWN_MEASURED;

/* ---------- the judge ---------- */
const relabel = (c: Cell, o: OwnOpt): Cell => ({ ...c, a: o.id });
/** judgeAll with this setup's move in place, through allchars' own matrix (matrixOf), whose cells
 *  carry the armour and the follow-up rules. Its option filter is passed: the timing is this
 *  module's (kd: null), and the jump-in's situation is the tri-jump's in front (airDash '8way') */
function viaMatrix(o: OwnOpt, A: Profile, D: Profile, psy: MoveInfo | null, X: Extras | null): Cell[] {
  let A2: Profile = { ...A, kd: null, airDash: '8way', ...(o.swapIn ?? {}) };
  if (o.kind === 'ji' || o.kind === 'flyhi' || o.kind === 'dj' || o.kind === 'adj') A2 = swap(A2, 'jLK', o.move === 'jHK' ? A.jHK : A.jLK);
  if (o.kind === 'dive') A2 = swap(A2, 'jLK', X?.[A.slug]?.[o.move!]?.m ?? null);
  return matrixOf(A2, D, psy).cells;
}
function viaGeneric(o: OwnOpt, d: string, tr: boolean, A: Profile, D: Profile, psy: MoveInfo | null, cells: Cell[]): Cell {
  const A2: Profile = { ...A, ...(o.swapIn ?? {}) };
  const c = cells.find(x => x.a === o.via && x.d === d && x.tr === tr) ?? judgeAll(o.via!, d, tr, A2, D, psy, pairOf(A2, D, psy));
  return relabel(c, o);
}
const W = (an: string, dn: string) => ({
  grab: `A command grab is no attack for the guard: ${dn}'s guard, push block or jab don't stop it, and its catch is checked in the fighters' moves, before the frame's hits (play_move).`,
  grabPre: `The jump's ${'pre-jump'} frames are on the ground (act_jump keeps STANCE_STAND), so a grab on frame 1 takes a jump that has only just started.`,
  noTech: 'A command grab can\'t be teched: pl_catch_escape is armed by the normal throw (catch_ck) only (inferred).',
  turn: `${an} is more than 14 dots behind before ${dn}'s frame 1: ${dn} turns to face him as the get-up ends (pl_turn_ck), and every held direction means its mirror (measured with Ryu against Magneto's tri-jump).`,
  proj: `A projectile is an attack of ${an}'s side: ${dn} guards it once it is out (proximity guard).`,
});
/** the rules for the setups judgeAll has no situation for */
function judgeOwn(o: OwnOpt, d: string, tr: boolean, A: Profile, D: Profile, psy: MoveInfo | null, X: Extras | null): Cell {
  const an = A.name, dn = D.name, w = W(an, dn), uses: string[] = [];
  const V = (side: Side, short: string, title: string, why: string[], ev: Ev, basis: Basis = 'inferred'): Cell => ({ a: o.id, d, tr, side, short, title, why, ev, basis, uses });
  const rev = D.rev, revOn = !!rev && (tr || isCharge(rev.input) || isTwoButton(rev.input));
  if (d === 'roll') return relabel(judgeAll('meaty', 'roll', tr, A, D, psy, pairOf(A, D, psy)), o);
  if (d === 'tag') return tagCellOf(judgeOwn(o, 'xg', false, A, D, psy, X), o.id, tr, A, D, o.kind === 'psy' || o.kind === 'dashpsy');
  switch (o.kind) {
    case 'grab': {
      const g = X?.[A.slug]?.[o.move!]?.m;
      uses.push(`${o.name}: catch out ${g?.startup ?? '?'} frames after the input (disc data)`);
      if (d === 'srk' && revOn && rev) {
        uses.push(`${rev.name}: no hurt or throw box on frames 1–${rev.m.inv}`);
        if (rev.m.inv >= 1) return V('R', 'reversal', `${rev.name} can't be grabbed`, [tr ? 'True Reversals starts it on frame 1.' : 'A charge or two-button special comes out on frame 1.', `It has no box a grab takes hold of on frames 1–${rev.m.inv}: the grab finds nothing and ${an} is left in its recovery.`], { k: 'hitM', at: rev.m.startup, by: 'rev' });
      }
      if (d === 'srk') return V('M', 'grabbed', `No reversal yet: grabbed on frame 1`, [`The earliest special without True Reversals is frame 2 (sp_ok_ck refuses N_GET_UP); the grab takes him on 1.`, w.grab], { k: 'thrR', at: 1 });
      if (d === 'nj' || d === 'fj' || d === 'ub') return V('M', 'grabbed', 'Grabbed in the pre-jump', [w.grabPre, w.grab], { k: 'thrR', at: 1 });
      if (d === 'tech') return V('M', 'grabbed', 'Grabbed: a command grab can\'t be teched', [w.noTech, w.grab], { k: 'thrR', at: 1 });
      if (D.slug === 'sentinel' || ARMOUR[D.id]) uses.push(`${dn}'s armour takes hits, not throws (armor_ck runs in pl_damage)`);
      return V('M', 'grabbed', 'Grabbed on frame 1', [w.grab], { k: 'thrR', at: 1 });
    }
    case 'tele': {
      // a ground low from behind, on frame 1; the defender has turned
      const lo = A.low!, P = pairOf(A, D, psy);
      uses.push(`${lo.name} (${lo.guard}) reaches ${dn}: standing ${P.low.s}, crouching ${P.low.c}`, `that ${o.id === 'cross' ? PASS_CROSS[A.slug] : 'the teleport'} ends more than 14 dots behind (assumed)`);
      const low = lo.guard === 'low';
      switch (d) {
        case 'sg': return V('M', 'hit', 'Turned round: ← points at him', [w.turn, `After the turn ${dn}'s ← is toward ${an}: no guard, and the ${lo.name} hits.`], { k: 'hitR', at: 1, how: 'lo', by: 'att' });
        case 'cg': return V('M', 'hit', 'Turned round: ↙ points at him', [w.turn, `After the turn ↙ is down-toward: a crouch, not a guard.`], { k: 'hitR', at: 1, how: 'cr', by: 'att' });
        case 'xg': return low ? V('M', 'hit', '→ guards, but standing: the low hits', [w.turn, 'After the turn → is back: a standing guard, and a low beats it.'], { k: 'hitR', at: 1, how: 'lo', by: 'att' })
          : V('N', 'block', '→ guards the cross-up', [w.turn, 'After the turn → is back: a standing guard, which blocks a mid.'], { k: 'blk', at: 1, from: 1, crouch: false, by: 'att' });
        case 'ub': return low ? V('N', 'escapes', '↖ is up-forward after the turn: he jumps over the low', [w.turn, '↖ holds no back after the turn, so he jumps, and the jump\'s hurt box doesn\'t reach the floor.'], { k: 'esc' })
          : V('M', 'hit', '↖ is up-forward after the turn: the mid hits the jump start', [w.turn], { k: 'hitR', at: 1, how: 'hi', by: 'att' });
        case 'nj': return low ? V('N', 'escapes', 'The low passes under the jump', [w.turn, 'Up holds no back either way: the jump starts on frame 1, low-proof.'], { k: 'esc' }) : V('M', 'hit', 'The mid hits the jump start', [w.turn], { k: 'hitR', at: 1, how: 'hi', by: 'att' });
        case 'fj': return low ? V('M', 'hit', '↗ is up-back after the turn: a standing guard, and the low hits', [w.turn, 'With the low out, the guard check comes first (pl_stand_ret): he stands guarding, and a low beats a standing guard (as Ryu against the cross-up, measured).'], { k: 'hitR', at: 1, how: 'lo', by: 'att' })
          : V('N', 'block', '↗ is up-back after the turn: he blocks', [w.turn], { k: 'blk', at: 1, from: 1, crouch: false, by: 'att' });
        case 'tech': return low ? V('M', 'hit', '→ is back after the turn: stands guarding, the low hits', [w.turn], { k: 'hitR', at: 1, how: 'lo', by: 'att' }) : V('N', 'block', '→ is back after the turn: blocks', [w.turn], { k: 'blk', at: 1, from: 1, crouch: false, by: 'att' });
        case 'pb': return V('M', 'hit', '↙ is down-forward after the turn: no guard', [w.turn, 'He crouches; nothing was blocked, so LP+HP is a crouching normal from frame 3, and the low is active on 1.'], { k: 'hitR', at: 1, how: 'cr', by: 'att' });
        case 'mash': { const c = relabel(judgeAll('meaty', 'mash', tr, A, D, psy, P), o); return { ...c, why: [w.turn, ...c.why], basis: 'inferred' }; }
        case 'srk': {
          if (revOn) { const c = relabel(judgeAll('meaty', 'srk', tr, A, D, psy, P), o); return { ...c, why: [w.turn, `${rev!.name} comes out toward ${an}, behind (measured with Ryu's Shoryuken against the cross-up).`, ...c.why], basis: 'inferred' }; }
          return V('N', 'block', 'No reversal; ↘ is a crouching guard after the turn', [w.turn, `Without True Reversals the special is refused in the get-up and ${dn} stands holding the motion's last direction, ↘; turned, it reads as ↙: he blocks the ${lo.name} (as Ryu against the cross-up blade, measured).`], { k: 'blk', at: 1, from: 1, crouch: true, by: 'att' });
        }
      }
      break;
    }
    case 'proj': {
      const p = X?.[A.slug]?.proj?.m, low = p?.guard ? p.guard === 'low' : !!PROJ[A.slug]?.low;
      uses.push(`${o.name}: ${p?.guard ? `guarded ${p.guard} (its hit data)` : low ? 'a low (assumed)' : 'guarded high or low (assumed)'}`, 'when it reaches him: not in the data');
      const far = `${an} fired it from range and recovers far away: neither side reaches the other in time (inferred).`;
      switch (d) {
        case 'sg': return low ? V('M', 'hit', 'The low projectile hits a standing guard', [w.proj, 'A low is only blocked crouching.'], { k: 'hitR', at: 1, how: 'lo', by: 'att' }) : V('N', 'block', 'Blocked standing', [w.proj, far], { k: 'blk', at: 1, from: 1, crouch: false, by: 'att' });
        case 'cg': return V('N', 'block', 'Blocked crouching', [w.proj, far], { k: 'blk', at: 1, from: 1, crouch: true, by: 'att' });
        case 'xg': case 'tech': return V('M', 'hit', 'Holding → is no guard', [w.proj, 'Holding toward the projectile walks into it.'], { k: 'hitR', at: 1, how: 'hi', by: 'att' });
        case 'ub': return low ? V('M', 'hit', 'Guards standing: the low hits', ['With an attack out ↖ is a standing guard (pl_stand_ret checks guard first).'], { k: 'hitR', at: 1, how: 'lo', by: 'att' }) : V('N', 'block', 'Guards standing', ['With an attack out ↖ is a standing guard.', far], { k: 'blk', at: 1, from: 1, crouch: false, by: 'att' });
        case 'nj': case 'fj': return low ? V('N', 'escapes', 'The low projectile passes under the jump', ['The jump\'s hurt box doesn\'t reach the floor from frame 1.', far], { k: 'esc' })
          : V('M', 'hit', 'It hits the jump start', ['On the pre-jump frames the jump\'s hurt box (30 dots up and more, Ryu\'s) is at a standing projectile\'s height (assumed).'], { k: 'hitR', at: 1, how: 'hi', by: 'att' });
        case 'pb': return V('N', 'push', 'Blocks and push-blocks; nothing to push', [w.proj, 'The push block moves the fighter whose attack was blocked (dm_at_w), who is already far away.', far], { k: 'blk', at: 1, from: 1, crouch: true, by: 'att', pb: true });
        case 'mash': return V('M', 'hit', 'The projectile is active first', ['Normals aren\'t held over the get-up; the jab is active on its own start-up frame, after frame 1.'], { k: 'hitR', at: 1, how: 'cr', by: 'att' });
        case 'srk': {
          if (!revOn || !rev) return V('M', 'hit', 'No reversal: it hits', ['In the original game the special starts on frame 2 at the earliest, standing holding ↘: no guard.'], { k: 'hitR', at: 1, how: 'cr', by: 'att' });
          uses.push(`${rev.name}: invincible on 1–${rev.m.inv}`);
          if (rev.m.inv < 2) return V('M', 'hit', `${rev.name} is hit as it starts`, ['Its invincibility is over before the projectile has passed (assumed: a projectile stays active several frames).'], { k: 'hitR', at: 2, how: 'cr', by: 'att' });
          return V('N', 'whiffs', `${rev.name} goes through and hits nothing`, [`No hurt box on frames 1–${rev.m.inv}: it passes through the projectile, but ${an} is far away.`, far], { k: 'none' });
        }
      }
      break;
    }
  }
  return V('N', '?', 'Not worked out', [], { k: 'none' });
}

/** the roll row after a knockdown with no roll: he rises as usual and stands on frame 1 holding
 *  nothing, so every setup lands as on a fighter who does nothing (engine.ts, measured after the slam) */
function noRoll(o: OwnOpt, A: Profile, D: Profile, xg: Cell | undefined, basis: Basis, kd: string): Cell {
  const why = [`No roll after the ${kd}: the roll is taken only as he lands from the knockdown (dm_buttobi_down, dm_slam_down), so entered while he lies there the input does nothing. ${D.name} rises as usual and stands on frame 1 holding nothing${basis === 'measured' ? ' (measured with Ryu after Magneto\'s slam)' : ' (inferred from the code; measured only after Magneto\'s slam)'}.`];
  const base = { a: o.id, d: 'roll', tr: false, rises: true, why, basis, uses: [] as string[] };
  if (o.kind === 'bait') return { ...base, side: 'N', short: '—', title: 'Nothing happens', ev: { k: 'none' } };
  if (o.kind === 'thr4') return { ...base, side: 'M', short: 'thrown', title: 'No roll: thrown on frame 4', ev: { k: 'thrR', at: 4 } };
  if (o.kind === 'grab') return { ...base, side: 'M', short: 'grabbed', title: 'No roll: grabbed on frame 1', ev: { k: 'thrR', at: 1 }, basis: 'inferred' };
  const at = xg && (xg.ev.k === 'hitR' || xg.ev.k === 'thrR') ? xg.ev.at : o.kind === 'late' && A.low ? 5 + A.low.startup - 1 : o.kind === 'psy' || o.kind === 'dashpsy' ? 2 : 1;
  return { ...base, side: 'M', short: 'hit', title: 'No roll: the setup hits', ev: { k: 'hitR', at, how: 'hi', by: o.kind === 'psy' || o.kind === 'dashpsy' ? 'psy' : 'att' }, basis: o.timing === 'unknown' ? 'inferred' : basis };
}
export interface OwnMatrix {
  attacker: string; defender: string; attacks: OwnOpt[]; lacks: OwnLack[]; defences: Opt[]; cells: Cell[];
  kds: Kd[]; notCovered: string[];
}
/** every attacker's own matrix against one defender: True Reversals off for every row, and on for
 *  the reversal row */
export function ownMatrixOf(A: Profile, D: Profile, psy: MoveInfo | null, X: Extras | null, measured?: Measured | null): OwnMatrix {
  const { has, lacks, kds } = ownOptionsOf(A, D, X), defences = defencesOf(D), cells: Cell[] = [];
  const gen = matrixOf(A, D, psy).cells;
  const mine = measured?.[`${A.slug}|${D.slug}`];
  const via = new Map<string, Cell[]>();
  for (const o of has) if (o.via && o.via !== o.id) via.set(o.id, viaMatrix(o, A, D, psy, X));
  for (const tr of [false, true]) for (const { id: d } of defences) for (const o of has) {
    if (tr && !TR_ROWS.has(d)) continue;
    let c: Cell;
    // (a setup with a shared column's judgement is that column's, where its attack is the same one)
    if (isUp(d)) c = { ...upCell(o.via === o.id || o.move === 'low' ? o.via ?? o.id : o.id, d, A, D, cells.find(x => x.a === o.id && x.d === 'nj' && !x.tr)), a: o.id };
    else if (o.via === o.id) { const A2: Profile = { ...A, ...(o.swapIn ?? {}) }; c = gen.find(x => x.a === o.id && x.d === d && x.tr === tr) ?? relabel(judgeAll(o.id, d, tr, A2, D, psy, pairOf(A2, D, psy)), o); }
    else if (o.via) c = viaGeneric(o, d, tr, A, D, psy, via.get(o.id)!);
    else { c = judgeOwn(o, d, tr, A, D, psy, X); if (o.kind === 'proj') c = armoured(c, A, D, psy, X?.[A.slug]?.proj?.m); }
    // a setup reusing a generic column with the same move ends in the same frame-1 situation: the
    // measured cell (wakeup_measured.json) carries over, and says so
    if (o.via && (o.via === o.id || (o.kind === 'flylo' && o.move === 'low'))) {
      const x = mine?.[`${o.via}|${d}|${tr ? 1 : 0}`];
      if (x) {
        const why = (x.ev as { why?: string }).why;
        c = { ...c, side: x.side, short: x.short, ev: x.ev, basis: x.side !== c.side ? 'measured' : c.basis,
          why: [...c.why, ...(why ? [why] : []), ...(o.via !== o.id ? [`The same frame-1 situation as the measured ${o.via} column.`] : [])] };
      }
    }
    // after a knockdown that gives no roll the input does nothing: he stands on frame 1 holding nothing
    if (d === 'roll' && o.after && NO_ROLL[o.after.name]) c = noRoll(o, A, D, cells.find(x => x.a === o.id && x.d === 'xg' && !x.tr), NO_ROLL[o.after.name], o.after.name);
    // judged as another setup's frame-1 situation: what happens before frame 1 (the approach, the
    // follow-up's landing) is carried over from the generic column, so the cell is an inference
    if (!isUp(d) && o.via && o.id !== o.via && c.basis !== 'measured') c = { ...c, basis: 'inferred', uses: [...c.uses, `judged as the ${o.via} column with this setup's move`, o.timingWhy] };
    // what the setup takes on trust is said in every cell, so nobody mistakes it for measured
    if (!isUp(d) && o.assumed?.length && c.basis !== 'measured') c = { ...c, basis: 'inferred', why: [...c.why, `Assumed, not measured: ${o.assumed.join('; ')}.`] };
    // played in Flycast (own_measured.json, from the traces): 1 where it came out as judged, else its verdict
    const q = !noOwnMeasured() ? attCells(A.slug, D.slug, o.id)?.[`${o.id}|${d}|${tr ? 1 : 0}`] : undefined;
    const t = A.id === MAGNETO && !q && !noOwnMeasured() ? OWN_MEASURED[D.slug]?.[`${o.id}|${d}|${tr ? 1 : 0}`] : undefined;
    // (every other cell of his: cast_measured.json, from the same traces and the tests' own checks)
    const p = A.id === MAGNETO && !q && !t && !noOwnMeasured() ? CAST_MEASURED[D.slug]?.[`${o.id}|${d}|${tr ? 1 : 0}`] : undefined;
    if (q === 1) c = { ...c, basis: 'measured', why: c.why.filter(w => !w.startsWith('Assumed, not measured')) };
    else if (q) c = { ...c, ...q, basis: 'measured', why: [`Played in Flycast: ${q.title.charAt(0).toLowerCase()}${q.title.slice(1)}.`, ...(d === 'tag' ? tagWhy(c.why[0], q, D.name) : [])] };
    if (p === 1) c = { ...c, basis: 'measured' };
    else if (p) c = { ...c, ...p, basis: 'measured', why: [`Played in Flycast: ${p.title.charAt(0).toLowerCase()}${p.title.slice(1)}.`, ...(d === 'tag' ? tagWhy(c.why[0], p, D.name) : [])] };
    if (t === 1) c = { ...c, basis: 'measured', why: c.why.filter(w => !w.startsWith('Assumed, not measured')) };
    else if (t) c = { ...c, ...t, basis: 'measured', why: [t.ev.k === 'none' ? `Played in Flycast: the ${o.name} meets nothing.` : `Played in Flycast: ${t.title.toLowerCase()}.`] };
    cells.push(c);
  }
  // a setup played in every row rests on no assumption (the roll isn't played after a sweep: he rolls before the attacker recovers)
  const played = (o: OwnOpt) => cells.every(c => c.a !== o.id || c.basis === 'measured' || isUp(c.d) || (c.d === 'roll' && !!attCells(A.slug, D.slug, o.id)));
  // Psylocke has no assist of her own here
  const psyNa = A.id === PSYLOCKE ? ['Psylocke can\'t call herself'] : [];
  return { attacker: A.slug, defender: D.slug, attacks: has.map(o => o.assumed?.length && played(o) ? { ...o, assumed: undefined } : o), lacks, defences, cells, kds, notCovered: [...(NOT_COVERED[A.slug] ?? []), ...psyNa] };
}

/** the side and the count of each, for a matrix: TR off, plus the TR reversal row */
export function tallyOf(m: OwnMatrix) {
  // unk: cells of a setup whose timing is unknown (a projectile, a dive's own speed): what happens if it
  // lands on frame 1, counted apart from the setups known to fit
  const t = { M: 0, R: 0, N: 0, na: 0, unk: 0 };
  const unknown = new Set(m.attacks.filter(a => a.timing === 'unknown').map(a => a.id));
  for (const c of m.cells) { if (c.short === PENDING) continue; if (c.short === 'n/a') t.na++; else if (unknown.has(c.a)) t.unk++; else t[c.side]++; }
  t.na += m.lacks.length * m.defences.length;
  return t;
}
export { jumpHeight };

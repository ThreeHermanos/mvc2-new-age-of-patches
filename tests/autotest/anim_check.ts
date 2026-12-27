/* Checks that every scene of the wake-up explorer (Magneto vs Ryu) plays the moves its options
   name: in each step, each side's attack animations must be the option's own (its first move,
   then only what the option chains or follows it with), and an option that attacks must show
   its move unless that side is hit or thrown first. The scenes are the explorer's own: the main
   matrix (engine.ts resolve), the measured second steps (second.ts) and the later steps
   (ThirdStep.tsx stepScene), every cell from every path that reaches it. Exits 1 on any mismatch.

     cd web && npx rolldown ../tests/autotest/anim_check.ts -o ../build/anim_check.mjs --format esm
     node ../build/anim_check.mjs              (ALL=1 lists every scene, not one line per kind)

   The animations are the game's (docs/anim_groups.js): Magneto's and Ryu's normals are groups 7
   to 12 (standing punches, standing kicks, crouching punches, crouching kicks, jumping punches,
   jumping kicks; light, medium, heavy), except where the game files them elsewhere (Ryu's j.HK,
   hit record 0x19, is 20/5; Magneto's ↓+LK, j.LK with ↓ held, is 12/3). A side still busy with the step
   before's move as a step starts goes on with it: the same animation, carried over, is not the
   new option's.
   MvC2 has no medium button (LP, HP, LK, HK): a medium is only ever a light pressed again in a
   chain, so no option may start with one. */
import type { Actor, Scene } from '../../web/src/design/Duel';
import { decisionAt } from '../../web/src/design/decision';
import { ATTACKS, DEFENCES, LAST, resolve, sceneOf, type Row } from '../../web/src/design/engine';
import { fallbackMoves, MAGNETO, RYU } from '../../web/src/design/frames';
import { secondPlan, secondScene } from '../../web/src/design/second';
import { loadedFrom } from './node_loaded';
import { hitState, mag2Name, secondState, type SecondData } from '../../web/src/design/SecondStep';
import { magName, mainNext, ryuName, startOf, stepScene, twoNext, type ThirdData } from '../../web/src/design/ThirdStep';
import W2 from '../../web/src/design/wakeup2.json';
import W3 from '../../web/src/design/wakeup3.json';

const D = W2 as unknown as SecondData, T = W3 as unknown as ThirdData, F = fallbackMoves();
// the explorer's own scenes: the character data from docs/ (engine.ts sceneOf's rules read it)
const L = await loadedFrom(new URL('../docs/', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const actor = (S: Scene, id: number) => S.actors.find(a => a.C === L.chars[id].C);

/* ---------- the moves, as the game's animations (group/index) ---------- */
type Who = 'mag' | 'ryu';
const MOVE: Record<Who, Record<string, string[]>> = {
  mag: { 's.LP': ['7/0'], 's.MP': ['7/1'], 's.HP': ['7/2'], 's.LK': ['8/0'], 's.MK': ['8/1'], 's.HK': ['8/2'],
    'cr.LP': ['9/0'], 'cr.MP': ['9/1'], 'cr.HP': ['9/2'], 'cr.LK': ['10/0'], 'cr.MK': ['10/1'], 'cr.HK': ['10/2', '10/3'],
    'j.LP': ['11/0'], 'j.MP': ['11/1'], 'j.HP': ['11/2'], 'j.LK': ['12/0'], 'j.MK': ['12/1'], 'j.HK': ['12/2'], '↓+LK': ['12/3'],
    launcher: ['20/7'], throw: ['15/0', '15/2', '15/4', '15/5', '15/7'], 'EM Disruptor': ['21/16'], snapback: ['21/22'],
    'Magnetic Shockwave': ['22/0', '22/1', '22/2'], Flight: ['26/0', '26/1'] },
  ryu: { 's.LP': ['7/0'], 's.MP': ['7/1'], 's.HP': ['7/2'], 's.LK': ['8/0'], 's.MK': ['8/1'], 's.HK': ['8/2'],
    'cr.LP': ['9/0'], 'cr.MP': ['9/1'], 'cr.HP': ['9/2'], 'cr.LK': ['10/0'], 'cr.MK': ['10/1'], 'cr.HK': ['10/2'],
    'j.LP': ['11/0'], 'j.MP': ['20/2'], 'j.HP': ['11/2'], 'j.LK': ['20/3'], 'j.MK': ['20/4'], 'j.HK': ['20/5'], '↑+HK': ['12/2'],
    'stepping punch': ['20/0'], throw: ['15/0', '15/1'], 'Shoryuken': ['21/2', '21/3'], 'Hadouken': ['21/0', '21/1'] },
};
const NAME: Record<Who, Map<string, string>> = { mag: new Map(), ryu: new Map() };
for (const w of ['mag', 'ryu'] as Who[]) for (const [n, gs] of Object.entries(MOVE[w])) for (const g of gs) NAME[w].set(g, n);
const ATTACK_GROUPS = new Set([7, 8, 9, 10, 11, 12, 15, 20, 21, 22]);
const HURT = (g: number, i: number) => (g === 13 && i !== 32 && i !== 33) || g === 16;

/** an option: the moves it may start with, what may follow (its chain, a punish it waits for),
 *  and whether it attacks at all (an option that attacks must show its move) */
/** maybe: the move may not come out at all (the fireball: Ryu still in a stun through its window) */
type Spec = { first: string[]; then?: string[]; walk?: boolean; maybe?: boolean };
const S = (first: string[], then: string[] = [], walk = false): Spec => ({ first, then, walk });
const NONE = S([]);

/* the main matrix: Magneto's setups (after a block he goes low; after the launcher's hit, the hit
   confirm, his super jump's j.HK and the air dash ↘; a whiffed answer he punishes with
   his launcher, or with the measured s.LP blast or cr.LP from where he blocked it, engine.ts) and
   Ryu's wake-ups */
const MAIN_MAG: Record<string, Spec> = {
  meaty: S(['cr.LK']), late: S(['cr.LK']), crhp: S(['cr.HP'], ['j.HK']), slp: S(['s.LP'], ['cr.LK', 'cr.MK']),
  tjf: S(['↓+LK'], ['cr.LK']), tjx: S(['j.HK'], ['cr.LK']), thr4: S(['throw', 's.HP']), thr1: S(['s.HP']),
  bait: S([], ['launcher', 'cr.LK', 's.LP', 'cr.LP']), psy: S([], ['launcher', 'cr.LK']), dashpsy: S([], ['launcher', 'cr.LK']),
};
const MAIN_RYU: Record<string, Spec> = {
  srk: S(['Shoryuken']), mash: S(['cr.LP'], ['cr.MP']), tech: S(['stepping punch', 'throw']), pb: S(['cr.HP']),
  // (pressed on frame 1 with True Reversals, the s.LK's first sprite shows for that frame, then the tag: traced)
  tag: { ...S(['s.LK']), maybe: true },
};
/* the second step (test_wakeup2.py): after a ground light the medium or heavy is chained to it;
   after a tri-jump he lands and starts with a light, the medium chained to it */
const chainedOr = (light: string, med: string, ground: boolean) => ground ? S([med]) : S([light], [med]);
function secondMag(st: string, m: string): Spec | null {
  const a = st.split('_')[0], ground = a === 'meaty' || a === 'slp';
  switch (m) {
    case 'crmk': return chainedOr('cr.LK', 'cr.MK', ground);
    case 'smk': return chainedOr('s.LK', 's.MK', ground);
    case 'crhk': return S(['cr.HK']); case 'shk': return S(['s.HK']); case 'shp': return S(['s.HP']); case 'crhp': return S(['cr.HP']);
    case 'throw': return S(['throw', 's.HP']); case 'shimmy': return NONE; case 'tj': return S(['j.LK']);
    case 'capmk': return a === 'meaty' ? S(['cr.MK']) : S(['cr.LK'], ['cr.MK']);
    case 'caphp': return S(['cr.HP']); case 'shock': return S(['Magnetic Shockwave']); case 'snap': return S(['snapback']);
    case 'em': return S(['EM Disruptor']);
    // the happy birthday's chain: cr.LK or cr.LP (or straight on from his own light: after the s.LP, ↓+LP is the cr.MP), LP again for the cr.MP, the snapback
    case 'crmpsnap': return a === 'meaty' || a === 'late' || a === 'slp' ? S(['cr.MP'], ['snapback']) : S(['cr.LK', 'cr.LP'], ['cr.MP', 'snapback']);
    // the cancel step (test_wakeup_cancel.py)
    case 'flight': return S(['Flight']); case 'none': return NONE;
    // after a hit (test_wakeup_hit.py): A1 with the chain (straight to cr.MK while his light's stun lasts); Psylocke is not Magneto's own move;
    // once her blade launches Ryu, his super jump's j.LK, or the snapback where it hit Captain too. After her own call's hit, the dash's cr.LK as Ryu lands
    case 'psy': return a === 'meaty' || a === 'late' || a === 'slp' ? S(['cr.MK'], ['j.LK', 'snapback']) : S(['cr.LK'], ['cr.MK', 'j.LK', 'snapback']);
    case 'pfu': return S(['cr.LK']);
    case 'guard': return NONE; case 'aashp': return S(['s.HP']); case 'aacrhp': return S(['cr.HP']);
    case 'landlk': return S(['cr.LK']); case 'landthr': return S(['throw', 's.HP']);
  }
  return null;
}
function secondRyu(r: string): Spec | null {
  switch (r) {
    case 'cg': case 'sg': case 'ub': case 'pb': case 'landcg': case 'jnone': return NONE;
    case 'mash': return S(['cr.LP'], ['cr.MP']); case 'thr': return S(['throw', 's.HP']); case 'srk': return S(['Shoryuken']); case 'fb': return { ...S(['Hadouken']), maybe: true };
    case 'jhk': return S(['j.HK']); case 'chicken': case 'landsrk': return S(['Shoryuken']);
  }
  return null;
}
/* the later steps (test_wakeup3.py): read from the option's own words */
function laterSpec(who: Who, label: string): Spec | null {
  const sp = laterSpec0(who, label);
  return sp && /walks in|walk-in|dash in/.test(label) ? { ...sp, walk: true } : sp;
}
function laterSpec0(who: Who, label: string): Spec | null {
  const l = label.toLowerCase();
  if (/^(crouch|stand) guard|^jump back|^wait/.test(l)) return NONE;
  if (who === 'ryu' && /^(mash )?cr\.lp/.test(l)) return S(['cr.LP'], ['cr.MP']);
  if (/^cr\.lk/.test(l) || /dash in, cr\.lk/.test(l)) return S(['cr.LK'], ['cr.MK']);
  if (/^s\.lp/.test(l)) return S(['s.LP'], ['s.MP']);
  if (/^s\.hp/.test(l)) return S(['s.HP']);
  if (/cr\.hp/.test(l)) return S(['cr.HP']);
  if (/throw/.test(l)) return S(['throw', 's.HP', 'stepping punch']);
  if (/shoryuken/.test(l)) return S(['Shoryuken']);
  if (/shockwave/.test(l)) return S(['Magnetic Shockwave']);
  if (/↓\+lk/.test(l)) return S(['↓+LK'], ['j.MK', 'cr.LK']);
  if (/j\.hp/.test(l)) return S(['j.HP']);
  if (/j\.lk/.test(l)) return S(['j.LK'], ['j.MK']);
  return null;
}

/* ---------- reading a scene ---------- */
type Hit = { f: number; g: string; name: string };
/** an actor's attacks starting in explorer frames [from, to) (lead: the scene's frame of explorer
 *  frame 1), one per move; and whether it is hit or thrown in that window before them */
function read(a: Actor | undefined, who: Who, lead: number, from: number, to: number, carried: string | null) {
  const out: Hit[] = [];
  let hurt: number | null = null, walked = false, carry = !!carried, chainEnd = -Infinity;
  for (const s of a?.segs ?? []) {
    const f = s.at - lead + 1, g0 = `${s.g}/${s.i}`, prevEnd = chainEnd;
    // where a segment of the carried move ends: its next part starts there
    chainEnd = carried && NAME[who].get(g0) === carried && (f <= prevEnd || f < from) ? f + s.n : -Infinity;
    if (f < from || f >= to) continue;
    const g = `${s.g}/${s.i}`;
    if (g === '0/2' || g === '2/0') walked = true;
    if (HURT(s.g, s.i)) { hurt ??= f; continue; }
    // Magneto's Flight (Char_Fly: its take-off 26/0 and flying 26/1) counts as a move of his
    if (!ATTACK_GROUPS.has(s.g) && !(who === 'mag' && (g === '26/0' || g === '26/1'))) continue;
    const name = NAME[who].get(g) ?? `animation ${g}`;
    if (out.length && out[out.length - 1].name === name) continue;
    // the step before's move, going on: from the step's first frame, or its next part with no
    // break (Magneto's cr.HK, then its end, 10/3)
    if (!out.length && carry && name === carried && (f <= from + 1 || f <= prevEnd)) continue;
    carry = false;
    out.push({ f, g, name });
  }
  return { atk: out, hurt, walked };
}
/** the attack an actor is in at explorer frame f - 1, if any: what a new step starting on f carries over */
function busyWith(a: Actor | undefined, who: Who, lead: number, f: number) {
  let s = null;
  for (const q of a?.segs ?? []) if (q.at <= f - 1 + lead - 1) s = q;
  return s && ATTACK_GROUPS.has(s.g) ? NAME[who].get(`${s.g}/${s.i}`) ?? null : null;
}

const bad = new Map<string, string[]>();
let checked = 0;
function judge(kind: string, where: string, who: Who, label: string, spec: Spec | null, r: ReturnType<typeof read>) {
  checked++;
  const side = who === 'mag' ? 'Magneto' : 'Ryu';
  const fail = (why: string) => { const k = `${kind}: ${side}'s "${label}" ${why}`; bad.set(k, [...(bad.get(k) ?? []), where]); };
  if (!spec) return fail('has no expected moves in the check');
  const ok = new Set([...spec.first, ...(spec.then ?? [])]);
  const { atk, hurt, walked } = r;
  if (atk.length && !spec.first.includes(atk[0].name) && !(spec.then ?? []).includes(atk[0].name))
    fail(`starts with ${atk[0].name} (expected ${spec.first.join(' or ') || 'no attack'})`);
  else if (atk.length && spec.first.length && !spec.first.includes(atk[0].name) && (hurt == null || hurt > atk[0].f))
    fail(`shows ${atk[0].name} before its ${spec.first.join(' or ')}`);
  for (const x of atk.slice(1)) if (!ok.has(x.name)) fail(`plays ${x.name}, not part of it`);
  if (spec.first.length && !atk.length && hurt == null && !(spec.walk && walked) && !spec.maybe) fail(`never shows its ${spec.first.join(' or ')}`);
}

/* ---------- every scene ---------- */
const lbl = (n: string) => n;
/** CELLS=a_d[_tr][_call],... (tools/simulate.py's stems): only those cells, while iterating. The
 *  full check (no CELLS) runs before anything is reported clean */
const CELLS = process.env.CELLS ? new Set(process.env.CELLS.split(',').map(s => s.trim()).filter(Boolean)) : null;
const wanted = (a: string, d: string, tr: boolean, call: boolean) => !CELLS || CELLS.has(`${a}_${d}${tr ? '_tr' : ''}${call ? '_call' : ''}`);
for (const call of [false, true]) for (const tr of [false, true]) for (const d of DEFENCES) for (const a of ATTACKS) {
  if (call && d.id === 'tag') continue;   // no raw tag with an assist on screen
  if (!wanted(a.id, d.id, tr, call)) continue;
  const out = resolve(a, d, { tr, F, call });
  // the first level as the explorer plays it: ended on its second decision's frame
  const decide = decisionAt(D, T, a.id, d.id, tr, call), S1 = sceneOf(a, d, out, L, false, decide), LEAD = S1.free;
  const tag = `${d.id} vs ${a.id}${tr ? ' (TR)' : ''}${call ? ' (call)' : ''}`;
  judge('main', tag, 'mag', a.name, MAIN_MAG[a.id] ?? NONE, read(actor(S1, MAGNETO), 'mag', LEAD, -99, LAST, null));
  // Ryu's push block is a guard with an attack out on frame 1; with none, LP+HP in a crouch is his
  // cr.HP (after the crouching guard of frames 1 and 2, measured). Holding → guards a cross-up, and HP
  // pressed in its stun does nothing
  const rSpec = (d.id === 'pb' || d.id === 'tech') && actor(S1, RYU)?.segs.some(s => (s.g === 5 || s.g === 6) && s.at - LEAD + 1 <= 3 && s.at - LEAD + s.n >= 3) ? NONE : MAIN_RYU[d.id] ?? NONE;
  judge('main', tag, 'ryu', d.name, rSpec, read(actor(S1, RYU), 'ryu', LEAD, 1, LAST, null));
  const st = secondState(a.id, d.id, call) ?? hitState(D, a.id, d.id, call, tr), S2s = st ? D.states[st] : null;
  if (S2s) {
    // the join's first level ends on the decision itself (engine.ts sceneOf atDecision)
    const J1 = decide != null ? sceneOf(a, d, out, L, false, decide, true) : null;
    const hit = S2s.kind === 'hit';
    const jump = st === 'meaty_nj' || st === 'meaty_fj', c0 = (typeof S2s.contact === 'number' ? S2s.contact : 1) + 1;
    for (const [m, row] of Object.entries(S2s.cells)) for (const [r, c] of Object.entries(row)) {
      const o = secondPlan(S2s, m, r, c, null, d.id, tr);
      if (!o) continue;
      // the step as the explorer plays it: the first level to its decision frame, then the step
      const S2 = secondScene(D, st, m, r, L, d.id, tr, J1);
      if (!S2) continue;
      const L2 = S2.free, t2 = `${tag} → ${m} / ${r}`;
      judge(`second step ${st.replace('+call', '')}`, t2, 'mag', mag2Name(D, st, m), secondMag(st, m), read(actor(S2, MAGNETO), 'mag', L2, c0, o.last, busyWith(actor(S2, MAGNETO), 'mag', L2, c0)));
      // decided before Ryu is free (the Corridor's hit after the snapback's flash): his option
      // never starts, and the run logged none
      // after a hit, a follow-up that hits him before he is free (a combo) leaves him no option
      const early = c.at != null && (hit ? ['hitM', 'hitC', 'hitR'] : ['hitM', 'hitC']).includes(c.k) && (c.free?.ryu ?? Infinity) > c.at && !c.moves?.ryu.length;
      judge(`second step ${jump ? 'jump-out' : hit ? 'hit' : 'block'}`, t2, 'ryu', D.ryu[r], early ? NONE : secondRyu(r), read(actor(S2, RYU), 'ryu', L2, jump ? 5 : c0, o.last, busyWith(actor(S2, RYU), 'ryu', L2, jump ? 5 : c0)));
      const b = twoNext(T, st, m, r);
      if (!b || c.free?.ryu == null || c.free.magneto == null) continue;
      const t = Math.min(c.free.ryu, c.free.magneto), rows2: Row[] = [{ label: 'Ryu', spans: o.plan.ryu.spans }, { label: 'Magneto', spans: o.plan.mag.spans }];
      later(`${t2} → ${b}`, 3, b, S2, rows2, t, L2);
    }
  } else {
    const b = mainNext(T, a.id, d.id, tr, call);
    if (b) later(`${tag} → ${b}`, 2, b, S1, out.rows, startOf(T.bases[b]), LEAD);
  }
}
function later(tag: string, layer: number, b: string, S0: Scene & { free: number }, rows0: Row[], t: number, lead: number) {
  const B = T.bases[b];
  for (const [m, row] of Object.entries(B.cells)) for (const [r, c] of Object.entries(row)) {
    const Sx = stepScene(T, L, b, m, r, S0, rows0, t);
    if (!Sx) continue;
    const end = t + 200, kind = `step ${layer} (${b})`;
    for (const [id, who, name] of [[MAGNETO, 'mag', magName(T, b, m)], [RYU, 'ryu', ryuName(T, r)]] as [number, Who, string][]) {
      const carried = busyWith(actor(S0, id), who, lead, t);
      judge(kind, `${tag} → ${m} / ${r}`, who, lbl(name), laterSpec(who, name), read(actor(Sx, id), who, lead, t, end, carried));
    }
    if (layer === 2 && c.next && c.free?.ryu && c.free.magneto) {
      const S2 = stepScene(T, L, b, m, r, S0, rows0, t);
      if (S2) later(`${tag} → ${m} / ${r} → ${c.next}`, 3, c.next, S2, S2.rows, Math.min(c.free.ryu, c.free.magneto) + t - startOf(B), lead);
    }
  }
}

let n = 0;
for (const [k, where] of [...bad].sort()) {
  n += where.length;
  console.log(`${k}  (${where.length} scene${where.length > 1 ? 's' : ''})`);
  for (const w of process.env.ALL ? where : where.slice(0, 2)) console.log(`    ${w}`);
}
console.log(`${checked} options checked, ${n} wrong, ${bad.size} kinds`);
process.exit(n ? 1 : 0);

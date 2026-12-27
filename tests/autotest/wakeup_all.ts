/* Writes tests/autotest/wakeup/<character>.json: the wake-up explorer's matrix for every
   character, both ways round (web/src/design/allchars.ts):
     attacker  the character sets up (Magneto's place) against Ryu waking up
     defender  the character wakes up (Ryu's place) against Magneto's setups
   with the numbers each cell was settled from, and wakeup/index.json, a summary.

   It reads the disc data beside the move viewer (docs/sprites/PLxx.js, made on your computer by
   tools/sprite_dump.py, and docs/move_sequences.js, move_list.js), so it runs where those are:

     cd web && npx rolldown ../tests/autotest/wakeup_all.ts -o ../build/wakeup_all.mjs --format esm
     node ../build/wakeup_all.mjs ../docs ../tests/autotest/wakeup src/design/profiles.json

   The third path (optional) gets every character's profile: the design page's explorer uses it
   for any pair of characters when the disc data isn't beside the page (the published site).

   It also checks Magneto against Ryu with the original explorer (wakeup_matrix.json) and lists
   the cells where the two differ. */
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { runInNewContext } from 'node:vm';
import type { CharData, ListMove, NormalPlay } from '../../web/src/moves/model';
import { PLAYABLE, PSYLOCKE, matrixOf, moveOf, nameOf, profileOf, reachOf, walkBackSpeed, walkSpeed, type MoveInfo, type Profile } from '../../web/src/design/allchars';

const [docs, out, profOut] = process.argv.slice(2);
// the measured files sit beside this script (tests/autotest), wherever the output goes; KD_DIR overrides
const here = process.env.KD_DIR ?? join(docs, '..', 'tests', 'autotest');
if (!docs || !out) throw new Error('usage: node wakeup_all.mjs DOCS_DIR OUT_DIR');
const win: Record<string, any> = {};
const load = (f: string) => { const p = join(docs, f); if (!existsSync(p)) return false; runInNewContext(readFileSync(p, 'utf8'), { window: win }); return true; };
for (const f of ['move_sequences.js', 'move_list.js', 'move_effects.js']) if (!load(f)) console.warn(`missing ${f}`);
// the move viewer's code reads the data from window (effectsOf: a normal whose attack is a projectile)
(globalThis as any).window = win;
const charOf = (id: number): CharData | null => {
  if (!win.MVC2_SPRITES?.[id]) load(`sprites/PL${id.toString(16).toUpperCase().padStart(2, '0')}.js`);
  return win.MVC2_SPRITES?.[id] ?? null;
};
const N = (id: number): Record<string, NormalPlay[]> | undefined => win.MVC2_NORMALS?.[id];
const L = (id: number): ListMove[] | undefined => win.MVC2_MOVE_LIST?.[id];

const RYU = 0x00, MAGNETO = 0x2C;
const profiles = new Map<number, Profile>();
for (const id of PLAYABLE) {
  const C = charOf(id);
  if (!C) { console.warn(`no sprite data for ${nameOf(id)}`); continue; }
  profiles.set(id, profileOf(C, N(id), L(id)));
}
// measured: each attacker's free frame after his sweep, and his setups' first inputs (wakeup_free.py)
const kdFile = join(here, 'wakeup_free.json');
if (existsSync(kdFile)) {
  const kd = JSON.parse(readFileSync(kdFile, 'utf8'));
  for (const p of profiles.values())
    if (kd.free[p.slug] != null) p.kd = { free: kd.free[p.slug], lies: kd.lies[p.slug] ?? true, starts: kd.first[p.slug] ?? {},
      ground: kd.firstGround?.[p.slug] ?? {}, rise: kd.rise?.[p.slug] ?? 29,
      ...(p.id === MAGNETO ? { slam: kd.slam ?? {}, slamRise: kd.slamRise ?? 29 } : {}) };
} else console.warn('no wakeup_free.json: setups are not bound by the attacker\'s free frame');
const PC = charOf(PSYLOCKE);
const psy = PC ? moveOf(PC, 'Psy-Blade', [[21, 12]], 60) : null;
const ryu = profiles.get(RYU), mag = profiles.get(MAGNETO);
if (!ryu || !mag) throw new Error('Ryu and Magneto data are needed');

const mv = (m: MoveInfo | null) => m && {
  name: m.name, anim: m.anim, startup: m.startup, active: m.active, total: m.total, inv: m.inv, guard: m.guard,
  level: m.rec?.level, down: m.down, input: m.input, ...(m.multi ? { multi: true } : {}),
  reach: m.hit.length ? Math.max(...m.hit.map(b => b.f)) : null,
  height: m.hit.length ? [Math.min(...m.hit.map(b => b.lo)), Math.max(...m.hit.map(b => b.hi))] : null,
};
const span = (l: { lo: number; hi: number; f: number }[]) => l.length ? { lo: Math.min(...l.map(b => b.lo)), hi: Math.max(...l.map(b => b.hi)), front: Math.max(...l.map(b => b.f)) } : null;
const summary = (p: Profile) => ({
  id: p.id, name: p.name, slug: p.slug,
  moves: { low: mv(p.low), sLP: mv(p.sLP), sHK: mv(p.sHK), sHP: mv(p.sHP), jLK: mv(p.jLK), jHK: mv(p.jHK), crLP: mv(p.crLP), crHP: mv(p.crHP), stepHP: mv(p.stepHP), sweep: mv(p.sweep),
    ovh: mv(p.ovh), ioh: p.ioh && { ...mv(p.ioh.m), airFrame: p.ioh.at, height: Math.round(p.ioh.h) } },
  reversal: p.rev && { ...mv(p.rev.m), name: p.rev.name, input: p.rev.input, kind: p.rev.kind },
  hurt: { stand: span(p.stand), crouch: span(p.crouch), standGuard: span(p.sGuard), crouchGuard: span(p.cGuard), jumpStart: span(p.jump), catch: span(p.catchBox) },
  throwReach: p.reach?.f ?? null, throwBtn: p.throwBtn, walkBack: walkBackSpeed(p.id),
  preJump: p.preJump, jumpTotal: p.jumpTotal, dashTotal: p.dashTotal, getUp: p.getUp, rollF: p.rollF, airDash: p.airDash,
  gaps: p.gaps, knockdown: p.kd ? { free: p.kd.free, lies: p.kd.lies } : null,
});
/** The gainer's plain normals for the runner's s.punish (test_wakeup_all.py act_out): how far each
 *  reaches into the loser's hurt boxes per stance (allchars.ts reachOf, in dots, the points'
 *  distance at which they touch, -Infinity as null: no reach in that stance), and into the loser's
 *  pose in two recoveries a follow-up meets: the stepping punch (Ryu's arm stays out: 97 dots, against
 *  30 standing) and the reversal (first active frame's hurt boxes). */
const punishTable = (G: Profile, Lo: Profile) => {
  const r = (m: MoveInfo, hurt: { lo: number; hi: number; f: number }[] | undefined) => {
    if (!hurt?.length) return null;
    const v = reachOf(m.hit, hurt as any); return v > -Infinity ? v : null;
  };
  const seen = new Set<string>(), out: any[] = [];
  for (const m of [G.low, G.sLP, G.crLP, G.sHP, G.sHK, G.crHP]) {
    if (!m || !m.input || m.input.chain || ![5, 2].includes(m.input.stick) || m.input.btns.length !== 1 || seen.has(m.name) || !m.hit.length) continue;
    seen.add(m.name);
    out.push({ name: m.name, startup: m.startup, input: m.input, guard: m.guard,
      reach: { stand: r(m, Lo.stand), crouch: r(m, Lo.crouch), air: r(m, Lo.jump) },
      step: Lo.stepHP ? r(m, Lo.stepHP.hurtA) : null, rev: Lo.rev ? r(m, Lo.rev.m.hurtA) : null });
  }
  return { gainer: G.slug, loser: Lo.slug, walk: walkSpeed(G.id), normals: out };
};
const tally = (cells: { basis: string }[]) => cells.reduce((t, c) => (t[c.basis] = (t[c.basis] ?? 0) + 1, t), {} as Record<string, number>);
const strip = (m: ReturnType<typeof matrixOf>) => ({ ...m, cells: m.cells.map(c => ({ ...c })) });

mkdirSync(out, { recursive: true });
const index: any[] = [];
for (const [id, p] of profiles) {
  const asAttacker = strip(matrixOf(p, ryu, psy)), asDefender = strip(matrixOf(mag, p, psy));
  const doc = {
    note: 'Made by tests/autotest/wakeup_all.ts from web/src/design/allchars.ts and the disc data. Do not edit by hand.',
    character: summary(p),
    psyBlade: mv(psy),
    asAttacker: { vs: ryu.slug, ...asAttacker, basis: tally(asAttacker.cells) },
    asDefender: { vs: mag.slug, ...asDefender, basis: tally(asDefender.cells) },
    punish: { attOnRyu: punishTable(p, ryu), ryuOnAtt: punishTable(ryu, p), magOnDef: punishTable(mag, p), defOnMag: punishTable(p, mag) },
  };
  writeFileSync(join(out, `${p.slug}.json`), JSON.stringify(doc, null, 1) + '\n');
  index.push({ id, name: p.name, slug: p.slug, airDash: p.airDash, reversal: p.rev?.name ?? null, gaps: p.gaps,
    asAttacker: doc.asAttacker.basis, asDefender: doc.asDefender.basis });
}

// Magneto against Ryu: this engine against the original explorer
const orig = (() => { try { return JSON.parse(readFileSync(join(out, '..', 'wakeup_matrix.json'), 'utf8')); } catch { return null; } })();
/** outcome: the side or the event differs; timing: the same outcome on another frame */
const diffs: string[] = [], timing: string[] = [];
if (orig) {
  const mine = matrixOf(mag, ryu, psy).cells;
  for (const o of orig.cells) {
    if (o.tr && o.d !== 'srk') continue;
    const c = mine.find(x => x.a === o.a && x.d === o.d && x.tr === o.tr);
    if (!c) { diffs.push(`${o.d} vs ${o.a}${o.tr ? ' (TR)' : ''}: missing`); continue; }
    const line = `${o.d} vs ${o.a}${o.tr ? ' (TR)' : ''}: explorer ${o.side} ${o.ev.k}@${o.ev.at ?? '-'} "${o.title}"; here ${c.side} ${c.ev.k}@${(c.ev as any).at ?? '-'} "${c.title}" [${c.basis}]`;
    if (c.side !== o.side || c.ev.k !== o.ev.k) diffs.push(line);
    else if ((c.ev as any).at !== o.ev.at) timing.push(line);
  }
}
if (profOut) {
  writeFileSync(profOut, JSON.stringify({
    note: 'Made by tests/autotest/wakeup_all.ts from the disc data: each character\'s numbers for web/src/design/allchars.ts. Do not edit by hand.',
    psy, chars: [...profiles.values()],
    measured: (() => { const f = join(here, 'wakeup_measured.json'); return existsSync(f) ? JSON.parse(readFileSync(f, 'utf8')).cells : {}; })(),
  }) + '\n');
  console.log(`profiles: ${profOut}`);
}
const total = (k: 'asAttacker' | 'asDefender') => index.reduce((t, r) => { for (const [b, n] of Object.entries(r[k] as Record<string, number>)) t[b] = (t[b] ?? 0) + n; return t; }, {} as Record<string, number>);
writeFileSync(join(out, 'index.json'), JSON.stringify({
  note: 'Made by tests/autotest/wakeup_all.ts. basis: data = settled by the pair\'s own frame or box data; rule = by a game rule the same for everyone; inferred = a guess (see each cell\'s uses).',
  characters: index, totals: { asAttacker: total('asAttacker'), asDefender: total('asDefender') },
  magnetoVsRyu: orig ? { cells: orig.cells.filter((o: any) => !o.tr || o.d === 'srk').length, differ: diffs, timing } : 'wakeup_matrix.json not found',
}, null, 1) + '\n');
console.log(`${index.length} characters; attacker cells ${JSON.stringify(total('asAttacker'))}; defender cells ${JSON.stringify(total('asDefender'))}`);
console.log(`Magneto vs Ryu: ${diffs.length} cells differ from the explorer in outcome, ${timing.length} only in the frame`);
diffs.forEach(d => console.log('  ' + d));
timing.forEach(d => console.log('  frame: ' + d));

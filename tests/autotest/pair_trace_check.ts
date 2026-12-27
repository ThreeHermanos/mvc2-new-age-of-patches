/* The any-pair scenes (web/src/design/pairscene.ts, played by pairplay.ts) against Flycast, frame by
   frame: each cell traced by test_pair_trace.py is planned and played as the site does, and every
   fighter's animation, sprite and place is compared with the game's.

     cd web && npx rolldown ../tests/autotest/pair_trace_check.ts -o ../build/pair_trace_check.mjs --format esm
     node ../build/pair_trace_check.mjs ../docs ../build/sim/pairs [defender ...] [--raw] [--cell a_d[_tr]] [--by d|a|def] [--worst N]

   --phase: where the animation is right and its sprite isn't, by how many frames.
   --contacts: with --runs, the scene's contacts (frame, who, hit stop).
   --raw: the plan alone, without the rules. --cell: the cells a pattern names (a_d[_tr]), frame by frame, or with
   --runs each fighter's animations with the frame each starts on and where it goes.
   Magneto against Ryu is the explorer's own (build/sim/trace_*.json); `ryu` as a defender reads those.
   The compared frames are the game's from START to the frame the follow-up a test plays starts on
   (none: UPTO). A follow-up the scene doesn't draw is the test's own probe of an even cell (test_wakeup_all.py
   follow_up: wakeup_ahead.json, or the low after a block that came too late): its inputs are neither side's
   option, so the comparison stops where it takes the sticks. Split at frame 1 and at the first contact. A place is measured against the
   defender's on his get-up, dots: across, and up apart. */
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { runInNewContext } from 'node:vm';
import type { CharData, ListMove, NormalPlay } from '../../web/src/moves/model';
import { PLAYABLE, PSYLOCKE, matrixOf, moveOf, profileOf, withMeasured, type Measured, type Profile } from '../../web/src/design/allchars';
import { pairScene } from '../../web/src/design/pairscene';
import { cellScene, ownScene } from '../../web/src/design/pairplay';
import { ownMatrixOf, type Extras } from '../../web/src/design/ownsets';
import { follows } from '../../web/src/design/follow';
import { poseAt } from '../../web/src/design/scene';

const START = -28, UPTO = 60, DOT_X = 3 / 5, DOT_Y = 7 / 15;
const argv = process.argv.slice(2), opt = (n: string) => { const i = argv.indexOf(n); return i < 0 ? null : argv.splice(i, 2)[1]; };
const flag = (n: string) => { const i = argv.indexOf(n); if (i < 0) return false; argv.splice(i, 1); return true; };
const cellArg = opt('--cell'), by = opt('--by') ?? 'a', worst = Number(opt('--worst') ?? 0), out = opt('--json'), raw = flag('--raw'), ownOnly = flag('--own'), phase = flag('--phase'), contacts = flag('--contacts'), shifts = new Map<string, Map<number, number>>(), runs = flag('--runs');
const [docs, dir, ...only] = argv;
const win: Record<string, any> = {};
(globalThis as any).window = win;
const load = (f: string) => { const p = join(docs, f); if (!existsSync(p)) return false; runInNewContext(readFileSync(p, 'utf8'), { window: win }); return true; };
for (const f of readdirSync(docs).filter(f => /^(move_|anim_groups|palette_names).*\.js$/.test(f)).sort()) load(f);
const charOf = (id: number): CharData => { if (!win.MVC2_SPRITES?.[id]) load(`sprites/PL${id.toString(16).toUpperCase().padStart(2, '0')}.js`); return win.MVC2_SPRITES[id]; };
const bundle = JSON.parse(readFileSync(join(docs, '..', 'web', 'src', 'design', 'profiles.json'), 'utf8')) as { chars: Profile[]; measured?: Measured };
const MAGNETO = 0x2C;
const AHEAD = JSON.parse(readFileSync(join(docs, '..', 'tests', 'autotest', 'wakeup_ahead.json'), 'utf8')).cells as Record<string, { start: number }>;
const prof = (id: number): Profile => ({ ...profileOf(charOf(id), win.MVC2_NORMALS?.[id] as Record<string, NormalPlay[]>, win.MVC2_MOVE_LIST?.[id] as ListMove[]), kd: bundle.chars.find(c => c.id === id)?.kd ?? null });
const X = (JSON.parse(readFileSync(join(docs, '..', 'web', 'src', 'design', 'ownsets.json'), 'utf8')) as { moves: Extras }).moves;
const A = prof(MAGNETO), PC = charOf(PSYLOCKE), psy = moveOf(PC, 'Psy-Blade', [[21, 12]], 60);
const cast = (id: number) => ({ C: charOf(id), pix: new Uint8Array(0) });
const slugOf = new Map(PLAYABLE.map(id => [bundle.chars.find(c => c.id === id)?.slug ?? '', id]));

type Row = Record<string, number>;
export function traceOf(p: string) {
  const t = JSON.parse(readFileSync(p, 'utf8')); if (t.f1 == null || !t.rows.length) return null;
  const fr = new Map<number, Row>(); let cur: Row = {}, i = 0;
  const rows = t.rows as [number, number, Row][];
  for (let v = rows[0][0]; v <= rows[rows.length - 1][0]; v++) { while (i < rows.length && rows[i][0] <= v) cur = { ...cur, ...rows[i++][2] }; fr.set(v - t.f1 + 1, cur); }
  return { t, fr };
}
interface Tally { n: number; spr: number; anim: number; dx: number; dy: number }
const tallies = new Map<string, Tally>(), cells: { key: string; def: string; a: string; d: string; score: number; dx: number; first: string }[] = [];
const add = (k: string, spr: boolean, anim: boolean, dx: number, dy: number) => { const t = tallies.get(k) ?? { n: 0, spr: 0, anim: 0, dx: 0, dy: 0 }; t.n++; t.spr += +spr; t.anim += +anim; t.dx += Math.min(dx, 200); t.dy += Math.min(dy, 200); tallies.set(k, t); };
let failed = 0;
const defs = only.length ? only : readdirSync(dir).filter(f => f.startsWith('magneto_')).map(f => f.slice(8)).sort();
for (const slug of defs) {
  const id = slugOf.get(slug); if (id == null) { console.warn('no such defender', slug); continue; }
  const D = prof(id), M = withMeasured(matrixOf(A, D, psy), bundle.measured ?? null);
  const where = slug === 'ryu' ? join(dir, '..') : join(dir, `magneto_${slug}`);
  // his own setups (test_pair_own.py), beside the shared ones: --own for them alone
  const own = slug === 'ryu' ? null : ownMatrixOf(A, D, psy, X, bundle.measured ?? null), casts = { A: cast(MAGNETO), D: cast(id), psy: cast(PSYLOCKE) };
  const mine = own ? own.cells.filter(c => own.attacks.some(o => o.id === c.a && o.via !== o.id)) : [];
  for (const c of ownOnly ? mine : [...M.cells, ...mine]) {
    if (c.d === 'tag' || c.d.startsWith('up_')) continue;     // (recordings only: traced_check.ts)
    const key = `${c.a}_${c.d}${c.tr ? '_tr' : ''}`; if (cellArg && !new RegExp(`^(${cellArg})$`).test(key)) continue;
    const p = join(where, `trace_${key}.json`); if (!existsSync(p)) continue;
    const T = traceOf(p); if (!T) continue;
    let S;
    const o = mine.includes(c) ? own!.attacks.find(o => o.id === c.a)! : null;
    try { S = o ? ownScene(o, c, A, D, psy, X, casts) : (raw ? pairScene : cellScene)(c, A, D, M.pair, psy, { A: cast(MAGNETO), D: cast(id), psy: cast(PSYLOCKE) }); }
    catch (e) { failed++; console.log(`scene failed: ${slug} ${key}: ${(e as Error).stack}`); continue; }
    const roles = S.actors.map(x => x.assist ? 'p' : x.team === 0 ? 'r' : 'm');
    const ah = AHEAD[`def ${slug}: ${c.d} vs ${c.a}${c.tr ? ' (True Reversals)' : ''}`], then = (c.ev as { then?: number }).then;
    const probe = T.t.follow == null && !ah || follows(c) ? Infinity : ah ? Math.max(1, ah.start - 1) : then != null ? then - 1 : Infinity;
    const upto = Math.min(c.a === 'bait' ? UPTO - 1 : UPTO, (T.t.follow ?? Infinity) - 1, probe, S.total - S.free);
    let hit = Infinity;
    for (let f = 1; f <= UPTO; f++) { const u = T.fr.get(f), v = T.fr.get(f - 1); if (u && v && ((u.r_hs > 0 && v.r_hs <= 0) || (u.m_hs > 0 && v.m_hs <= 0) || (u.r_g === 16 && v.r_g !== 16) || (u.m_g === 16 && v.m_g !== 16))) { hit = f; break; } }
    const kr = roles.indexOf('r'), z = T.fr.get(-10) ?? T.fr.get(0); if (!z) continue;
    const pz = poseAt(S.actors[kr], S.free - 1 - 10)!, off = pz.x - z.r_x * DOT_X;
    let n = 0, ok = 0, sdx = 0, first = '';
    const lines: string[] = [], seq: Record<string, [string, number, number, number, number][]> = {};
    for (let f = START; f <= upto; f++) {
      const u = T.fr.get(f); if (!u) continue;
      const phase = f < 1 ? '0 setup' : f < hit ? '1 before' : '2 after', line: string[] = [];
      S.actors.forEach((x, k) => {
        const r = roles[k]; if (!u[`${r}_be`]) return;
        const q = poseAt(x, S.free - 1 + f), g = u[`${r}_g`], i = u[`${r}_i`], spr = u[`${r}_spr`] & 0x7fff;
        const X = u[`${r}_x`] * DOT_X + off, Y = u[`${r}_y`] * DOT_Y;
        const mspr = q?.fr ? q.fr[1] : -1, an = !!q && q.s.g === g && q.s.i === i, sp = mspr === spr;
        const dx = q ? Math.abs(q.x - X) : 200, dy = q ? Math.abs(q.y - Y) : 200;
        const g0 = by === 'd' ? c.d : by === 'def' ? slug : by === 'cell' ? key : c.a;
        add(`${g0.padEnd(16)} ${r} ${phase}`, sp, an, dx, dy); add(`${'ALL'.padEnd(16)} ${r} ${phase}`, sp, an, dx, dy);
        if (phase && an && !sp) {
          // (the right animation, the wrong frame of it: how many frames on the plan's shows the game's)
          let best = 99; for (const k of [1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6]) { const z = poseAt(x, S.free - 1 + f + k); if (z && z.fr && z.s === q!.s && z.fr[1] === spr) { best = k; break; } }
          const m = shifts.get(`${r} ${g}/${i} ${f < 1 ? 'setup' : 'play'}`) ?? new Map<number, number>(); m.set(best, (m.get(best) ?? 0) + 1); shifts.set(`${r} ${g}/${i} ${f < 1 ? 'setup' : 'play'}`, m);
        }
        if (f >= 1) { n++; ok += +sp; sdx += Math.min(dx, 200); }
        if (f >= 1 && !an && !first) first = `${r} f${f}: game ${g}/${i}, drawn ${q ? `${q.s.g}/${q.s.i}` : '-'}`;
        for (const [w, an1, x1, y1] of [[`${r} game `, `${g}/${i}`, X, Y], [`${r} drawn`, q ? `${q.s.g}/${q.s.i}` : '-', q?.x ?? 0, q?.y ?? 0]] as [string, string, number, number][]) {
          const l = (seq[w] ??= []), z1 = l[l.length - 1];
          if (z1 && z1[0] === an1) { z1[3] = x1; z1[4] = y1; } else l.push([an1, f, x1, x1, y1]);
        }
        line.push(`${r} ${`${g}/${i}`.padEnd(6)}${String(spr).padStart(4)} ${X.toFixed(0).padStart(5)},${Y.toFixed(0).padStart(3)} h${u[`${r}_hs`]} ${sp ? '=' : an ? '~' : '#'} ${q ? `${`${q.s.g}/${q.s.i}`.padEnd(6)}${String(mspr).padStart(4)} ${q.x.toFixed(0).padStart(5)},${q.y.toFixed(0).padStart(3)}` : '-'}`);
      });
      if (cellArg) lines.push(`${String(f).padStart(4)} ${line.join('  |  ')}`);
    }
    if (cellArg && contacts) console.log(JSON.stringify((S.contacts ?? []).map(({ at, att, def, kind, H, react, found, recoil, steps, gone }: any) => ({ at: at - S.free + 1, att, def, kind, H, react, found, recoil, steps: steps?.slice(0, 4), gone }))));
    if (cellArg) console.log(`${slug} ${key}: ${c.title} ${JSON.stringify(c.ev)}; traced ${JSON.stringify(T.t.events)} follow ${T.t.follow} free ${S.free}\n${(runs ? Object.keys(seq).sort().map(w => `  ${w} ${seq[w].map(q => `${q[1]}:${q[0]} ${q[2].toFixed(0)}>${q[3].toFixed(0)}${q[4] > 1 ? `^${q[4].toFixed(0)}` : ''}`).join('  ')}`) : lines).join('\n')}`);
    if (n) cells.push({ key, def: slug, a: c.a, d: c.d, score: ok / n, dx: sdx / n, first });
  }
}
console.log(`${cells.length} cells, ${failed} scenes failed; per frame: sprite right, animation right, place out across, up`);
for (const k of [...tallies.keys()].sort()) { const t = tallies.get(k)!; console.log(`${k.padEnd(30)} ${String(t.n).padStart(7)} ${(100 * t.spr / t.n).toFixed(1).padStart(6)}% ${(100 * t.anim / t.n).toFixed(1).padStart(6)}% ${(t.dx / t.n).toFixed(1).padStart(6)} ${(t.dy / t.n).toFixed(1).padStart(6)}`); }
if (phase) for (const [k, m] of [...shifts].sort((p, q) => [...q[1].values()].reduce((u, v) => u + v, 0) - [...p[1].values()].reduce((u, v) => u + v, 0)).slice(0, 30)) console.log(`${k.padEnd(18)} ${[...m].sort((p, q) => q[1] - p[1]).slice(0, 6).map(([s, n]) => `${s === 99 ? '?' : s > 0 ? '+' + s : s}: ${n}`).join('  ')}`);
if (worst) for (const c of [...cells].sort((p, q) => p.score - q.score).slice(0, worst)) console.log(`${c.def} ${c.key}: ${(100 * c.score).toFixed(0)}%, ${c.dx.toFixed(0)} dots; ${c.first}`);
if (out) writeFileSync(out, JSON.stringify(cells));

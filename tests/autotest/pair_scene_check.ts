/* Every cell of an attacker's pages has a scene, for every defender, with his own setups
   (web/src/design/ownsets.ts) on and off: each is planned and played as the page draws it
   (pairplay.ts), its fighters are all drawn from frame 1 on, and one whose verdict is a hit or a
   block has it on its frame.

     cd web && npx rolldown ../tests/autotest/pair_scene_check.ts -o ../build/pair_scene_check.mjs --format esm
     node ../build/pair_scene_check.mjs ../docs [attacker] [defender ...] [--show]

   --show: each problem's cell. The attacker's slug is magneto by default. */
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { runInNewContext } from 'node:vm';
import type { CharData, ListMove, NormalPlay } from '../../web/src/moves/model';
import { PSYLOCKE, matrixOf, moveOf, profileOf, withMeasured, type Cell, type Measured, type Profile } from '../../web/src/design/allchars';
import { ownMatrixOf, type Extras } from '../../web/src/design/ownsets';
import { cellScene, ownScene } from '../../web/src/design/pairplay';
import type { PairScene } from '../../web/src/design/pairscene';
import { poseAt } from '../../web/src/design/scene';

const args = process.argv.slice(2), show = args.includes('--show'), [docs, att = 'magneto', ...only] = args.filter(a => a !== '--show');
const win: Record<string, any> = {};
(globalThis as any).window = win;
const load = (f: string) => { const p = join(docs, f); if (existsSync(p)) runInNewContext(readFileSync(p, 'utf8'), { window: win }); };
for (const f of readdirSync(docs).filter(f => /^(move_|anim_groups|palette_names).*\.js$/.test(f)).sort()) load(f);
const charOf = (id: number): CharData => { if (!win.MVC2_SPRITES?.[id]) load(`sprites/PL${id.toString(16).toUpperCase().padStart(2, '0')}.js`); return win.MVC2_SPRITES[id]; };
const json = (f: string) => JSON.parse(readFileSync(join(docs, '..', 'web', 'src', 'design', f), 'utf8'));
const bundle = json('profiles.json') as { chars: Profile[]; psy: Profile['low']; measured?: Measured }, X = (json('ownsets.json') as { moves: Extras }).moves;
const prof = (id: number): Profile => ({ ...profileOf(charOf(id), win.MVC2_NORMALS?.[id] as Record<string, NormalPlay[]>, win.MVC2_MOVE_LIST?.[id] as ListMove[]), kd: bundle.chars.find(c => c.id === id)?.kd ?? null });
const cast = (id: number) => ({ C: charOf(id), pix: new Uint8Array(0) });
const idOf = (s: string) => bundle.chars.find(c => c.slug === s)!.id;
const A = prof(idOf(att)), psy = moveOf(charOf(PSYLOCKE), 'Psy-Blade', [[21, 12]], 60);

const bad: Record<string, string[]> = {}, columns: Record<string, number> = {};
let n = 0;
/** what is wrong with a cell's scene: nothing drawn, or its hit or block not on its frame */
function wrong(S: PairScene, c: Cell): string | null {
  for (const x of S.actors) for (let t = S.free - 1; t < S.total; t++) {
    const p = poseAt(x, t); if (!p?.fr) { if (x.assist || x.segs.length === 0) continue; return `frame ${t - S.free + 2}: a fighter isn't drawn (${p ? `${p.s.g}/${p.s.i}` : 'no animation'})`; }
    if (!Number.isFinite(p.x) || !Number.isFinite(p.y)) return `frame ${t - S.free + 2}: no place`;
  }
  const e = c.ev as { k: string; at?: number; from?: number; by?: string };
  if ((e.k === 'hitR' || e.k === 'blk') && e.at != null) {
    const ct = (S.contacts ?? []).find(q => q.at - S.free + 1 >= e.at! - 1);
    if (!ct) return `${e.k} on ${e.at}: no contact`;
    if (Math.abs(ct.at - S.free + 1 - e.at) > 0) return `${e.k} on ${e.at}: the contact is on ${ct.at - S.free + 1}`;
  }
  return null;
}
for (const D0 of bundle.chars) {
  if (only.length && !only.includes(D0.slug)) continue;
  const D = prof(D0.id), casts = { A: cast(A.id), D: cast(D0.id), psy: cast(PSYLOCKE) };
  const M = withMeasured(matrixOf(A, D, psy), bundle.measured ?? null), O = ownMatrixOf(A, D, psy, X, bundle.measured ?? null);
  const each = (page: string, c: Cell, draw: () => PairScene) => {
    if (c.d === 'tag' || c.d.startsWith('up_')) return;         // (recordings only: traced_check.ts)
    n++; let w: string | null; const k = `${page} ${c.a}`; columns[k] = (columns[k] ?? 0) + 1;
    try { w = wrong(draw(), c); } catch (e) { w = `no scene: ${(e as Error).message}`; }
    if (w) (bad[`${k}: ${w.replace(/frame \d+/, 'frame n')}`] ??= []).push(`${D0.slug}/${c.d}${c.tr ? '/tr' : ''}`);
  };
  for (const c of M.cells) each('shared', c, () => cellScene(c, A, D, M.pair, psy, casts));
  for (const c of O.cells) { const o = O.attacks.find(z => z.id === c.a)!; if (o) each('own', c, () => ownScene(o, c, A, D, psy, X, casts)); }
}
const rows = Object.entries(bad).sort((u, v) => v[1].length - u[1].length);
for (const [k, l] of rows) console.log(`${String(l.length).padStart(5)} ${k}${show ? `\n        ${l.slice(0, 60).join(' ')}` : ''}`);
console.log(`${n} cells, ${rows.reduce((m, [, l]) => m + l.length, 0)} with a problem; columns: ${Object.entries(columns).map(([k, v]) => `${k} ${v}`).join(', ')}`);
if (rows.length) process.exitCode = 1;

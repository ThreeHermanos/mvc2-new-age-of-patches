/* Magneto's own setups (web/src/design/ownsets.ts) as test_pair_own.py plays them: for every defender,
   where Magneto stands and the frame of each input, as pairplay.ts draws them, and the matrix's cells.

     cd web && npx rolldown ../tests/autotest/pair_own_setups.ts -o ../build/pair_own_setups.mjs --format esm
     node ../build/pair_own_setups.mjs ../docs ../tests/autotest/pair_own_setups.json */
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { runInNewContext } from 'node:vm';
import type { CharData, ListMove, NormalPlay } from '../../web/src/moves/model';
import { PSYLOCKE, fxMove, shotPress, moveOf, profileOf, type Measured, type Profile } from '../../web/src/design/allchars';
import { jumpInAt, ownMatrixOf, type Extras } from '../../web/src/design/ownsets';
import { ownScene } from '../../web/src/design/pairplay';
import { poseAt } from '../../web/src/design/scene';

const [docs, out] = process.argv.slice(2), win: Record<string, any> = {};
(globalThis as any).window = win;
// (the rules' own verdicts, for the traces to be held against)
(globalThis as any).MVC2_NO_OWN_MEASURED = true;
const load = (f: string) => { const p = join(docs, f); if (existsSync(p)) runInNewContext(readFileSync(p, 'utf8'), { window: win }); };
for (const f of readdirSync(docs).filter(f => /^(move_|anim_groups|palette_names).*\.js$/.test(f)).sort()) load(f);
const charOf = (id: number): CharData => { if (!win.MVC2_SPRITES?.[id]) load(`sprites/PL${id.toString(16).toUpperCase().padStart(2, '0')}.js`); return win.MVC2_SPRITES[id]; };
const json = (f: string) => JSON.parse(readFileSync(join(docs, '..', 'web', 'src', 'design', f), 'utf8'));
const bundle = json('profiles.json') as { chars: Profile[]; measured?: Measured }, X = (json('ownsets.json') as { moves: Extras }).moves;
const prof = (id: number): Profile => ({ ...profileOf(charOf(id), win.MVC2_NORMALS?.[id] as Record<string, NormalPlay[]>, win.MVC2_MOVE_LIST?.[id] as ListMove[]), kd: bundle.chars.find(c => c.id === id)?.kd ?? null });
const cast = (id: number) => ({ C: charOf(id), pix: new Uint8Array(0) });
const A = prof(0x2C), psy = moveOf(charOf(PSYLOCKE), 'Psy-Blade', [[21, 12]], 60), all: Record<string, unknown> = {};
// the shared columns' roll cells that follow his slam (no roll comes: he stands on frame 1), which the shared matrix, after the sweep, leaves out
const rolls: Record<string, unknown> = {};
for (const D0 of bundle.chars) {
  const D = prof(D0.id), O = ownMatrixOf(A, D, psy, X, bundle.measured ?? null), casts = { A: cast(A.id), D: cast(D0.id), psy: cast(PSYLOCKE) };
  rolls[D0.slug] = O.cells.filter(c => c.d === 'roll' && c.short !== 'n/a' && O.attacks.find(o => o.id === c.a)?.via === c.a).map(c => ({ ...c, kd: 'slam' }));
  all[D0.slug] = O.attacks.filter(o => o.via !== o.id).map(o => {
    const cells = O.cells.filter(c => c.a === o.id).map(c => o.kind === 'ji' || c.d === 'roll' && c.short !== 'n/a' ? { ...c, kd: 'slam' } : c), S = ownScene(o, cells[0], A, D, psy, X, casts), m = S.actors.find(x => x.point && x.team === 1)!;
    const mv = o.kind === 'ioh2' ? o.swapIn!.ioh!.m : o.kind === 'proj' ? fxMove(charOf(0x2C), X.magneto.proj.m)! : o.kind === 'dive' ? X.magneto[o.move!].m : o.move === 'jHK' ? A.jHK! : A.jLK!;
    const gapD = Math.round((poseAt(m, o.kind === 'proj' ? S.free - 1 : 0)!.x + 40) * 10) / 10;
    const press = o.kind === 'ioh2' ? 2 - o.swapIn!.ioh!.at : o.kind === 'proj' ? shotPress(mv, D, gapD) ?? 2 - mv.startup : 2 - mv.startup, k = o.kind === 'ji' || o.kind === 'dive' ? jumpInAt(A, D, mv)?.k ?? null : null;
    return { id: o.id, kind: o.kind, name: o.name, gap: gapD, press, up: k != null ? 2 - A.preJump - k : o.kind === 'ioh2' ? press - A.preJump : null, cells };
  });
}
writeFileSync(out, JSON.stringify(all));
writeFileSync(out.replace('own_setups', 'rolls'), JSON.stringify(rolls));
for (const s of ['guile', 'doom', 'sentinel', 'servbot']) console.log(s, (all[s] as any[]).map(o => `${o.id} gap ${o.gap} up ${o.up} press ${o.press} (${o.cells.length})`).join('; '));

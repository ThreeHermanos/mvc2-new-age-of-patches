/* Every option a defender has as he wakes up, against Magneto's and Sentinel's setups, for the tests that
   add the assist call (test_pair_call.py): the cells the explorer shows without the call, where the
   attacker stands and his own setups' inputs.

     cd web && npx rolldown ../tests/autotest/call_cells.ts -o ../build/call_cells.mjs --format esm
     node ../build/call_cells.mjs ../docs ../tests/autotest/call_cells.json */
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { runInNewContext } from 'node:vm';
import type { CharData, ListMove, NormalPlay } from '../../web/src/moves/model';
import { PSYLOCKE, fxMove, moveOf, pairOf, profileOf, reachOf, shotPress, walkSpeed, type Measured, type MoveInfo, type Profile } from '../../web/src/design/allchars';
import { ownSetOf } from '../../web/src/design/ownadapter';
import { ownScene } from '../../web/src/design/pairplay';
import { poseAt } from '../../web/src/design/scene';
import type { Extras } from '../../web/src/design/ownsets';

const [docs, out] = process.argv.slice(2), win: Record<string, any> = {};
(globalThis as any).window = win;
const load = (f: string) => { const p = join(docs, f); if (existsSync(p)) runInNewContext(readFileSync(p, 'utf8'), { window: win }); };
for (const f of readdirSync(docs).filter(f => /^(move_|anim_groups|palette_names).*\.js$/.test(f)).sort()) load(f);
const charOf = (id: number): CharData => { if (!win.MVC2_SPRITES?.[id]) load(`sprites/PL${id.toString(16).toUpperCase().padStart(2, '0')}.js`); return win.MVC2_SPRITES[id]; };
const json = (f: string) => JSON.parse(readFileSync(join(docs, '..', 'web', 'src', 'design', f), 'utf8'));
const bundle = json('profiles.json') as { chars: Profile[]; measured?: Measured; psy: MoveInfo }, X = (json('ownsets.json') as { moves: Extras }).moves;
const prof = (id: number): Profile => ({ ...profileOf(charOf(id), win.MVC2_NORMALS?.[id] as Record<string, NormalPlay[]>, win.MVC2_MOVE_LIST?.[id] as ListMove[]), kd: bundle.chars.find(c => c.id === id)?.kd ?? null });
const cast = (id: number) => ({ C: charOf(id), pix: new Uint8Array(0) });
const psy = moveOf(charOf(PSYLOCKE), 'Psy-Blade', [[21, 12]], 60);
/** the gainer's plain normals and how far each reaches the loser (wakeup_all.ts punishTable) */
const punishTable = (G: Profile, Lo: Profile) => {
  const r = (m: MoveInfo, hurt: { lo: number; hi: number; f: number }[] | undefined) => { if (!hurt?.length) return null; const v = reachOf(m.hit, hurt as any); return v > -Infinity ? v : null; };
  const seen = new Set<string>(), t: any[] = [];
  for (const m of [G.low, G.sLP, G.crLP, G.sHP, G.sHK, G.crHP]) {
    if (!m || !m.input || m.input.chain || ![5, 2].includes(m.input.stick) || m.input.btns.length !== 1 || seen.has(m.name) || !m.hit.length) continue;
    seen.add(m.name);
    t.push({ name: m.name, startup: m.startup, input: m.input, guard: m.guard, reach: { stand: r(m, Lo.stand), crouch: r(m, Lo.crouch), air: r(m, Lo.jump) },
      step: Lo.stepHP ? r(m, Lo.stepHP.hurtA) : null, rev: Lo.rev ? r(m, Lo.rev.m.hurtA) : null });
  }
  return { gainer: G.slug, loser: Lo.slug, walk: walkSpeed(G.id), normals: t };
};
const all: Record<string, unknown> = {};
for (const slug of ['magneto', 'sentinel']) {
  const A = prof(bundle.chars.find(c => c.slug === slug)!.id);
  for (const D0 of bundle.chars) {
    const D = prof(D0.id), set = ownSetOf(A, D, psy, X, bundle.measured ?? null), casts = { A: cast(A.id), D: cast(D0.id), psy: cast(PSYLOCKE) };
    const ids = new Set(set.attacks.map(a => a.id)), own: unknown[] = [];
    for (const o of set.own.attacks.filter(o => o.via !== o.id)) {
      const S = ownScene(o, set.own.cells.find(c => c.a === o.id)!, A, D, psy, X, casts), m = S.actors.find(x => x.point && x.team === 1)!;
      const mv = o.kind === 'proj' ? fxMove(charOf(A.id), X[slug].proj.m)! : o.move === 'jHK' ? A.jHK! : A.jLK!;
      const gap = Math.round((poseAt(m, o.kind === 'proj' ? S.free - 1 : 0)!.x + 40) * 10) / 10;
      own.push({ id: o.id, kind: o.kind, name: o.name, gap, press: o.kind === 'proj' ? shotPress(mv, D, gap) ?? 2 - mv.startup : 2 - mv.startup, first: o.first,
        input: o.kind === 'proj' ? (X[slug].proj as any).input ?? X[slug].proj.m?.input ?? null : null });
    }
    all[`${slug}|${D.slug}`] = { pair: pairOf(A, D, psy), own, magOnDef: punishTable(A, D), defOnMag: punishTable(D, A),
      cells: set.own.cells.filter(c => ids.has(c.a) && c.d !== 'tag' && c.short !== 'n/a')
        .map(({ a, d, tr, side, short, title, ev, basis }) => ({ a, d, tr, side, short, title, ev, basis, ...(set.own.attacks.find(o => o.id === a)!.after?.name === 'air-combo slam' && d === 'roll' ? { kd: 'slam' } : {}) })) };
  }
}
writeFileSync(out, JSON.stringify(all));
for (const k of ['magneto|zangief', 'sentinel|zangief', 'sentinel|servbot', 'sentinel|ryu']) { const p = all[k] as any; console.log(k, p.cells.length, JSON.stringify(p.own)); }
console.log(Object.values(all).reduce((n: number, p: any) => n + p.cells.length, 0), 'cells');

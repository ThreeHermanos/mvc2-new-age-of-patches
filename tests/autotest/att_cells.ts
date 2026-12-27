/* Every option a defender has as he wakes up, against one attacker's setups, for the tests that play them in the
   game (test_pair_att.py): the explorer's worked-out cells, where the attacker stands and his own setups' inputs.

     cd web && npx rolldown ../tests/autotest/att_cells.ts -o ../build/att_cells.mjs --format esm
     node ../build/att_cells.mjs ../docs ../tests/autotest/att_cells sentinel [cable ...]     (a file an attacker) */
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { runInNewContext } from 'node:vm';
import type { CharData, ListMove, NormalPlay } from '../../web/src/moves/model';
import { PSYLOCKE, fxMove, moveOf, pairOf, profileOf, reachOf, shotPress, walkSpeed, type Measured, type MoveInfo, type Profile } from '../../web/src/design/allchars';
import { ownSetOf } from '../../web/src/design/ownadapter';
import { ownScene } from '../../web/src/design/pairplay';
import { poseAt } from '../../web/src/design/scene';
import { jumpInAt, type Extras } from '../../web/src/design/ownsets';

const [docs, out, ...attackers] = process.argv.slice(2), win: Record<string, any> = {};
(globalThis as any).window = win;
// (the rules' own verdicts: what the tests are held against)
(globalThis as any).MVC2_NO_OWN_MEASURED = true;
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
mkdirSync(out, { recursive: true });
for (const slug of attackers) {
  const all: Record<string, unknown> = {};
  const A = prof(bundle.chars.find(c => c.slug === slug)!.id);
  for (const D0 of bundle.chars) {
    const D = prof(D0.id), set = ownSetOf(A, D, psy, X, bundle.measured ?? null), casts = { A: cast(A.id), D: cast(D0.id), psy: cast(PSYLOCKE) };
    const ids = new Set(set.attacks.map(a => a.id)), own: unknown[] = [];
    for (const o of set.own.attacks.filter(o => o.via !== o.id)) {
      const cell0 = set.own.cells.find(c => c.a === o.id)!, S = (() => { try { return ownScene(o, cell0, A, D, psy, X, casts); } catch { return null; } })(), m = S?.actors.find(x => x.point && x.team === 1);
      const mv = o.kind === 'ioh2' ? o.swapIn!.ioh!.m : o.kind === 'proj' ? fxMove(charOf(A.id), X[slug].proj.m) : o.kind === 'dive' ? X[slug][o.move!].m! : o.move === 'low' ? A.low! : o.move === 'sweep' ? A.sweep! : o.move === 'jHK' ? A.jHK! : A.jLK!;
      const at0 = m ? poseAt(m, o.kind === 'proj' ? S!.free - 1 : 0) ?? poseAt(m, 1) : null, gap = at0 ? Math.round((at0.x + 40) * 10) / 10 : null, k = o.kind === 'ji' || o.kind === 'dive' ? jumpInAt(A, D, mv)?.k ?? null : null;
      const press = o.kind === 'ioh2' ? 2 - o.swapIn!.ioh!.at : o.kind === 'proj' ? (mv && gap != null ? shotPress(mv, D, gap) : null) ?? 2 - (mv?.startup ?? 10) : 2 - mv!.startup;
      const src = o.kind === 'proj' ? X[slug].proj : o.kind === 'flyhi' || o.kind === 'flylo' ? X[slug].fly : o.kind === 'dive' || o.kind === 'grab' ? X[slug][o.move!] : null;
      // (input: the move list's own words for it; btn: the normal's)
      own.push({ id: o.id, kind: o.kind, name: o.name, gap, press, first: o.first, timing: o.timing, up: k != null ? 2 - A.preJump - k : o.kind === 'ioh2' ? press - A.preJump : null,
        input: (src as any)?.input ?? null, move: (src as any)?.name ?? null, btn: mv?.input ?? null, startup: mv?.startup ?? null });
    }
    all[`${slug}|${D.slug}`] = { pair: pairOf(A, D, psy), own, magOnDef: punishTable(A, D), defOnMag: punishTable(D, A),
      cells: set.own.cells.filter(c => ids.has(c.a) && c.short !== 'n/a')
        .map(({ a, d, tr, side, short, title, ev, basis }) => ({ a, d, tr, side, short, title, ev, basis, ...(set.own.attacks.find(o => o.id === a)!.after?.name === 'air-combo slam' && d === 'roll' ? { kd: 'slam' } : {}) })) };
  }
  writeFileSync(join(out, `${slug}.json`), JSON.stringify(all));
  const z = all[`${slug}|zangief`] as any;
  console.log(slug, Object.values(all).reduce((n: number, p: any) => n + p.cells.length, 0), 'cells;', JSON.stringify(z.own));
}

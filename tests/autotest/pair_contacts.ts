/* The frame stepper (web/src/design/boxstep.ts) on the any-pair scenes (pairscene.ts): where each
   cell's boxes first meet, against the frame its verdict names (allchars.ts judgeAll, or the
   measured verdict where the pair was played in Flycast: profiles.json measured).

     cd web && npx rolldown ../tests/autotest/pair_contacts.ts -o ../build/pair_contacts.mjs --format esm
     node ../build/pair_contacts.mjs ../docs [attacker|defender ...] [-v]

   Pairs are slugs, attacker first (default: sentinel|ryu and magneto|sentinel, the measured pairs
   with Sentinel in them). Throws are left out: a grab is a throw box against a body, not a strike.
   It reads the disc data beside the move viewer (docs/sprites/PLxx.js), so it runs where those are. */
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { runInNewContext } from 'node:vm';
import type { CharData, ListMove, NormalPlay } from '../../web/src/moves/model';
import { PLAYABLE, PSYLOCKE, matrixOf, moveOf, profileOf, slots, withMeasured, type Cell, type Measured, type Profile } from '../../web/src/design/allchars';
import { pairScene } from '../../web/src/design/pairscene';
import { boxContacts } from '../../web/src/design/boxstep';
import { poseAt } from '../../web/src/design/scene';

const args = process.argv.slice(2).filter(a => !a.startsWith('-')), verbose = process.argv.includes('-v');
const [docs, ...pairArgs] = args;
if (!docs) throw new Error('usage: node pair_contacts.mjs DOCS_DIR [attacker|defender ...]');
const here = join(docs, '..', 'tests', 'autotest');
const win: Record<string, any> = {};
const load = (f: string) => { const p = join(docs, f); if (!existsSync(p)) return false; runInNewContext(readFileSync(p, 'utf8'), { window: win }); return true; };
for (const f of ['move_sequences.js', 'move_list.js', 'move_effects.js', 'anim_groups.js']) load(f);
(globalThis as any).window = win;
const charOf = (id: number): CharData | null => {
  if (!win.MVC2_SPRITES?.[id]) load(`sprites/PL${id.toString(16).toUpperCase().padStart(2, '0')}.js`);
  return win.MVC2_SPRITES?.[id] ?? null;
};
const bundle = JSON.parse(readFileSync(join(docs, '..', 'web', 'src', 'design', 'profiles.json'), 'utf8')) as { chars: Profile[]; measured?: Measured };
const kdFile = join(here, 'wakeup_free.json'), kd = existsSync(kdFile) ? JSON.parse(readFileSync(kdFile, 'utf8')) : null;
const MAGNETO = 0x2C;
const profiles = new Map<string, Profile>(), chars = new Map<string, CharData>();
for (const id of PLAYABLE) {
  const C = charOf(id); if (!C) continue;
  const p = profileOf(C, win.MVC2_NORMALS?.[id] as Record<string, NormalPlay[]> | undefined, win.MVC2_MOVE_LIST?.[id] as ListMove[] | undefined);
  if (kd?.free[p.slug] != null) p.kd = { free: kd.free[p.slug], lies: kd.lies[p.slug] ?? true, starts: kd.first[p.slug] ?? {},
    ground: kd.firstGround?.[p.slug] ?? {}, rise: kd.rise?.[p.slug] ?? 29, ...(p.id === MAGNETO ? { slam: kd.slam ?? {}, slamRise: kd.slamRise ?? 29 } : {}) };
  profiles.set(p.slug, p); chars.set(p.slug, C);
}
const PC = charOf(PSYLOCKE), psy = PC ? moveOf(PC, 'Psy-Blade', [[21, 12]], 60) : null;
const cast = (slug: string) => ({ C: chars.get(slug)!, pix: new Uint8Array(0) });

/** the contacts a verdict names: who strikes on which frame (null: none, undefined: not a strike) */
type Want = { at: number; by: 'A' | 'D' | 'psy' };
function expected(c: Cell): Want[] | null | undefined {
  const e = c.ev as any;
  switch (e.k) {
    case 'hitR': case 'blk': case 'arm': return [{ at: e.at, by: e.by === 'psy' ? 'psy' : 'A' }];
    case 'hitM': case 'hitPsy': return [{ at: e.at, by: 'D' }];
    // (the defender's hit on at, the attacker's on then; a measured one, a hit whose cell's damage
    // went both ways, is that hit)
    case 'trade': return e.how ? [{ at: e.at, by: e.by === 'psy' ? 'psy' : 'A' }] : [{ at: e.at, by: 'D' }, { at: e.then ?? e.at, by: 'A' }];
    // (the defender's move blocked, then the attacker's punish)
    case 'punish': return [...(e.blocked != null ? [{ at: e.blocked, by: 'D' as const }] : []), { at: e.at, by: 'A' }];
    case 'esc': case 'none': return null;
    default: return undefined;   // throws, races
  }
}

const tally: Record<string, number> = {}, lines: Record<string, string[]> = {};
const note = (k: string, s: string) => { tally[k] = (tally[k] ?? 0) + 1; (lines[k] ??= []).push(s); };
const pairs = pairArgs.length ? pairArgs : ['sentinel|ryu', 'magneto|sentinel'];
for (const pr of pairs) {
  const [as, ds] = pr.split('|'), A = profiles.get(as), D = profiles.get(ds);
  if (!A || !D) { console.warn(`no data for ${pr}`); continue; }
  const measured = bundle.measured?.[`${as}|${ds}`] ?? {};
  const M = withMeasured(matrixOf(A, D, psy), bundle.measured);
  for (const c of M.cells) {
    if (c.d === 'tag' || c.d.startsWith('up_')) continue;     // (recordings only: traced_check.ts)
    const key = `${c.a}|${c.d}|${c.tr ? 1 : 0}`, meas = key in measured;
    const tag = `${pr} ${c.d} vs ${c.a}${c.tr ? ' (TR)' : ''}${meas ? ' [measured]' : ''}`;
    const want = expected(c);
    if (want === undefined) { note('throw or race (not checked)', tag); continue; }
    let S;
    try { S = pairScene(c, A, D, M.pair, psy, { A: cast(as), D: cast(ds), psy: PC ? { C: PC, pix: new Uint8Array(0) } : null }); }
    catch (e) { note('scene failed', `${tag}: ${(e as Error).message}`); continue; }
    // (pairScene's actors: Psylocke when she is in it, the attacker, the defender, who is drawn in front)
    const roles = S.actors.map((a, k) => a.front ? 'D' : k === 0 && S.actors.length === 3 ? 'psy' : 'A') as ('A' | 'D' | 'psy')[];
    S = { ...S, actors: S.actors.map((a, k) => ({ ...a, team: roles[k] === 'D' ? 0 : 1, point: roles[k] !== 'psy', assist: roles[k] === 'psy' })) };
    const who = (k: number) => roles[k];
    const box = boxContacts(S, 0, S.total + 1), first = box[0];
    const f = (t: number) => t - S.free + 1;
    // CELL=sentinel|ryu:srk_meaty_tr prints the cell's segments and, AT=f0,f1, its boxes
    if (process.env.CELL === `${pr}:${c.d}_${c.a}${c.tr ? '_tr' : ''}`) {
      for (const [k, o] of S.actors.entries()) console.log(roles[k], o.segs.map(z => `${f(z.at)}+${z.n} ${z.g}/${z.i} x${Math.round(z.x0)}${z.x1 != null ? '>' + Math.round(z.x1) : ''}${z.y0 || z.y1 ? ` y${Math.round(z.y0 ?? 0)}>${Math.round(z.y1 ?? 0)}` : ''} f${z.face}`).join(' | '));
      const [f0, f1] = (process.env.AT ?? '-3,20').split(',').map(Number);
      for (let t = f0; t <= f1; t++) console.log(t, S.actors.map((o, k) => {
        const p = poseAt(o, t + S.free - 1); if (!p?.fr) return `${roles[k]} -`;
        const sl = slots(o.C, p.fr), fc = p.s.face > 0 ? 1 : -1;
        const sp = (bx: { f: number; b: number; lo: number; hi: number }, x: number) => { const u = x + fc * bx.b, v = x + fc * bx.f; return `${Math.round(Math.min(u, v))}..${Math.round(Math.max(u, v))}/${Math.round(p.y + bx.lo)}..${Math.round(p.y + bx.hi)}`; };
        const fx = p.layers.filter(l => l.kind === "projectile" && l.fx).map(l => `${l.name}:${slots(o.C, l.fr).atk.map(bx => { const u = sp(bx, p.x + fc * l.x); const [xs, ys] = u.split("/"); const [lo, hi] = ys.split("..").map(Number); return `${xs}/${lo + Math.round(l.y)}..${hi + Math.round(l.y)}`; }).join(" ")}`).join(" ");
        return `${roles[k]} ${p.s.g}/${p.s.i} x${Math.round(p.x)} y${Math.round(p.y)} atk ${sl.atk.map(bx => sp(bx, p.x)).join(' ')} hurt ${sl.hurt.map(bx => sp(bx, p.x)).join(' ')}${fx ? ' fx ' + fx : ''}`;
      }).join(' | '));
    }
    const list = box.map(b => `${who(b.att)}>${who(b.def)} ${f(b.at)}`).join(', ');
    const g = meas ? ' (measured)' : '';
    if (!want) { note(first ? `no contact named, boxes meet${g}` : `no contact named, none${g}`, `${tag}: ${list}`); continue; }
    for (const w of want) {
      const hit = box.filter(b => who(b.att) === w.by).sort((u, v) => Math.abs(f(u.at) - w.at) - Math.abs(f(v.at) - w.at))[0];
      if (!hit) { note(`named, no box contact${g}`, `${tag}: ${w.by} on ${w.at}; boxes ${list || 'none'}`); continue; }
      const d = f(hit.at) - w.at;
      note(d === 0 ? `named, same frame${g}` : `named, boxes ${d > 0 ? 'later' : 'earlier'}${g}`, `${tag}: ${w.by} on ${w.at}, boxes ${d > 0 ? '+' : ''}${d}; ${list}`);
    }
  }
}
for (const k of Object.keys(tally).sort()) {
  console.log(`${k}: ${tally[k]}`);
  if (verbose || !/same frame|not checked/.test(k)) for (const s of lines[k].slice(0, verbose ? 1e9 : 12)) console.log(`    ${s}`);
}

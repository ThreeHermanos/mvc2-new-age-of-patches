/* What the site draws, game frame by game frame, as JSON: for a move of the move viewer, or a scene
   of the wake-up explorer (Magneto against Ryu). Each sprite comes with its sprite number, zoom
   record, place, palette lines and size. tools/sprites.py turns plans into pictures; see
   docs/sprite-rendering.md.

   It runs the site's own code (web/src/moves/render.ts and model.ts, web/src/design/scene.ts and
   engine.ts), so a plan is what docs/moves.html and docs/design.html show. tools/sprites.py bundles
   and runs it; by hand:

     cd web && npx rolldown ../tools/sprite_plan.ts -o ../build/sprite_plan.mjs --format esm
     node ../build/sprite_plan.mjs DOCS_DIR CHAR_ID list
     node ../build/sprite_plan.mjs DOCS_DIR CHAR_ID plan '{"t":"anim","gr":21,"ix":3}'
     node ../build/sprite_plan.mjs DOCS_DIR scenes
     node ../build/sprite_plan.mjs DOCS_DIR scene '{"a":"meaty","d":"sg","tr":true}'

   DOCS_DIR holds sprites/PLxx.js (tools/sprite_dump.py, made from your own disc), move_effects.js,
   move_list.js, move_sequences*.js and anim_groups.js. A pick is the move viewer's Pick:
     {"t":"anim","gr":G,"ix":I}       animation I of group G, followed through what it goes on to
     {"t":"list","n":N,"v":V}         move N of the move list (move_list.js), variant V
     {"t":"grp","g":G,"n":N}          item N of group G of the animation catalogue (anim_groups.js)
     {"t":"show","n":N}               showcase N (web/src/moves/showcase.ts)
     {"t":"clip","gr":G,"ix":I,"n":N} animation G/I as a scene plays it (design/scene.ts): N game
                                      frames, round its loop; "hold":true stops on its last frame

   A plan: {id, name, total, after, frames}. frames has one entry a game frame (60 a second):
   {k, layers}, k the move's frame shown and layers in drawing order (behind the body, the body,
   in front). A layer: {spr, z, x, y, pal, sx, sy, kind, name}: sprite number, zoom record (0 none),
   place in dots from the character's feet facing right with y up, palette lines added, the
   piece's own size, and what it is ('body' for the character and his overlays).

   scenes lists the explorer's attacks and defences ({id, name}); scene gives one: {name, total,
   free, view, actors: [{id, name, colour}], frames: [[sprite...]], sparks, labels}. A scene's
   sprite is a layer as above plus {a, fx, fy, face, white, glow}: the actor, his feet's place on
   the stage (dots from the middle of the floor, y up), facing (1 right, -1 left), a hit's white
   flash, the invincibility glow. tr: with True Reversals (the patch) or without. */
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { runInNewContext } from 'node:vm';
import { animGroups, buildMove, moveList, type CharData, type Frame, type Pick } from '../web/src/moves/model';
import { clipLayers, clipOf, frameIndex, moveLayers, type Layer } from '../web/src/moves/render';
import { showcasesOf } from '../web/src/moves/showcase';
import { ATTACKS, DEFENCES, resolve, sceneOf } from '../web/src/design/engine';
import { loadAll } from '../web/src/design/frames';
import { sceneLayers, VIEW } from '../web/src/design/scene';

const [docs, ...args] = process.argv.slice(2);
if (!docs || !args.length) throw new Error('usage: node sprite_plan.mjs DOCS_DIR (CHAR_ID list|plan PICK) | scenes | (scene SCENE)');
const win: Record<string, any> = {};
(globalThis as any).window = win;
/** a data file of DOCS_DIR, run as the page runs it; false when it isn't there */
const load = (f: string) => { const p = join(docs, f); if (!existsSync(p)) return false; runInNewContext(readFileSync(p, 'utf8'), { window: win }); return true; };
// the site's loadScript() puts a <script> in the page: here it runs the file
(globalThis as any).document = {
  createElement: () => ({ remove() {} }),
  head: { appendChild(s: { src: string; onload: () => void; onerror: () => void }) { setTimeout(() => load(s.src) ? s.onload() : s.onerror()); } },
};
for (const f of readdirSync(docs).filter(f => /^(move_|anim_groups|palette_names).*\.js$/.test(f)).sort()) load(f);
const charOf = (id: number) => {
  const f = `sprites/PL${id.toString(16).toUpperCase().padStart(2, '0')}.js`;
  if (!win.MVC2_SPRITES?.[id]) load(f);
  const C: CharData | undefined = win.MVC2_SPRITES?.[id];
  if (!C) throw new Error(`no ${f} in ${docs}: run tools/sprite_dump.py`);
  return C;
};

const zrec = (f: Frame) => parseInt(f[2]?.substr(26, 2) || '0', 16);
const lay = (L: Layer) => ({ spr: L.fr[1], z: zrec(L.fr), x: L.x, y: L.y, pal: L.pal, sx: L.sx, sy: L.sy, kind: L.kind, name: L.name });

async function main(): Promise<unknown> {
  if (args[0] === 'scenes') return { attacks: ATTACKS.map(o => ({ id: o.id, name: o.name })), defences: DEFENCES.map(o => ({ id: o.id, name: o.name })) };
  if (args[0] === 'scene') {
    const q = JSON.parse(args[1] || '{}') as { a: string; d: string; tr?: boolean };
    const a = ATTACKS.find(o => o.id === q.a), d = DEFENCES.find(o => o.id === q.d);
    if (!a || !d) throw new Error(`no such scene: ${args[1]} (attacks: ${ATTACKS.map(o => o.id)}; defences: ${DEFENCES.map(o => o.id)})`);
    const L = await loadAll();
    const out = resolve(a, d, { tr: q.tr ?? true, F: L.moves }), S = sceneOf(a, d, out, L);
    return {
      name: `${d.name} against ${a.name}`, verdict: (out as any).title ?? null, total: S.total, free: S.free, view: VIEW,
      actors: S.actors.map(x => ({ id: x.C.id, name: x.C.name, colour: x.colour })),
      frames: Array.from({ length: S.total }, (_, t) => sceneLayers(S, t).map(D =>
        ({ a: D.k, ...lay(D.L), fx: D.x, fy: D.y, face: D.face, white: D.white, glow: D.glow }))),
      sparks: S.sparks, labels: S.labels ?? [],
    };
  }
  const [idArg, cmd, pickArg] = args, id = Number(idArg), C = charOf(id);
  if (cmd === 'list') return {
    id, name: C.name,
    moves: moveList(C).map((m, n) => ({ n, name: m.name, section: m.section, input: m.input ?? null, air: !!m.air,
      anims: m.anims, variants: (m.variants || []).map(v => v.label) })),
    groups: (animGroups(C)?.groups || []).map((g, gi) => ({ g: gi, name: g.name, items: g.items.map((it, n) => ({ n, name: it.name, anims: it.anims })) })),
    showcases: showcasesOf(C).map((s, n) => ({ n, name: s.name })),
    anim_groups: C.groups.map(g => g.filter(Boolean).length),
  };
  if (cmd !== 'plan') throw new Error('unknown command ' + cmd);
  const pick = JSON.parse(pickArg || '{}') as Pick | { t: 'clip'; gr: number; ix: number; n: number; hold?: boolean };
  if (pick.t === 'clip') {
    // an animation as a scene plays it (design/scene.ts): n game frames, round its loop or held
    const c = clipOf(C, pick.gr, pick.ix, pick.n, !!pick.hold);
    if (!c) throw new Error('no such animation: ' + pickArg);
    return { id, name: `${pick.gr}/${pick.ix}`, total: c.total, after: null,
      frames: c.body.map((_, t) => ({ k: frameIndex(c, t), layers: clipLayers(C, c, t).map(lay) })) };
  }
  const m = buildMove(C, pick);
  if (!m) throw new Error('no such move: ' + pickArg);
  const name = m.show?.name ?? m.list?.m.name ?? m.item?.it.name ?? (pick.t === 'anim' ? `${pick.gr}/${pick.ix}` : '');
  const frames = Array.from({ length: m.total }, (_, t) => ({ k: frameIndex(m, t), layers: moveLayers(C, m, t).map(lay) }));
  return { id, name, total: m.total, after: (m as any).after ?? null, frames };
}
main().then(out => process.stdout.write(JSON.stringify(out)), e => { process.stderr.write(String(e?.stack ?? e) + '\n'); process.exit(1); });

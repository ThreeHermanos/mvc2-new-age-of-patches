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
   piece's own size, and what it is ('body' for the character and his overlays); fixed: true for a
   piece whose facing the code fixes (sx is its way round with the character facing right: turn it
   over with him facing left); alpha: how solid it is drawn (0 to 1; 1 when absent).

   scenes lists the explorer's attacks and defences ({id, name}); scene gives one: {name, total,
   free, view, actors: [{id, name, colour}], frames: [[sprite...]], sparks, labels}. A scene's
   sprite is a layer as above plus {a, fx, fy, face, white, glow}: the actor, his feet's place on
   the stage (dots from the middle of the floor, y up), facing (1 right, -1 left), a hit's white
   flash, the invincibility glow, dim: true at half brightness (a hyper combo's stop: the scene's dim
   lists the stops, [{at, n, team}], the stage at half brightness in them); poses: each actor's [group, animation, frame into it, x, y, facing]
   a frame; push: each actor's push box a frame [centre x, half width, centre y, half height, stance]
   (push.ts: dots, y up), team: its side (0 the defender's); contacts: the hits, guards and throws
   the scene's rules played. tr: with True Reversals
   (the patch) or without; call: with Ryu's assist call. sceneset takes a list of scene queries
   and gives their scenes in one run. */
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { runInNewContext } from 'node:vm';
import { animAt, animGroups, buildMove, chain, moveList, type CharData, type Frame, type Pick } from '../web/src/moves/model';
import { clipLayers, clipOf, frameIndex, moveLayers, type Layer } from '../web/src/moves/render';
import { showcasesOf } from '../web/src/moves/showcase';
import { sceneCamera, viewShift } from '../web/src/design/camera';
import { decisionAt } from '../web/src/design/decision';
import { secondSim } from '../web/src/design/secondsim';
import W2 from '../web/src/design/wakeup2.json';
import W3 from '../web/src/design/wakeup3.json';
import { ATTACKS, DEFENCES, resolve, sceneOf } from '../web/src/design/engine';
import { loadAll } from '../web/src/design/frames';
import { poseAt, sceneLayers, VIEW } from '../web/src/design/scene';
import { PUSH_BOX, playPush, pushBox, stanceOf } from '../web/src/design/push';
import { matrixOf, moveOf, profileOf, PSYLOCKE, withMeasured } from '../web/src/design/allchars';
import { pairScene } from '../web/src/design/pairscene';
import { cellScene, ownScene } from '../web/src/design/pairplay';
import { ownMatrixOf } from '../web/src/design/ownsets';
import OWNSETS from '../web/src/design/ownsets.json';
import { inflate } from '../web/src/moves/model';
import PROFILES from '../web/src/design/profiles.json';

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
const lay = (L: Layer) => ({ spr: L.fr[1], z: zrec(L.fr), x: L.x, y: L.y, pal: L.pal, sx: L.sx, sy: L.sy, kind: L.kind, name: L.name, ...(L.fixed ? { fixed: true } : {}), ...(L.alpha != null && L.alpha !== 1 ? { alpha: L.alpha } : {}) });

async function main(): Promise<unknown> {
  if (args[0] === 'scenes') return { attacks: ATTACKS.map(o => ({ id: o.id, name: o.name })), defences: DEFENCES.map(o => ({ id: o.id, name: o.name })) };
  if (args[0] === 'scene' || args[0] === 'sceneset') {
    const L = await loadAll();
    const one = (q: { a: string; d: string; tr?: boolean; call?: boolean; whole?: boolean }) => {
      const a = ATTACKS.find(o => o.id === q.a), d = DEFENCES.find(o => o.id === q.d);
      if (!a || !d) throw new Error(`no such scene: ${JSON.stringify(q)} (attacks: ${ATTACKS.map(o => o.id)}; defences: ${DEFENCES.map(o => o.id)})`);
      const out = resolve(a, d, { tr: q.tr ?? true, F: L.moves, call: !!q.call }), S = sceneOf(a, d, out, L, !!q.whole, decisionAt(W2 as never, W3 as never, a.id, d.id, q.tr ?? true, !!q.call));
      return dumpScene(S, { name: `${d.name} against ${a.name}`, verdict: (out as any).title ?? null, side: out.side, short: out.short, ev: out.ev, hitEnd: (S as any).hitEnd ?? null });
    };
    // sceneset: a list of scenes, one run
    return args[0] === 'scene' ? one(JSON.parse(args[1] || '{}')) : (JSON.parse(args[1]) as any[]).map(one);
  }
  // second / secondset: the second step's scenes (secondsim.ts), state st, Magneto's m, Ryu's r,
  // from the end of the first level of cell (st's attack, d0) as one clip
  if (args[0] === 'second' || args[0] === 'secondset') {
    const L = await loadAll();
    const one = (q: { st: string; m: string; r: string; d0?: string; tr?: boolean; part?: 'first' | 'next' | 'plan' | 'rules' }) => {
      const S = secondSim(W2 as never, q.st, q.m, q.r, L, q.d0, q.tr, q.part);
      if (!S) return null;
      const st = (W2 as any).states[q.st], c = st.cells[q.m][q.r];
      return dumpScene(S, { name: `${q.st}: ${q.m} against ${q.r}`, verdict: c.k, cell: c, state: { a: st.a, d: q.d0 ?? st.d, kind: st.kind ?? 'block', call: !!st.call, free: st.free, contact: st.contact },
        hitEnd: S.decide, joined: S.joined });
    };
    return args[0] === 'second' ? one(JSON.parse(args[1] || '{}')) : (JSON.parse(args[1]) as any[]).map(one);
  }
  // pair: an any-pair scene (pairscene.ts, the attacker's setup against the defender's answer,
  // from both characters' own data and profile.ts), played as the explorer plays it (pairplay.ts):
  // {"att":0x2C,"def":0x27,"a":"meaty","d":"srk","tr":true}. own: a is one of the attacker's own setups
  // (ownsets.ts: flyhi, proj, air0, ...)
  if (args[0] === 'pair') {
    const q = JSON.parse(args[1] || '{}') as { att: number; def: number; a: string; d: string; tr?: boolean; own?: boolean; rules?: boolean };
    const B = (PROFILES as any).default ?? PROFILES;
    const prof = (id: number) => ({ ...profileOf(charOf(id), win.MVC2_NORMALS?.[id], win.MVC2_MOVE_LIST?.[id]), kd: B.chars.find((c: any) => c.id === id)?.kd ?? null });
    const A = prof(q.att), D = prof(q.def), PC = charOf(PSYLOCKE), psy = moveOf(PC, 'Psy-Blade', [[21, 12]], 60);
    const cast = async (id: number) => { const C = charOf(id); return { C, pix: await inflate(C.pixels) }; };
    const casts = { A: await cast(q.att), D: await cast(q.def), psy: await cast(PSYLOCKE) }, tr = !!q.tr && q.d === 'srk';
    const own = q.own ? ownMatrixOf(A, D, psy, ((OWNSETS as any).default ?? OWNSETS).moves, B.measured ?? null) : null;
    const Mx = withMeasured(matrixOf(A, D, psy), B.measured ?? null), o = own?.attacks.find(x => x.id === q.a);
    const cell = (own ?? Mx).cells.find(c => c.a === q.a && c.d === q.d && c.tr === tr);
    if (!cell || own && !o) throw new Error(`no cell ${q.a} against ${q.d} for ${A.name} and ${D.name}`);
    const S = o ? ownScene(o, cell, A, D, psy, ((OWNSETS as any).default ?? OWNSETS).moves, casts)
      : q.rules === false ? pairScene(cell, A, D, Mx.pair, psy, casts) : cellScene(cell, A, D, Mx.pair, psy, casts);
    return dumpScene(S, { name: `${D.name} ${q.d} against ${A.name} ${q.a}`, verdict: cell.title, ev: cell.ev });
  }
  function dumpScene(S: any, head: Record<string, unknown>) {
      return {
        ...head, total: S.total, free: S.free, view: VIEW,
        actors: S.actors.map(x => ({ id: x.C.id, name: x.C.name, colour: x.colour, front: !!x.front, segs: x.segs })),
        frames: Array.from({ length: S.total }, (_, t) => sceneLayers(S, t).map(D =>
          ({ a: D.k, ...lay(D.L), fx: D.x, fy: D.y, face: D.face, white: D.white, glow: D.glow, ...(D.dim ? { dim: true } : {}) }))),
        // a hyper combo's stop: the frames the stage is at half brightness, the team drawn dim
        ...(S.dim?.length ? { dim: S.dim } : {}),
        // a hyper combo's background: the frames it shows
        ...(S.bg?.length ? { bg: S.bg } : {}),
        // each actor's pose a frame: [group, animation, frame into it, x, y, facing], or null
        poses: S.actors.map(x => Array.from({ length: S.total }, (_, t) => {
          const p = poseAt(x, t); return p ? [p.s.g, p.s.i, p.e, p.x, p.y, p.s.face] : null;
        })),
        push: S.actors.map(x => Array.from({ length: S.total }, (_, t) => {
          const p = poseAt(x, t); if (!p || !p.fr) return null;
          const st = stanceOf(p.s.g, p.s.i, p.y), b = pushBox(x.C, st, p.x, p.y, p.s.face);
          return b ? [b.x, b.w, b.y, b.h, st] : null;
        })),
        teams: S.actors.map(x => x.team ?? null),
        sparks: S.sparks, labels: S.labels ?? [], contacts: (S as any).contacts ?? [],
        // the game's camera (camera.ts): the eye across and its rise, in dots, a frame
        cam: sceneCamera(S).map(c => [Math.round(c.x * 10) / 10, Math.round(c.rise * 10) / 10, c.follow ?? null]),
        // the drawn view's shift a frame, in dots [across, up]: the eye's motion from frame 1
        // (camera.ts viewShift); the renderers move the view by it
        shift: (() => { const c = sceneCamera(S); return Array.from({ length: S.total }, (_, t) => { const v = viewShift(c, t, S.free - 1); return [v.x, v.y]; }); })(),
      };
  }
  // pushboxes: a character's push boxes (stand, crouch, air, down: [centre x, half width, centre y,
  // half height], dots, y up)
  if (args[1] === 'pushboxes') { const C = charOf(Number(args[0])); return [0, 1, 2, 3].map(k => C.boxes[PUSH_BOX + k] ?? null); }
  const [idArg, cmd, pickArg] = args, id = Number(idArg), C = charOf(id);
  if (cmd === 'list') return {
    id, name: C.name,
    moves: moveList(C).map((m, n) => ({ n, name: m.name, section: m.section, input: m.input ?? null, air: !!m.air,
      anims: m.anims, variants: (m.variants || []).map(v => v.label) })),
    groups: (animGroups(C)?.groups || []).map((g, gi) => ({ g: gi, name: g.name, items: g.items.map((it, n) => ({ n, name: it.name, anims: it.anims })) })),
    showcases: showcasesOf(C).map((s, n) => ({ n, name: s.name })),
    anim_groups: C.groups.map(g => g.filter(Boolean).length),
  };
  // chain: an animation's frames as a clip plays them ({g, i}): [game frames, sprite, the 20 bytes]
  if (cmd === 'chain') { const q = JSON.parse(pickArg || '{}'); const p = animAt(C, q.g, q.i); return p ? chain(C, p).frames : null; }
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

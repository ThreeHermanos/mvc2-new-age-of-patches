/* The recorded scenes the explorer plays (web/src/design/traced.ts, docs/wakeup) against the cells they are
   shown for: every cell of Magneto's pages has one, every fighter in it is drawn on every frame, and the hit,
   block or throw the cell's verdict names is among the scene's contacts on its frame. A cell that names none has
   none in its whole recording but a block, or a hit its own words give to the armour. The scene stopped on its
   first decision (web/src/design/decided.ts) shows that contact and none of anyone else's after it; its frames
   after the decision are listed by kind of result.

     cd web && npx rolldown ../tests/autotest/traced_check.ts -o ../build/traced_check.mjs --format esm
     node ../build/traced_check.mjs ../docs [defender ...] [--show] [--call]

   --call: the cells with the defender's assist called (web/src/design/called.ts), Magneto's and Sentinel's. --att=<slug>: that attacker's cells. */
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { runInNewContext } from 'node:vm';
import type { CharData, ListMove, NormalPlay } from '../../web/src/moves/model';
import { PSYLOCKE, moveOf, profileOf, tagPartnerOf, type Measured, type Profile } from '../../web/src/design/allchars';
import { ownMatrixOf, type Extras } from '../../web/src/design/ownsets';
import { withCall } from '../../web/src/design/called';
import { decidedAt, firstDecision } from '../../web/src/design/decided';
import { poseAt } from '../../web/src/design/scene';
import { tracedScene } from '../../web/src/design/traced';

const args = process.argv.slice(2), show = args.includes('--show'), call = args.includes('--call'), [docs, ...only] = args.filter(a => !a.startsWith('--'));   // (--att=<slug>: that attacker's)
const win: Record<string, any> = {};
(globalThis as any).window = win;
const load = (f: string) => { const p = join(docs, f); if (existsSync(p)) runInNewContext(readFileSync(p, 'utf8'), { window: win }); };
for (const f of readdirSync(docs).filter(f => /^(move_|anim_groups|palette_names).*\.js$/.test(f)).sort()) load(f);
const charOf = (id: number): CharData => { if (!win.MVC2_SPRITES?.[id]) load(`sprites/PL${id.toString(16).toUpperCase().padStart(2, '0')}.js`); return win.MVC2_SPRITES[id]; };
const json = (f: string) => JSON.parse(readFileSync(join(docs, '..', 'web', 'src', 'design', f), 'utf8'));
const bundle = json('profiles.json') as { chars: Profile[]; measured?: Measured }, X = (json('ownsets.json') as { moves: Extras }).moves;
const prof = (id: number): Profile => ({ ...profileOf(charOf(id), win.MVC2_NORMALS?.[id] as Record<string, NormalPlay[]>, win.MVC2_MOVE_LIST?.[id] as ListMove[]), kd: bundle.chars.find(c => c.id === id)!.kd });
const cast = (id: number) => ({ C: charOf(id), pix: new Uint8Array(0) });
const psy = moveOf(charOf(PSYLOCKE), 'Psy-Blade', [[21, 12]], 60);
const bad: Record<string, string[]> = {};
let n = 0, none = 0;
/** 0: the attacker, 1: the defender, 2: Psylocke, 3: the defender's partner or assist (traced.ts gives the attacker's side team 1) */
const who = (l: { point?: boolean; team?: 0 | 1 }[], k: number) => l[k].team === 1 ? (l[k].point ? 0 : 2) : l[k].point ? 1 : 3;
const after: Record<string, number[]> = {};
const atts = args.filter(a => a.startsWith('--att=')).map(a => a.slice(6)), ids = bundle.chars.filter(c => atts.length ? atts.includes(c.slug) : c.id === 0x2C || call && c.id === 0x34).map(c => c.id);
for (const A of ids.map(prof)) for (const D0 of bundle.chars) {
  if (D0.slug === 'ryu' && A.slug === 'magneto' || only.length && !only.includes(D0.slug)) continue;
  if (existsSync(join(docs, `wakeup/${A.slug}_cells.js`)) && !win.MVC2_ATT?.[A.slug]) load(`wakeup/${A.slug}_cells.js`);
  const file = `${A.slug}_${D0.slug}${call ? '_call' : ''}`;
  load(`wakeup/${file}.js`);
  const T = win.MVC2_WAKEUP?.[file], D = prof(D0.id), casts = { A: cast(A.id), D: cast(D0.id), psy: cast(PSYLOCKE), cap: cast(tagPartnerOf(D0.id)) };
  const M = ownMatrixOf(A, D, psy, X, bundle.measured ?? null);
  for (const c of (call ? withCall(M, D) : M).cells) {
    if (c.short === 'n/a' || call && c.d === 'tag') continue;
    const say = (w: string) => (bad[`${c.a}: ${w}`] ??= []).push(`${call ? A.slug + ' ' : ''}${D0.slug}/${c.d}${c.tr ? '/tr' : ''}`);
    const S = T && tracedScene(T, c, D, casts);
    if (!S) { none++; say('no recording'); continue; }
    n++;
    let lost = 0;
    for (const x of S.actors) for (let t = 0; t < S.total; t++) { const p = poseAt(x, t); if (p && (!p.fr || !Number.isFinite(p.x + p.y))) lost++; else if (!p && x.point && !(c.d === 'tag')) lost++; }
    if (lost) say('a fighter is not drawn');
    const F = firstDecision(S, c), named = decidedAt(c), t0 = (named ?? 1) + S.free - 1, last = F.total - 1;
    (after[`${c.ev.k}${named == null ? ' (no contact)' : ''}`] ??= []).push(last - t0);
    if (named != null && last < Math.min(t0 + 4, S.total - 1)) say('stopped: ends before the decision is seen');
    if (named != null && c.ev.k !== 'tech' && !F.contacts!.some(q => Math.abs(q.at - t0) <= 1)) say(`stopped: ${c.ev.k}: no contact on the deciding frame`);
    // (the whole recording, past the stop: a hit there that the cell's result leaves out)
    // (a hit the defender's armour takes, where the cell's own words say so, is no hit)
    const told = (q: { at: number; armour?: boolean }) => !!q.armour && new RegExp(`armour takes the hits? on [\\d, and]*\\b${q.at - S.free + 1}\\b`).test(c.title);
    if (named == null) for (const q of S.contacts!.filter(q => q.at >= S.free && q.kind !== 'guard' && !told(q)).slice(0, 1)) say(`${c.ev.k}, ${c.short}: a ${q.kind} by ${['the attacker', 'the defender', 'Psylocke', 'the partner'][who(S.actors, q.att)]} on ${['the attacker', 'the defender', 'Psylocke', 'the partner'][who(S.actors, q.def)]} in a cell that names none`);
    // (and a hit before the one it names: what armour takes decides nothing, a tech answers a grab, and a trade names both its hits)
    const first = c.ev.k === 'trade' ? c.ev.at + S.free - 1 : t0;
    if (named != null && c.ev.k !== 'tech') for (const q of S.contacts!.filter(q => q.at >= S.free && q.at < first - 1 && q.kind !== 'guard' && !q.armour && !new RegExp(`\\bon (frame )?${q.at - S.free + 1}\\b`).test(c.title)).slice(0, 1)) say(`${c.ev.k}, ${c.short}: a ${q.kind} by ${['the attacker', 'the defender', 'Psylocke', 'the partner'][who(S.actors, q.att)]} before the one it names`);
    const e = c.ev as { k: string; at?: number; grab?: number }, want = e.grab ?? e.at;
    if (want == null || e.k === 'none' || e.k === 'esc') continue;
    const near = S.contacts!.map(q => q.at - S.free + 1), ds = near.map(f => Math.abs(f - want)), m = Math.min(99, ...ds);
    if (m > 0) say(m > 90 ? `${e.k}: no contact` : `${e.k}: nearest contact ${m > 3 ? 'over 3' : m} frame(s) off`);
  }
}
for (const [k, l] of Object.entries(bad).sort((u, v) => v[1].length - u[1].length)) console.log(`${String(l.length).padStart(5)} ${k}${show ? `\n        ${l.slice(0, 40).join(' ')}` : ''}`);
for (const [k, l] of Object.entries(after)) { l.sort((p, q) => p - q); console.log(`      ${k}: stopped ${l[0]} to ${l[l.length - 1]} frames on, ${l[l.length >> 1]} in the middle (${l.length})`); }
console.log(`${n} recorded scenes, ${none} cells without one`);

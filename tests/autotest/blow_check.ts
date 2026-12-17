/* Holds blow.ts (a launch or air hit from the game's code) to the Flycast traces: every airHit of
   measured_motion.json, frame by frame from the contact, until the screen's edge holds him (his
   step across leaves the code's), a later hit of the move stops him (a second hit stop), or he
   lands. Prints, per trace, the record, the attacker's step added and the largest differences.
   - The attacker's speed (blow_spd_nml adds it) is its step on the contact frame. The traces don't
     say which frame of the move hit, so the check takes the step of the attacker's own measured path
     (paths) nearest to what the trace's first step needs, and says which.
   - A "/g" trace (launched by a later hit, out of the ground reaction) starts mid-flight: it is
     lined up on the code's frame at its first height.
     npx rolldown ../tests/autotest/blow_check.ts -o ../build/blow_check.mjs --format esm && node ../build/blow_check.mjs [-v] */
import M from '../../web/src/design/measured_motion.json';
import { blowPath, type BlowRow } from '../../web/src/design/blow';
import { recordOf } from '../../web/src/design/hitsim';
import { animAt, chain, dur } from '../../web/src/moves/model';
import { loadedFrom } from './node_loaded';

const L = await loadedFrom(new URL('../docs/', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const MM = M as unknown as { airHit: Record<string, { rows: number[][]; from?: [number, number]; after?: number }>; paths: Record<string, Record<string, number[][]>> };
const verbose = process.argv.includes('-v');
let bad = 0;
for (const [key, v] of Object.entries(MM.airHit)) {
  const [att, g, i, def, kind] = key.split('/');
  const A = L.chars[+att]?.C; if (!A) { console.log(key, 'no data'); continue; }
  const r = recordOf(A, +g, +i); if (!r) { console.log(key, 'no record'); continue; }
  // a trace measure_motion.py gave the wrong attacker (it takes the nearest one in an attack: the
  // Corridor out while Magneto's s.LP hit): the same rows as another's
  const twin = Object.keys(MM.airHit).find(k => k < key && JSON.stringify(MM.airHit[k].rows) === JSON.stringify(v.rows));
  if (twin) { console.log(`--  ${key}: the same rows as ${twin}, the attacker misread`); continue; }
  const rows = v.rows, lifted = kind === 'g', isAir = !kind && rows[0][1] >= 10 && rows[0][1] <= 12;
  // his height when hit: where he lands, below the hit's place (an air hit; the trace's last rows)
  const y0 = isAir && rows[rows.length - 1][0] !== 13 ? Math.max(0, -rows[rows.length - 1][4]) : 0;
  const D = L.chars[+def]?.C, c30 = D && animAt(D, 13, 30) ? chain(D, animAt(D, 13, 30)) : null;
  const recoverLen = c30 ? c30.frames.reduce((n, f) => n + dur(f), 0) : undefined;
  const base = { rec: r[1], def: +def, att: +att, air: isAir, crouch: key.endsWith('/c'), y0, recoverLen };
  const p = blowPath(base, rows.length + 40);
  if (!p) { console.log(`--  ${key} (rec ${r[0]}): no flight (reaction ${parseInt(r[1].substr(2, 2), 16) & 31})`); continue; }
  // where each starts moving: the code's first frame after the hit stop (the trace's rows start on
  // the contact frame too)
  const first = (q: (number[] | BlowRow)[]) => q.findIndex((o, k) => k > 0 && (Math.abs(o[4] - q[k - 1][4]) > 0.01 || Math.abs(o[3] - q[k - 1][3]) > 1.5));
  const m0 = lifted ? 0 : first(p.rows);
  // the trace's frames before a later hit stops him (the same height two frames running, aloft)
  let fit = 1;
  while (fit < 5 && m0 + fit < rows.length && !(rows[m0 + fit][4] > 1 && Math.abs(rows[m0 + fit][4] - rows[m0 + fit - 1][4]) < 0.01)) fit++;
  // the attacker's step (none, or one of its own path's), and for a "/g" trace the code's frame it
  // starts on: whichever fits the trace's first frames best
  const own = MM.paths[att]?.[`${g}/${i}`] ?? [];
  const steps: (number[] | null)[] = [null, ...own.slice(1).map((o, k) => [o[0] - own[k][0], o[1] - own[k][1]])];
  let best = { e: Infinity, path: p, p0: first(p.rows), step: null as number[] | null, at: -1 };
  steps.forEach((st, at) => {
    const q = st ? blowPath({ ...base, attVx: st[0], attVy: st[1] }, rows.length + 40)! : p, q0 = first(q.rows);
    for (const p0 of lifted ? q.rows.map((_, j) => j).filter(j => j >= q0 && j + fit <= q.rows.length) : [q0]) {
      let e = 0;
      for (let k = 1; k < fit; k++) {
        e += Math.abs((rows[m0 + k][4] - rows[m0][4]) - (q.rows[p0 + k][4] - q.rows[p0][4]));
        e += Math.abs((rows[m0 + k][3] - rows[m0][3]) - (q.rows[p0 + k][3] - q.rows[p0][3]));
      }
      if (e < best.e - 1e-6) best = { e, path: q, p0, step: st, at };
    }
  });
  const { path, p0, step } = best;
  const note = step ? `; attacker step ${step[0].toFixed(2)},${step[1].toFixed(2)} (its path's frame ${best.at})` : '';
  const ox = rows[m0][3] - path.rows[p0][3], oy = lifted ? rows[0][4] - path.rows[p0][4] : 0;
  let dx = 0, dy = 0, n = 0, anim = 0, wall = -1, stop = -1;
  const lines: string[] = [];
  for (let k = 0; m0 + k < rows.length && p0 + k < path.rows.length; k++) {
    const a = rows[m0 + k], b = path.rows[p0 + k];
    if (a[0] !== 13 && !(a[0] === 1 && (a[1] === 11 || a[1] === 3))) break;
    // a later hit: he stops in the air (the same height two frames running, off the floor)
    if (k > 0 && a[4] > 1 && Math.abs(a[4] - rows[m0 + k - 1][4]) < 0.01) { stop = k; break; }
    const stepA = k ? a[3] - rows[m0 + k - 1][3] : 0, stepB = k ? b[3] - path.rows[p0 + k - 1][3] : 0;
    if (wall < 0 && k > 0 && Math.abs(stepA - stepB) > 0.6) wall = k;
    const ex = wall < 0 ? Math.abs(a[3] - b[3] - ox) : 0, ey = Math.abs(a[4] - b[4] - oy);
    dx = Math.max(dx, ex); dy = Math.max(dy, ey); n++; if (a[1] !== b[1]) anim++;
    if (verbose) lines.push(`  ${k}: trace ${a[0]}/${a[1]} ${a[3].toFixed(1)},${a[4].toFixed(1)}  code ${b[0]}/${b[1]} ${(b[3] + ox).toFixed(1)},${(b[4] + oy).toFixed(1)}`);
  }
  const ok = dx < 1 && dy < 1;
  if (!ok) bad++;
  console.log(`${ok ? 'ok ' : 'OFF'} ${key} (rec ${r[0]}): ${n} frames${stop >= 0 ? ' to the next hit' : ''}, across ${dx.toFixed(2)}${wall >= 0 ? ` (to the edge, frame ${wall})` : ''}, up ${dy.toFixed(2)}, ${anim} animations differ; code ${path.kind}${note}`);
  if (verbose) console.log(lines.join('\n'));
}
console.log(`${bad} off`);

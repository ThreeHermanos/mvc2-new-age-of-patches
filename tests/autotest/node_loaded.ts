/* The explorer's character data (frames.ts loadAll) under node, for the scene checks: the site's
   data files in docs/ (move_*.js, anim_groups.js, palette_names.js and sprites/PLxx.js, made by
   tools/sprite_dump.py) run as the page runs them. engine.ts sceneOf needs it: its rules read each
   animation's frames and boxes. The same loader as tools/sprite_plan.ts. */
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { runInNewContext } from 'node:vm';
import { loadAll, type Loaded } from '../../web/src/design/frames';

export async function loadedFrom(docs: string): Promise<Loaded> {
  const win: Record<string, unknown> = {};
  const g = globalThis as Record<string, unknown>;
  g.window = win;
  const load = (f: string) => { const p = join(docs, f); if (!existsSync(p)) return false; runInNewContext(readFileSync(p, 'utf8'), { window: win }); return true; };
  // the site's loadScript() puts a <script> in the page: here it runs the file
  g.document = {
    createElement: () => ({ remove() {} }),
    head: { appendChild(s: { src: string; onload: () => void; onerror: () => void }) { setTimeout(() => load(s.src) ? s.onload() : s.onerror()); } },
  };
  for (const f of readdirSync(docs).filter(f => /^(move_|anim_groups|palette_names).*\.js$/.test(f)).sort()) load(f);
  return loadAll();
}

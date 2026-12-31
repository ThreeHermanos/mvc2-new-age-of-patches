import { defineConfig, type Plugin } from 'vite';
import react from '@vitejs/plugin-react';
import { viteSingleFile } from 'vite-plugin-singlefile';
import fs from 'node:fs';
import path from 'node:path';

/* Six pages, each built into one self-contained file (the script and styles inlined):
     npm run build        patch_notes.html → ../patch_notes.html (the players' page), then Mod Builder
     --mode builder       mod_builder.html → ../mod_builder.html (Mod Builder)
     --mode moves         moves.html       → ../docs/moves.html (move viewer)
     --mode memory        memory_map.html  → ../docs/memory_map.html (memory map)
     --mode sources       sources.html     → ../docs/sources.html (sources)
     --mode design        design.html      → ../docs/design.html (game mechanics: the design document)
   A build writes its one file and touches nothing else in the repo. With SITE_OUT set
   (tools/build_site.py) the same pages go into that folder instead, for a static website. */
const PAGES: Record<string, [string, string]> = {
  production: ['patch_notes.html', '..'],
  builder: ['mod_builder.html', '..'],
  moves: ['moves.html', '../docs'],
  memory: ['memory_map.html', '../docs'],
  sources: ['sources.html', '../docs'],
  design: ['design.html', '../docs'],
};

const DOCS = path.resolve(__dirname, '../docs');
const TYPES: Record<string, string> = { '.js': 'text/javascript; charset=utf-8', '.json': 'application/json' };

/** `npm run dev`: the patch notes at the root too, and the move viewer's data and sprites
 *  (move_names.js, move_sequences*.js, anim_audit.js, move_list.js, move_effects.js, palette_names.js, sprites/) served from docs/, where the
 *  built page finds them beside it */
const devPages: Plugin = {
  name: 'dev-pages',
  configureServer(server) {
    server.middlewares.use((req, res, next) => {
      const url = req.url ?? '/';
      if (url === '/' || url.startsWith('/?')) { req.url = '/patch_notes.html' + url.slice(1); return next(); }
      const p = decodeURIComponent(url.split('?')[0]).replace(/^\/docs\/sprites\//, '/sprites/');
      if (/^\/(move_names|move_sequences|move_sequences_hand|anim_audit|move_list|move_effects|palette_names|anim_groups)\.js$/.test(p) || /^\/sprites\/[\w.-]+\.js$/.test(p)) {
        const file = path.join(DOCS, p);
        if (!file.startsWith(DOCS) || !fs.existsSync(file)) { res.statusCode = 404; return res.end(); }
        res.setHeader('Content-Type', TYPES[path.extname(file)] ?? 'application/octet-stream');
        return void fs.createReadStream(file).pipe(res);
      }
      next();
    });
  },
};

export default defineConfig(({ mode }) => {
  const [input, dir] = PAGES[mode] ?? PAGES.production;
  // SITE_OUT: build into a website folder instead (tools/build_site.py), the same layout:
  // the patch notes at its top, the tools in its docs/
  const site = process.env.SITE_OUT;
  const outDir = site ? path.resolve(site, dir === '..' ? '.' : 'docs') : dir;
  return {
    base: './',
    plugins: [react(), viteSingleFile(), devPages],
    build: { outDir, emptyOutDir: false, rollupOptions: { input } },
  };
});

"""Builds the whole website into one folder of static files, ready for any static host
(Amazon S3, Cloudflare Pages, Netlify, a plain web server):

    site/
      index.html            the patch notes again, for the folder's own address
      patch_notes.html      the players' page, with links to the two tools
      mod_builder.html      Mod Builder: sets of patches saved by name
      docs/moves.html       the move viewer
      docs/memory_map.html  the memory map
      docs/sources.html     the sources
      docs/design.html      the game mechanics (the design document and the wake-up explorer)
      docs/*.js             the move viewer's data (move_list.js, move_effects.js, ...)
      docs/wakeup/*.js      the wake-up explorer's recorded scenes, a file a pair (tests/autotest/cast_scenes.py)
      docs/sprites/*.js     the sprites, from your disc (tools/sprite_dump.py)

    python tools/build_site.py [OUT] [--no-sprites] [--gzip]

OUT is site/ in the repo by default (it is in .gitignore). The pages are the same React app as
web/, built with SITE_OUT so nothing in the repo changes. --no-sprites leaves the sprites out:
the move viewer then says how to make them. --gzip writes every file gzip-compressed under its
own name (sprites shrink to about a quarter), for a host that serves files as stored: upload
them with Content-Encoding: gzip (see docs/hosting.md).

The sprites are the game's own art, read from your copy of the disc. They are not in the repo;
putting them on a public website is your call.
"""
import gzip, os, re, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB, DOCS = os.path.join(ROOT, 'web'), os.path.join(ROOT, 'docs')
# the move viewer's data, loaded beside docs/moves.html (web/src/moves/model.ts)
DATA = ['move_names.js', 'move_sequences.js', 'move_sequences_hand.js', 'anim_audit.js', 'move_list.js',
        'move_effects.js', 'palette_names.js', 'anim_groups.js']
# index.html is the patch notes, served at the folder's address. A host can serve it without the
# folder's slash (example.com/mvc2-new-age-of-patches), and the browser then reads relative links
# from the folder above (docs/moves.html as example.com/docs/moves.html): this puts the slash
# back, without reloading, before anything is read
SLASH = ("<script>(function(l){if(!/\\/$|\\.[a-z0-9]+$/i.test(l.pathname))"
         "history.replaceState(null,'',l.pathname+'/'+l.search+l.hash)})(location)</script>")
# a home folder's path in a file would give away whose computer built it
LOCAL = re.compile(r'[A-Za-z]:[\\/]+Users[\\/]|/home/[^/\s]+/|/Users/[^/\s]+/')


def build(out):
    npx = 'npx.cmd' if os.name == 'nt' else 'npx'
    env = dict(os.environ, SITE_OUT=out, VITE_SITE_TOOLS='1')
    subprocess.run([npx, 'tsc', '--noEmit'], cwd=WEB, check=True)
    for mode in ('production', 'builder', 'moves', 'memory', 'sources', 'design'):
        subprocess.run([npx, 'vite', 'build', '--mode', mode, '--logLevel', 'warn'], cwd=WEB, env=env, check=True)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    sprites, gz = '--no-sprites' not in sys.argv, '--gzip' in sys.argv
    out = os.path.abspath(args[0] if args else os.path.join(ROOT, 'site'))
    if os.path.exists(out):
        if not os.path.exists(os.path.join(out, 'patch_notes.html')) and os.listdir(out):
            sys.exit('%s is not empty and is not a site this tool built: give another folder' % out)
        shutil.rmtree(out)
    os.makedirs(os.path.join(out, 'docs'))
    build(out)
    with open(os.path.join(out, 'patch_notes.html'), encoding='utf-8') as f: notes = f.read()
    head = re.search(r'<head[^>]*>', notes, re.I)
    if not head: sys.exit('patch_notes.html has no <head>')
    with open(os.path.join(out, 'index.html'), 'w', encoding='utf-8') as f:
        f.write(notes[:head.end()] + '\n' + SLASH + notes[head.end():])
    missing = [n for n in DATA if not os.path.exists(os.path.join(DOCS, n))]
    if missing: print('not in docs/ (run the tools that make them):', ', '.join(missing))
    for n in DATA:
        if n not in missing: shutil.copy2(os.path.join(DOCS, n), os.path.join(out, 'docs', n))
    if os.path.isdir(os.path.join(DOCS, 'wakeup')):
        shutil.copytree(os.path.join(DOCS, 'wakeup'), os.path.join(out, 'docs', 'wakeup'))
    if sprites:
        src = os.path.join(DOCS, 'sprites')
        if not os.path.exists(os.path.join(src, 'index.js')):
            print('docs/sprites/ is missing: run python tools/sprite_dump.py first, or pass --no-sprites')
        else:
            shutil.copytree(src, os.path.join(out, 'docs', 'sprites'))
    bad, total, n = [], 0, 0
    for d, _, fs in os.walk(out):
        for f in fs:
            p = os.path.join(d, f)
            with open(p, 'rb') as h: b = h.read()
            if LOCAL.search(b.decode('utf-8', 'replace')): bad.append(os.path.relpath(p, out))
            if gz:
                with open(p, 'wb') as h: h.write(gzip.compress(b, 9, mtime=0))
            total += os.path.getsize(p); n += 1
    print('%d files, %.1f MB%s in %s' % (n, total / 1e6, ' (gzip)' if gz else '', out))
    if bad:
        print('these files hold a path on this computer: fix them before publishing:\n  ' + '\n  '.join(bad))
        sys.exit(1)


if __name__ == '__main__':
    main()

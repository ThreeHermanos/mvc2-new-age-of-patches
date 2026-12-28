"""Films tests as finished clips, with the game's sound, beside whatever else is running.

  python tools/autotest/film.py kos -k "struck before rogue"          one clip, 1280x960, 60 fps
  python tools/autotest/film.py kos teabagclip --out ../clips         every test of two files
  python tools/autotest/film.py kos -k rogue --draft --out ../clips   640x480, for a draft: quicker
  python tools/autotest/film.py --drafts ../clips                     the clips there that are still drafts
  python tools/autotest/film.py kos -k rogue --no-sound               the pictures only
  python tools/autotest/slots.py                                      who is filming, who is waiting

or from Python:

  import film
  for c in film.film('kos', k=['rogue'], out='clips'):
      print(c['test'], c['path'], c['problems'])

The names are tests/autotest/test_NAME.py files, and -k picks tests whose title or feature has the
text. A test plays in Flycast twice: once with the emulator held for every picture, and once at
normal speed for the sound (sound.py). Every Flycast waits for one of the PC's slots (slots.py),
so any number of sessions can call this at the same time, each from its own checkout.

A draft clip has the same frames and sound as the full-size one, so a video can be put together from
drafts. Film every clip of it at full size before its final render: --drafts lists the ones that are left.

A clip is finished when its test passed, every picture was taken and its sound was recorded at
normal speed: anything else is in its 'problems', and the exit code is 1.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

FULL, DRAFT = 960, 480      # a clip's height: finished, and for a draft
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
REPORT = ROOT / 'build' / 'autotest' / 'film.json'


def film(*files, k=(), sound=True, height=FULL, jobs=3, out=None) -> list[dict]:
    """Film the tests; returns a dict for each: test, path (the clip, or None), result, detail, problems."""
    REPORT.unlink(missing_ok=True)
    cmd = [sys.executable, str(HERE / 'run.py'), '--video', '--video-sample', '0', '--height', str(height),
           '--jobs', str(jobs), '--report-name', REPORT.stem, *(['--sound'] if sound else [])]
    subprocess.run(cmd + [x for f in files for x in ('--file', f)] + [x for t in k for x in ('-k', t)], cwd=ROOT)
    if not REPORT.exists():
        raise SystemExit('nothing was filmed')
    done = []
    for r in json.loads(REPORT.read_text(encoding='utf-8')):
        if r['result'] == 'MANUAL':
            continue
        clip, snd, bad = r.get('clip') or {}, r.get('sound') or {}, []
        if r['result'] != 'PASS':
            bad.append(f"the test's result is {r['result']}: {r['detail']}")
        if not clip:
            bad.append('no clip')
        if clip.get('missing'):
            bad.append(f"{clip['missing']} pictures missing: each repeats the one before")
        if r['needs_recapture']:
            bad.append('pictures rejected: ' + r['captures']['bad'][0]['bad'])
        if sound and snd.get('problem'):
            bad.append('sound: ' + snd['problem'])
        path = snd.get('path') if sound else clip.get('path')
        path = path or clip.get('path')
        if path and out:
            name = re.sub(r'[^\w,.+ -]+', ' ', r['test']).strip() + '.mp4'
            Path(out).mkdir(parents=True, exist_ok=True)
            path = Path(shutil.copyfile(ROOT / path, Path(out) / name))
        done.append({'test': r['test'], 'path': str((ROOT / path).resolve()) if path else None, 'result': r['result'],
                     'detail': r['detail'], 'frames': clip.get('frames'), 'height': height, 'problems': bad})
    return done


def drafts(folder) -> list[Path]:
    """The clips in a folder, and the folders in it, that are smaller than a finished one."""
    small = []
    for f in sorted(Path(folder).rglob('*.mp4')):
        r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=height',
                            '-of', 'csv=p=0', str(f)], capture_output=True, text=True)
        h = re.match(r'\d+', r.stdout)
        if h and int(h[0]) < FULL:
            small.append(f)
    return small


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('files', nargs='*', help='tests/autotest/test_NAME.py files, by NAME')
    ap.add_argument('-k', action='append', default=[], help='only tests whose title or feature has this text')
    ap.add_argument('--no-sound', action='store_true')
    size = ap.add_mutually_exclusive_group()
    size.add_argument('--height', type=int, default=FULL, choices=(480, 960, 1440))
    size.add_argument('--draft', action='store_const', dest='height', const=DRAFT, help=f'the same as --height {DRAFT}')
    ap.add_argument('--drafts', metavar='FOLDER', help='film nothing: list the clips in this folder that are still drafts')
    ap.add_argument('--jobs', type=int, default=3, help='Flycasts this run may use at once (default 3)')
    ap.add_argument('--out', help='copy the finished clips here, named after their tests')
    a = ap.parse_args()
    if a.drafts:
        left = drafts(a.drafts)
        print('\n'.join(map(str, left)) or 'no drafts: every clip is full size')
        sys.exit(1 if left else 0)
    if not a.files:
        ap.error('name the test files to film')
    clips = film(*a.files, k=a.k, sound=not a.no_sound, height=a.height, jobs=a.jobs, out=a.out)
    print()
    for c in clips:
        print(f"{'ok ' if not c['problems'] else 'BAD'} {c['test']}: {c['path']}")
        for p in c['problems']:
            print('      ' + p[:300])
    sys.exit(1 if any(c['problems'] for c in clips) or not clips else 0)


if __name__ == '__main__':
    main()

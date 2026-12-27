"""The Parry demo, live: Flycast on the screen, playing a scripted scene over and over, or for you to play.

  python tools/autotest/parry_demo.py iron_man          Ryu parries Iron Man's Proton Cannon
  python tools/autotest/parry_demo.py ken               Ryu parries Ken's Shoryu Reppa
  python tools/autotest/parry_demo.py ken --no-taps     the same scene with no taps: the hyper hits
  python tools/autotest/parry_demo.py ken --practice    you play Ryu: every so often Ken taunts, then does
                                                        Shoryu Reppa, and you parry it (iron_man too)
  python tools/autotest/parry_demo.py team --practice   you play Ryu against Sentinel, Ryu and Chun-Li: whoever
                                                        is on point does Hyper Sentinel Force, light or heavy
                                                        Hadoukens, or Senretsukyaku. Snap in the one you want

It builds the disc first (quick_start, quick_training and parry, in build/parry_demo/). Then the scene
loops until you close the window. Each time round it prints how many hits were parried. Both pads are the
script's, except with --practice. The Flycast is a sandbox of its own, so your own Flycast and its settings
aren't touched.

--practice copies in your controller settings, and every controller plays side 1. The taunt comes 2 to 6
seconds after the last round, and the hyper starts the moment it ends, from wherever he stands and toward the
side you are on. Nobody is moved or tagged: snap in the one you want to practice against. Each round says how many hits
you parried, how early or late the tap that missed was, and how fast the game ran. --wait 1-3 changes the
seconds, --me CHARACTER who you play (--me random: a new team of three each time). --selftest has the script parry in your place (to test this script).

--stop-after S closes that Flycast after S seconds. --hidden plays it silently on a desktop you
don't see (to test this script).
"""
import os
import random
import shutil
import subprocess
import sys
import time
from pathlib import Path

os.environ.setdefault('AUTOTEST_VOLUME', '100')
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path[:0] = [str(HERE), str(ROOT / 'tools')]
import flycast  # noqa: E402
from char_table import IDS, NAMES, slug  # noqa: E402
from dsl import lua  # noqa: E402
from parry_scenes import FOES, SCENES, TEAMS, at, taps  # noqa: E402
from run import find_flycast, layout_syms  # noqa: E402

WORK = ROOT / 'build' / 'parry_demo'


def build(scene) -> Path:
    """The scene's disc: built again only when the scene, the patches or the tools changed."""
    disc = WORK / 'disc'
    args = ['quick_start', 'quick_training', 'parry', f"quick_start.p1={scene['p1']}", f"quick_start.p2={scene['p2']}"]
    newest = max(f.stat().st_mtime for f in (ROOT / 'tools').glob('*.py'))
    stamp, want = WORK / 'built.txt', ' '.join(args + [str(newest)])
    if not stamp.exists() or stamp.read_text() != want or not list(disc.glob('*.cue')):
        print('Building the disc ...', flush=True)
        WORK.mkdir(parents=True, exist_ok=True)
        stamp.unlink(missing_ok=True)
        r = subprocess.run([sys.executable, str(HERE / 'locked.py'), sys.executable, str(HERE / 'build.py'), str(disc), *args],
                           cwd=ROOT, capture_output=True, text=True, errors='replace')
        if r.returncode:
            sys.exit(r.stdout[-2000:] + r.stderr[-2000:])
        stamp.write_text(want)
    return disc


def main():
    args = sys.argv[1:]
    stop = None
    if '--stop-after' in args:
        i = args.index('--stop-after')
        stop = float(args[i + 1])
        del args[i:i + 2]
    wait, me = '2-6', None
    for name in ('--wait', '--me'):
        if name in args:
            i = args.index(name)
            wait, me = (args[i + 1], me) if name == '--wait' else (wait, args[i + 1])
            del args[i:i + 2]
    flags = {a for a in args if a in ('--no-taps', '--hidden', '--practice', '--selftest')}
    no_taps, hidden, practice = '--no-taps' in flags, '--hidden' in flags, '--practice' in flags
    if practice:
        no_taps = '--selftest' not in flags
    args = [a for a in args if a not in flags]
    if len(args) != 1 or args[0] not in ({**SCENES, **TEAMS} if practice else SCENES):
        sys.exit(__doc__)
    team = args[0] in TEAMS
    sc = dict(SCENES['ken'], name='The team', p2=TEAMS[args[0]]) if team else dict(SCENES[args[0]])
    # one scene's hyper only, or each character of the team in turn
    foes = [FOES[c] if team or i == 0 else False for i, c in enumerate(sc['p2'].split('+'))]
    if me == 'random':
        mine = random.sample(IDS, 3)
        sc['p1'] = '+'.join(slug(i) for i in mine)
        print('You play ' + ', '.join(NAMES[i] for i in mine) + '.', flush=True)
    elif me:
        sc['p1'] = '+'.join([me] + [c for c in ('ken', 'akuma', 'ryu') if c != me][:2])
    lo, hi = (round(float(x) * 60) for x in wait.split('-'))
    src = find_flycast(None)
    disc_dir = build(sc)
    disc = next(disc_dir.glob('*.cue'))
    sb = flycast.Sandbox(WORK, src, vsync=True, fast_boot=False)
    if hidden:
        os.environ['AUTOTEST_VOLUME'] = '0'
    sb.volume = int(os.environ['AUTOTEST_VOLUME'])
    sb.prepare()
    d = sb.dir
    try:
        for f in d.glob('events*.txt'):
            f.unlink()
        with open(sb.exe, 'r+b'):
            pass
    except PermissionError:
        sys.exit('A Parry demo is already playing. Close its window first.')
    cfg = (d / 'emu.cfg').read_text()
    if practice:
        for f in (src.parent / 'mappings').glob('SDL_*.cfg'):   # the person's pads, as they set them up
            if f.name != 'SDL_Keyboard.cfg':
                shutil.copy2(f, d / 'mappings' / f.name)
        for n in range(3):                                      # every pad on side 1
            cfg = cfg.replace(f'maple_sdl_joystick_{n} = 3', f'maple_sdl_joystick_{n} = 0')
    (d / 'emu.cfg').write_text(cfg.replace('width = 640', 'width = 1280').replace('height = 480', 'height = 960'))
    events = d / f'events{os.getpid()}.txt'
    events.write_text('')
    presses = lambda ps: lua([[f, k, list(b), n] for f, k, b, n in ps])
    (d / 'session.lua').write_text(
        f"EVENTS = [[{events.as_posix()}]]\nNAME = {lua(sc['name'])}\nGAP = {sc['gap']}\n"
        f"FOE = {presses(at(0, sc['foe']))}\nTAPS = {presses([] if no_taps else taps(sc))}\n"
        f"PUNISH = {presses(sc['punish'])}\nTOTAL = {len(sc['hits'])}\nLENGTH = {sc['length']}\n"
        f"TIMER = {layout_syms(disc_dir)['parry.table']}\nPAUSE = 60\n"
        f"WAIT_MIN = {lo}\nWAIT_MAX = {hi}\nSELFTEST = {lua('--selftest' in flags)}\nFOES = {lua(foes)}\n"
        + (HERE / 'parry_pads.lua').read_text(encoding='utf-8')
        + (HERE / ('parry_practice.lua' if practice else 'parry_demo.lua')).read_text(encoding='utf-8'), encoding='utf-8')
    for f in (d / 'states').glob('*.state'):
        f.unlink()
    if hidden:
        import hidden_desktop
        proc = hidden_desktop.launch([sb.exe, disc], d, dict(os.environ))
    else:
        # practice goes ahead of the tests that may be running, so its frames stay even
        first = getattr(subprocess, 'HIGH_PRIORITY_CLASS', 0) if practice else 0
        proc = subprocess.Popen([str(sb.exe), str(disc)], cwd=d, creationflags=first)
    print(f"{sc['name']}: {'practice' if practice else 'the scene'} starts in about 20 seconds and loops. "
          'Close the window to stop.', flush=True)
    end, seen = time.time() + stop if stop else None, 0
    try:
        while proc.poll() is None:
            if end and time.time() > end:
                break
            text = events.read_text(encoding='utf-8', errors='replace')
            cut = text.rfind('\n') + 1
            for line in text[seen:cut].splitlines():
                print(line, flush=True)
            seen = max(seen, cut)
            time.sleep(0.2)
    except KeyboardInterrupt:
        pass
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait()


if __name__ == '__main__':
    main()

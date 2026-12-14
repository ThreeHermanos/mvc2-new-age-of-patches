"""Record a person playing: Flycast on their screen, their pad on port A, and a
Lua recorder (record_play.lua) writing one CSV row a vblank.

  python tools/autotest/record_play.py DISC_FOLDER OUT.csv

DISC_FOLDER is a disc built with tools/autotest/build.py (quick_start puts the
fight on at boot). The Flycast is a sandbox of its own in DISC_FOLDER/../flycast:
the user's controller mappings are copied in, every pad drives port A (side 1),
the keyboard only has the hotkeys. At the fight's start the state is saved in
memory (F5): F8 loads it again (a reset to the round's start). Runs until the
window is closed.
"""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

os.environ['AUTOTEST_WINDOW'] = 'show'          # _tap posts to a window on the user's desktop
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import flycast  # noqa: E402
from run import find_flycast  # noqa: E402


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    disc_dir, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    disc = next(disc_dir.glob('*.cue'))
    src = find_flycast(None)
    sb = flycast.Sandbox(disc_dir.parent, src, vsync=True, fast_boot=False)
    sb.prepare()
    d = sb.dir
    for f in (src.parent / 'mappings').glob('SDL_*.cfg'):   # the user's pads, as they set them up
        if f.name != 'SDL_Keyboard.cfg':
            shutil.copy2(f, d / 'mappings' / f.name)
    cfg = (d / 'emu.cfg').read_text()
    for n in range(3):                                       # every pad on port A
        cfg = cfg.replace(f'maple_sdl_joystick_{n} = 3', f'maple_sdl_joystick_{n} = 0')
    cfg = cfg.replace('width = 640', 'width = 1280').replace('height = 480', 'height = 960')
    (d / 'emu.cfg').write_text(cfg)
    ready = d / 'ready.txt'
    ready.unlink(missing_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    lua = (f'OUT = [[{out.as_posix()}]]\nREADY_FILE = [[{ready.as_posix()}]]\n'
           + (HERE / 'record_play.lua').read_text(encoding='utf-8'))
    (d / 'session.lua').write_text(lua, encoding='utf-8')
    for f in (d / 'states').glob('*.state'):
        f.unlink()
    proc = subprocess.Popen([str(sb.exe), str(disc)], cwd=d)
    print(f'flycast pid {proc.pid}', flush=True)
    saved = False
    while proc.poll() is None:
        time.sleep(0.2)
        if not saved and ready.exists():
            time.sleep(1.0)                                  # the round's first frames
            wins = flycast._windows(proc.pid)
            if wins:
                flycast._tap(wins[0], *flycast.KEYS['save'])  # F5: the reset point (F8 loads it)
                saved = True
                print('READY: fight live, reset point saved (F8)', flush=True)
    print(f'flycast closed; recording in {out}', flush=True)


if __name__ == '__main__':
    main()

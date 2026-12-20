"""A sparring partner that knocks you down: Flycast on the screen with a Lua script
(knockdown_spar.lua) playing side 2, so one person can practise and watch get-ups.

  python tools/autotest/knockdown_spar.py DISC_FOLDER [--moves trip|throw|trip,throw]
                                          [--gap S] [--stop-after S] [--window WxH]

DISC_FOLDER is a built disc with Quick Start and Quicker Training: its .cue and tracks.
For example, build/ after

  python tools/mvc2.py build quick_start quick_training quick_rise \
      quick_start.p1=ryu+ryu+ryu quick_start.p2=ryu+ryu+ryu

Every --gap seconds (default 3), when both points are free on the ground, side 2 steps
into range and does the next of --moves in turn (default trip): trip a crouching HK,
throw forward + HP. Each of side 1's get-ups is printed with its animation (17/0 in
place, 17/1 the short forward roll, 17/2 the long one, 17/3 the back roll) and how many
screen frames it took. The Flycast is a sandbox of its own in DISC_FOLDER/spar/flycast,
with the person's controller mappings copied in and the sound on; it runs until its
window is closed.
"""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

os.environ.setdefault('AUTOTEST_VOLUME', '100')
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import flycast  # noqa: E402
from run import find_flycast  # noqa: E402
from spar import option  # noqa: E402

MOVES = ('trip', 'throw')


def main():
    args = sys.argv[1:]
    moves = option(args, '--moves', 'trip').split(',')
    gap = float(option(args, '--gap', 3))
    stop = option(args, '--stop-after')
    win = option(args, '--window', '1280x960')
    rest = [a for a in args if not a.startswith('--')]
    if len(rest) != 1:
        sys.exit(__doc__)
    bad = [m for m in moves if m not in MOVES]
    if bad:
        sys.exit(f'--moves: {", ".join(bad)}? one of {", ".join(MOVES)}, or several joined by commas')
    disc_dir = Path(rest[0]).resolve()
    disc = next(disc_dir.glob('*.cue'))
    src = find_flycast(None)
    sb = flycast.Sandbox(disc_dir / 'spar', src, vsync=True, fast_boot=False)
    sb.prepare()
    d = sb.dir
    for f in (src.parent / 'mappings').glob('SDL_*.cfg'):   # the person's pads, as they set them up
        if f.name != 'SDL_Keyboard.cfg':
            shutil.copy2(f, d / 'mappings' / f.name)
    cfg = (d / 'emu.cfg').read_text()
    for n in range(3):                                       # every pad on side 1
        cfg = cfg.replace(f'maple_sdl_joystick_{n} = 3', f'maple_sdl_joystick_{n} = 0')
    ww, wh = win.split('x')
    cfg = cfg.replace('width = 640', f'width = {ww}').replace('height = 480', f'height = {wh}')
    (d / 'emu.cfg').write_text(cfg)
    events = d / 'spar_events.txt'
    events.write_text('')
    head = (f'EVENTS = [[{events.as_posix()}]]\n'
            f'MOVES = {{{", ".join(repr(m) for m in moves)}}}\nGAP = {gap}\n')
    (d / 'session.lua').write_text(head + (HERE / 'knockdown_spar.lua').read_text(encoding='utf-8'),
                                   encoding='utf-8')
    for f in (d / 'states').glob('*.state'):
        f.unlink()
    proc = subprocess.Popen([str(sb.exe), str(disc)], cwd=d)
    print(f'Flycast pid {proc.pid}; {", ".join(moves)} every {gap:g} s. Close its window to stop.', flush=True)
    end = time.time() + float(stop) if stop else None
    seen = 0
    try:
        while proc.poll() is None:
            if end and time.time() > end:
                proc.terminate()
                break
            text = events.read_text(encoding='utf-8', errors='replace')
            if len(text) > seen:
                new = text[seen:]
                cut = new.rfind('\n') + 1
                for line in new[:cut].splitlines():
                    print(line, flush=True)
                seen += cut
            time.sleep(0.1)
    except KeyboardInterrupt:
        pass
    proc.wait()
    text = events.read_text(encoding='utf-8', errors='replace')
    for line in text[seen:].splitlines():
        print(line, flush=True)


if __name__ == '__main__':
    main()

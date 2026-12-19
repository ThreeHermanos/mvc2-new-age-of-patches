"""A sparring partner for Dhalsim's counters: Flycast on the screen with a Lua script
(dhalsim_spar.lua) playing side 2, so one person can try the counters.

  python tools/autotest/spar.py DISC_FOLDER [--drill mid|low|jump|dp|all] [--gap S]
                                [--lead S] [--wrong] [--idle] [--selftest] [--stop-after S] [--window WxH]

DISC_FOLDER is a built disc with Quick Start (Dhalsim on side 1's point, Ryu on side 2's,
both sides played by people): its .cue and tracks. The person's pads all drive side 1.
For example, build/ after

  python tools/mvc2.py build quick_start quick_training dhalsim_counter \
      quick_start.p1=dhalsim+ken+akuma quick_start.p2=ryu+ken+akuma

  no --drill   Whenever Dhalsim starts a counter stance, Ryu steps into range and attacks
               with what that counter catches: the medium counter a standing HP or a
               jump-in HK in turn, the low counter a crouching LK, the air counter a
               Shoryuken (--wrong: with what it doesn't; --idle: Ryu never attacks, and each
               counter prints how long Dhalsim was busy and the recovery after a whiff).
  --drill X    Ryu attacks on his own, every --gap seconds (default 4): X one attack
               (mid a standing HP, low a crouching LK, jump a jump-in HK, dp a Shoryuken,
               which comes when Dhalsim jumps), or several joined by commas, or all of
               them in turn. The next attack and its counter are printed --lead seconds
               (default 1.5) before it comes.

What happens is printed here as it happens (each attack, then COUNTERED or not, and the
damage). The Flycast is a sandbox of its own in DISC_FOLDER/spar/flycast, with the person's
controller mappings copied in and the sound on; it runs until its window is closed.
--selftest: the script plays side 1 too, the right counter each time. --stop-after:
closes that Flycast after so many seconds.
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

ATTACKS = ('mid', 'low', 'jump', 'dp')


def option(args, name, default=None):
    if name not in args:
        return default
    i = args.index(name)
    v = args[i + 1]
    del args[i:i + 2]
    return v


def main():
    args = sys.argv[1:]
    drill = option(args, '--drill')
    gap = float(option(args, '--gap', 4))
    lead = float(option(args, '--lead', 1.5))
    stop = option(args, '--stop-after')
    win = option(args, '--window', '1280x960')
    wrong, selftest, idle = '--wrong' in args, '--selftest' in args, '--idle' in args
    rest = [a for a in args if not a.startswith('--')]
    if len(rest) != 1:
        sys.exit(__doc__)
    if drill:
        drill = list(ATTACKS) if drill == 'all' else drill.split(',')
        bad = [d for d in drill if d not in ATTACKS]
        if bad:
            sys.exit(f'--drill: {", ".join(bad)}? one of {", ".join(ATTACKS)}, several joined by commas, or all')
        if lead >= gap:
            sys.exit('--lead must be shorter than --gap')
    disc_dir = Path(rest[0]).resolve()
    disc = next(disc_dir.glob('*.cue'))
    src = find_flycast(None)
    sb = flycast.Sandbox(disc_dir / 'spar', src, vsync=True, fast_boot=False)   # build/ is git-ignored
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
    lua = lambda v: 'true' if v else 'false'
    head = (f'EVENTS = [[{events.as_posix()}]]\n'
            f'DRILL = {"{" + ", ".join(repr(x) for x in drill) + "}" if drill else "nil"}\n'
            f'GAP = {gap}\nLEAD = {lead}\nWRONG = {lua(wrong)}\nSELFTEST = {lua(selftest)}\n'
            f'IDLE = {lua(idle and not drill)}\n')
    (d / 'session.lua').write_text(head + (HERE / 'dhalsim_spar.lua').read_text(encoding='utf-8'),
                                   encoding='utf-8')
    for f in (d / 'states').glob('*.state'):
        f.unlink()
    proc = subprocess.Popen([str(sb.exe), str(disc)], cwd=d)
    print(f'Flycast pid {proc.pid}; ' + (f'drill: {", ".join(drill)}, every {gap:g} s' if drill else
          'idle: Ryu stands still' if idle else 'react: start a counter and Ryu attacks into it') + '. Close its window to stop.', flush=True)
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

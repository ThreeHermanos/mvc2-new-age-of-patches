"""When each attacker is really free after his own knockdown, and the first input of each of his setups.

The all-pairs tests hold the defender down (test_wakeup_all.py DOWN_HOLD) so that every cell starts
from the same spacing and timing. The hold must never add time: a setup can only start once the
attacker is free after the knockdown the cell names, as in a match. test_wakeup_probe.py knocks Ryu
down with each attacker's sweep and lets him lie and rise as the game does; this script reads those
logs and writes wakeup_free.json:

    free[slug]   frames from the defender's get-up start (act N_GET_UP) to the attacker's first free
                 frame after his sweep (negative: free before the get-up). Matrix frame on which he is
                 free against a defender D: free - D.getUp + 2 (frame 1 = D's first frame up; the anchor is seen one frame late, as in the tests).
    lies[slug]   false when the defender rises straight from a hit, not from lying down (Iceman's,
                 Mega Man's, Roll's, Sentinel's sweeps; Guile's cr.HK hits him again as he lies)
    slam[defender]  Magneto's air-combo slam (test_wakeup.py's knockdown) on that defender: {air, ground},
                 his first free frame in the air (falling: he can call an assist) and on the ground,
                 from the defender's get-up start; null when the combo doesn't knock him down
    first[slug][setup]  the frame (as the matrix counts) of the attacker's first press in the setup
                 (test_wakeup_all.py attacker_events; a held direction, the throws' walk-in, is
                 started no sooner than his free frame instead)

Measured against Ryu; the lying time is the knockdown's own (down_timer from the hit), the same for
every defender.

    python run_allchars.py --file wakeup_probe -k "probe <slug>"   (one at a time: the log is kept per run)
    copy build/autotest_probe/flycast/results.txt to build/autotest_probe/logs/<slug>.txt
    python tests/autotest/wakeup_free.py
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
LOGS = REPO / 'build' / 'autotest_probe' / 'logs'
OUT = HERE / 'wakeup_free.json'
FREE_ACTS = {0, 1, 4, 5, 6, 7, 8, 9}
ACT_DOWN, ACT_GET_UP = 0x17, 0x11


def read_log(p):
    """-> (free from the get-up start, lies) or None"""
    cols, rows, anchor = None, [], None
    for line in p.read_text(encoding='utf-8', errors='replace').splitlines():
        f = line.split()
        if f[:1] == ['W'] and len(f) > 3 and f[2] == 'w':
            cols = f[3:]
        elif f[:1] == ['M'] and len(f) > 3 and f[2] == 'anchor':
            anchor = int(f[3])
        elif f[:1] == ['S'] and len(f) > 5 and f[2] == 'w':
            rows.append((int(f[3]), int(f[4]), f[5:]))
    if cols is None or anchor is None:
        return None
    # the log holds the run that saved the checkpoint (as the sweep connects), then the replay from
    # it, where the game frame starts again: only the replay's rows
    cut = max([i for i in range(1, len(rows)) if rows[i][1] < rows[i - 1][1]], default=0)
    free, lies, hit, up = None, False, False, False
    for v, _, vals in rows[cut:]:
        d = dict(zip(cols, vals))
        hit = hit or d['d_r1'] == '3'     # PL_DAMAGE: from the sweep's hit on
        if not hit:
            continue
        act = int(d['d_act'])
        if act == ACT_GET_UP:
            up = True
        elif not up:
            lies = act == ACT_DOWN     # what he rises from: lying down, or straight from a hit
        if free is None and int(d['a_act']) in FREE_ACTS and d['a_r1'] == '0' and float(d['a_y']) <= 0:
            free = v
    return None if free is None else (free - anchor, lies)


def rise_of(p):
    """Frames from the defender's get-up start to his first frame out of it: 29 rising from lying down,
    30 straight from a hit or a landing (measured; the harness's frame 1 is this many frames
    after its anchor)"""
    cols, rows = None, []
    for line in p.read_text(encoding='utf-8', errors='replace').splitlines():
        f = line.split()
        if f[:1] == ['W'] and len(f) > 3 and f[2] == 'w':
            cols = f[3:]
        elif f[:1] == ['S'] and len(f) > 5 and f[2] == 'w':
            rows.append((int(f[3]), int(f[4]), f[5:]))
    if cols is None:
        return None
    cut = max([i for i in range(1, len(rows)) if rows[i][1] < rows[i - 1][1]], default=0)
    up = None
    for v, _, vals in rows[cut:]:
        a = int(dict(zip(cols, vals))['d_act'])
        if a == ACT_GET_UP and up is None:
            up = v
        elif up is not None and a != ACT_GET_UP:
            return v - up
    return None


AIR_FREE_ACTS = {0x03, 0x0E}


def read_slam(p):
    """Magneto's air-combo slam (test_wakeup_probe.py 'slam <defender>'): -> {'air', 'ground'} (frames
    from the defender's get-up start to Magneto's first free frame in the air, falling from the j.HP,
    and on the ground), or None when the combo didn't knock the defender down"""
    cols, rows, anchor = None, [], None
    for line in p.read_text(encoding='utf-8', errors='replace').splitlines():
        f = line.split()
        if f[:1] == ['W'] and len(f) > 3 and f[2] == 'w':
            cols = f[3:]
        elif f[:1] == ['M'] and len(f) > 3 and f[2] == 'anchor':
            anchor = int(f[3])
        elif f[:1] == ['S'] and len(f) > 5 and f[2] == 'w':
            rows.append((int(f[3]), int(f[4]), f[5:]))
    if cols is None or anchor is None:
        return None
    # the replay from the checkpoint (saved as the j.HP chain starts): the game frame starts again
    cut = max([i for i in range(1, len(rows)) if rows[i][1] < rows[i - 1][1]], default=0)
    air = ground = None
    for v, _, vals in rows[cut:]:
        d = dict(zip(cols, vals))
        a = int(d['a_act'])
        if air is None and a in AIR_FREE_ACTS and d['a_r1'] == '0':
            air = v
        if ground is None and a in FREE_ACTS and float(d['a_y']) <= 0:
            ground = v
    return None if ground is None else {'air': (air if air is not None else ground) - anchor, 'ground': ground - anchor}


SETUPS = {'meaty', 'shk', 'crhp', 'slp', 'late', 'ovh', 'ioh', 'thr4', 'thr1', 'bait', 'tjf', 'tjx', 'tje', 'psy', 'dashpsy'}


def first_inputs():
    sys.path[:0] = [str(REPO / 'tools' / 'autotest'), str(REPO / 'tools'), str(HERE)]
    import test_wakeup_all as T
    out, grounds = {}, {}
    for f in sorted(T.WAKE.glob('*.json')):
        if f.name == 'index.json':
            continue
        doc = json.loads(f.read_text(encoding='utf-8'))
        c, half = doc['character'], doc['asAttacker']
        mine = out[c['slug']] = {}
        ground = grounds[c['slug']] = {}
        # every setup, not only those the current matrix lists: a setup the bound makes n/a drops out
        # of the matrix, and must still get its bound on the next build
        for a in sorted(SETUPS | {cell['a'] for cell in half['cells']} | set(T.TRI_JUMP['magneto'])):
            try:
                _, ev = T.attacker_events(a, c, half['pair'])
            except Exception:
                continue
            fs = [e[0] for e in ev if e[2] == 'seq']     # a held direction waits for him (setup())
            if fs:
                mine[a] = min(fs)
            # the first press that needs him on the ground: an assist call can be made in the air
            gs = [e[0] for e in ev if e[2] == 'seq' and not any('A1' in b or 'A2' in b for _, b, *_ in e[3])]
            if gs:
                ground[a] = min(gs)
    return out, grounds


def main():
    old = json.loads(OUT.read_text(encoding='utf-8')) if OUT.exists() else {}
    free, lies = dict(old.get('free', {})), dict(old.get('lies', {}))
    rise = dict(old.get('rise', {}))
    for p in sorted(LOGS.glob('*.txt')):
        r = read_log(p)
        if r:
            free[p.stem], lies[p.stem] = r
            rise[p.stem] = rise_of(p)
    slam = dict(old.get('slam', {}))
    slam_rise = set()
    for p in sorted((LOGS.parent / 'logs_slam').glob('*.txt')):
        slam[p.stem] = read_slam(p)
        if slam[p.stem]:
            slam_rise.add(rise_of(p))
    first, ground = first_inputs()
    doc = {'note': 'Made by tests/autotest/wakeup_free.py from test_wakeup_probe.py logs (measured against Ryu). '
                   'free: frames from the get-up start to the attacker\'s first free frame after his sweep; '
                   'lies: the defender lies down before the get-up; first: each setup\'s first attacker input, '
                   'as the matrix counts frames.',
           'free': dict(sorted(free.items())), 'lies': dict(sorted(lies.items())), 'first': first, 'firstGround': ground,
           'slam': dict(sorted(slam.items())),
           'rise': dict(sorted(rise.items())), 'slamRise': max(slam_rise) if slam_rise else 30}
    if len(slam_rise) > 1:
        print(f'the get-up after the slam differs by defender: {sorted(slam_rise)}')
    OUT.write_text(json.dumps(doc, indent=1) + '\n', encoding='utf-8')
    print(f'{len(free)} attackers measured -> {OUT.name}')


if __name__ == '__main__':
    main()

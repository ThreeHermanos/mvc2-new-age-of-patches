"""Air combos that end in Magneto's slam, tried on the defenders test_wakeup_all.py's knockdown_slam drops on.

  python tools/autotest/run.py --file slam_find -k "find cammy "      -> build/sim/real/find/<def>_<way>_<y>.json
"""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import dsl  # noqa: E402
from dsl import test  # noqa: E402
_n = len(dsl.REGISTRY)
import test_real_setup as T  # noqa: E402
del dsl.REGISTRY[_n:]
WA, DEF, ATT, pt = T.WA, T.DEF, T.ATT, T.pt
MASH = [(5, ['HP'], 1), (5, [], 1)] * 8
ARMOUR = ('hulk', 'juggernaut', 'sentinel')


def combo(s, way, y, armour):
    act = s.c[ATT].act
    for x in range(0, WA.SLAM_X + 1, 50):
        s.place(x - 35, x + 35)
        s.wait(4)
    s.wait(10)
    s.until(f'u32({WA.GAME_TIMER:#x}) % 2 == 0', 5, 'the move order')
    if armour:                            # the first hit doesn't stagger him: a cr.LK, then the cr.HP
        s.p2.seq([(2, [], 2), (2, ['LK'], 3), (2, [], 5)] + [(2, ['HP'], 2), (2, [], 2)] * 4 + [(5, [], 1)])
        s.until(f'{s.c[DEF].y}>4', 80, 'cr.HP launches him')
    else:
        s.p2.seq([(2, [], 2), (2, ['HP'], 3), (5, [], 1)])
        s.until(f'{pt(s, DEF, WA.R1)}=={WA.PL_DAMAGE}', 30, 'cr.HP launches him')
    s.p2.hold(9)
    s.until(f'{s.c[ATT].y}>{y}', 60, 'Magneto follows him up')
    if way == 'hp':                       # the j.HP alone
        s.p2.release()
        s.p2.seq(MASH)
        return
    s.p2.hold(2)
    if way == 'lplkhp':                   # the magic series, no dash
        s.p2.seq([(5, ['LP'], 2), (5, [], 4)] + [(5, ['LK'], 2), (5, [], 4)] * 2 + MASH + MASH)
        return
    if way.startswith('lp'):              # the quicker j.LP first, then the dash (3: down-forward)
        first, rest = way.split('_')
        s.p2.seq([(5, ['LP'], 2), (5, [], 3)] + ([(5, ['LK'], 2), (5, [], 2)] if first == 'lplk' else []))
        s.until(f'{act}~={WA.ACT_NML}', 60, 'the first is over')
        dr = 3 if rest[0] == 'd' else 6
        s.p2.seq([(dr, ['LP', 'HP'], 2), (dr, [], 1)])
        s.until(f'{act}=={WA.ACT_AIR_DASH}', 30, 'air dash')
        s.wait(1)
        s.p2.release()
        s.p2.seq({'lp': [(5, ['LP'], 2), (5, [], 3)], 'lk': [(5, ['LK'], 2), (5, [], 3)], 'hp': []}[rest[1:]] + MASH + MASH)
        return
    s.p2.seq([(2, ['LK'], 2), (2, [], 1)])
    if way == 'lkhp':                     # chained, no dash
        s.p2.seq([(5, [], 4)] + MASH + MASH)
        return
    s.until(f'{act}~={WA.ACT_NML}', 60, 'j.LK over')
    s.p2.seq([(6 if way != 'ddash' else 3, ['LP', 'HP'], 2), (6 if way != 'ddash' else 3, [], 1)])
    s.until(f'{act}=={WA.ACT_AIR_DASH}', 30, 'air dash')
    s.wait(1)
    s.p2.release()
    if way == 'dashhp':
        s.p2.seq(MASH)
    elif way == 'dashlk':
        s.p2.seq([(5, ['LK'], 2), (5, [], 3)] + MASH)
    else:
        s.p2.seq([(5, ['LP'], 2), (5, [], 3)] + MASH)


for d in ('blackheart', 'cammy', 'psylocke', 'roll', 'spider_man', 'juggernaut', 'sentinel'):
    for way in ('lp_flp', 'lp_flk', 'lp_fhp', 'lp_dlp', 'lp_dhp', 'lplk_flp', 'lplk_dlp', 'lplk_dhp'):
        for y in (30, 80, 140):
            def body(s, d=d, way=way, y=y):
                T.start(s)
                combo(s, way, y, d in ARMOUR)
                s.wait(200)
                s.unwatch('w')
                T.save(s, f'find/{d}_{way.replace(chr(95), chr(45))}_{y}')
            test('slam_find', f'find {d} {way} y{y}', features=[], p1=WA.team(d), p2=T.team_of('magneto'), timeout=900)(body)

"""When each attacker is really free after his own knockdown move, against Ryu getting up untouched.

The all-pairs tests (test_wakeup_all.py) hold the defender down (DOWN_HOLD) so that every cell starts
from the same spacing and timing. The hold must never add time: a setup may start only once the
attacker would be free in a real match after the knockdown the cell names. This probe knocks Ryu down
with each attacker's sweep and lets him lie and rise as the game does (no down_timer poke, no pins), and
logs the frames; tools: the scratch analysis reads the watch log for the attacker's first free frame,
counted as the matrix counts (frame 1 = the defender's first frame after the get-up).

    python run_allchars.py --file wakeup_probe
"""
import json
import sys
from pathlib import Path

from dsl import test

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_wakeup_all import (ACT_GET_UP, ATT, DEF, LAUNCHER, PL_DAMAGE, R1, SPEED_RATE, WAKE, knockdown,
                             knockdown_air, knockdown_slam, pt, team)

if WAKE.is_dir():
    for f in sorted(WAKE.glob('*.json')):
        if f.name == 'index.json':
            continue
        c = json.loads(f.read_text(encoding='utf-8'))['character']
        if not c['moves']['sweep'] or c['slug'] in LAUNCHER:
            continue                      # the held-down launcher: not a real knockdown's timing

        def body(s, c=c):
            s.note(f"probe {c['slug']}")
            s.pin(SPEED_RATE, 8, 0)
            s.neutral()
            s.watch('w', d_act=s.c[DEF].act, d_r1=pt(s, DEF, R1), d_y=s.c[DEF].y,
                    a_act=s.c[ATT].act, a_r1=pt(s, ATT, R1), a_y=s.c[ATT].y)
            knockdown(s, c)
            s.until(f'{pt(s, DEF, R1)}=={PL_DAMAGE}', 60, 'the sweep hits')
            s.until(f'{s.c[DEF].act}=={ACT_GET_UP}', 400, 'gets up as the game lets him')
            s.mark('anchor')
            s.wait(40)
            s.check('probe ran', lambda r: r.true(True, 'probe', 'a log', 'see the watch log'))

        p2 = team(c['slug'], 'psylocke') if c['slug'] != 'psylocke' else team(c['slug'])
        test('wakeup_probe', f"probe {c['slug']}", features=[], p1=team('ryu', 'ken', 'akuma'), p2=p2, timeout=900)(body)


# Magneto's air-combo slam against several defenders: when he is free (and when first free in the
# air: an assist can be called then) relative to the get-up, with no hold
SLAM_VS = [f.stem for f in sorted(WAKE.glob('*.json')) if f.name != 'index.json'] if WAKE.is_dir() else []


def slam_body(s):
    s.pin(SPEED_RATE, 8, 0)
    s.neutral()
    s.watch('w', d_act=s.c[DEF].act, d_r1=pt(s, DEF, R1), d_y=s.c[DEF].y,
            a_act=s.c[ATT].act, a_r1=pt(s, ATT, R1), a_y=s.c[ATT].y)
    knockdown_slam(s)
    s.until(f'{s.c[DEF].act}=={ACT_GET_UP}', 400, 'gets up as the game lets him')
    s.mark('anchor')
    s.wait(40)
    s.check('probe ran', lambda r: r.true(True, 'probe', 'a log', 'see the watch log'))


for d in SLAM_VS:
    test('wakeup_probe', f'slam {d}', features=[], p1=team(d) if d != 'ryu' else team('ryu', 'ken', 'akuma'),
         p2=team('magneto', 'psylocke', 'storm'), timeout=900)(slam_body)


# the launcher knockdown (Hulk, Spiral, Blackheart: no sweep), as a match has it: the defender doesn't
# tech the landing (the training dummy would), and lies as long as the game makes him
def launch_body(s, slug):
    s.pin(SPEED_RATE, 8, 0)
    s.neutral()
    s.watch('w', d_act=s.c[DEF].act, d_r1=pt(s, DEF, R1), d_y=s.c[DEF].y,
            a_act=s.c[ATT].act, a_r1=pt(s, ATT, R1), a_y=s.c[ATT].y)
    knockdown_air(s, {'slug': slug}, natural=True)
    if hasattr(s, 'checkpoint'):
        s.checkpoint()
    s.until(f'{s.c[DEF].act}=={ACT_GET_UP}', 400, 'gets up as the game lets him')
    s.mark('anchor')
    s.wait(40)
    s.check('probe ran', lambda r: r.true(True, 'probe', 'a log', 'see the watch log'))


for slug in LAUNCHER:
    test('wakeup_probe', f'launch {slug}', features=[], p1=team('ryu', 'ken', 'akuma'),
         p2=team(slug, 'psylocke'), timeout=900)(lambda s, slug=slug: launch_body(s, slug))


# the sweep against defenders of other builds: does the attacker's free frame, counted from the
# defender's get-up start, depend on the defender? (wakeup_free.json is measured against Ryu)
PAIR_ATT = ('magneto', 'ryu', 'storm')
PAIR_DEF = ('sentinel', 'zangief', 'roll', 'juggernaut', 'servbot', 'ryu')
if WAKE.is_dir():
    for a in PAIR_ATT:
        ca = json.loads((WAKE / f'{a}.json').read_text(encoding='utf-8'))['character']
        for d in PAIR_DEF:
            def pair_body(s, c=ca):
                s.pin(SPEED_RATE, 8, 0)
                s.neutral()
                s.watch('w', d_act=s.c[DEF].act, d_r1=pt(s, DEF, R1), d_y=s.c[DEF].y,
                        a_act=s.c[ATT].act, a_r1=pt(s, ATT, R1), a_y=s.c[ATT].y)
                knockdown(s, c)
                s.until(f'{s.c[DEF].act}=={ACT_GET_UP}', 400, 'gets up as the game lets him')
                s.mark('anchor')
                s.wait(40)
                s.check('probe ran', lambda r: r.true(True, 'probe', 'a log', 'see the watch log'))
            test('wakeup_probe', f'sweep {a} on {d}', features=[], p1=team(d) if d != 'ryu' else team('ryu', 'ken', 'akuma'),
                 p2=team(a, 'psylocke') if a != 'psylocke' else team(a), timeout=900)(pair_body)


# knockdowns for an attacker whose sweep doesn't knock down and who has no launcher that does (Omega
# Red: his cr.HP, s.HP and s.HK leave the defender standing): his throw (the defender may
# roll after it: ukemi) and his specials, each played as a match has it, with only the training
# dummy's own landing tech held off (as the launcher probe). The log says whether the defender lies
# down and gets up, and when the attacker is free. (name, gap in units, inputs, facing-relative)
from test_wakeup_all import DM_DOWN_TIME, HELD_DOWN, PL_CAUGHT, slot_base   # noqa: E402

KD_TRY = {'omega_red': [
    ('throw', 50, [(6, [], 2), (6, ['HP'], 3), (5, [], 1)]),
    ('omega strike', 110, [(2, [], 2), (3, [], 2), (6, ['HK'], 3), (5, [], 1)]),
    ('carbonadium coil', 110, [(2, [], 2), (3, [], 2), (6, ['HP'], 3), (5, [], 1)]),
]}


def kdtry_body(s, name, gap, seq):
    s.note(f'kdtry {name}')
    s.pin(SPEED_RATE, 8, 0)
    s.neutral()
    s.watch('w', d_act=s.c[DEF].act, d_r1=pt(s, DEF, R1), d_y=s.c[DEF].y,
            a_act=s.c[ATT].act, a_r1=pt(s, ATT, R1), a_y=s.c[ATT].y)
    for x in range(0, 451, 50):
        s.place(x - gap / 2, x + gap / 2)
        s.wait(4)
    s.wait(20)
    for off, size, v in HELD_DOWN:
        if off != DM_DOWN_TIME:
            s.pin(slot_base(DEF) + off, size, v)
    s.p2.seq(seq)
    s.until(f'{pt(s, DEF, R1)}=={PL_DAMAGE} or {pt(s, DEF, R1)}=={PL_CAUGHT}', 60, 'the move connects')
    s.until(f'{s.c[DEF].act}=={ACT_GET_UP}', 400, 'gets up as the game lets him')
    s.mark('anchor')
    s.wait(40)
    s.check('probe ran', lambda r: r.true(True, 'probe', 'a log', 'see the watch log'))


for slug, tries in KD_TRY.items():
    for name, gap, seq in tries:
        test('wakeup_probe', f'kdtry {slug} {name}', features=[], p1=team('ryu', 'ken', 'akuma'),
             p2=team(slug, 'psylocke'), timeout=900)(
            lambda s, name=name, gap=gap, seq=seq: kdtry_body(s, name, gap, seq))

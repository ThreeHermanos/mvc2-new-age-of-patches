"""Mayhem Flight: air normals that rise or fall, and Anakaris's flight (issue 26).

Each move from flight (after the takeoff): the height, vertical speed (+0x60) and
gravity (+0x6C), and whether the flight (+0x201) ends. A special, throw or hyper
with vertical motion ends flight for everyone; a normal does only for a character
with the switch RULE_NORMALS_END in flight.rules (tools/flight.py: Anakaris), so
Morrigan's dive and Hulk's j.HP keep flight.
"""
from dsl import test

TEAM = 'ryu+ken+akuma'


# Each move from flight (after the takeoff), watched for 60 frames.
FLY_CMD = [(2, [], 2), (1, [], 2), (4, [], 2), (4, ['LK', 'HK'], 3)]
MOVES26 = {
    'morrigan': [('j.HK', 5, 'HK'), ('j.2+HK', 2, 'HK')],
    'hulk': [('j.HP', 5, 'HP')],
    'anakaris': [('j.LP', 5, 'LP'), ('j.HP', 5, 'HP'), ('j.LK', 5, 'LK'), ('j.HK', 5, 'HK'),
                 ('j.6+HK', 6, 'HK'), ('j.2+LK', 2, 'LK'), ('j.2+HK', 2, 'HK')],
}


def fly26(s, tag, d, button):
    c = s.pt[0]
    s.p1.seq(FLY_CMD)
    s.until(f'{c.act}==0x18', 90, f'{tag}: flying')
    s.wait(30)                                   # the takeoff is over
    s.watch(tag, y=c.y, vy=c.vy, ay=c.field(0x6C, 'f32'), fly=c.fly, act=c.act)
    s.p1.press(button, d=d)
    s.wait(60)
    s.unwatch(tag)
    s.p1.pick(f'{c.fly}~=0', FLY_CMD, [(5, [], 1)], label=f'{tag}: end the flight')
    s.until(f'{c.act}==0 or {c.act}==1', 400, f'{tag}: back on the ground')
    s.wait(20)


def report26(r, tag, say=True):
    rows = r.watches.get(tag, [])
    ys = [x['y'] for _, _, x in rows if x['y'] is not None]
    vy = [abs(x['vy']) for _, _, x in rows if x['vy'] is not None]
    ay = [abs(x['ay']) for _, _, x in rows if x['ay'] is not None]
    flies = [x['fly'] for _, _, x in rows]
    acts = []
    for _, _, x in rows:
        if not acts or acts[-1] != x['act']:
            acts.append(x['act'])
    ended = any(f == 0 for f in flies)
    say and r.say(f'{tag}: y {ys[0]:.0f} -> lowest {min(ys):.0f}, last {ys[-1]:.0f}; |vy| max {max(vy):.2f}, '
          f'|gravity| max {max(ay):.3f}; flight {"ended" if ended else "kept"}; actions {acts}')
    return ended


def lowest26(r, tag):
    return min(x['y'] for _, _, x in r.watches.get(tag, []) if x['y'] is not None)


for char, moves in MOVES26.items():
    @test('flight', f'Flight: {char} normals', features=[f'flight.{char}'],
          p1=f'{char}+ken+akuma', p2=TEAM, timeout=6000)
    def _(s, char=char, moves=moves):
        s.place(-200.0, 200.0)                   # far apart: the normals whiff
        for tag, d, b in moves:
            fly26(s, tag, d, b)
        s.check('values', lambda r: [report26(r, t) for t, _, _ in moves] and True)
        if char != 'anakaris':                   # the switch is off for them: normals keep flight
            for t, _, _ in moves:
                s.check(f'{t} keeps flight', lambda r, t=t: r.true(not report26(r, t, False), 'flight', 'kept',
                                                                   r.values(t, 'fly')))
        if char == 'anakaris':
            for t in ('j.LP', 'j.HP', 'j.LK', 'j.HK'):
                s.check(f'{t} keeps flight, level', lambda r, t=t: r.true(
                    not report26(r, t, False) and lowest26(r, t) > 40, 'flight and height',
                    'kept, lowest y above 40', (r.values(t, 'fly'), round(lowest26(r, t)))))
            for t in ('j.2+LK', 'j.2+HK', 'j.6+HK'):
                s.check(f'{t} ends flight', lambda r, t=t: r.true(report26(r, t, False), 'flight', 'ended',
                                                                  r.values(t, 'fly')))


# Anakaris in flight picks his super jump's normals (kicks: group 20, 8 to 10; the
# chain table +0x3F4 for all) unless the opponent is grounded and within 186.67
# sideways as the attack starts (then the normal jump's: group 12).
def ana_fly_attack(s, tag, b, air, gap=400.0):
    c, o = s.pt[0], s.pt[1]
    s.place(-gap / 2, gap / 2)
    s.wait(10)
    s.p1.seq(FLY_CMD)
    s.until(f'{c.act}==0x18', 90, f'{tag}: flying')
    s.wait(30)
    s.place(-gap / 2, gap / 2)                   # the gap sideways (close: within 186.67)
    s.wait(2)
    if air:
        s.p2.seq([(2, [], 3), (8, [], 2)], wait=False)       # Ryu super jumps
        s.until(f'{o.field(0x1F9)}==2', 40, f'{tag}: Ryu airborne')
        s.wait(6)
    s.watch(tag, act=c.act, grp=c.field(0x159), no=c.field(0x158), chain=c.field(0x3F4, 'u32'),
            sj=c.sjump, fly=c.fly, y=c.y, ost=o.field(0x1F9), x=c.x, ox=o.x)
    s.p1.press(b)
    s.wait(40)
    s.unwatch(tag)
    s.p1.pick(f'{c.fly}~=0', FLY_CMD, [(5, [], 1)], label=f'{tag}: end the flight')
    s.until(f'({c.act}==0 or {c.act}==1) and {o.field(0x1F9)}~=2', 500, f'{tag}: both on the ground')
    s.wait(20)


def ana_first(r, tag):
    """(group, number, chain table, opponent stance, flight kept, lowest y) of the attack."""
    rows = [x for _, _, x in r.watches.get(tag, [])]
    att = [x for x in rows if x['act'] == 0x14]
    if not att:
        return None
    a = att[0]
    return (a['grp'], a['no'], a['chain'], a['ost'], all(x['fly'] for x in rows),
            round(min(x['y'] for x in rows)))


@test('flight', 'Flight: Anakaris, jump normals on a close grounded opponent, super jump normals '
      'on a far or airborne one', features=['flight.anakaris'], p1='anakaris+ken+akuma', p2=TEAM, timeout=20000)
def _(s):
    cases = (('ground.far', False, 400.0), ('ground.near', False, 120.0), ('air.far', True, 400.0),
             ('air.near', True, 120.0))
    tags = []
    for case, air, gap in cases:
        for b in ('LP', 'HP', 'LK', 'HK'):
            tag = f'{case}.{b}'
            tags.append(tag)
            ana_fly_attack(s, tag, b, air, gap)

    def gap(r, t):
        rows = [x for _, _, x in r.watches.get(t, [])]
        return round(abs(rows[0]['ox'] - rows[0]['x'])) if rows else None

    def report(r):
        for t in tags:
            r.say(f'{t}: gap {gap(r, t)}; (group, number, chain table, opponent stance, flight kept, lowest y) '
                  f'{ana_first(r, t)}')
        return True
    s.check('values', report)
    for case, _, _ in cases:
        near = case == 'ground.near'
        for b, no in (('LK', 0), ('HK', 2)):
            want = (12, no) if near else (20, no + 8)
            s.check(f'{case}: {b} is the {"jump" if near else "super jump"} kick', lambda r, t=f'{case}.{b}', want=want:
                    r.true((ana_first(r, t) or (0, 0))[:2] == want, 'group, number', want, ana_first(r, t)))
    for b in ('LP', 'HP'):
        s.check(f'{b}: the jump chain table only when close to a grounded opponent', lambda r, b=b: r.true(
            all(ana_first(r, f'{c}.{b}') for c, _, _ in cases)
            and len({ana_first(r, f'{c}.{b}')[2] for c in ('ground.far', 'air.far', 'air.near')}) == 1
            and ana_first(r, f'ground.near.{b}')[2] != ana_first(r, f'ground.far.{b}')[2], 'chain tables',
            'far and airborne the same, close grounded another', [ana_first(r, f'{c}.{b}') for c, _, _ in cases]))
    s.check('the gaps as set: close under 186.67, far over it', lambda r: r.true(
        all(gap(r, t) is not None and (gap(r, t) < 187) == ('.near.' in t) for t in tags), 'gaps',
        'close under 187, far over', [gap(r, t) for t in tags]))
    s.check('flight kept, level, in all sixteen', lambda r: r.true(
        all(ana_first(r, t) and ana_first(r, t)[4] and ana_first(r, t)[5] > 40 for t in tags),
        'flight and height', 'kept, above 40', [ana_first(r, t) for t in tags]))


# Anakaris's air specials in flight. Each zeroes his speed and sets a slow
# fall; in our flight he stays level and keeps flying (Mummy Drop's throw aside).
ANA_SPECIALS = [
    ('Coffin Dance', [(2, [], 2), (5, [], 2), (2, ['LP'], 3)]),
    ('Royal Judgement', [(2, [], 2), (3, [], 2), (6, ['LK'], 3)]),
    ('Cobra Blow', [(4, [], 2), (6, ['LP'], 3)]),
    ('Mummy Drop', [(2, [], 2), (3, [], 2), (6, ['LP'], 3)]),
]


@test('flight', 'Flight: Anakaris air specials keep flight', features=['flight.anakaris'],
      p1='anakaris+ken+akuma', p2=TEAM, timeout=6000)
def _(s):
    c = s.pt[0]
    s.place(-200.0, 200.0)
    for name, motion in ANA_SPECIALS:
        tag = name.replace(' ', '.')
        s.p1.seq(FLY_CMD)
        s.until(f'{c.act}==0x18', 90, f'{tag}: flying')
        s.wait(30)
        s.watch(tag, y=c.y, vy=c.vy, ay=c.field(0x6C, 'f32'), fly=c.fly, act=c.act)
        s.p1.seq(motion)
        s.wait(70)
        s.unwatch(tag)
        s.p1.pick(f'{c.fly}~=0', FLY_CMD, [(5, [], 1)], label=f'{tag}: end the flight')
        s.until(f'{c.act}==0 or {c.act}==1', 400, f'{tag}: back on the ground')
        s.wait(20)
    tags = [n.replace(' ', '.') for n, _ in ANA_SPECIALS]
    s.check('values', lambda r: [report26(r, t) for t in tags] and True)
    for t in tags:
        s.check(f'{t}: a special, flight kept, level', lambda r, t=t: r.true(
            0x15 in r.values(t, 'act') and not report26(r, t, False) and sp_level(r, t)[0] == sp_level(r, t)[1],
            'special, flight, height from the special on', 'special seen, kept, the same',
            (sorted(set(r.values(t, 'act'))), sp_level(r, t))))


def sp_level(r, t):
    """(y as the special starts, lowest y from then on): the motion's down steers the flight first"""
    rows = [x for _, _, x in r.watches.get(t, [])]
    i = next((k for k, x in enumerate(rows) if x['act'] == 0x15), 0)
    return round(rows[i]['y']), round(min(x['y'] for x in rows[i:]))


@test('flight', 'Flight: Anakaris flying animation, his jump legs looping', features=['flight.anakaris'],
      p1='anakaris+ken+akuma', p2=TEAM, timeout=3000)
def _(s):
    c = s.pt[0]
    s.place(-200.0, 200.0)
    s.p1.seq(FLY_CMD)
    s.until(f'{c.act}==0x18', 90, 'flying')
    s.watch('look', act=c.act, grp=c.field(0x159), no=c.field(0x158), cg=c.field(0x154, 'u32'), y=c.y,
            t=c.field(0x568, 'u16'), x=c.x)
    s.wait(150)
    for d in (6, 9, 3, 4, 7, 1):                 # changes of direction: the loop goes on
        s.p1.hold(d, track=False)
        s.wait(25)
    s.p1.release()
    s.wait(100)
    s.unwatch('look')

    def report(r):
        rows = [x for _, _, x in r.watches.get('look', []) if x['act'] == 0x18]
        anims = []
        for x in rows:
            k = (x['grp'], x['no'])
            if not anims or anims[-1][0] != k:
                anims.append([k, 0])
            anims[-1][1] += 1
        loop = [x for x in rows if (x['grp'], x['no']) == (1, 0)]
        base = min(x['cg'] for x in loop) if loop else 0
        steps = [(b['cg'] - a['cg']) // 0x14 for a, b in zip(loop, loop[1:])      # in the loop, frames 17 to 26
                 if b['cg'] != a['cg'] and min(a['cg'], b['cg']) >= base + 17 * 0x14]
        bad = [d for d in steps if d not in (1, -9)]
        at = [b['t'] for a, b in zip(loop, loop[1:]) if b['cg'] < a['cg']]
        gaps = [x - y for x, y in zip(at, at[1:])]
        moved = round(max(x['x'] for x in rows) - min(x['x'] for x in rows))
        r.say(f'animations (group, number, watched frames) {anims[:8]}; picture steps other than the next one '
              f'or 26 -> 17: {bad}; game frames between restarts {gaps}; moved {moved} across')
        return anims, bad, gaps
    s.check('values', lambda r: report(r) and True)
    s.check('direction changes keep the loop: no other animation, no picture jumps', lambda r: r.true(
        not report(r)[1] and not [k for k, n in report(r)[0][1:] if k != (1, 0)], 'other animations, jumps',
        'none', report(r)[:2]))
    s.check('the loop at half speed: 60 game frames (10 pictures, 6 each)', lambda r: r.true(
        len(report(r)[2]) >= 4 and all(57 <= g <= 63 for g in report(r)[2]), 'game frames between restarts',
        'all 57 to 63', report(r)[2]))

"""Marvelous Mayhem features on the characters they treat differently: the
REQUIRED characters in tools/autotest/coverage.py, beyond test_mayhem.py's Ryu.

Every test runs twice (original=True), as in test_mayhem.py: the feature's build,
and without it. Expected values say where they come from: a tool's header (the
feature's design) or a measurement (the date and what was seen).
"""
from dsl import test, slot_base

_ctl = {}

TEAM = {'cyclops': 'cyclops+ken+akuma', 'charlie': 'charlie+ken+akuma', 'chun_li': 'chun_li+ken+akuma',
        'sentinel': 'sentinel+ken+akuma', 'akuma': 'akuma+ken+ryu', 'storm': 'storm+ken+akuma',
        'iron_man': 'iron_man+ken+akuma', 'zangief': 'zangief+ken+akuma',
        'juggernaut': 'juggernaut+ken+akuma', 'wolverine': 'wolverine+ken+akuma', 'cable': 'cable+ken+akuma',
        'ryu': 'ryu+ken+akuma'}


def acts_hex(r, key='act'):
    return sorted({hex(a) for a in r.values('w', key)})


# --- air dashes ------------------------------------------------------------------
def air_dash(s, d=9, wait=10):
    s.watch('w', act=s.pt[0].act, x=s.pt[0].x, y=s.pt[0].y)
    s.p1.jump(8)
    s.wait(wait)
    s.p1.seq([(d, ['LP', 'HP'], 3), (5, [], 1)])
    s.wait(50)
    s.unwatch('w')


def dash_rows(r):
    return [(v, d) for v, _, d in r.watches.get('w', []) if d['act'] == 0x1A]


def dash_motion(r):
    """(screen frames in 0x1A, average x step, average y step, average speed) per screen frame."""
    rows = dash_rows(r)
    if len(rows) < 2 or rows[-1][0] == rows[0][0]:
        return len(rows), 0.0, 0.0, 0.0
    (v1, a), (v2, b) = rows[0], rows[-1]
    dx, dy = b['x'] - a['x'], b['y'] - a['y']
    n = v2 - v1
    return len(rows), dx / n, dy / n, (dx * dx + dy * dy) ** 0.5 / n


def eight_way(s, who):
    """With the feature: an up-forward LP+HP air-dashes (0x1A) up and forward at the
    8-way speed (1250: 20.8 a screen frame; tools/magic_rom_gen.py). Without it,
    what the character's own move does is recorded and checked by the test."""
    def chk(r):
        n, dx, dy, sp = dash_motion(r)
        r.say(f'{who}: 0x1A frames {n}, dx {dx:.1f}, dy {dy:.1f}, speed {sp:.1f}; acts {acts_hex(r)}')
        _ctl[(who, s.original)] = (n, dx, dy, sp)
        return (r.ge(n, 5, 'screen frames in the air dash (0x1A)')
                and r.ge(sp, 18, 'average speed (8-way 1250: 20.8 a screen frame)')
                and r.ge(dx, 5, 'average step toward side 2 (up-forward)')
                and r.ge(dy, 3, 'average step up (up-forward)'))
    return chk


# Magic ROM (tools/magic_rom_gen.py): every one of these gets the 8-way dash.
for who in ('cyclops', 'charlie', 'chun_li', 'sentinel', 'akuma'):
    @test('magic_rom', f'{who}: up-forward + LP+HP in the air air-dashes up and forward (8-way)',
          features=[f'magic_rom.{who}'], p1=TEAM[who], original=True)
    def _(s, who=who):
        air_dash(s)
        if not s.original:
            s.check('8-way dash', eight_way(s, who))
        elif who == 'chun_li':      # her own air dash only goes forward (magic_rom_gen.py FORWARD_DASH)
            s.check('her own dash: forward only', lambda r: r.le(dash_motion(r)[2], 1,
                                                                 'average step up in her own dash'))
        else:                       # no air dash of their own (magic_rom_gen.py CANDIDATES)
            s.check('no air dash', lambda r: r.true(0x1A not in r.values('w', 'act'), 'action',
                                                    'never the air dash (0x1A)', acts_hex(r)))


# air_dash alone: Storm's own is the 8-way one (only marked picked: the same on
# both builds); Iron Man's own slow dash takes the 8-way route (faster with it);
# Chun-Li's forward-only one becomes the 8-way one; Zangief's dash is tried
# before his own P+P moves; Juggernaut: a heavy.
for who in ('storm', 'iron_man', 'chun_li', 'zangief', 'juggernaut'):
    @test('air_dash', f'{who}: up-forward + LP+HP air-dashes up and forward (8-way)',
          features=[f'air_dash.{who}'], p1=TEAM[who], original=True)
    def _(s, who=who):
        air_dash(s)
        if not s.original:
            s.check('8-way dash', eight_way(s, who))
        elif who == 'storm':
            s.check('her own 8-way dash', eight_way(s, who))
        elif who == 'iron_man':     # his own slow dash: slower than 8-way
            # 17.1 a screen frame (8-way 20.7)
            s.check('his own slow dash', lambda r: r.le(dash_motion(r)[3], 18.5,
                                                        'average speed in his own dash (17.1 measured; 8-way 20.7)'))
        elif who == 'chun_li':
            s.check('her own dash: forward only', lambda r: r.le(dash_motion(r)[2], 1,
                                                                 'average step up in her own dash'))
        else:
            s.check('no air dash', lambda r: r.true(0x1A not in r.values('w', 'act'), 'action',
                                                    'never the air dash (0x1A)', acts_hex(r)))


# --- the generic families on a heavy ------------------------------------------------
def jab_count(r):
    """Air normals started before landing (a ground jab after landing doesn't count)."""
    rows = [d for _, _, d in r.watches.get('w', [])]
    return sum(1 for a, b in zip([{'act': None}] + rows, rows) if b['act'] == 0x14 and a['act'] != 0x14
               and b['y'] > 0.01)


@test('infinite_air', 'Sentinel: any number of jumping LPs in one jump', features=['infinite_air.sentinel'],
      p1=TEAM['sentinel'], original=True)
def _(s):
    s.watch('w', act=s.pt[0].act, y=s.pt[0].y)
    s.p1.jump(8)
    s.wait(6)
    for _ in range(3):
        s.p1.press('LP', frames=2)
        s.mark('lp')
        s.until(f'{s.pt[0].act}==0x14 or VBL()-MARKS.lp>12 or {s.pt[0].y}<=0.01', 20, 'the jab')
        s.until(f'{s.pt[0].act}~=0x14', 40, 'the jab is over')
        s.wait(2)
    s.until(f'{s.pt[0].y}<=0.01', 200, 'landed')
    s.unwatch('w')
    # 1 without, 2 with (his jump ends before a third)
    if s.original:
        s.check('one', lambda r: r.eq(jab_count(r), 1, 'jumping LPs in one jump'))
    else:
        s.check('more', lambda r: r.ge(jab_count(r), 2, 'jumping LPs in one jump'))


def peaks(r):
    return len(r.peaks('w', 'y', 5))


@test('extra_jump', 'Sentinel double jumps', features=['extra_jump.sentinel'], p1=TEAM['sentinel'],
      original=True)
def _(s):
    s.watch('w', y=s.pt[0].y, act=s.pt[0].act)
    s.p1.jump(8)
    s.wait(28)                  # at 18 frames his second press comes too early (one peak)
    s.p1.jump(8)
    s.until(f'{s.pt[0].y}<=0.01', 300, 'landed')
    s.wait(5)
    s.unwatch('w')
    want = 1 if s.original else 2
    s.check('jumps', lambda r: r.eq(peaks(r), want, 'tops of jumps before landing'))


@test('short_jump', 'Juggernaut: a tapped up jumps lower than a held one', features=['short_jump.juggernaut'],
      p1=TEAM['juggernaut'], original=True)
def _(s):
    s.watch('w', y=s.pt[0].y, act=s.pt[0].act)
    s.p1.seq([(8, [], 1), (5, [], 1)])
    s.until(f'{s.pt[0].y}>1', 30, 'airborne')
    s.until(f'{s.pt[0].y}<=0.01', 160, 'landed')
    s.wait(10)
    s.p1.seq([(8, [], 20), (5, [], 1)])
    s.until(f'{s.pt[0].y}>1', 30, 'airborne again')
    s.until(f'{s.pt[0].y}<=0.01', 160, 'landed again')
    s.unwatch('w')

    def heights(r):
        p = r.peaks('w', 'y', 5)
        if len(p) < 2:
            return r.true(False, 'two jumps', 'two peaks', p)
        if s.original:
            return r.true(p[0] > 0.9 * p[1], 'tapped jump height', f'the same as held ({p[1]:.0f})', f'{p[0]:.0f}')
        return r.true(p[0] < 0.7 * p[1], 'tapped jump height', f'< 70% of held ({p[1]:.0f})', f'{p[0]:.0f}')
    s.check('height', heights)


@test('wall_jump', 'Juggernaut kicks off the wall and rises again', features=['wall_jump.juggernaut'],
      p1=TEAM['juggernaut'], timeout=2400, original=True)
def _(s):
    # Walking back stops at the screen's edge (the camera keeps both on screen), not
    # the stage wall: hold back until he stops moving.
    s.p1.hold(4)
    s.wait(60)
    s.until(f'math.abs({s.pt[0].x}-(PREV_X or 0))<0.01 or (function() PREV_X={s.pt[0].x} end)()', 900,
            'stopped at the edge')
    s.p1.release()
    # tools/wall_jump.py: the check wants y >= floor + 240. His normal jump peaks at
    # 148, so he wall-jumps only out of a super jump.
    s.watch('w', y=s.pt[0].y, x=s.pt[0].x, act=s.pt[0].act)
    s.p1.super_jump()
    s.until(f'{s.pt[0].y}>300', 60, 'above 240')
    s.p1.seq([(9, [], 4), (5, [], 1)])
    s.until(f'{s.pt[0].y}<=0.01', 300, 'landed')
    s.unwatch('w')
    # Out of a super jump he is still rising at the kick, so it shows as the wall
    # jump's action 0x19 (tools/wall_jump.py), not as a second top: 0x19 at y 351,
    # then the jump (2, 3).
    seen = lambda r: 0x19 in r.values('w', 'act')
    if s.original:
        s.check('no wall jump', lambda r: r.true(not seen(r), 'action', 'never the wall jump (0x19)', acts_hex(r)))
    else:
        s.check('wall jump', lambda r: r.true(seen(r), 'action', 'the wall jump (0x19)', acts_hex(r)))


def bars_total(s, side=0):
    return f'({s.bars(side)}*144+{s.fill(side)})'


@test('universal_cancel', 'Sentinel: LP+HK cancels a whiffed s.HP for half a bar',
      features=['universal_cancel.sentinel'], p1=TEAM['sentinel'], original=True)
def _(s):
    s.meter(0, bars=2)
    s.watch('w', act=s.pt[0].act, m=bars_total(s))
    s.p1.press('HP', frames=2)
    s.mark('hp')
    s.wait(5)
    s.p1.press('LP', 'HK', frames=2)
    s.wait(80)
    s.unwatch('w')

    def cancelled(r):
        h = r.marks.get('hp')
        free = r.first('w', 'act', lambda a: a <= 1, h and h[0] + 2)
        n = free - h[0] if free and h else None
        m = [x for x in r.values('w', 'm') if x is not None]
        # meter spent: the biggest fall (a whiffed s.HP also builds meter: +23 measured)
        spent = max((m[i] - min(m[i:]) for i in range(len(m))), default=None)
        if s.original:
            _ctl['sent_hp'] = n
            return r.eq(spent, 0, 'meter spent (no cancel)') and r.ge(n, 15, 's.HP to free (whole)')
        return (r.between(spent, 60, 80, 'meter spent (half a bar = 72)')
                and r.le(n, (_ctl.get('sent_hp') or 0) - 8, 's.HP to free, at least 8 sooner than whole'))
    s.check('cancel', cancelled)


@test('parry', 'Sentinel parries a jab by tapping forward (no damage)', features=['parry.sentinel'],
      p2=TEAM['sentinel'], original=True)
def _(s):
    s.close_in(80)
    s.watch('w', hp=s.pt[1].health, act=s.pt[1].act)
    s.p1.seq([(5, ['LP'], 2)], wait=False)
    s.p2.seq([(6, [], 2), (5, [], 1)])
    s.wait(40)
    s.unwatch('w')
    if s.original:
        s.check('the jab hits', lambda r: r.true(bool(r.drops('w', 'hp')), 'damage to Sentinel', 'some', None))
    else:
        s.check('parried', lambda r: r.true(not r.drops('w', 'hp'), 'damage to Sentinel', 'none',
                                            r.drops('w', 'hp')))


def speed_of(r, tag):
    xs = r.col(tag, 'x')
    return abs(xs[-1][1] - xs[0][1]) / max(1, xs[-1][0] - xs[0][0]) if len(xs) > 1 else None


@test('speed_up', 'Juggernaut speeds up for a bar: his jump is quicker', features=['speed_up.juggernaut'],
      p1=TEAM['juggernaut'], original=True)
def _(s):
    # His command is back, down, down-back + LK+HK: he has a move of his own on
    # quarter circle back + LK+HK (speed_up.kicks_qcb). His jump is airborne 31
    # screen frames normally and 26 sped up, but his walk is not faster (2.91 a
    # frame sped up, 3.16 normally; Ryu's is): the jump is what shows it on him.
    s.meter(0, bars=3)

    def jump(tag):
        s.watch(tag, y=s.pt[0].y)
        s.p1.jump(8)
        s.until(f'{s.pt[0].y}>1', 30, 'up')
        s.until(f'{s.pt[0].y}<=0.01', 200, 'down')
        s.wait(3)
        s.unwatch(tag)
    jump('before')
    s.wait(10)
    s.p1.motion('421', 'LK', 'HK')
    s.wait(80)
    s.snap('t', bars=s.bars(0), timer=s.pt[0].speed_up_timer)
    jump('after')

    def air(r, tag):
        rows = [v for v, _, d in r.watches.get(tag, []) if d['y'] > 0.01]
        return rows[-1] - rows[0] if rows else None
    if s.original:
        s.check('nothing', lambda r: r.eq(r['t.bars'], 3, 'bars (no Speed-Up)'))
        return
    s.check('bar spent', lambda r: r.eq(r['t.bars'], 2, 'bars (from 3)'))
    s.check('timer', lambda r: r.ge(r['t.timer'], 1, 'speed-up timer'))
    s.check('quicker jump', lambda r: r.le(air(r, 'after'), (air(r, 'before') or 0) - 3,
                                           'screen frames airborne after, 3 fewer than before (31 -> 26 measured)'))


def flight_length(s, who, setting):
    s.watch('w', fly=s.pt[0].fly, act=s.pt[0].act)
    s.p1.motion('214', 'LK', 'HK')
    s.wait(900)                 # his own flight outlasts 700 frames
    s.unwatch('w')

    def length(r):
        on = r.first('w', 'fly', lambda v: v != 0)
        off = on and r.first('w', 'fly', lambda v: v == 0, on)
        n = off - on if on and off else None
        if s.original:
            return r.true(on is not None and (n is None or n > 130), f'screen frames flying, {who}\'s own time',
                          'flying, over 130 (or still at the end)', n)
        return r.between(n, 80, 110, 'screen frames flying (120 logic frames, as test_mayhem.py measured)')
    s.check('time', length)


@test('flight', 'Juggernaut: qcb+LK+HK starts flight; the command again ends it', features=['flight.juggernaut'],
      p1=TEAM['juggernaut'], original=True)
def _(s):
    s.watch('w', fly=s.pt[0].fly, act=s.pt[0].act, y=s.pt[0].y)
    s.p1.motion('214', 'LK', 'HK')
    if s.original:
        s.wait(60)
        s.unwatch('w')
        s.check('no flight', lambda r: r.true(0x18 not in r.values('w', 'act'), 'action', 'never flight (0x18)',
                                              acts_hex(r)))
        return
    s.until(f'{s.pt[0].act}==0x18', 90, 'flying')
    s.wait(40)
    s.p1.motion('214', 'LK', 'HK')
    s.wait(60)
    s.unwatch('w')
    s.check('flew', lambda r: r.true(any(r.values('w', 'fly')), '+0x201', 'set while flying', None))
    s.check('ended by the command', lambda r: r.eq(r.values('w', 'fly')[-1], 0, '+0x201 at the end'))


@test('flight_time', 'Sentinel on our flight: flight_time.sentinel=120 ends it after about 95 frames',
      features=['flight.sentinel', 'flight_time.sentinel=120'], p1=TEAM['sentinel'], original=True,
      timeout=2400)
def _(s):
    # tools/flight.py: flight.sentinel alone gives him his own numbers (the twin,
    # "without flight_time": his own time, longer); it only shows with a setting.
    flight_length(s, 'Sentinel', 'flight.sentinel')


# --- armor on a heavy (side 2 has it) ------------------------------------------------
# On the original, Juggernaut standing doesn't flinch from a
# s.LP, s.HP or s.HK (action stays 0, reaction +0x005 stays 0; he takes 3/11/11), so
# ground armor shows nothing on him. In the air he does react: Hyper Armor (armor_type
# hyper: any hit, anywhere) shows there; Super Armor does nothing in the air (tools/armor) and its
# ground case is Ryu's (test_mayhem.py), so on him it is tested in the air: unchanged.
def air_reaction(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    hit = next((i for i in range(1, len(rows)) if rows[i]['hp'] < rows[i - 1]['hp']), None)
    return None if hit is None else [hex(d['act']) for d in rows[hit:hit + 6]]


def jugg_air_hit(s):
    s.close_in(125)
    s.watch('w', act=s.pt[1].act, hp=s.pt[1].health, y=s.pt[1].y)
    s.p1.jump(8)
    s.p2.jump(8)
    s.wait(12)
    s.p1.press('HK', frames=2)
    s.wait(60)
    s.unwatch('w')


def reacts(r):
    a = air_reaction(r)
    return a is not None and any(x not in ('0x3', '0x4') for x in a)


@test('armor', 'Juggernaut: with Hyper Armor an air hit no longer knocks him out of his jump',
      features=['armor.juggernaut', 'armor_type.juggernaut=hyper'],
      p2=TEAM['juggernaut'], original=True)
def _(s):
    jugg_air_hit(s)
    if s.original:
        s.check('reacts', lambda r: r.true(reacts(r), "his action after the air hit", 'a hit reaction', air_reaction(r)))
    else:
        s.check('no reaction', lambda r: r.true(air_reaction(r) is not None and not reacts(r),
                                                "his action after the air hit", 'still jumping (0x3/0x4)', air_reaction(r)))


@test('armor', 'Juggernaut: Super Armor does nothing in the air', features=['armor.juggernaut'],
      p2=TEAM['juggernaut'])
def _(s):
    jugg_air_hit(s)
    s.check('reacts in the air', lambda r: r.true(reacts(r), "his action after the air hit", 'a hit reaction',
                                                  air_reaction(r)))


@test('ground_combos', "Wolverine's standing LP weighs less toward the dizzy", features=['ground_combos.wolverine'],
      p1=TEAM['wolverine'], original=True)
def _(s):
    s.close_in(80)
    s.watch('w', stun=s.pt[1].stun, hp=s.pt[1].health)
    s.p1.press('LP', frames=2)
    s.wait(40)
    s.unwatch('w')

    def weight(r):
        w = (r.drops('w', 'stun') or [None])[0]
        if s.original:
            _ctl['wolv_lp'] = w
            return r.ge(w, 4, 'dizzy taken by one s.LP (his lights weigh 4: ground_normal_weights)')
        return r.true(w is not None and w < (_ctl.get('wolv_lp') or 99), 'dizzy taken by one s.LP',
                      f'less than without it ({_ctl.get("wolv_lp")})', w)
    s.check('hit', lambda r: r.true(bool(r.drops('w', 'hp')), 'damage', 'the jab hits', None))
    s.check('weight', weight)


# --- shadow projectiles (custom_combo.<char> holds shadow_projectiles/<char>) ----------
def cc_time(s, side=0):
    slot = (slot_base(side) >> 10) & 7
    return f'u16(0x{s.sym("custom_combo.state") + slot * 8:08X})'


# Each: (move, where the two stand). Guard stops without and with Custom Combo:
# Ryu 1 and 3 (test_custom_combo), Cable 2 and 7, Strider, Sakura and Sentinel
# 1 and 3 (their creators are kept because they make the same object as a routine
# that hits: find_creators() in tools/shadow_projectiles.py). Iron Man: his Unibeam
# (236 + LP) is tied to him (tethered, so left out); his 63214 + LP (0x8C0A8348, a
# short blast, 65 apart) is not: 1 and 3.
SHADOW_MOVES = {'iron_man': (('63214', 'LP'), 65.0), 'cable': (('236', 'LP'), None),
                'sentinel': (('236', 'LP'), None), 'strider': (('236', 'LK'), 65.0),
                'sakura': (('214', 'LP'), 65.0)}
TEAM.update({'strider': 'strider+ken+akuma', 'sakura': 'sakura+ken+akuma'})

for who, (move, apart) in SHADOW_MOVES.items():
    @test('custom_combo', f'{who}: each shadow throws its own projectile (side 2 blocks each)',
          features=[f'custom_combo.{who}'], p1=TEAM[who], original=True)
    def _(s, who=who, move=move, apart=apart):
        # Side 2 blocks, so every projectile that connects shows as a guard stop (a hit
        # in the open would knock it away from the shadows': Sentinel's Rocket Punch).
        if not s.original:
            s.meter(0, bars=3, infinite=True)
            s.p1.motion('63214', 'LP', 'HP')
            s.until(f'{cc_time(s)}>0', 120, 'Custom Combo on')
            s.neutral(240)
        if apart:
            s.place(-apart, apart)
            s.wait(10)
        s.watch('w', stop=s.pt[1].hitstop, act=s.pt[1].act)
        s.p2.hold(4)
        s.p1.motion(*move)
        s.wait(180)
        s.p2.release()
        s.unwatch('w')

        def stops(r):
            rows = r.watches.get('w', [])
            return sum(1 for (_, _, a), (_, _, b) in zip(rows, rows[1:]) if b['stop'] > a['stop'])

        def more(r):
            n = stops(r)
            if s.original:
                _ctl[('proj', who)] = n
                return r.ge(n, 1, f'guard stops from one {who} projectile')
            base = _ctl.get(('proj', who)) or 0
            return r.true(n >= base + 2, 'guard stops', f'at least 2 more than without (the shadows\'; {base})', n)
        s.check('shadow projectiles', more)


@test('custom_combo', "iron_man: the Unibeam's shadows make no beam (tied to him: left out)",
      features=['custom_combo.iron_man'], p1=TEAM['iron_man'])
def _(s):
    # tools/shadow_projectiles.py tethered(): the beam (handler 0x8C0A7D72) ends unless
    # its owner is still in the move and takes the owner's place each frame, so a
    # shadow's copy would only sit on his own. Its creator 0x8C0A7CC8 isn't hooked:
    # no beam object is ever marked by a shadow (+0x117).
    s.meter(0, bars=3, infinite=True)
    s.p1.motion('63214', 'LP', 'HP')
    s.until(f'{cc_time(s)}>0', 120, 'Custom Combo on')
    s.neutral(240)
    beams = ("(function() local n, m = 0, 0 for i = 0, 255 do local o = 0x8C26AA54 + i * 0x1D0 "
             f"if u32(o + 16) == 0x8C0A7D72 and u32(o + 24) == {s.pt[0].base()} then n = n + 1 "
             "if u8(o + 0x117) ~= 0 then m = m + 1 end end end return n * 100 + m end)()")
    s.watch('w', b=beams, stop=s.pt[1].hitstop)
    s.p2.hold(4)
    s.p1.motion('236', 'LP')
    s.wait(120)
    s.p2.release()
    s.unwatch('w')
    s.check('his own beam', lambda r: r.ge(max(v // 100 for v in r.values('w', 'b')), 1, 'beam objects of his'))
    s.check('no shadow beam', lambda r: r.eq(max(v % 100 for v in r.values('w', 'b')), 0,
                                             'beam objects a shadow made (+0x117 set)'))


# --- settings at a non-default value ----------------------------------------------------
def start_cc(s):
    s.meter(0, bars=3, infinite=True)
    s.p1.motion('63214', 'LP', 'HP')
    s.until(f'{cc_time(s)}>0', 120, 'Custom Combo on')
    s.neutral(240)


@test('custom_combo_shadows', 'ryu_delay=16: the second shadow hits later than at 8',
      features=['custom_combo', 'custom_combo_shadows.ryu_delay=16'], original=True)
def _(s):
    # tools/custom_combo_shadows.py: shadow k is k * delay game frames behind (8 by default).
    start_cc(s)
    s.close_in(80)
    s.watch('w', hp=s.pt[1].health)
    s.p1.press('HP', frames=3)
    s.wait(120)
    s.unwatch('w')

    def spread(r):
        rows = r.watches.get('w', [])
        hits = [v for (v, _, a), (_, _, b) in zip(rows, rows[1:]) if b['hp'] < a['hp']]
        gap = hits[-1] - hits[0] if len(hits) >= 3 else None
        if s.original:
            _ctl['cc_spread'] = gap
            return r.ge(len(hits), 3, 'hits (Ryu + 2 shadows)')
        # 15 screen frames at delay 8, 21 at delay 16
        return r.true(gap is not None and gap >= (_ctl.get('cc_spread') or 99) + 4,
                      'screen frames from the first hit to the last',
                      f'at least 4 more than at delay 8 ({_ctl.get("cc_spread")})', gap)
    s.check('later shadows', spread)


@test('custom_combo_shadows', 'ryu_cancel=0: a hitting HP no longer cancels into a jab',
      features=['custom_combo', 'custom_combo_shadows.ryu_cancel=0'], original=True)
def _(s):
    # tools/custom_combo_shadows.py: _cancel 0 = the game's own chains and cancels only.
    start_cc(s)
    s.close_in(80)
    s.watch('w', act=s.pt[0].act, nml=s.pt[0].field(0x1E8), hp=s.pt[1].health)
    s.p1.press('HP', frames=2)
    s.until(f'{s.pt[0].hitstop}>0', 60, 'the HP hits')
    s.mark('hit')
    s.p1.press('LP', frames=2)
    s.wait(60)
    s.unwatch('w')

    def jab(r):
        # test_custom_combo.py's jab_delay: the jab (nml 0) starts 1-15 frames after the hit
        hit = r.marks.get('hit')
        n = next((v - hit[0] for v, _, d in r.watches.get('w', [])
                  if hit and v >= hit[0] and d['act'] == 0x14 and d['nml'] == 0), None)
        if s.original:
            return r.between(n, 1, 15, 'frames from the hit to the jab (auto cancel on)')
        return r.true(n is None, 'a jab within 60 frames', 'none (no auto cancel)', n)
    s.check('cancel', jab)


@test('flight_takeoff', 'ryu_frames=36: the takeoff rises longer than the default 16',
      features=['flight.ryu', 'flight_takeoff.ryu=hold', 'flight_takeoff.ryu_frames=36'], original=True)
def _(s):
    # tools/flight_takeoff.py: _frames is the takeoff's length (16 by default); it rises
    # as high either way, so a longer one rises for more frames (test_mayhem.rise_frames).
    s.watch('w', act=s.pt[0].act, fly=s.pt[0].fly, y=s.pt[0].y)
    s.p1.motion('214', 'LK', 'HK')
    s.until(f'{s.pt[0].act}==0x18', 90, 'flight started')
    s.wait(80)
    s.unwatch('w')

    def rise(r):
        ys = [d['y'] for _, _, d in r.watches.get('w', []) if d['act'] == 0x18]
        n = 0
        while n + 1 < len(ys) and ys[n + 1] > ys[n]:
            n += 1
        if s.original:
            _ctl['rise16'] = n
            return r.ge(n, 5, 'screen frames the default takeoff rises (8 measured)')
        return r.ge(n, (_ctl.get('rise16') or 99) + 8, f'screen frames the takeoff rises, 8 more than at 16 '
                    f'({_ctl.get("rise16")})')
    s.check('longer takeoff', rise)


@test('custom_combo_shadows', 'ryu_dash=1: LP+HP dashes out of a hitting HP',
      features=['custom_combo', 'custom_combo_shadows.ryu_dash=1'], original=True)
def _(s):
    # tools/custom_combo_shadows.py: _dash 1 = LP+HP or a double tap dashes out of the move (0 by default).
    start_cc(s)
    s.close_in(80)
    s.watch('w', act=s.pt[0].act)
    s.p1.press('HP', frames=2)
    s.until(f'{s.pt[0].hitstop}>0', 60, 'the HP hits')
    s.mark('hit')
    s.p1.press('LP', 'HP', frames=2)
    s.wait(40)
    s.unwatch('w')

    def dashed(r):
        hit = r.marks.get('hit')
        n = next((v - hit[0] for v, _, d in r.watches.get('w', []) if hit and v >= hit[0] and d['act'] == 10), None)
        if s.original:
            return r.true(n is None or n > 15, 'frames from the hit to a dash (10)', 'none soon (no dash out)', n)
        return r.between(n, 1, 15, 'frames from the hit to a dash (10)')
    s.check('dash out', dashed)

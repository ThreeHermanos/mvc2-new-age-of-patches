"""The per-character sweep: one short smoke test for every per-character Marvelous
Mayhem feature id (magic_rom.<char>, air_dash.<char>, parry.<char>...), generated
from patches/features.txt, the same table tools/autotest/coverage.py reads. A new
character or a new per-character feature in features.txt gets its tests without
an edit here, as long as its family has a check below (FAMILY): coverage.py lists a
family without one as a gap.

    python tools/autotest/run.py --suite chars --jobs 3

Not in --suite regression (about 900 builds). Each test builds the one feature id
(and what it needs), puts that character on point (side 2 for parry and armor), and
checks that the feature visibly does its thing. There are no "without" twins: the
thresholds come from the feature's design, as in test_mayhem.py's Ryu tests and
test_mayhem_chars.py (which say where each number comes from).
"""
import sys
from pathlib import Path

from dsl import test, slot_base

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import mvc2  # noqa: E402
import char_table  # noqa: E402
import speed_up as speed_up_gen  # noqa: E402
import custom_combo as cc_gen  # noqa: E402
from magic_rom_gen import slug  # noqa: E402

IDS = {slug(i): i for i in char_table.IDS}


def team(who):
    rest = [c for c in ('ken', 'akuma', 'ryu') if c != who][:2]
    return '+'.join([who] + rest)


def acts_hex(r, key='act'):
    return sorted({hex(a) for a in r.values('w', key) if a is not None})


_soft_n = [0]


def soft(s, cond, n, label):
    """Wait for cond, at most n frames, without failing (the checks still report)."""
    _soft_n[0] += 1
    m = f'sw{_soft_n[0]}'
    s.mark(m)
    s.until(f'({cond}) or VBL()-MARKS.{m}>{n}', n + 5, label)


def adjacent(s):
    """Side by side at mid-screen: the push boxes part them to their own distance."""
    s.place(-30.0, 30.0)
    s.wait(8)


# --- air dashes -----------------------------------------------------------------------
# Frames from the jump to the dash input. Anakaris: P+P before about 20 frames into his
# jump is a normal, not the dash; the same in the original game with his own forward dash.
DASH_WAIT = {'anakaris': 24}


def air_dash(s, d, wait=10, tag='w'):
    s.watch(tag, act=s.pt[0].act, x=s.pt[0].x, y=s.pt[0].y)
    s.p1.jump(8)
    s.wait(wait)
    s.p1.seq([(d, ['LP', 'HP'], 3), (5, [], 1)])
    s.wait(50)
    s.unwatch(tag)


def dash_motion(r, tag='w'):
    """(screen frames in 0x1A, x step, y step, speed) a screen frame."""
    rows = [(v, d) for v, _, d in r.watches.get(tag, []) if d['act'] == 0x1A]
    if len(rows) < 2 or rows[-1][0] == rows[0][0]:
        return len(rows), 0.0, 0.0, 0.0
    (v1, a), (v2, b) = rows[0], rows[-1]
    dx, dy, n = b['x'] - a['x'], b['y'] - a['y'], v2 - v1
    return len(rows), dx / n, dy / n, (dx * dx + dy * dy) ** 0.5 / n


def check_eight_way(s, who):
    air_dash(s, 9, DASH_WAIT.get(who, 10))

    def chk(r):
        n, dx, dy, sp = dash_motion(r)
        r.say(f'{who}: 0x1A frames {n}, dx {dx:.1f}, dy {dy:.1f}, speed {sp:.1f}; acts {acts_hex(r)}')
        # tools/magic_rom_gen.py: the 8-way dash, 1250 (20.8 a screen frame)
        return (r.ge(n, 5, 'screen frames in the air dash (0x1A)')
                and r.ge(sp, 18, 'average speed (8-way 1250: 20.8 a screen frame)')
                and r.ge(dx, 5, 'average step toward side 2 (up-forward)')
                and r.ge(dy, 3, 'average step up (up-forward)'))
    s.check('8-way air dash', chk)


def check_slow(s, who):
    air_dash(s, 6, DASH_WAIT.get(who, 10))
    # test_mayhem.py: slow is 1000 (16.7 a screen frame), under the 8-way 20.8
    s.check('slow dash', lambda r: r.ge(dash_motion(r)[0], 5, 'screen frames in the air dash (0x1A)')
            and r.between(dash_motion(r)[3], 13, 19, 'average speed (slow 1000: 16.7; 8-way 20.8)'))


def check_forward(s, who):
    air_dash(s, 4, DASH_WAIT.get(who, 10))   # back + LP+HP
    s.check('forward only', lambda r: r.ge(dash_motion(r)[0], 5, 'screen frames in the air dash (0x1A)')
            and r.ge(dash_motion(r)[1], 15, 'average step toward side 2 with back held (1250: 20.8)'))


def check_back_cancel(s, who):
    def dash(tag, back):
        s.watch(tag, act=s.pt[0].act, x=s.pt[0].x)
        s.p1.jump(8)
        s.wait(DASH_WAIT.get(who, 10))
        s.p1.seq([(6, ['LP', 'HP'], 3), (5, [], 1)])
        s.until(f'{s.pt[0].act}==0x1A', 30, 'dashing')
        if back:
            s.wait(4)
            s.p1.seq([(4, [], 3), (5, [], 1)])
        s.until(f'{s.pt[0].y}<=0.01', 160, 'landed')
        s.unwatch(tag)
        s.neutral(120)
    dash('full', False)
    dash('cut', True)

    def shorter(r):
        n = {k: sum(1 for _, _, d in r.watches.get(k, []) if d['act'] == 0x1A) for k in ('full', 'cut')}
        # test_mayhem.py's Ryu test: back ends the dash at least 5 frames early
        return (r.ge(n['full'], 8, 'screen frames dashing, untouched')
                and r.le(n['cut'], n['full'] - 5, 'screen frames dashing with back pressed (full - 5)'))
    s.check('back ends it', shorter)


# --- jumps ----------------------------------------------------------------------------
def falling(s):
    """Lua: true once side 1 is coming down (y fell since the last frame)."""
    y = s.pt[0].y
    return f'({y}<(PREV_Y or -1)-0.01) or (function() PREV_Y={y} end)()'


def check_extra_jump(s, who):
    s.watch('w', y=s.pt[0].y, act=s.pt[0].act)
    s.p1.jump(8)
    s.until(f'{s.pt[0].y}>20', 30, 'up')
    s.until(falling(s), 120, 'coming down')
    s.p1.jump(8)
    s.until(f'{s.pt[0].y}<=0.01', 300, 'landed')
    s.wait(5)
    s.unwatch('w')
    s.check('two jumps', lambda r: r.ge(len(r.peaks('w', 'y', 5)), 2, 'tops of jumps before landing'))


def jab_count(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    return sum(1 for a, b in zip([{'act': None}] + rows, rows) if b['act'] == 0x14 and a['act'] != 0x14
               and b['y'] > 0.01)


def check_infinite_air(s, who):
    # A super jump: Zangief's, Juggernaut's, Doom's and Silver Samurai's air LP lasts 22
    # to 25 frames, and their normal jump has room for one.
    s.watch('w', act=s.pt[0].act, y=s.pt[0].y)
    s.p1.super_jump()
    s.until(f'{s.pt[0].y}>20', 30, 'up')
    for _ in range(3):
        s.p1.press('LP', frames=2)
        s.mark('lp')
        s.until(f'{s.pt[0].act}==0x14 or VBL()-MARKS.lp>12 or {s.pt[0].y}<=0.01', 20, 'the jab')
        s.until(f'{s.pt[0].act}~=0x14', 40, 'the jab is over')
        s.wait(2)
    s.until(f'{s.pt[0].y}<=0.01', 200, 'landed')
    s.unwatch('w')
    # the game allows one air normal of a kind a jump (test_mayhem_chars.py: Sentinel 1 -> 2)
    s.check('more than one', lambda r: r.ge(jab_count(r), 2, 'jumping LPs in one jump'))


def check_short_jump(s, who):
    s.watch('w', y=s.pt[0].y)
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
            return r.true(False, 'two jumps', 'two tops', p)
        return r.true(p[0] < 0.7 * p[1], 'tapped jump height', f'< 70% of held ({p[1]:.0f})', f'{p[0]:.0f}')
    s.check('lower', heights)


def check_wall_jump(s, who):
    # At the edge: x still for 20 frames (Sentinel's walk creeps, with still frames between
    # steps, and the edge flag +0x1FD the check wants comes only at the last one).
    x = s.pt[0].x
    s.p1.hold(4)
    s.wait(60)
    s.until(f'(function() if math.abs({x}-(PREV_X or 0))<0.01 then SAME=(SAME or 0)+1 else SAME=0 end '
            f'PREV_X={x} return SAME>=20 end)()', 900, 'stopped at the edge')
    s.p1.release()
    s.watch('w', y=s.pt[0].y, act=s.pt[0].act)
    s.p1.super_jump()
    # tools/wall_jump.py: the kick wants y >= floor + 240
    s.until(f'{s.pt[0].y}>270', 60, 'above 240')
    s.p1.seq([(9, [], 4), (5, [], 1)])
    s.until(f'{s.pt[0].y}<=0.01', 300, 'landed')
    s.unwatch('w')
    s.check('wall jump', lambda r: r.true(0x19 in r.values('w', 'act'), 'action', 'the wall jump (0x19)',
                                          acts_hex(r)))


# --- meter --------------------------------------------------------------------------
def bars_total(s, side=0):
    return f'({s.bars(side)}*144+{s.fill(side)})'


def check_universal_cancel(s, who):
    s.meter(0, bars=2)
    s.watch('w', act=s.pt[0].act, m=bars_total(s))
    s.p1.press('HP', frames=2)
    s.wait(5)
    s.p1.press('LP', 'HK', frames=2)
    s.wait(80)
    s.unwatch('w')

    def spent(r):
        m = [x for x in r.values('w', 'm') if x is not None]
        return max((m[i] - min(m[i:]) for i in range(len(m))), default=None)
    # tools/universal_cancel: half a bar (72 of 144); a whiffed s.HP also builds a little
    s.check('half a bar', lambda r: r.between(spent(r), 60, 80, 'meter spent (half a bar = 72)'))


def check_speed_up(s, who):
    i = IDS[who]
    cmd = '421' if speed_up_gen.command(i) == speed_up_gen.RDP else '214'
    s.meter(0, bars=3)

    def jump(tag):
        s.place(-213.0, 213.0)
        s.wait(10)
        s.watch(tag, y=s.pt[0].y)
        s.p1.jump(8)
        s.until(f'{s.pt[0].y}>1', 30, 'up')
        s.until(f'{s.pt[0].y}<=0.01', 200, 'down')
        s.wait(3)
        s.unwatch(tag)
    jump('before')
    s.p1.motion(cmd, 'LK', 'HK')
    s.wait(80)
    s.snap('t', bars=s.bars(0), timer=s.pt[0].speed_up_timer)
    jump('after')

    def air(r, tag):
        rows = [v for v, _, d in r.watches.get(tag, []) if d['y'] > 0.01]
        return rows[-1] - rows[0] if rows else None
    s.check('bar spent', lambda r: r.eq(r['t.bars'], 2, f'bars (from 3; command {cmd} + LK+HK)'))
    s.check('timer', lambda r: r.ge(r['t.timer'], 1, 'speed-up timer'))
    # Ryu is airborne 30 screen frames sped up (36 normally), Juggernaut 26 (31)
    s.check('quicker jump', lambda r: r.le(air(r, 'after'), (air(r, 'before') or 0) - 2,
                                           'screen frames airborne after, 2 fewer than before'))


def cc_time(s, side=0):
    slot = (slot_base(side) >> 10) & 7
    return f'u16(0x{s.sym("custom_combo.state") + slot * 8:08X})'


def check_custom_combo(s, who):
    # tools/custom_combo.py: half circle back + LP+HP, or back, down, down-back +
    # LP+HP for the ALT_IDS (a move of their own on the half circle)
    cmd = '421' if IDS[who] in cc_gen.ALT_IDS else '63214'
    s.meter(0, bars=3)
    s.snap('before', bars=s.bars(0), cc=cc_time(s))
    s.p1.motion(cmd, 'LP', 'HP')
    s.wait(90)
    s.snap('after', bars=s.bars(0), cc=cc_time(s))
    s.check('one bar spent', lambda r: r.eq(r['after.bars'], 2, f'bars after (from 3; {cmd} + LP+HP)'))
    s.check('on', lambda r: r.between(r['after.cc'], 1, 600, 'Custom Combo time left'))


def check_flight(s, who):
    s.watch('w', fly=s.pt[0].fly, act=s.pt[0].act)
    s.p1.motion('214', 'LK', 'HK')          # tools/flight.py: qcb + LK+HK starts it
    s.until(f'{s.pt[0].act}==0x18', 90, 'flying')
    s.wait(40)
    s.p1.motion('214', 'LK', 'HK')          # the command again ends it
    s.wait(60)
    s.unwatch('w')
    s.check('flew', lambda r: r.true(any(r.values('w', 'fly')), '+0x201', 'set while flying', None))
    s.check('ended by the command', lambda r: r.eq(r.values('w', 'fly')[-1], 0, '+0x201 at the end'))


def check_ground_combos(s, who):
    adjacent(s)
    s.watch('w', stun=s.pt[1].stun, hp=s.pt[1].health)
    s.p1.press('LP', frames=2)
    s.wait(40)
    s.unwatch('w')
    s.check('hit', lambda r: r.true(bool(r.drops('w', 'hp')), 'damage', 'the jab hits', None))
    # test_mayhem.py: a standing LP weighs 1 (+0-2) with it, 4-6 without
    s.check('weight', lambda r: r.between((r.drops('w', 'stun') or [None])[0], 1, 3,
                                          'dizzy taken by one standing LP'))


# --- side 2 has it ------------------------------------------------------------------
def check_parry(s, who):
    adjacent(s)
    s.watch('w', hp=s.pt[1].health, act=s.pt[1].act)
    s.p1.seq([(5, ['LP'], 2)], wait=False)
    s.p2.seq([(6, [], 2), (5, [], 1)])
    s.wait(40)
    s.unwatch('w')
    s.check('parried', lambda r: r.true(not r.drops('w', 'hp'), f'damage to {who}', 'none', r.drops('w', 'hp')))


def check_ground_armor(s, who):
    adjacent(s)
    s.watch('w', act=s.pt[1].act, hp=s.pt[1].health)
    s.p1.press('LP', frames=2, d=2)      # crouching: Ryu's standing LP passes over Servbot
    s.wait(30)
    s.unwatch('w')
    s.check('hit', lambda r: r.true(bool(r.drops('w', 'hp')), f'damage to {who}', 'the jab hits', None))
    s.check('no stagger', lambda r: r.true(not any(a > 1 for a in r.values('w', 'act')), f"{who}'s action",
                                           'stays standing (0/1)', acts_hex(r)))


def check_air_armor(s, who):
    # Both jump and Ryu's j.HK meets them in the air. Jump heights and speeds differ, so up
    # to four tries (all four run); the check reads the first hit:
    #   1. HK once Ryu is level with them (they come down to him);
    #   2. Ryu jumps forward at them once they are up;
    #   3. Ryu jumps once they are near the top;
    #   4. Ryu jumps once they start down (Gambit tops out near 330, Ryu near 240).
    s.watch('w', act=s.pt[1].act, hp=s.pt[1].health, y=s.pt[1].y)
    py = s.pt[1].y
    for how in ('level', 'fwd', 'late', 'down'):
        adjacent(s)
        s.p2.jump(8)
        if how == 'level':
            s.p1.jump(8)
            soft(s, f'{s.pt[0].y}>40 and {s.pt[0].y}>={s.pt[1].y}-10', 40, 'level')
        elif how == 'fwd':
            soft(s, f'{s.pt[1].y}>30', 30, 'they are up')
            s.p1.jump(9)
            soft(s, f'{s.pt[0].y}>60', 40, 'Ryu is up')
        elif how == 'late':
            soft(s, f'{s.pt[1].y}>120', 40, 'near the top')
            s.p1.jump(8)
            soft(s, f'{s.pt[0].y}>60', 40, 'Ryu is up')
        else:
            soft(s, f'({py}>100 and {py}<(PY or 0)-0.01) or (function() PY={py} end)()', 80, 'coming down')
            s.p1.jump(8)
            soft(s, f'{s.pt[0].y}>60', 40, 'Ryu is up')
        s.p1.press('HK', frames=2)
        s.wait(60)
        soft(s, f'{s.pt[0].y}<=0.01 and {s.pt[1].y}<=0.01', 60, 'both down')
        s.wait(10)
    s.unwatch('w')

    def reaction(r):
        """[(act, in the air)] for 6 screen frames from the first hit taken in the air."""
        rows = [d for _, _, d in r.watches.get('w', [])]
        hit = next((i for i in range(1, len(rows))
                    if rows[i]['hp'] < rows[i - 1]['hp'] and rows[i]['y'] > 0.01), None)
        return None if hit is None else [(d['act'], d['y'] > 0.01) for d in rows[hit:hit + 6]]

    def no_stagger(r):
        x = reaction(r)
        ok = x is not None and all(a in ((3, 4) if air else (0, 3, 4)) for a, air in x)
        return r.true(ok, f"{who}'s action after the air hit",
                      'still jumping (0x3/0x4); once down, touching down (0x3), the landing (0x4) or standing (0x0)',
                      None if x is None else [hex(a) + ('' if air else ' down') for a, air in x])
    s.check('no stagger in the air', no_stagger)


# family -> (check, the character is side 2)
FAMILY = {
    'magic_rom': (check_eight_way, False),
    'air_dash': (check_eight_way, False),
    'air_dash_slow': (check_slow, False),
    'air_dash_forward': (check_forward, False),
    'air_dash_back_cancel': (check_back_cancel, False),
    'extra_jump': (check_extra_jump, False),
    'infinite_air': (check_infinite_air, False),
    'short_jump': (check_short_jump, False),
    'wall_jump': (check_wall_jump, False),
    'universal_cancel': (check_universal_cancel, False),
    'speed_up': (check_speed_up, False),
    'custom_combo': (check_custom_combo, False),
    'flight': (check_flight, False),
    'ground_combos': (check_ground_combos, False),
    'parry': (check_parry, True),
    'armor': (check_ground_armor, True),
}


def per_character_ids():
    """[(family, character, feature id)] for every per-character Mayhem id."""
    feats, default, order, needs, conflicts, gens = mvc2.load_features(files=False)
    out = []
    for fid in order:
        fam, _, who = fid.partition('.')
        if fid in default or who not in IDS:
            continue
        out.append((fam, who, fid))
    return out


for fam, who, fid in per_character_ids():
    if fam not in FAMILY:
        continue
    chk, side2 = FAMILY[fam]
    kw = {'p2': team(who)} if side2 else {'p1': team(who)}
    timeout = 2400 if fam in ('wall_jump', 'air_dash_back_cancel') else None
    if timeout:
        kw['timeout'] = timeout

    @test(fam, f'sweep: {who}', features=[fid], **kw)
    def _(s, chk=chk, who=who):
        chk(s, who)

    if fam == 'armor':                   # Hyper Armor holds in the air too (armor_type)
        @test(fam, f'sweep: {who} (Hyper Armor)', features=[fid, f'armor_type.{who}=hyper'], **kw)
        def _(s, who=who):
            check_air_armor(s, who)

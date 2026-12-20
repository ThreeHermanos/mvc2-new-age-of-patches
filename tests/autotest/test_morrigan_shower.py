"""Morrigan's Finishing Shower of bats (morrigan_shower, tools/morrigan_shower.py): Morrigan on
point against Ryu. Down, down-back, back + LP+HP, on the ground or in a jump, with a bar: she
holds her place, spreads her wings and sixteen bats fly from them (22/0 to 22/4) in bursts of
six, 12 frames apart; a punch pressed before the second burst leaves adds a bat, up to 20. Each
bat leaves along her facing, fanned from 40 degrees up to 20 down (the first, faster one level),
flies straight 6 frames, then steers at its own point on Ryu, at random up to 12 dots across and
50 up or down from his middle, turning at most 3 degrees a frame. A bat that would need to turn
more than 120 degrees at once, or end up more than 90 degrees from the way it set out, flies
straight on and off the screen. The first bat holds Ryu on his feet in a heavy hit stun. Every
bat but each burst's sixth does chip damage. After the last burst she holds her finish 48 frames,
so a second Shower does not combo after the first. On the ground it is also a delayed hyper
combo: with Ryu on point and Morrigan his partner, the command during his Shinku Hadouken brings
her in with it.
"""
import math
import sys
from pathlib import Path

from dsl import test, METER_LEVEL

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
import morrigan_shower as ms  # noqa: E402

TEAMS = dict(p1='morrigan+ryu+akuma', p2='ryu+ken+akuma')
SP_TYPE = 0x1E9          # pl_sp_type: 10 the air Finishing Shower, 1 Soul Fist, 7 the ground Shower
N_SUPER, N_SPECIAL = 29, 21
SHOWER, SOUL, GROUND_SHOWER = 10, 1, 7
CHAR_NO = 0x158          # char_no: .b.no, then .b.grp
TIMER0 = 0x1C
SPREAD_X, SPREAD_Y = ms.SPREAD_X * ms.DOT_X, ms.SPREAD_Y * ms.DOT_Y     # units
MOST = 10                # of 16 bats, the fewest that hit: aimed up to 50 dots above or below his middle, some miss
CHIPS = ms.SHOTS - len(range(ms.NOCHIP_PLACE, ms.SHOTS, ms.PER_BURST))   # 16 bats, all but each burst's sixth: 14
MINE = ("local me = PT(0) & 0x1FFFFFFF local at = math.atan for i = 0, 255 do local o = 0x8C26AA54 + i * 0x1D0 "
        "if (u32(o + 24) & 0x1FFFFFFF) == me and u32(o + 16) ~= 0 and u16(o + 0x26) == 0x300 ")
LUA_FAN = '{' + ', '.join(f'[{k}] = {a}' for k, a in enumerate(ms.FAN + (ms.FIRST_FAN,))) + '}'


def bat_lua(s, what):
    """A Lua expression over her live bats (Soul Fist works, ef_no 0x300, of hers):
    'n' how many; 'lost' how many fly straight on, having given up (routine_2 1);
    'spread' the largest |timer0| * 1000 + the largest |timer1|, their points' distance from his middle;
    'anims' a mask of their animation numbers (22/n);
    'head' the lowest and highest heading, degrees up from her facing, of bats on their straight
        stretch, as (lowest + 100) * 1000 + highest + 100 (0: none);
    'dev' the most, in tenths of a degree, any flying bat's heading is from the way it set out;
    'turn' the most, in hundredths of a degree, any steering bat turned a game frame: the turn since
        the last sample over the game frames its flight took (how far it moved / its speed).
    Headings are in dots (units / DOT_X, DOT_Y), as the bats steer."""
    fly = 'and u8(o + 4) == 1 and u8(o + 5) == 0 '
    face = 'local f = (u16(PT(0) + 0x130) == 0) and -1 or 1 '
    vel = f'local vx, vy = f32(o + 0x5C) / {ms.DOT_X}, f32(o + 0x60) / {ms.DOT_Y} '
    start, body, ret = 'local n, x, y = 0, 0, 0 ', '', 'n'
    if what == 'n':
        body = 'and u8(o + 4) < 3 then n = n + 1 end'
    elif what == 'lost':
        body = 'and u8(o + 4) < 3 and u8(o + 6) == 1 then n = n + 1 end'
    elif what == 'spread':
        body = ('and u8(o + 4) < 3 then local a, b = math.abs(s16(o + 0x1C)), math.abs(s16(o + 0x1E)) '
                'if a > x then x = a end if b > y then y = b end end')
        ret = 'x * 1000 + y'
    elif what == 'anims':
        body = 'and u8(o + 4) < 3 then n = n | (1 << (u8(o + 0x158) & 31)) end'
    elif what == 'head':
        start = face + 'local n, lo, hi = 0, 999, -999 '
        body = (f'{fly}and u8(o + 6) == 0 and (u8(o + 0x21) & 4) == 0 and u8(o + 7) >= 1 '
                f'and u8(o + 7) < {ms.STRAIGHT} then {vel}local a = math.deg(at(vy, f * vx)) n = n + 1 '
                'if a < lo then lo = a end if a > hi then hi = a end end')
        ret = 'n == 0 and 0 or (math.floor(lo + 0.5) + 100) * 1000 + math.floor(hi + 0.5) + 100'
    elif what == 'dev':
        start = face + f'local F = {LUA_FAN} local n = 0 '
        body = (f'{fly}then {vel}local t = u8(o + 0x21) local k = ((t & 4) ~= 0) and {len(ms.FAN)} or ((t >> 4) & 7) '
                'local r = math.rad(F[k]) local c = (f * vx * math.cos(r) + vy * math.sin(r)) / math.sqrt(vx * vx + vy * vy) '
                'if c > 1 then c = 1 elseif c < -1 then c = -1 end local d = math.floor(math.deg(math.acos(c)) * 10 + 0.5) '
                'if d > n then n = d end end')
    elif what == 'turn':
        start = '_MO_TURN = _MO_TURN or {} local n = 0 '
        body = (f'{fly}and u8(o + 6) == 0 and u8(o + 7) >= {ms.STRAIGHT} then {vel}local a = at(vy, vx) '
                f'local px, py = f32(o + 0x34) / {ms.DOT_X}, f32(o + 0x38) / {ms.DOT_Y} '
                f'local sp = ((u8(o + 0x21) & 4) ~= 0) and {ms.FIRST_SPEED} or {ms.SPEED} '
                'local id = s16(o + 0x1C) * 65536 + s16(o + 0x1E) local p = _MO_TURN[o] '
                'if p and p[1] == id then local k = math.floor(math.sqrt((px - p[3]) ^ 2 + (py - p[4]) ^ 2) / sp + 0.5) '
                'if k >= 1 and k <= 3 then local d = math.abs(a - p[2]) '
                'if d > math.pi then d = 2 * math.pi - d end d = math.floor(math.deg(d) / k * 100 + 0.5) '
                'if d > n then n = d end end end _MO_TURN[o] = {id, a, px, py} end')
    return f'(function() {start}{MINE}{body} end return {ret} end)()'


def watch(s):
    c, r = s.pt[0], s.pt[1]
    s.watch('w', act=c.act, sp=c.field(SP_TYPE), r2=c.r2, x=c.x, y=c.y, anim=c.field(CHAR_NO, 'u16'),
            t0=c.field(TIMER0, 's16'), bars=f'u8(0x{METER_LEVEL:08X})', bg=c.field(0x328, 's8'),
            dt=c.field(0x3F8, 's8'), hp=r.health, ract=r.act, combo=r.field(0x270, 's16'), rx=r.x, ry=r.y,
            bats=bat_lua(s, 'n'), lost=bat_lua(s, 'lost'), spread=bat_lua(s, 'spread'),
            anims=bat_lua(s, 'anims'), head=bat_lua(s, 'head'), dev=bat_lua(s, 'dev'), turn=bat_lua(s, 'turn'),
            fired=c.field(7, 'u8'))


def rows(r):
    return [d for _, _, d in r.watches.get('w', [])]


def in_move(r, sp, act=N_SUPER):
    return [d for d in rows(r) if d['act'] == act and d['sp'] == sp]


def air_shower(s, shots=True, jump=9, before=8):
    """A jump (up-forward by default), then down, down-back, back + LP+HP once she has risen."""
    watch(s)
    s.p1.seq([(jump, [], 3), (5, [], 1)])
    s.wait(before)
    s.p1.motion('214', 'LP', 'HP')
    s.wait(40)
    if shots:
        s.shot('wings')
    s.wait(50)
    if shots:
        s.shot('bats')
    s.wait(60)
    s.neutral(400)
    s.unwatch('w')
    s.snap('after', bars=f'u8(0x{METER_LEVEL:08X})', act=s.pt[0].act, y=s.pt[0].y,
           bg=s.pt[0].field(0x328, 's8'), dt=s.pt[0].field(0x3F8, 's8'))


def started(r):
    m = in_move(r, SHOWER)
    return r.true(bool(m), 'act 29 with pl_sp_type 10', 'seen', sorted({(d['act'], d['sp']) for d in rows(r)}))


def hovers(r):
    m = in_move(r, SHOWER)
    ys = [d['y'] for d in m if d['r2'] in (1, 2, 3)]
    anims = sorted({d['anim'] for d in m})
    firing = [d for d in m if d['r2'] == 2]
    r.say(f'{len(m)} frames in the move ({len(firing)} firing); her y {round(min(ys, default=0))}..'
          f'{round(max(ys, default=0))}; animations {[hex(a) for a in anims]}')
    return (r.true(bool(ys) and max(ys) - min(ys) < 1 and min(ys) > 20, 'her height in the move',
                   'one height, off the floor', (round(min(ys, default=0)), round(max(ys, default=0))))
            and r.true({0x1600, 0x1601, 0x1602} <= set(anims), 'animations', '22/0, 22/1, 22/2',
                       [hex(a) for a in anims]))


def bat_hits(r, least):
    """Hits in one combo: the highest combo count (two hits in one frame are one drop of his health)."""
    d = r.drops('w', 'hp')
    counts = [x['combo'] for x in rows(r)]
    r.say(f'health drops {d}, total {sum(d)}; Ryu combo counts {sorted(set(counts))}; '
          f'bats that lost him at once: up to {max((x["lost"] for x in rows(r)), default=0)}')
    return r.ge(max(counts, default=0), least, 'hits in one combo')


def lands(r):
    ok = r['after.y'] is not None and abs(r['after.y']) < 1 and r['after.act'] <= 1
    return r.true(ok, 'Morrigan after', 'standing on the floor, free', (r['after.act'], r['after.y']))


def first_bat(r):
    """The first bat keeps Ryu on his feet until the second hits."""
    m = rows(r)
    fire = next((k for k, d in enumerate(m) if d['act'] == N_SUPER and d['sp'] == SHOWER and d['r2'] == 2), None)
    hits = [k for k in range(1, len(m)) if m[k]['hp'] < m[k - 1]['hp']]
    if fire is None or len(hits) < 2:
        return r.true(False, 'firing and two hits', 'seen', (fire, hits[:2]))
    a, b = hits[0] - fire, hits[1] - fire
    between = [m[k]['ry'] for k in range(hits[0], hits[1])]
    r.say(f'first hit {a} frames into the firing, second {b}; Ryu\'s height between {max(between):.1f}')
    return (r.ge(b - a, 2, 'frames from the first hit to the second')
            and r.true(max(between) < 1, 'Ryu between the first two hits', 'on his feet', round(max(between), 1)))


def spread(r):
    v = [d['spread'] for d in rows(r) if d['bats']]
    xs, ys = max((x // 1000 for x in v), default=0), max((x % 1000 for x in v), default=0)
    r.say(f'largest offsets from his middle: {xs} across, {ys} up or down (units)')
    return (r.true(SPREAD_X * 0.5 < xs <= SPREAD_X + 1, 'the widest point across', f'up to {SPREAD_X:.0f}', xs)
            and r.true(SPREAD_Y * 0.5 < ys <= SPREAD_Y + 1, 'the widest point up or down', f'up to {SPREAD_Y:.0f}', ys))


def no_bats_left(r):
    m = rows(r)
    return r.true(bool(m) and m[-1]['bats'] == 0, 'her bats at the end', 0, m[-1]['bats'] if m else None)


def bursts(r):
    """Bats leave PER_BURST at a time, EVERY frames apart."""
    m = rows(r)
    steps = [(m[k]['fired'] - m[k - 1]['fired'], m[k]['t0']) for k in range(1, len(m)) if m[k]['fired'] > m[k - 1]['fired']]
    sizes, t0s = [n for n, _ in steps], sorted({t for _, t in steps[:-1]})
    r.say(f'bats leaving at once {sizes}; her timer0 as they leave {t0s}')
    # a sample can come a game frame after the burst, its timer0 already one down
    return (r.eq(sizes, [6, 6, 4], 'bats a burst (16)')
            and r.true(bool(t0s) and set(t0s) <= {ms.EVERY, ms.EVERY - 1}, 'timer0 as a burst leaves: game frames to the next',
                       f'{ms.EVERY} (or {ms.EVERY - 1}, sampled a frame late)', t0s))


def bat_anims(r):
    seen = 0
    for d in rows(r):
        seen |= d['anims']
    names = [n for n in range(32) if seen >> n & 1]
    return r.eq(names, [ms.BAT, ms.BURST], 'animations on a bat (22/n)')


def launch(r):
    v = [d['head'] for d in rows(r) if d['head']]
    lo, hi = min((x // 1000 for x in v), default=100) - 100, max((x % 1000 for x in v), default=100) - 100
    r.say(f'straight-stretch headings {lo} to {hi} degrees up from her facing')
    return (r.eq(lo, min(ms.FAN), 'the lowest heading')
            and r.eq(hi, max(ms.FAN), 'the highest heading'))


def steering(r, least_dev=0):
    turn = max((d['turn'] for d in rows(r)), default=0) / 100
    dev = max((d['dev'] for d in rows(r)), default=0) / 10
    r.say(f'the sharpest turn in a frame {turn:.2f} degrees; furthest from the way set out {dev:.1f} degrees')
    return (r.true(turn <= ms.TURN + 0.05, 'the sharpest turn in a frame', f'at most {ms.TURN}', turn)
            and r.true(least_dev <= dev <= ms.GIVE_UP + 0.5, 'the furthest from the way set out',
                       f'{least_dev} to {ms.GIVE_UP}', dev))


@test('morrigan_shower', 'down, down-back, back + LP+HP in a jump straight up, Ryu across the screen: the '
      'Finishing Shower of bats for 1 bar, its bats hit him, and she lands', timeout=300, original=True, **TEAMS)
def _(s):
    s.meter(0, bars=3)
    s.health(1)
    s.neutral()
    s.place(-200, 200)
    s.wait(5)
    air_shower(s, jump=8)

    if s.original:
        s.check('no hyper', lambda r: (
            r.true(not in_move(r, SHOWER), 'act 29, type 10', 'never', '')
            and r.eq(r['after.bars'], 3, 'bars after')))
        return
    s.check('it starts', started)
    s.check('it costs 1 bar', lambda r: r.eq(r['after.bars'], 2, 'bars after (3 before)'))
    s.check('she hangs in the air on 22/0, 22/1 and 22/2', hovers)
    s.check(f'at least {MOST} of the sixteen bats hit Ryu', lambda r: bat_hits(r, MOST))
    s.check('the first bat holds Ryu on his feet until the second', first_bat)
    s.check('each bat aims at its own point near his middle', spread)
    s.check('they leave in bursts of six, 12 frames apart', bursts)
    s.check('each leaves along her facing, fanned from 40 degrees up to 20 down', launch)
    s.check('they turn at most 3 degrees a frame, and never more than 90 from the way they set out', steering)
    s.check('a bat that hits bursts as 22/4: no other animation', bat_anims)
    s.check('no bat is left after the move', no_bats_left)

    def dark(r):
        m = [d for d in in_move(r, SHOWER) if d['r2'] in (2, 3)]
        return r.true(bool(m) and all(d['bg'] > 0 and d['dt'] > 0 for d in m),
                      'hyper_bg_tm and delay_timer while she fires', 'set every frame',
                      sorted({(d['bg'], d['dt']) for d in m}))
    s.check('the dark screen and the DHC window while she fires', dark)
    s.check('she lands and is free', lands)
    s.check('the dark screen and the DHC window close after the move', lambda r: r.true(
        r['after.bg'] <= 0 and r['after.dt'] <= 0, 'hyper_bg_tm, delay_timer', '0, 0', (r['after.bg'], r['after.dt'])))


MASH = [(5, ['LP'], 1), (5, [], 1), (5, ['HP'], 1), (5, [], 1)] * 12


@test('morrigan_shower', 'mashing punch as the first bats leave: 20 bats at most', timeout=300, **TEAMS)
def _(s):
    s.meter(0, bars=3)
    s.health(1)
    s.neutral()
    s.place(-150, 150)
    s.wait(20)
    watch(s)
    s.p1.motion('214', 'LP', 'HP')
    s.until(f'{s.pt[0].field(7)}>=1', 150, 'the first burst')
    s.p1.seq(MASH)
    s.wait(150)
    s.neutral(400)
    s.unwatch('w')
    s.snap('after', bars=f'u8(0x{METER_LEVEL:08X})', act=s.pt[0].act, y=s.pt[0].y)
    s.check('it starts', started)
    s.check('20 bats leave', lambda r: r.eq(max(x['fired'] for x in rows(r)), ms.MAX_SHOTS, 'bats'))
    s.check(f'at least {MOST} hit Ryu, at most 20', lambda r: bat_hits(r, MOST) and r.le(max(x['combo'] for x in rows(r)), ms.MAX_SHOTS, 'hits'))
    s.check('it costs 1 bar', lambda r: r.eq(r['after.bars'], 2, 'bars after (3 before)'))
    s.check('she lands and is free', lands)


@test('morrigan_shower', 'mashing only after the second burst has left: still 16 bats', timeout=300, **TEAMS)
def _(s):
    s.meter(0, bars=3)
    s.health(1)
    s.close_in(200)
    s.neutral()
    watch(s)
    s.p1.motion('214', 'LP', 'HP')
    s.until(f'{s.pt[0].field(7)}>{ms.MASH_UNTIL}', 200, 'the second burst')
    s.p1.seq(MASH)
    s.wait(100)
    s.neutral(400)
    s.unwatch('w')
    s.check('16 bats leave', lambda r: r.eq(max(x['fired'] for x in rows(r)), ms.SHOTS, 'bats'))


@test('morrigan_shower', 'on the ground: the Finishing Shower of bats where she stands', timeout=300, **TEAMS)
def _(s):
    s.meter(0, bars=3)
    s.health(1)
    s.close_in(200)
    s.neutral()
    s.wait(20)
    watch(s)
    s.p1.motion('214', 'LP', 'HP')
    s.wait(80)
    s.shot('ground')
    s.wait(60)
    s.neutral(400)
    s.unwatch('w')
    s.snap('after', bars=f'u8(0x{METER_LEVEL:08X})', act=s.pt[0].act, y=s.pt[0].y)
    s.check('it starts', started)

    def grounded(r):
        ys = [d['y'] for d in in_move(r, SHOWER)]
        return r.true(bool(ys) and max(ys) < 1, 'her height in the move', 'on the floor', round(max(ys, default=0), 1))
    s.check('she stays on the floor', grounded)
    s.check(f'at least {MOST} of the sixteen bats hit Ryu', lambda r: bat_hits(r, MOST))
    s.check('the first bat holds Ryu on his feet until the second', first_bat)
    s.check('it costs 1 bar', lambda r: r.eq(r['after.bars'], 2, 'bars after (3 before)'))
    s.check('she stands and is free', lands)


@test('morrigan_shower', 'with no bar: no hyper', timeout=300, **TEAMS)
def _(s):
    s.meter(0, bars=0)
    s.close_in(200)
    s.neutral()
    air_shower(s, shots=False)
    s.check('no hyper', lambda r: r.true(not in_move(r, SHOWER), 'act 29, type 10', 'never', ''))


@test('morrigan_shower', 'in a super jump over Ryu: the bats can\'t turn down to him and fly off', timeout=300, **TEAMS)
def _(s):
    s.meter(0, bars=3)
    s.health(1)
    s.close_in(200)
    s.neutral()
    watch(s)
    s.p1.seq([(2, [], 3), (9, [], 3), (5, [], 1)])
    s.wait(16)
    s.p1.motion('214', 'LP', 'HP')
    s.wait(80)
    s.shot('super_jump')
    s.wait(80)
    s.neutral(500)
    s.unwatch('w')
    s.snap('after', bars=f'u8(0x{METER_LEVEL:08X})', act=s.pt[0].act, y=s.pt[0].y)
    s.check('it starts', started)

    def over(r):
        most = max((d['lost'] for d in rows(r)), default=0)
        c = max((d['combo'] for d in rows(r)), default=0)
        r.say(f'bats flying straight on at once: up to {most}; hits {c}')
        return r.ge(most, 1, 'bats that gave up') and r.le(c, MOST - 1, 'hits')
    s.check('most bats give up and miss him', over)
    s.check('they leave: no bat is left', no_bats_left)
    s.check('she lands and is free', lands)


@test('morrigan_shower', 'once a jump: not after an air special in the same jump', timeout=300, **TEAMS)
def _(s):
    s.meter(0, bars=3)
    s.close_in(200)
    s.neutral()
    watch(s)
    s.p1.seq([(8, [], 3), (5, [], 1)])
    s.wait(6)
    s.p1.motion('236', 'LP')              # an air special first: her air Soul Fist
    s.wait(20)
    s.p1.motion('214', 'LP', 'HP')
    s.wait(30)
    s.neutral(400)
    s.unwatch('w')
    s.snap('after', bars=f'u8(0x{METER_LEVEL:08X})')
    s.check('no hyper after an air special in the same jump', lambda r: (
        r.true(not in_move(r, SHOWER), 'act 29, type 10', 'never', sorted({(d['act'], d['sp']) for d in rows(r)}))
        and r.eq(r['after.bars'], 3, 'bars after')))


@test('morrigan_shower', 'down, down-forward, forward + LP+HP is still her ground Finishing Shower and '
      'her air Soul Fist', timeout=300, **TEAMS)
def _(s):
    s.meter(0, bars=3)
    s.health(1)
    s.close_in(200)
    s.neutral()
    s.wait(20)                            # forward let go: forward, down, down-forward is Silhouette Blade
    watch(s)
    s.p1.motion('236', 'LP', 'HP')
    s.wait(60)
    s.neutral(500)
    s.p1.seq([(9, [], 3), (5, [], 1)])
    s.wait(8)
    s.p1.motion('236', 'LP', 'HP')
    s.wait(30)
    s.neutral(400)
    s.unwatch('w')
    s.check('the ground Finishing Shower (type 7), then the air Soul Fist, never the bats', lambda r: (
        r.true(bool(in_move(r, GROUND_SHOWER)), 'ground Finishing Shower (act 29, type 7)', 'seen',
               sorted({(d['act'], d['sp']) for d in rows(r)}))
        and r.true(bool(in_move(r, SOUL, N_SPECIAL)), 'air Soul Fist (act 21, type 1)', 'seen', '')
        and r.true(not in_move(r, SHOWER), 'act 29, type 10', 'never', '')
        and (bat_hits(r, 0) or True)))



@test('morrigan_shower', 'Ryu super jumps forward as she spreads her wings: bats that can\'t turn sharply enough '
      'lose him, miss and fly off', timeout=300, **TEAMS)
def _(s):
    s.meter(0, bars=3)
    s.health(1)
    s.neutral()
    s.place(-150, 150)
    s.wait(20)
    watch(s)
    s.p1.motion('214', 'LP', 'HP')
    s.until(f'{s.pt[0].field(6)}==1 and {s.pt[0].act}==29', 120, 'her wings')
    s.p2.seq([(2, [], 2), (9, [], 3), (5, [], 1)])   # a super jump forward, over the bats
    s.wait(200)
    s.neutral(400)
    s.unwatch('w')

    def lost(r):
        most = max((d['lost'] for d in rows(r)), default=0)
        c = max((d['combo'] for d in rows(r)), default=0)
        r.say(f'bats that lost him at once: up to {most}; hits {c}')
        return r.ge(most, 1, 'bats that lost him')
    s.check('some bats lose him and miss', lost)
    s.check('they leave: no bat is left', no_bats_left)


@test('morrigan_shower', 'Ryu guards: every bat but each burst\'s sixth does chip damage, 1 a bat, and none hits',
      timeout=300, **TEAMS)
def _(s):
    s.meter(0, bars=3)
    s.health(1)
    s.neutral()
    s.place(-150, 150)
    s.wait(20)
    watch(s)
    s.p2.hold(4)                          # side 2 guards from here on
    s.p1.motion('214', 'LP', 'HP')
    s.wait(200)
    s.p2.release()
    s.neutral(400)
    s.unwatch('w')

    def chip(r):
        d = r.drops('w', 'hp')
        hit = [x['combo'] for x in rows(r) if x['combo'] > 0]
        r.say(f'health drops {d} (two bats can chip on one frame); combo counts {sorted(set(hit))}')
        return (r.true(not hit, 'hits on Ryu', 'none', sorted(set(hit)))
                and r.eq(sum(d), CHIPS, 'chip in all (1 a bat: 16 bats, each burst\'s sixth none)'))
    s.check(f'he guards them all, and {CHIPS} chip him', chip)


@test('morrigan_shower', 'a second Shower as soon as she can move: it does not combo after the first',
      timeout=400, **TEAMS)
def _(s):
    s.meter(0, bars=5)
    s.health(1)
    s.neutral()
    s.place(-75, 75)
    s.wait(20)
    watch(s)
    s.p1.motion('214', 'LP', 'HP')
    s.until(f'{s.pt[0].field(6)}==3', 300, 'her finish')
    s.until(f'{s.pt[0].act}~=29', 200, 'she can move')
    s.p1.motion('214', 'LP', 'HP')
    s.wait(300)
    s.neutral(300)
    s.unwatch('w')

    def apart(r):
        m = rows(r)
        inside = [k for k, d in enumerate(m) if d['act'] == N_SUPER and d['sp'] == SHOWER]
        runs = [k for k in range(1, len(inside)) if inside[k] - inside[k - 1] > 1]
        if not runs:
            return r.true(False, 'two Showers', 'seen', len(inside))
        second = inside[runs[0]]
        top = max((d['combo'] for d in m[:second]), default=0)
        hit = next((k for k in range(second + 1, len(m)) if m[k]['hp'] < m[k - 1]['hp']), None)
        trail = [(d['combo'], d['ract'], round(d['ry'])) for d in m[second - 3:second + 3]]
        r.say(f'first Shower {top} hits; around the second\'s start (combo, his act, his y) {trail}; '
              f'his combo at its first hit {m[hit]["combo"] if hit else None}')
        return r.true(top > 0 and hit is not None and m[hit]['combo'] <= 2, 'his combo at the second Shower\'s first hit',
                      'a new combo (1, or 2 for two bats in a frame)', m[hit]['combo'] if hit else None)
    s.check('the second Shower starts a new combo', apart)


@test('morrigan_shower', 'in a jump right over Ryu: bats that would turn more than 90 degrees from the way they '
      'set out fly straight on and off the screen', timeout=300, **TEAMS)
def _(s):
    s.meter(0, bars=3)
    s.health(1)
    s.neutral()
    s.place(-20, 20)
    s.wait(20)
    watch(s)
    s.p1.seq([(8, [], 3), (5, [], 1)])
    s.wait(10)
    s.p1.motion('214', 'LP', 'HP')
    s.wait(250)
    s.neutral(400)
    s.unwatch('w')

    def gave_up(r):
        most = max((d['lost'] for d in rows(r)), default=0)
        c = max((d['combo'] for d in rows(r)), default=0)
        r.say(f'bats flying straight on at once: up to {most}; hits {c}')
        return r.ge(most, 1, 'bats that gave up') and r.le(c, ms.SHOTS - 1, 'hits')
    s.check('some bats give up and miss', gave_up)
    s.check('none turns past 90 degrees from the way it set out', lambda r: steering(r, 45))
    s.check('they leave: no bat is left', no_bats_left)


DHC_TEAMS = dict(p1='ryu+morrigan+akuma', p2='ryu+ken+akuma')
N_CHANGE = 28            # act_st: the point leaves as the partner comes in
GAME_STOP = 0x8C2895F6   # game_stop: the hyper flash's freeze
DELAY_FLAG = 0x3F9       # delay_flag: set by pl_hyper_start, his partners' delayed hyper checks run


def dhc(s, motion):
    """Ryu's Shinku Hadouken, then Morrigan's command during it: her delayed hyper combo."""
    s.meter(0, bars=3)
    s.health(1)
    s.close_in(200)
    s.neutral()
    s.wait(20)
    watch(s)
    s.p1.motion('236', 'LP', 'HP')
    s.until(f'{s.pt[0].act}=={N_SUPER}', 60, 'his hyper')
    s.until(f'{s.pt[0].field(DELAY_FLAG)}~=0', 120, 'his flash: the delayed hyper window')
    s.until(f'u8(0x{GAME_STOP:08X})==0', 120, 'the fight goes on after his flash')
    s.wait(3)
    s.p1.motion(motion, 'LP', 'HP')
    s.wait(300)
    s.neutral(400)
    s.unwatch('w')
    s.snap('after', bars=f'u8(0x{METER_LEVEL:08X})', act=s.pt[0].act, y=s.pt[0].y)


@test('morrigan_shower', 'during Ryu\'s Shinku Hadouken, down, down-back, back + LP+HP: Morrigan comes in '
      'with the Finishing Shower of bats as a delayed hyper combo', timeout=400, original=True, **DHC_TEAMS)
def _(s):
    dhc(s, '214')
    tagged = lambda r: any(d['act'] == N_CHANGE for d in rows(r))
    if s.original:
        s.check('no partner and no bats', lambda r: (
            r.true(not tagged(r), 'act 28', 'never', sorted({d['act'] for d in rows(r)}))
            and r.true(not any(d['bats'] for d in rows(r)), 'her bats', 'none', '')))
        return
    s.check('Ryu tags out (act 28)', lambda r: r.true(tagged(r), 'act 28', 'seen', sorted({d['act'] for d in rows(r)})))

    def shower(r):
        bats = max((d['bats'] for d in rows(r)), default=0)
        stand = [d['y'] for d in in_move(r, SHOWER)]
        r.say(f'bats in flight at once up to {bats}; her height in the move {max(stand, default=None)}')
        return (r.true(bool(stand) and max(stand) < 1, 'Morrigan in the Shower (act 29, type 10)', 'on the floor',
                       max(stand, default=None))
                and r.ge(bats, 1, 'her bats'))
    s.check('Morrigan does the Shower standing, and its bats fly', shower)
    s.check(f'the combo goes on: at least {MOST} hits', lambda r: bat_hits(r, MOST))
    s.check('2 bars in all', lambda r: r.eq(r['after.bars'], 1, 'bars after (3 before)'))
    s.check('no bat is left after the move', no_bats_left)


@test('morrigan_shower', 'during Ryu\'s Shinku Hadouken, down, down-forward, forward + LP+HP is still her '
      'ground Finishing Shower as a delayed hyper combo', timeout=400, **DHC_TEAMS)
def _(s):
    dhc(s, '236')
    s.check('Morrigan comes in with her own Finishing Shower (act 29, type 7), never the bats', lambda r: (
        r.true(any(d['act'] == N_CHANGE for d in rows(r)), 'act 28', 'seen', sorted({d['act'] for d in rows(r)}))
        and r.true(bool(in_move(r, GROUND_SHOWER)), 'act 29, type 7', 'seen', sorted({(d['act'], d['sp']) for d in rows(r)}))
        and r.true(not in_move(r, SHOWER), 'act 29, type 10', 'never', '')))

"""Dhalsim's counters (dhalsim_counter, tools/dhalsim_counter.py): Dhalsim on point against Ryu.
Back, down, down-back + punch is the medium counter, + kick the low counter, on the ground; in the
air, + any button the air counter, drifting as in an air Yoga Fire. An attack of the stance's kind
is caught: light buttons knock Ryu down, heavy buttons bounce him up and Dhalsim teleports to him
and falls free in a super jump before he lands. Any other attack hits Dhalsim. Light stances catch
on frames 3 to 42 of the 60-frame pose, heavy ones on 3 to 22, and he flashes white just then. A
counter that catches nothing ends in 10 frames he can be hit in; one that catches leaves him free.
"""
from dsl import test

TEAMS = dict(p1='dhalsim+ken+akuma', p2='ryu+ken+akuma')
SP_TYPE = 0x1E9          # pl_sp_type: 14 the counters
DM_ATTR = 0x1AE          # dm_attr: 0x80 ATR_COUNTER while a stance is armed
STANCE = 0x1F9           # pl_stance: 2 in the air, 3 lying
TIMER0 = 0x1C
N_SPECIAL = 21
PL_DAMAGE = 3            # routine_1 of a fighter hit
CMD = '421'              # back, down, down-back
N_SJUMP_AIR = 14         # in a super jump
N_FLIGHT = 24            # in his Yoga Flight
RECOVER = 10             # a whiff's recovery, game frames
COL_WORK = 0x8C2659DC    # col_work: 48 bytes a palette (col_no +0x12E), its colours from +16


def watch(s):
    d, r = s.pt[0], s.pt[1]
    s.watch('w', act=d.act, r1=d.r1, r2=d.r2, r3=d.r3, spt=d.field(SP_TYPE),
            attr=d.field(DM_ATTR, 'u16'), t0=d.field(TIMER0, 's16'), x=d.x, y=d.y,
            hp=d.health, disp=d.field(0x12C), sj=d.field(0x1FC), fly=d.field(0x201),
            ract=r.act, rr1=r.r1, rst=r.field(STANCE), rx=r.x, ry=r.y, rhp=r.health)


def rows(r):
    return [d for _, _, d in r.watches.get('w', [])]


def stance(s, motion, button, wait=4):
    s.health(1)
    s.close_in(110)
    s.neutral()
    watch(s)
    s.p1.motion(motion, button)
    s.until(f'{s.pt[0].act}=={N_SPECIAL}', 30, 'the stance')
    s.wait(wait)
    s.shot(f'stance_{button}')


STRIKE_DMG = 18           # the counter strike, light and heavy


def caught(r):
    rs = rows(r)
    struck = [d for d in rs if d['spt'] == 14 and 2 <= d['r2'] <= 5]
    hit = sum(r.drops('w', 'rhp'))
    r.say(f'strike frames {len(struck)}; Ryu damage {hit}; Dhalsim damage '
          f'{sum(r.drops("w", "hp"))}; Ryu acts {sorted({d["ract"] for d in rs})}')
    return r.ge(len(struck), 1, 'frames of the strike') and r.eq(hit, STRIKE_DMG, 'damage to Ryu') and \
        r.eq(sum(r.drops('w', 'hp')), 0, 'damage to Dhalsim') and \
        r.eq(sum(1 for d in rs if d['spt'] == 14 and d['r2'] == 6), 0, 'frames of a whiff\'s recovery')


def not_caught(r):
    rs = rows(r)
    struck = [d for d in rs if d['spt'] == 14 and 2 <= d['r2'] <= 5]
    k = next((i for i in range(1, len(rs)) if rs[i]['hp'] < rs[i - 1]['hp']), None)
    at = (rs[k - 1]['act'], rs[k - 1]['r2'], rs[k - 1]['t0']) if k else None
    s1 = next((i for i, d in enumerate(rs) if d['spt'] == 14 and 2 <= d['r2'] <= 5), None)
    r.say(f'strike frames {len(struck)}; Dhalsim damage {sum(r.drops("w", "hp"))}; hit with Dhalsim '
          f'(act, routine_2, timer) {at}' + (f'; caught at timer {rs[s1 - 1]["t0"]}' if s1 else ''))
    return r.eq(len(struck), 0, 'frames of the strike') and r.ge(sum(r.drops('w', 'hp')), 1, 'damage to Dhalsim')


def hit_in_pose(r, past):
    rs = rows(r)
    k = next((i for i in range(1, len(rs)) if rs[i]['hp'] < rs[i - 1]['hp']), None)
    d = rs[k - 1] if k else None
    return r.true(d is not None and d['act'] == N_SPECIAL and d['r2'] == 1 and past <= d['t0'] < 60,
                  'the frame before the hit', f'in the pose, timer {past} to 59',
                  d and (d['act'], d['r2'], d['t0']))


def knocked_down(r):
    rs = rows(r)
    k = next((i for i, d in enumerate(rs) if d['rst'] == 3), None)
    xs = [d['x'] for d in rs if d['spt'] == 14 and d['act'] == N_SPECIAL]
    r.say(f'Ryu lying from row {k}; Dhalsim x {round(min(xs)) if xs else None}..{round(max(xs)) if xs else None}')
    return r.true(k is not None, 'Ryu', 'knocked down (stance 3)', sorted({d['rst'] for d in rs})) and \
        r.true(not any(d['r2'] >= 3 for d in rs if d['spt'] == 14), 'Dhalsim', 'no teleport', '')


def bounced(r):
    """The heavy counter: hidden, then formed beside him near his peak, free in a super jump before he lands."""
    rs = rows(r)
    gone = [i for i, d in enumerate(rs) if d['disp'] == 0]
    free = next((i for i, d in enumerate(rs) if gone and i > gone[-1] and d['act'] != N_SPECIAL), None)
    land = next((i for i, d in enumerate(rs) if free is not None and i >= free and d['rst'] == 3), None)
    if free is None or land is None:
        return r.true(False, 'teleport, then free before Ryu lands', 'both',
                      f'hidden {len(gone)} frames, free {free}, landing {land}')
    d = rs[free]
    peak = max(x['ry'] for x in rs)
    r.say(f'hidden {len(gone)} frames; free at row {free} (act {d["act"]}), {abs(round(d["x"] - d["rx"]))} units '
          f'from Ryu, Dhalsim {round(d["y"])} up, Ryu {round(d["ry"])} up (his peak {round(peak)}); '
          f'Ryu lands {land - free} frames later; super jump flag {d["sj"]}')
    return r.eq(d['act'], N_SJUMP_AIR, 'Dhalsim when free (act)') and \
        r.ge(land - free, 1, 'frames Dhalsim is free before Ryu lands') and \
        r.le(abs(d['x'] - d['rx']), 60, 'units from Ryu when free') and \
        r.le(abs(d['y'] - d['ry']), 90, 'height apart when free') and \
        r.ge(peak, 380, "Ryu's peak")


@test('dhalsim_counter', 'back, down, down-back + LP, Ryu\'s s.HP: caught, knocked down, Dhalsim stays',
      timeout=900, **TEAMS)
def _(s):
    stance(s, CMD, 'LP')
    s.p2.seq([(5, ['HP'], 3), (5, [], 1)])
    s.wait(20)
    s.shot('strike')
    s.wait(100)
    s.unwatch('w')
    s.check('the medium counter catches s.HP', caught)
    s.check('the light counter knocks Ryu down, no teleport', knocked_down)


@test('dhalsim_counter', 'back, down, down-back + HP, Ryu\'s s.HP: caught, bounced up, Dhalsim '
      'teleports to him and falls free in a super jump before he lands', timeout=900, **TEAMS)
def _(s):
    stance(s, CMD, 'HP')
    s.p2.seq([(5, ['HP'], 3), (5, [], 1)])
    s.wait(24)
    s.shot('bounce')
    s.until(f'{s.pt[0].r2}>=3', 60, 'the vanish')
    s.until(f'{s.pt[0].r2}==5', 80, 'the reappearance')
    s.shot('reappear')
    s.until(f'{s.pt[0].act}~={N_SPECIAL}', 30, 'free')
    s.shot('free')
    s.wait(120)
    s.unwatch('w')
    s.check('the heavy medium counter catches s.HP', caught)
    s.check('the teleport, free before Ryu lands', bounced)



@test('dhalsim_counter', 'back, down, down-back + LK, Ryu\'s c.LK: the low counter catches it',
      timeout=900, **TEAMS)
def _(s):
    stance(s, CMD, 'LK')
    s.p2.seq([(2, ['LK'], 3), (5, [], 1)])
    s.wait(120)
    s.unwatch('w')
    s.check('the low counter catches c.LK', caught)


@test('dhalsim_counter', 'back, down, down-back + LP, Ryu\'s c.LK (a low): not caught, Dhalsim is hit',
      timeout=900, **TEAMS)
def _(s):
    stance(s, CMD, 'LP')
    s.p2.seq([(2, ['LK'], 3), (5, [], 1)])
    s.wait(60)
    s.unwatch('w')
    s.check('the medium counter lets a low through', not_caught)


@test('dhalsim_counter', 'back, down, down-back + LK, Ryu\'s jumping HK: not caught, Dhalsim is hit',
      timeout=900, **TEAMS)
def _(s):
    s.health(1)
    s.neutral()
    s.place(-120, 180)
    s.wait(2)
    watch(s)
    s.p2.seq([(9, [], 3), (5, [], 28), (5, ['HK'], 3), (5, [], 1)], wait=False)   # deep: it reaches him crouching
    s.wait(6)
    s.p1.motion(CMD, 'LK')
    s.wait(80)
    s.unwatch('w')
    s.check('the low counter lets a jump-in through', not_caught)

    def in_window(r):
        rs = rows(r)
        k = next((i for i in range(1, len(rs)) if rs[i]['hp'] < rs[i - 1]['hp']), None)
        if k is None:
            return r.true(False, 'Dhalsim', 'hit', 'never')
        d = rs[k - 1]
        r.say(f'hit with Dhalsim in act {d["act"]}, routine_2 {d["r2"]}, {d["t0"]} frames into the pose')
        return r.true(d['act'] == N_SPECIAL and d['spt'] == 14 and d['r2'] == 1 and 3 <= d['t0'] <= 42,
                      'the frame before the hit', 'in the stance, inside its window',
                      (d['act'], d['spt'], d['r2'], d['t0']))
    s.check('it lands while the stance is up and could catch', in_window)


@test('dhalsim_counter', 'back, down, down-back + LP, Ryu\'s jumping HK: the medium counter catches it',
      timeout=900, **TEAMS)
def _(s):
    s.health(1)
    s.neutral()
    s.place(-120, 180)
    s.wait(2)
    watch(s)
    s.p2.seq([(9, [], 3), (5, [], 22), (5, ['HK'], 3), (5, [], 1)], wait=False)
    s.wait(6)
    s.p1.motion(CMD, 'LP')
    s.wait(80)
    s.unwatch('w')
    s.check('the medium counter catches the jump-in', caught)


@test('dhalsim_counter', 'back, down, down-back + HP, Ryu\'s s.HP 30 frames in: past the heavy window, '
      'Dhalsim is hit', timeout=900, **TEAMS)
def _(s):
    stance(s, CMD, 'HP', wait=30)
    s.p2.seq([(5, ['HP'], 3), (5, [], 1)])
    s.wait(60)
    s.unwatch('w')
    s.check('the heavy counter catches only early', not_caught)
    s.check('he is hit in the pose, past the window', lambda r: hit_in_pose(r, 23))


@test('dhalsim_counter', 'back, down, down-back + LP, nothing comes: the pose a second, 10 frames of recovery, standing',
      timeout=900, **TEAMS)
def _(s):
    s.neutral()
    watch(s)
    s.p1.motion(CMD, 'LP')
    s.until(f'{s.pt[0].act}=={N_SPECIAL}', 30, 'the stance')
    s.wait(90)
    s.unwatch('w')

    def second(r):
        rs = rows(r)
        st = [d for d in rs if d['spt'] == 14 and d['act'] == N_SPECIAL]
        pose = max((d['t0'] for d in st if d['r2'] == 1), default=None)
        rec = max((d['t0'] for d in st if d['r2'] == 6), default=None)
        r.say(f'the pose to timer {pose}, the recovery from {rec}; then act {rs[-1]["act"]}, '
              f'dm_attr {rs[-1]["attr"]:#x}')
        return r.between(pose or 0, 57, 59, 'the pose\'s last frame') and \
            r.between(rec or 0, RECOVER - 1, RECOVER, 'the recovery\'s frames') and \
            r.eq(rs[-1]['act'], 0, 'standing after') and r.eq(rs[-1]['attr'] & 0x80, 0, 'ATR_COUNTER after')
    s.check('the pose lasts a second, then the recovery', second)


@test('dhalsim_counter', 'back, down, down-back + LP, Ryu\'s s.HP landing about 50 frames in: past the light '
      'window, Dhalsim is hit in the pose', timeout=900, **TEAMS)
def _(s):
    stance(s, CMD, 'LP', wait=30)
    s.p2.seq([(5, ['HP'], 3), (5, [], 1)])
    s.wait(60)
    s.unwatch('w')
    s.check('the light counter catches only in its window', not_caught)
    s.check('he is hit in the pose, past the window', lambda r: hit_in_pose(r, 43))


@test('dhalsim_counter', 'back, down, down-back + HK, nothing comes, Ryu\'s s.HP into the recovery: Dhalsim is hit',
      timeout=900, **TEAMS)
def _(s):
    s.health(1)
    s.close_in(110)
    s.neutral()
    watch(s)
    s.p1.motion(CMD, 'HK')
    s.until(f'{s.pt[0].field(TIMER0, "s16")}>=54', 90, 'the end of the pose')
    s.p2.seq([(5, ['HP'], 3), (5, [], 1)])
    s.wait(40)
    s.neutral(300)
    s.unwatch('w')

    def hit(r):
        rs = rows(r)
        k = next((i for i in range(1, len(rs)) if rs[i]['hp'] < rs[i - 1]['hp']), None)
        r.say(f'Dhalsim damage {sum(r.drops("w", "hp"))}' + (f'; the frame before: routine_2 {rs[k - 1]["r2"]}'
                                                             if k else ''))
        return r.ge(sum(r.drops('w', 'hp')), 1, 'damage to Dhalsim') and \
            r.true(k is not None and rs[k - 1]['r2'] == 6, 'hit', 'in the recovery', k and rs[k - 1]['r2'])
    s.check('the recovery can be hit', hit)


@test('dhalsim_counter', 'his own moves still come out: half circle back + LP (Yoga Flame), '
      'back, down, down-back + LP+HP, the counters\' motion (Yoga Teleport)', timeout=900, **TEAMS)
def _(s):
    s.neutral()
    watch(s)
    s.p1.motion('63214', 'LP')
    s.wait(40)
    s.snap('flame', spt=s.pt[0].field(SP_TYPE), act=s.pt[0].act)
    s.neutral()
    s.p1.motion(CMD, 'LP', 'HP')
    s.wait(20)
    s.snap('tele', spt=s.pt[0].field(SP_TYPE), act=s.pt[0].act)
    s.neutral()
    s.unwatch('w')

    def own(r):
        rs = rows(r)
        types = sorted({d['spt'] for d in rs if d['act'] == N_SPECIAL})
        hidden = any(d['disp'] == 0 for d in rs)
        r.say(f'move types seen {types}; flame {r["flame.spt"]} act {r["flame.act"]}; '
              f'teleport {r["tele.spt"]} act {r["tele.act"]}; hidden {hidden}')
        return r.true(14 not in types, 'move types', 'never 14 (the counters)', types) and \
            r.eq(r['flame.act'], N_SPECIAL, 'Yoga Flame') and r.true(hidden, 'Yoga Teleport', 'vanishes', hidden)
    s.check('Yoga Flame and Yoga Teleport', own)


@test('dhalsim_counter', 'back, down, down-back + HK, Ryu\'s c.LK: caught, bounced up, the teleport',
      timeout=900, **TEAMS)
def _(s):
    stance(s, CMD, 'HK')
    s.p2.seq([(2, ['LK'], 3), (5, [], 1)])
    s.wait(130)
    s.unwatch('w')
    s.check('the heavy low counter catches c.LK', caught)
    s.check('the teleport, free before Ryu lands', bounced)



def air_stance(s, button):
    s.health(1)
    s.neutral()
    s.place(0, 90)
    s.wait(2)
    watch(s)
    s.p1.jump(8)
    s.wait(3)
    s.p1.motion(CMD, button)
    s.until(f'{s.pt[0].act}=={N_SPECIAL}', 30, 'the air stance')
    s.wait(3)
    s.shot(f'air_stance_{button}')


@test('dhalsim_counter', 'in the air, back, down, down-back + LP, Ryu\'s Shoryuken: he drifts, catches it, falls free',
      timeout=900, **TEAMS)
def _(s):
    air_stance(s, 'LP')
    s.p2.motion('623', 'LP')
    s.wait(100)
    s.unwatch('w')
    s.check('the air counter in the air catches the Shoryuken', caught)

    def drift(r):
        rs = rows(r)
        st = [d['y'] for d in rs if d['act'] == N_SPECIAL and d['r2'] == 1]
        r.say(f'stance frames {len(st)}, heights {round(min(st, default=0))}..{round(max(st, default=0))}; '
              f'last act {rs[-1]["act"]}')
        return r.ge(len(st), 1, 'stance frames') and r.ge(min(st), 40, 'height in the stance') and \
            r.between(max(st) - min(st), 2, 60, 'height change while drifting')
    s.check('he drifts slowly in the pose', drift)


@test('dhalsim_counter', 'in the air, back, down, down-back + HP, Ryu\'s Shoryuken: bounced, the teleport to his peak, '
      'a super jump',
      timeout=900, **TEAMS)
def _(s):
    air_stance(s, 'HP')
    s.p2.motion('623', 'LP')
    s.wait(140)
    s.unwatch('w')
    s.check('the heavy air counter in the air catches the Shoryuken', caught)
    s.check('the teleport, free before Ryu lands', bounced)



@test('dhalsim_counter', 'in Yoga Flight, back, down, down-back + HP, Ryu\'s Shoryuken: the teleport, then his flight '
      'again, no super jump flag', timeout=900, **TEAMS)
def _(s):
    s.health(1)
    s.neutral()
    s.place(0, 90)
    s.wait(2)
    watch(s)
    s.p1.motion('214', 'LK', 'HK')          # Yoga Flight
    s.wait(30)
    s.p1.motion(CMD, 'HP')
    s.until(f'{s.pt[0].act}=={N_SPECIAL} and {s.pt[0].field(0x201)}!=0', 30, 'the air stance, flying')
    s.wait(3)
    s.p2.motion('623', 'LP')
    s.wait(140)
    s.unwatch('w')
    s.check('the heavy counter in flight catches the Shoryuken', caught)

    def flies_on(r):
        rs = rows(r)
        gone = [i for i, d in enumerate(rs) if d['disp'] == 0]
        after = [d for i, d in enumerate(rs) if gone and i > gone[-1] and d['act'] != N_SPECIAL]
        d = after[0] if after else None
        r.say(f'hidden {len(gone)} frames; after the counter: act {d and d["act"]}, flying flag {d and d["fly"]}, '
              f'super jump flag {d and d["sj"]}; the most it reads after {max((x["sj"] for x in after), default=None)}')
        return r.ge(len(gone), 1, 'frames hidden (the teleport)') and r.true(d is not None, 'free after it', 'yes', '') and \
            r.eq(d['act'], N_FLIGHT, 'Dhalsim when free (act): his flight') and r.ne(d['fly'], 0, 'his flying flag') and \
            r.eq(max(x['sj'] for x in after), 0, 'super jump flag after the teleport')
    s.check('after the teleport he flies on, not as from a super jump', flies_on)


@test('dhalsim_counter', 'jump forward, back, down, down-back + LP alone: the drift, then the recovery falling',
      timeout=900, **TEAMS)
def _(s):
    s.close_in(300)
    s.neutral()
    watch(s)
    s.p1.seq([(9, [], 3), (5, [], 6)])
    s.p1.motion(CMD, 'LP')
    s.wait(120)
    s.neutral(300)
    s.unwatch('w')

    def drift(r):
        rs = rows(r)
        st = [d for d in rs if d['spt'] == 14 and d['act'] == N_SPECIAL and d['r2'] == 1]
        rec = [d for d in rs if d['spt'] == 14 and d['act'] == N_SPECIAL and d['r2'] == 6]
        dx = abs(st[-1]['x'] - st[0]['x']) if st else 0
        r.say(f'the pose: x moved {round(dx)}, y {round(st[0]["y"]) if st else None}..{round(st[-1]["y"]) if st else None}; '
              f'the recovery from timer {max((d["t0"] for d in rec), default=None)}, y '
              f'{round(rec[0]["y"]) if rec else None} to {round(rec[-1]["y"]) if rec else None}; then act {rs[-1]["act"]}')
        return r.between(dx, 5, 60, 'units forward in the pose') and \
            r.between(max((d['t0'] for d in rec), default=0), RECOVER - 1, RECOVER, 'the recovery\'s frames') and \
            r.true(bool(rec) and rec[-1]['y'] < rec[0]['y'], 'in the recovery', 'falling', '') and \
            r.eq(rs[-1]['act'], 0, 'standing at the end')
    s.check('the drift, then the recovery falling', drift)


@test('dhalsim_counter', 'the flash only while a stance can catch: LP, LK, HP, and LP in the air', timeout=900, **TEAMS)
def _(s):
    d = s.pt[0]
    pal = f'(0x{COL_WORK:X} + {d.field(0x12E, "u16")} * 48 + 16)'
    s.close_in(250)
    for b, jump in (('LP', False), ('LK', False), ('HP', False), ('LP', True)):
        s.neutral()
        s.watch(f'f{b}{int(jump)}', act=d.act, r2=d.r2, spt=d.field(SP_TYPE), t0=d.field(TIMER0, 's16'),
                attr=d.field(DM_ATTR, 'u16'), c3=f'u16({pal} + 6)', c9=f'u16({pal} + 18)')
        if jump:
            s.p1.seq([(8, [], 3), (5, [], 4)])
        s.p1.motion(CMD, b)
        s.wait(100)
        s.neutral(300)
        s.unwatch(f'f{b}{int(jump)}')

    def flash(r):
        ok = True
        for b, jump in (('LP', False), ('LK', False), ('HP', False), ('LP', True)):
            rs = [x for _, _, x in r.watches.get(f'f{b}{int(jump)}', [])]
            base = (rs[0]['c3'], rs[0]['c9'])
            st = [x for x in rs if x['spt'] == 14 and x['act'] == N_SPECIAL]
            lit = [x['t0'] for x in st if (x['c3'], x['c9']) != base]
            armed = [x['t0'] for x in st if x['attr'] & 0x80]
            bad = [x['t0'] for x in st if (x['c3'], x['c9']) != base and not x['attr'] & 0x80]
            last = 22 if b == 'HP' else 42
            r.say(f'{b}{" in the air" if jump else ""}: catches {min(armed, default=None)}..{max(armed, default=None)}, '
                  f'lit {min(lit, default=None)}..{max(lit, default=None)}')
            ok = ok and r.true(not bad, 'lit while it can\'t catch', 'never', bad) and \
                r.between(max(armed, default=0), last - 1, last, f'{b}\'s last catching frame')
        return ok
    s.check('lit exactly while it can catch', flash)


@test('dhalsim_counter', 'the flash in pictures: back, down, down-back + HP alone, in the window and after it; '
      'the air counter jumping', timeout=900, **TEAMS)
def _(s):
    s.neutral()
    watch(s)
    s.p1.motion(CMD, 'HP')
    s.until(f'{s.pt[0].act}=={N_SPECIAL}', 30, 'the stance')
    for n in range(24):
        s.shot(f'heavy_{n:02d}')
        s.wait(1)
    s.neutral()
    s.p1.jump(9)
    s.wait(6)
    s.p1.motion(CMD, 'LK')
    s.until(f'{s.pt[0].act}=={N_SPECIAL}', 30, 'the air counter, jumping')
    s.shot('air_jumping')
    s.neutral()
    s.unwatch('w')
    s.check('both stances came out', lambda r: r.ge(
        sum(1 for a, b in zip(rows(r), rows(r)[1:]) if a['act'] != N_SPECIAL and b['act'] == N_SPECIAL), 2, 'stances started'))

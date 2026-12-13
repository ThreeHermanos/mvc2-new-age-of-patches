"""New Age of Patches: the [base] features (patches/features.txt).

Every fix runs twice (original=True): on its build, and on the original game (no
features; only quick_start, to boot into the fight) as "original: <title>". The
checks on the original game show the bug is there, so the test can tell the two
apart; a check that passes on both proves nothing. Each test also takes
screenshots (s.shot) where the difference can be seen on screen: the report puts
the original game's and the fix's side by side (build/autotest/shots/pairs). Side 2 is a person who presses
nothing unless the test says so.
"""
from dsl import test, manual, nz, GS_PTR, TRAINING

_ctl = {}           # values measured on the original game, for the fixed build's checks


def acts_hex(r, key='act'):
    return [hex(a) for a in r.values('w', key)]


# --- quick_training, quick_start (the test set-up itself) -----------------------
@test('quick_training', 'Training starts with the gauge on infinite and 2P on HUMAN', features=[])
def _(s):
    s.snap('t', gauge=f'u8({TRAINING + 13:#x})', gs_gauge=f'u8(u32({GS_PTR:#x})+0xAA)',
           human=f'u8({TRAINING + 4:#x})', mode=f'u8(u32({GS_PTR:#x})+0x4C)')
    s.check('infinite gauge (menu)', lambda r: r.eq(r['t.gauge'], 1, 'training +13'))
    s.check('infinite gauge (game)', lambda r: r.eq(r['t.gs_gauge'], 1, 'game struct +0xAA'))
    s.check('2P control HUMAN', lambda r: r.eq(r['t.human'], 2, 'training +4'))
    s.check('mode is Training', lambda r: r.eq(r['t.mode'], 2, 'game mode'))


@test('quick_start', 'boots into the fight with the six characters chosen', features=[],
      p1='ryu+ken+akuma', p2='guile+storm+cable')
def _(s):
    s.snap('t', **{f'c{k}': s.c[k].type for k in range(6)})
    want = {0: 0, 2: 39, 4: 30, 1: 2, 3: 42, 5: 23}     # slots: P1 1st, P2 1st, P1 2nd ...
    for k, cid in want.items():
        s.check(f'slot {k}', lambda r, k=k, cid=cid: r.eq(r[f't.c{k}'], cid, f'character id in slot {k}'))


# --- incoming_super_jump --------------------------------------------------------
# The routine that brings in a character after a KO or snapback used action 0x03
# (normal jump: one block in the air); the fix uses 0x0E (super jump), +0x1FC = 2.
@test('incoming_super_jump', 'a snapped-in partner drops in with a super jump', isolate=True,
      original=True)
def _(s):
    s.close_in(80)
    s.watch('w', act=s.c[3].act, sj=s.c[3].sjump, be=s.c[3].be, y=s.c[3].y)
    s.p1.motion('236', 'A1')                  # snapback (Ryu): side 2's Ken is forced in
    s.until(f'{s.c[3].be}==1 and {s.c[3].y}>50', 150, 'Ken drops in')
    s.until(f'{s.c[3].vy}<=0', 120, 'the top of his jump')
    s.shot('top')                              # how high he came in
    s.wait(150)
    s.unwatch('w')

    def came_in(r):
        return r.true(1 in r.values('w', 'be') and max(r.values('w', 'y')) > 50, 'Ken (side 2)',
                      'forced in by the snapback, from the air', acts_hex(r))

    def entry(r):
        air = [a for a in r.values('w', 'act') if a in (3, 0x0E)]
        want = 3 if s.original else 0x0E
        return r.true(bool(air) and set(air) == {want}, 'the jump he comes in with',
                      'normal jump (0x03), the bug' if s.original else 'super jump (0x0E) only',
                      [hex(a) for a in air[:6]])
    s.check('snapped in', came_in)
    s.check('entry jump', entry)


# --- infinite_rework ------------------------------------------------------------
# The anti-infinite (dizzy) counter +0x1E1 is reset between combos to 80 on the
# original and 40 with the fix, so half as many hits before the spin-out.
@test('infinite_rework', 'between combos the dizzy counter resets to 40, not 80', original=True)
def _(s):
    s.close_in(80)
    s.watch('w', stun=s.pt[1].stun, hp=s.pt[1].health)
    s.p1.press('LP', frames=2)
    s.wait(150)                                # the combo is over: the counter is reset
    s.unwatch('w')
    want = 80 if s.original else 40
    s.check('the jab took some', lambda r: r.true(bool(r.drops('w', 'stun')), 'dizzy counter',
                                                  'lowered by the hit', r.values('w', 'stun')))
    s.check('reset value', lambda r: r.eq(r.values('w', 'stun')[-1], want, 'counter after the combo'))


# --- proximity_guard_backdash ---------------------------------------------------
# In proximity guard (holding back near an attack, nothing blocked yet: +0x1DD = 0)
# every dash input was thrown away, and two punches came out as a punch; the fix
# lets double-tap back and two punches back-dash (action 0x0B). Ryu's heavy punch
# from 220 apart whiffs, so side 2 stays in proximity guard (once it is blocked,
# +0x1DD = 20, two punches push-block as before: not this fix).
def guard_then(s, how):
    s.close_in(220)
    s.p2.hold(4)
    s.watch('w', act=s.pt[1].act, x=s.pt[1].x, gt=s.pt[1].field(0x1DD, 's8'))
    s.p1.seq([(5, ['HP'], 2)], wait=False)    # a whiffed heavy punch: side 2 guards (proximity)
    s.until(f'{s.pt[1].act}==0x12', 40, 'side 2 in proximity guard')
    s.mark('guard')
    if how == 'tap':
        s.p2.release()                         # a seq's 5 doesn't release a held direction
        s.p2.seq([(5, [], 2), (4, [], 3), (5, [], 2), (4, [], 3)])
        s.p2.hold(4)
    else:
        s.p2.seq([(4, ['LP', 'HP'], 3)])
    s.wait(8)
    s.shot('after')                            # dashing away, or still guarding / punching
    s.wait(22)
    s.p2.release()
    s.unwatch('w')


def check_dash(s):
    def after_guard(r):
        g = r.marks.get('guard')
        return [d for v, _, d in r.watches.get('w', []) if g and v >= g[0]]

    def proximity(r):
        rows = after_guard(r)
        upto = []
        for d in rows:
            if d['act'] == 0x0B:
                break
            upto.append(d['gt'])
        return r.true(bool(rows) and all(g == 0 for g in upto), 'guard timer +0x1DD until the dash',
                      'always 0 (proximity guard: nothing blocked)', upto[:8])

    def dashed(r):
        acts = [hex(d['act']) for d in after_guard(r)][:12]
        if s.original:
            return r.true('0xb' not in acts, "side 2's action out of guard", 'no back dash (0x0B)', acts)
        return r.true('0xb' in acts, "side 2's action out of guard", 'a back dash (0x0B)', acts)
    s.check('proximity guard', proximity)
    s.check('back dash', dashed)


@test('proximity_guard_backdash', 'double-tap back dashes out of proximity guard', original=True)
def _(s):
    guard_then(s, 'tap')
    check_dash(s)


@test('proximity_guard_backdash', 'two punches dash out of proximity guard', original=True)
def _(s):
    guard_then(s, 'pp')
    check_dash(s)


# --- unfly_refill ---------------------------------------------------------------
# +0x1D6 is the air allotment (0x11 after a normal jump: one string; 0xFF: as
# after an air recovery, the "unfly" allowance). The original game's flight start
# (action 0x18, pl_act.c act_fly) never touches it: only an air recovery gives
# 0xFF, so whether an unfly had the full air set depended on what came before.
# The fix sets 0xFF at a flight start unless the character hasn't landed since a
# normal jump (+0x1D8: 0 at a normal jump's start, 7 on landing). Storm's own
# flight: qcb + both kicks, again to land.
def flight(s, from_jump, land_first=False):
    s.watch('w', act=s.pt[0].act, allot=s.pt[0].jump_atk_cnt, y=s.pt[0].y, mark=s.pt[0].field(0x1D8))
    if land_first:                             # one jump and landing first: +0x1D8 = 7
        s.p1.jump(8)
        s.until(f'{s.pt[0].act}==0', 120, 'landed')
        s.wait(20)
    if from_jump:
        s.p1.jump(8)
        s.wait(8)
    s.p1.motion('214', 'LK', 'HK')
    s.until(f'{s.pt[0].act}==0x18', 60, 'flying')
    s.p1.hold(8)                               # up: height for two air attacks after the unfly
    s.wait(60)
    s.p1.release()
    s.shot('flying')
    s.p1.motion('214', 'LK', 'HK')             # unfly
    s.until(f'{s.pt[0].act}~=0x18', 60, 'flight over')
    # +0x1D6 is a bit per air attack still allowed (0xFF all; a j.LP clears bit 0:
    # 0xFE). Not acted out yet: alone, Storm lands about 23 frames after an unfly
    # from the top of the screen, time for one air attack, and an air chain only
    # continues on contact, so showing the full set needs her to unfly onto the
    # opponent and chain on hit.
    s.until(f'{s.pt[0].y}<=0.01', 200, 'landed')
    s.wait(10)
    s.unwatch('w')


def refilled(r):
    return 0xFF in r.values('w', 'allot')


def after_flight(r):
    """+0x1D6 on the first frame after the flight (action 0x18) ended."""
    flying, allot = False, None
    for _, _, d in r.watches.get('w', []):
        allot = d.get('allot', allot)
        if d.get('act') == 0x18:
            flying = True
        elif flying:
            return allot
    return None


def flight_checks(s, want_refill):
    s.check('flew', lambda r: r.true(0x18 in r.values('w', 'act'), 'action', 'flight (0x18)', acts_hex(r)))
    if want_refill:
        s.check('refill', lambda r: r.true(refilled(r), '+0x1D6 through the flight', '0xFF (a full air set)',
                                           sorted(set(r.values('w', 'allot')))))
    else:
        what = 'never 0xFF (the original: a flight start gives no refill)' if s.original else 'never 0xFF'
        s.check('no refill', lambda r: r.true(not refilled(r), '+0x1D6 through the flight', what,
                                              sorted(set(r.values('w', 'allot')))))


@test('unfly_refill', 'Storm: a flight from the ground gives the full air set', p1='storm+ken+akuma',
      original=True)
def _(s):
    flight(s, False, land_first=True)
    flight_checks(s, not s.original)


@test('unfly_refill', 'Storm: the round\'s first flight, from the ground, gives the full air set',
      p1='storm+ken+akuma', original=True)
def _(s):
    flight(s, False)                           # nobody has landed yet this round: +0x1D8 = 0
    flight_checks(s, not s.original)


@test('unfly_refill', 'Storm: a flight started in a normal jump gives no refill (as before)',
      p1='storm+ken+akuma', original=True)
def _(s):
    flight(s, True)
    flight_checks(s, False)


@test('unfly_refill', 'Ryu (Flight): a flight started in a normal jump gives no refill',
      features=['unfly_refill', 'flight.ryu'], original=True)
def _(s):
    flight(s, True)
    s.check('flew', lambda r: r.true(0x18 in r.values('w', 'act'), 'action', 'flight (0x18)', acts_hex(r)))
    if s.original:
        # without the fix the unfly leaves Mayhem's in-flight 0xFF: a full air set after a
        # flight begun in a normal jump (the exploit)
        s.check('refill (the exploit)', lambda r: r.eq(after_flight(r), 0xFF, '+0x1D6 once the flight has ended'))
    else:
        # Mayhem's Flight gives unlimited air normals while flying (its start sets
        # +0x1D6 = 0xFF, and flight restarts after each attack), so what counts is
        # +0x1D6 once the flight has ended: a flight begun in a normal jump should
        # leave the jump's allotment, not a full set.
        # (the jump's own: 0x11 when nothing was used before the flight)
        s.check('no refill', lambda r: r.true(after_flight(r) not in (None, 0xFF),
                                              '+0x1D6 once the flight has ended', 'not 0xFF',
                                              after_flight(r)))


# Sentinel, acted out: super jump, j.LK, fly (qcb + both kicks), unfly (the
# same), then j.LK at once. A super jump's air normals don't use +0x1D6; after
# the unfly Sentinel is in a normal jump, where they do.
@test('unfly_refill', 'Sentinel: super jump, j.LK, fly, unfly, j.LK at once', p1='sentinel+ken+akuma',
      original=True, timeout=2400)
def _(s):
    s.watch('w', act=s.pt[0].act, allot=s.pt[0].jump_atk_cnt, y=s.pt[0].y, mark=s.pt[0].field(0x1D8),
            r1=s.pt[0].field(0x005))
    s.p1.super_jump(8)
    s.until(f'{s.pt[0].y}>60', 60, 'in the air')
    s.p1.press('LK', frames=2)
    s.until(f'{s.pt[0].act}==0x14', 20, 'the first j.LK')
    s.until(f'{s.pt[0].act}~=0x14', 60, 'the first j.LK over')
    s.p1.motion('214', 'LK', 'HK')            # fly
    s.until(f'{s.pt[0].act}==0x18', 60, 'flying')
    s.wait(30)
    s.shot('flying')
    s.p1.motion('214', 'LK', 'HK')            # unfly
    s.until(f'{s.pt[0].act}~=0x18', 60, 'flight over')
    s.mark('unfly')
    for _ in range(4):                         # j.LK at once (pressed 4 times, 12 frames)
        s.p1.press('LK', frames=2)
        s.wait(1)
    s.wait(4)
    s.shot('after')
    s.until(f'{s.pt[0].y}<=0.01', 300, 'landed')
    s.wait(10)
    s.unwatch('w')

    def after_unfly(r):
        """(actions in the air between the unfly and landing, +0x1D6 at the unfly)"""
        at = r.marks.get('unfly', (None,))[0]
        rows = [d for v, _, d in r.watches.get('w', []) if at is not None and v >= at]
        air = []
        for d in rows:
            if d['y'] <= 0.01:
                break
            air.append(d['act'])
        return air, (rows[0]['allot'] if rows else None)

    def jlk(r):
        return 0x14 in after_unfly(r)[0]
    s.check('set-up: j.LK, flight, unfly', lambda r: r.true(
        0x14 in r.values('w', 'act') and 0x18 in r.values('w', 'act') and r.marks.get('unfly'),
        'actions', 'an air normal (0x14), flight (0x18), then out of it', acts_hex(r)))
    if s.original:
        s.check('no j.LK after the unfly', lambda r: r.true(
            not jlk(r), 'after the unfly, until landing', 'no air normal: +0x1D6 is 0',
            {'actions': sorted(set(after_unfly(r)[0])), '+0x1D6': after_unfly(r)[1]}))
    else:
        s.check('j.LK after the unfly', lambda r: r.true(
            jlk(r), 'after the unfly, until landing', 'an air normal (0x14), +0x1D6 0xFF',
            {'actions': sorted(set(after_unfly(r)[0])), '+0x1D6': after_unfly(r)[1]}))


# --- no_preround_movement -------------------------------------------------------
@test('no_preround_movement', 'holding forward during the round intro moves nobody', preround=True,
      original=True)
def _(s):
    s.shot('fight')                            # where side 1 stands as the round starts
    s.snap('t', moved='PRE_MOVE', held='PRE_HELD')
    # the set-up itself: side 1 held forward through the intro (phases 1-3)
    s.check('intro seen, forward held', lambda r: r.ge(r['t.held'], 30, 'intro frames with forward held'))
    if s.original:
        s.check('walked (the bug)', lambda r: r.ge(r['t.moved'], 5, 'distance walked before the round'))
    else:
        s.check('still', lambda r: r.le(r['t.moved'], 0.5, 'distance walked before the round'))


# --- ground_normal_weights ------------------------------------------------------
# Each hit lowers the dizzy counter by its weight (+0-2 at random); the fix makes
# Wolverine's, Rogue's, Spiral's and Silver Samurai's ground normals weigh 1.
@test('ground_normal_weights', "Wolverine's standing LP weighs 1 (+0-2) toward the dizzy",
      p1='wolverine+ken+akuma', original=True)
def _(s):
    s.close_in(80)
    s.watch('w', stun=s.pt[1].stun, hp=s.pt[1].health)
    s.p1.press('LP', frames=2)
    s.wait(40)
    s.unwatch('w')
    lo, hi = (4, 6) if s.original else (1, 3)
    s.check('hit', lambda r: r.true(bool(r.drops('w', 'hp')), 'damage', 'the jab hits', None))
    s.check('weight', lambda r: r.between((r.drops('w', 'stun') or [None])[0], lo, hi,
                                          'dizzy taken by one standing LP'))


# --- tron_ring_assist -----------------------------------------------------------
# The gamma assist fires her crouching MP rings (3 hits) with its own hit record,
# 15 damage a ring; the fix makes it 10.
@test('tron_ring_assist', "Tron's ring assist does 10 a ring (15 before)", p1='ryu+tron:g+ken',
      original=True)
def _(s):
    s.close_in(120)
    s.watch('w', hp=s.pt[1].health, tron=s.c[2].be)
    s.p1.press('A1', frames=3)
    s.wait(150)
    s.shot('after')                            # side 2's health bar after the three rings
    s.unwatch('w')
    want = 15 if s.original else 10

    def rings(r):
        d = r.drops('w', 'hp')
        return r.true(len(d) >= 2 and d[0] == want, 'damage per ring', f'{want} (the first, unscaled)', d)
    s.check('Tron came in', lambda r: r.true(1 in r.values('w', 'tron'), 'Tron', 'called', None))
    s.check('ring damage', rings)


# --- medium_stun ----------------------------------------------------------------
# Strider's standing MK used a light reaction (11 frames of hitstun); the fix gives
# it a medium one (18).
@test('medium_stun', "Strider's standing MK stuns like a medium", p1='strider+ken+akuma',
      original=True)
def _(s):
    s.close_in(80)
    s.watch('w', act=s.pt[1].act, stop=s.pt[1].hitstop, hp=s.pt[1].health)
    s.p1.press('LK', frames=2)
    s.wait(6)
    s.p1.press('LK', frames=2)                 # chains to the standing MK
    s.wait(60)
    s.unwatch('w')

    def hitstun(r):
        rows = r.watches.get('w', [])
        hits = [i for i in range(1, len(rows)) if rows[i][2]['hp'] < rows[i - 1][2]['hp']]
        if len(hits) < 2:
            return r.true(False, 'hits', 'LK and MK both hit', len(hits))
        i = hits[-1]
        end_stop = next((rows[j][0] for j in range(i, len(rows)) if rows[j][2]['stop'] == 0), None)
        free = next((rows[j][0] for j in range(i, len(rows)) if rows[j][2]['act'] <= 1), None)
        n = None if end_stop is None or free is None else free - end_stop
        if s.original:
            _ctl['strider'] = n
            return r.between(n, 5, 12, "MK's hitstun (screen frames; 11 game frames)")
        return r.ge(n, (_ctl.get('strider') or 99) + 4, "MK's hitstun (screen frames), original + 4")
    s.check('hitstun', hitstun)


# The consequence (the patch note: "combos from them connect more reliably"): the
# chain after the MK. Strider chains the s.MK into s.HK while the victim holds
# down-back from the MK's hit on. Pressed late, the HK comes out after a light
# reaction is over and is blocked; the medium reaction lasts long enough that the same
# HK still combos. Each test presses it a few frames later than the last.
STRIDER_DELAYS = (0, 3, 6, 9, 12)
_strider = {}


def strider_chain(k):
    def fn(s):
        s.close_in(80)
        s.watch('w', act=s.pt[0].act, oact=s.pt[1].act, ohp=s.pt[1].health, or1=s.pt[1].field(0x005))
        s.p1.press('LK', frames=2)
        s.wait(6)
        s.p1.press('LK', frames=2)             # chains to the standing MK
        s.until(f'{s.pt[1].health}<=137', 40, 'the MK hits (Ryu at 135)')
        s.p2.hold(1)                           # Ryu blocks low the moment he can
        if k:
            s.wait(k)
        s.p1.press('HK', frames=2)             # the chain's next hit
        s.wait(6)
        s.shot('chain')                        # Ryu hit by the HK, or blocking it
        s.wait(50)
        s.p2.release()
        s.unwatch('w')

        def one(r):
            rows = [d for _, _, d in r.watches.get('w', [])]
            hp = [d['ohp'] for d in rows]
            drops = [a - b for a, b in zip(hp, hp[1:]) if b < a]
            guarded = any(d['oact'] in (0x12, 0x13) for d in rows)
            got = (len(drops) >= 3, guarded)
            _strider[(s.original, k)] = got
            r.say(f'HK {k} frames after the MK hits: combos {got[0]}, Ryu guarded {guarded}; damage {drops}')
            if len(drops) < 2:
                return r.true(False, 'hits on Ryu', 'LK and MK both hit', drops)
            if not got[0] and not guarded:
                return r.true(False, "Strider's HK", 'hits or is blocked', got)
            if k != STRIDER_DELAYS[-1]:
                return r.true(True, 'the HK', 'hits or is blocked', got)
            mine = {d: v for (o, d), v in sorted(_strider.items()) if o == s.original}
            r.say('combos at delays ' + str([d for d, v in mine.items() if v[0]]))
            ctl = {d: v for (o, d), v in _strider.items() if o}
            if s.original:
                return r.true(any(v[1] for v in mine.values()), 'delays where Ryu blocks the HK',
                              'some: the light reaction ends too soon', mine)
            # the fix: every delay that combos on the original still combos, and at least one more
            more = [d for d, v in mine.items() if v[0] and not ctl.get(d, (True,))[0]]
            lost = [d for d, v in mine.items() if not v[0] and ctl.get(d, (False,))[0]]
            return r.true(more and not lost, 'delays that combo only with the fix (and lost)',
                          'some (none lost)', (more, lost))
        s.check('chain', one)
    return fn


for _k in STRIDER_DELAYS:
    test('medium_stun', f"Strider's s.MK into s.HK pressed {_k} frames after the MK hits: a combo, not blocked",
         p1='strider+ken+akuma', original=True)(strider_chain(_k))


# --- cammy_kba ------------------------------------------------------------------
# The air Killer Bee Assault counts its dive hits (+0x2B0, hits left) and does the
# finishing grab after 5; the fix finishes after 3.
@test('cammy_kba', 'the air Killer Bee Assault finishes after 3 dive hits, not 5',
      p1='cammy+ken+akuma', timeout=900, original=True)
def _(s):
    s.meter(0, bars=3)
    s.close_in(150)
    s.watch('w', left=s.pt[0].field(0x2B0), act=s.pt[0].act, hp=s.pt[1].health)
    s.p1.jump(8)
    s.wait(12)
    s.p1.motion('214', 'LP', 'HP')
    s.until(f'{s.pt[0].act}==0x1D', 60, 'the hyper starts')
    s.until(f'{s.pt[0].act}~=0x1D', 300, 'the hyper is over')
    s.shot('end')                              # the combo counter: dive hits + the finish
    s.wait(60)
    s.unwatch('w')
    start = 5 if s.original else 3
    s.check('the hyper hits', lambda r: r.true(0x1D in r.values('w', 'act') and bool(r.drops('w', 'hp')),
                                               'Killer Bee Assault', 'comes out and hits',
                                               (acts_hex(r)[:8], r.drops('w', 'hp'))))
    s.check('hits counted', lambda r: r.true(max(r.values('w', 'left') or [0]) == start,
                                             'hits-left counter +0x2B0 at its start', start,
                                             sorted(set(r.values('w', 'left')))))


# --- colossus_superdive_recovery ------------------------------------------------
# s_pl32.c: Super Dive (qcf + both punches, a hyper) rises off screen, then dives at
# a fixed angle (8 dots across for 12 down); dive_end plays the recovery (anim 2)
# to its end. The fix shortens that animation 52 -> 44 ticks. The bug it fixes: a
# character knocked down by the dive stood up and could act before Colossus, and
# punish him (the patch notes: he "recovers in time to block, if only just").
DIVE_GAP = 500          # the dive's path comes down on a standing opponent this far away


def dive_on_side2(s):
    s.place(-DIVE_GAP / 2, DIVE_GAP / 2)
    s.wait(10)
    s.meter(0, bars=3)
    s.watch('w', act=s.pt[0].act, y=s.pt[0].y, oact=s.pt[1].act, ohp=s.pt[1].health)
    s.p1.motion('236', 'LP', 'HP')
    s.until(f'{s.pt[1].act}==0x11', 300, 'side 2 knocked down')
    s.until(f'{s.pt[1].act}~=0x11', 300, 'side 2 up')
    s.shot('ryu_up')                           # Colossus still landing, or ready
    s.wait(120)
    s.unwatch('w')


def dive_frames(r):
    """(Colossus free, side 2 free) in screen frames after the dive lands, or None."""
    rows = [(v, d) for v, _, d in r.watches.get('w', [])]
    up = next((i for i, (v, d) in enumerate(rows) if d['y'] > 100), None)
    if up is None:
        return None
    land = next((v for v, d in rows[up:] if d['y'] <= 0.01), None)
    if land is None:
        return None
    me = next((v for v, d in rows if v > land and d['act'] <= 1), None)
    getup = [i for i, (v, d) in enumerate(rows) if d['oact'] == 17]      # side 2 getting up
    opp = next((v for v, d in rows[getup[-1]:] if d['oact'] <= 1), None) if getup else None
    return (None if me is None else me - land, None if opp is None else opp - land)


def dive_hit(r):
    acts = r.values('w', 'act')
    return (r.true(0x1D in acts, "Colossus's action", 'Super Dive (a hyper, 0x1D)',
                   sorted({hex(a) for a in acts}))
            and r.true(bool(r.drops('w', 'ohp')), 'damage to side 2', 'the dive hits', r.drops('w', 'ohp'))
            and r.true(17 in r.values('w', 'oact'), "side 2's action", 'knocked down, then gets up (17)',
                       sorted(set(r.values('w', 'oact')))))


COL_DELAYS = (0, 2, 4, 6, 8, 10)  # frames after Magneto is free that his cr.LK is pressed
# Colossus is free 10 screen frames after Magneto on the
# original, 4 with the fix (9 and 2 against Ryu); Magneto's cr.LK hits 3 frames
# after it is pressed. Original: hit at delays 0-6; fix: hit at delay 0 only.
_col = {}                  # (original?, delay): (cr.LK out, Colossus hit, guarded, margin)
_col_phase = {}            # (original?, turbo phase 1-3): the same, at delay 0


def col_punish(k, phase=0):
    # The proof is the punish: Magneto, standing (not blocking) when the dive hits,
    # does cr.LK as soon as he is up; Colossus holds back from the moment he is in
    # the air. Original: Colossus is still in his recovery and is hit; fix: he blocks.
    # One test per delay: each starts from the fight's start (a place after a dive is
    # held to where the camera stopped).
    def fn(s):
        s.place(-DIVE_GAP / 2, DIVE_GAP / 2)
        s.wait(20)
        s.meter(0, bars=3)
        s.watch('w', act=s.pt[0].act, y=s.pt[0].y, r1=s.pt[0].field(0x005), hp=s.pt[0].health,
                oact=s.pt[1].act, ohp=s.pt[1].health, x=s.pt[0].x, ox=s.pt[1].x)
        s.sync_speed()                         # the same turbo phase every run: delay 0 is a 1-frame call
        if phase:
            s.wait(phase)                      # or another of the 4 (the game's turbo, see sync_speed)
        s.p1.motion('236', 'LP', 'HP')
        s.until(f'{s.pt[0].y}>100', 200, 'Colossus up in the dive')
        s.p1.hold(1)                           # Colossus blocks low (cr.LK hits low) as soon as he can
        s.until(f'{s.pt[1].act}==23', 300, 'Magneto knocked down (action 23)')
        s.until(f'{s.pt[1].act}==17', 300, 'Magneto getting up (action 0x11)')
        s.until(f'{s.pt[1].act}<=1', 120, 'Magneto free')
        if k:
            s.wait(k)
        s.p2.seq([(2, ['LK'], 3), (5, [], 1)])  # cr.LK
        s.wait(5)
        s.shot('punish')                       # Colossus hit, or blocking
        s.wait(40)
        s.p1.release()
        s.unwatch('w')

        def one(r):
            rows = [(v, d) for v, _, d in r.watches.get('w', [])]
            g = next((i for i, (v, d) in enumerate(rows) if d['oact'] == 17), None)
            if g is None:
                return r.true(False, "Magneto's action", 'knocked down, gets up (0x11)', sorted(set(r.values('w', 'oact'))))
            free = next((v for v, d in rows[g:] if d['oact'] <= 1), None)
            after = [d for v, d in rows[g:]]
            # Colossus's first frame out of the dive (29), unless the cr.LK got there first
            me = next((v for v, d in rows[g:] if d['act'] != 29), None)
            if me is not None and next(d for v, d in rows[g:] if v == me)['act'] == 32:
                me = None
            got = (any(d['oact'] == 0x14 for d in after),
                   any(d['r1'] == 3 for d in after) or bool(r.drops('w', 'hp')),
                   any(d['act'] in (0x12, 0x13) for d in after),
                   None if me is None or free is None else me - free)
            if phase:
                _col_phase[(s.original, phase)] = got
                r.say(f'turbo phase {phase}: Colossus hit {got[1]}, guarded {got[2]}')
                return r.true(got[0], "Magneto's cr.LK", 'comes out', got)
            _col[(s.original, k)] = got
            r.say(f'cr.LK {k} frames after Magneto is free: out {got[0]}, Colossus hit {got[1]}, '
                  f'guarded {got[2]}; Colossus free {got[3]} screen frames after Magneto '
                  '(None: hit before he was free)')
            if not got[0]:
                return r.true(False, "Magneto's cr.LK", 'comes out (action 0x14)', got)
            if k != COL_DELAYS[-1]:
                return r.true(True, 'cr.LK', 'comes out', got)
            # the verdict, over every delay
            mine = {d: v for (o, d), v in _col.items() if o == s.original}
            hits = [d for d, v in mine.items() if v[1]]
            phases = sorted(p for (o, p), v in _col_phase.items() if o == s.original and v[1])
            r.say(f'hit at delays {hits} (turbo phase 0) and at delay 0 in turbo phases {phases}; '
                  f'Colossus free after Magneto by '
                  f'{sorted({v[3] for v in mine.values() if v[3] is not None})} screen frames')
            hits += [f'0 (turbo phase {p})' for p in phases]
            if s.original:
                return r.true(bool(hits), 'delays where Colossus was hit', 'some: the bug', hits or mine)
            return r.true(not hits, 'delays where Colossus was hit', 'none: he guards', hits or mine)
        s.check('punish', one)
    return fn


for _ph in (1, 2, 3):      # delay 0 in the other turbo phases (phase 0 is the delay-0 test)
    test('colossus_superdive_recovery',
         f"after a Super Dive knocks Magneto down, his cr.LK on getting up, turbo phase {_ph}",
         p1='colossus+ken+akuma', p2='magneto+ken+ryu', original=True)(col_punish(0, _ph))
for _k in COL_DELAYS:
    test('colossus_superdive_recovery',
         f"after a Super Dive knocks Magneto down, his cr.LK {_k} frames after getting up can't punish Colossus",
         p1='colossus+ken+akuma', p2='magneto+ken+ryu', original=True)(col_punish(_k))


# --- damage_taken_cap -----------------------------------------------------------
# A byte table of damage taken per character: Akuma's 44 (137.5%) becomes 36
# (112.5%); Servbot keeps his 44.
def hit_point(s, crouch=False):
    s.close_in(60 if crouch else 80)
    s.watch('w', hp=s.pt[1].health)
    if crouch:
        s.p1.press('HK', frames=2, d=2)       # Servbot is too short for the standing HP
    else:
        s.p1.press('HP', frames=2)
    s.wait(40)
    s.shot('after')                            # side 2's health bar after one hit
    s.unwatch('w')


@test('damage_taken_cap', 'Akuma takes 112.5% (137.5% before)', p2='akuma+ken+ryu', original=True)
def _(s):
    hit_point(s)
    lo, hi = (17, 18) if s.original else (14, 15)
    s.check("Ryu's HP on Akuma", lambda r: r.between((r.drops('w', 'hp') or [None])[0], lo, hi,
                                                     'damage (13 at 100%)'))


@test('damage_taken_cap', 'Servbot still takes 137.5%', p2='servbot+ken+ryu', original=True)
def _(s):
    hit_point(s, crouch=True)

    def same(r):
        d = (r.drops('w', 'hp') or [None])[0]
        if s.original:
            _ctl['servbot'] = d
            return r.ge(d, 1, "Ryu's sweep on Servbot")
        return r.eq(d, _ctl.get('servbot'), "Ryu's sweep on Servbot (as on the original game)")
    s.check('damage', same)


# --- wavedash_crouch ------------------------------------------------------------
# Wave dash: dash, down (crouch-down, action 5), down + both punches dashes again
# while the crouch-down plays. Measured: Iceman's crouch-down lasts 1 screen frame
# on the original, 6 with the fix; a press on its first frame dashes on both, 2
# frames in it is a crouching punch on the original and a dash with the fix.
@test('wavedash_crouch', 'Iceman: dash, down, down+LP+HP 2 frames in dashes again',
      p1='iceman+ken+akuma', original=True)
def _(s):
    s.watch('w', act=s.pt[0].act)
    s.p1.dash()
    s.wait(4)
    s.p1.hold(2)
    s.until(f'{s.pt[0].act}==5', 30, 'crouch-down')
    s.wait(2)
    s.p1.seq([(2, ['LP', 'HP'], 2), (5, [], 1)])
    s.wait(4)
    s.shot('second')                           # a second dash, or a crouching punch
    s.wait(36)
    s.unwatch('w')

    def second(r):
        acts = r.values('w', 'act')
        if 5 not in acts:
            return r.true(False, 'crouch-down (5) after the dash', 'seen', acts_hex(r))
        after = acts[acts.index(5):]
        if s.original:
            return r.true(0x0A not in after and 0x14 in after, 'after the crouch-down',
                          'a crouching punch (0x14), no dash (the bug)', acts_hex(r))
        return r.true(0x0A in after, 'after the crouch-down', 'a second dash (0x0A)', acts_hex(r))
    s.check('second input', second)


# --- amingo_assist, jill_assist -------------------------------------------------
# Their alpha assists healed; the fix makes them attack.
def assist(s):
    s.close_in(120)
    s.watch('w', hp=s.pt[1].health, a=s.c[2].be)
    s.p1.press('A1', frames=3)
    s.until(f'{s.c[2].be}==1', 60, 'the partner comes in')
    s.wait(40)
    s.shot('assist')                           # attacking, or the healing pose
    s.wait(110)
    s.unwatch('w')
    s.check('called', lambda r: r.true(1 in r.values('w', 'a'), 'the partner', 'comes in', None))
    if s.original:
        s.check('heals, no attack', lambda r: r.eq(r.drops('w', 'hp'), [], 'damage to side 2'))
    else:
        s.check('attacks', lambda r: r.true(bool(r.drops('w', 'hp')), 'damage to side 2', 'some',
                                            r.drops('w', 'hp')))


@test('amingo_assist', "Amingo's alpha assist attacks (crouching HP) instead of healing",
      p1='ryu+amingo+ken', original=True)
def _(s):
    assist(s)


@test('jill_assist', "Jill's alpha assist slides in (crouching HK) instead of healing",
      p1='ryu+jill+ken', original=True)
def _(s):
    assist(s)


# --- throw_tech_super_jump ------------------------------------------------------
# A teched throw knocks both apart (action 27) into a normal jump; the fix makes
# it a super jump.
@test('throw_tech_super_jump', "a teched throw's knock-away ends in super jump, not normal jump",
      original=True)
def _(s):
    s.close_in(80)
    s.watch('w', a1=s.pt[0].act, a2=s.pt[1].act)
    s.p1.seq([(6, ['HP'], 3), (5, [], 1)], wait=False)   # side 1 throws
    s.p2.seq([(5, [], 2)] + [(6, ['HP'], 2), (5, [], 1)] * 6)   # side 2 techs it
    s.until(f'{s.pt[0].act}==27 or {s.pt[1].act}==27', 60, 'knocked apart')
    s.wait(25)
    s.shot('apart')                            # how high the two fly apart
    s.wait(95)
    s.unwatch('w')

    def after27(r):
        out = []
        for side in ('a1', 'a2'):
            acts = r.values('w', side)
            if 27 in acts:
                out.append(acts[acts.index(27) + 1:][:3])
        if not out:
            return r.true(False, 'a knock-away (action 27)', 'seen',
                          (r.values('w', 'a1'), r.values('w', 'a2')))
        want = 3 if s.original else 0x0E
        return r.true(all(x and x[0] == want for x in out), 'action after the knock-away',
                      'normal jump (3), the bug' if s.original else 'super jump (0x0E)', out)
    s.check('jump after the tech', after27)


# --- sentinel_laser_guard -------------------------------------------------------
# Sentinel's crouching HP laser (s_pl34.c crouch_punch_move, nml 2): sub-state
# (routine_3, +0x007) 1 fires the beam, 2 holds it, 3 plays the end animation.
# That animation's frames had +0x14A = 0x40 (no threat), so a defender blocking
# the beam lost guard as sub-state 3 began and the beam's last hit landed. The fix
# flags its first 4 frames 0x80. The set-up that shows it (found by a sweep): side
# 2 jumps first, holding back, and comes down through the beam's end; on the
# original that is a hit (3 of them, in the air), with the fix the same inputs
# are blocked. A sweep with the game's turbo phase pinned (s.sync_speed) before
# each jump: a back jump with the laser fired 6 or 7 frames after the 3-frame
# jump input is hit on the original (17 frames of hit); 5 and 8-10 are blocked,
# and an up jump (3-8) is always blocked. So the demo plays just those two jumps
# on both builds. Side 2's guard in the air is action 0x13 (0x12 on the ground).
LASER_JUMPS = [(7, 6), (7, 7)]          # (jump direction, frames from the jump to the laser)


@test('sentinel_laser_guard', "a jump that comes down through the laser's end is blocked, not hit",
      p1='sentinel+ken+akuma', original=True, timeout=4000)
def _(s):
    for d, j in LASER_JUMPS:
        s.place(150.0, 350.0)
        s.wait(10)
        s.watch(f'w{d}_{j}', act=s.pt[0].act, r3=s.pt[0].field(0x007), thr=s.pt[0].field(0x14A),
                oact=s.pt[1].act, r1=s.pt[1].field(0x005), oy=s.pt[1].y, gb=s.pt[1].field(0x1DD, 's8'))
        s.sync_speed()                         # the same turbo phase for every jump
        s.p2.seq([(d, [], 3)], wait=False)
        s.wait(3)
        s.p2.hold(4)                           # block, in the air and on landing
        s.wait(j)
        s.p1.press('HP', frames=2, d=2)
        s.until(f'{s.pt[0].act}==0x14', 20, 'the laser starts')
        s.until(f'{s.pt[0].field(0x007)}==3 or {s.pt[0].act}~=0x14', 200, 'the end animation')
        s.wait(3)
        s.shot(f'jump{d}_{j}')                  # hit by the beam, or blocking it
        s.until(f'{s.pt[0].act}~=0x14', 200, 'the laser is over')
        s.wait(20)
        s.p2.release()
        s.unwatch(f'w{d}_{j}')
        s.wait(60)

    def during_end(r, d, j, pred):
        """frames of the laser's end (sub-state 3) where pred(row) holds for side 2"""
        return sum(1 for _, _, x in r.watches.get(f'w{d}_{j}', [])
                   if x['act'] == 0x14 and x['r3'] == 3 and pred(x))
    for d, j in LASER_JUMPS:
        what = f"{'jump up' if d == 8 else 'jump back'}, laser {j} frames after"
        hit = lambda r, d=d, j=j: during_end(r, d, j, lambda x: x['r1'] == 3)
        guard = lambda r, d=d, j=j: during_end(r, d, j, lambda x: x['oact'] in (0x12, 0x13))
        if s.original:
            s.check(f'{what}: hit', lambda r, hit=hit: r.ge(hit(r), 1, "frames side 2 is hit by the laser's end"))
        else:
            # blocked, not missed: side 2 guards through the end (the same jump is hit on the original)
            s.check(f'{what}: blocked', lambda r, hit=hit, guard=guard: r.true(
                hit(r) == 0 and guard(r) >= 1, "side 2 during the laser's end", 'guarding, never hit',
                {'hit': hit(r), 'guarding': guard(r)}))


# --- cyclops_airthrow -----------------------------------------------------------
# After an air throw Cyclops hopped twice as high as Spider-Man and landed long
# after the victim could act; the fix uses Spider-Man's hop. Air throw: toward +
# HP above 64 dots, the opponent in the air too (s_pl06.c jump_catch_ck); from
# 120 apart, Cyclops jumping forward. The proof is the punish: the victim (also
# Cyclops) dashes in and presses down-forward + HK once the thrower is under 80
# units up, while he holds back. On the original he is still in his hop (action
# 30, no guard) and is hit out of the air; with the fix he has landed and blocks.
# The hit needs the attack to land before he does, so each build tries several
# heights to start it at.
CYC_HEIGHTS = (160, 120, 80, 40)
@test('cyclops_airthrow', 'after an air throw the victim can\'t punish Cyclops',
      p1='cyclops+ken+akuma', p2='cyclops+ken+ryu', original=True, timeout=2400)
def _(s):
    for th in CYC_HEIGHTS:
        s.place(150.0, 270.0)                  # 120 apart
        s.wait(20)
        s.watch(f'w{th}', act=s.pt[0].act, y=s.pt[0].y, r1=s.pt[0].field(0x005),
                oact=s.pt[1].act, oy=s.pt[1].y, or1=s.pt[1].field(0x005))
        s.p1.jump(9)                           # forward: straight up from here is out of reach
        s.p2.jump(8)
        s.until(f'{s.pt[0].y}>120', 40, 'high enough to air-throw')   # > 64 dots (jump_catch_ck)
        s.p1.press('HP', frames=3, d=6)        # air throw: toward + HP
        s.until(f'{s.pt[1].field(0x005)}==2', 30, 'side 2 caught')
        s.until(f'{s.pt[1].field(0x005)}~=2', 120, 'the throw lets go')
        s.p1.hold(4)                           # the thrower blocks as soon as he can
        s.until(f'{s.pt[1].act}<=1 and {s.pt[1].y}<=0.01', 200, 'side 2 can act')
        s.p2.dash()                            # the punish: dash in, then down-forward + HK
        s.until(f'{s.pt[0].y}<{th}', 200, 'Cyclops coming down')
        s.p2.seq([(3, ['HK'], 3), (5, [], 1)])
        s.wait(6)
        if th == CYC_HEIGHTS[1]:
            s.shot('punish')                   # Cyclops hit in his hop, or blocking
        s.wait(40)
        s.p1.release()
        s.unwatch(f'w{th}')
        s.wait(60)

    def tries(r):
        """{attack height: (hit, guarded)} after the throw."""
        out = {}
        for th in CYC_HEIGHTS:
            rows = [d for _, _, d in r.watches.get(f'w{th}', [])]
            k = next((i for i, d in enumerate(rows) if d['or1'] == 2), None)
            if k is None:
                out[th] = 'no throw'
                continue
            after = rows[k:]
            out[th] = (any(d['r1'] == 3 for d in after), any(d['act'] in (0x12, 0x13) for d in after))
        return out

    def punished(r):
        got = tries(r)
        if any(v == 'no throw' for v in got.values()):
            return r.true(False, "side 2's routine (+0x005)", 'caught (2) on every try', got)
        if s.original:
            return r.true(any(h for h, _ in got.values()), '(hit, guarded) by attack height',
                          'a hit at some height: the bug', got)
        return r.true(not any(h for h, _ in got.values()), '(hit, guarded) by attack height',
                      'no hit at any height', got)
    s.check('punish', punished)


# --- juggernaut_powerup_flash ---------------------------------------------------
# Cytorrak Power-up (forward, down, down-forward + LP+HP): +0x2A9 power-up on,
# +0x2A8 the flash running, +0x205 the damage boost (0x30: 1.5x). Tagging out
# while it runs clears +0x2A8/+0x2A9 but not +0x205: tagged back in he keeps the
# boost for good, and on the original the glow is gone. The glow is the palette
# cycle (S_PL29x 0x8CE3041A): +0x2AB counts 0-7, one step a frame, and picks the
# palette (0x8C03544C); a frozen +0x2AB is no glow.
JUGG = dict(be=0x000, act=0x1D0, boost=0x205, flash=0x2A8, on=0x2A9, cyc=0x2AB)


@test('juggernaut_powerup_flash', 'power up, tag out, tag back in: the kept power-up still glows',
      p1='juggernaut+ken+akuma', original=True, timeout=3000)
def _(s):
    s.watch('j', **{k: s.c[0].field(o) for k, o in JUGG.items()}, ken=s.c[2].act, pt=s.pt[0].field(0x001))
    s.p1.motion('623', 'LP', 'HP')
    s.until(f'{s.c[0].field(0x2A8)}~=0', 120, 'the power-up flash')
    s.until(f'{s.c[0].act}==0', 120, 'the power-up move over (still glowing)')
    s.wait(20)
    s.shot('powered')
    s.p1.press('LP', 'LK', frames=3)           # tag out mid-flash: Ken comes in
    s.until(f'{s.c[2].act}==0x1C', 60, 'Ken tags in')
    s.until(f'{s.c[2].act}==0', 240, 'Ken in control')
    s.wait(30)
    s.p1.press('LP', 'LK', frames=3)           # and Juggernaut back in
    s.until(f'{s.c[0].act}==0x1C', 60, 'Juggernaut tags in')
    s.until(f'{s.c[0].act}==0', 240, 'Juggernaut in control')
    s.mark('back')
    s.wait(10)
    s.shot('back')
    s.wait(60)
    s.unwatch('j')

    def after_back(r, key):
        at = r.marks.get('back', (None,))[0]
        return [d[key] for v, _, d in r.watches.get('j', []) if at is not None and v >= at]

    def changes(r):
        xs = after_back(r, 'cyc')
        return sum(1 for a, b in zip(xs, xs[1:]) if a != b)
    s.check('tagged out mid-flash', lambda r: r.true(
        any(d['flash'] for _, _, d in r.watches.get('j', [])) and 28 in r.values('j', 'ken'),
        'the flash, then Ken tagging in (action 0x1C)', 'both', sorted(set(r.values('j', 'ken')))))
    s.check('boost kept (the glitch)', lambda r: r.true(
        after_back(r, 'boost') and all(b == 0x30 for b in after_back(r, 'boost')) and
        not any(after_back(r, 'on')), '+0x205 / +0x2A9 once back in', '0x30 (1.5x) / 0',
        (sorted(set(after_back(r, 'boost'))), sorted(set(after_back(r, 'on'))))))
    if s.original:
        s.check('no glow (the bug)', lambda r: r.eq(changes(r), 0, 'palette-cycle steps (+0x2AB) in 70 frames back in'))
    else:
        s.check('glows', lambda r: r.ge(changes(r), 30, 'palette-cycle steps (+0x2AB) in 70 frames back in'))


# --- storm_captured_guard -------------------------------------------------------
# Magneto's Hyper Grav (half circle back + LK) catches Storm (action 0x1F, a held
# pose of animation group 0x10). On the original Storm's held poses carry the
# attack flag (+0x14A 0x80), so Magneto, holding back, goes into proximity guard
# (action 0x12) and can't walk away; with the fix he walks back.
@test('storm_captured_guard', 'Magneto catches Storm with Hyper Grav and walks back',
      p1='magneto+ken+akuma', p2='storm+ken+akuma', original=True, timeout=1500)
def _(s):
    s.close_in(120)
    s.watch('w', act=s.pt[0].act, x=s.pt[0].x, oact=s.pt[1].act, thr=s.pt[1].field(0x14A))
    s.p1.motion('63214', 'LK')                 # Hyper Grav
    s.until(f'{s.pt[1].act}==0x1F', 60, 'Storm caught')
    s.mark('caught')
    s.p1.hold(4)                               # back, while Storm is held
    s.wait(25)
    s.shot('back')
    s.until(f'{s.pt[1].act}~=0x1F', 400, 'Storm free')
    s.mark('free')
    s.p1.release()
    s.wait(20)
    s.unwatch('w')

    def held(r):
        a, b = r.marks.get('caught', (None,))[0], r.marks.get('free', (None,))[0]
        return [d for v, _, d in r.watches.get('w', []) if a is not None and b is not None and a <= v < b]

    def walked(r):
        xs = [d['x'] for d in held(r)]
        return round(xs[0] - min(xs), 1) if xs else None
    s.check('caught', lambda r: r.ge(len(held(r)), 20, 'frames Storm is held (action 0x1F)'))
    if s.original:
        s.check('guards (the bug)', lambda r: r.true(
            any(d['act'] == 0x12 for d in held(r)), "Magneto's actions while Storm is held, back held",
            'guard (0x12)', sorted(set(d['act'] for d in held(r)))))
    else:
        s.check('walks back', lambda r: r.true(
            not any(d['act'] == 0x12 for d in held(r)) and (walked(r) or 0) > 10,
            "Magneto while Storm is held, back held", 'no guard, walks back',
            {'actions': sorted(set(d['act'] for d in held(r))), 'walked': walked(r)}))


# --- felicia_cat_spike -----------------------------------------------------------
# Felicia's Cat Spike assist (gamma) throws a ball: an object with handler
# 0x8C092624 in the object pool (0x8C26AA54, 256 x 0x1D0; handler at +0x10, side
# at +2, x at +0x34). The original flips its side byte, so a P1 Felicia's ball is
# P2's: it clashes with her own team's fireballs and passes through the enemy's.
# Side 1 is Ryu (Hadouken) with Felicia behind him, the two sides 400 apart.
BALL_SIDE = ("(function() for i = 0, 255 do local o = 0x8C26AA54 + i * 0x1D0 "
             "if u32(o + 16) == 0x8C092624 then return u8(o + 2) end end return -1 end)()")


def cat_spike(s, own):
    s.place(-200.0, 200.0)
    s.wait(10)
    s.watch('w', hp=s.pt[0].health, fhp=s.c[2].health, ohp=s.pt[1].health, ball=BALL_SIDE)
    s.p1.press('A1', frames=3)                 # Felicia's Cat Spike assist
    s.wait(6)
    if own:
        s.p1.motion('236', 'LP')               # side 1's Ryu: a Hadouken through her ball
    else:
        s.p2.motion('236', 'LP')               # side 2's Ryu: a Hadouken at them
    s.until(f'{BALL_SIDE}~=-1', 60, 'the ball')
    s.wait(14)
    s.shot('meet')                             # the ball and the fireball meet
    s.wait(100)
    s.unwatch('w')
    s.check('the ball came out', lambda r: r.true(
        any(b != -1 for b in r.values('w', 'ball')), 'Cat Spike ball (side byte)',
        'spawned', sorted(set(r.values('w', 'ball')))))


@test('felicia_cat_spike', "her own team's fireball: the original's ball cancels it",
      p1='ryu+felicia:g+akuma', original=True, timeout=900)
def _(s):
    cat_spike(s, own=True)
    if s.original:
        s.check('fireball cancelled (the bug)', lambda r: r.true(
            not r.drops('w', 'ohp'), 'side 2', 'never hit: the fireball traded with her ball',
            r.values('w', 'ohp')[-1:]))
    else:
        s.check('fireball goes through', lambda r: r.true(
            bool(r.drops('w', 'ohp')), 'side 2', 'hit by the fireball', r.values('w', 'ohp')[-1:]))


@test('felicia_cat_spike', "the enemy's fireball: with the fix the ball clashes with it",
      p1='ryu+felicia:g+akuma', original=True, timeout=900)
def _(s):
    cat_spike(s, own=False)
    if s.original:
        s.check('passes through (the bug)', lambda r: r.true(
            bool(r.drops('w', 'fhp')) and not r.drops('w', 'ohp'), 'Felicia / side 2',
            'Felicia hit by the fireball, the ball hits nobody',
            {'felicia': bool(r.drops('w', 'fhp')), 'side 2': bool(r.drops('w', 'ohp'))}))
    else:
        s.check('clashes', lambda r: r.true(
            not r.drops('w', 'fhp') and not r.drops('w', 'hp') and bool(r.drops('w', 'ohp')),
            'Felicia / side 1 / side 2', 'not hit / not hit / hit by the ball',
            {'felicia': bool(r.drops('w', 'fhp')), 'side 1': bool(r.drops('w', 'hp')),
             'side 2': bool(r.drops('w', 'ohp'))}))


# --- set-ups not scripted yet ---------------------------------------------------

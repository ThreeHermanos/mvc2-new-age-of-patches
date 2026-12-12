"""The framework's own checks: inputs reach the game, the save state puts the
fight back, and how fast the game runs. Built with Quick Start alone."""
from dsl import test, GAME_BITS, DC

RAW = ['DC_' + k for k in DC if k != 'START'] + ['AX5', 'AX6']


@test('framework', 'pad buttons reach the game as LP HP LK HK A1 A2', features=[], timeout=900)
def _(s):
    for b in ('LP', 'HP', 'LK', 'HK', 'A1', 'A2'):
        s.neutral(300)
        s.p1.seq([(5, [b], 4)], wait=False)
        s.wait(2)
        s.snap(b, held=s.pt[0].held)
        s.wait(4)
    # raw pad buttons, for working out a different layout (diagnostic only)
    for b in RAW:
        s.neutral(300)
        s.p1.seq([(5, [b], 4)], wait=False)
        s.wait(2)
        s.snap('raw_' + b, held=s.pt[0].held)
        s.wait(4)

    def raw(r):
        found = {b: r[f'raw_{b}.held'] for b in RAW}
        names = {v: k for k, v in GAME_BITS.items()}
        r.say('raw pad -> game: ' + ', '.join(
            f'{b[3:] if b.startswith("DC_") else b}={names.get(v, hex(v) if v else "-")}'
            for b, v in found.items() if v is not None))
        return True

    for b in ('LP', 'HP', 'LK', 'HK', 'A1', 'A2'):
        s.check(f'{b} held', lambda r, b=b: r.true(
            r[f'{b}.held'] is not None and r[f'{b}.held'] & GAME_BITS[b] == GAME_BITS[b],
            f'+0x340 for {b}', hex(GAME_BITS[b]), hex(r[f'{b}.held'] or 0)))
    s.check('raw layout (diagnostic)', raw)


@test('framework', 'directions follow the facing', features=[], timeout=600)
def _(s):
    s.snap('start', x=s.pt[0].x, x2=s.pt[1].x)
    s.p1.hold(6)
    s.wait(40)
    s.p1.release()
    s.snap('fwd', x=s.pt[0].x)
    s.p1.hold(4)
    s.wait(40)
    s.p1.release()
    s.snap('back', x=s.pt[0].x)

    def toward(r):
        a, b, o = r['start.x'], r['fwd.x'], r['start.x2']
        return r.true(a is not None and b is not None and abs(o - b) < abs(o - a),
                      'holding 6 walks toward the opponent', f'closer than {abs(o - a):.0f}',
                      None if b is None else f'{abs(o - b):.0f}')
    s.check('6 walks forward', toward)
    s.check('4 walks back', lambda r: r.true(
        r['back.x'] is not None and abs(r['back.x'] - r['fwd.x']) > 5,
        'holding 4 moves away', 'moved', r['back.x']))


_seen = {}


@test('framework', 'side 1 pushes side 2 into the corner (the next test must not see it)', features=[],
      timeout=600)
def _(s):
    s.snap('t', x=s.pt[0].x, x2=s.pt[1].x)
    s.p1.hold(6)          # leave it moved, the screen scrolled: the next test must not see this
    s.wait(300)
    s.p1.release()
    s.snap('moved', x=s.pt[0].x)

    def first(r):
        _seen['x'], _seen['x2'] = r['t.x'], r['t.x2']
        return r.true(r['moved.x'] is not None and r['moved.x'] != r['t.x'],
                      'side 1 walked', 'moved', f"{r['t.x']} -> {r['moved.x']}")
    s.check('walked away from the start', first)


@test('framework', 'the next test starts back at the start place', features=[], timeout=300)
def _(s):
    s.snap('t', x=s.pt[0].x, x2=s.pt[1].x, gf='GFRAME()')
    s.check('same start as the test before', lambda r: r.eq(
        r['t.x'], _seen.get('x'), 'x of side 1 at the start'))
    s.check('side 2 too', lambda r: r.eq(r['t.x2'], _seen.get('x2'), 'x of side 2 at the start'))


@test('framework', 'game speed', features=[], timeout=900)
def _(s):
    s.mark('a')
    s.wait(600)
    s.mark('b')

    def speed(r):
        a, b = r.marks.get('a'), r.marks.get('b')
        if not a or not b:
            return r.true(False, 'marks', 'two', None)
        vbl, gf, secs = b[0] - a[0], b[1] - a[1], max(1, b[2] - a[2])
        return r.say(f'{vbl} vblanks, {gf} game frames in about {secs} s '
                     f'({vbl / secs:.0f} vblanks/s, {gf / vbl:.2f} game frames per vblank)')
    s.check('measured', speed)


# --- checkpoints (s.checkpoint) ---------------------------------------------------
# Three tests play the same set-up (side 2 swept down, side 1 walks back), then a
# checkpoint: the first saves the state there, the others load it. Each then
# snaps the same values: all three must match to the frame, and the third, whose
# set-up differs (side 1 walks forward), must not have loaded the others' state.
_cp = {}


def knocked_down(s, d=4):
    s.close_in(80)
    s.p1.seq([(2, ['HK'], 3), (5, [], 1)])                 # side 1's sweep knocks side 2 down
    s.until(f'{s.pt[1].act}==0x11', 60, 'side 2 knocked down')
    s.p1.hold(d)
    s.wait(10)
    s.watch('w', x=s.pt[0].x, act2=s.pt[1].act)
    s.checkpoint('down')
    s.p1.release()
    s.snap('at', x=s.pt[0].x, act2=s.pt[1].act, gf='GFRAME()')
    s.shot('down')
    s.until(f'{s.pt[1].act}~=0x11', 300, 'side 2 gets up')
    s.snap('up', gf='GFRAME()')
    s.unwatch('w')


def keep(n):
    def chk(r):
        _cp[n] = (r['at.x'], r['at.act2'], r['at.gf'], r['up.gf'] - r['at.gf'] if r['up.gf'] else None,
                  len(r.watches.get('w', [])))
        return r.true(r['at.act2'] == 0x11, 'side 2 at the checkpoint', 'down (0x11)', _cp[n])
    return chk


@test('framework', 'checkpoint 1: the first test saves the state after a knockdown', features=[])
def _(s):
    knocked_down(s)
    s.check('down', keep(1))


@test('framework', 'checkpoint 2: a later test loads it and sees the same frame', features=[])
def _(s):
    knocked_down(s)
    s.check('down', keep(2))
    s.check('same as test 1', lambda r: r.eq(_cp.get(2), _cp.get(1),
                                             '(x, side 2 action, game frame, frames to get up, rows)'))


@test('framework', 'checkpoint 3: a different set-up does not load it', features=[])
def _(s):
    knocked_down(s, d=6)
    s.check('down', keep(3))
    s.check('its own state', lambda r: r.true(_cp.get(3) and _cp.get(1) and _cp[3][0] != _cp[1][0],
                                              "side 1's x at the checkpoint", 'not test 1\'s',
                                              (_cp.get(3), _cp.get(1))))


@test('framework', 's.punish picks the fastest candidate that reaches and fits, else the fallback', features=[],
      timeout=600)
def _(s):
    far, mid = 99999, 99999
    cands = [{'name': 'short', 'seq': [(5, ['LP'], 3)], 'startup': 3, 'reach': 1},     # doesn't reach
             {'name': 'fits', 'seq': [(5, ['LK'], 3)], 'startup': 4, 'reach': mid},    # the one
             {'name': 'slow', 'seq': [(5, ['HP'], 3)], 'startup': 9, 'reach': far}]    # too slow
    s.neutral(60)
    s.watch('w', held=s.pt[0].held)
    s.mark('m')
    s.punish(s.p1, cands, left='MARKS.m + 7 - VBL()')     # 7: the mark is this frame
    s.wait(10)
    s.neutral(60)
    s.punish(s.p1, cands, left='2', name='none', fallback=lambda s: s.snap('fb', ran='1'))
    s.wait(5)
    s.unwatch('w')
    s.check('picked', lambda r: r.true(r['choice.index'] == 2, 'choice', 'fits (2): reaches, 4 <= 7 frames',
                                       (r['choice.index'], r['choice.dist'], r['choice.left'])))
    s.check('pressed', lambda r: r.true(set(r.values('w', 'held')) - {0, None} == {GAME_BITS['LK']},
                                        'side 1 buttons', 'only the LK held', sorted(set(r.values('w', 'held')))))
    s.check('fallback', lambda r: r.true(r['none.index'] == 0 and r['fb.ran'] == 1, 'none fits',
                                         'the fallback ran', (r['none.index'], r['fb.ran'])))

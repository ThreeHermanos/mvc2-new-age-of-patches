"""Quick Start (tools/quick_start.py): where it starts and with whom. Training is in test_base.py too,
as every other test boots with it. Versus is played here: the characters, assist types and people on
both sides, the settings Versus starts with, a stage RANDOM can draw, and what comes after the match.

  python tools/autotest/run.py --file quick_start
"""
from dsl import test, GS_PTR, VS
import quick_start as qs

VERSUS = ['quick_start.mode=versus']
STAGE = 0x8C26A95C
GS = f'u32({GS_PTR:#x})'
PHASE = f'u8({VS:#x})'
TYPE = {'': 0, 'b': 1, 'g': 2}
SELECT = f'u8({GS})==2 and u8({GS}+2)==1'       # the game task's character select


def started(s, p1, p2, mode):
    s.snap('t', mode=f'u8({GS}+0x4C)', speed=f'u8({GS}+0x89)', entry=f'u8({GS}+0x18)', stage=f'u8({STAGE:#x})',
           **{f'c{k}': s.c[k].type for k in range(6)}, **{f'a{k}': s.c[k].field(0x4C9, 'u8') for k in range(6)},
           **{f'cpu{k}': s.c[k].field(0x525, 'u8') for k in range(6)})
    s.check(f'the mode is {mode}', lambda r: r.eq(r['t.mode'], qs.MODES[mode], 'game mode'))
    s.check('turbo speed', lambda r: r.eq(r['t.speed'], 1, 'game speed'))
    s.check('both sides are in', lambda r: r.eq(r['t.entry'], 3, 'entry_side'))
    for side, team in enumerate((p1, p2)):
        for i, c in enumerate(team.split('+')):
            who, _, kind = c.partition(':')
            k = i * 2 + side                                      # slots: P1 1st, P2 1st, P1 2nd ...
            s.check(f'side {side + 1} place {i + 1} is {c}',
                    lambda r, k=k, who=who, kind=kind: r.eq(r[f't.c{k}'], qs.BY_SLUG[who], 'character')
                    and r.eq(r[f't.a{k}'], TYPE[kind], 'assist type') and r.eq(r[f't.cpu{k}'], 0, 'played by the computer'))


TEAMS = [('ryu+ken+akuma', 'guile+charlie+dan'),
         ('magneto+storm:b+sentinel:g', 'cable:g+cyclops:b+captain_commando'),
         ('ryu+ryu+ryu', 'ryu+ryu:b+ryu:g')]                     # a mirror: the colors have to move
for p1, p2 in TEAMS:
    @test('quick_start', f'Versus, {p1} against {p2}', features=VERSUS, p1=p1, p2=p2)
    def _(s, p1=p1, p2=p2):
        started(s, p1, p2, 'versus')
        s.check('a stage RANDOM can draw', lambda r: r.between(r['t.stage'], 0, 7, 'stage'))

    @test('quick_start', f'Training, {p1} against {p2}', features=[], p1=p1, p2=p2)
    def _(s, p1=p1, p2=p2):
        started(s, p1, p2, 'training')


@test('quick_start', 'Versus: both players move their point', features=VERSUS)
def _(s):
    s.neutral()
    s.place(-150.0, 150.0)
    s.wait(5)
    s.snap('a', x0=s.pt[0].x, x1=s.pt[1].x)
    s.p1.hold(6)
    s.p2.hold(6)
    s.wait(30)
    s.p1.release()
    s.p2.release()
    s.wait(5)
    s.snap('b', x0=s.pt[0].x, x1=s.pt[1].x)
    for n in (0, 1):
        s.check(f'player {n + 1} walked', lambda r, n=n: r.ge(abs(r[f'b.x{n}'] - r[f'a.x{n}']), 10, 'distance'))


@test('quick_start', "Versus: after the match, the game's own select waits for the players", features=VERSUS,
      isolate=True, timeout=4000)
def _(s):
    s.neutral()
    s.health(1, 20)                               # behind when the clock runs out
    s.poke(VS + 0x40, 8, 1)
    s.until(f'{PHASE}~=4', 600, 'time over')
    s.until(SELECT, 3000, 'back at the select')
    s.wait(300)
    s.snap('t', sel=f'({SELECT}) and 1 or 0', mode=f'u8({GS}+0x4C)', step=f'u8({GS}+3)')
    s.check('it still waits 5 seconds later', lambda r: r.eq(r['t.sel'], 1, 'in the select'))
    s.check('still Versus', lambda r: r.eq(r['t.mode'], qs.MODES['versus'], 'game mode'))
    s.check('on the stage or the characters', lambda r: r.between(r['t.step'], 2, 3, 'step'))

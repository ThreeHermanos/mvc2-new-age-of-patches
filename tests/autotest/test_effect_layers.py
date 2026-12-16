"""Effect pieces as the game draws them: facing, layer, see-through pieces and the hyper combo's
stop, filmed for the sprite renderer (docs/sprite-rendering.md "Facing, layers, see-through pieces
and the hyper stop").

Each test plays one move with side 1's point facing right, then facing left (the points swapped),
and takes a few shots of it. The shots are the ground truth the renderer's pictures are compared
with; the check only makes sure the move started both ways. Run it without --video: filming every
frame takes about 10 seconds a frame.

  python tools/autotest/run.py --file effect_layers
"""
from dsl import test

N_SPECIAL, N_SUPER = 21, 29          # act_st of a special move, a hyper combo (pl_def.h)


def both_ways(s, play, at=(8, 20, 40)):
    """the move facing right, then facing left; shots `at` frames after the input ends"""
    for side, (x1, x2) in (('right', (150.0, 350.0)), ('left', (350.0, 150.0))):
        s.meter(0, bars=3)
        s.place(x1, x2)
        s.wait(40)
        s.watch(f'a_{side}', act=s.pt[0].act)
        play(s)
        t = 0
        for k in at:
            s.wait(k - t)
            s.shot(f'{side}_{k:03d}')
            t = k
        s.wait(30)
        s.unwatch(f'a_{side}')
        s.wait(30)
    s.check('the move played both ways', lambda r: r.true(
        all(any(d['act'] in (N_SPECIAL, N_SUPER) for _, _, d in r.watches.get(f'a_{side}', []))
            for side in ('right', 'left')), 'move', 'played', 'not seen'))


@test('effect_layers', "Captain Commando's Captain Corridor: the side pillars turned",
      features=['quick_training'], p1='captain_commando+ken+akuma')
def _(s):
    both_ways(s, lambda s: s.p1.motion('214', 'HP'))


@test('effect_layers', "Iron Man's Repulsor Blast: the rods turned", features=['quick_training'],
      p1='iron_man+ken+akuma')
def _(s):
    both_ways(s, lambda s: s.p1.motion('63214', 'HP'))


@test('effect_layers', "Omega Red's Carbonadium Coil: a fixed facing", features=['quick_training'],
      p1='omega_red+ken+akuma')
def _(s):
    both_ways(s, lambda s: s.p1.motion('236', 'HP'))


@test('effect_layers', "Cable's Viper Beam: drawn at half alpha", features=['quick_training'],
      p1='cable+ken+akuma')
def _(s):
    both_ways(s, lambda s: s.p1.motion('236', 'HP'))


@test('effect_layers', "Magneto's Magnetic Shockwave: the stop's dim screen", features=['quick_training'],
      p1='magneto+ken+akuma')
def _(s):
    both_ways(s, lambda s: s.p1.motion('236', 'LP', 'HP'), (4, 20, 40))

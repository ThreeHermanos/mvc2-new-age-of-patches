"""The Parry demo's two scenes: Ryu (side 1) parries Iron Man's Proton Cannon and Ken's Shoryu Reppa.
Used by tests/autotest/test_parry_demo.py (checks and clips) and parry_demo.py (live in Flycast).

Frames are screen frames from the scene's first frame, which is the one just after a turbo frame, so
the turbo's doubled frames fall the same way every time. A press reaches the game 2 frames after its
frame here. Directions are numpad, 6 = toward the way the character faces when the list starts."""

QCF_PP = [(2, [], 3), (3, [], 3), (6, [], 1), (6, ['LP', 'HP'], 3)]      # both hypers


def at(frame, entries):
    """A command from `frame` on: [(frame, dir, buttons, frames held)]."""
    out = []
    for d, b, n in entries:
        out.append((frame, d, b, n))
        frame += n
    return out


SCENES = {
    'iron_man': {
        'name': "Iron Man's Proton Cannon",
        'p1': 'ryu+ken+akuma', 'p2': 'iron_man+ken+akuma',
        'gap': 400,                  # closer than about 300 the cannon's parts hit him as they fly in
        'foe': QCF_PP,
        'taps': [73, 83, 96, 109, 122, 134, 147, 160],
        'hits': [77, 89, 102, 115, 128, 140, 153, 166],
        'punish': at(173, [(2, [], 2), (3, [], 2), (6, [], 1), (6, ['LP', 'HP'], 3)]),
        'punish_name': 'Shinkuu Hadouken',
        'length': 360,
    },
    'ken': {
        'name': "Ken's Shoryu Reppa",
        'p1': 'ryu+ken+akuma', 'p2': 'ken+iron_man+akuma',
        'gap': 200,
        'foe': QCF_PP,
        'taps': [48, 68, 89, 120, 140, 161, 192, 212, 233],
        'hits': [52, 72, 93, 124, 144, 165, 196, 216, 237],
        'punish': at(286, [(6, [], 2), (2, [], 2), (3, [], 1), (3, ['LP', 'HP'], 3)]),
        'punish_name': 'Shin Shoryuken',
        'length': 500,
    },
}
TAP = 2                              # frames each tap is held


def seq(presses, start=0):
    """[(frame, dir, buttons, frames held)] -> the [(dir, buttons, frames)] of a pad from `start` on."""
    out, t = [], start
    for f, d, b, n in presses:
        if f > t:
            out.append((5, [], f - t))
        out.append((d, b, n))
        t = f + n
    return out + [(5, [], 1)]


def taps(scene):
    return [(t, 6, [], TAP) for t in scene['taps']]


LIVE = 23                            # a tap's timer is live above this (tools/parry.py, LOCK)


def parries(rows, go):
    """[(frame, his freeze, the attacker's freeze)] of each parry: the live tap is used up, he guards with
    no guard timer (a block always sets it) and keeps his health."""
    out = []
    for (_, _, a), (v, _, b) in zip(rows, rows[1:]):
        if a['tap'] > LIVE and b['tap'] <= 1 and b['act'] == 0x12 and b['guard'] == 0 and b['hp'] >= a['hp']:
            out.append((v - go, b['stop'], b['foe_stop']))
    return out

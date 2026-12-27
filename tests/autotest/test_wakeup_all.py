"""The wake-up explorer for every character, played in the game: one test per cell of
wakeup/<character>.json (written by wakeup_all.ts from web/src/design/allchars.ts).

Two sets per character:
  att <character>   it sets up (Magneto's place in the explorer) against Ryu waking up;
                    its partner is Psylocke (alpha, the Psy-Blade), so the assist columns are
                    the same for everyone
  def <character>   it wakes up (Ryu's place) against Magneto + Psylocke
"def ryu" is the explorer itself (test_wakeup.py) and "att magneto" the same pair: only the
second is made here.

Each test plays the wake-up for real; the harness only sets up the knockdown and the spacing:
  1. The defender walks in and the attacker knocks him down with a normal of its own whose hit
     knocks down (reaction 4 in its hit record; a chained medium when that is all it has). Hulk,
     Spiral and Blackheart have none: their launcher does it, with the defender's air recovery and
     tech held off through the fall (HELD_DOWN; the get-up is checked to be the sweep's). The
     game is saved there (s.checkpoint), so the knockdown plays once a session per pair.
  2. While he lies there his down_timer is set to DOWN_HOLD, so the attacker has recovered, and
     both points are placed at the cell's spacing, again as the get-up starts (checked on frame 0:
     a cell at the wrong spacing fails, whatever happened).
  3. The anchor is a game event: the frame the defender leaves the lying state (his get-up or
     roll starts). The game timer's parity is set there, so the same side moves first on frame 4
     every run. His frame 1 comes his get-up's length later (30 for most), so every input has to
     fit in that: a setup that needs more lead (a plain jump-in, about 46 frames) is manual.
  4. speed_rate is pinned to 0, so each vblank is one game frame; an input shows 2 frames on.
  5. Both points and Psylocke are logged; the checks find frame 1 and compare what happened with
     the cell's verdict and frame.

Cells that can't be played are listed as manual: Psylocke calling herself, a move the data
lacks, a medium (only a chain gives one), a reversal whose input isn't a plain motion, a setup
that needs more lead than the get-up gives.

Spacings the explorer only draws (tri-jumps, the dash and jump over) are marked
CALIBRATE, as in test_wakeup.py.

Run a few, e.g.:  run.py -k "wakeup_all::att storm: sg"   or   -k "wakeup_all::def zangief"
"""
import os
import json
import re
from pathlib import Path

from dsl import manual, test, VS, slot_base, read_expr

HERE = Path(__file__).resolve().parent
WAKE = HERE / 'wakeup'

PSY_IN = float(os.environ.get('ALLCHARS_PSY_IN', '30'))   # setup(): the Psylocke cells' defender, nearer
DEF, ATT, PSY = 0, 1, 3               # slots: side 1 point (wakes up), side 2 point, side 2's 2nd
SPEED_RATE = VS + 0x30
U = 5 / 3                             # game x units per sprite dot (box units are dots)

R1, GUARD_BACK = 0x005, 0x1DD
ACT_GET_UP, ACT_NML, ACT_SPECIAL, ACT_DOWN, ACT_AIR_DASH, ACT_ESCAPE = 0x11, 0x14, 0x15, 0x17, 0x1A, 0x1B
PL_CAUGHT, PL_DAMAGE = 2, 3

LAG = 2                               # an input shows in the game 2 frames on (test_wakeup.py, measured)
WINDOW = 70
THROW_WINDOW = int(os.environ.get("THROW_WINDOW", 120))   # long enough for the throw's damage (env: measuring runs)
# Blackheart's throw holds the defender and lifts him (about 200 units up by frame 110); its 16 damage comes on
# frame 129 and he lands on 148 (measured, 'sg vs thr4'); the thrower's, as attacker or defender
THROW_WINDOW_ATT = {'blackheart': 160}
LOG_END = 200                         # observe() reads this far past frame 1 (a follow-up lengthens the test)
LOG_END_UP = 330                      # the same for an "up, then a move" row: the longest hypers end past 250
ACT_GUARD = 0x12
# measured: inputs timed from the anchor's vblank land a frame late (meaty hits on 2, the frame-5
# throw on 6, the jab on 5), so they go a frame sooner
ANCHOR_LATE = 1
UP_TRY = os.environ.get('UP_TRY', '')                   # the same for the "up, then a move" rows (up_punish.py); 's.LP@land': timed to meet his landing
UP_IDLE = bool(os.environ.get('UP_IDLE'))               # the attacker stands still: the first frame the move reaches him (up_measured.json, first)
BAIT_TRY = os.environ.get('BAIT_TRY', '')               # a bait's punish tried with this normal, pressed on the gainer's first free frame ('dash s.LP': out of a dash)
LOSER_GUARD = int(os.environ.get('ALLCHARS_LOSER_GUARD', '1'))     # the attacker's guard when the defender gains: 1 crouch, 4 stand
ANCHOR_TIMER = int(os.environ.get('ANCHOR_TIMER', '0x10001'), 0)               # written to game_timer0 on the anchor: its parity sets the move order
GAME_TIMER = 0x8C26825C               # SystemWork.game_timer0: its parity picks which side moves first
LANDED = -24                          # test_wakeup.py's setups start their inputs here, a frame after Magneto lands (-25 vs Ryu, measured)
THR = 4                               # the first throwable frame: the knockdown on an even game_timer0 has the defender's side move first then (allchars.ts THR)
FILL = ['storm', 'sentinel', 'cable', 'ken', 'akuma']


def team(*names):
    """Three distinct characters, the ones given first."""
    t = list(dict.fromkeys(names))
    for f in FILL:
        if len(t) == 3:
            break
        if f not in t:
            t.append(f)
    return '+'.join(t)


# --- inputs ------------------------------------------------------------------------
class Skip(Exception):
    """This cell can't be played: the reason."""


def press_of(m, at):
    """A normal's input landing on frame `at`: [(frame, seq)]."""
    if not m:
        raise Skip('the move is not in the data')
    inp = m.get('input')
    if not inp:
        raise Skip(f"{m['name']}: no input known")
    if inp.get('chain'):
        raise Skip(f"{m['name']} is a medium: only a chain gives it")
    st, b = inp['stick'], inp['btns']
    if st == 2:                                       # crouch first, then the button
        return [(at - 2, [(2, [], 2), (2, b, 2), (5, [], 1)])]
    return [(at, [(st, b, 2), (5, [], 1)])]


ARROWS = {'←': 4, '↙': 1, '↓': 2, '↘': 3, '→': 6, '↗': 9, '↑': 8, '↖': 7}


def motion_of(rev):
    """The reversal's command as [(numpad, [buttons], frames)], the button with the last
    direction; Skip when it isn't a plain motion and button."""
    if not rev:
        raise Skip('no invincible reversal found')
    text = re.sub(r'^\s*\[[←↙↓↘→↗↑↖]\]', '', rev['input'])      # a charge: held through the knockdown (charge_of)
    text = re.sub(r'\s*\(.*\)\s*$', '', text)                     # "(also in the air)"
    two = re.fullmatch(r'\s*2([PK])\s*', text)                     # two buttons together (Zangief's Double Lariat)
    if two:
        return [(5, ['LP', 'HP'] if two.group(1) == 'P' else ['LK', 'HK'], 2)], 5
    m = re.fullmatch(r'\s*([←↙↓↘→↗↑↖ ]+)\s*\+\s*(2?)([PK])\s*', text)
    if not m:
        raise Skip(f'reversal input "{text}" is not a plain motion')
    dirs = [ARROWS[c] for c in m.group(1) if c in ARROWS]
    heavy = bool(re.search(r'\(H\b', rev['name']))
    if m.group(2):
        btns = ['LP', 'HP'] if m.group(3) == 'P' else ['LK', 'HK']
    else:
        btns = [('H' if heavy else 'L') + m.group(3)]
    seq = [(d, [], 2) for d in dirs[:-1]] + [(dirs[-1], btns, 2)]
    return seq, dirs[-1]


def charge_of(rev):
    """A charge reversal's held direction (numpad), else None. The charge counts during the
    knockdown (pl_wait_com_ck runs com_tame_hold every frame), and its last step reads the button
    as held (com_tame_sw, pl_sw_new), so the button is held with the last direction too."""
    m = re.match(r'\s*\[([←↙↓↘→↗↑↖])\]', rev['input']) if rev else None
    return ARROWS[m.group(1)] if m else None


# The tri-jumps per 8-way air dasher: (gap in dots, super jump frame, its direction, air dash frame,
# its direction, the press). Magneto's are test_wakeup.py's, measured: tjf a super jump straight up
# on -17, the dash down-forward on -7, j.LK on -2; tjx a super jump forward on LANDED, the dash on
# -10 (74 dots: from 105 Magneto and Storm are still 23.7 units in front on frame 0; from 70, 34.6
# behind and the j.HK whiffs). Calibrated on the frame-0 spacing and the air attack's height, per
# character:
# - Storm: Magneto's fit.
# - Dhalsim, Blackheart: tjx from 64 and 62 dots (31 and 37 units behind on frame 0; from 74, 15 and 21).
# - Doom, Iron Man, War Machine: from Magneto's tjf the j.LK was still 117 units up on frame 1 (their
#   dash down-forward is slow); a super jump on -24 and the dash on -14 (the earliest it comes out:
#   10 frames into the super jump; sooner, LP+HP is an air normal) puts it on 1. Their forward dash
#   barely moves them: from 50 dots they are still 43-53 units in front on frame 0, so no cross-up.
# - tje (empty tri-jump, the low on landing): the dash comes out 10 frames into the super jump at the
#   earliest. Magneto's lasts 23 frames whatever height it starts from, skimming 16 dots up, then he
#   falls for 10 more: from his first free frame he lands on frame 19 (test_wakeup.py's measurement).
#   Storm's lands about frame 9 from hers. Neither can land by frame 4 (n/a in the matrix). The other
#   8-way dashers are free 30-70 frames before the get-up: their timing isn't measured yet.
TRI_JUMP = {
    # Magneto's tri-jumps are meaties on frame 1: tjx's j.HK (startup 7) on -5, active from frame 1; tjf's
    # ↓+LK (TRI_DLK) 2 frames after the dash. Per defender the whole jump comes sooner (TRI_K) so that he
    # is low enough on frame 1 for the box to meet the crouch
    'magneto': {'tjf': (150, -17, 8, -7, 3, -2), 'tjx': (74, LANDED, 9, -10, 3, -5), 'tje': None},
    'dhalsim': {'tjx': (64, LANDED, 9, -10, 3, -6)},
    'blackheart': {'tjx': (62, LANDED, 9, -10, 3, -6)},
    'doom': {'tjf': (150, LANDED, 8, -14, 3, -2), 'tjx': None},
    'iron_man': {'tjf': (150, LANDED, 8, -14, 3, -2), 'tjx': None},
    'war_machine': {'tjf': (150, LANDED, 8, -14, 3, -2), 'tjx': None},
}
# dashpsy: (gap in dots at the anchor, A1, jump forward, air dash forward). test_wakeup.py's frames
# (-26, -22, -8) start from wherever its slam leaves Magneto, so its gap isn't used there; from this
# harness's placing, the dash on -10 from 110 dots puts him 86 units behind on frame 0 (test_wakeup.py's
# 86.5) for 24 defenders, and from 130 dots for the 11 with longer bodies (grid of gap 110-158 x dash
# -10..-6, 'sg vs dashpsy' per defender). Thanos fits neither: 87 behind from 110, his cell still fails
DASHPSY_RYU = (110, -26, LANDED + 2, -10)
DASHPSY_DEF = {d: (130, -26, LANDED + 2, -10) for d in (
    'anakaris', 'cable', 'captain_america', 'guile', 'marrow', 'ruby_heart', 'sabretooth', 'shuma_gorath',
    'silver_samurai', 'storm', 'tron')}
# per attacker (vs Ryu). Blackheart's air dash doesn't come out until 12 frames after the jump input (on -12 after a
# jump on -22 he stays 40 units in front); the jump on -24 with the dash on -12 puts him 88 units behind on frame 0
# (measured: dash -8 / -10 / -12 / -13 from jumps on -22 to -24; the gap at the anchor changes nothing)
DASHPSY_ATT = {'blackheart': (110, -26, LANDED, -12)}
# Magneto's tri-jumps calibrated per defender (the same tuple; test_wakeup.py's fit Ryu's body). The cross-up from
# 74 dots with the j.HK on -5 meets these crouching guards late or not at all (Iron Man and War Machine on 4,
# Colossus on 2, Cyclops and Dhalsim never: the dash carries Magneto 33-43 dots behind them by frame 0); the j.HK a
# frame sooner, from further, meets each on frame 1 (measured: gap 64-104 x press -5..-7, 'cg vs tjx'; Cyclops: 89
# hits on 2, 99 is past the spacing check; Dhalsim: 84 touches nothing)
TRI_DEF = {'iron_man': {'tjx': (74, LANDED, 9, -10, 3, -6)}, 'war_machine': {'tjx': (74, LANDED, 9, -10, 3, -6)},
           'dhalsim': {'tjx': (89, LANDED, 9, -10, 3, -6)}, 'cyclops': {'tjx': (94, LANDED, 9, -10, 3, -6)},
           'colossus': {'tjx': (104, LANDED, 9, -10, 3, -6)}}
TRI_DLK = 2                           # Magneto's tjf: ↓+LK this many frames after the air dash
# Magneto's tri-jumps per defender, never per option: the whole jump that many frames sooner, so the box meets
# the crouching guard on frame 1 (measured: 'cg vs tjf' and 'cg vs tjx' per defender, TRI_K 0-3). Timed for
# Ryu, the ↓+LK meets every crouching guard on frame 1 but Servbot's (42 dots: on 2); the j.HK on -5 meets
# every crouching guard on 1 that it reaches at all. 3 frames sooner, Magneto has landed by frame 1
TRI_K = {'tjf': {'servbot': 1}, 'tjx': {}}
TRI_WHY = {'tje': "the empty tri-jump can't land by frame 4 after a sweep: the air dash comes out 10 frames into the super jump at the earliest and lasts 23 frames (Magneto lands on frame 19, Storm about 9)",
           'tjx': "this character's forward air dash barely moves him: no spacing the push boxes allow ends behind the defender"}


def attacker_events(a, c, pair):
    """-> (gap in dots at the anchor, [(frame, port, op, ...)]) for setup a by character c."""
    mv = c['moves']
    ev = lambda lst: [(f, 2, 'seq', s) for f, s in lst]
    gap = lambda g: g if g is not None else None
    if a == 'meaty':
        return gap(pair['gLow']), ev(press_of(mv['low'], 2 - mv['low']['startup'] if mv['low'] else 1))
    if a == 'shk':
        return gap(pair['gShk']), ev(press_of(mv['sHK'], 2 - mv['sHK']['startup'] if mv['sHK'] else 1))
    if a == 'crhp':
        return gap(pair['gCrhp']), ev(press_of(mv['crHP'], 2 - mv['crHP']['startup'] if mv['crHP'] else 1))
    if a == 'slp':
        return gap(pair['gSlp']), ev(press_of(mv['sLP'], 2 - mv['sLP']['startup'] if mv['sLP'] else 1))
    if a == 'late':
        return gap(pair['gLow']), ev(press_of(mv['low'], 5))
    if a == 'ovh':
        return gap(pair['gOvh']), ev(press_of(mv['ovh'], 2 - mv['ovh']['startup'] if mv['ovh'] else 1))
    if a == 'ioh':
        # CALIBRATE: a straight-up jump whose air normal is pressed on its first frame in the air,
        # so that it is active on frame 1 (the matrix's height assumes that press frame)
        io = mv['ioh']
        if not io:
            raise Skip('no instant overhead in the data')
        up = 2 - c['preJump'] - io['airFrame']
        return gap(pair['gIoh']), [(up, 2, 'seq', [(8, [], 2), (5, [], 1)])] + ev(press_of(io, up + c['preJump']))
    if a in ('tjf', 'tjx', 'tje'):
        # the cross-up is the game test's tri-jump with j.HK (allchars.ts), j.LK without one
        jlk = (mv.get('jHK') or mv['jLK']) if a == 'tjx' else mv['jLK']
        if a != 'tje' and not jlk:
            raise Skip('no j.LK in the data')
        land = [] if a != 'tje' else press_of(mv['low'], 4)
        hit = [] if a == 'tje' else press_of(jlk, 2 - jlk['startup'])
        if c['airDash'] == '8way':
            # test_wakeup.py's tri-jumps, measured for Magneto (CALIBRATE for the other 8-way
            # dashers: the spacing check fails loudly where they don't fit). tjf: a super jump
            # straight up on -17, the air dash down-forward on -7, j.LK on -2. tjx: a super jump
            # forward on LANDED, the dash on -10, j.HK on -6 (active and reaching back as he passes).
            ad = lambda f, d=3: (f, 2, 'seq', [(d, ['LP', 'HP'], 2), (5, [], 1)])
            sj = lambda f, d: (f, 2, 'seq', [(2, [], 2), (d, [], 3), (5, [], 1)])
            press = lambda f, m: (f, 2, 'seq', [(m['input']['stick'] if m['input']['stick'] != 2 else 5, m['input']['btns'], 2), (5, [], 1)])
            # (gap, super jump frame, its direction, air dash frame, its direction, the attack's or the
            # landing low's frame): TRI_JUMP per character, Magneto's by default; TRI_OVR (JSON, the
            # same keys) overrides for calibration runs
            t = dict(TRI_JUMP['magneto'])
            t.update(TRI_JUMP.get(c['slug'], {}))
            if c['slug'] == 'magneto':
                t.update(TRI_DEF.get(pair.get('de'), {}))
            t.update(json.loads(os.environ.get('TRI_OVR') or '{}'))
            if t.get(a) is None:
                if a == 'tje' and c['slug'] not in ('magneto', 'storm', 'dhalsim', 'doom', 'iron_man', 'war_machine'):
                    # measured unlandable for Magneto, Storm, Dhalsim, Doom, Iron Man and War Machine (n/a in
                    # the matrix, allchars.ts TJE_NO_LAND); the others
                    # are free 30-70 frames before the get-up, so an earlier super jump may land
                    raise Skip(f"the empty tri-jump isn't timed for {c['name']} yet: it needs his own super "
                               f"jump and air dash frames so the landing comes on frame 4 (CALIBRATE)")
                raise Skip(TRI_WHY[a])
            g, sjf, sjd, adf, add, pf = t[a]
            k = (TRI_K.get(a, {}).get(pair.get('de'), 0) if c['slug'] == 'magneto' else 0)
            if os.environ.get('TRI_K') and c['slug'] == 'magneto':
                k = int(os.environ['TRI_K'])          # calibration runs
            if c['slug'] == 'magneto' and a == 'tjf':
                # ↓+LK, not j.LK: Jump LK with ↓ held plays its own animation (move_sequences.js MVC2_NORMALS
                # 2/1/0 "↓": group 12/3, hit record 18), its box 47-69 dots above his feet against the
                # j.LK's 70-94, pressed 2 frames after the air dash down-forward
                pf = adf + TRI_DLK
                sjf, adf, pf = sjf - k, adf - k, pf - k
                return g, [sj(sjf, sjd), ad(adf, add), (pf, 2, 'seq', [(2, ['LK'], 2), (5, [], 1)])]
            sjf, adf, pf = sjf - k, adf - k, pf - k
            if a == 'tje':
                return g, [sj(sjf, sjd), ad(adf, add)] + ev(press_of(mv['low'], pf) if mv['low'] else [])
            return g, [sj(sjf, sjd), ad(adf, add), press(pf, jlk)]
        # a plain forward jump that comes down on frame 4 starts its whole length before
        g = {'tjf': 110, 'tjx': 70, 'tje': 110}[a]
        js = 4 - c['jumpTotal']
        return g, [(js, 2, 'seq', [(9, [], 3), (5, [], 1)])] + ev(hit + land)
    if a in ('thr4', 'thr1'):
        if pair['thrA'] is None:
            raise Skip('no throw-reach box')
        # test_wakeup.py's: he walks in from where he stands and keeps walking into the press, so a
        # defender who walks back (holding ←) is still in reach (standing still, Magneto's and Ken's
        # throws miss a backing-off Ryu and come out as the s.HP). The button is his throw's (Cable: HK)
        f = THR if a == 'thr4' else 1
        btn = c.get('throwBtn') or 'HP'
        # placed 4 dots outside where the bodies touch (the pair's thrA, allchars.ts pairOf): the walk in
        # closes it, and the spacing check allows up to the placing
        return round(pair['thrA']) + 4, [(LANDED, 2, 'hold', 6), (f, 2, 'seq', [(6, [btn], 2), (5, [], 1)])]
    if a == 'bait':
        return 70, [(-5, 2, 'hold', 4), (60, 2, 'release')]
    if a == 'psy':
        # test_wakeup.py's: A1 on -26, the blade hits on frame 2 (the matrix's). From the ground too:
        # called on -25 it hits on 3, 28 frames from the call. Then ← from -24 to 40: he walks back out
        # of reach, as in test_wakeup.py (264 units from Ryu on frame 0 there); a follow-up cuts it.
        # Placed at 150 dots (250 units) when he calls her: Psylocke comes in where he stands, and from
        # 263 her blade doesn't reach. The walk back then takes him to about test_wakeup.py's 264 on
        # frame 0 (SPACE_RULE 'back': only the defender is placed again there)
        return 150, [(-26, 2, 'seq', [(5, ['A1'], 2)]), (-24, 2, 'hold', 4), (40, 2, 'release')]
    if a == 'dashpsy':
        # test_wakeup.py's: Psylocke as he lands, a jump forward and an air dash forward over the
        # defender (a plain jump alone stays 238 units in front). The cell is drawn for the 8-way air
        # dashers only. The other dashers' timings differ from Magneto's: DASHPSY_ATT for those measured.
        # (gap, A1 frame, jump frame, air dash frame): DASHPSY_RYU by default, per defender in
        # DASHPSY_DEF (Magneto as the attacker), DASHPSY_OVR (JSON list) for calibration runs
        g, a1, jf, df = (DASHPSY_DEF.get(pair.get('de'), DASHPSY_RYU) if c['slug'] == 'magneto'
                         else DASHPSY_ATT.get(c['slug'], DASHPSY_RYU))
        g, a1, jf, df = json.loads(os.environ['DASHPSY_OVR']) if os.environ.get('DASHPSY_OVR') else (g, a1, jf, df)
        return g, [(a1, 2, 'seq', [(5, ['A1'], 2)]), (jf, 2, 'seq', [(9, [], 3), (5, [], 1)]),
                   (df, 2, 'seq', [(6, ['LP', 'HP'], 2), (5, [], 1)])]
    raise KeyError(a)


UP = {f"{s}|{r['id']}": r for s, l in json.loads((HERE.parents[1] / 'web/src/design/truelow.json').read_text(encoding='utf-8'))['rows'].items() for r in l}
SPECIAL_ACTS = (21, 28, 29, 30)       # a special, a tag, a hyper, a command throw through the normal throw's check


def up_row(slug, d):
    """An "up on frame 1, then a move on frame 2" row (web/src/design/truelow.json, tools/true_low.py), else None:
    its inputs as [frame, stick, buttons], each held until the next, and what is held through the knockdown."""
    return UP[f'{slug}|{d}'] if d.startswith('up_') else None


def defender_events(d, c, tr=False):
    """-> [(frame, port, op, ...)]; the roll is entered during the knockdown."""
    held = {'sg': 4, 'cg': 1, 'xg': 6, 'ub': 7, 'nj': 8, 'fj': 9}
    if d in held:
        return [(-10, 1, 'hold', held[d]), (WINDOW, 1, 'release')]
    if d == 'tech':
        # the shared definition (test_wakeup.py, the explorer): → held and HP mashed from frame 5 to 29
        # (the latest throw in the matrix is on 5, and a break registers by 27), then ← to guard
        return ([(-10, 1, 'hold', 6)] + [(f, 1, 'seq', [(6, ['HP'], 1)]) for f in range(5, 30, 2)]
                + [(30, 1, 'hold', 4), (WINDOW, 1, 'release')])
    if d == 'pb':
        # from frame 3: a press on frame 1 is lost without the assist's call, and with it is a back dash, which can't guard
        return [(-10, 1, 'hold', 1)] + [(f, 1, 'seq', [(1, ['LP', 'HP'], 1)]) for f in range(3, 30, 2)] + [(WINDOW, 1, 'release')]
    if d == 'srk':
        if not c['reversal']:
            # nothing invincible to try: the matrix says what a refused special leaves him
            # in, so any motion will do (→↓↘ + LP, ending crouched). With True Reversals on, a
            # special on that motion comes out on frame 1 instead; the cell then shows what it does
            seq, last = [(6, [], 2), (2, [], 2), (3, ['LP'], 2)], 3
        else:
            seq, last = motion_of(c['reversal'])
        start = -4 - 2 * (len(seq) - 1)              # the button on frames -4 and -3
        if len(seq) == 1:
            # two buttons together (Zangief's Double Lariat): no motion to buffer, and a press during
            # the get-up is lost; one that reaches the game on frame 1 itself comes out then
            # (measured: pressed for -2 or 0 he stood on 1; for 1, the Lariat on 1)
            start = 1
        if charge_of(c['reversal']):
            # ↓ held since the knockdown (setup): let go, then ↑ with the button, both held
            return [(start - 1, 1, 'release'), (start, 1, 'hold', last, *seq[-1][1]), (WINDOW, 1, 'release')]
        return [(start, 1, 'seq', seq), (-2, 1, 'hold', last), (WINDOW, 1, 'release')]
    if d == 'mash':
        jab = c['moves']['crLP']
        if not jab:
            raise Skip('no cr.LP in the data')
        # test_wakeup.py's: LP every other frame from -4 to 30, crouched (a press on frame 1 itself is
        # lost: still the get-up). One sequence, so it runs on under a follow-up (act_out leaves the
        # loser's inputs alone)
        return [(-10, 1, 'hold', 2), (-4, 1, 'seq', [(2, ['LP'], 1), (2, [], 1)] * 18), (WINDOW, 1, 'release')]
    if d == 'tag':
        # LP+LK once: on 2, the earliest that counts, or on exactly frame 1 with True Reversals (test_wakeup_tag.py)
        return [(1 if tr else 2, 1, 'seq', [(5, ['LP', 'LK'], 1), (5, [], 1)])]
    if d == 'roll':
        return []
    if d.startswith('up_'):
        return [(f, 1, 'hold', st, *b) for f, st, b in up_row(c['slug'], d)['steps']]
    raise KeyError(d)


# --- the script ---------------------------------------------------------------------
def pt(s, slot, off, typ='u8'):
    return s.c[slot].field(off, typ)


def sent_at(e, cal):
    # when emit() sends the event: an input LAG frames ahead of its frame (send_at), a place on its own frame
    return max(0, send_at(e[0], cal) + (LAG if e[2] == 'place' else 0))   # a poke acts at once


def emit(s, events, cal, window=WINDOW):
    cur = 0
    # in the order they are sent, then by frame: in frame order alone, a place on frame f held back an
    # input for frame f+1, sent before it (the push-block mash's frame-1 press came on 2 after the frame-0 place)
    for e in sorted(events, key=lambda e: (sent_at(e, cal), e[0])):
        f, port, op, *rest = e
        t = sent_at(e, cal)
        if t > cur:
            s.wait(t - cur)
            cur = t
        pad = s.p1 if port == 1 else s.p2
        if op == 'seq':
            pad.seq(rest[0], wait=False)
        elif op == 'hold':
            pad.hold(rest[0], *rest[1:])
        elif op == 'guard':
            # the losing side's guard: back is away from the other point on every frame, so it still
            # blocks after a cross-over (dsl Pad.hold track=True)
            pad.hold(rest[0], track=True)
        elif op == 'release':
            pad.release()
        elif op == 'place':
            s.place(*rest)
        elif op == 'place_def':
            # the defender alone, stopped: the attacker's walk back goes on
            s.poke_f(s.pt_addr(DEF, 0x34), rest[0])
            s.poke_f(s.pt_addr(DEF, 0x5C), 0.0)
    if window is None:                    # the early inputs only: the anchor comes next
        return
    end = cal + window
    if end > cur:
        s.wait(end - cur)


_AHEAD = HERE / 'wakeup_ahead.json'
BAITS = json.loads((HERE / 'bait_punish.json').read_text(encoding='utf-8')) if (HERE / 'bait_punish.json').exists() else {}     # bait_punish.py: Magneto's best punish after each shimmy (null: none, the s.LP is tried)
UP_OPEN = json.loads((HERE / 'up_punish.json').read_text(encoding='utf-8')) if (HERE / 'up_punish.json').exists() else {}
AHEAD = json.loads(_AHEAD.read_text(encoding='utf-8'))['cells'] if _AHEAD.exists() else {}


def follow_up(cell, att, de, tables, title=None):
    """The cell's gain acted out: (gainer, first frame, plan), or None. The standing rule: when a side
    gains, it follows up, and the hit has to land and do damage; where nothing can land, the cell is
    even (the matrix is then wrong, and this says so). The pick is the runner's (act_out, s.punish),
    from every plain normal in the gainer's data (tables: wakeup_all.ts punishTable). Gains covered:
    - punish (the attacker blocked a move he can punish), by the matrix's frame: the loser is in
      his move's recovery, so the reach is into that pose (the stepping punch's, the reversal's);
    - a standing block, then the low (allchars.ts thenLow): the guard is held, so no deadline;
    - the bait's jab mash: no deadline, but the jabber guards once his jab is over (act_out), so only a hit
      inside its recovery lands;
    - esc (the defender's jump clears an attacker who isn't free before the landing)."""
    ev = cell['ev']
    if ev['k'] == 'punish' and cell['side'] == 'M':
        mash_bait = cell['a'] == 'bait' and cell['d'] == 'mash'
        pose = None if mash_bait else 'step' if cell['d'] == 'tech' else 'rev' if cell['d'] == 'srk' else None
        # 'from': a whiffed move's punish starts once it is past (allchars.ts MEASURED), else 4 after the block
        start = ev.get('from') or (ev.get('blocked') or 1) + 4
        return 'M', start, {'port': 2, 'side': ATT, 'other': DEF, 'table': tables['M'],
                                                   'pose': pose, 'by': None if mash_bait else ev['at'] + 3, 'bait': cell['a'] == 'bait' and (BAIT_TRY or (BAITS.get(f"{de['slug']}|{cell['d']}|{int(cell['tr'])}") or {}).get('move', 's.LP')
                                                                                    if att['slug'] == 'magneto' else 'pick')}
    if cell['d'].startswith('up_'):
        # what Magneto's punish does after he blocks the move, or it misses: up_punish.py (its tries, then the one that hits)
        o = UP_OPEN.get(f"{de['slug']}|{cell['a']}|{cell['d']}") if att['slug'] == 'magneto' else None
        mv = UP_TRY or (o or {}).get('move')
        if not o or not mv:
            return None
        return 'M', o['start'], {'port': 2, 'side': ATT, 'other': DEF, 'table': tables['M'], 'pose': None, 'by': None, 'bait': mv.split('@')[0],
                                 'hold': o['hold'], 'land': o.get('land') if mv.endswith('@land') else None}
    if ev['k'] == 'blk' and ev.get('then') and cell['side'] == 'M':
        lo = att['moves'].get('low')
        if not lo:
            return None
        start = 3 if cell['a'] == 'psy' else ev['then'] - lo['startup'] - 2
        return 'M', start, {'port': 2, 'side': ATT, 'other': DEF, 'table': tables['M'], 'pose': None, 'by': None}
    if ev['k'] == 'esc' and cell['side'] == 'R':
        return 'R', 6, {'port': 1, 'side': DEF, 'other': ATT, 'table': tables['R'], 'pose': None, 'by': WINDOW}
    ah = AHEAD.get(title)
    if ah:
        # a side free first that nothing acted out (wakeup_ahead.py, from an earlier run): it tries to
        # punish from its free frame, due before the other side is free; the result is recorded either
        # way (probe: the hit isn't required)
        g = ah['gainer']
        return g, max(1, ah['start'] - 1), {'port': 2 if g == 'M' else 1, 'side': ATT if g == 'M' else DEF,
                                            'other': DEF if g == 'M' else ATT, 'table': tables[g], 'pose': None,
                                            'by': ah['by'], 'probe': ah}
    return None


def free_expr(s, side):
    c = s.c[side]
    acts = ' or '.join(f'{c.act}=={a}' for a in FREE_ACTS)
    return (f'({pt(s, side, R1)}==0 and {c.y}<=0 and ({acts} or '
            f'({c.act}=={ACT_GUARD} and {c.guard_timer}==0)))')


BEATS = {'low': ['stand'], 'overhead': ['crouch']}


def act_out(s, plan, cal):
    """The follow-up (follow_up), chosen at run time by the runner's s.punish (README: "Choosing the
    follow-up at run time"). The gainer guards through his own guard stun (← only that long: held on
    it is a proximity guard that walks him away, Magneto from 124 to 269 units behind Ryu's stepping
    punch), then lets go. The step runs on the frame his guard timer reads LAG - 1, or when he is free
    if he wasn't guarding: a press then reaches the game on his first frame that can start a move (the
    timer reads 0 on the first frame he can guard, but a press on it starts nothing: Magneto's s.LP
    starts on 72, timer 0 on 71). The runner takes the soonest normal in his data that reaches the
    loser's stance (or the recovery pose), gets through his guard (a low against a standing guard),
    and is active before the deadline, walking in first if it must (walk_spd_tbl). None fits: the
    quickest one, mashed. The pick is in the result ('follow.index')."""
    pad = s.p2 if plan['port'] == 2 else s.p1
    t = plan['table']
    units = lambda d: None if d is None else round(d * U, 1)
    cands = []
    for m in t['normals']:
        st = 1 if m['input']['stick'] == 2 else 5
        seq = [(st, m['input']['btns'], 1), (st, [], 1)] * 6          # mashed: the first startable frame takes it
        reach = {k: units(v) for k, v in m['reach'].items() if v is not None}
        if plan['pose'] and m.get(plan['pose']) is not None:
            reach['stand'] = max(reach.get('stand', 0), units(m[plan['pose']]))
        if not reach:
            continue
        c = {'name': m['name'], 'seq': seq, 'startup': m['startup'], 'reach': reach}
        if m['guard'] in BEATS:
            c['beats'] = BEATS[m['guard']]
        cands.append(c)
        cands.append({**c, 'name': m['name'] + ' (walked in)', 'approach': {'kind': 'walk', 'speed': t['walk'], 'timeout': 90}})
    plan['cands'] = cands
    side = s.c[plan['side']]
    # only the gainer lets go: the loser keeps his option's own inputs and guard (test_wakeup.py); an
    # attacker who loses to the defender's escape guards (setup)
    pad.release()
    pad.hold(plan.get('guard', 4))        # (standing, or as he guarded in the first pass: test_pair_att.py)
    now = f'(VBL() - MARKS.anchor - {cal} + 1 + {ANCHOR_LATE})'     # the frame, as the matrix counts
    if plan.get('hold'):
        s.until(f"{now} >= {plan['hold']}", 330, "the move's last hit is blocked")
    s.until(f"{side.guard_timer}<={LAG - 1} or {free_expr(s, plan['side'])}", 150, 'the guard stun is over')
    pad.release()
    s.until(f"({side.act}=={ACT_GUARD} and {side.guard_timer}<={LAG - 1}) or {free_expr(s, plan['side'])}", 150,
            'the gainer can start a move')
    if plan.get('bait'):
        # the loser guards from here: his option's presses are over, and what he still held would have him walk or
        # crouch into the follow-up once his move is done, a lead that isn't one
        (s.p1 if plan['port'] == 2 else s.p2).hold(1)
    if plan.get('bait') not in (None, False, 'pick'):
        m = next(m for m in t['normals'] if m['name'] == plan['bait'].removeprefix('dash '))
        st = 1 if m['input']['stick'] == 2 else 5
        seq = [(st, m['input']['btns'], 1), (st, [], 1)] * 12
        if plan['bait'].startswith('dash '):
            seq = [(6, [], 1), (5, [], 1), (6, [], plan.get('dash', 7))] + seq
        if plan.get('land'):
            # its first active frame just after he lands
            lead = m['startup'] + (2 + plan.get('dash', 7) if plan['bait'].startswith('dash ') else 0)
            s.until(f"{now} >= {plan['land'] + 1 - lead + 1 - LAG}", 330, 'he comes down')
        cands = [{'name': plan['bait'], 'seq': seq, 'startup': m['startup'], 'reach': 9999.0}]
    left = None if plan['by'] is None else f"{plan['by']} - {now}"
    if plan['pose'] == 'rev':
        # a blocked or missed reversal that leaves the ground is rising or falling long after the
        # gainer is free, and a press then hits nothing (Magneto's s.LP under Akuma's Shoryuken; Ryu's
        # is airborne from 19 and free on 66). So: once he has been in the air, wait for
        # the landing, with no deadline after it (the landing recovery can't guard); a reversal that
        # stays on the ground waits for the matrix's last frames instead. AIR_SEEN is a Lua global,
        # cleared here, set by the second expression the first frame he is off the ground.
        y = s.c[plan['other']].y
        s.until('(function() AIR_SEEN = nil; return true end)()', 2, 'clear')
        s.until(f"(function() if {y} > 0 then AIR_SEEN = true end; "
                f"if AIR_SEEN then return {y} <= 0 end; return {now} >= {plan['by'] - 8} end)()", 200,
                "the reversal's landing or last frames")
        left = f"(AIR_SEEN and 99 or ({left}))"
    if plan.get('bait') not in (None, False, 'pick'):
        left = None
    quick = min(t['normals'], key=lambda m: m['startup']) if t['normals'] else None

    def fallback(f):
        if quick:
            st = 1 if quick['input']['stick'] == 2 else 5
            (f.p2 if plan['port'] == 2 else f.p1).seq([(st, quick['input']['btns'], 1), (st, [], 1)] * 30, wait=False)
    s.punish(pad, cands, left, fallback=fallback, name='follow', lag=LAG, wait=False)
    # the follow-up ends at the press that hits (test_wakeup.py: the mash's later presses
    # chained more hits): on the loser's hit, or 100 frames on, the gainer crouch-guards instead
    loser = DEF if plan['port'] == 2 else ATT
    s.mark('follow')
    s.until(f"(VBL() - MARKS.follow >= 3 and {pt(s, loser, R1)} == {PL_DAMAGE}) or VBL() - MARKS.follow >= 100", 110,
            'the follow-up hits, or its time is up')
    pad.hold(1)                           # then crouch-guards, not idle (test_wakeup.py: idle, he was hit back)
    s.wait(50)
    s.wait(10)


def rise_extra(att, kd='sweep'):
    """frames the get-up after this knockdown takes beyond the usual 29 (wakeup_free.json 'rise')"""
    if att in LAUNCHER and kd != 'slam':
        # the launcher's checkpoint is saved a frame into the get-up (setup), so its anchor is a frame late
        # and frame 1 still comes 29 after it (measured: Blackheart's and Hulk's cells)
        return 0
    return (KD.get('slamRise', 30) if kd == 'slam' else KD.get('rise', {}).get(att, GET_UP)) - GET_UP


def send_at(f, cal):
    """When an input for frame f goes in: frames after the anchor (negative: before it)."""
    return cal + f - 1 - LAG - ANCHOR_LATE


# Inputs before the get-up starts (an overhead slower than the get-up: Chun-Li's, Ken's, Sakura's)
# are sent while he still lies there: the test holds his down_timer (DOWN_HOLD), which counts down
# one a frame and starts the get-up when it runs out (pl_main.c act_down), so the get-up's start is
# known in advance: `lead` frames after the frame down_timer reads `lead`. CALIBRATE: off by one?
# (the on-frame check of the overhead's hit says).
PRE_MAX = 16


def lead_ok(events, de, roll=False):
    """Every input has to be sent at most PRE_MAX frames before the anchor (the get-up's or the roll's
    first frame), while he still lies there."""
    first = min((e[0] for e in events), default=0)
    up = de['rollF']['total'] if roll else de['getUp']
    earliest = 1 + LAG + ANCHOR_LATE - up - PRE_MAX
    if first < earliest:
        raise Skip(f'needs inputs from frame {first}; the get-up ({up} frames) starts at frame {earliest - LAG}')


# The knockdown is the attacker's sweep, and the defender is then held on the floor (DOWN_HOLD) so
# the attacker has recovered before any setup starts, as after test_wakeup.py's air knockdown (the
# attacker lands on frame -24). Without it, Magneto's sliding cr.HK keeps him busy until frame -11,
# too late for the tri-jumps and assist calls (about frame -25). Other knockdowns don't fit: an s.HP
# on a jumping defender (Ryu rights himself in the air, act 15, and lands standing), a throw (the
# thrown fighter never passes through the lying and get-up states), a generic air chain (cr.HP, super
# jump, j.LK j.LK j.HP: Magneto's super jump overshoots; test_wakeup.py needs his air dash). The hold changes nothing from the get-up on: act_down (pl_main.c) keeps him
# down while down_timer (+0x1E6) is non-zero, then sets the get-up, whose 30 frames are the anchor's.
DOWN_TIMER = 0x1E6                    # PLAYER_WORK down_timer (u16), counted down each frame (pl_main.c 252)
DOWN_HOLD = 40                        # frames he is kept down from the moment he is seen lying there


# Attackers without a normal that knocks down (profiles.json: no trip, no down time): Hulk, Spiral and
# Blackheart. Their heavy normal that puts him in the air does the knockdown, with what would let him
# land on his feet held off through the fall:
#   recover_ng_flag 1: no recovery in the air (pl_dm.c), as after a launcher combo's end;
#   ukemi_flag 0: training's dummy techs the landing by itself (pl_com.c sjump_ukemi_ck,
#     Sys->dummy_air_recover; the landings in pl_dm.c then go straight to N_GET_UP);
#   down_hit_flag 0: set by any hit in the air (pl_dmg.c dm_air); act_down then zeroes the down time;
#   dm_down_time DOWN_HOLD: the hit's own sleep_time, 0 for these, copied to down_timer by act_down.
# He lands in act_down and lies there, as after a sweep; the flags are cleared on leaving act_down
# anyway (pl_act.c 1207), so the get-up is the sweep's (checked: frame 1 29 frames after the anchor).
# Tried first: a launcher, super jump and air chain (test_wakeup.py's knockdown). The attacker lands
# late from the super jump, and the slam carries him across the screen.
LAUNCHER = {'hulk': (2, 'HP'), 'spiral': (2, 'HP'), 'blackheart': (5, 'HP'),
            # his sweep doesn't knock down (NO_KNOCKDOWN): his cr.HP launches instead (measured)
            'shuma_gorath': (2, 'HP'),
            # no normal knocks down and his throw never leaves a get-up: Omega Strike (↓↘→ + HK) does,
            # from 110 units (measured, test_wakeup_probe.py 'kdtry'; the Coil didn't connect)
            'omega_red': {'name': 'Omega Strike', 'gap': 110, 'seq': [(2, [], 2), (3, [], 2), (6, ['HK'], 3), (5, [], 1)]}}


def launcher_name(slug):
    spec = LAUNCHER[slug]
    return f"{spec['name']} (untouched, no tech)" if isinstance(spec, dict) else 'launcher (untouched, no tech)'
# measured by test_wakeup_probe.py, written by wakeup_free.py: after each attacker's sweep, his free
# frame and whether the defender lies down at all (allchars.ts leaves out the setups that start before
# he is free, so the hold below fixes the spacing and timing but never gives him time)
# the sweep's spacing where the data has no hit boxes (units)
KD_GAP = {}
# sweeps that don't knock down (measured, test_wakeup_probe.py): the cells need another knockdown
NO_KNOCKDOWN = {
    'shuma_gorath': "his cr.MK (chained from cr.LK) leaves Ryu standing: no knockdown (measured)",
    'omega_red': "his cr.HK has no hit boxes in the data; in the game it misses at 60 and 160 units and at 260 hits but leaves Ryu standing, and none of cr.HP, s.HP or s.HK launches him either (they hit and he stays standing; cr.HK misses; measured)",
}
_KD = HERE / 'wakeup_free.json'
KD = json.loads(_KD.read_text(encoding='utf-8')) if _KD.exists() else {'free': {}, 'lies': {}, 'first': {}}
DOWN_HIT_FLAG = 0x1DA                 # PLAYER_WORK down_hit_flag (pl_work.h)
DM_DOWN_TIME = 0x22C                  # PLAYER_WORK dm_down_time
RECOVER_NG = 0x234                    # PLAYER_WORK recover_ng_flag
UKEMI_FLAG = 0x236                    # PLAYER_WORK ukemi_flag
GET_UP = 29                           # anchor to frame 1, measured after a sweep (Magneto, Ken, Storm vs Ryu)
HELD_DOWN = ((DOWN_HIT_FLAG, 8, 0), (DM_DOWN_TIME, 16, DOWN_HOLD), (RECOVER_NG, 8, 1), (UKEMI_FLAG, 8, 0))


def knockdown_air(s, att, natural=False):
    """natural: only the flags a match has without the training dummy's tech (no dm_down_time: he lies
    as long as the game makes him), for test_wakeup_probe.py"""
    spec = LAUNCHER[att['slug']]
    if isinstance(spec, dict):
        gap, seq = spec['gap'], spec['seq']
    else:
        (st, b), gap = spec, 100
        seq = [(st, [], 2), (st, [b], 3), (5, [], 1)]
    # started near the right wall, so that Spiral's knock-back (about 400 units) still ends mid-screen,
    # where the placing at the anchor holds (moved a step at a time: the camera follows the points)
    for x in range(0, 451, 50):
        s.place(x - gap / 2, x + gap / 2)
        s.wait(4)
    s.wait(20)
    for off, size, v in HELD_DOWN:
        if not (natural and off == DM_DOWN_TIME):
            s.pin(slot_base(DEF) + off, size, v)
    s.p2.seq(seq)
    s.until(f'{pt(s, DEF, R1)}=={PL_DAMAGE}', 40, 'the launcher hits')


# Magneto's air-combo slam, as test_wakeup.py knocks Ryu down (copied: that file is the Magneto vs Ryu
# tests'): cr.HP launches, up-forward follows him up, j.LK, an air dash forward, j.LP, then j.HP chained
# slams him to the floor. COMBO_Y: the height before j.LK (60 and 120 work, 90 doesn't); COMBO_DASH:
# frames into the air dash before j.LP. It gives a later knockdown than his sweep (the setups that start
# before he is free after the sweep: the cross-up, the Psylocke calls).
COMBO_Y, COMBO_DASH = 60, 1


SLAM_X = int(os.environ.get('SLAM_X', 450))


def knockdown_slam(s):
    m_act = s.c[ATT].act
    # within the cr.HP's reach (test_wakeup.py: Ryu walks in to 70), started near the right wall: the
    # combo carries them about 500 units left, and from the middle it ended in the left corner, where
    # the screen's edges undid the placing at the anchor (Magneto ended behind Cable).
    # Moved a step at a time: the camera follows the points.
    for x in range(0, SLAM_X + 1, 50):
        s.place(x - 35, x + 35)
        s.wait(4)
    s.wait(10)
    s.until(f'u32({GAME_TIMER:#x}) % 2 == 0', 5, 'the move order')
    s.p2.seq([(2, [], 2), (2, ['HP'], 3), (5, [], 1)])
    s.until(f'{pt(s, DEF, R1)}=={PL_DAMAGE}', 30, 'cr.HP launches him')
    s.p2.hold(9)                         # held through the hit-stop until he leaves the ground
    s.until(f'{s.c[ATT].y}>{COMBO_Y}', 60, 'Magneto follows him up')
    s.p2.hold(2)
    s.p2.seq([(2, ['LK'], 2), (2, [], 1)])
    s.until(f'{m_act}~={ACT_NML}', 60, 'j.LK over')
    s.p2.seq([(6, ['LP', 'HP'], 2), (6, [], 1)])
    s.until(f'{m_act}=={ACT_AIR_DASH}', 30, 'air dash')
    s.wait(COMBO_DASH)
    s.p2.release()
    s.p2.seq([(5, ['LP'], 2), (5, [], 3)] + [(5, ['HP'], 1), (5, [], 1)] * 8)
    if hasattr(s, 'checkpoint'):
        s.checkpoint()


def knockdown(s, att):
    if att['slug'] in LAUNCHER:
        # as a match has it: no tech on landing, and he lies as long as the game makes him (none: he
        # rises 12 frames after landing; measured, test_wakeup_probe.py 'launch')
        return knockdown_air(s, att, natural=True)
    """The attacker's knockdown normal, on a defender who has walked in; the game is saved as it
    connects, so this plays once a session per pair."""
    sweep = att['moves']['sweep']
    # within its reach (wide characters' push boxes keep them further apart than 60)
    # (placed, not walked: Sentinel's walk stalls 387 units out, close_in gives up)
    g = min(130, (sweep['reach'] + 20) * U) if sweep.get('reach') else 100
    g = KD_GAP.get(att['slug'], g) if not os.environ.get('KD_GAP') else float(os.environ['KD_GAP'])
    s.place(-g / 2, g / 2)
    s.wait(10)
    st, b = sweep['input']['stick'], sweep['input']['btns']
    # pl_list_set moves side game_timer0 & 1 first, and the order swaps every frame: line it up
    # so the knockdown (and every same-frame race after it, a throw on frame 4) always gets the
    # same order (test_wakeup.py does the same)
    s.until(f'u32({GAME_TIMER:#x}) % 2 == 0', 5, 'the move order')
    if sweep['input'].get('chain'):                  # a medium: the light, then the light again
        # tapped again every 4 frames: a press during the light's hitstop is lost (Storm's cr.MK
        # never came out from one second tap)
        s.p2.seq([(st, [], 2), (st, b, 2)] + [(st, [], 2), (st, b, 2)] * 5 + [(5, [], 1)])
    else:
        s.p2.seq([(st, [], 2), (st, b, 3), (5, [], 1)])
    s.until(f'{pt(s, DEF, R1)}=={PL_DAMAGE}', 40, 'the knockdown connects')
    # the save lands 2-18 frames after this step: only game events follow it
    if hasattr(s, 'checkpoint'):
        s.checkpoint()


def setup(s, a, d, att, de, pair, tr=False, follow=None, window=WINDOW, kd='sweep'):
    gap, a_ev = attacker_events(a, att, pair)
    if UP_IDLE and d.startswith('up_'):
        a_ev = []
    d_ev = defender_events(d, de, tr)
    up_mv = up_row(de['slug'], d)
    if a == 'tjf' and (d == 'srk' or up_mv) and a_ev:
        # after the j.LK he guards as he comes down: a reversal that goes through it reaches him after he
        # lands (allchars.ts TJF_LAND), and he blocks it (measured: Cammy's, Guile's, Spider-Man's)
        a_ev = a_ev + [(1, 2, 'guard', 1)]
    full = {2: a_ev, 1: d_ev}             # each side's option whole, before the follow-up cuts it
    if follow:
        # the cell's own inputs stop where the follow-up takes over (act_out lets go of both sticks)
        start = follow[1]
        a_ev = [e for e in a_ev if e[0] < start]
        d_ev = [e for e in d_ev if e[0] < start]
        if follow[2].get('probe'):
            # the side behind crouch-guards from there (his option's own inputs are over by then)
            if follow[0] == 'M':
                d_ev = d_ev + [(start, 1, 'guard', 1)]
            else:
                a_ev = a_ev + [(start, 2, 'guard', 1)]
        elif follow[0] == 'R':
            # the defender's escape: the attacker guards from there. A hold of his option's that has no
            # release before the start would go on (the throw setups' walk-in →: he walked into the
            # hit, measured: Akuma free on 51, Ryu's cr.LP on 55). A lead counts only if it lands
            # through the guard: crouching (the follow-ups are mostly lows), or standing
            # (ALLCHARS_LOSER_GUARD=4) where the follow-up is an overhead; held away from the defender
            # on every frame, so a forward jump that lands behind him is still guarded
            a_ev = a_ev + [(start, 2, 'guard', LOSER_GUARD)]
        window = start
    if gap is None:
        raise Skip('no spacing')
    # (after the slam no roll comes: he gets up as usual)
    rolls = d == 'roll' and kd != 'slam'
    lead_ok(a_ev + d_ev, de, rolls)
    cal = de['rollF']['total'] if rolls else de['getUp']   # from the get-up's first frame to frame 1
    dist = s.dist()
    s.pin(SPEED_RATE, 8, 0)
    s.neutral()
    if up_mv:
        s.meter(0, 5)                     # (the hypers)
        s.watch('up', gt=read_expr(f'{GAME_TIMER:#x}', 'u32'))   # (tells observe() which row this is)
    s.watch('w', d_act=s.c[DEF].act, d_r1=pt(s, DEF, R1), d_hp=s.c[DEF].health,
            d_gb=pt(s, DEF, GUARD_BACK, 's8'), d_x=s.c[DEF].x, d_y=s.c[DEF].y, d_hs=pt(s, DEF, 0x1A0),
            a_act=s.c[ATT].act, a_r1=pt(s, ATT, R1), a_hp=s.c[ATT].health, a_gb=pt(s, ATT, GUARD_BACK, 's8'),
            a_x=s.c[ATT].x, a_y=s.c[ATT].y,
            p_be=s.c[PSY].be, p_act=s.c[PSY].act, p_r1=pt(s, PSY, R1), p_hp=s.c[PSY].health, p_x=s.c[PSY].x,
            # facing (pl_dir +0x1D2, disp_dir +0x130: hit_box_ck mirrors the boxes by disp_dir) and the box set (+0x1C0)
            d_dir=pt(s, DEF, 0x1D2), d_disp=pt(s, DEF, 0x130, 's16'), d_fb=pt(s, DEF, 0x1C0, 'u32'),
            a_dir=pt(s, ATT, 0x1D2), a_disp=pt(s, ATT, 0x130, 's16'),
            d_gt=s.c[DEF].guard_timer, a_gt=s.c[ATT].guard_timer,
            # ALLCHARS_TRACE: scale.x (+0x50, box_ck scales boxes by it) and the body's width in front and
            # behind (size_front/back +0x13e/+0x13f), for measuring throw reach
            # and the throw check's inputs (hit.c pl_catch_ck, catch_ck): the defender's catch_box and unk_0e
            # (frame_box +0xC/+0xE), nml_catch_ng_timer (+0x1EB) and dm_flag (+0x19D); the attacker's
            # atck_box2 (frame_box +0x2, negative: a throw box) and catch_atck_ng_timer (+0x237)
            **({'d_scx': pt(s, DEF, 0x50, 'f32'), 'a_scx': pt(s, ATT, 0x50, 'f32'),
                'd_sf': pt(s, DEF, 0x13E), 'd_sb': pt(s, DEF, 0x13F), 'a_sf': pt(s, ATT, 0x13E), 'a_sb': pt(s, ATT, 0x13F),
                'd_cb': read_expr(f"({pt(s, DEF, 0x1C0, 'u32')}+0xC)", 'u16'),
                'd_c2': read_expr(f"({pt(s, DEF, 0x1C0, 'u32')}+0xE)", 's16'),
                'd_ng': pt(s, DEF, 0x1EB), 'd_dm': pt(s, DEF, 0x19D, 's8'),
                'a_ab2': read_expr(f"({pt(s, ATT, 0x1C0, 'u32')}+0x2)", 's16'), 'a_cng': pt(s, ATT, 0x237),
                # the attacker's first attack box and the defender's first hurt box (frame_box +0x0, +0x4)
                'a_ab1': read_expr(f"({pt(s, ATT, 0x1C0, 'u32')}+0x0)", 'u16'),
                'd_hb1': read_expr(f"({pt(s, DEF, 0x1C0, 'u32')}+0x4)", 'u16'),
                # the defender's first attack box (frame_box +0x0): his reversal's or jab's box, 0 when none is out
                'd_ab1': read_expr(f"({pt(s, DEF, 0x1C0, 'u32')}+0x0)", 'u16'),
                # the attacker's team_ng_timer (+0x1F1) and assist_timer (+0x24A): what holds an assist call back
                'a_tng': pt(s, ATT, 0x1F1), 'a_ast': pt(s, ATT, 0x24A)}
               if os.environ.get('ALLCHARS_TRACE') else {}))
    if os.environ.get('ALLCHARS_OBJ'):
        # ALLCHARS_OBJ: what can take the defender's life outside the points' own boxes. Every live object
        # in Global_work (256 x 0x1D0 from 0x8C26AA54) as slot:ef_no:owner:x:y:attack box, the owner the
        # character struct its master_w points to (-1: none); the defender's life, red life, the last hit's
        # damage and red damage, the refill counter and hit stop; the attacker's hit stop; game_stop
        objs = ("(function() local t = {} for i = 0, 255 do local b = 0x8C26AA54 + i * 0x1D0 "
                "local m = u32(b + 0x18) if u16(b + 0x26) ~= 0 then local o = -1 "
                "if m >= 0x8C268340 and m < 0x8C268340 + 6 * 0x5A4 then o = (m - 0x8C268340) // 0x5A4 elseif m >= 0x8C26AA54 and m < 0x8C287A54 then o = 100 + (m - 0x8C26AA54) // 0x1D0 end "
                "local fb = u32(b + 0x1C0) local ab = (fb >= 0x8C000000 and fb < 0x8D000000) and u16(fb) or -1 "
                "t[#t + 1] = i .. ':' .. u8(b + 4) .. u8(b + 5) .. u8(b + 6) .. ':' .. u16(b + 0x26) .. ':' .. o .. ':' .. math.floor(f32(b + 0x34)) .. ':' "
                ".. math.floor(f32(b + 0x38)) .. ':' .. ab .. ':' .. string.format('%X', fb) end end "
                "return #t > 0 and table.concat(t, ',') or '-' end)()")
        s.watch('obj', d_hp=s.c[DEF].health, d_red=pt(s, DEF, 0x424, 's16'), d_vdm=pt(s, DEF, 0x32E, 's16'),
                d_vrdm=pt(s, DEF, 0x32C, 's16'), d_fill=pt(s, DEF, 0x32A, 's16'), d_hs=pt(s, DEF, 0x1A0),
                a_hs=pt(s, ATT, 0x1A0), stop=read_expr('0x8C2895F6', 'u8'),
                # element effects (elem_ef_cnt +0x229, dm_elem +0x22A) and the home-rule drain (drain_timer +0x3F3)
                d_elc=pt(s, DEF, 0x229, 's8'), d_el=pt(s, DEF, 0x22A), d_drain=pt(s, DEF, 0x3F3, 's8'),
                d_ef=pt(s, DEF, 0x14, 'u32'), objs=objs,
                # ALLCHARS_OBJ=2: both points' whole structs, hex (0x5A4 bytes each), to diff against the life drops
                # ALLCHARS_OBJ=3: the live boxes (frame_box +0x1C0 into hit_box_tbl +0x170, either read through the
                # 0x0C mirror) of both points and of every object with an ef_no: work:x:y and per box
                # slot=idx/x/w/y/h (HIT_BOX: centre and half sizes, dots), slot a attack, a2 second, b0-b3 body
                **({'boxes': ("(function() local function c(a) if a >= 0x0C000000 and a < 0x0D000000 then return a + 0x80000000 end return a end "
                              "local function s16(a) local v = u16(a) if v >= 0x8000 then v = v - 0x10000 end return v end "
                              "local function one(b, nm) local fb, tb = c(u32(b + 0x1C0)), c(u32(b + 0x170)) "
                              "if fb < 0x8C000000 or fb >= 0x8D000000 or tb < 0x8C000000 or tb >= 0x8D000000 then return nil end "
                              "local r = {nm .. ':' .. math.floor(f32(b + 0x34)) .. ':' .. math.floor(f32(b + 0x38)) .. ':' .. u8(b + 0x1D2)} "
                              "for k, o in ipairs({0, 2, 4, 6, 8, 10}) do local n = u16(fb + o) if k ~= 2 and n ~= 0 and n < 0x8000 or (k == 2 and n > 0 and n < 0x8000) then "
                              "local q = tb + (n % 0x2000) * 8 r[#r + 1] = ({'a', 'a2', 'b0', 'b1', 'b2', 'b3'})[k] .. '=' .. (n % 0x2000) .. '/' .. s16(q) .. '/' .. s16(q + 2) .. '/' .. s16(q + 4) .. '/' .. s16(q + 6) end end "
                              "return table.concat(r, ';') end "
                              "local t = {} for p = 0, 1 do local x = one(0x8C268340 + p * 0x5A4, 'P' .. p) if x then t[#t + 1] = x end end "
                              "for i = 0, 255 do local b = 0x8C26AA54 + i * 0x1D0 if u16(b + 0x26) ~= 0 then local x = one(b, 'O' .. i .. '.' .. u16(b + 0x26)) if x then t[#t + 1] = x end end end "
                              "return table.concat(t, ',') end)()")} if os.environ.get('ALLCHARS_OBJ') == '3' else {}),
                **({'dump': ("(function() local t = {} for _, base in ipairs({0x8C268340, 0x8C268340 + 0x5A4}) do "
                             "for o = 0, 0x5A3 do t[#t + 1] = string.format('%02x', u8(base + o)) end t[#t + 1] = '|' end "
                             "return table.concat(t) end)()")} if os.environ.get('ALLCHARS_OBJ') == '2' else {}),
                # each side's hit list (hit_work_w 0x8C287AEC, 0x178 bytes a side; hit_work_cnt 0x8C287DDC): per entry
                # the work's place (P0-5 a character struct, O<k> an object, else its address), ef_no, x, y
                hits=("(function() local t = {} for sd = 0, 1 do local n = u8(0x8C287DDC + sd) t[#t + 1] = 's' .. sd .. 'n' .. n "
                      "for j = 0, math.min(n, 12) - 1 do local w = u32(0x8C287AEC + sd * 0x178 + j * 4) local nm "
                      "if w >= 0x8C268340 and w < 0x8C268340 + 6 * 0x5A4 then nm = 'P' .. ((w - 0x8C268340) // 0x5A4) "
                      "elseif w >= 0x8C26AA54 and w < 0x8C287A54 then nm = 'O' .. ((w - 0x8C26AA54) // 0x1D0) "
                      "else nm = string.format('%X', w) end "
                      "if w >= 0x8C000000 and w < 0x8D000000 then nm = nm .. ':' .. u16(w + 0x26) .. ':' .. math.floor(f32(w + 0x34)) "
                      ".. ':' .. math.floor(f32(w + 0x38)) end t[#t + 1] = nm end end return table.concat(t, ',') end)()"))
    if kd == 'slam':
        knockdown_slam(s)                 # Magneto's air combo: the defender rises as he lands
    else:
        knockdown(s, att)
    if d == 'roll':
        # ← ↙ ↓ + a button during the knockdown: he still lies for the knockdown's time, then rolls
        # forward (42 frames) instead of rising (measured after Ken's and Magneto's sweeps:
        # lying 32 frames, then about 500 units forward through the attacker)
        for _ in range(3):
            s.p1.seq([(4, [], 2), (1, [], 2), (2, ['LK'], 3), (5, [], 3)])
    ch = charge_of(de['reversal']) if d == 'srk' else None
    if up_mv and up_mv.get('charge'):
        s.p1.hold(up_mv['charge'], *up_mv.get('chargeBtn', []))
    if ch:
        s.p1.hold(ch)                     # the charge, kept through the knockdown
    lies = KD['lies'].get(att['slug'], True) and kd != 'slam'
    # rising straight from a hit or a landing takes a frame longer than from lying down (30 frames from
    # the get-up start to frame 1, not 29: Iceman's, Mega Man's, Roll's and Sentinel's sweeps, the
    # untouched launchers, the slam; measured, wakeup_free.json 'rise'): every input later by it
    extra = rise_extra(att['slug'], kd)
    cal += extra
    if lies:
        s.until(f'{s.c[DEF].act}=={ACT_DOWN} and {pt(s, DEF, R1)}==0', 300, 'lying down')
    else:
        # Iceman's, Mega Man's and Roll's sweeps: from the hit straight into the get-up, no lying down
        # (measured), so nothing to hold: the get-up comes when the game brings it
        s.until(f'{s.c[DEF].act}=={ACT_GET_UP}', 300, 'gets up (this sweep leaves him no lying down)')
    if att['slug'] in LAUNCHER:
        for off, _, _ in HELD_DOWN:
            s.unpin(slot_base(DEF) + off)
        if hasattr(s, 'checkpoint'):
            s.checkpoint()                # lying still, the air chain behind him
    if lies:
        s.steps.append({'op': 'poke_pt', 'side': DEF, 'off': DOWN_TIMER, 'size': 16, 'value': DOWN_HOLD + ((up_mv or {}).get('lie') or 0)})
    fr = KD['free'].get(att['slug']) if kd != 'slam' else (KD.get('slam', {}).get(de['slug']) or {}).get('ground')
    if fr is not None:
        # a held direction (the throws' walk-in) moves him only once he is free after his sweep, as
        # in a match: started no sooner (a press that comes before then is a setup that can't
        # happen, left out by allchars.ts)
        at = fr - de['getUp'] + 1 + ANCHOR_LATE - extra     # as allchars.ts kdFreeAt
        a_ev = [(max(e[0], at),) + tuple(e[1:]) if e[2] == 'hold' else e for e in a_ev]
    def then_guard(ev, port, overhead=False):
        # once his last press has played out he crouch-guards, as in test_wakeup.py: idle, the
        # defender's jab mash hit the attacker back after his own hit. Not where the
        # option itself holds on (a guard, the bait's walk back, the mash's held ↓). With a follow-up, the
        # same up to its start, so the cell plays as without it until then (a side left idle there was hit
        # by what it blocks in the cell: Akuma by Ryu's push-block cr.HP on 12, before the lead's 40)
        seqs = [e for e in ev if e[2] == 'seq']
        if not seqs:
            return ev
        end = max(e[0] + sum(x[2] for x in e[3]) for e in seqs) + 1
        if follow and end >= follow[1]:
            return ev
        # (judged on the whole option: a hold it lets go of after the follow-up's start still holds until then)
        if any(e[0] >= end and e[2] in ('hold', 'release') for e in full[port]):
            return ev
        # a standing guard against an overhead still to come (Ryu's →+HP in the tech mash), else crouching
        return ev + [(end, port, 'hold', 4 if overhead else 1)]
    step = (de['moves'].get('stepHP') or {}).get('guard') == 'overhead'
    a_ev = then_guard(a_ev, 2, overhead=d == 'tech' and step)
    # the attacker's options are over by the defender's last press, but a jump-in or overhead of his
    # pending after it is guarded standing
    a_ovh = a in ('ovh', 'ioh', 'tjf', 'tjx') and max((e[0] for e in a_ev if e[2] == 'seq'), default=-99) > max(
        (e[0] for e in d_ev if e[2] == 'seq'), default=-99)
    d_ev = then_guard(d_ev, 1, overhead=a_ovh)
    events = a_ev + d_ev
    early = [e for e in events if send_at(e[0], cal) < 0]
    if early and not lies:
        raise RuntimeError(f'inputs before the get-up ({early[:2]}) after a sweep with no lying down')
    # The cell's spacing, set by placing both points: a walk can't reach it, because after a sweep
    # he lies only about 8 frames and the attacker is still recovering (measured: every
    # walked setup ended 90-97 units apart). Placed again as the get-up starts, before any input, so
    # what is left of the attacker's slide doesn't move him. The defender is side 1 (on the left).
    g = gap * U
    up = f'{s.c[DEF].act}~={ACT_DOWN}'
    if lies:
        # placed only once the attacker has recovered: Guile's cr.HK stays active 38 frames, and a
        # lying defender placed back in front of it is hit again and slides 500 units away. He lies
        # held meanwhile; the attacker's real free frame bounds the setup.
        s.until('(function() local a = ' + str(s.c[ATT].act) + ' return ' + ' or '.join(f'a=={x}' for x in sorted(FREE_ACTS)) + ' end)()',
                200, 'the attacker recovers from his knockdown')
    s.place(-g / 2, g / 2)
    if early:
        lead = -min(send_at(e[0], cal) for e in early)
        s.until(f"{pt(s, DEF, DOWN_TIMER, 'u16')}<={lead}", 300, 'the lead before the get-up')
        emit(s, early, cal + lead, window=None)
        events = [e for e in events if e not in early]
    if SPACE_RULE.get(a, ('gap', 8))[0] == 'gap':
        # placed again on frame 0, where the matrix's spacing is: a stepping start-up has been moving
        # the attacker since his press (Ken's →+s.HK: 92 units on frame 0 where 105 was placed;
        # Ryu's →+MP: 88 for 102; Chun-Li's ↙+cr.HK flips 94 forward)
        events = events + [(0, 0, 'place', -g / 2, g / 2)]
    elif SPACE_RULE.get(a, ('gap', 8))[0] == 'back':
        # the defender alone on frame 0: the attacker's walk back is the setup. The lying defender
        # doesn't stay where he is placed: he keeps the knockdown's x speed (Guile's cr.HK slid him 209
        # units into the corner by frame 0), and after Blackheart's and Hulk's sweeps he was back at the
        # spacing from before the placing a frame later (measured)
        # Both are placed again the frame before his first input: a point still in its move or knockdown
        # is put back by it a frame after it is placed (Omega Red, in his sweep on the anchor, was 41 units
        # nearer on the next frame; measured), and by then he is free (FREE_ACTS). LAG frames earlier still:
        # emit() runs events in frame order, and a place acts on its own frame while an input is sent LAG
        # frames ahead of its frame, so a place in between holds the input back (the Psylocke call came a
        # frame late and the blade missed)
        first = min((e[0] for e in events if e[1] == 2), default=0)
        # Psylocke: the defender PSY_IN nearer. She runs in to about x 0 (124 units from the defender at 250:
        # the blade reached Ryu's crouch, missed Spiral's call by 5 units and BB Hood's, Sakura's and Sonson's
        # crouch; measured), and the matrix takes the blade as reaching
        din = PSY_IN if a == 'psy' else 0
        events = events + [(0, 0, 'place_def', -g / 2 + din), (first - 1 - LAG, 0, 'place', -g / 2, g / 2)]
    # the anchor: the frame he leaves the floor (a game event, so the same however late the save came)
    s.until(up, 300, 'gets up')
    s.mark('anchor')
    # The move order (pl_team.c pl_list_set: side game_timer0 & 1 moves first, swapping every frame):
    # lining it up at the knockdown isn't enough here, because the time from each pair's sweep to
    # frame 1 differs (the frame-4 throw came out as the s.HP for Magneto and Ken). Set
    # the counter's parity on the anchor instead (its other readers are flicker and effects), so the
    # defender's side moves first on frame 4, as in test_wakeup.py. CALIBRATE: ANCHOR_TIMER's parity.
    # Frame 1 comes rise_extra frames later after a 30-frame get-up (Iceman's, Mega Man's, Roll's and
    # Sentinel's sweeps), so the parity moves with it: otherwise the attacker moves first on frame 4,
    # while the defender's nml_catch_ng_timer still reads 1, and the frame-4 throw comes out as the s.HP
    # (measured). After the slam frame 1 comes 30 frames after the anchor, one more than after a sweep.
    s.poke(GAME_TIMER, 32, ANCHOR_TIMER + (extra if kd != 'slam' else 1))
    s.place(-g / 2, g / 2)
    if SPACE_RULE.get(a, ('gap', 8))[0] == 'back':
        # both slides stop where they are placed: the defender's knockdown slide, the attacker's out of
        # his sweep (Omega Red came 22 units closer by frame 0 of the bait)
        s.poke_f(s.pt_addr(DEF, 0x5C), 0.0)
        s.poke_f(s.pt_addr(ATT, 0x5C), 0.0)
    s.snap('set', gap=dist, want=f'{g:.1f}')
    emit(s, events, cal, window)
    if follow:
        act_out(s, follow[2], cal)
    s.unwatch('w')
    s.unpin(SPEED_RATE)


# --- reading the log -------------------------------------------------------------------
ASCII = str.maketrans({'←': '<-', '→': '->', '↑': 'up', '↓': 'down', '↖': 'up-back', '↗': 'up-fwd',
                       '↙': 'down-back', '↘': 'down-fwd', '—': '-', '–': '-'})


def asc(t):
    return str(t).translate(ASCII)


def observe(r):
    """What happened, by the matrix's frame numbers (frame 1 = the defender's first free frame)."""
    log = [(v, dict(d)) for v, _, d in r.watches.get('w', [])]
    anchor = r.marks.get('anchor', (None,))[0]
    if not log or anchor is None:
        return None
    # Life ticks aren't hits. Blackheart's s.HP launcher leaves fiends holding on to the defender (shl35_04_hp_hold):
    # while his hold_timer (120 from the hold) runs, a fiend whose animation loop ends on an odd frame takes 1 health
    # and 1 red health through hold_damage whenever the defender's routine_1 is 0, so from the get-up's start, every
    # 10 to 14 frames: no hit reaction, no hit stop of its own, and on through a guard or the defender's own hit stop
    # (+0x1A0, after his attack connects). A hit sets the hit reaction; a blocked hit's chip comes in a guard (the
    # guard act, or guard_back 20 in the air) with the hit stop on the frame the health drops. Any other 1-point drop outside a throw is given back before
    # anything is read, so it is neither a hit nor damage
    prev, back = None, 0
    for v, d in log:
        raw = d['d_hp']
        chip = (d['d_act'] == ACT_GUARD or d['d_gb'] == 20) and d.get('d_hs')     # 20: an air guard's too
        if (prev is not None and raw is not None and prev - raw == 1 and d['d_r1'] not in (PL_DAMAGE, PL_CAUGHT)
                and not chip):
            back += 1
        prev = raw
        if raw is not None:
            d['d_hp'] = raw + back
    f1, up = None, False
    for v, d in log:
        if v < anchor:
            continue
        if d['d_act'] == ACT_GET_UP and d['d_r1'] == 0:
            up = True
        elif up:
            f1 = v
            break
    if f1 is None:
        return {'f1': None}
    base = {}
    for v, d in log:
        if v <= f1 - 1:
            base = d
    o = {'f1': f1, 'cal': f1 - anchor, 'events': []}
    at0 = None
    for v, d in log:
        if v <= f1 - 1:
            at0 = d
    # the attacker's x from the defender at frame 0, + toward the side he started on (the right)
    o['rel0'] = None if at0 is None else at0['a_x'] - at0['d_x']
    if os.environ.get('ALLCHARS_TRACE'):
        # per frame (ALLCHARS_TRACE_FROM, default -1, to 8): units apart (+ = the attacker in front), each
        # side's act (for measuring reach)
        o['trace'] = [(v - f1 + 1, round(abs(d['a_x'] - d['d_x']), 1), d['a_act'], d['d_act'], d['a_r1'], d['d_r1'],
                       round(d['a_y'], 1), round(d['d_y'], 1), d.get('a_scx'), d.get('d_scx'),
                       d.get('a_sf'), d.get('a_sb'), d.get('d_sf'), d.get('d_sb'),
                       d.get('d_cb'), d.get('d_c2'), d.get('d_ng'), d.get('d_dm'), d.get('a_ab2'), d.get('a_cng'),
                       round(d['a_x'], 1), round(d['d_x'], 1), d.get('p_x') and round(d['p_x'], 1), d.get('p_act'),
                       d.get('a_ab1'), d.get('d_hb1'), d.get('a_tng'), d.get('a_ast'), d.get('d_ab1'))
                      for v, d in log if int(os.environ.get('ALLCHARS_TRACE_FROM', '-1')) <= v - f1 + 1 <= int(os.environ.get('ALLCHARS_TRACE_TO', '8'))]
    o['act_at'] = lambda fr: next((d['a_act'] for v, d in reversed(log) if v <= f1 - 1 + fr), None)

    def first(pred, key):
        prev = None
        for v, d in log:
            if v < f1 - 3 or v > f1 + (LOG_END_UP if r.watches.get('up') else LOG_END):
                prev = d
                continue
            if pred(d, prev):
                o[key] = v - f1 + 1
                o['events'].append((o[key], key))
                return
            prev = d

    b = base.get
    # a hit: the hit reaction, or life newly lost (from the frame before) while not guarding. A blocked
    # special's chip isn't a hit, and its life, still being refilled when he leaves guard, isn't one
    # either (measured: Ryu's up-back after blocking Psylocke read as hit on 25)
    guarding = lambda d, x: d[x + 'act'] == ACT_GUARD or d[x + 'gb'] == 20
    fresh = lambda d, p, x: p is not None and d[x + 'hp'] < p[x + 'hp'] and not guarding(d, x)
    first(lambda d, p: fresh(d, p, 'd_') or d['d_r1'] == PL_DAMAGE, 'def_hit')
    first(lambda d, p: d['d_r1'] == PL_CAUGHT, 'def_thrown')
    # armour (pl_dmg.c armor_ck): the hit takes life but never puts the defender in PL_DAMAGE
    first(lambda d, p: b('d_hp') is not None and d['d_hp'] < b('d_hp'), 'def_dmg')
    first(lambda d, p: d['d_r1'] == PL_DAMAGE, 'def_stun')
    first(lambda d, p: d['d_gb'] == 20 and (p is None or p['d_gb'] != 20), 'def_block')
    first(lambda d, p: fresh(d, p, 'a_') or d['a_r1'] == PL_DAMAGE, 'att_hit')
    first(lambda d, p: d['a_r1'] == PL_CAUGHT, 'att_thrown')
    first(lambda d, p: d['a_gb'] == 20 and (p is None or p['a_gb'] != 20), 'att_block')
    first(lambda d, p: (p is not None and d.get('p_hp') is not None and p.get('p_hp') is not None and d['p_hp'] < p['p_hp'])
          or d['p_r1'] == PL_DAMAGE, 'psy_hit')
    first(lambda d, p: d['d_act'] == ACT_ESCAPE or d['a_act'] == ACT_ESCAPE, 'tech')
    first(lambda d, p: d['d_act'] in (ACT_NML, ACT_SPECIAL) and d['d_r1'] == 0, 'def_attacks')
    first(lambda d, p: d['d_y'] > 1 and d['d_r1'] == 0, 'def_airborne')
    if 'def_block' in o:
        bv = o['def_block'] + f1 - 1
        gap0 = next((abs(d['a_x'] - d['d_x']) for v, d in log if v >= bv), None)
        later = [abs(d['a_x'] - d['d_x']) for v, d in log if bv < v <= bv + 45]
        if gap0 is not None and later and max(later) - gap0 > 100:
            o['push'] = o['def_block']
    o['events'].sort()

    def drops(key, end=None):
        # Training refills health after a combo (2 a frame), so add up the drops from frame 0 on (to the
        # cell's end, a log frame, when given)
        prev, tot = None, 0
        for v, d in log:
            if v < f1 - 1:
                prev = d[key]
                continue
            if v > (f1 + LOG_END if end is None else end):
                break
            if prev is not None and d[key] < prev:
                tot += prev - d[key]
            prev = d[key]
        return tot
    o['damage'] = {'def': drops('d_hp'), 'att': drops('a_hp'), 'assist': drops('p_hp')}
    o['drops'] = drops
    fr = lambda v: v - f1 + 1
    o['fr'] = fr
    o['log'] = log

    def contacts(upto=None):
        # every frame either side newly takes a hit, a throw or a block (the last one sets the advantage)
        out, prev = [], None
        for v, d in log:
            if v >= f1 - 1 and prev is not None and (upto is None or fr(v) < upto):
                for p in ('d_', 'a_'):
                    if (d[p + 'r1'] in (PL_DAMAGE, PL_CAUGHT) and prev[p + 'r1'] != d[p + 'r1']) or \
                            (d[p + 'gb'] == 20 and prev[p + 'gb'] != 20) or d[p + 'hp'] < prev[p + 'hp']:
                        out.append(v)
                        break
                else:
                    # a hit on the attacker's assist is contact too (test_wakeup.py)
                    if d.get('p_hp') is not None and prev.get('p_hp') is not None and d['p_hp'] < prev['p_hp']:
                        out.append(v)
            prev = d
        return out
    o['contacts'] = contacts

    def adv(upto=None, until=None):
        # from the last contact (before the follow-up, if any): each side is free again in FREE_ACTS on
        # the ground, guarding with no guard stun left, or jumping (AIR_FREE_ACTS). Positive: the
        # attacker is free first
        cs = contacts(upto)
        if not cs:
            return None, None
        c = cs[-1]

        def free(p):
            for v, d in log:
                if until is not None and fr(v) >= until:
                    return None                    # not free before the follow-up hit him
                if v > c and d[p + 'r1'] == 0 and ((d[p + 'y'] <= 0 and (d[p + 'act'] in FREE_ACTS or
                                                    (d[p + 'act'] == ACT_GUARD and d[p + 'gt'] == 0)))
                                                   or d[p + 'act'] in AIR_FREE_ACTS):
                    return v
            return None
        df, af = free('d_'), free('a_')
        if df is None or af is None:
            return None, {'last_contact': fr(c), 'defender': df and fr(df), 'attacker': af and fr(af),
                          **({'hit_by_follow_up': until} if until else {})}
        return df - af, {'last_contact': fr(c), 'defender': fr(df), 'attacker': fr(af)}
    o['adv_of'] = adv

    def window(follow_hit=None):
        """-> (the cell's last contact, the log frame both sides are free after it, or None). A contact
        that comes after both sides were free again starts a new exchange, outside the cell (the
        follow-up's own hit excepted): a defender still mashing after the hit isn't the cell's result"""
        def both_free(c):
            got = []
            for p in ('d_', 'a_'):
                got.append(next((v for v, d in log if v > c and d[p + 'r1'] == 0 and (
                    (d[p + 'y'] <= 0 and (d[p + 'act'] in FREE_ACTS or (d[p + 'act'] == ACT_GUARD and d[p + 'gt'] == 0)))
                    or d[p + 'act'] in AIR_FREE_ACTS)), None))
            return None if None in got else max(got)
        cs = contacts()
        if not cs:
            return None, None
        last = cs[0]
        for c in cs[1:]:
            end = both_free(last)
            if not (follow_hit is not None and fr(c) <= follow_hit) and end is not None and c >= end:
                break
            last = c
        return last, both_free(last)
    o['window'] = window
    return o


def adv_first_why(o, de, att):
    """why there's no advantage after the first exchange (measured)"""
    ff, cut = o.get('free_first'), (o.get('conseq') or {}).get('from')
    if not ff:
        return f'no contact before the follow-up (frame {cut}): nothing to measure from'
    late = [n for n, k in ((de, 'defender'), (att, 'attacker')) if ff.get(k) is None]
    if ff.get('hit_by_follow_up') is not None:
        return f"the follow-up hit on frame {ff['hit_by_follow_up']}, before {' and '.join(late)} {'were' if len(late) > 1 else 'was'} free"
    return f"{' and '.join(late)} not free again by the end of the log"


def record(cell, o, ok, on_frame, names):
    """One cell's measured result, in test_wakeup.py's format (tests/autotest/wakeup_results.py collects
    both suites). adv: frames the attacker is free before the defender after the last contact."""
    att, assist, de = names
    dmg = o.get('damage') or {}

    ev, side, short = dict(cell['ev']), cell['side'], cell['short']
    adv, fr0 = o.get('adv'), o.get('free') or {}
    cq = o.get('conseq') or {}
    if cq.get('probe'):
        # the side ahead tried its punish (wakeup_ahead.py): landed, the cell is its gain; else even,
        # with what was tried and why it failed
        first, ffr = o.get('adv_first'), o.get('free_first') or {}
        lead = (f"{cq['gainer']} is free {abs(first)} frames first (frame {ffr.get('defender') if cq['gainer'] == de else ffr.get('attacker')})"
                if first else f"{cq['gainer']} is free first")
        if cq.get('hit') is not None and cq.get('damage', 0) > 0:
            side = 'M' if cq['gainer'] == att else 'R'
            if side != cell['side']:
                short = 'punished'
                ev = {'k': 'punish', 'at': cq['hit'], 'by': cq['move'], 'measured': True}
            ev['why'] = f"measured: {lead} and punishes: {cq['move']} hits on frame {cq['hit']} for {cq['damage']}"
        else:
            if cell['side'] == ('M' if cq['gainer'] == att else 'R'):
                # the matrix's gain was its follow-up (inferred), and it didn't land: even
                side, short = 'N', cell['short'].split(', then')[0] if ', then' in cell['short'] else 'no follow-up'
            ev['why'] = (f"measured: {lead}, but can't use it: tried {', '.join(cq.get('tried') or []) or 'nothing'} "
                         f"from frame {cq.get('from')}, due by frame {cq.get('by')}: {cq.get('why_not')}")
    # the verdict follows the damage measured in the cell (hits and throws; chip on a block gains nothing):
    # a gain shows as damage to the loser, a trade as damage to both (the consequence rule, as
    # wakeup_results.py checks it). The matrix's verdict is kept under 'matrix' where it differs
    endf = o.get('end_f')
    inw = {k for f, k in o['events'] if endf is None or f <= endf}
    to_d = dmg.get('def', 0) if inw & {'def_hit', 'def_thrown', 'def_stun'} else 0
    to_a = (dmg.get('att', 0) if inw & {'att_hit', 'att_thrown'} else 0) + (dmg.get('assist', 0) if 'psy_hit' in inw else 0)
    was = side
    if to_d and to_a:
        if short != 'trade':
            side, short = ('M' if to_d > to_a else 'R' if to_a > to_d else 'N'), 'trade'
            ev = {**ev, 'k': 'trade'}
            ev.pop('why', None)
    elif to_d and (side != 'M' or short == 'trade'):
        side, short = 'M', ('thrown' if 'def_thrown' in inw else short if short == 'armour' else 'hit')
    elif to_a and (side != 'R' or short == 'trade'):
        side, short = 'R', ('hits the assist' if not (inw & {'att_hit', 'att_thrown'})
                            else 'thrown' if 'att_thrown' in inw else 'hit')
    elif not to_d and not to_a and side in ('M', 'R') and not (cq.get('probe') and cq.get('hit') is not None):
        side, short = 'N', short.split(', then')[0] if ', then' in short else short
    if side != was:
        ev['why'] = (f"measured damage in the cell (to frame {endf}): {de} {to_d}, {att} and {assist} {to_a}"
                     + (f"; {ev['why']}" if ev.get('why') else ''))
    if not ev.get('why'):
        # an even cell where one side is ahead afterwards, or a trade: the measured why
        # (or one side gains, the other is ahead afterwards: the gain is the hit or the block itself)
        if adv and (cell['side'] == 'N' or (cell['side'] == 'M') != (adv > 0)):
            ahead = att if adv > 0 else de
            ev['why'] = (f"measured: {ahead} is free {abs(adv)} frames first after the last contact (frame "
                         f"{fr0.get('last_contact')}: {de} free on {fr0.get('defender')}, {att} on {fr0.get('attacker')})")
        if ev.get('k') == 'trade':
            ev['why'] = (ev.get('why', '') + '; ' if ev.get('why') else '') + (
                f"measured damage: {de} {dmg.get('def', 0)}, {att} {dmg.get('att', 0)}, {assist} {dmg.get('assist', 0)}")

    def named(fr):
        # free frames also under each fighter's name (wakeup_results.py checks adv = defender's - attacker's)
        return fr and {**fr, **({de: fr.get('defender'), att: fr.get('attacker')} if de != att else {})}
    return {'attacker': att, 'assist': assist, 'defender': de,
            'a': cell['a'], 'd': cell['d'], 'tr': cell['tr'],
            'explorer': {'side': side, 'short': short,
                         'title': cell['title'], 'ev': ev},
            **({'matrix': {'side': cell['side'], 'ev': cell['ev']}} if side != cell['side'] else {}),
            # the cell's events, to the frame both sides are free after its last contact; later ones apart
            'events': [[f, k] for f, k in o['events'] if endf is None or f <= endf],
            **({'events_after': [[f, k] for f, k in o['events'] if f > endf]}
               if endf is not None and any(f > endf for f, _ in o['events']) else {}),
            # a mirror match (Ryu against Ryu) keeps both: the defender's key says so
            'damage': {(de if de != att else de + ' (defender)'): dmg.get('def', 0), att: dmg.get('att', 0),
                       (assist if assist not in (de, att) else assist + ' (assist)'): dmg.get('assist', 0)},
            # free frames also under each fighter's name (wakeup_results.py checks adv = defender's - attacker's)
            'adv': o.get('adv'), 'free': named(o.get('free')),
            **({'adv_first': o.get('adv_first'), 'free_first': named(o.get('free_first')),
                'adv_first_after': 'the first exchange', 'adv_after': 'the follow-up'} if o.get('conseq') else {}),
            **({'adv_first_why': adv_first_why(o, de, att)} if o.get('conseq') and o.get('adv_first') is None else {}),
            'consequence': o.get('conseq'),
            **({'trace': o['trace']} if o.get('trace') else {}),
            **({'absorbed': o['absorbed']} if 'absorbed' in o else {}),
            # rolls differ by knockdown: the sweep's can be rolled out of, the held-down launcher's not
            'knockdown': cell.get('kd') or (launcher_name(att) if att in LAUNCHER else 'sweep'),
            'pass': bool(ok), 'on_frame': on_frame}


def expected(cell):
    """The cell's event -> (what must be seen, what must not, the frame it gives)."""
    ev = cell['ev']
    k, at = ev['k'], ev.get('at')
    if k == 'hitR':
        return ['def_hit'], ['def_block'], at
    if k == 'arm' and ev.get('brk'):
        # the armour takes the first hit; the move's second hit breaks it: hitstun from that frame
        return ['def_stun', 'def_dmg'], ['def_block', 'def_thrown'], ev['brk']
    if k == 'arm':
        # the armour takes the hit: damage, no hitstun, and the defender's move goes on
        want = ['def_dmg'] + (['att_hit'] if ev.get('back') else []) + (['def_airborne'] if ev.get('jump') else [])
        return want, ['def_stun', 'def_block', 'def_thrown'], at
    if k == 'blk':
        return (['def_block', 'push'] if ev.get('pb') else ['def_block']), ['def_hit', 'def_thrown'], at
    if k == 'thrR':
        return ['def_thrown'], [], at
    if k == 'tech':
        # a throw that hits before it can be broken (Juggernaut's, Roll's): the hit is part of it
        return (['tech', 'def_hit'], [], at) if ev.get('hit') else (['tech'], ['def_hit'], at)
    if k == 'thrM':
        return ['att_thrown'], ['def_hit', 'def_thrown'], at
    if k == 'hitM':
        return ['att_hit'], ['def_hit', 'def_thrown'], at
    if k == 'hitPsy':
        return ['psy_hit'], ['att_hit'], at
    if k == 'trade':
        return ['att_hit', 'def_hit'], [], at
    if k == 'punish':
        return ['def_attacks'] + (['att_block'] if ev.get('blocked') else []), ['att_hit'], None
    if k == 'race':
        return [], ['def_hit'], at
    return [], ['def_hit', 'def_thrown', 'att_hit'], None


DAMAGE_OF = {'hitR': 'def', 'thrR': 'def', 'hitM': 'att', 'thrM': 'att', 'hitPsy': 'assist'}


# where the attacker must be at frame 0 for the cell to count: (kind, tolerance in units)
# 'gap': that far in front; 'back': walked back from it (Bait holds ← from frame -5);
# 'front' / 'behind': on that side (the cross-up must be more than 14 dots behind before frame 1)
SPACE_RULE = {'thr4': ('close', 8), 'thr1': ('close', 8), 'tjf': ('front', 0), 'tjx': ('behind', 23.3), 'dashpsy': ('near', 8), 'tje': (None, 0),
              'bait': ('back', 40), 'psy': ('back', 8)}   # each walks back at his own speed: the check adds walked (Akuma 125 units by frame 0)               # Ken walks back faster than Magneto: 146.7 from 117
# Free on the ground (test_wakeup.py's definition): stand, walk, landing (4: goes straight
# into a walk, a crouch or a jump), crouching down (5: straight into an attack), crouch, standing up,
# turning (8, 9). The pre-jumps (2, 0x0D) aren't: no guard during them.
DASHPSY_AT0 = 86
FREE_ACTS = (0x00, 0x01, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09)
AIR_FREE_ACTS = (0x03, 0x0E)          # jump, super jump: free in the air too (he can air guard)


def hit_after(o, p, start):
    """The first frame from `start` on where side `p` ('d_' or 'a_') is hit: the hit reaction, or life
    lost while not guarding (armour takes the life without the reaction: Hulk's)."""
    prev = None
    for v, d in o['log']:
        if o['fr'](v) >= start and prev is not None:
            if d[p + 'r1'] == PL_DAMAGE or (d[p + 'hp'] < prev[p + 'hp'] and d[p + 'act'] != ACT_GUARD and d[p + 'gb'] != 20):
                return o['fr'](v)
        prev = d
    return None


def judge(cell, names, gap=None, first_att=None, conseq=None, walked=0.0):
    want, never, at = expected(cell)
    up_mv = up_row(names[2], cell['d'])
    if up_mv:
        # an "up on frame 1, then a move" row has no worked-out verdict: the test checks that the move came out on its
        # frame, unless he is stopped first, and cast_measured.py reads the verdict from what happened
        want, never, at = [], [], None

    def matches(r):
        o = observe(r)
        if o is None:
            return r.true(False, 'the log', 'a watch log and the anchor', 'none')
        if o['f1'] is None:
            return r.true(False, 'frame 1', 'the get-up ending', 'never seen')
        r.say(f"matrix [{cell['basis']}]: {asc(cell['short'])}: {asc(cell['title'])}")
        r.say(f"seen (frame: event): {', '.join(f'{f}: {k}' for f, k in o['events']) or 'nothing'}")
        r.say(f"frame 1 came {o['cal']} frames after the anchor")
        seen = lambda k: f'frame {o[k]}' if k in o else 'not seen'
        if up_mv:
            began = next((o['fr'](v) for v, d in o['log'] if o['fr'](v) >= 1 and d['d_act'] in SPECIAL_ACTS), None)
            stopped = min((o[k] for k in ('def_stun', 'def_thrown', 'def_block') if o.get(k, 0) >= 1), default=None)
            # (a throw that goes through the normal throw's check does nothing with no one in reach: he jumps)
            return r.true(began == up_mv['starts'] or (began is None and (stopped is not None and stopped <= up_mv['starts'] or bool(up_mv.get('gap')))),
                          f"the {asc(up_mv['move'])} starts", f"on frame {up_mv['starts']}, or he is stopped by then", f'{began}, stopped {stopped}')
        ok = all([r.true(k in o, k, 'seen', seen(k)) for k in want])
        if names[0] in LAUNCHER:
            # set up by the harness: the launcher's hit, his recovery held off (HELD_DOWN). The get-up
            # must be the sweep's: frame 1 the same 29 frames after he leaves the floor
            r.say('knockdown: the attacker\'s launcher, with his air recovery and tech held off by the test')
            ok = r.true(o['cal'] == GET_UP, 'the get-up (untouched launcher)', f'{GET_UP} frames after the anchor (the checkpoint is a frame into the get-up)', o['cal']) and ok
        # the follow-up's own hits come after its first frame: the never-checks stop there
        cut = conseq[1] if conseq else None
        # the cell ends when both sides are free after its last contact: damage and the advantage count
        # to there (a new exchange after it isn't this cell's)
        fh = hit_after(o, 'd_' if conseq[0] == 'M' else 'a_', conseq[1]) if conseq else None
        o['last'], o['end'] = o['window'](fh)
        if o['last'] is not None:
            o['damage'] = {'def': o['drops']('d_hp', o['end']), 'att': o['drops']('a_hp', o['end']),
                           'assist': o['drops']('p_hp', o['end'])}
            o['end_f'] = o['fr'](o['end']) if o['end'] is not None else None
        before = lambda k: k in o and (cut is None or o[k] < cut)
        ok = all([r.true(not before(k), k, 'not seen' + (f' before frame {cut}' if cut else ''), seen(k)) for k in never]) and ok
        if cell['ev']['k'] == 'arm':
            # what the armour absorbed (life lost from the hit until any hitstun), kept apart from the
            # damage after it: a second hit that breaks the armour, or the defender's own exchange
            hp = [(o['fr'](v), d['d_hp']) for v, d in o['log']]
            stop = o.get('def_stun')
            pre = [h for fr, h in hp if fr < cell['ev']['at']]
            upto = [h for fr, h in hp if stop is None or fr < stop]
            o['absorbed'] = (pre[-1] - min(upto)) if pre and upto else 0
            r.say(f"the armour absorbed {o['absorbed']}" + (f"; hitstun from frame {stop}" if stop is not None else ''))
        victim = DAMAGE_OF.get(cell['ev']['k'])
        if victim:
            got_d = (o.get('damage') or {}).get(victim, 0)
            ok = r.true(got_d > 0, f'damage to the {"defender" if victim == "def" else victim}', '> 0', got_d) and ok
        o['conseq'] = None
        f = None
        if conseq:
            gainer, start, _ = conseq
            p, loser = ('d_', 'def') if gainer == 'M' else ('a_', 'att')
            f = hit_after(o, p, start)
            dmg = (o.get('damage') or {}).get(loser, 0)
            pick = r.get('follow.index')
            cands = conseq[2].get('cands') or []
            used = (cands[int(pick) - 1]['name'] if pick and 0 < int(pick) <= len(cands)
                    else 'none fitted: the quickest, mashed' if pick is not None else None)
            o['conseq'] = {'gainer': names[0] if gainer == 'M' else names[2], 'from': start, 'hit': f, 'damage': dmg,
                           'move': used}
            # an inferred follow-up is acted out and measured, not asserted (the rule for a side that ends
            # ahead, wakeup_ahead.py): "blocked, then low" after a pushback the low can't cross
            probe = conseq[2].get('probe') or ({'by': conseq[2].get('by'), 'inferred': True}
                                                if cell.get('basis') == 'inferred' else None)
            if probe:
                # the side ahead tried its punish (wakeup_ahead.py): recorded, not required
                hp, fr_ = p + 'hp', o['fr']
                after = [d[hp] for v, d in o['log'] if fr_(v) >= start]
                o['conseq']['damage'] = (after[0] - min(after)) if after else 0
                blocked = any(k == f'{loser}_block' and fr0 >= start for fr0, k in o['events'])
                o['conseq']['probe'] = True
                o['conseq']['why_not'] = (None if f is not None else
                                          'none of his normals reaches in time (out of reach or too slow)' if pick in (None, 0, '0')
                                          else f"{used}: blocked" if blocked else f"{used}: missed")
                o['conseq']['tried'] = [c['name'] for c in cands]
                o['conseq']['by'] = probe['by']
            else:
                ok = r.true(f is not None, f"the consequence: the {'attacker' if gainer == 'M' else 'defender'} hits from frame {start}", 'a hit', f) and ok
                ok = r.true(dmg > 0, 'the consequence does damage', '> 0', dmg) and ok
        # as test_wakeup.py counts them: adv after the last contact of the cell, the follow-up's hit
        # included; adv_first after the first exchange alone (before the follow-up)
        o['adv'], o['free'] = o['adv_of'](o['fr'](o['last']) + 1 if o.get('last') is not None else None)
        if conseq:
            # the first exchange: the contacts before the follow-up's hit (a probe's start is only its
            # earliest frame: the exchange it answers can come later, Akuma's block on 14 after 5), or the
            # whole cell when it didn't hit
            o['adv_first'], o['free_first'] = o['adv_of'](f if f is not None else (o['fr'](o['last']) + 1 if o.get('last') is not None else cut), f)
        r.say(f"advantage after the last contact: {o['adv']} ({o['free']})"
              + (f"; after the first exchange: {o.get('adv_first')} ({o.get('free_first')})" if conseq else ''))
        if cell['ev']['k'] == 'race':
            r.say('race: ' + ('thrown' if 'def_thrown' in o else 'escaped'))
        got = o.get(want[0]) if want else None
        on_frame = None if at is None or not want else (got is not None and abs(got - at) <= 1)
        r.say('RESULT ' + json.dumps(record(cell, o, ok, on_frame, names)))
        return ok

    def frame(r):
        o = observe(r)
        if not o or o.get('f1') is None or not want:
            return r.true(True, 'frame', 'nothing to time', '-')
        got = o.get(want[0])
        return r.true(got is not None and abs(got - at) <= 1, f'{want[0]} frame', f'{at} (+-1)', got)

    def spacing(r):
        # loud on purpose: a cell played from the wrong spacing proves nothing, whatever it showed
        o = observe(r)
        rel = o and o.get('rel0')
        if rel is None:
            return r.true(False, 'WRONG SPACING (the result does not count): spacing at frame 0', 'measured', 'no log')
        g = (gap or 0) * U
        kind, tol = SPACE_RULE.get(cell['a'], ('gap', 8))
        if kind == 'front':
            ok, want_s = rel > tol, 'in front'
        elif kind == 'behind':
            ok, want_s = rel < -tol, f'more than {tol:.0f} units behind'
        elif kind == 'back':
            # walked: the attacker's walk-back speed (walk_spd_tbl) times the frames he holds ← up to frame 0
            # (Chun-Li walks 167 units in the Psylocke setup's 25, Blackheart 63)
            lo = g - 2 - (PSY_IN if cell['a'] == 'psy' else 0)
            ok, want_s = lo <= rel <= g + walked + tol, f'{lo:.0f} to {g + walked + tol:.0f} in front'
        elif kind == 'near':
            # test_wakeup.py's measured spacing for the dash and assist: 86 units on frame 0, measured as
            # a distance (abs). It is behind: "behind him on frame 1, the blade on frame 2", and at about
            # 13.5 units a frame he can't be 86 in front on 0 and behind on 1
            ok, want_s = abs(rel + DASHPSY_AT0) <= tol, f'{DASHPSY_AT0} (+-{tol:.0f}) behind, in the air'
        elif kind == 'close':
            # + 2 units: one position step (5/3) of rounding (Spider-Man stopped at 103.3 for 103)
            ok, want_s = 0 < rel <= g + tol + 2, f'in front, at most {g + tol + 2:.0f}'
        elif kind == 'gap':
            ok, want_s = abs(rel - g) <= tol, f'{g:.0f} (+-{tol}) in front'
        else:
            return r.true(True, 'spacing at frame 0', 'not set by this setup', f'{rel:.0f}')
        return r.true(ok, 'spacing at frame 0 (units, + = in front)' + ('' if ok else ': WRONG SPACING, the result does not count'),
                      want_s, f'{rel:.1f}')

    def free(r):
        # the attacker must be free on the frame before his first input, or his setup never happens
        o = observe(r)
        if first_att is None or not o or o.get('f1') is None:
            return r.true(True, 'attacker free', 'nothing to check', '-')
        act = o['act_at'](first_att - 1)
        # hit by the defender's move from frame 1 on, before his input: that is the cell's result (a
        # reversal active on 2 or 3 beats the frame-4 throw: measured, Akuma, Ken, Captain America)
        hit = next((f for f, k in o['events'] if k == 'att_hit' and 1 <= f < first_att), None)
        if hit is not None:
            return r.true(True, 'attacker free', f'hit by the defender on frame {hit}, before his input on {first_att}', 'the result')
        if up_mv:
            # the same where the defender's move throws him, is blocked by him, or leaps over him (his held → is then a guard)
            got = next((f for f, k in o['events'] if k in ('att_thrown', 'att_block') and 1 <= f < first_att), None)
            if got is not None or (act == ACT_GUARD and first_att > 1):
                return r.true(True, 'attacker free', f"stopped by the defender's move before his input on {first_att}", 'the result')
        # after the slam he falls free and calls the assist in the air, as test_wakeup.py has it
        ok_acts = FREE_ACTS + (AIR_FREE_ACTS if cell.get('kd') == 'slam' else ())
        # or free on the input's own frame: the input lands on his first free frame, as a player's would (measured:
        # Iceman's sweep ends on -27, he stands up from -26, and the assist called on -26 hits on 2 as modelled)
        if act not in ok_acts and o['act_at'](first_att) in ok_acts:
            return r.true(True, f'attacker free on frame {first_att}, his first input\'s frame', 'stand/walk/crouch', f"act {o['act_at'](first_att)}")
        return r.true(act in ok_acts, f'attacker free on frame {first_att - 1}' + ('' if act in ok_acts else ': WRONG SETUP, the result does not count'),
                      'stand/walk/crouch' + (', or falling free after the slam' if cell.get('kd') == 'slam' else ''), f'act {act}')

    # the blade's frame isn't checked: it depends on where Psylocke comes in from (measured: 2 in
    # test_wakeup.py's corner, 3 from a ground call mid-screen, 5 called in the air after the slam
    # mid-screen); the events record when it landed
    return matches, frame, spacing, free, at is not None and bool(want) and cell['a'] not in ('psy', 'dashpsy')


# --- the tests --------------------------------------------------------------------------
# cells to check first in the game, (tag, slug, defence, setup, True Reversals)
PRIORITY = {
    # charge reversals: the command is still whole on frame 1, so the special comes out then without
    # True Reversals (allchars.ts isCharge; measured: Guile's kick hits on 7, Charlie's shell on 7)
    ('def', 'guile', 'srk', 'meaty', False),
    ('def', 'guile', 'srk', 'meaty', True),
    ('def', 'charlie', 'srk', 'meaty', False),
}
def register(tag, slug, half, att, de, p1, p2):
    pair = dict(half['pair'], de=de['slug'])     # the defender: per-defender setup calibrations
    for cell in half['cells']:
        a, d, tr = cell['a'], cell['d'], cell['tr']
        if d == 'tag':
            continue                      # Magneto's are test_pair_tag.py's, against every defender
        title = f"{tag} {slug}: {d} vs {a}" + (' (True Reversals)' if tr else '')
        feats = ['true_reversal'] if tr else []
        try:
            if cell['short'] in ('n/a', '?'):
                raise Skip(cell['title'])
            if att['slug'] in NO_KNOCKDOWN and att['slug'] not in LAUNCHER:
                raise Skip(f"{att['name']}'s sweep doesn't knock down: {NO_KNOCKDOWN[att['slug']]}")
            if not att['moves']['sweep'] and att['slug'] not in LAUNCHER:
                raise Skip(f"{att['name']} has no normal that knocks down (a throw doesn't leave him lying down)")
            if attacker_events(a, att, pair)[0] is None:
                raise Skip(f"no spacing: the pair data has none for this setup ({a})")
            lead_ok(attacker_events(a, att, pair)[1] + defender_events(d, de, tr), de, d == 'roll')
            if not KD['lies'].get(att['slug'], True) and any(
                    send_at(e[0], de['getUp'] + rise_extra(att['slug'], cell.get('kd', 'sweep'))) < 0 for e in attacker_events(a, att, pair)[1] + defender_events(d, de, tr)):
                raise Skip(f"{att['name']}'s sweep leaves the defender no lying down, and this cell's inputs start before the get-up")
        except Skip as e:
            manual('wakeup_all', title, f'not playable: {e}', features=feats)
            continue

        def body(s, a=a, d=d, tr=tr, cell=cell, title=title):
            conseq = follow_up(cell, att, de, half['tables'], title)
            # a throw's damage comes after the throw animation (Ken's: past frame 70)
            thrower = att['slug'] if cell['ev']['k'] == 'thrR' else de['slug'] if cell['ev']['k'] == 'thrM' else None
            throw_w = THROW_WINDOW_ATT.get(thrower, THROW_WINDOW)
            up_mv = up_row(de['slug'], d)     # (what they do, throws and hypers too, is not known beforehand)
            setup(s, a, d, att, de, pair, tr, conseq, window=(330 if up_mv['hyper'] else 170) if up_mv and a in ('bait', 'late') else 150 if up_mv else throw_w if cell['ev']['k'] in ('thrR', 'thrM') else WINDOW,
                  kd=cell.get('kd', 'sweep'))
            gap, a_ev = attacker_events(a, att, pair)
            # a held direction takes effect whenever he is free (the throws' walk-in); a press doesn't
            first_att = min((e[0] for e in a_ev if e[2] == 'seq'), default=None)
            back = next((e[0] for e in a_ev if e[2] == 'hold' and e[3] == 4), None) if SPACE_RULE.get(a, ('gap',))[0] == 'back' else None
            walked = att.get('walkBack', 0) * (1 - back) if back is not None and back <= 0 else 0.0
            matches, frame, spacing, free, timed = judge(cell, (att['slug'], 'psylocke', de['slug']), gap, first_att, conseq, walked)
            s.check('setup spacing', spacing)
            s.check('setup: attacker free', free)
            s.check(f"as the matrix says: {asc(cell['short'])}", matches)
            if timed:
                s.check("on the matrix's frame", frame)

        test('wakeup_all', title, features=feats, p1=p1, p2=p2, timeout=2600)(body)
        if (tag, slug, d, a, tr) in PRIORITY:
            test('wakeup_priority', title, features=feats, p1=p1, p2=p2, timeout=2600)(body)


if WAKE.is_dir() and (WAKE / 'ryu.json').exists() and (WAKE / 'magneto.json').exists():
    ryu = json.loads((WAKE / 'ryu.json').read_text(encoding='utf-8'))['character']
    mag = json.loads((WAKE / 'magneto.json').read_text(encoding='utf-8'))['character']
    for f in sorted(WAKE.glob('*.json')):
        if f.name == 'index.json':
            continue
        doc = json.loads(f.read_text(encoding='utf-8'))
        c = doc['character']
        slug = c['slug']
        if slug != 'psylocke':
            p2 = team(slug, 'psylocke')
        else:
            p2 = team(slug)
        doc['asAttacker']['tables'] = {'M': doc['punish']['attOnRyu'], 'R': doc['punish']['ryuOnAtt']}
        doc['asDefender']['tables'] = {'M': doc['punish']['magOnDef'], 'R': doc['punish']['defOnMag']}
        register('att', slug, doc['asAttacker'], c, ryu, team('ryu', 'ken', 'akuma'), p2)
        if slug != 'ryu':                 # Magneto against Ryu is "att magneto"
            register('def', slug, doc['asDefender'], mag, c, team(slug), team('magneto', 'psylocke', 'storm'))

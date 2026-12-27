"""The design page's wake-up explorer, played in the game: Ryu waking up against Magneto
(with Psylocke's alpha assist), one test per cell of the explorer's matrix.

What the explorer says comes from wakeup_matrix.json, which wakeup_matrix.ts writes from
web/src/design/engine.ts: regenerate it when the explorer's rules change.

Each test:
  1. Magneto hard-knocks Ryu down, in real play: cr.HP, up-forward (a super jump after him),
     j.LK, air dash forward, j.LP, j.HP. The j.HP slams Ryu to the floor.
  2. The frame the slam lands is the anchor; nothing is poked. Ryu lies there for the
     slam's landing (12 frames) and gets up (30): his frame 1, his first free one, comes CAL
     frames after the anchor. Magneto lands soon after him and plays the setup from there.
     When the framework offers it, the state is saved while Ryu falls from the j.HP
     (s.checkpoint) and every later test loads it instead of playing the knockdown again.
  3. The game's extra "turbo" frames are switched off (vs_sys_work.speed_rate = 0,
     s_play.c play_move), so each screen frame is one game frame and inputs land on the
     frame they are meant for.
  4. Both points and Psylocke are logged every frame. The checks find Ryu's real frame 1 in
     the log, sort out what happened (hit, block, throw, push block ...) and compare it with
     the explorer's verdict, and with the frame the explorer gives.

Timings marked CALIBRATE are first guesses, to be set from a run's log.
"""
import json
import os
import re
from pathlib import Path

from dsl import test, VS

HERE = Path(__file__).resolve().parent
MATRIX = json.loads((HERE / 'wakeup_matrix.json').read_text(encoding='utf-8'))

P1 = 'ryu+ken+akuma'
# the call cells (the explorer's call switch): Ryu does his row's option and calls Captain Commando
# (Captain Corridor, type β) in his second slot, the same struct slot as Ken. A1 on frames -12 and
# -11: kept 16 frames, Captain jumps in on frame 1 (measured). The call goes through in the same
# command check as a True Reversals press and is read first; True Reversals then runs the check
# again, so the Shoryuken still starts on frame 1 (test_tr_assist.py)
P1_ASSIST = 'ryu+captain_commando:b+akuma'
CAP = 2                               # side 1's first assist's struct slot
CALL = [(-12, 1, 'seq', [(5, ['A1'], 2)])]
P2 = 'magneto+psylocke+storm'         # Psylocke's assist type: alpha (the default), the Psy-Blade
RYU, MAG, PSY = 0, 1, 3               # struct slots: side 1 point, side 2 point, side 2's 2nd

GAME_TIMER = 0x8C26825C              # SystemWork.game_timer0: its parity picks which side moves first
PARITY = 0
SPEED_RATE = VS + 0x30                # vs_sys_work.speed_rate: an extra game frame every n (6/4/2)
U = 5 / 3                             # game x units per sprite dot (DOT_X)

# Player struct fields not in dsl.FIELDS (include/pl_work.h)
R1, GUARD_BACK = 0x005, 0x1DD
ACT_GET_UP, ACT_GUARD, ACT_NML, ACT_SPECIAL, ACT_AIR_DASH, ACT_ESCAPE = 0x11, 0x12, 0x14, 0x15, 0x1A, 0x1B
PL_CAUGHT, PL_DAMAGE = 2, 3
# free: able to act and guard. Stand, walk, land, crouching (going down, down, standing up),
# turning, and in the air (air guard). Not the pre-jumps (2, 0x0D): no guard there. Landing and
# standing up are animations any input leaves (measured: act 4 goes straight to walk, pre-jump
# or crouch, and lasts 22 frames only when nothing is pressed)
FREE_ACTS = (0x00, 0x01, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0E)

CAL = 42                              # from the slam's landing to Ryu's frame 1: 12 on the floor, 30 rising
LAG = 2                               # an input set on a screen frame shows in the game 2 frames on (measured)
WINDOW = 140                          # frames after frame 1 that are judged (room for both to recover and the follow-up)

# The knockdown's air combo: the height Magneto must reach after the launcher before j.LK
# (60 and 120 work, 90 doesn't), and the frames into the air dash before j.LP
COMBO_Y = 60
COMBO_DASH = 1                        # frames into the air dash before j.LP


# --- the setups -----------------------------------------------------------------
# Frames as the explorer counts them (1 = Ryu's first free frame). Magneto lands from the
# knockdown about 118 units (71 dots) from Ryu around frame -25, and every setup starts there.
# Each event is (frame, port, op, ...): 'seq' a button sequence [(numpad, [buttons], frames)],
# 'hold' a direction (and buttons) held from then on, 'release'.
# Magneto lands on Ryu's frame -25 (measured in all 137 cells: his act 4, y 0); the setups'
# inputs start on the frame after it, -24, and every setup's spacing and press checks are tuned
# and checked from there
LANDED = -24                          # the first frame the setups' inputs are sent for


def press(*b, n=2):
    return [(5, list(b), n)]


def mash(btns, first, last, every=2):
    return [(f, 1, 'seq', press(*btns, n=1)) for f in range(first, last + 1, every)]


def magneto(a):
    """-> (the explorer's spacing in dots, for the report; [events])"""
    lk = [(2, [], 2), (2, ['LK'], 2), (5, [], 1)]          # crouch, then LK: cr.LK
    sj = [(2, [], 2), (8, [], 3), (5, [], 1)]              # down, up: super jump
    step = [(LANDED, 2, 'hold', 6), (LANDED + 3, 2, 'release')]   # in to ~108 units (65 dots)
    if a == 'meaty':
        return 65, step + [(-2, 2, 'seq', lk)]             # LK on frame 0: startup 2, active frame 1
    if a == 'crhp':
        # crouch, then HP on frame -5: the launcher's startup 7, active frame 1
        return 65, step + [(-7, 2, 'seq', [(2, [], 2), (2, ['HP'], 2), (5, [], 1)])]
    if a == 'slp':
        return 65, step + [(-1, 2, 'seq', press('LP'))]    # startup 3
    if a == 'late':
        return 65, step + [(3, 2, 'seq', lk)]              # LK on frame 5, active frame 6
    ad = lambda d: [(d, ['LP', 'HP'], 2), (5, [], 1)]     # air dash (LP+HP): only above y ~150
    if a == 'tjf':
        # super jump; the air dash down-forward from y ~160 meets him in front; j.LK pressed with ↓
        # held (measured)
        return 150, [(-17, 2, 'seq', sj), (-7, 2, 'seq', ad(3)), (-2, 2, 'seq', [(2, ['LK'], 2), (5, [], 1)])]
    if a == 'tjx':
        # a super jump forward and the air dash down-forward carry him over: more than 14 dots
        # (23 units) behind Ryu before Ryu's frame 1 runs, j.HK active and reaching back (measured).
        # The j.HK on -7 stops the dash 25.5 units (15 dots) behind on frame 0: past the turn line
        # and inside the 29 dots its box reaches a turned crouch from. On -6 it stopped at 33 units
        # (20 dots), and the reach missed the Shoryuken's turned crouch by under a dot (measured).
        sjf = [(2, [], 2), (9, [], 3), (5, [], 1)]
        return 105, [(LANDED, 2, 'seq', sjf), (-10, 2, 'seq', ad(3)), (-7, 2, 'seq', press('HK'))]
    if a in ('thr4', 'thr1'):
        # walks in from landing; Ryu's push box stops him at ~90 units, in throw range
        return 48, [(LANDED, 2, 'hold', 6), (int(a[3]), 2, 'seq', [(6, ['HP'], 2), (5, [], 1)])]
    if a == 'bait':
        return 70, [(-5, 2, 'hold', 4), (60, 2, 'release')]   # holding back: he blocks
    if a == 'dashpsy':
        # Psylocke as he lands, a jump forward and an air dash forward over Ryu: behind him on
        # frame 1, the blade on frame 2 (measured)
        return 200, [(-26, 2, 'seq', press('A1')), (-22, 2, 'seq', [(9, [], 3), (5, [], 1)]),
                     (-8, 2, 'seq', ad(6))]
    raise KeyError(a)


# Ryu's options that crouch on frame 1: the front tri-jump is timed a frame earlier for them
TJF_CROUCH = ('cg', 'pb', 'mash', 'srk_f2')


UP = {r['id']: r for r in json.loads((HERE.parents[1] / 'web/src/design/truelow.json').read_text(encoding='utf-8'))['rows']['ryu']}


def ryu(d):
    """-> [events] (frames as the explorer counts them), and whether it rolls"""
    held = {'sg': 4, 'cg': 1, 'xg': 6, 'ub': 7, 'nj': 8, 'fj': 9}
    if d in held:
        return [(-10, 1, 'hold', held[d]), (WINDOW, 1, 'release')]
    if d in ('cnj', 'cfj'):
        # the chicken guard: ↑ or ↗ through the pre-jump (a jump from frame 1), then ← from frame
        # 5, his first frame off the ground; tracked, so ← stays away from Magneto over a cross-up
        return [(-10, 1, 'hold', 8 if d == 'cnj' else 9), (5, 1, 'thold', 4), (WINDOW, 1, 'release')]
    if d == 'tech':
        # →+HP from frame 5 (the latest throw in the matrix) through the throw-break window (a
        # break registers by 27), then stop and guard (←): the tech as players do it
        return [(-10, 1, 'hold', 6)] + mash(['HP'], 5, 29) + [(30, 1, 'hold', 4), (WINDOW, 1, 'release')]
    if d == 'pb':
        # from frame 3: a press on frame 1 is lost without the assist's call, and with it is a back dash, which can't guard
        return [(-10, 1, 'hold', 1)] + mash(['LP', 'HP'], 3, 29) + [(WINDOW, 1, 'release')]
    if d == 'srk':
        # the motion in the get-up's last 10 frames, LP on frames -4 and -3; then ↘ held
        return [(-8, 1, 'seq', [(6, [], 2), (2, [], 2), (3, ['LP'], 2)]), (-2, 1, 'hold', 3),
                (WINDOW, 1, 'release')]
    if d == 'srk_f2':
        # the original game's best: the motion as the get-up ends (→ on -2, ↓ on 0, ↘ on 2) and
        # LP on frame 2, the first frame a special can start without True Reversals; then ↘ held
        return [(-2, 1, 'seq', [(6, [], 2), (2, [], 2), (3, ['LP'], 2)]), (4, 1, 'hold', 3),
                (WINDOW, 1, 'release')]
    if d == 'mash':
        # LP every other frame: a press on frame 1 itself is lost (Ryu is still finishing the
        # get-up when that frame's input is read), so the first jab comes out on frame 2
        return [(-10, 1, 'hold', 2)] + mash(['LP'], -4, 30) + [(WINDOW, 1, 'release')]
    if d == 'tag':
        # LP+LK on the same frame, a tag (test_wakeup_tag.py gives the presses): nothing held
        return []
    if d == 'roll':
        # ← ↙ ↓ + a button while he lies there (sjump_ukemi_ck, during the damage): three tries.
        # The roll is taken only as he lands (dm_buttobi_down, dm_slam_down), so lying here it does nothing
        return [(f, 1, 'seq', [(4, [], 2), (1, [], 2), (2, ['LK'], 3), (5, [], 1)]) for f in (-41, -33, -25)]
    if d in UP:
        # ↑ on frame 1, then a move on frame 2 (truelow.json): each step held until the next
        return [(f, 1, 'hold', st, *b) for f, st, b in UP[d]['steps']]
    raise KeyError(d)


# --- the consequence ------------------------------------------------------------------
# A cell where one side gains has that side act on it: the gainer's follow-up must hit
# (and do damage). Frames are the explorer's; CALIBRATE marks a first guess to be swept.
def crmash(btn, port, first, last, every=2):
    """crouch + btn, pressed every `every` frames"""
    return [(f, port, 'seq', [(2, [btn], 1), (2, [], 1)]) for f in range(first, last + 1, every)]


def jpress(btn, f):
    return [(f, 1, 'seq', press(btn, n=2))]


def lpmash(port, first, last, every=2):
    """standing LP pressed every `every` frames (Magneto's: the long s.LP blast)"""
    return [(f, port, 'seq', press('LP', n=1)) for f in range(first, last + 1, every)]


def dash(port, f):
    """a forward dash (→ → )"""
    return [(f, port, 'seq', [(6, [], 1), (5, [], 1), (6, [], 3)])]


# Each follow-up ends with the press that hits, then Magneto guards (standing against the tech
# mash, whose stepping punch is an overhead): the advantage at the end is then the follow-up's
# own, not that of presses mashed after it.
CONSEQ = {
    # Magneto guards the stepping punch (blocked on 27), is free on 71 and Ryu on 77: his s.LP
    # (3 frames) hits Ryu's recovery on 74 (measured; cr.LK is too short there, s.HK too slow)
    ('tech', 'bait', False): ('M', 68, [(68, 2, 'release')] + [(g, 2, 'seq', press('LP', n=1)) for g in range(68, 73, 2)] + [(76, 2, 'hold', 4)]),
    # the blocked Shoryuken pushes Magneto ~220 units away; Ryu lands on 49 and isn't free until
    # ~104: Magneto walks in from 34 and his cr.LK hits the landing on 51 (measured)
    # Magneto is free on 33: an s.LP pressed then hits the rising Ryu on 35 (2 damage), the
    # earliest punish (s.punish's pick in the all-pairs tests); walking in and cr.LK on the
    # landing hits on 51 for 11 instead
    ('srk', 'bait', True): ('M', 33, [(33, 2, 'release')] + lpmash(2, 33, 33) + [(37, 2, 'hold', 1)]),
    # Swept follow-ups for cells where one side was ahead (measured; see the explorer's text).
    # Magneto lands from the tri-jump j.LK on 12, 10 ahead: cr.LK hits the standing guard on 15
    ('sg', 'tjf', False): ('M', 12, crmash('LK', 2, 12, 15) + [(17, 2, 'hold', 1)]),
    ('ub', 'tjf', False): ('M', 12, crmash('LK', 2, 12, 15) + [(17, 2, 'hold', 1)]),
    # the blocked cross-up: Magneto free on 16, 9 ahead; cr.LK hits on 19 (and beats the tech mash)
    ('xg', 'tjx', False): ('M', 16, crmash('LK', 2, 16, 19) + [(21, 2, 'hold', 1)]),
    ('fj', 'tjx', False): ('M', 16, crmash('LK', 2, 16, 19) + [(21, 2, 'hold', 1)]),
    ('cfj', 'tjx', False): ('M', 16, crmash('LK', 2, 16, 19) + [(21, 2, 'hold', 1)]),
    ('tech', 'tjx', False): ('M', 16, crmash('LK', 2, 16, 19) + [(21, 2, 'hold', 4)]),
    # Magneto blocks the jabs and is free on 27; Ryu, jabbing, is crouching about 195 units away,
    # inside the 222 units Magneto's cr.LP reaches into a crouch: it hits on 33 with no dash
    # (s.punish's pick; a dash and cr.LK only hit on 35)
    # pressed on 27, Magneto's first free frame, it hits on 30 (a press on 28 starts nothing)
    ('mash', 'bait', False): ('M', 27, crmash('LP', 2, 27, 27) + [(32, 2, 'hold', 1)]),
    # without True Reversals the Shoryuken is pressed on frame 2, a frame after the True Reversals
    # one: blocked, Magneto is free on 34 and his s.LP punishes
    ('srk', 'bait', False): ('M', 34, [(34, 2, 'release')] + lpmash(2, 34, 34) + [(38, 2, 'hold', 1)]),
    # the blocked s.LP leaves Magneto 2 ahead: cr.LK from 19 is active on 21, inside Ryu's guard
    # stun, and the low beats the standing guard (and comes before the up-back jump on 23); then
    # he guards
    ('sg', 'slp', False): ('M', 19, crmash('LK', 2, 19, 19) + [(23, 2, 'hold', 1)]),
    ('ub', 'slp', False): ('M', 19, crmash('LK', 2, 19, 19) + [(23, 2, 'hold', 1)]),
}
# The cells where a side is ahead but has nothing that lands are even, with the measured reason
# (played out the same way, nothing lands):
#   - Ryu blocking the s.HK (←, ↙, ↖): 10 frames ahead but ~255 units away;
#   - ↑/↗ jumps over a meaty or late low, ↖ over the late one: Magneto recovers ~frame 14-18
#     and Ryu lands ~52;
#   - ↙+LP+HP vs bait: the cr.HP is blocked and pushes Magneto ~285 units away;
#   - True Reversals Shoryuken vs dash+assist: it whiffs and Magneto lands ~240 units behind.
# The push blocks (vs meaty, vs s.HK) show their consequence as the push: Magneto ends 100+
# units further away (observe(): 'push').


# The launcher's hit confirm, the infinite's setup: after the meaty cr.HP launches Ryu, Magneto
# holds up through the hit stop (the launcher's super jump cancel, as the knockdown's own combo
# does it), presses j.HK on LAUNCH_HK, which hits on the explorer's ev.confirm (23), and air dashes
# ↘ (LP+HP) on LAUNCH_AD, in its hit stop (earlier, the dash cancels the j.HK before it hits:
# the 'hk probe' tests in test_wakeup_hit.py); he lands on 67
LAUNCH_HK, LAUNCH_AD = 17, 25
LAUNCH = [(2, 2, 'hold', 8), (LAUNCH_HK, 2, 'seq', [(8, ['HK'], 2), (8, [], 1)]),
          (LAUNCH_AD, 2, 'seq', [(3, ['LP', 'HP'], 2), (3, [], 2), (5, [], 1)]), (LAUNCH_AD + 8, 2, 'release')]


def launch_hit(o, start):
    """the first frame from `start` on where Ryu loses health again: the air combo's j.LK"""
    hp = None
    for v, d in o['log']:
        if 'r_hp' in d:
            if hp is not None and d['r_hp'] < hp and o['fr'](v) >= start:
                return o['fr'](v)
            hp = d['r_hp']
    return None


# --- the script -------------------------------------------------------------------
def pt(s, slot, off, typ='u8'):
    return s.c[slot].field(off, typ)


def emit(s, events, window=WINDOW):
    """The events in frame order, with waits between: frame f happens CAL + f - 1 - LAG
    screen frames after the anchor. The test ends `window` frames after frame 1."""
    cur = 0
    for f, port, op, *rest in sorted(events, key=lambda e: e[0]):
        t = max(0, CAL + f - 1 - LAG)
        if t > cur:
            s.wait(t - cur)
            cur = t
        pad = s.p1 if port == 1 else s.p2
        if op == 'seq':
            pad.seq(rest[0], wait=False)
        elif op == 'hold':
            pad.hold(*rest)
        elif op == 'thold':
            pad.hold(rest[0], track=True)    # a direction kept relative to where Magneto is
        elif op == 'release':
            pad.release()
    end = CAL + window
    if end > cur:
        s.wait(end - cur)


def setup(s, a, d, cy=None, cd=None, mag_ev=None, at=None, parity=None, follow=(), cell_id=None, after_cp=None, cap=False):
    cy = COMBO_Y if cy is None else cy
    cd = COMBO_DASH if cd is None else cd
    if os.environ.get('WAKEUP_NOFOLLOW') == '1':
        # the first exchange alone: no follow-up, so the advantage is the one after the block,
        # hit or throw (wakeup_results.py --first); the cells' checks then fail where the
        # follow-up is the verdict, which that run ignores
        follow = ()
    if mag_ev is None:
        _, mag_ev = magneto(a)
        if a == 'tjf' and d in TJF_CROUCH:
            # the j.LK timed for a standing Ryu reaches a crouch a frame late (measured: hit on 2);
            # one frame earlier it meets the crouch on frame 1
            mag_ev = [(e[0] - 1,) + tuple(e[1:]) for e in mag_ev]
    s.pin(SPEED_RATE, 8, 0)
    s.neutral()
    s.watch('w', r_act=s.c[RYU].act, r_r1=pt(s, RYU, R1), r_hp=s.c[RYU].health,
            r_gb=pt(s, RYU, GUARD_BACK, 's8'), r_x=s.c[RYU].x, r_y=s.c[RYU].y,
            m_act=s.c[MAG].act, m_r1=pt(s, MAG, R1), m_hp=s.c[MAG].health, m_gb=pt(s, MAG, GUARD_BACK, 's8'),
            m_x=s.c[MAG].x, m_y=s.c[MAG].y,
            p_be=s.c[PSY].be, p_act=s.c[PSY].act, p_r1=pt(s, PSY, R1), p_hp=s.c[PSY].health, p_x=s.c[PSY].x,
            r_dir=pt(s, RYU, 0x1D2), r_nml=pt(s, RYU, 0x1E8),
            r_gt=s.c[RYU].guard_timer, m_gt=s.c[MAG].guard_timer,
            **({'c_be': s.c[CAP].be, 'c_act': s.c[CAP].act} if cap else {}))
    # 1. the hard knockdown: cr.HP launches; up-forward follows him (a super jump toward him);
    #    j.LK (holding down), an air dash straight forward, j.LP, j.HP chained: the heavy ends
    #    the air combo and slams Ryu to the floor
    m_act = s.c[MAG].act
    # pl_list_set moves side game_timer0 & 1 first: line the frame up so the knockdown
    # always lands on the same order (a throw on frame 4 depends on it)
    s.until(f'u32({GAME_TIMER:#x}) % 2 == {PARITY if parity is None else parity}', 5, 'the move order')
    s.close_in(70, port=1)               # Ryu walks in, so the combo ends mid-screen, not in his corner
    s.p2.seq([(2, [], 2), (2, ['HP'], 3), (5, [], 1)])
    s.until(f'{pt(s, RYU, R1)}=={PL_DAMAGE}', 30, 'cr.HP launches Ryu')
    s.p2.hold(9)                         # held through the hit-stop until he leaves the ground
    s.until(f'{s.c[MAG].y}>{cy}', 60, 'Magneto follows him up')
    s.p2.hold(2)
    s.p2.seq([(2, ['LK'], 2), (2, [], 1)])
    s.until(f'{m_act}~={ACT_NML}', 60, 'j.LK over')
    s.p2.seq([(6, ['LP', 'HP'], 2), (6, [], 1)])
    s.until(f'{m_act}=={ACT_AIR_DASH}', 30, 'air dash')
    s.wait(cd)
    s.p2.release()
    s.p2.seq([(5, ['LP'], 2), (5, [], 3)] + [(5, ['HP'], 1), (5, [], 1)] * 8)
    # 2. The state every test starts from: Ryu falling from the j.HP, about 25 frames before
    #    he lands, with no input pending. (The save lands 2-18 frames after this step, so it
    #    can't wait for the landing: Magneto acts about 18 frames after it.)
    if hasattr(s, 'clip_start'):
        # with --video, film from here (the knockdown checkpoint) in every test, resumed or not
        s.clip_start()
    if hasattr(s, 'checkpoint') and os.environ.get('WAKEUP_NOCP') != '1':
        # WAKEUP_NOCP=1 plays every test from the fight's start instead (for --video: a test
        # resumed from the checkpoint isn't filmed)
        s.checkpoint()
    if cell_id:
        # names the test in session.log (after the checkpoint, so a resumed test logs it too):
        # wakeup_results.py pairs it with the test's VIDEO line to place the moments in its clip
        s.mark('cell:' + cell_id)
    if after_cp:
        after_cp(s)                      # pokes for this test alone (a meter, say), after the shared save
    # the anchor is a game event, so it's the same frame however late the save came
    s.until(f'{s.c[RYU].y}<=0', 90, 'the slam lands')
    s.mark('anchor')
    # judged until 25 frames after the last input, or after the explorer's frame
    follow = list(follow)
    # the length counts every input, the dropped release below too: a follow-up must not make
    # the cell shorter than it is without one (it cut the Psylocke-hit cells off before Ryu got up)
    ev = mag_ev + [e for e in ryu(d) if e[2] != 'release'] + follow
    window = min(WINDOW, max([e[0] for e in ev] + [at or 0, 1]) + 60)   # 60: room to measure who recovers first
    if os.environ.get('WAKEUP_NOFOLLOW') == '1':
        window = WINDOW   # the first exchange's advantage: judged long enough for both to recover
    if follow:
        # the gainer's own hold ends where its follow-up starts
        first = min(e[0] for e in follow)
        port = follow[0][1]
        mag_ev = [e for e in mag_ev if not (e[1] == port and e[2] == 'release' and e[0] >= first)]
    emit(s, mag_ev + [e if e[2] != 'release' else (window, *e[1:]) for e in ryu(d)] + follow, window)
    s.unwatch('w')
    s.unpin(SPEED_RATE)


# --- reading the log ------------------------------------------------------------------
ASCII = str.maketrans({'←': '<-', '→': '->', '↑': 'up', '↓': 'down', '↖': 'up-back', '↗': 'up-fwd',
                       '↙': 'down-back', '↘': 'down-fwd', '—': '-', '–': '-'})


def asc(t):
    return str(t).translate(ASCII)


def rows(r):
    """[(vbl, {key: value})] of the watch, every logged change."""
    return [(v, d) for v, _, d in r.watches.get('w', [])]


def observe(r):
    """What happened, by the explorer's frame numbers (frame 1 = Ryu's first free frame)."""
    log = rows(r)
    anchor = r.marks.get('anchor', (None,))[0]
    if not log or anchor is None:
        return None
    # frame 1: the frame the get-up ends (act leaves 0x11)
    f1, up = None, False
    for v, d in log:
        if v < anchor:
            continue
        if d['r_act'] == ACT_GET_UP and d['r_r1'] == 0:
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
    fr = lambda v: v - f1 + 1
    o = {'f1': f1, 'cal': f1 - anchor, 'events': [],
         'gap0': abs(base.get('m_x', 0) - base.get('r_x', 0))}

    def first(pred, key):
        prev = None
        for v, d in log:
            if v < f1 - 3 or v > f1 + WINDOW:
                prev = d
                continue
            if pred(d, prev):
                o[key] = fr(v)
                o['events'].append((fr(v), key))
                return
            prev = d

    # a hit is the hit reaction, not lost health: a blocked special or assist chips
    first(lambda d, p: d['r_r1'] == PL_DAMAGE, 'ryu_hit')
    first(lambda d, p: d['r_r1'] == PL_CAUGHT, 'ryu_thrown')
    first(lambda d, p: d['r_gb'] == 20 and (p is None or p['r_gb'] != 20), 'ryu_block')
    first(lambda d, p: d['m_r1'] == PL_DAMAGE, 'mag_hit')
    first(lambda d, p: d['m_r1'] == PL_CAUGHT, 'mag_thrown')
    first(lambda d, p: d['m_gb'] == 20 and (p is None or p['m_gb'] != 20), 'mag_block')
    first(lambda d, p: d['p_r1'] == PL_DAMAGE, 'psy_hit')
    first(lambda d, p: d['r_act'] == ACT_ESCAPE or d['m_act'] == ACT_ESCAPE, 'tech')
    first(lambda d, p: d['r_act'] in (ACT_NML, ACT_SPECIAL) and d['r_r1'] == 0, 'ryu_attacks')
    first(lambda d, p: d['m_act'] in (ACT_NML, ACT_SPECIAL) and d['m_r1'] == 0, 'mag_attacks')
    first(lambda d, p: d['r_y'] > 1 and d['r_r1'] == 0, 'ryu_airborne')
    # a push block: after Ryu's block, Magneto ends up at least 100 units further away
    if 'ryu_block' in o:
        b = o['ryu_block'] + f1 - 1
        gap0 = next((abs(d['m_x'] - d['r_x']) for v, d in log if v >= b), None)
        later = [abs(d['m_x'] - d['r_x']) for v, d in log if b < v <= b + 45]
        if gap0 is not None and later and max(later) - gap0 > 100:
            o['push'] = o['ryu_block']
    o['events'].sort()
    if 'c_act' in base or any('c_act' in d for v, d in log):
        # the call: the Corridor started (Captain's special act) or not, and how it met Magneto
        cor = next((fr(v) for v, d in log if v >= f1 and d.get('c_act') == ACT_SPECIAL), None)
        at37 = {k for f, k in o['events'] if f == 37}
        o['cap'] = ('leave' if cor is None else 'hit' if 'mag_hit' in at37 else 'block' if 'mag_block' in at37
                    else 'whiff')
    o['log'], o['fr'] = log, fr
    o['anchor'] = anchor
    # damage: every drop in health from frame 0 on, added up (Training refills health, so a
    # drop is measured from wherever the refill had got to)
    def lost(k):
        hp = [base.get(k)] + [d[k] for v, d in log if v > f1 - 1]   # the log holds changes only
        hp = [x for x in hp if isinstance(x, (int, float))]
        return sum(max(0, a - b) for a, b in zip(hp, hp[1:]))
    o['damage'] = {who: lost(k) for who, k in (('ryu', 'r_hp'), ('magneto', 'm_hp'), ('psylocke', 'p_hp')) if k in base}
    # frame advantage after the first contact (a hit or a block on either point): the frame
    # each is free again, standing, walking, crouching, or guarding with no guard stun left.
    # Positive: Magneto is free first, by that many frames
    # (Psylocke's hit counts: Ryu's Shoryuken through her blade is the exchange)
    hits = [f for f, k in o['events'] if k in ('ryu_hit', 'ryu_block', 'mag_hit', 'mag_block', 'psy_hit')]
    o['adv'] = None
    if hits:
        o['adv'], o['free'] = advantage(o, hits[0])
    o['end'] = end_state(o)
    return o


CONTACTS = ('ryu_hit', 'ryu_block', 'mag_hit', 'mag_block', 'psy_hit', 'ryu_thrown', 'mag_thrown', 'tech')


def end_state(o):
    """Where the exchange leaves them: from the last contact (frame 1 with none), each side's
    first free frame, and both positions on each of those frames (x, y in game units; gap: the
    distance between them). The explorer's neutral rule reads it."""
    last = max([f for f, k in o['events'] if k in CONTACTS] or [1])
    c = last + o['f1'] - 1
    rf, mf = free_after(o['log'], 'r_', c), free_after(o['log'], 'm_', c)

    def at(v):
        cur = None
        for w, d in o['log']:
            if w > v:
                break
            cur = d
        return None if cur is None else {'rx': cur['r_x'], 'ry': cur['r_y'], 'mx': cur['m_x'], 'my': cur['m_y'],
                                         'gap': round(abs(cur['m_x'] - cur['r_x']), 1)}
    return {'last': last, 'free': {'ryu': o['fr'](rf) if rf else None, 'magneto': o['fr'](mf) if mf else None},
            'at_ryu': at(rf) if rf else None, 'at_mag': at(mf) if mf else None}


def free_after(log, pre, c):
    """the first frame after vblank c a press starts a move. Guarding, that is the frame after
    the guard timer reads 0: he can guard on that frame but is still in the guard action, and a
    press starts nothing (measured: Magneto's timer reads 0 on 71, his s.LP
    starts on 72)"""
    for v, d in log:
        if v > c and d[pre + 'r1'] == 0:
            if d[pre + 'act'] in FREE_ACTS:
                return v
            if d[pre + 'act'] == ACT_GUARD and d[pre + 'gt'] == 0:
                return v + 1
    return None


def advantage(o, frame):
    """-> (Ryu's free frame - Magneto's, {who: free frame}), both counted from explorer frame
    `frame`; (None, None) when either is still busy at the end"""
    c = frame + o['f1'] - 1
    rf, mf = free_after(o['log'], 'r_', c), free_after(o['log'], 'm_', c)
    if rf is None or mf is None:
        return None, None
    return rf - mf, {'ryu': o['fr'](rf), 'magneto': o['fr'](mf)}


def expected(cell):
    """The explorer's event -> (what must be seen, what must not, the frame it gives)."""
    ev = cell['ev']
    k = ev['k']
    at = ev.get('at')
    if k == 'hitR':
        return ['ryu_hit'], ['ryu_block'] if not ev.get('pre') else [], at
    if k == 'blk':
        return (['ryu_block', 'push'] if ev.get('pb') else ['ryu_block']), ['ryu_hit', 'ryu_thrown'], at
    if k == 'thrR':
        return ['ryu_thrown'], [], at
    if k == 'tech':
        return ['tech'], ['ryu_hit'], at
    if k == 'thrM':
        return ['mag_thrown'], ['ryu_hit', 'ryu_thrown'], at
    if k == 'hitM':
        # the stepping punch on a Magneto held by the Corridor: Ryu was hit first (the call cells)
        return ['mag_hit'], ([] if ev.get('by') == 'step' else ['ryu_hit', 'ryu_thrown']), at
    if k == 'hitPsy':
        return ['psy_hit'], ['mag_hit'], at
    if k == 'trade':
        return ['mag_hit', 'ryu_hit'], [], at
    if k == 'punish':
        return ['ryu_attacks'] + (['mag_block'] if ev.get('blocked') else []), ['mag_hit'], None
    if k == 'race':
        return [], ['ryu_hit'], at
    return [], ['ryu_hit', 'ryu_thrown', 'mag_hit'], None      # esc, none


def slug(title):
    """tools/autotest/run.py's clip folder name for a test title (clip_dir)"""
    return re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')[:70]


def moments(o):
    """Screen frames (vblanks) of the moments a clip of the cell labels: the slam landing,
    Ryu's frame 1, the first contact, the consequence and the last frame judged."""
    vbl = lambda f: None if f is None else o['f1'] + f - 1
    contact = next((f for f, k in o['events'] if k in ('ryu_hit', 'ryu_block', 'ryu_thrown', 'mag_hit',
                                                       'mag_block', 'mag_thrown', 'psy_hit')), None)
    c = o.get('conseq') or {}
    after = c.get('hit') or o.get('push') or None
    return {'anchor': o.get('anchor'), 'f1': o['f1'], 'contact': vbl(contact), 'consequence': vbl(after),
            'end': o['log'][-1][0] if o['log'] else None}


def record(cell, o, ok, on_frame):
    """One cell's measured result, for tests/autotest/wakeup_results.py to collect."""
    return {'attacker': 'magneto', 'assist': 'psylocke', 'defender': 'ryu',
            'a': cell['a'], 'd': cell['d'], 'tr': cell['tr'], 'call': cell.get('call', False), 'cap': o.get('cap'),
            'explorer': {'side': cell['side'], 'short': cell['short'], 'title': cell['title'], 'ev': cell['ev']},
            'events': o['events'], 'damage': o.get('damage'), 'adv': o.get('adv'), 'free': o.get('free'),
            'consequence': o.get('conseq'), 'vbl': moments(o), 'setup': o.get('setup'),
            'gap0': round(o['gap0'], 1), 'end': o.get('end'),
            'pass': bool(ok), 'on_frame': on_frame}


DAMAGE_OF = {'hitR': 'ryu', 'thrR': 'ryu', 'hitM': 'magneto', 'thrM': 'magneto', 'hitPsy': 'psylocke'}


def hit_after(o, who, start):
    """The first frame from `start` on where `who` ('r_' or 'm_') is in the hit reaction."""
    for v, d in o['log']:
        if o['fr'](v) >= start and d[who + 'r1'] == PL_DAMAGE:
            return o['fr'](v)
    return None


# The setup guards. A cell counts only if the setup it was meant to test happened: the spacing
# on frame 0 (Ryu's last get-up frame) within SPACING_TOL of the attack's target, and Magneto
# free (not attacking, guarding or hit) on the frame before his first button press. Each setup
# is deterministic (the move order is pinned), so a miss means the setup changed: the cell then
# fails as "does not count", never passes.
SPACING = {'meaty': 104, 'crhp': 104, 'slp': 104, 'late': 104, 'tjf': 72, 'tjx': 26,
           'thr4': 90, 'thr1': 90, 'bait': 144, 'dashpsy': 86}   # units, measured
SPACING_TOL = 3


def first_press(a):
    """The explorer frame of Magneto's first button press in the attack's inputs."""
    _, ev = magneto(a)
    fs = [e[0] for e in ev if (e[2] == 'seq' and any(b for _, b, _ in e[3])) or (e[2] == 'hold' and len(e) > 4 and e[4])]
    return min(fs) if fs else None


def setup_ok(r, o, a):
    """-> (ok, why): the setup guards for attack a."""
    why = []
    want = SPACING.get(a)
    if want is not None and abs(o['gap0'] - want) > SPACING_TOL:
        why.append(f"spacing on frame 0 {o['gap0']:.0f} units, target {want} +-{SPACING_TOL}")
    f = first_press(a)
    if f is not None:
        # the press is sent LAG frames before the frame it is meant for: check the frame before it
        v = o['f1'] + f - 1 - LAG - 1
        row = None
        for vv, d in o['log']:
            if vv <= v:
                row = d
        if row is None or row['m_r1'] != 0 or row['m_act'] in (ACT_NML, ACT_SPECIAL, ACT_GUARD):
            why.append(f"Magneto not free before his first press (frame {f - LAG - 1}: "
                       f"act {row and row['m_act']}, r1 {row and row['m_r1']})")
    return not why, '; '.join(why)


def judge(cell, conseq=None, cut=None, launch=False):
    want, never, at = expected(cell)

    def matches(r):
        o = observe(r)
        if o is None:
            return r.true(False, 'the log', 'a watch log and the anchor', 'none')
        if o['f1'] is None:
            return r.true(False, "Ryu's frame 1", 'the get-up ending', 'never seen')
        good, why = setup_ok(r, o, cell['a'])
        o['setup'] = {'ok': good, 'why': why or None}
        if not good:
            r.say('RESULT ' + json.dumps(record(cell, o, False, None)))
            return r.true(False, 'the setup (the result does not count)', 'the planned spacing and a free Magneto', why)
        r.say(f"explorer: {asc(cell['short'])}: {asc(cell['title'])}")
        r.say(f"seen (frame: event): {', '.join(f'{f}: {k}' for f, k in o['events']) or 'nothing'}")
        r.say(f"frame 1 came {o['cal']} frames after the anchor (CAL {CAL}); "
              f"spacing on frame 0: {o['gap0']:.0f} units ({o['gap0'] / U:.0f} dots)")
        seen = lambda k: f'frame {o[k]}' if k in o else 'not seen'
        ok = all([r.true(k in o, k, 'seen', seen(k)) for k in want])
        upto = conseq[1] if conseq else cut
        # a punish after a block is named as the block (the explorer's first level ends before
        # it): what happens from the punish on, the Corridor included, is the second step's
        if cell['ev']['k'] == 'punish' and cell['ev'].get('blocked') is not None:
            upto = cell['ev']['at'] if upto is None else min(upto, cell['ev']['at'])
        before = lambda k: k in o and (upto is None or o[k] < upto)
        ok = all([r.true(not before(k), k, 'not seen' + (f' before frame {upto}' if upto else ''), seen(k)) for k in never]) and ok
        victim = DAMAGE_OF.get(cell['ev']['k'])
        if victim:
            ok = r.true((o.get('damage') or {}).get(victim, 0) > 0, f'damage to {victim}', '> 0', (o.get('damage') or {}).get(victim)) and ok
        o['conseq'] = None
        if conseq:
            gainer, start, _ = conseq
            who, loser = ('m_', 'magneto') if gainer == 'R' else ('r_', 'ryu')
            f = hit_after(o, who, start)
            o['conseq'] = {'gainer': 'ryu' if gainer == 'R' else 'magneto', 'from': start, 'hit': f,
                           'damage': (o.get('damage') or {}).get(loser)}
            if f is not None:
                # the advantage at the end: both counted from the follow-up's hit, not from the
                # first contact (that mixed Magneto's free frame before his follow-up with Ryu's
                # after it)
                o['adv'], o['free'] = advantage(o, f)
            ok = r.true(f is not None, f"the consequence: {o['conseq']['gainer']} hits from frame {start}", 'a hit', f) and ok
        if cell['ev']['k'] == 'race':
            r.say('race: ' + ('thrown' if 'ryu_thrown' in o else 'escaped'))
        got = o.get(want[0]) if want else None
        on_frame = None if not (at is not None and want) else (got is not None and abs(got - at) <= 1)
        if launch:
            f = launch_hit(o, LAUNCH_HK)
            o['conseq'] = {'gainer': 'magneto', 'from': 2, 'hit': f, 'damage': (o.get('damage') or {}).get('ryu')}
            ok = r.true(f is not None, f'the confirm: j.HK from frame {LAUNCH_HK} hits the launched Ryu', f"a hit on {cell['ev']['confirm']}", f) and f == cell['ev']['confirm'] and ok
        if os.environ.get('WAKEUP_TRACE') == '1':   # every frame's watch, from frame -2 (a debugging aid)
            r.say('TRACE ' + json.dumps([[o['fr'](v), d] for v, d in o['log'] if o['fr'](v) >= -2]))
        r.say('RESULT ' + json.dumps(record(cell, o, ok, on_frame)))
        return ok

    def frame(r):
        o = observe(r)
        if not o or o.get('f1') is None or not want:
            return r.true(True, 'frame', 'nothing to time', '-')
        got = o.get(want[0])
        return r.true(got is not None and abs(got - at) <= 1, f'{want[0]} frame', f'{at} (+-1)', got)

    def captain(r):
        o = observe(r)
        if not o or o.get('f1') is None:
            return r.true(False, 'frame 1', 'seen', None)
        return r.true(o.get('cap') == cell.get('cap'), "Captain Commando's Corridor", cell.get('cap'), o.get('cap'))

    return matches, frame, at is not None and bool(want), captain


DEF = {d['id']: d for d in MATRIX['defences']}
ATK = {a['id']: a for a in MATRIX['attacks']}

for cell in MATRIX['cells']:
    a, d, tr, call = cell['a'], cell['d'], cell['tr'], cell.get('call', False)
    if d == 'tag':
        continue                         # test_wakeup_tag.py plays the raw tag's row
    if tr and d != 'srk':
        continue                         # True Reversals only changes the Shoryuken row
    title = f"{d} vs {a}" + (' (True Reversals)' if tr else '') + (' (call)' if call else '')

    def body(s, a=a, d=d, cell=cell, title=title, call=call):
        conseq = CONSEQ.get((d, a, cell['tr']))
        follow = conseq[2] if conseq else ()
        # the first level ends where Magneto's follow-up starts: what it does is judged by the
        # consequence check, never as the cell's own outcome
        cut = conseq[1] if conseq and conseq[0] == 'M' else None
        # a hit confirm (the launcher's hit): Magneto goes on with the air combo
        launch = cell['ev'].get('confirm') is not None
        if launch:
            cut = 2
        if launch:
            follow = LAUNCH + (CALL if call else [])
        elif call:
            # Magneto plays the cell's follow-up without the call where he has one (the check
            # counts it while the cell is still his), else he guards once his setup is done
            follow = list(conseq[2]) if conseq and conseq[0] == 'M' else \
                [(max(20, max(e[0] for e in magneto(a)[1]) + 2), 2, 'hold', 1)]
            conseq = conseq if conseq and conseq[0] == 'M' and cell['side'] == 'M' else None
            follow += CALL
        elif not conseq and cell['side'] == 'M' and cell['ev'].get('k') == 'hitR':
            # after his hit Magneto guards, as a player who isn't continuing would: left standing
            # there, Ryu's own mash hit him back and the clip showed a trade. Crouching against
            # jabs and cr.HP; standing against the tech mash, whose stepping punch hits a crouch
            follow = [(cell['ev']['at'] + 2, 2, 'hold', 4 if d == 'tech' else 1)]
        # without True Reversals the Shoryuken is pressed on frame 2, the earliest it can start
        setup(s, a, 'srk_f2' if d == 'srk' and not cell['tr'] else d, at=cell['ev'].get('at'), follow=follow,
              cell_id=slug(title), cap=call)
        matches, frame, timed, captain = judge(cell, conseq, cut, launch)
        s.check(f"as the explorer says: {asc(cell['short'])}", matches)
        if timed:
            s.check('on the explorer\'s frame', frame)
        if call:
            s.check("Captain Commando as the explorer says", captain)

    test('wakeup', title, features=['true_reversal'] if tr else [], p1=P1_ASSIST if call else P1, p2=P2,
         timeout=2400)(body)






"""Demo clips of Silver Samurai's teleport (samurai_teleport), for the Reclaimed Assets highlight.

    python tools/autotest/run.py --file demo_teleport --video        the pictures
    python tools/autotest/record_sound.py --file demo_teleport      then the game's sound

Each test is one clip, filmed from its first step: Touki: Ikazuchi turning his lightning element
on, then the teleports. That step is marked for record_sound.py (each test runs from its own
start, no shared checkpoint, so both runs play the same). The checks read every frame of the
watch and name each step the clip must show, so a clip that shows the wrong thing is caught
before it goes in the video:

  demo: each place     the five places in turn, each where its button puts him.
  demo: out of attacks a standing HP and a crouching LK that hit Ryu, a jumping HK that hits
                       him, each cancelled into the teleport; then three teleports in a row
                       from one jump, never landing between them.
  demo: hit after      a teleport over his head into a jumping HK, one behind him into a standing
                       HP, one in front into a crouching LK: each hits Ryu as soon as he is free.
  demo: hit cancel     a teleport over his head into a jumping HK that hits, cancelled on the hit
                       into a teleport behind him and a standing HP; then one in front into a
                       crouching LK.

Inputs (tools/samurai_teleport.py): forward, down, down-forward + a kick. Where he comes
back is picked by the button held as he forms again: none over the opponent's head, LP
above to the left, HP above to the right, LK on the ground to the left, HK to the right.
"""
import re

from dsl import test
from record_sound import dsl_mark

P1 = 'silver_samurai+ken+akuma'
OURS = 0x20          # pl_sp_type of the teleport
SPECIAL = 0x15       # act: a special
TELE = '623'


def lightning(s, title):
    """The clip's start (marked for the sound), then Touki: Ikazuchi (down, down-back, back + LP,
    1 bar): his element is lightning."""
    s.clip_start()
    mark = dsl_mark(re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-'))
    if mark:
        s.touch(mark)
    s.meter(0, bars=5, infinite=True)
    s.p1.motion('214', 'LP')
    s.wait(150)
    s.neutral(300)
    s.watch('w', vbl='VBL()', act=s.pt[0].act, sp=s.pt[0].field(0x1E9), x=s.pt[0].x, y=s.pt[0].y,
            ox=s.pt[1].x, shown=s.pt[0].field(0x12C), ohs=s.pt[1].hitstop)


def tele(s, place=None, d=None, after=60):
    """One teleport: the motion + LK, then `place` held while he is gone (and the stick
    held `d`, for the drift as he starts to fall), then `after` frames to watch."""
    s.p1.motion(TELE, 'LK')
    if place:
        s.p1.hold(d or 5, place)
        s.wait(22)
        s.p1.release()
    elif d:
        s.p1.hold(d)
        s.wait(22)
        s.p1.release()
    s.wait(after)


def teleports(r):
    """Every teleport in the watch, frame by frame: [{gone, back, y_gone, x, y, ox, hit_before}]:
    the frame he vanishes (shown 1 -> 0 in ours) and the frame he forms again (0 -> 1), his
    height as he vanishes, where he forms (and the opponent's x then), and how many frames
    before he vanished Ryu was last hit (hitstop starting), or None."""
    out, cur, prev, last_hit, prev_ohs = [], None, None, None, 0
    for _, _, d in r.watches.get('w', []):
        ours = d['act'] == SPECIAL and d['sp'] == OURS
        if d['ohs'] and not prev_ohs:
            last_hit = d['vbl']
        prev_ohs = d['ohs']
        if prev is not None and ours and prev['shown'] and not d['shown']:
            cur = {'gone': d['vbl'], 'y_gone': d['y'],
                   'hit_before': None if last_hit is None else d['vbl'] - last_hit}
        if prev is not None and cur and ours and not prev['shown'] and d['shown']:
            cur.update(back=d['vbl'], x=d['x'], y=d['y'], ox=d['ox'])
            out.append(cur)
            cur = None
        prev = d
    return out


def place_of(t):
    """Where a teleport put him: 'over', 'LP' (above, left), 'HP' (above, right), 'LK'
    (ground, left), 'HK' (ground, right)."""
    air = t['y'] > 5
    dx = t['x'] - t['ox']
    if air and abs(dx) < 20:
        return 'over'
    if air:
        return 'LP' if dx < 0 else 'HP'
    return 'LK' if dx < 0 else 'HK'


@test('samurai_teleport', 'demo: each place', p1=P1, timeout=1800)
def _(s):
    lightning(s, 'demo: each place')
    s.wait(30)
    tele(s, None, after=70)          # over the opponent's head
    tele(s, 'LP', after=70)          # above, to the left
    tele(s, 'HP', after=70)          # above, to the right
    tele(s, 'LK', after=50)          # on the ground, to the left
    tele(s, 'HK', after=60)          # on the ground, to the right

    def places(r):
        got = [place_of(t) for t in teleports(r)]
        return r.true(got == ['over', 'LP', 'HP', 'LK', 'HK'], 'the five places',
                      "over the head, above left, above right, ground left, ground right", got)
    s.check('each place in turn', places)


HIT_WINDOW = 40      # frames from the attack's hit to the vanish, at most


@test('samurai_teleport', 'demo: out of attacks', p1=P1, timeout=2400)
def _(s):
    lightning(s, 'demo: out of attacks')
    # a standing HP that hits Ryu, cancelled into the teleport: on the ground behind him
    s.close_in(70)
    s.wait(10)
    s.p1.press('HP', frames=3)
    s.until(f'{s.pt[1].hitstop}>0', 30, "s.HP hits Ryu")
    tele(s, 'HK', after=50)
    # a crouching LK that hits, into the teleport back to the left
    s.close_in(70)
    s.wait(10)
    s.p1.press('LK', frames=3, d=2)
    s.until(f'{s.pt[1].hitstop}>0', 30, "cr.LK hits Ryu")
    tele(s, 'LK', after=50)
    # a jump in: the jumping HK hits Ryu, then the teleport over his head
    s.close_in(150)
    s.wait(10)
    s.p1.jump(9)
    s.until(f'{s.pt[0].y}>40', 30, 'in the air')
    s.p1.press('HK', frames=3)
    s.until(f'{s.pt[1].hitstop}>0', 40, "j.HK hits Ryu")
    tele(s, None, after=80)
    # three in a row from one jump: each puts him in the air with a fresh jump, so he never lands
    s.neutral(300)
    s.wait(10)
    s.p1.jump(8)
    s.until(f'{s.pt[0].y}>30', 30, 'in the air')
    s.mark('chain')
    for place in (None, 'HP'):       # each the moment the last ends and he falls (its fresh jump)
        tele(s, place, after=0)
        s.until(f'{s.pt[0].act}~={SPECIAL}', 90, 'falling after the teleport')
        s.wait(2)
    tele(s, 'LP', after=70)

    def from_attacks(r):
        ts = teleports(r)
        got = [(place_of(t), t['y_gone'] > 5, t['hit_before']) for t in ts[:3]]
        ok = (len(ts) >= 3 and all(h is not None and h <= HIT_WINDOW for _, _, h in got)
              and [a for _, a, _ in got] == [False, False, True])
        return r.true(ok, 'out of attacks', 'three teleports, each within '
                      f'{HIT_WINDOW} frames of a hit on Ryu: two from the ground, one from the air',
                      got)

    def in_a_row(r):
        start = r.marks['chain'][0]
        ts = [t for t in teleports(r) if t['gone'] >= start]
        rows = [d for _, _, d in r.watches.get('w', [])]
        landed = None
        if len(ts) >= 3:
            landed = any(d['y'] <= 0.5 for d in rows if ts[0]['gone'] <= d['vbl'] <= ts[2]['back'])
        got = (len(ts), [round(t['y_gone']) for t in ts], landed)
        return r.true(len(ts) == 3 and all(t['y_gone'] > 5 for t in ts) and landed is False,
                      'three in a row', 'three teleports from one jump, all in the air, no landing',
                      got)
    s.check('out of ground and jumping attacks that hit', from_attacks)
    s.check('three in a row from one jump', in_a_row)


HIT_AFTER = 24       # frames from the teleport's end (free to act) to the attack's hit, at most
                     # (the jumping HK's includes his fall from over Ryu's head)


def tele_then(s, place, attack, d=5, low=None):
    """A teleport, then `attack` (d: the stick) the moment it ends; `low`: in the air, wait
    until he has fallen that low first (so the jumping attack meets Ryu)."""
    tele(s, place, after=0)
    s.until(f'{s.pt[0].act}~={SPECIAL}', 90, 'the teleport over')
    if low is not None:
        s.until(f'{s.pt[0].y}<{low}', 60, 'falling onto Ryu')
    s.p1.press(attack, frames=3, d=d)
    s.until(f'{s.pt[1].hitstop}>0', 40, f'{attack} hits Ryu')
    s.neutral(300)


@test('samurai_teleport', 'demo: hit after', p1=P1, timeout=1800)
def _(s):
    lightning(s, 'demo: hit after')
    tele_then(s, None, 'HK', low=200)    # over his head, a jumping HK as he falls
    tele_then(s, 'HK', 'HP')             # on the ground behind him, a standing HP
    tele_then(s, 'LK', 'LK', d=2)        # on the ground in front, a crouching LK

    def hits(r):
        ts = teleports(r)
        rows = [d for _, _, d in r.watches.get('w', [])]
        got = []
        for t in ts[:3]:
            after = [d for d in rows if d['vbl'] > t['back']]
            end = next((d['vbl'] for d in after if not (d['act'] == SPECIAL and d['sp'] == OURS)), None)
            hit, prev = None, 1
            for d in after:
                if d['ohs'] and not prev:
                    hit = d['vbl']
                    break
                prev = d['ohs']
            got.append({'place': place_of(t), 'back': t['back'], 'free': end, 'hit': hit,
                        'from_back': None if hit is None else hit - t['back'],
                        'from_free': None if hit is None or end is None else hit - end})
        ok = (len(ts) == 3 and [g['place'] for g in got] == ['over', 'HK', 'LK']
              and all(g['from_free'] is not None and 0 <= g['from_free'] <= HIT_AFTER for g in got))
        return r.true(ok, 'a hit after each teleport', 'over the head, behind, in front: each attack '
                      f'hits Ryu within {HIT_AFTER} frames of the teleport ending', got)
    s.check('hits Ryu as he forms again', hits)


CANCEL_WINDOW = 20   # frames from the air attack's hit to the next teleport's start, at most


@test('samurai_teleport', 'demo: hit cancel', p1=P1, timeout=1800)
def _(s):
    lightning(s, 'demo: hit cancel')
    # over his head; as he falls, a jumping HK hits Ryu
    tele(s, None, after=0)
    s.until(f'{s.pt[0].act}~={SPECIAL}', 90, 'the teleport over')
    s.until(f'{s.pt[0].y}<200', 60, 'falling onto Ryu')
    s.p1.press('HK', frames=3)
    s.until(f'{s.pt[1].hitstop}>0', 40, 'j.HK hits Ryu')
    s.mark('air_hit')
    # cancelled on hit into a teleport behind him, then a standing HP
    tele(s, 'HK', after=0)
    s.until(f'{s.pt[0].act}~={SPECIAL}', 90, 'the teleport over')
    s.p1.press('HP', frames=3)
    s.until(f'{s.pt[1].hitstop}>0', 40, 's.HP hits Ryu')
    s.neutral(300)
    # a teleport in front, then a crouching LK
    tele_then(s, 'LK', 'LK', d=2)

    def first_hit(rows, after):
        prev = 1
        for d in rows:
            if d['vbl'] > after:
                if d['ohs'] and not prev:
                    return d['vbl']
                prev = d['ohs']
        return None

    def cancel(r):
        rows = [d for _, _, d in r.watches.get('w', [])]
        ts = teleports(r)
        hit = first_hit(rows, ts[0]['back']) if ts else None
        start = None if hit is None else next(
            (d for d in rows if d['vbl'] >= hit and d['act'] == SPECIAL and d['sp'] == OURS), None)
        landed = None if start is None else any(
            d['y'] <= 0.5 for d in rows if hit <= d['vbl'] <= start['vbl'])
        got = {'air_hit': hit, 'y_at_hit': next((round(d['y']) for d in rows if d['vbl'] >= (hit or 0)), None),
               'teleport_start': start and start['vbl'], 'y_at_start': start and round(start['y']),
               'gap': None if start is None else start['vbl'] - hit, 'landed': landed}
        ok = (hit is not None and got['y_at_hit'] > 5 and start is not None and landed is False
              and got['y_at_start'] > 5 and got['gap'] <= CANCEL_WINDOW)
        return r.true(ok, 'the air hit cancelled into a teleport', 'the jumping HK hits Ryu in the air '
                      f'and the next teleport starts within {CANCEL_WINDOW} frames, before he lands', got)

    def hits(r):
        rows = [d for _, _, d in r.watches.get('w', [])]
        ts = teleports(r)
        got = [{'place': place_of(t), 'back': t['back'], 'hit': first_hit(rows, t['back'])} for t in ts[:3]]
        ok = (len(ts) == 3 and [g['place'] for g in got] == ['over', 'HK', 'LK']
              and all(g['hit'] is not None and g['hit'] - g['back'] <= 40 for g in got))
        return r.true(ok, 'a hit out of each teleport', 'over the head, behind, in front: each attack '
                      'hits Ryu within 40 frames of him forming again', got)
    s.check('the air hit is cancelled into the next teleport', cancel)
    s.check('hits Ryu out of each teleport', hits)

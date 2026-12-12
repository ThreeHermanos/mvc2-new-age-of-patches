"""The frame data the wake-up explorer uses, measured in the game.

The explorer (web/src/design/engine.ts) times every cell from move data read off the disc
(web/src/design/frames.ts): when a move's hit boxes come out (startup), for how long (active),
how long the whole move lasts (total), and from those, how far ahead the attacker is when it
is blocked. These tests play each move in a fight and measure the same numbers from the
game's own state, frame by frame:

  - the move starts on the frame the fighter's action becomes an attack (0x14 a normal,
    0x15 a special), and ends on the first frame it is something else;
  - its hit boxes are out on the frames whose box set (frame_box, +0x1C0) has an attack box,
    the test frames.ts makes on the disc's data. cg_atck_flag (+0x14A) is no use for this:
    it holds 0x80 from the move's first frame to its last active one, then 0x40.

startup counts the move's first frame as 1, as frames.ts does. The block tests have Ryu hold
back against Magneto's wake-up normals. Guard stun is guard_timer (+0x1DE), which counts down
after the hitstop; Ryu can act the frame after it reaches 0, even though he is still in his
guard action. The advantage is Ryu's first free frame minus Magneto's.

The explorer's numbers come from wakeup_matrix.json ("moves", "block_adv", "srk_land"), which
wakeup_matrix.ts writes from frames.ts and engine.ts.
"""
import json
from pathlib import Path

from dsl import test, VS

HERE = Path(__file__).resolve().parent
MATRIX = json.loads((HERE / 'wakeup_matrix.json').read_text(encoding='utf-8'))
MOVES, BLOCK_ADV, SRK_LAND = MATRIX['moves'], MATRIX['block_adv'], MATRIX['srk_land']

P1 = 'ryu+ken+akuma'
P2 = 'magneto+psylocke+storm'
RYU, MAG, PSY = 0, 1, 3
SPEED_RATE = VS + 0x30                # one game frame per screen frame, as in test_wakeup.py
CG_ATCK = 0x14A                       # cg_atck_flag: 0x80 from the move's first frame to its last active one, then 0x40
GUARD_TIMER = 0x1DE                   # guard_timer: guard stun, counted down after the hitstop (pl_main.c act_guard_hold)
FRAME_BOX = 0x1C0                     # frame_box: the current frame's box set (u16 box numbers)
ATTACK_ACTS = (0x14, 0x15)            # a normal, a special
ACT_GUARD = 0x12


def seq(*steps):
    return list(steps)


DOWN = (2, [], 3)
# key: (who, port, inputs, what the explorer calls it)
WHIFFS = {
    'magCrLK': (MAG, 2, seq(DOWN, (2, ['LK'], 2), (2, [], 30)), "Magneto's cr.LK"),
    'magSLP': (MAG, 2, seq((5, ['LP'], 2)), "Magneto's s.LP"),
    'magSHK': (MAG, 2, seq((5, ['HK'], 2)), "Magneto's s.HK"),
    'magSHP': (MAG, 2, seq((5, ['HP'], 2)), "Magneto's s.HP"),
    'ryuCrLP': (RYU, 1, seq(DOWN, (2, ['LP'], 2), (2, [], 30)), "Ryu's cr.LP"),
    'ryuSHP': (RYU, 1, seq((5, ['HP'], 2)), "Ryu's s.HP"),
    'ryuStepHP': (RYU, 1, seq((6, ['HP'], 2)), "Ryu's stepping punch (→+HP)"),
    'ryuSrkL': (RYU, 1, seq((6, [], 2), (2, [], 2), (3, ['LP'], 2)), "Ryu's Shoryuken (LP)"),
    'ryuCrHP': (RYU, 1, seq(DOWN, (2, ['HP'], 2), (2, [], 40)), "Ryu's cr.HP (↙+LP+HP in a crouch; no explorer data)"),
}
# Magneto's wake-up normals blocked by Ryu: (key, inputs, Ryu's guard direction)
BLOCKS = {
    'magCrLK': (seq(DOWN, (2, ['LK'], 2), (2, [], 30)), 1),
    'magSLP': (seq((5, ['LP'], 2)), 4),
    'magSHK': (seq((5, ['HK'], 2)), 4),
}


def stun_of(m):
    """frames.ts: the guard stun of a move, by its level when the record gives none."""
    rec = m.get('rec') or {}
    return rec.get('guardStun') or {1: 11, 2: 14}.get(rec.get('level'), 18)


def rows(r):
    return [(v, d) for v, _, d in r.watches.get('w', [])]


def timeline(r, who):
    """vblank -> {key: value}, filled in for every vblank from the first logged one."""
    log = rows(r)
    if not log:
        return {}
    out, cur = {}, {}
    i = 0
    for v in range(log[0][0], log[-1][0] + 1):
        while i < len(log) and log[i][0] <= v:
            cur = {**cur, **log[i][1]}
            i += 1
        out[v] = dict(cur)
    return out


def boxed(d, pre):
    """An attack box is out: frames.ts's test on the frame's box set. Entry 0 is an attack
    box; entry 1 is one too unless 0x8000 marks it as the box a throw catches."""
    b0, b1 = d[pre + 'b0'], d[pre + 'b1']
    return bool((b0 & 0x1FFF) or (not (b1 & 0x8000) and (b1 & 0x1FFF)))


def measure(r, pre):
    """(startup, active, total, end of the 0x80 flag) of the first attack after the 'go'
    mark, for the fighter whose watch keys start with pre."""
    t = timeline(r, pre)
    go = r.marks.get('go', (None,))[0]
    if not t or go is None:
        return None
    vs = sorted(v for v in t if v >= go)
    start = next((v for v in vs if t[v][pre + 'act'] in ATTACK_ACTS), None)
    if start is None:
        return None
    end = next((v for v in vs if v > start and t[v][pre + 'act'] not in ATTACK_ACTS), None)
    span = [v for v in vs if start <= v < (end or vs[-1] + 1)]
    on = [v for v in span if boxed(t[v], pre)]
    flag = [v for v in span if t[v][pre + 'cg'] & 0x80]
    startup = on[0] - start + 1 if on else 0
    active = on[-1] - on[0] + 1 if on else 0
    return startup, active, (end - start) if end else None, (flag[-1] - start + 1) if flag else None


def watch(s, slots):
    exprs = {}
    for pre, slot in slots.items():
        exprs[pre + 'act'] = s.c[slot].act
        exprs[pre + 'cg'] = s.c[slot].field(CG_ATCK, 'u8')
        exprs[pre + 'hs'] = s.c[slot].hitstop
        exprs[pre + 'gt'] = s.c[slot].field(GUARD_TIMER, 'u8')
        fb = s.c[slot].field(FRAME_BOX, 'u32')
        exprs[pre + 'b0'] = f'u16({fb})'
        exprs[pre + 'b1'] = f'u16({fb}+2)'
    s.watch('w', **exprs)


for key, (who, port, inputs, label) in WHIFFS.items():
    def body(s, key=key, who=who, port=port, inputs=inputs, label=label):
        s.pin(SPEED_RATE, 8, 0)
        s.neutral()
        watch(s, {'a_': who})
        s.mark('go')
        (s.p1 if port == 1 else s.p2).seq(inputs)
        s.wait(70)
        s.unwatch('w')
        s.unpin(SPEED_RATE)
        want = MOVES.get(key)

        def check(r):
            got = measure(r, 'a_')
            if got is None:
                return r.true(False, 'the move', 'an attack after the press', 'none seen')
            st, ac, tot, fl = got
            r.say(f'{label}: measured startup {st}, active {ac}, total {tot}; cg_atck_flag 0x80 to frame {fl}')
            if not want:
                return r.true(True, 'measured', 'no explorer data', f'{st}/{ac}/{tot}')
            r.say(f"explorer (frames.ts): startup {want['startup']}, active {want['active']}, total {want['total']}")
            ok = r.true(st == want['startup'], 'startup', want['startup'], st)
            ok = r.true(ac == want['active'], 'active', want['active'], ac) and ok
            if key == 'ryuSrkL':
                # the action lasts to the landing: the animation, then the fall
                return r.true(tot == SRK_LAND, 'frames to landing (engine.ts SRK_LAND)', SRK_LAND, tot) and ok
            return r.true(tot == want['total'], 'total', want['total'], tot) and ok
        s.check(f'{label} as frames.ts gives it', check)
    test('framedata', f'whiff {key}', features=[], p1=P1, p2=P2, timeout=1200)(body)


for key, (inputs, guard) in BLOCKS.items():
    def body(s, key=key, inputs=inputs, guard=guard):
        s.pin(SPEED_RATE, 8, 0)
        s.neutral()
        s.close_in(70, port=1)
        s.neutral()
        watch(s, {'a_': MAG, 'd_': RYU})
        s.p1.hold(guard)
        s.wait(4)
        s.mark('go')
        s.p2.seq(inputs)
        s.wait(70)
        s.p1.release()
        s.unwatch('w')
        s.unpin(SPEED_RATE)
        m = MOVES[key]

        def check(r):
            t = timeline(r, 'a_')
            go = r.marks.get('go', (None,))[0]
            got = measure(r, 'a_')
            if not t or go is None or got is None:
                return r.true(False, 'the move', 'a blocked attack', 'none seen')
            vs = sorted(v for v in t if v >= go)
            start = next(v for v in vs if t[v]['a_act'] in ATTACK_ACTS)
            contact = next((v for v in vs if t[v]['d_gt'] > 0), None)
            if contact is None:
                return r.true(False, 'block', 'Ryu blocks', 'no guard stun seen')
            stun = max(t[v]['d_gt'] for v in vs if v >= contact)
            # Ryu acts on the frame after the one his guard_timer reaches 0 on; Magneto on the
            # first frame his attack is over (the same rule that gives the whiff's total)
            ryu_free = next((v for v in vs if v > contact and t[v]['d_gt'] == 0), None)
            mag_free = next((v for v in vs if v > start and t[v]['a_act'] not in ATTACK_ACTS), None)
            if mag_free is None or ryu_free is None:
                return r.true(False, 'recovery', 'both free again', f'Magneto {mag_free}, Ryu {ryu_free}')
            ryu_free += 1
            hs_d = sum(1 for v in vs if contact <= v < ryu_free and t[v]['d_hs'] > 0)
            hs_a = sum(1 for v in vs if contact <= v < mag_free and t[v]['a_hs'] > 0)
            frame = contact - start + 1
            adv = ryu_free - mag_free
            want = BLOCK_ADV[key]
            hits = sum(1 for a, b in zip(vs, vs[1:]) if t[b]['d_gt'] > t[a]['d_gt'])
            r.say(f"blocked on the move's frame {frame} (startup {got[0]}), {hits} block(s); hitstop Ryu {hs_d}, Magneto {hs_a}; "
                  f"guard stun {stun} (explorer {stun_of(m)}); Magneto free on move frame {mag_free - start + 1}, "
                  f"Ryu {ryu_free - start + 1}; advantage {adv:+d}")
            ok = r.true(stun == stun_of(m), 'guard stun', stun_of(m), stun)
            ok = r.true(hits == (2 if key == 'magSHK' else 1), 'blocks', 2 if key == 'magSHK' else 1, hits) and ok
            return r.true(adv == want, 'advantage (engine.ts BLOCK_ADV)', f'{want:+d}', f'{adv:+d}') and ok
        s.check('blocked: the explorer\'s advantage', check)
    test('framedata', f'block {key}', features=[], p1=P1, p2=P2, timeout=1200)(body)

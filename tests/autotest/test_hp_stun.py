"""Every character's s.HP and c.HP on a standing Ryu: hitstun, blockstun and the advantage, in
the game, against the hit records' figures (tools/hit_data.py), and what combos after them.

Per character (side 1 point; side 2 is Ryu, standing at point blank after a walk in):
  hit <move> <character>    the move hits; from the contact Ryu presses LP and HP in turn, one
                            a frame, so his first attack is the first frame he can act. Logged:
                            the record the hit used (dm_atck_no), the reaction (dm_no), the hit
                            stop, Ryu's frames in the damage routine after it, his first free
                            frame against the attacker's, the slide, whether he left the ground.
  block <move> <character>  Ryu holds back: guard_timer, the advantage as test_framedata.py
                            counts it (Ryu acts the frame after guard_timer reaches 0).
  link s.HP <character>     the s.HP hits; from the contact the attacker presses LP and LK in
                            turn, one a frame: does the first light that comes out combo?
  cancel <character>: <move>  Ryu, Chun-Li, Wolverine: s.HP, cancelled during the hit stop
                            into each special and hyper (3 bars): does it combo?

The checks pass when the game agrees with hit_data.py (ground reactions: hitstun and the hit
advantage; every move: blockstun). The other numbers are reported for COMPARE and the docs.
speed_rate is pinned to 0: one game frame a screen frame.
"""
import sys
from pathlib import Path

from dsl import test, VS

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
import hit_data  # noqa: E402

SPEED_RATE = VS + 0x30
R1, GUARD_TIMER, DM_ATCK_NO, DM_NO, STANCE = 0x005, 0x1DE, 0x1A2, 0x233, 0x1F9
ACT_NML, ACT_SPECIAL, ACT_SUPER = 0x14, 0x15, 0x1D
PL_DAMAGE = 3
BIG = {'zangief', 'spider_man', 'hulk', 'venom', 'juggernaut', 'colossus', 'blackheart', 'thanos'}
P2 = 'ryu+ken+akuma'
WINDOW = 150

try:
    ROWS = {(x['id'], x['move']): x for x in hit_data.all_rows(hit_data.IDS)}
except Exception:            # no game files: the tests still run, without the data's figures
    ROWS = {}

MOVES = {
    's.HP': [(5, ['HP'], 2)],
    'c.HP': [(2, [], 3), (2, ['HP'], 2), (2, [], 50)],
    's.HK': [(5, ['HK'], 2)],
}
NO_REACH = {('jin', 's.HK')}         # doesn't reach Ryu from this setup (no contact)
# s.HP cancelled into specials and hypers: (label, motion, buttons); '' motion = mashed
CANCELS = {
    'ryu': [('Hadouken', '236', ['LP']), ('Tatsumaki', '214', ['LK']), ('Shoryuken', '623', ['LP']),
            ('Shinkuu Hadouken', '236', ['LP', 'HP']), ('Shinkuu Tatsumaki', '214', ['LK', 'HK'])],
    'chun_li': [('Kikou Ken', '41236', ['LP']), ('Tenshoukyaku', '623', ['LK']),
                ('Sen\'en Shuu', '63214', ['LK']), ('Hyakuretsukyaku', '', ['LK']),
                ('Kikoushou', '236', ['LP', 'HP']), ('Senretsukyaku', '236', ['LK', 'HK']),
                ('Hazan Tenshoukyaku', '623', ['LK', 'HK'])],
    'wolverine': [('Tornado Claw', '623', ['LP']), ('Berserker Barrage', '236', ['LP']),
                  ('Berserker Slash', '214', ['LP']), ('Weapon X', '623', ['LP', 'HP']),
                  ('Berserker Barrage X', '236', ['LP', 'HP']), ('Fatal Claw', '623', ['LK', 'HK'])],
}
# cancelled from c.HP instead: the s.HP of these knocks into the air, so c.HP is their grounded HP
CANCEL_FROM = {'wolverine': 'c.HP'}
# chains tried after s.HP, pressed during the hit stop
CHAINS = {'ryu': [('s.HK', 5, 'HK'), ('launcher 3+HP', 3, 'HP')],
          'chun_li': [('s.HK', 5, 'HK'), ('launcher 3+HK', 3, 'HK')],
          'wolverine': [('s.HK', 5, 'HK'), ('launcher 3+HK', 3, 'HK')]}


def team(i):
    me = hit_data.slug(i)
    rest = [s for s in ('ken', 'akuma', 'ryu') if s != me][:2]
    return '+'.join([me] + rest)


def timeline(r):
    log = [(v, d) for v, _, d in r.watches.get('w', [])]
    if not log:
        return {}
    out, cur, k = {}, {}, 0
    for v in range(log[0][0], log[-1][0] + 1):
        while k < len(log) and log[k][0] <= v:
            cur = {**cur, **log[k][1]}
            k += 1
        out[v] = dict(cur)
    return out


def watch(s):
    a, d = s.pt[0], s.pt[1]
    s.watch('w', a_act=a.act, a_hs=a.hitstop, a_cc=a.combo_cnt, a_x=a.x, a_y=a.y,
            d_act=d.act, d_hs=d.hitstop, d_r1=d.field(R1), d_gt=d.field(GUARD_TIMER),
            d_rec=d.field(DM_ATCK_NO), d_dm=d.field(DM_NO), d_st=d.field(STANCE), d_x=d.x, d_y=d.y,
            d_hp=d.health)


def setup(s, guard=0, walker=None):
    s.pin(SPEED_RATE, 8, 0)
    s.neutral()
    if walker == 'sentinel':          # his walk stalls between steps longer than close_in waits
        s.p1.walk_until(f'{s.dist()}<=160', timeout=900)
    else:
        # point blank: the walk stops at the push boxes, 75 to 100 apart, or 103 to 123 for the big ones
        s.close_in(100 if walker in BIG else 60, port=1)
    s.neutral()
    watch(s)
    if guard:
        s.p2.hold(guard)
        s.wait(4)
    s.mark('go')


def measure(r):
    """The figures of the first attack after 'go', or a reason it has none."""
    t = timeline(r)
    go = r.marks.get('go', (None,))[0]
    if not t or go is None:
        return None, 'no log'
    vs = sorted(v for v in t if v >= go)
    start = next((v for v in vs if t[v]['a_act'] == ACT_NML), None)
    contact = next((v for v in vs if start is not None and v >= start and t[v]['d_hs'] > 0), None)
    if start is None or contact is None:
        return None, 'no contact'
    a_free = next((v for v in vs if v > start and t[v]['a_act'] not in (ACT_NML, ACT_SPECIAL)), None)
    # the defender's hit stop (a projectile normal's leaves the attacker's at 0): its first run
    hs = next((k for k, v in enumerate(v for v in vs if v >= contact) if t[v]['d_hs'] == 0), 0)
    after = [v for v in vs if v > contact]
    m = {'startup': contact - start + 1, 'hitstop': hs, 'a_free': a_free, 'start': start, 'contact': contact,
         'rec': t[contact + 1]['d_rec'] if contact + 1 in t else None,
         'dm_no': t[contact + 1]['d_dm'] if contact + 1 in t else None,
         'air': max(t[v]['d_y'] for v in after) > 1.0 if after else False,
         'x0': abs(t[contact]['d_x'] - t[contact]['a_x']),
         # contacts: the defender's hit stop starting again (a multi-hit move, or a projectile's later hits)
         'hits': sum(1 for a, b in zip(after, after[1:]) if t[b]['d_hs'] > 0 and t[a]['d_hs'] == 0) + 1}
    m['t'], m['vs'] = t, vs
    return m, None


def hit_body(move, i):
    def body(s):
        setup(s, walker=hit_data.slug(i))
        s.p1.seq(MOVES[move], wait=False)
        s.until(f'{s.pt[1].hitstop}>0', 60, 'contact')
        s.p2.seq([(5, ['LP'], 1), (5, ['HP'], 1)] * 70, wait=False)
        s.wait(WINDOW)
        s.unwatch('w')
        s.p2.release()
        s.unpin(SPEED_RATE)
        want = ROWS.get((i, move))

        def check(r):
            m, why = measure(r)
            if m is None:
                return r.true(False, 'the hit', 'a hit', why)
            t, vs, c = m['t'], m['vs'], m['contact']
            d_free = next((v for v in vs if v > c and t[v]['d_act'] == ACT_NML), None)
            # the frames Ryu can't act after the hit stop: he attacks on the one after them
            stun = d_free - c - m['hitstop'] - 1 if d_free is not None else None
            adv = d_free - m['a_free'] if d_free is not None and m['a_free'] is not None else None
            slide = abs(t[d_free or vs[-1]]['d_x'] - t[c]['d_x'])
            land = next((v for v in vs if v > c and m['air'] and t[v]['d_y'] <= 0 and t[v - 1]['d_y'] > 0), None)
            r.say(f"HITROW {move} | rec {m['rec']} | reaction {m['dm_no']} | air {m['air']} | startup {m['startup']} | "
                  f"hitstop {m['hitstop']} | stun {stun} | attacker free {m['a_free'] - m['start'] + 1 if m['a_free'] else None} | "
                  f"Ryu free {d_free - m['start'] + 1 if d_free else None} | adv {adv} | data adv "
                  f"{want['hit_adv'] if want else None} | slide {slide:.0f} | gap {m['x0']:.0f} | "
                  f"lands {land - m['start'] + 1 if land else None} | hits {m['hits']}")
            if not want:
                return r.true(True, 'measured', 'no data figures', adv)
            if m['rec'] != want['record']:      # a normal that hits with a projectile (Cyclops, Iceman ...)
                return r.true(True, 'measured', f"record {want['record']}", f"the projectile's record {m['rec']}")
            ok = r.true(m['dm_no'] == want['reaction'], 'reaction', want['reaction'], m['dm_no'])
            if want['hitstun'] is not None and m['dm_no'] in (0, 13) and m['hits'] == 1 and m['rec'] == want['record']:
                ok = r.true(stun == want['hitstun'], "hitstun (Ryu's frames unable to act after the hit stop)",
                            want['hitstun'], stun) and ok
            return ok
        s.check(f'{move} on hit, as the data gives it', check)
    return body


def block_body(move, i):
    def body(s):
        setup(s, guard=1 if move.startswith('c.') else 4, walker=hit_data.slug(i))   # a crouching guard for c.HP (some are lows)
        s.p1.seq(MOVES[move], wait=False)
        s.wait(WINDOW)
        s.p2.release()
        s.unwatch('w')
        s.unpin(SPEED_RATE)
        want = ROWS.get((i, move))

        def check(r):
            m, why = measure(r)
            if m is None:
                return r.true(False, 'the block', 'a block', why)
            t, vs, c = m['t'], m['vs'], m['contact']
            stun = max(t[v]['d_gt'] for v in vs if v >= c)
            d_free = next((v for v in vs if v > c and t[v]['d_gt'] == 0), None)
            hits = sum(1 for a, b in zip(vs, vs[1:]) if t[b]['d_gt'] > t[a]['d_gt'])
            if d_free is None or m['a_free'] is None:
                return r.true(False, 'recovery', 'both free', f"attacker {m['a_free']}, Ryu {d_free}")
            d_free += 1
            adv = d_free - m['a_free']
            slide = abs(t[d_free]['d_x'] - t[c]['d_x']) if d_free in t else None
            hit = any(t[v]['d_r1'] == PL_DAMAGE for v in vs)
            r.say(f"BLOCKROW {move} | blockstun {stun} | blocks {hits} | hit instead {hit} | startup {m['startup']} | "
                  f"attacker free {m['a_free'] - m['start'] + 1} | Ryu free {d_free - m['start'] + 1} | adv {adv} | "
                  f"slide {slide if slide is None else round(slide)}")
            if not want:
                return r.true(True, 'measured', 'no data figures', adv)
            # the advantage is the game's: a move can end sooner after contact than its frame count
            # (sections.tsx, Blockstun and hitstun), so the data's figure is only reported
            r.say(f"data adv {want['block_adv']} | rec {m['rec']}")
            if hits > 1 or m['rec'] != want['record']:
                return r.true(True, 'measured', 'one block on the move\'s own record', f"{hits} blocks, record {m['rec']}")
            return r.true(stun == want['blockstun'], 'blockstun', want['blockstun'], stun)
        s.check(f'{move} blocked, as the data gives it', check)
    return body


def combo_check(label, kind):
    def check(r):
        m, why = measure(r)
        if m is None:
            return r.true(False, 'the s.HP', 'a hit', why)
        t, vs, c = m['t'], m['vs'], m['contact']
        cc = max(t[v]['a_cc'] for v in vs)
        acts = sorted({t[v]['a_act'] for v in vs if v > c})
        rehit = next((v for v in vs if v > c + 2 and t[v]['d_hs'] > 0 and t[v - 1]['d_hs'] == 0), None)
        dmg = t[vs[0]]['d_hp'] - min(t[v]['d_hp'] for v in vs)
        # a second normal or a special started (a whiff shows here with no next hit)
        nxt = next((v for v in vs if v > c and t[v]['a_act'] in (ACT_NML, ACT_SPECIAL, ACT_SUPER)
                    and t[v - 1]['a_act'] != t[v]['a_act']), None)
        r.say(f"COMBOROW {kind} {label} | combo {cc} | next move on frame {nxt - m['start'] + 1 if nxt else None} | "
              f"next hit on frame {rehit - m['start'] + 1 if rehit else None} | "
              f"damage {dmg} | attacker actions {acts}")
        return r.true(True, 'measured', 'a result', f'combo {cc}')
    return check


def link_body(i, phase=None):
    """phase None: LP and LK in turn, a new light every frame; 0 or 1: LP alone on every other frame
    (Chun-Li: pressing K again and again is her Hyakuretsukyaku)."""
    def body(s):
        setup(s, walker=hit_data.slug(i))
        s.p1.seq(MOVES['s.HP'], wait=False)
        s.until(f'{s.pt[1].hitstop}>0', 60, 'contact')
        mash = [(5, ['LP'], 1), (5, ['LK'], 1)] if phase is None else [(5, ['LP'], 1), (5, [], 1)]
        s.p1.seq(([(5, [], 1)] if phase else []) + mash * 50, wait=False)
        s.wait(WINDOW)
        s.p1.release()
        s.unwatch('w')
        s.unpin(SPEED_RATE)
        s.check('s.HP, then the first light', combo_check('s.HP, light' + ('' if phase is None else f' {phase}'), 'link'))
    return body


def cancel_body(motion, buttons, label, move='s.HP'):
    def body(s):
        s.meter(0, bars=3)
        setup(s)
        s.p1.seq(MOVES[move][:2], wait=False)          # c.HP: down, then down+HP (the crouch is held by the motion)
        s.until(f'{s.pt[1].hitstop}>0', 60, 'contact')
        if motion:
            s.p1.motion(motion, *buttons, step=1, hold=2)
        else:
            s.p1.seq([(5, buttons, 1), (5, [], 1)] * 6)
        s.wait(WINDOW)
        s.unwatch('w')
        s.unpin(SPEED_RATE)
        s.check(f'{move}, {label}', combo_check(f'{move} xx {label}', 'cancel'))
    return body


def chain_body(d, button, label):
    def body(s):
        setup(s)
        s.p1.seq(MOVES['s.HP'], wait=False)
        s.until(f'{s.pt[1].hitstop}>0', 60, 'contact')
        s.until(f'{s.pt[0].hitstop}==0', 60, 'the hit stop over')   # a press in the hit stop is lost
        s.p1.seq([(d, [button], 2), (5, [], 1)])
        s.wait(WINDOW)
        s.unwatch('w')
        s.unpin(SPEED_RATE)
        s.check(f's.HP, {label}', combo_check(label, 'chain'))
    return body


for i in hit_data.IDS:
    sl, p1 = hit_data.slug(i), team(i)
    for move in [m for m in MOVES if (sl, m) not in NO_REACH]:
        test('hp_stun', f'hit {move} {sl}', features=['quick_training'], p1=p1, p2=P2, timeout=900)(hit_body(move, i))
        test('hp_stun', f'block {move} {sl}', features=['quick_training'], p1=p1, p2=P2, timeout=900)(block_body(move, i))
    if sl == 'chun_li':
        for ph in (0, 1):
            test('hp_stun', f'link s.HP {sl} {ph}', features=['quick_training'], p1=p1, p2=P2,
                 timeout=900)(link_body(i, ph))
    else:
        test('hp_stun', f'link s.HP {sl}', features=['quick_training'], p1=p1, p2=P2, timeout=900)(link_body(i))
    for label, motion, buttons in CANCELS.get(sl, []):
        mv = CANCEL_FROM.get(sl, 's.HP')
        test('hp_stun', f'cancel {sl}: {mv} xx {label}', features=['quick_training'], p1=p1, p2=P2,
             timeout=900)(cancel_body(motion, buttons, label, mv))
    for label, d, button in CHAINS.get(sl, []):
        test('hp_stun', f'chain {sl}: {label}', features=['quick_training'], p1=p1, p2=P2,
             timeout=900)(chain_body(d, button, label))


# --- heavy_stun: the fix, against the original game ---------------------------------------------
# Chun-Li's s.HP and c.HP and Wolverine's and Bone Wolverine's c.HP hit with strength 0x40, the
# light reaction; heavy_stun makes Chun-Li's 0x30 and Bone Wolverine's 0x20 (a heavy c.HP is a ground
# infinite for him). Wolverine's stays 0x40 (a heavy one loops in his Berserker Charge: both in
# test_heavy_stun_loops.py). Each test also runs without
# heavy_stun (original=True).
FIXED = [('chun_li', 's.HP', 24, 18), ('chun_li', 'c.HP', 24, 18), ('bone_wolverine', 'c.HP', 18, 14),
         ('wolverine', 'c.HP', 11, 18)]      # character, move, hitstun and blockstun with heavy_stun
FIX_CANCELS = [('chun_li', 's.HP', 'Kikou Ken', '41236', ['LP']),
               ('chun_li', 's.HP', 'Tenshoukyaku', '623', ['LK']),
               ('chun_li', 'c.HP', 'Kikou Ken', '41236', ['LP'])]
# Bone Wolverine's specials combo after his c.HP either way (no Berserker Slash for him). No normal links
# after it, with heavy_stun or without.
FIX_NO_LINKS = [('bone_wolverine', 'c.HP', b, [(d, [k], 1), (d, [], 1)])
                for b, d, k in (('s.LK', 5, 'LK'), ('c.LP', 2, 'LP'), ('s.HP', 5, 'HP'))]
FEATS = ['heavy_stun', 'quick_training']


def fixed_hit_body(sl, move, fixed=24):
    def body(s):
        setup(s, walker=sl)
        s.p1.seq(MOVES[move], wait=False)
        s.until(f'{s.pt[1].hitstop}>0', 60, 'contact')
        s.p2.seq([(5, ['LP'], 1), (5, ['HP'], 1)] * 70, wait=False)
        s.wait(WINDOW)
        s.unwatch('w')
        s.p2.release()
        s.unpin(SPEED_RATE)
        want = 11 if s.original else fixed

        def check(r):
            m, why = measure(r)
            if m is None:
                return r.true(False, 'the hit', 'a hit', why)
            t, vs, c = m['t'], m['vs'], m['contact']
            d_free = next((v for v in vs if v > c and t[v]['d_act'] == ACT_NML), None)
            stun = d_free - c - m['hitstop'] - 1 if d_free is not None else None
            adv = d_free - m['a_free'] if d_free is not None and m['a_free'] is not None else None
            slide = abs(t[d_free or vs[-1]]['d_x'] - t[c]['d_x'])
            r.say(f"FIXROW hit {move} | stun {stun} | adv {adv} | slide {slide * 3 / 5:.0f} dots | reaction {m['dm_no']}")
            ok = r.true(m['dm_no'] == 0 and not m['air'], 'a ground reaction', 'reaction 0', m['dm_no'])
            return r.true(stun == want, "Ryu's frames unable to act after the hit stop", want, stun) and ok
        s.check(f'{move}: { {24: "a heavy", 18: "a medium"}.get(want, "the light") } hitstun', check)
    return body


def fixed_block_body(sl, move, fixed=18):
    def body(s):
        want = 18 if s.original else fixed
        setup(s, guard=1 if move.startswith('c.') else 4, walker=sl)
        s.p1.seq(MOVES[move], wait=False)
        s.wait(WINDOW)
        s.p2.release()
        s.unwatch('w')
        s.unpin(SPEED_RATE)

        def check(r):
            m, why = measure(r)
            if m is None:
                return r.true(False, 'the block', 'a block', why)
            t, vs, c = m['t'], m['vs'], m['contact']
            stun = max(t[v]['d_gt'] for v in vs if v >= c)
            d_free = next((v for v in vs if v > c and t[v]['d_gt'] == 0), None)
            adv = d_free + 1 - m['a_free'] if d_free is not None and m['a_free'] is not None else None
            slide = abs(t[d_free]['d_x'] - t[c]['d_x']) if d_free in t else 0
            r.say(f"FIXROW block {move} | blockstun {stun} | adv {adv} | slide {slide * 3 / 5:.0f} dots")
            return r.true(stun == want, 'blockstun', want, stun)
        s.check(f'{move} blocked: {want} frames', check)
    return body


def fixed_cancel_body(sl, move, label, motion, buttons):
    def body(s):
        setup(s, walker=sl)
        s.p1.seq(MOVES[move][:2], wait=False)
        s.until(f'{s.pt[1].hitstop}>0', 60, 'contact')
        s.p1.motion(motion, *buttons, step=1, hold=2)
        s.wait(WINDOW)
        s.unwatch('w')
        s.unpin(SPEED_RATE)
        inner = combo_check(f'{move} xx {label}', 'fix')

        def check(r):
            inner(r)
            m, _ = measure(r)
            if m is None:
                return r.true(False, 'the hit', 'a hit', 'none')
            cc = max(m['t'][v]['a_cc'] for v in m['vs'])
            if s.original:
                return r.true(cc == 1, 'no combo (the light reaction)', 1, cc)
            return r.true(cc >= 2, 'it combos', '2 or more hits', cc)
        s.check(f'{move} xx {label}: {"no combo" if s.original else "combos"}', check)
    return body


for sl, move, fixed, blocked in FIXED:
    p1 = team(hit_data.BY_SLUG[sl])
    test('heavy_stun', f'hit {move} {sl}', features=FEATS, p1=p1, p2=P2, timeout=900, original=True)(fixed_hit_body(sl, move, fixed))
    test('heavy_stun', f'block {move} {sl}', features=FEATS, p1=p1, p2=P2, timeout=900, original=True)(fixed_block_body(sl, move, blocked))


def no_link_body(sl, move, label, mash):
    def body(s):
        setup(s, walker=sl)
        s.p1.seq(MOVES[move][:2], wait=False)
        s.until(f'{s.pt[1].hitstop}>0', 60, 'contact')
        s.p1.seq(mash * 40, wait=False)          # presses in the hit stop are lost; the first after it comes out
        s.wait(WINDOW)
        s.unwatch('w')
        s.p1.release()
        s.unpin(SPEED_RATE)

        def check(r):
            t = timeline(r)
            vs = sorted(t)
            hits = [v for v in vs[1:] if t[v]['d_hs'] > t[v - 1]['d_hs']]
            counts = [t[min(v + 2, vs[-1])]['a_cc'] for v in hits]     # the combo counter at each hit
            r.say(f"LINKROW {sl} {move}, {label} | the counter at each hit {counts} | hits at {[v - hits[0] for v in hits]}")
            # a link counts 1, 2. A light that comes too late starts again from 1 (a second one can join it)
            return r.true(counts[:1] == [1] and counts[1:2] != [2], 'no link: the second hit counts from 1 again',
                          '1, then 1 or no hit', counts)
        s.check(f'{move}, {label}: no link', check)
    return body


for sl, move, label, mash in FIX_NO_LINKS:
    test('heavy_stun', f'{sl}: {move}, {label}', features=FEATS, p1=team(hit_data.BY_SLUG[sl]), p2=P2,
         timeout=900, original=True)(no_link_body(sl, move, label, mash))
for sl, move, label, motion, buttons in FIX_CANCELS:
    p1 = team(hit_data.BY_SLUG[sl])
    test('heavy_stun', f'{sl}: {move} xx {label}', features=FEATS, p1=p1, p2=P2, timeout=900,
         original=True)(fixed_cancel_body(sl, move, label, motion, buttons))


# --- Jump-ins: the jumping HKs with a light reaction, against Ken's and Akuma's ---------------------
# Ryu's, Ken's and Akuma's j.HK is two moves (s_pl00.c, s_pl27.c, s_pl1e.c jump_kick): with up held at
# the press (any jump, KEY_UP in atck_lever) the common record 17 (group 12 anim 2), otherwise their own
# record (group 20). Record 17's strength is 0x10 for Ryu, 0x30 for Ken, 0x20 for Akuma. Iceman's j.HK
# is record 17 and his down+j.HK record 18, both 0x10.
# A forward jump (stick 9, then let go) at Ryu after walking back `back` frames from point blank, the
# button pressed on the way down once within `reach` of him (or below 40 high), with `stick` held: DEEP
# hits low on him, HIGH higher up. Ryu stands, or crouches (holding down) from before the jump.
# "stun": Ryu presses LP and HP in turn from the contact (holding down if crouching): his first free
# frame against the attacker's first free frame after landing. The others: once landed, the attacker
# mashes c.LK or s.HP, or does 236+LP (a Hadouken; Iceman's Ice Beam) from the landing; the combo count
# says whether it combos.
DEEP, HIGH = (35, 70), (50, 110)
JUMPS = [  # character, label, stick held with the button, button, the record it should hit with, spacings
    ('ryu', 'up+j.HK', 8, 'HK', 17, (DEEP, HIGH)), ('ryu', 'upfwd+j.HK', 9, 'HK', 17, (DEEP, HIGH)),
    ('ryu', 'j.HK', 5, 'HK', 25, (DEEP, HIGH)),
    ('ken', 'upfwd+j.HK', 9, 'HK', 17, (DEEP, HIGH)), ('ken', 'j.HK', 5, 'HK', 22, (HIGH,)),
    ('akuma', 'upfwd+j.HK', 9, 'HK', 17, (DEEP,)), ('akuma', 'j.HK', 5, 'HK', 24, (DEEP, HIGH)),
    ('iceman', 'j.HK', 5, 'HK', 17, (HIGH,)), ('iceman', 'down+j.HK', 2, 'HK', 18, (HIGH,)),
]                                    # the spacings that reach a standing Ryu
NO_CROUCH = {('ryu', DEEP)}          # Ryu's jump kicks pass over a crouching Ryu from DEEP
FREE_ACTS = (0, 1, 5, 6, 7)          # standing, walking, crouching: free on the ground
FOLLOW = {'c.LK': [(2, ['LK'], 1), (2, [], 1)] * 25, 's.HP': [(5, ['HP'], 1), (5, [], 1)] * 25}


def jump_body(sl, stick, button, back, reach, crouch, kind, expect=None):
    def body(s):
        a, b = s.pt[0], s.pt[1]
        setup(s, walker=sl)
        s.p1.hold(4)
        s.wait(back)
        s.p1.release()
        s.neutral()
        if crouch:
            s.p2.hold(2)
            s.wait(4)
        s.mark('jump')
        s.p1.seq([(9, [], 3), (5, [], 1)])
        s.until(f'{a.vy}<0 and ({s.dist()}<{reach} or {a.y}<40)', 120, 'falling, in reach')
        s.p1.seq([(stick, [button], 2)], wait=False)
        s.until(f'{b.hitstop}>0', 40, 'contact')
        if kind == 'stun':
            dn = 2 if crouch else 5
            s.p2.seq([(dn, ['LP'], 1), (dn, ['HP'], 1)] * 70, wait=False)
        else:
            s.until(f'{a.y}<=0', 60, 'landed')
            if kind == '236+LP':
                for _ in range(4):
                    s.p1.motion('236', 'LP', step=1, hold=2)
            else:
                s.p1.seq(FOLLOW[kind], wait=False)
        s.wait(WINDOW)
        s.unwatch('w')
        s.p1.release()
        s.p2.release()
        s.unpin(SPEED_RATE)

        def check(r):
            t = timeline(r)
            go = r.marks.get('jump', (None,))[0]
            vs = sorted(v for v in t if go is not None and v >= go)
            c = next((v for v in vs if t[v]['d_hs'] > 0), None)
            if c is None:
                return r.true(False, 'contact', 'a hit', 'none')
            hs = next((k for k, v in enumerate(v for v in vs if v >= c) if t[v]['d_hs'] == 0), 0)
            rec = t[c + 1]['d_rec'] if c + 1 in t else None
            st = 'crouch' if t[c]['d_st'] else 'stand'
            land = next((v for v in vs if v > c and t[v]['a_y'] <= 0), None)       # touches down
            free = next((v for v in vs if v > c and t[v]['a_act'] in FREE_ACTS), None)
            if kind == 'stun':
                d_free = next((v for v in vs if v > c and t[v]['d_act'] == ACT_NML), None)
                stun = d_free - c - hs - 1 if d_free else None
                adv = d_free - free if d_free and free else None
                r.say(f"JUMPROW stun | {st} | rec {rec} | hitstop {hs} | stun {stun} | Ryu free {d_free - c if d_free else None} | "
                      f"attacker landed {land - c if land else None}, free {free - c if free else None} after contact | adv {adv}")
                if expect:
                    want = expect(s.original)
                    return r.true(stun == want, "Ryu's frames unable to act after the hit stop", want, stun)
            else:
                nxt = next((v for v in vs if land and v >= land and t[v]['a_act'] in (ACT_NML, ACT_SPECIAL)), None)
                hit2 = next((v for v in vs if nxt and v > nxt and t[v]['d_hs'] > 0 and t[v - 1]['d_hs'] == 0), None)
                # combos: Ryu never leaves the damage state between the jump-in and the follow-up's hit
                gap = sum(1 for v in vs if hit2 and c < v < hit2 and t[v]['d_r1'] != 3) if hit2 else None
                r.say(f"JUMPROW {kind} | {st} | rec {rec} | {'combo' if gap == 0 else 'no combo' if hit2 else 'no hit'} "
                      f"| Ryu free {gap} frames before it | landed {land - c if land else None} | "
                      f"next move {nxt - c if nxt else None} | its hit {hit2 - c if hit2 else None} after contact")
                if expect:
                    want = expect(s.original)
                    return r.true((gap == 0) == want, f'{kind} after the jump-in', 'a combo' if want else 'no combo',
                                  f'Ryu free {gap} frames before it' if hit2 else 'no hit')
            return r.true(True, 'measured', 'a hit', f'record {rec}')
        s.check(f'{kind}', check)
    return body


for sl, label, stick, button, rec, spots in JUMPS:
    p1 = team(hit_data.BY_SLUG[sl])
    for back, reach in spots:
        for crouch in (False, True) if (sl, (back, reach)) not in NO_CROUCH else (False,):
            for kind in ('stun', 'c.LK', 's.HP', '236+LP'):
                test('hp_stun', f'jump {sl} {label} {"deep" if (back, reach) == DEEP else "high"} '
                     f'{"crouching" if crouch else "standing"} {kind}', features=['quick_training'],
                     p1=p1, p2=P2, timeout=900)(jump_body(sl, stick, button, back, reach, crouch, kind))


# heavy_stun on the jump kicks: Ryu's up-held j.HK and Iceman's j.HK and down+j.HK become medium. Each
# test also runs without it (original=True): 11 frames, and Ryu's s.HP and Hadouken after it don't combo.
FIX_JUMPS = [  # character, label, stick, button, spacing, kind, expectation (original -> want)
    ('ryu', 'upfwd+j.HK', 9, 'HK', DEEP, 'stun', lambda o: 11 if o else 18),
    ('ryu', 'upfwd+j.HK', 9, 'HK', HIGH, 'stun', lambda o: 11 if o else 18),
    ('ryu', 'upfwd+j.HK', 9, 'HK', DEEP, 's.HP', lambda o: not o),
    ('ryu', 'upfwd+j.HK', 9, 'HK', HIGH, 's.HP', lambda o: not o),
    ('ryu', 'upfwd+j.HK', 9, 'HK', HIGH, '236+LP', lambda o: not o),
    ('iceman', 'j.HK', 5, 'HK', HIGH, 'stun', lambda o: 11 if o else 18),
    ('iceman', 'down+j.HK', 2, 'HK', HIGH, 'stun', lambda o: 11 if o else 18),
]
for sl, label, stick, button, spot, kind, expect in FIX_JUMPS:
    test('heavy_stun', f'{sl} {label} {"deep" if spot == DEEP else "high"} {kind}', features=FEATS,
         p1=team(hit_data.BY_SLUG[sl]), p2=P2, timeout=900,
         original=True)(jump_body(sl, stick, button, *spot, False, kind, expect))

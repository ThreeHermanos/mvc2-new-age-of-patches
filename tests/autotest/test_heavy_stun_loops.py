"""heavy_stun and speed-up: does a heavier reaction let a c.HP or s.HP loop into itself?

A sped-up character (speed_up_flag +0x200: Wolverine's Berserker Charge, or Marvelous Mayhem's
Speed-Up for anyone else) runs a normal's routine twice a frame (pl_main.c act_nml_atck), so the
move's start-up and recovery are about halved while the victim's hitstun stays what the record
gives: 11 frames light (0x10, or the 0x40 these records have on the disc), 18 medium (0x20), 24
heavy (0x30).

Measured: with a heavy reaction a sped-up Wolverine's c.HP links into itself,
its step forward matching the push back, on Zangief and Roll, midscreen and in the corner, turbo
or not, until the speed-up ends (19-20 hits in a Berserker Charge). With the light one it never
does, so heavy_stun leaves Wolverine's alone. Bone Wolverine has no speed-up in the game, and
heavy_stun makes his c.HP medium (a heavy one is a ground infinite without a speed-up: the link tests
at the end). With Speed-Up for Bone Wolverine (Marvelous Mayhem) the medium one still loops. A
sped-up Chun-Li's s.HP and c.HP land twice at most. With heavy_stun nothing loops without a speed-up.

Each test: P1 gets sped up (or not), stands next to P2 midscreen or in P2's corner, then holds
down and mashes HP (or alternates LK and HP: c.HP -> c.LK -> c.HP), or mashes HP standing for
Chun-Li's s.HP, for the window. P2 does nothing. LOOPROW reports the first unbroken combo: how
many hits of the move, how many in all, why it ended, and the distance at each of the move's hits.
The stun is 'light' (no heavy_stun) or 'heavy' (heavy_stun: Bone Wolverine's c.HP is medium with it).
"""
from dsl import test

VS = 0x8C289624
SPEED_RATE = VS + 0x30
R1, DM_ATCK_NO = 0x005, 0x1A2
PL_DAMAGE = 3
ACT_NML = 0x14
WINDOW = 300
LONG = 560                       # past the 480 frames of a Berserker Charge

STUN = {'light': [], 'heavy': ['heavy_stun']}
SPEED = {  # how P1 gets sped up: the command, and the features it needs
    'charge': ('236', ['wolverine']),                      # Wolverine's own Berserker Charge
    'speed_up': ('214', ['bone_wolverine', 'chun_li']),    # Speed-Up (speed_up.<character>)
}
LOOPS = {   # the presses, repeated: (stick, buttons, frames)
    'c.HP': [(2, ['HP'], 1), (2, [], 1)],
    'c.HP+c.LK': [(2, ['LK'], 1), (2, [], 1), (2, ['HP'], 1), (2, [], 1)],
    's.HP': [(5, ['HP'], 1), (5, [], 1)],
    's.HP+c.LK': [(2, ['LK'], 1), (2, [], 1), (5, ['HP'], 1), (5, [], 1)],
}
RECORD = {'c.HP': 8, 'c.HP+c.LK': 8, 's.HP': 2, 's.HP+c.LK': 2}
DEFENDERS = {'zangief': 'zangief+ken+akuma', 'roll': 'roll+ken+akuma'}
TEAM = {'wolverine': 'wolverine+ken+akuma', 'bone_wolverine': 'bone_wolverine+ken+akuma',
        'chun_li': 'chun_li+ken+akuma'}


def loop_body(sl, speed, loop, corner, turbo, window=WINDOW, most=None):
    def body(s):
        a, d = s.pt[0], s.pt[1]
        if not turbo:
            s.pin(SPEED_RATE, 8, 0)
        s.neutral()
        if corner:
            s.p2.hold(4)
            s.wait(200)
            s.p2.release()
            s.neutral()
        s.close_in(100, port=1)
        s.neutral()
        if speed:
            s.meter(0, bars=3)
            # a step back first: Berserker Charge's last input, forward + kicks, throws at point blank
            s.p1.hold(4)
            s.wait(12)
            s.p1.release()
            cmd = [(int(c), [], 2) for c in SPEED[speed][0]] + [(int(SPEED[speed][0][-1]), ['LK', 'HK'], 3)]
            s.p1.seq(cmd)
            s.wait(60)
            s.p1.pick(f'{a.speed_up_timer}==0', cmd, [(5, [], 1)], label='again')
            s.until(f'{a.speed_up_timer}>0', 200, 'sped up')
            s.until(f'{a.act}<=1', 200, 'free after the speed-up')
            s.close_in(100, port=1)
            s.until(f'{d.hitstop}==0', 120, "P2's freeze over")
        s.watch('w', a_act=a.act, a_x=a.x, a_cc=a.combo_cnt, a_sp=a.speed_up, d_x=d.x, d_hs=d.hitstop,
                d_r1=d.field(R1), d_rec=d.field(DM_ATCK_NO), d_hp=d.health)
        s.mark('go')
        s.p1.seq(LOOPS[loop] * (window // sum(f for _, _, f in LOOPS[loop]) + 1), wait=False)
        s.wait(window)
        s.p1.release()
        s.unwatch('w')
        if not turbo:
            s.unpin(SPEED_RATE)

        def check(r):
            log = [(v, dd) for v, _, dd in r.watches.get('w', [])]
            if not log:
                return r.true(False, 'a log', 'rows', 'none')
            t, cur = {}, {}
            k = 0
            for v in range(log[0][0], log[-1][0] + 1):
                while k < len(log) and log[k][0] <= v:
                    cur = {**cur, **log[k][1]}
                    k += 1
                t[v] = dict(cur)
            vs = sorted(t)
            # a hit: P2's hit stop going up while he is in the damage state (the speed-up's freeze
            # also holds him with a hit stop, outside it)
            hits = [v for v in vs[1:] if t[v]['d_hs'] > t[v - 1]['d_hs']
                    and t.get(v + 1, t[v])['d_r1'] == PL_DAMAGE]
            if not hits:
                raw = next((v for v in vs[1:] if t[v]['d_hs'] > 0 and t[v - 1]['d_hs'] == 0), vs[0])
                r.say(f"no damage hit; from P2's first hit stop: {[(v - raw, t[v]['d_r1'], t[v]['d_rec'], t[v]['d_hs'], t[v]['a_act'], t[v]['d_hp']) for v in vs[vs.index(raw):][:40]]}")
                return r.true(False, 'a hit', 'one', 'none')
            first = hits[0]
            free = next((v for v in vs if v > first and t[v]['d_r1'] != PL_DAMAGE), None)
            combo = [h for h in hits if free is None or h < free]
            move = [h for h in combo if t.get(h + 1, t[h])['d_rec'] == RECORD[loop]]
            gaps = [round(abs(t[h]['a_x'] - t[h]['d_x'])) for h in move]
            trace = [(v - first, t[v]['d_r1'], t[v]['d_rec'], t[v]['d_hs'], t[v]['a_act']) for v in vs[vs.index(first):][:12]]
            ended = 'still going at the end' if free is None else f'P2 free {free - first} frames after the first hit'
            spun = any(t[v]['d_r1'] not in (0, PL_DAMAGE) for v in vs if free and v >= free)
            sped_left = sum(1 for v in vs if t[v]['a_sp'])
            ended += f' (P2 state {t[free]["d_r1"]} then; P1 sped up {sped_left} of {len(vs)} frames)' if free else ''
            sped = 'sped up' if any(t[v]['a_sp'] for v in vs) else 'not sped up'
            dmg = t[vs[0]]['d_hp'] - min(t[v]['d_hp'] for v in vs)
            r.say(f"LOOPROW {sl} | {sped} | {loop} | {'corner' if corner else 'midscreen'} | "
                  f"{'turbo' if turbo else 'no turbo'} | move hits {len(move)} | combo hits {len(combo)} | "
                  f"combo counter {max(t[v]['a_cc'] for v in vs)} | {ended} | gaps {gaps} | damage {dmg} | trace {trace}")
            if most is None:
                return r.true(True, 'measured', 'a hit', f'{len(move)} hits of the move')
            return r.true(len(move) <= most, f'hits of {loop} in one combo', f'{most} at most', len(move))
        s.check('loop' if most is None else f'{most} hit(s) of the move at most', check)
    return body


def add(sl, speed, loop, stun, defender, corner, turbo=False, extra=(), window=WINDOW, most=None):
    feats = ['quick_training'] + STUN[stun] + list(extra)
    if speed == 'speed_up':
        feats.append(f'speed_up.{sl}')
    title = (f"loop {sl} {speed or 'unsped'}{' ' + '+'.join(extra) if extra else ''} {loop} {stun} "
             f"on {defender} {'corner' if corner else 'mid'}{' turbo' if turbo else ''}"
             f"{' long' if window != WINDOW else ''}")
    test('heavy_stun', title, features=feats, p1=TEAM[sl], p2=DEFENDERS[defender],
         timeout=1200)(loop_body(sl, speed, loop, corner, turbo, window, most))


for stun in ('light', 'heavy'):
    for defender in DEFENDERS:
        for corner in (False, True):
            for loop in ('c.HP', 'c.HP+c.LK'):
                # Wolverine keeps the light reaction: no loop in his Berserker Charge either way
                add('wolverine', 'charge', loop, stun, defender, corner, most=1)
                add('wolverine', None, loop, stun, defender, corner, most=1)
                add('bone_wolverine', None, loop, stun, defender, corner, most=1)
                # Speed-Up for Bone Wolverine (Marvelous Mayhem): measured, loops with heavy_stun
                add('bone_wolverine', 'speed_up', loop, stun, defender, corner, most=1 if stun == 'light' else None)
            for loop in ('s.HP', 'c.HP'):
                add('chun_li', 'speed_up', loop, stun, defender, corner, most=2)
                add('chun_li', None, loop, stun, defender, corner, most=1)
        add('wolverine', 'charge', 'c.HP', stun, defender, True, turbo=True, most=1)
        add('chun_li', 'speed_up', 's.HP', stun, defender, True, turbo=True, most=2)

# how long Bone Wolverine's loop lasts with Speed-Up: a whole speed-up
add('bone_wolverine', 'speed_up', 'c.HP', 'heavy', 'roll', True, window=LONG)


# --- Bone Wolverine's c.HP with no speed-up: does a light link after it? -------------------------
# With a heavy reaction c.HP, dash, c.LP or s.LP, s.MP, c.HP is a ground infinite: the dash brings him
# back to where the first c.HP hit from. The loop needs the light to link, so each test presses it once,
# `wait` pictures after the c.HP's hit stop, with the dash or without (sooner, from further away),
# started on each of 8 pictures in a row. The game's combo counter starting again is a drop.
def link_body(light, wait, dash, phase):
    d, b = light
    def body(s):
        a, v = s.pt[0], s.pt[1]
        s.neutral()
        s.close_in(100, port=1)
        s.neutral()
        s.watch('w', a_x=a.x, a_cc=a.combo_cnt, d_x=v.x, d_hs=v.hitstop, d_rec=v.field(DM_ATCK_NO))
        s.wait(phase)
        s.p1.seq([(2, [], 3), (2, ['HP'], 2), (2, [], 1)], wait=False)
        s.until(f'{v.hitstop}>0', 60, 'contact')
        s.until(f'{v.hitstop}==0', 60, 'the hit stop over')
        go = [(6, [], 1), (5, [], 1)] * (wait // 2) + [(6, ['LP', 'HP'], 2), (5, [], 1)] if dash else [(d, [], wait)]
        s.p1.seq(go + [(d, [b], 2), (d, [], 1)])
        s.wait(40)
        s.p1.release()
        s.unwatch('w')

        def check(r):
            t, cur = [], {}
            for at, _, dd in r.watches.get('w', []):
                cur = {**cur, **dd}
                t.append((at, dict(cur)))
            hits = [i for i in range(1, len(t)) if t[i][1]['d_hs'] > t[i - 1][1]['d_hs']]
            if not hits or t[min(hits[0] + 2, len(t) - 1)][1]['d_rec'] != 8:
                return r.true(False, 'the c.HP hits', 'record 8', [t[i][1]['d_rec'] for i in hits])
            cc = max(x['a_cc'] for _, x in t)
            r.say(f"LINKROW {'dash ' if dash else ''}{d}{b} wait {wait} | combo {cc} | hits at "
                  f"{[(t[i][0] - t[hits[0]][0], round(abs(t[i][1]['a_x'] - t[i][1]['d_x']))) for i in hits]}")
            return r.true(cc == 1, 'combo counter: no link', 1, cc)
        s.check('no light links after the c.HP', check)
    return body


for name, light in (('c.LP', (2, 'LP')), ('s.LK', (5, 'LK'))):
    for defender in ('magneto', 'roll'):
        for phase in range(8):
            for wait in (11, 12, 13):
                test('heavy_stun', f'bone_wolverine c.HP, {name} after {wait} on {defender} {phase}',
                     features=['heavy_stun', 'quick_training'], p1=TEAM['bone_wolverine'],
                     p2=f'{defender}+ken+akuma', timeout=900)(link_body(light, wait, False, phase))
            test('heavy_stun', f'bone_wolverine c.HP, dash, {name} on {defender} {phase}',
                 features=['heavy_stun', 'quick_training'], p1=TEAM['bone_wolverine'],
                 p2=f'{defender}+ken+akuma', timeout=900)(link_body(light, 12, True, phase))

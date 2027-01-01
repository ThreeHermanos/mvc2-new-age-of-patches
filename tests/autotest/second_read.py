"""What a second-step play (test_pair_second.py) came to: who hits whom after the first contact, whether it is a combo, and the damage."""
import gzip
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / 'tools' / 'autotest')]
import att_measured as M  # noqa: E402
import cast_scenes as C  # noqa: E402
import wakeup_hit_results as WH  # noqa: E402

STUN, CAUGHT, ESCAPE = 3, 2, 0x1B
DOWN = (WH.ACT_DOWN, WH.ACT_GET_UP)
SNAP, SPECIAL = 29, 0x15                    # the snapback's act (a super's; he has one bar and enters no other), and a special's


def load(p):
    return json.loads(gzip.decompress(Path(p).read_bytes()))


def read(t):
    """-> {side, k, at, combo, dmg, hits, blocks, free, launch}"""
    fr, j = C.frames_of(t), t['job']
    c = j['last']
    hits, chip = [], 0
    for f, who, n in t['hp']:
        u = fr.get(f) or fr[max(fr)]
        w = {'d': 'r', 'a': 'm'}.get(who)
        if w is None or f < -1:
            continue
        held = any((fr.get(g) or u)[f'{w}_act'] == M.GUARD and (fr.get(g) or u)[f'{w}_r1'] != STUN for g in (f, f + 1))
        if held:
            chip += n if w == 'r' else 0
        else:
            hits.append([f, w, n])
    later = [h for h in hits if h[0] > c + 1]
    # (the log's events name only the first of each kind: later throws, breaks and blocks are read from what both show)
    begins = lambda w, on: [f for f in sorted(fr) if f > c + 1 and f - 1 in fr and on(fr[f], w) and not on(fr[f - 1], w)]
    grabs = [[f, w] for w in 'rm' for f in begins(w, lambda u, x: u[f'{x}_r1'] == CAUGHT)]
    techs = begins('r', lambda u, x: u[f'{x}_act'] == ESCAPE)
    blocks = {w: [f for f in sorted(fr) if f > c + 1 and f - 1 in fr and fr[f].get(f'{w}_gt', 0) > fr[f - 1].get(f'{w}_gt', 0)] for w in 'rm'}
    one = min([(f, w, 'hit') for f, w, _ in later] + [(f, w, 'throw') for f, w in grabs], default=None)
    if one and one[2] == 'throw' and any(one[0] < f <= one[0] + 30 for f in techs) and not any(one[0] < h[0] <= one[0] + 30 for h in later):
        one = (one[0], one[1], 'tech')
    own = [h for h in hits if h[1] == 'r']
    # a combo: the defender in hit stun from the first hit to the last
    held = lambda a, b: all(fr[f]['r_r1'] in (STUN, CAUGHT) for f in range(a, b) if f in fr)
    combo, last = [own[0]] if own and own[0][0] <= c + 1 else [], None
    for h in own[1:] if combo else []:
        if held(max(combo[-1][0] + 1, 1), h[0]):
            combo.append(h)
        else:
            break
    side = 'N' if one is None or one[2] == 'tech' else 'M' if one[1] == 'r' else 'R'
    free = {w: M.free_on(fr, w, max([c] + [h[0] for h in combo])) for w in 'rm'}
    return {'side': side, 'k': one[2] if one else 'none', 'at': one[0] if one else None, 'combo': len(combo) > 1 and one is not None and one[1] == 'r' and combo[1][0] <= one[0] + 1,
            'dmg': [sum(h[2] for h in own) + chip, sum(h[2] for h in hits if h[1] == 'm')], 'cdmg': sum(h[2] for h in combo), 'hits': hits, 'last': combo[-1][0] if combo else None, 'free': free,
            'y': round(max((fr[f]['r_y'] for f in fr if combo and f > combo[-1][0]), default=0)), 'end': max(fr),
            'blocks': blocks['r'], 'mblocks': blocks['m']}


FREE = 31                                    # he is free this many frames after the snapback's hit
RISE = 60                                    # a hit that lifts the defender this much (36 dots) launches him; the cr.HK's trip lifts him less
HIGH = 140                                  # a launcher's or Psylocke's lift; a light or medium hit's is up to 110


def goes_on(t, v):
    """whether the attacker can keep going from the combo: one of its hits launches the defender, or he is free while the defender is still in its
    hit stun, off the floor. Only the stun of the combo's own hits counts: a later hit on a defender who had recovered is another matter. None where
    there is no combo"""
    if not v['combo']:
        return None
    fr, L = C.frames_of(t), v['last']
    own = [h[0] for h in v['hits'] if h[1] == 'r' and h[0] <= L]
    out = next((x for x in range(L + 1, max(fr) + 1) if x not in fr or fr[x]['r_r1'] not in (STUN, CAUGHT)), max(fr) + 1)      # he is out of its stun
    if t['cell']['att'] != 'magneto':
        # (every follow-up of theirs is played out, so being free in time isn't enough: a hit launches the defender high, or lifts him and the attacker is
        # free while he is still up. Iron Man's cr.MP lifts him a little by itself, and he lands and recovers where the s.HK after it only finds the assist)
        up = 0
        for f, g in zip(own, [*own[1:], min(L + 40, out)]):
            ys = [fr[x]['r_y'] for x in range(f, g) if x in fr and fr[x]['r_r1'] in (STUN, CAUGHT)]
            up = max(up, max(ys) - ys[0] if ys else 0)
        return up > HIGH or up > RISE and v['free']['m'] in fr and v['free']['m'] < out
    for f, g in zip(own[1:], [*own[2:], min(L + 40, out)]):
        ys = [fr[x]['r_y'] for x in range(f, g) if x in fr and fr[x]['r_r1'] in (STUN, CAUGHT)]
        if ys and max(ys) - ys[0] > RISE:
            return True
    f = v['free']['m']
    return f in fr and f < out and fr[f]['r_act'] not in DOWN


def snapped(fr, f):
    """a hit of the snapback's: it deals its damage with the act on, or on the frame it ends"""
    return any((fr.get(g) or {}).get('m_act') == SNAP for g in (f - 1, f))


def called(t, v):
    """the assist's side of a play with the call, added to read()'s: cap {fate: leave|hit|block|whiff|stopped, at, dmg: his life lost, hits}, by: who
    landed the first thing on Magneto (r or c), hb: the snapback that hit the defender and the assist both, and combod: Magneto in hit stun from the
    assist's hit through the defender's own (the life it took in all)"""
    fr, c = C.frames_of(t), t['job']['last']
    ch = [[f, n] for f, k, n in t['hp'] if k == 'c' and n > 0]
    go = next((f for f in sorted(fr) if f >= 1 and fr[f].get('c_be') and fr[f].get('c_act') == SPECIAL), None)
    cs = [x for x in C.contacts(fr, [w for w in 'rmpc' if any(u.get(f'{w}_be') for u in fr.values())], t['cell']['def'], False, t['cell']['att']) if x[0] >= -1]
    mine = next((x for x in cs if x[1] == 'c' and x[2] == 'm'), None)
    mh = [h for h in v['hits'] if h[1] == 'm']
    by = lambda f: 'c' if any(x[1] == 'c' and x[2] == 'm' and x[3] != 'guard' and abs(x[0] - f) <= 1 for x in cs) else 'r'
    fate = 'leave' if go is None else 'stopped' if ch and ch[0][0] < (mine[0] if mine else go + 14) and not mine else 'whiff' if mine is None else 'block' if mine[3] == 'guard' else 'hit'
    out = {'cap': {'fate': fate, 'at': mine[0] if mine else ch[0][0] if fate == 'stopped' else None, 'dmg': sum(n for _, n in ch), 'hits': ch}}
    if mh:
        out['by'] = by(mh[0][0])
        run, held = [mh[0]], lambda a, b: all(fr[f]['m_r1'] in (STUN, CAUGHT) for f in range(a, b) if f in fr)
        for h in mh[1:]:
            if not held(run[-1][0] + 1, h[0]):
                break
            run.append(h)
        out['mrun'] = {'n': len(run), 'dmg': sum(h[2] for h in run), 'by': ''.join(by(h[0]) for h in run), 'last': run[-1][0]}
    rs, cs2 = [h[0] for h in v['hits'] if h[1] == 'r' and h[0] > c and snapped(fr, h[0])], [h for h in ch if snapped(fr, h[0])]
    if rs and cs2 and abs(rs[0] - cs2[0][0]) <= 12 and ('_hit' not in t['job']['state'] or v['combo'] and rs[0] <= (v['last'] or 0)):
        out['hb'] = {'at': cs2[0][0], 'ryu_hit': rs[0], 'by': 'snap', 'cap_damage': sum(n for _, n in cs2)}
    out['snapped'] = bool(rs)
    return out


def after_double(t, v):
    """what Magneto has on the assist after a snapback that caught both: {hits: the frames he hits the assist on, in the hit stun the snapback left
    (or its fall, or its landing), up: whether one of his own launches the assist (sooner than he is free, it is his Psylocke's, called by the
    snapback's button)}"""
    fr, a = C.frames_of(t), v['hb']['at']
    got, prev, up = [], a, False
    for f, _ in v['cap']['hits']:
        if f <= a + 3:
            continue
        if not all(fr[g]['c_r1'] in (STUN, CAUGHT) for g in range(prev + 1, f) if g in fr):
            break
        ys = [fr[g]['c_y'] for g in range(f, f + 25) if g in fr]
        up = up or f >= a + FREE and max(ys) - ys[0] > RISE
        got.append(f)
        prev = f
    return {'hits': got, 'up': up}


LIFE = 144
SCREEN = 390                                 # half the screen (320) and the width of a fighter


#: the launcher he does it with, as the traces name a normal (m_g, m_i): s.HK; Magneto's is cr.HP
LAUNCHER = {'storm': (8, 2), 'iron_man': (8, 2), 'sentinel': (8, 2)}


def after_launch(t, v):
    """the assist launched over and over after a snapback that caught both (test_pair_second.py relaunch): {hits: the frames he is hit on, launchers:
    those of the launchers, n: how many, ko: the frame the last of his life goes, left: the frame he starts to leave or is off the stage, up: he stays on it
    to the KO}"""
    fr, a = C.frames_of(t), v['hb']['at']
    got = [f for f, _ in v['cap']['hits'] if f >= a + FREE]
    ko = got[-1] if got and v['cap']['dmg'] >= LIFE else None
    left = next((f for f in sorted(fr) if f > a + FREE and (ko is None or f < ko) and (not fr[f].get('c_be') or fr[f].get('c_act') == 28)), None)
    mine = LAUNCHER.get(t['cell']['att'], (9, 2))
    up = [f for f in got if any((fr[g]['m_g'], fr[g]['m_i']) == mine for g in range(f - 1, f + 2) if g in fr)]
    return {'hits': got, 'launchers': up, 'n': len(up), 'ko': ko, 'left': left, 'up': ko is not None and left is None}


def one(p):
    """-> ((defender, state, follow-up, answer), its read)"""
    t = load(p)
    j, v = t['job'], read(t)
    v['conf'] = goes_on(t, v)
    if j.get('call'):
        v = {**v, **called(t, v)}
        if v.get('hb'):
            v['fu'] = (after_launch if any(e[1] == 'relaunch' for e in j['mag']) else after_double)(t, v)
    elif j.get('bars') and not j.get('hyper'):
        fr = C.frames_of(t)
        v['snapped'] = any(h[1] == 'r' and h[0] > j['last'] and snapped(fr, h[0]) for h in v['hits'])
    if j.get('bars') and not j.get('hyper'):
        fr = C.frames_of(t)
        v['gone'] = {w: next((f for f in sorted(fr) if f > (v['last'] or 0) and not fr[f].get(f'{w}_be')), None) for w in 'rc'}
        # (the partner waits for the assist to leave, after the recording's end where the snapback comes late: the point's own place says he is off the screen)
        if not v['gone']['r'] and v.get('hb'):
            v['gone']['r'] = next((f for f in sorted(fr) if f > v['hb']['at'] and fr[f].get('r_x') is not None and abs(fr[f]['r_x'] - fr[f]['cam_x']) > SCREEN), None)
        # (the frame it lands on: past v['last'], the combo was over and it hit a defender who could have answered)
        # (Psylocke, called by the same button, can hit while he does the snapback: its own hit is the last one of its act)
        at = [h[0] for h in v['hits'] if h[1] == 'r' and h[0] > j['last'] and snapped(fr, h[0])]
        v['snap_at'] = at[-1] if at else None
        if v.get('hb') and t['cell']['att'] != 'magneto':
            v['hb'].update({'at': [f for f, _ in v['cap']['hits'] if snapped(fr, f)][-1], 'ryu_hit': at[-1]})
        # (a snapback that lands sends the defender off the screen: where nobody leaves, it was Psylocke, called by the same button, who hit)
        if '_hit' in j['state'] and v['snapped'] and not v['gone']['r']:
            v['snapped'] = False
            v.pop('hb', None), v.pop('fu', None)
    return (j['def'], j['state'], j['m'], j['r']), v


if __name__ == '__main__':
    for p in sorted(Path(sys.argv[1]).glob(sys.argv[2] if len(sys.argv) > 2 else '*/*.gz')):
        r = one(p)[1]
        print(p.parent.name, p.name[:-8], r['side'], r['k'], r['at'], 'COMBO' if r['combo'] else '', r['cdmg'], r['dmg'], [(h[0], h[1], h[2]) for h in r['hits']][:12], r['free'], 'y', r['y'], *([r['cap'], 'HB' if r.get('hb') else '', r.get('by', ''), r.get('mrun', '')] if 'cap' in r else []))

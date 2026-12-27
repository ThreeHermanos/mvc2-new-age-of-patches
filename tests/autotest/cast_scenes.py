"""The explorer's scenes of Magneto against every defender, as Flycast played them: the traces of
test_pair_trace.py, test_pair_own.py and test_pair_tag.py (build/sim/pairs/magneto_<defender>/) made into
docs/wakeup/magneto_<defender>.js, which the page loads with a pair (web/src/design/traced.ts).

A cell is a list of runs a fighter (wakeup_tag_scenes.py's: [frame, length, group, animation, frames into it,
still, facing, x0, x1, y0, y1]; frames counted from the defender's first free frame, places in the explorer's
dots, the defender's knockdown place at -40), the contacts [frame, by, whom, kind, hit stop] and the last frame shown:
  - where the test acts out the cell's follow-up and it lands, 24 frames past that hit;
  - where a follow-up was only tried (a lead nothing reaches), the frame before it;
  - else frame 70 (59 for the bait, whose walk back ends there), or a throw's landing.
Runs two cells share (a setup's approach is the same in every row) are kept once.

The harness places both points on frame 0. Magneto's EM Disruptor has pushed him back a few dots by then,
so his frames before it are drawn from the place he is put in.

  python tests/autotest/cast_scenes.py [defender ...]
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tests' / 'autotest'))
import simulate as M  # noqa: E402
import wakeup_tag_scenes as T  # noqa: E402

SIM, OUT = ROOT / 'build' / 'sim' / 'pairs', ROOT / 'docs' / 'wakeup'
FIRST, LAST, MOST = -29, 70, 130
MOST_UP = 330                         # an "up, then a move" row's hyper is blocked and punished later than that
RYU_FIRST = -41                       # his page's scenes start sooner (engine.ts LEAD)
RX = -40
CALL_LAST = 84                        # with the assist called: past the Corridor's block
IDS = {json.loads(p.read_text(encoding='utf-8'))['character']['slug']: json.loads(p.read_text(encoding='utf-8'))['character']['id']
       for p in (ROOT / 'tests' / 'autotest' / 'wakeup').glob('*.json') if p.name != 'index.json'}
PL_CAUGHT, PL_DAMAGE = 2, 3
ARMOUR = {'hulk', 'juggernaut', 'sentinel'}


def frames_of(t):
    """{frame: every field} (the log has a row a change)"""
    rows, out, cur, i = t['rows'], {}, {}, 0
    for v in range(rows[0][0], rows[-1][0] + 1):
        while i < len(rows) and rows[i][0] <= v:
            cur = {**cur, **rows[i][2]}
            i += 1
        out[v - t['f1'] + 1] = cur
    return out


def contacts(fr, who, slug, armour=False, foe=None):
    """each hit, guard and throw: [frame, by, whom, kind, hit stop]. armour: his move may take a hit without flinching.
    foe: the attacker, where he may have armour of his own"""
    out, side = [], {'r': 0, 'c': 0, 'm': 1, 'p': 1}
    attacking = lambda u, w: u.get(f'{w}_be') and (7 <= u[f'{w}_g'] <= 12 or 20 <= u[f'{w}_g'] <= 22)
    for f in sorted(fr):
        u, v = fr[f], fr.get(f - 1)
        if v is None or f < -3:
            continue
        # (a hyper's flash leaves the other side 10 frames of hit stop as it ends: no contact)
        # (a hit stop counts down by one: any other value, with nothing stopped, was set again by a second contact)
        rise = {w: not u.get('stop') and u.get(f'{w}_hs', 0) > 0 and (u[f'{w}_hs'] > v.get(f'{w}_hs', 0) or u[f'{w}_hs'] != v[f'{w}_hs'] - 1 and not v.get('stop')) for w in who}
        for w in who:
            if not u.get(f'{w}_be') or not v.get(f'{w}_be'):
                continue
            r1, was = u[f'{w}_r1'], v[f'{w}_r1']
            foes = [x for x in who if side[x] != side[w] and u.get(f'{x}_be')]
            # an armour's stop is 5 longer, given a frame after the hit (no other attack lands on that frame)
            up = lambda x: fr.get(f + 1, {}).get(f'{x}_hs', 0) > u.get(f'{x}_hs', 0)
            more = up(w) and not any(up(x) for x in foes)
            if r1 == PL_CAUGHT and was != PL_CAUGHT:
                kind = 'throw'
            elif r1 == PL_DAMAGE and (rise[w] or was not in (PL_DAMAGE, PL_CAUGHT)):   # (a throw's own landing is no new hit)
                kind = 'hit'
            elif rise[w] and u[f'{w}_g'] in (5, 6):
                # (Hulk's armour takes what his guard doesn't hold, in his guard's pose: the stop rises again a frame on)
                if any(c[3] == 'armour' and c[2] == w and f - c[0] == 1 for c in out):
                    continue
                kind = 'armour' if more and (w == 'r' and slug in ARMOUR or w == 'm' and foe in ARMOUR) else 'guard'
            # (his own blocked or landed attack stops him too, on another's armour as well, and his throw: that is no hit on him; nor is the end of a throw he is in)
            elif rise[w] and r1 != PL_CAUGHT and not any(u[f'{x}_r1'] == PL_CAUGHT for x in foes) and (w == 'r' and (armour or slug in ARMOUR) or w == 'm' and foe in ARMOUR) and not (attacking(u, w) and any(rise[x] and (u[f'{x}_r1'] == PL_DAMAGE or u[f'{x}_g'] in (5, 6)) for x in foes)) and not (attacking(u, w) and any(rise[x] and x in 'mr' and not attacking(u, x) and not attacking(v, x) for x in foes) and not any(attacking(u, x) or attacking(v, x) for x in foes)) and not any(c[3] == 'armour' and c[2] == w and f - c[0] <= 2 for c in out):
                kind = 'armour'
            else:
                continue
            by = sorted((x for x in foes if attacking(u, x) or attacking(v, x)), key=lambda x: (not rise[x], u[f'{x}_r1'] == PL_DAMAGE, x == 'm', not (x == 'c' and v.get('c_act') == 0x15 and u['r_r1'] == PL_DAMAGE)))   # (the one hit on that frame too is stopped by that; both hit: the assist's attack)
            by = by or [x for x in foes if x in 'mr']
            if by and by[0] == 'c' and not rise['c'] and rise.get('r'):
                by = ['r']                # (an effect the point left, landing after he was hit: it stops him, not the assist)
            if by:
                out.append([f, by[0], w, kind, int(u[f'{w}_hs'])])
        # the assist's attack landing on an attacker still stopped by, or hit on the same frame as, the defender's: only the assist's own stop shows it
        if rise.get('c') and u['c_act'] == 0x15 and u['c_r1'] == 0 and u.get('m_be') and u['m_hs'] and not any(c[1] == 'c' and f - c[0] <= 1 for c in out):
            kind = 'hit' if u['m_r1'] == PL_DAMAGE else 'guard' if u['m_g'] in (5, 6) else 'armour' if foe in ARMOUR else None
            if kind:
                out.append([f, 'c', 'm', kind, int(u['c_hs'])])
    return out


def struck(cs, t):
    """contacts() without the hits that took nothing: with armour on both sides (Sentinel's own low on Juggernaut), the
    striker's hit stop looks like a hit on him, and so does an effect's landing (Tron's) after its owner was hit. A
    trace that logs the life lost (test_pair_call.py's) tells them apart"""
    if 'hp' not in t:
        return cs
    of = {'r': 'd', 'm': 'a', 'p': 'p', 'c': 'c'}
    took = lambda c: any(k == of[c[2]] and abs(f - c[0]) <= 1 for f, k, _ in t['hp'])
    return [c for i, c in enumerate(cs) if took(c) or not (c[3] == 'armour' or c[3] == 'hit' and any(b[2] == c[2] and b[3] == 'hit' for b in cs[:i]))]


def knots(eye):
    """the frames a line between leaves no frame of the camera's eye off by more than .15 of a dot"""
    out, a = [eye[0]], 0
    while a < len(eye) - 1:
        b = a + 1
        while b + 1 < len(eye) and all(abs(eye[a][k] + (eye[b + 1][k] - eye[a][k]) * (j - a) / (b + 1 - a) - eye[j][k]) <= .15
                                       for j in range(a + 1, b + 1) for k in (1, 2)):
            b += 1
        out.append(eye[b])
        a = b
    return [[f, round(x, 1), round(y, 1)] for f, x, y in out]


def call_ends(t, fr, cs):
    """with the assist called: the frame his attack's block is over (84, later where a hyper's flash held him back), and
    the frame of the attacker's punish after an "up, then a move" row he blocked or that missed, else None"""
    go = next((f for f in sorted(fr) if f >= 1 and fr[f].get('c_be') and fr[f].get('c_act') == 0x15), 23)
    fo, hurt = t.get('follow'), next((c[0] for c in cs if c[2] == 'm' and c[3] in ('hit', 'throw')), 9999)
    gain = next((c[0] for c in cs if fo is not None and c[0] >= fo and c[1] == 'm' and c[2] == 'r' and c[3] in ('hit', 'throw')), None)
    return CALL_LAST + max(0, go - 23), gain if gain is not None and gain < hurt and t['cell']['d'].startswith('up_') else None


def has(cid, g, i, spr):
    """the first frame of a script that shows this picture, else None"""
    try:
        an = M._anim(cid, g, i)
    except ValueError:
        return None
    return next((k for k in range(len(an)) if an.sprite(k) == spr), None)


def scene(t, slug, ids, misses, whole=False):
    """whole: every frame from -41 to 100, for a page that cuts its scenes itself (Magneto against Ryu)"""
    fr = frames_of(t)
    who = [w for w in 'rmpc' if any(u.get(f'{w}_be') for u in fr.values())]
    f0, f1 = max(RYU_FIRST if whole else FIRST, min(fr)), min(MOST_UP if t['cell']['d'].startswith('up_') else MOST, max(fr))
    off = RX - fr[max(-10, f0)]['r_x'] * M.DOT_X
    back = {}
    for w in 'rm':                    # put in place on frame 0 (see above)
        a, b, c, d = (fr[k][f'{w}_x'] for k in (-2, -1, 0, 1))
        back[w] = c - b if abs(b - a) < .5 and abs(d - c) < .5 and abs(c - b) > 1 else 0
    fo, a, up = t.get('follow'), t['cell']['a'], t['cell']['d'].startswith('up_')
    cs, call = struck(contacts(fr, who, slug, up and slug == 'zangief', t['cell'].get('att')), t), 'call' in t
    if up:
        # a projectile's block may leave no hit stop: the test's own frame for it
        b = next((f for f, k in t['events'] if k in ('att_block', 'mag_block')), None)
        if b and not any(c[3] == 'guard' and c[2] == 'm' and abs(c[0] - b) <= 1 for c in cs):
            cs = sorted(cs + [[b, 'r', 'm', 'guard', 0]])
    every = cs
    gain = [c for c in cs if fo is not None and c[0] >= fo and c[3] != 'guard' and (not up or c[2] == 'r')]
    if whole:
        end = 100
    elif call:
        # the assist's attack (active from 37) and what it leaves behind; a later punish or throw to its end
        last, punish = call_ends(t, fr, cs)
        end = max([last] + [c[0] + (45 if c[3] == 'throw' else 24) for c in cs if c[3] != 'guard' and (c[0] <= last + 26 or c[0] == punish)])
    elif up:
        # to the punish, else past the first thing that lands: a hyper's flash holds that back
        end = (gain[0][0] if gain else max(LAST - 24, cs[0][0] if cs else 0)) + 24
        cs = [c for c in cs if c[0] <= end and (not gain or c[0] <= gain[0][0])]
        if any(c[3] == 'throw' for c in cs):
            end = max(end, next(c[0] for c in cs if c[3] == 'throw') + 45)
    elif gain:
        end = gain[0][0] + 24
    elif fo is not None and (t['cell']['d'] != 'tag'):
        end = max(fo - 1, max((c[0] + 20 for c in cs if c[0] < fo), default=0))
        cs = [c for c in cs if c[0] < fo]
    else:
        end = 59 if a == 'bait' and t['cell']['d'] != 'tag' else LAST
        if any(c[3] == 'throw' for c in cs):
            end = 100
    if t.get('until') and not whole and not call:
        # (att_scenes.py: the frame its verdict names, where that comes later)
        c = next((c for c in every if c[0] >= t['until'] - 1 and c[3] != 'guard'), None)
        if c and c[0] + 24 > end:
            end, cs = c[0] + (45 if c[3] == 'throw' else 24), [q for q in every if q[0] <= c[0]]
    if t.get('end') is not None:
        end, cs = t['end'], every
    end = min(end, f1)
    out = {}
    for w in who:
        rows = [[f, 1 if u.get(f'{w}_be') else 0] + [u.get(f'{w}_{k}', 0) for k in ('g', 'i', 'spr', 'x', 'y', 'dd', 'hs')] for f, u in sorted(fr.items()) if f0 <= f <= end]
        got, prev = [], None
        for f, be, g, i, spr, x, y, dd, hs in rows:
            if not be:
                prev = None
                continue
            spr &= 0x7FFF
            if whole and w == 'm' and f < -24 and (g, i) == T.KNOCK:
                # the knockdown's j.HP, drawn as his fall: an option shows no attack but its own (engine.ts comeDown)
                (g, i), e0 = T.FALL, prev[1] + 1 if prev and prev[0] == T.FALL else 0
                spr = M._anim(ids[w], g, i).sprite(e0)
            try:
                an = M._anim(ids[w], g, i)
            except ValueError:            # a pose his file has no script for (Morrigan's 0/4): his stand
                g, i, spr = 0, 0, M._anim(ids[w], 0, 0).sprite(0)
                an = M._anim(ids[w], 0, 0)
            same = prev and prev[0] == (g, i)
            e = prev[1] + (1 if hs == 0 or spr != prev[2] else 0) if same else 0
            if an.sprite(e) != spr:
                at = [k for k in range(len(an) + sum(q[0] for q in an.loop) * 2 + 1) if an.sprite(k) == spr]
                if at:
                    e = min(at, key=lambda k: (abs(k - e), -k))
                else:
                    # Omega Red's s.HP (7/2) ends on 7/3's pictures: the group's script that has this one
                    k = next((k for k in range(8) if k != i and has(ids[w], g, k, spr) is not None), None)
                    if k is None:
                        misses.append([slug, a, t['cell']['d'], w, f, g, i, spr])
                    else:
                        i, e = k, has(ids[w], g, k, spr)
            px = x + (back.get(w, 0) if f < 0 else 0)
            got.append([f, g, i, e, 1 if dd else -1, px * M.DOT_X + off, max(0, y) * M.DOT_Y])
            prev = ((g, i), e, spr)
        out[w] = T.runs(got)
    if 'cam_x' in fr[0]:
        # the camera's own eye, across and above its lowest (95 units)
        out['cam'] = knots([[f, fr[f]['cam_x'] * M.DOT_X + off, max(0, fr[f]['cam_y'] - 95) * M.DOT_Y] for f in range(f0, end + 1)])
    return out, f0, end, [c for c in cs if c[0] <= end]


def ryu_cells():
    """the traces of his page's first-level cells (test_sim_trace.py), named <setup>_<defence>[_tr][_call]"""
    m = json.loads((ROOT / 'tests' / 'autotest' / 'wakeup_matrix.json').read_text(encoding='utf-8'))['cells']
    names = {f"{c['a']}_{c['d']}" + ('_tr' if c['tr'] else '') + ('_call' if c.get('call') else '') for c in m if c['d'] != 'tag'}
    ups = json.loads((ROOT / 'web' / 'src' / 'design' / 'truelow.json').read_text(encoding='utf-8'))['rows']['ryu']
    names |= {f"{a}_{r['id']}" for a in {c['a'] for c in m} for r in ups}      # (↑, then a move)
    # his page's EM Disruptor column is a pair page's: its rows of that kind are test_pair_own.py's
    return sorted(p for p in (ROOT / 'build' / 'sim').glob('trace_*.json') if p.stem[6:] in names) + sorted((SIM / 'magneto_ryu').glob('trace_proj_up_*.json'))


def packed(paths, slug, ids, misses, whole=False, until=None, ends=None):
    """until: {cell: the frame its scene has to reach}; ends: {cell: its scene's last frame, whatever is in it}
    -> the runs every cell shares, {cell: its frames, contacts and each fighter's runs}"""
    table, seen, cells = [], {}, {}
    for p in paths:
        t = json.loads(p.read_text(encoding='utf-8'))
        if t.get('f1') is None or len(t['rows']) < 20:
            continue
        if until and until.get(p.stem[6:]):
            t['until'] = until[p.stem[6:]]
        if ends and p.stem[6:] in ends:
            t['end'] = ends[p.stem[6:]]
        S, f0, end, cs = scene(t, slug, ids, misses, whole and p.parent.name == 'sim')
        c = {'f': f0, 'e': end, 'c': cs}
        for w, runs in S.items():
            if w == 'cam':
                c['cam'] = runs
                continue
            refs = []
            for r in runs:
                k = tuple(r)
                if k not in seen:
                    seen[k] = len(table)
                    table.append(r)
                refs.append(seen[k])
            # neighbours in the table are written as [first, how many]
            pack = []
            for n in refs:
                if pack and pack[-1][0] + pack[-1][1] == n:
                    pack[-1][1] += 1
                else:
                    pack.append([n, 1])
            c['k' if w == 'c' else w] = [z for q in pack for z in q]   # (k: the partner; c is the contacts)
        cells[p.stem[6:]] = c
    return table, cells


def main(only):
    OUT.mkdir(parents=True, exist_ok=True)
    total, misses, size = 0, [], 0
    for d in sorted(SIM.glob('magneto_*')):
        slug = d.name[8:]
        if slug not in IDS or (only and slug not in only):
            continue
        ids = {'r': IDS[slug], 'm': 0x2C, 'p': 0x08, 'c': 0x00 if slug == 'captain_commando' else 0x38}
        paths = ryu_cells() if slug == 'ryu' else sorted(d.glob('trace_*.json'))
        table, cells = packed(paths, slug, ids, misses, slug == 'ryu')
        total += len(cells)
        js = json.dumps({'runs': table, 'cells': cells}, separators=(',', ':'))
        (OUT / f'magneto_{slug}.js').write_text('/* Made by tests/autotest/cast_scenes.py from Flycast traces. Do not edit by hand. */\n'
                                               f'(window.MVC2_WAKEUP=window.MVC2_WAKEUP||{{}}).magneto_{slug}={js};\n', encoding='utf-8', newline='\n')
        size += len(js)
    print(f'{total} scenes, {size // 1024} KB; frames whose sprite the animation lacks: {len(misses)}', misses[:8])


if __name__ == '__main__':
    main(sys.argv[1:])

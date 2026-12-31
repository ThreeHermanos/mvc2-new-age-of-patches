"""Every second step the explorer shows for Storm, Iron Man and Sentinel, held against its own recording.

For each follow-up in docs/wakeup/<attacker>_<defender>_2.js and _2_call.js:
  - the page's cell is the one second_any.py picks from the plays, and it has a scene
  - the moves its words name come out, in that order, before the hit it ends on, and Psylocke is on the screen where they name her and only there
  - the defender is in hit stun on every frame from the setup's hit to the last of the combo, and guards nothing on the way
  - a snapback's defender leaves the screen, and a double snapback's assist takes its hit
  - a relaunch takes all of the assist's life with him on the stage, and every launcher but the first hits him before he has landed
  - the scene shows each of those hits as a contact, and runs past the last

  SEC_ATT=storm python tests/autotest/second_check.py [--call] [defender ...]
"""
import collections
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / 'tools' / 'autotest')]
import cast_scenes as C  # noqa: E402
import second_any as A  # noqa: E402
import second_read as RD  # noqa: E402

MOVE = {v: k for k, v in A.MOVE.items()}


def page(name):
    p = C.OUT / f'{name}.js'
    s = p.read_text(encoding='utf-8')
    return json.loads(s[s.index('=', s.index(f').{name}')) + 1:].rstrip().rstrip(';'))


def moves(fr, a, b):
    """what the attacker does from a to b: each move as it begins, as the traces name it"""
    out, prev = [], None
    for f in range(a, b + 1):
        u = fr.get(f)
        if not u:
            continue
        k = (u['m_act'], u['m_g'], u['m_i']) if u['m_act'] in (20, 21, RD.SNAP) else None
        if k and k != prev:
            out.append((f, *k))
        prev = k
    return out


def named(text):
    """the moves the words name, in order"""
    return re.findall(r'(?:cr|s|j)\.[LMH][PK]|snapback', text)


def check(slug, st, s, n, m, k, v, rnd, say, P, call):
    bad = []
    t = RD.load(A.SIM / rnd / slug / f'{st}_{m}_cg.json.gz')
    fr, text = C.frames_of(t), say[0]
    c = (P['states'].get(st) or {}).get('cells', {}).get(n, {}).get('cg')
    q = P['cells'].get(f'{st}|{n}|cg')
    if not c or not q:
        return [('no cell' if not c else 'no scene', text)]
    if c['say'] != say:
        bad.append(('another follow-up on the page', text))
    last = v['last'] or 0
    end = v['snap_at'] if n == 'snap' else last
    did = moves(fr, s['at'] - 14, end + 1)
    i = 0
    for w in named(text):
        ok = (lambda x: x[1] == RD.SNAP) if w == 'snapback' else (lambda x, w=w: (x[2], x[3]) == MOVE[w])
        j = next((y for y in range(i, len(did)) if ok(did[y])), None)
        if j is None:
            bad.append((f'{w} does not come out', text))
            break
        if w != 'snapback' and not any(did[j][0] <= h[0] < (did[j + 1][0] if j + 1 < len(did) else end + 1) for h in v['hits'] if h[1] == 'r'):
            bad.append((f'{w} misses', text))
        i = j + 1
    psy = any((fr.get(f) or {}).get('p_be') for f in range(s['last'] + 2, end + 1))
    if psy != ('Psylocke' in text) and s['a'] != 'dashpsy':
        bad.append(('Psylocke is there, unnamed' if psy else 'Psylocke is not there', text))
    if c['combo']:
        a = next(h[0] for h in v['hits'] if h[1] == 'r')
        out = [f for f in range(max(a, 0) + 1, last) if f in fr and fr[f]['r_r1'] not in (RD.STUN, RD.CAUGHT)]
        if out:
            bad.append(('out of hit stun in the combo', text))
        if any(a < f <= last for f in v['blocks']):
            bad.append(('a hit of the combo is guarded', text))
    else:
        bad.append(('no combo', text))
    if n == 'snap' and not (v['snapped'] and v['gone']['r']):
        bad.append(('the defender stays', text))
    hb = c.get('hb')
    if hb:
        if not any(abs(f - hb['at']) <= 1 for f, _ in v['cap']['hits']):
            bad.append(('the snapback misses the assist', text))
        if hb.get('fu'):
            fu = v['fu']
            if v['cap']['dmg'] < RD.LIFE or any(not fr[f].get('c_be') or fr[f].get('c_act') == 28 for f in range(hb['at'] + 1, fu['ko']) if f in fr):
                bad.append(('the assist gets away', text))
            # (on the frame he touches down at the latest: his height is read after the hit)
            if any(max(fr[g]['c_y'] for g in range(f - 3, f) if g in fr) <= 0 for f in fu['launchers'][1:]):
                bad.append(('a launcher finds him on the floor', text))
    if q['e'] < end:
        bad.append(('the scene ends too soon', text))
    for h in (x[0] for x in v['hits'] if x[1] == 'r' and s['at'] <= x[0] <= last):
        if not any(x[2] == 'r' and x[3] != 'guard' and abs(x[0] - h) <= 1 for x in q['c']):
            bad.append(('a hit the scene does not mark', text))
            break
    if any(x[2] == 'r' and x[3] == 'guard' and s['at'] < x[0] <= last for x in q['c']):
        bad.append(('the scene marks a guard', text))
    return bad


def one(q):
    slug, S, W, call = q
    P, R, n, out = page(f"{A.ATT}_{slug}_2{'_call' if call else ''}"), A.reads(call, slug), 0, []
    for st, s in S.items():
        if s['k'] != 'hit':
            continue
        l = A.shown(s, R.get((slug, st), {}), W, (slug, st))
        if set(P['states'].get(st, {}).get('cells', {})) != {x[0] for x in l}:
            out.append((slug, st, '', 'the page has other follow-ups', ''))
        for x in l:
            n += 1
            out += [(slug, st, x[1], *b) for b in check(slug, st, s, *x, P, call)]
    return n, out


def main(argv):
    call = '--call' in argv
    only = [a for a in argv if a != '--call']
    S = json.loads((A.DIR / f"{'call_' if call else ''}states.json").read_text(encoding='utf-8'))
    W = A.cover(S, A.reads(call))
    n, bad = 0, []
    with ProcessPoolExecutor(6) as ex:
        for k, l in ex.map(one, [(d, o, W, call) for d, o in S.items() if not only or d in only]):
            n, bad = n + k, bad + l
    print(f"{A.ATT}{' with the call' if call else ''}: {n} follow-ups, {len({b[:3] for b in bad})} with something wrong")
    for (why, text), k in collections.Counter((b[3], b[4]) for b in bad).most_common(40):
        print(f'  {k:4} {why}: {text}   ({", ".join(" ".join(b[:3]) for b in [b for b in bad if (b[3], b[4]) == (why, text)][:2])})')
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

"""Collect test_wakeup_hit.py's measured second steps after a hit into web/src/design/wakeup2.json.

    python tests/autotest/wakeup_hit_results.py build/autotest/report.json [more reports]

Each test's RESULT line (test_wakeup2.judge) and TRACE line (test_wakeup_hit.trace) make one cell,
built as wakeup2_results.cell_of builds a blocked state's, plus:
  - hits: each time Ryu loses health after the first contact, [frame, who hit him (the slot in his
    'hit with' pointer: 1 Magneto, 2 Captain Commando, 3 Psylocke), damage];
  - stun: the runs of frames Ryu is in hit stun or thrown (routine_1 2 or 3), [first, last];
  - psy: Psylocke's call, {in: her first frame on screen, attack: her blade's first frame, or null
    when she didn't come};
  - combo_all: every hit on Ryu from the first contact to the cell's last lands inside one hit stun;
  - stop: the hyper combo and snapback stops (game_stop set), [first frame, frames]; bg: the
    hyper combo's background (hyper_bg_req set), the same;
  - ryu: Ryu's states from the first contact on, as runs {f, n, k, y0, y1, py, pf}: k is hit (in hit
    stun on the ground), air (in hit stun off it: launched), rec (recovering in the air), down
    (lying, act 23), getup (act 17), jump (free, off the ground) or free; y0/y1 his height at the
    run's ends and py/pf its highest point and frame, in dots up (game units × 7/15); x0/x1 his
    place at the run's ends, in dots across (game units × 3/5, docs/sprite-rendering.md).
Each state is written as {kind: 'hit', ...}, with the state's row and column lists and names; a
later report's pair replaces an earlier one's, and the states the reports don't cover keep what
the file had. The scores and sub-games are then worked out again (wakeup2_results.rescore).
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent / 'tools' / 'autotest'))
import wakeup2_results as WR  # noqa: E402

DEC = json.JSONDecoder()
MAG_SLOT, PSY_SLOT, ACT_SPECIAL = 1, 3, 21
SNAP_ACT, SNAP_ATK = 29, 63         # the snapback: N_SUPER, Magneto's attack 63 (measured)
ACT_DOWN, ACT_GET_UP, AIR_REC = 23, 17, (14, 15)
DOT_X, DOT_Y = 3 / 5, 7 / 15      # game units to the explorer's dots, across and up (tools/simulate.py)


def keep_ys(runs):
    """a run's heights frame by frame (ys, dots) where a straight line from y0 to y1 is more than a
    dot off one of them (a jump's or a launch's curve, a hit stop's hold in the air); else none. Its
    places across (xs) likewise, where the line is more than 4 dots off (a hold, then a flight: a
    snapback's launch of Ryu already in the air)"""
    for r in runs:
        ys, n = r.pop('ys'), r['n']
        if n > 2 and any(abs(y - (r['y0'] + (r['y1'] - r['y0']) * i / (n - 1))) > 1 for i, y in enumerate(ys)):
            r['ys'] = ys
        xs = r.pop('xs', None)
        if xs and r['k'] == 'air' and n > 2 and any(abs(x - (r['x0'] + (r['x1'] - r['x0']) * i / (n - 1))) > 4 for i, x in enumerate(xs)):
            r['xs'] = [round(x) for x in xs]
    return runs


def ryu_runs(rows, c0):
    """Ryu's runs of one state from the first contact (see the module's doc)"""
    def kind(d):
        if d['r_act'] == ACT_DOWN:
            return 'down'
        if d['r_act'] == ACT_GET_UP:
            return 'getup'
        if d['r_r1'] in (2, 3):
            return 'air' if d['r_y'] > 1 else 'hit'
        if d['r_act'] in AIR_REC and d['r_y'] > 1:
            return 'rec'
        return 'jump' if d['r_y'] > 1 else 'free'
    out = []
    for d in rows:
        if d['f'] < c0:
            continue
        k, y, x = kind(d), round(d['r_y'] * DOT_Y), round(d['r_x'] * DOT_X, 1)
        if out and out[-1]['k'] == k and out[-1]['f'] + out[-1]['n'] == d['f']:
            r = out[-1]
            r['n'] += 1
            r['y1'], r['x1'] = y, x
            r['ys'].append(y)
            r['xs'].append(x)
            if y > r['py']:
                r['py'], r['pf'] = y, d['f']
        else:
            out.append({'f': d['f'], 'n': 1, 'k': k, 'y0': y, 'y1': y, 'py': y, 'pf': d['f'], 'x0': x, 'x1': x, 'ys': [y], 'xs': [x]})
    return keep_ys(out)


def tests_of(report, prefix='hit2:'):
    """{title: (RESULT record, TRACE)} of a run.py report's tests whose title starts with prefix"""
    data = json.loads(Path(report).read_text(encoding='utf-8'))
    out = {}

    def strings(x):
        if isinstance(x, str):
            yield x
        elif isinstance(x, dict):
            for v in x.values():
                yield from strings(v)
        elif isinstance(x, list):
            for v in x:
                yield from strings(v)

    def grab(s, tag):
        j = s.find(tag + ' {')
        return DEC.raw_decode(s, j + len(tag) + 1)[0] if j >= 0 else None

    def walk(x):
        if isinstance(x, dict) and str(x.get('test', '')).startswith(prefix):
            rec = tr = None
            for s in strings(x):
                rec = rec or grab(s, 'RESULT')
                tr = tr or grab(s, 'TRACE')
            if rec:
                out[x['test']] = (rec, tr)
            return
        if isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(data)
    return out


def mag_runs(rows, c0):
    """Magneto's runs from the first contact: {f, n, act, atk, x0, x1, y0, y1} in dots, a run while
    his act (and, in an attack, its number: ATCK_NO) holds; the explorer replays them (second.ts)"""
    out = []
    for d in rows:
        if d['f'] < c0:
            continue
        act = d['m_act']
        atk = d['m_atk'] if act in (20, 21, 29) else None
        x, y = round(d['m_x'] * DOT_X, 1), round(d['m_y'] * DOT_Y)
        r = out[-1] if out else None
        if r and r['act'] == act and r['atk'] == atk and r['f'] + r['n'] == d['f']:
            r['n'] += 1
            r['x1'], r['y1'] = x, y
            r['ys'].append(y)
        else:
            out.append({'f': d['f'], 'n': 1, 'act': act, 'atk': atk, 'x0': x, 'x1': x, 'y0': y, 'y1': y, 'ys': [y]})
    return keep_ys(out)


def extra(tr, c0):
    """hits, stun, psy and combo from a cell's trace"""
    if not tr:
        return {}
    K = tr['keys']
    rows = [dict(zip(K, r)) for r in tr['rows']]
    hits, stun, psy_in, psy_at = [], [], None, None
    caph = []       # Captain hit by Magneto's side: [frame, by, damage, Ryu in hit stun then, by the snapback]
    snapR = []      # Ryu's hits by the snapback: frames
    prev = None
    for d in rows:
        f = d['f']
        # Magneto's snapback (act 29, N_SUPER, attack 63) on the frame before the damage: the move
        # that dealt it (a snapback entered in a chained hit's hit stop takes the act on that hit's frame)
        snap = prev is not None and prev['m_act'] == SNAP_ACT and prev['m_atk'] == SNAP_ATK
        if prev and d['r_hp'] < prev['r_hp'] and f > c0:
            hits.append([f, d.get('r_by'), prev['r_hp'] - d['r_hp']])
            if snap and d.get('r_by') == MAG_SLOT:
                snapR.append(f)
        if prev and d.get('c_hp') is not None and prev.get('c_hp') is not None and d['c_hp'] < prev['c_hp'] \
                and f > c0 and d.get('c_by') in (MAG_SLOT, PSY_SLOT):
            caph.append([f, d['c_by'], prev['c_hp'] - d['c_hp'], d['r_r1'] in (2, 3), snap and d['c_by'] == MAG_SLOT])
        hurt = d['r_r1'] in (2, 3)
        if hurt and (not stun or stun[-1][1] != f - 1):
            stun.append([f, f])
        elif hurt:
            stun[-1][1] = f
        # a call of the follow-up's: Psylocke coming on after the contact (in the Psylocke setups she
        # is still out from the first step, and A1 calls nothing until she has gone)
        if f > c0 and d['p_be'] and psy_in is None and not (prev and prev['p_be']):
            psy_in = f
        if psy_in is not None and psy_at is None and d['p_act'] == ACT_SPECIAL:
            psy_at = f
        prev = d
    first = next((s for s in stun if s[0] <= c0 <= s[1] + 1), None)
    combo = bool(hits) and first is not None and all(first[0] <= h[0] <= first[1] for h in hits)
    out = {'hits': hits, 'stun': stun, 'psy': {'in': psy_in, 'attack': psy_at} if psy_in else None,
           'combo_all': combo, 'ryu': ryu_runs(rows, c0), 'mag': mag_runs(rows, c0)}
    # a hyper combo's or snapback's stop (game_stop set: every fighter, the camera and the
    # projectiles hold) and the hyper combo's background (hyper_bg_req), as runs [first frame, frames]
    for key, out_key in (('stop', 'stop'), ('bg', 'bg')):
        runs = []
        for d in rows:
            if d.get(key):
                if runs and runs[-1][0] + runs[-1][1] == d['f']:
                    runs[-1][1] += 1
                else:
                    runs.append([d['f'], 1])
        if runs:
            out[out_key] = runs
    # a happy birthday: Magneto's snapback hits both Ryu and Captain Commando (on its own or at the
    # end of a chain); any other move that hits both is not one (the cell keeps its own verdict and
    # cap_damage says Captain was hit too)
    for f, by, dmg, held, snap in caph:
        run = next((s for s in stun if s[0] <= f <= s[1]), None)
        mine = [t for t in snapR if run and run[0] <= t <= run[1]]
        if snap and held and mine:
            out['hb'] = {'at': f, 'ryu_hit': mine[0], 'cap_damage': sum(x[2] for x in caph if x[4] and run[0] <= x[0] <= run[1]), 'by': 'snap'}
            # Captain hit before it (Psylocke's blade): where he is beside Ryu on the snapback's hit,
            # dots toward Magneto (the snapback launches them together, that far apart)
            d = next((d for d in rows if d['f'] == f), None)
            if d and caph[0][0] < f and d.get('c_x') is not None:
                toward = 1 if d['m_x'] >= d['r_x'] else -1
                out['hb']['cap_dx'] = round((d['c_x'] - d['r_x']) * DOT_X * toward, 1)
            break
    if caph:
        out['cap_damage'] = sum(x[2] for x in caph)
        out['cap_at'] = caph[0][0]
    return out


def free(reports):
    """the probes ('hit2 probe: <state> wait vs sg') -> tests/autotest/wakeup_hit_free.json: each
    state's free frames after the hit alone, and Magneto's first free frame on the ground"""
    import test_wakeup_hit as H
    out = json.loads(H.FREE_FILE.read_text(encoding='utf-8')) if H.FREE_FILE.exists() else {}
    for rep in reports:
        for title, (rec, tr) in tests_of(rep, 'hit2 probe:').items():
            st = title.split(': ', 1)[1].split(' ')[0]
            fr = rec.get('res', {}).get('free') or {}
            if not rec.get('pass') or not tr or fr.get('ryu') is None or fr.get('magneto') is None:
                print('  no free frames:', st, rec.get('why'))
                continue
            rows = [dict(zip(tr['keys'], r)) for r in tr['rows']]
            if rec['res'].get('mag_blocks') or rec['res'].get('blocks'):
                # with the call, Magneto's wait blocks the Corridor and judge counts from after it:
                # the free frames after the hit alone are read from the trace (free and not hit)
                import test_wakeup as W
                c = H.T2.STATES[st][2]
                ok = W.FREE_ACTS + (W.ACT_GUARD,)
                fr = {k: next((d['f'] for d in rows if d['f'] > c and d[p + 'r1'] == 0 and d[p + 'act'] in ok), None)
                      for k, p in (('ryu', 'r_'), ('magneto', 'm_'))}
            # a frame on the ground after one on the ground: a button pressed on the landing frame is
            # read while he is still in the air and gives an air normal (measured after the dash)
            mland = next((d['f'] for p, d in zip(rows, rows[1:]) if d['f'] >= fr['magneto'] and (d['m_y'] or 0) <= 0
                          and (p['m_y'] or 0) <= 0), fr['magneto'])
            out[st] = {'ryu': fr['ryu'], 'magneto': fr['magneto'], 'mland': mland}
    H.FREE_FILE.write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8')
    print(f'{H.FREE_FILE}: {len(out)} states')


def main(reports):
    import test_wakeup_hit as H
    import test_wakeup_cancel as C
    T = H.T2
    recs = {}
    for rep in reports:
        recs.update(tests_of(rep, ''))
    out = json.loads(WR.OUT.read_text(encoding='utf-8'))
    for m, name in {**H.HMAG, **H.HB_MAG}.items():
        out['mag'].setdefault(m, {'name': name, 'height': 'assist' if m == 'psy' else '', 'strength': ''})
    for m, name in C.CMAG.items():
        out['mag'].setdefault(m, {'name': name, 'height': '', 'strength': ''})
    n, bad = 0, []
    for title, (rec, tr) in recs.items():
        if not title.startswith(('hit2:', 'cancel2:')):
            continue
        st, m, r = rec['state'], rec['m'], rec['r']
        if st in C.STATES:
            if not rec['pass']:
                bad.append((st, m, r, rec.get('why')))
                continue
            a, d, c0, rf, mf, _ = T.STATES[st]
            S = out['states'].setdefault(st, {})
            cov = C.CANCEL[st.replace('+call', '')][3]
            S.update({'kind': 'cancel', 'a': a, 'd': d, 'call': True, 'mags': C.SHOWN, 'ryus': C.CRYU,
                      'contact': c0, 'names': dict(C.CMAG), 'free': {'ryu': rf, 'magneto': mf},
                      'covers': sorted(cov + [x + 'T' for x in cov]), 'tr': False,
                      'unavailable': {k: {'name': v[0], 'why': v[1]} for k, v in C.UNAVAILABLE.items()}})
            cell = WR.cell_of(T, st, m, rec)
            cell.update(extra(tr, c0))
            S.setdefault('cells', {}).setdefault(m, {})[r] = cell
            n += 1
            continue
        if st not in H.HIT_STATES:
            continue
        if not rec['pass']:
            bad.append((st, m, r, rec.get('why')))
            continue
        a, d, c0, rf, mf, _ = T.STATES[st]
        S = out['states'].setdefault(st, {})
        S.update({'kind': 'hit', 'a': a, 'd': d, 'call': T.CALLED(st), 'mags': H.hmags(st), 'ryus': H.state_ryus(st),
                  'contact': c0, 'names': H.names(st), 'free': {'ryu': rf, 'magneto': mf}, 'covers': H.covers(st),
                  'tr': H.TR[st], 'mland': H.ground(st)})
        if m not in H.hmags(st):
            continue
        cell = WR.cell_of(T, st, m, rec)
        cell.update(extra(tr, c0))
        S.setdefault('cells', {}).setdefault(m, {})[r] = cell
        n += 1
    # a state's rows are its options now (hmags): a row it no longer has goes
    for st, S in out['states'].items():
        if S.get('kind') == 'hit' and st in H.HIT_STATES:
            for m in [m for m in S.get('cells', {}) if m not in S['mags']]:
                del S['cells'][m]
            # and a row's answers are its own (row_ryus: in the air, the jump-out's)
            for m, row in S.get('cells', {}).items():
                for r in [r for r in row if r not in H.row_ryus(st, m)]:
                    del row[r]
    WR.OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'{WR.OUT}: {n} hit pairs; {len(bad)} did not count')
    for b in bad:
        print('  did not count:', *b)
    WR.rescore()


if __name__ == '__main__':
    if sys.argv[1:2] == ['--free']:
        free(sys.argv[2:])
    else:
        main(sys.argv[1:])

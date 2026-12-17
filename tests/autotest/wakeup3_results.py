"""Collect test_wakeup3.py's measured later steps into web/src/design/wakeup3.json, and link the
earlier cells that end in each step's start state.

    python tests/autotest/wakeup3_results.py --ends END1 END2 -- REPORT [REPORT ...]

END1, END2: run.py reports of test_wakeup.py and test_wakeup2.py (their RESULT lines carry each
cell's end state: who is free first, where both are). REPORT: run.py reports of test_wakeup3.py;
a later report's line replaces an earlier one for the same pair, and lines whose earlier steps
did not replay as measured ("pass": false) are left out and listed.

The neutral rule (tests/autotest/wakeup_neutral.py) reads every end state: a cell continues while
the side free first can touch the other before he is free. A main cell that continues links to
its second step (MAIN below; the cells with a second step in wakeup2.json keep it); a second-step
or new-second-step cell that continues links to the shared third step it ends closest to
(third()). A third-step cell that continues gets no step: it states who leads, by how much.

wakeup3.json:
  opts: {id: name}
  bases[id]: layer, title, path (how it is reached), free {ryu, magneto}, gap (game units),
    mags, ryus, cells[m][r] {k, side, score, at, dmg, free, adv, gap (game units, on the side ahead's free frame), end: [neutral|open|terminal,
    the reason], next: a third step's id or null}, game (the sub-game, as wakeup2.json's)
  links: main {"a|d|tr|call": {base, end}}, two {"state|m|r": {base, end}}
  open: earlier cells that continue but link to nothing, with why
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent / 'tools' / 'autotest'))
OUT = HERE.parent.parent / 'web' / 'src' / 'design' / 'wakeup3.json'

from wakeup_neutral import classify, main_class, results  # noqa: E402
from wakeup2_results import game_of, score  # noqa: E402

# main cells that continue -> their second step (by attack, defence, True Reversals); call cells
# go to the Corridor's two states by distance. late and thr1 keep their verdicts.
MAIN = {('crhp', 'sg', False): 'crhp_blk', ('crhp', 'cg', False): 'crhp_blk', ('crhp', 'ub', False): 'crhp_blk',
        ('dashpsy', 'xg', False): 'dpsy_blk', ('dashpsy', 'fj', False): 'dpsy_blk', ('dashpsy', 'cfj', False): 'dpsy_blk',
        ('dashpsy', 'tech', False): 'dpsy_blk',
        ('dashpsy', 'srk', True): 'srk_whiff', ('slp', 'cg', False): 'slp_whiff',
        ('thr4', 'tech', False): 'tech_thr4', ('thr4', 'pb', False): 'tech_thr4'}
SKIP = ('late', 'thr1')
# linked whatever the main run's end state says: the s.LP whiffs over the crouch, and the main
# run reads Ryu's guard pose through the s.LP as busy (free on 13); the step itself measures his
# attacks coming out from frame 3 (with the call too: Captain lands on 23, after the punish)
FORCE = {('slp', 'cg'): 'slp_whiff'}
# the main cells with a second step already (wakeup2.json): second.ts STATE_OF
SECOND = {'meaty': ('cg', 'nj', 'fj', 'cnj', 'cfj'), 'slp': ('sg', 'ub'), 'tjf': ('sg', 'ub'), 'tjx': ('xg', 'fj', 'cfj', 'tech')}
CLOSE = 200        # game units: Ryu ahead within this is close
M_FAR = 200        # game units: Magneto ahead farther than this is far


def lead_gap(res):
    """(who is ahead, by how many frames, the gap on the leader's free frame)"""
    f = res.get('free') or {}
    if f.get('ryu') is None or f.get('magneto') is None:
        return None, None, None
    adv = f['ryu'] - f['magneto']
    who = 'magneto' if adv > 0 else 'ryu'
    at = res.get('at_mag' if who == 'magneto' else 'at_ryu') or {}
    return who, abs(adv), at.get('gap')


def late_move(rec):
    """Ryu's heavy fireball thrown on or after the frame the cell's next step would start (the first
    side's free frame): the step would begin with his second-step move still to come, so the cell ends
    as it is, with no third step"""
    res, free = rec.get('res') or {}, [f for f in ((rec.get('res') or {}).get('free') or {}).values() if f is not None]
    if rec.get('r') != 'fb' or not free:
        return False
    return any(e[1] == 'ryu_atk' and e[0] >= min(free) for e in rec.get('events') or [])


def third(res, r=None, call=False, rec=None):
    """the shared third step an open cell ends closest to, or (None, why)"""
    if rec is not None and late_move(rec):
        return None, "Ryu's fireball comes after the first side is free: the second step's moves aren't over"
    who, n, gap = lead_gap(res)
    if who is None:
        return None, 'a side is never free in the window'
    if who == 'ryu':
        if call and n >= 16:
            return 'r_far', None
        if n >= 16:
            return ('r_close' if gap <= CLOSE else 'r_far'), None
        return 'r_mid', None
    # Magneto ahead: by distance first (the far state is the one after a push block, the only
    # far Magneto lead measured), then by lead
    if gap is not None and gap > M_FAR:
        return 'm_pbfar', None
    return ('m_pb' if n >= 16 else 'm_close'), None


def collect(reports):
    recs, bad = {}, []
    for rep in reports:
        for name, r in results(rep):
            if 'base' not in r:
                continue
            key = (r['base'], r['m'], r['r'])
            if not r['pass']:
                bad.append(key + (r.get('why'),))
                recs.pop(key, None)
                continue
            recs[key] = r
    return recs, bad


def main(argv):
    import test_wakeup3 as T
    i = argv.index('--')
    end1, end2 = argv[argv.index('--ends') + 1:i]
    recs, bad = collect(argv[i + 1:])
    out = {'note': 'Measured in Flycast by tests/autotest/test_wakeup3.py; written by wakeup3_results.py.',
           'opts': T.NAMES, 'bases': {}, 'links': {'main': {}, 'two': {}}, 'open': []}
    for b, B in T.BASES.items():
        MS, RS = T.options(b)
        cells = {}
        for m in MS:
            for r in RS:
                rec = recs.get((b, m, r))
                if not rec:
                    continue
                res = rec['res']
                c = {'k': res['k'], 'at': res.get('at'), 'dmg': res.get('dmg'), 'free': res.get('free'), 'adv': res.get('adv'),
                     'gap': lead_gap(res)[2], 'blocks': res.get('blocks'), 'mblocks': res.get('mag_blocks'),
                     'end': res.get('end'), 'track': res.get('track')}
                c['side'], c['score'] = score(c)
                c['next'] = None
                if B['layer'] == 2 and c['end'] and c['end'][0] == 'open':
                    c['next'], _ = third(res, r, call=b.startswith('cor_'))
                cells.setdefault(m, {})[r] = c
        p = B['path']
        out['bases'][b] = {'layer': B['layer'], 'title': B['title'], 'path': list(p), 'free': {'ryu': B['rf'], 'magneto': B['mf']},
                           'gap': B['gap'], 'mags': MS, 'ryus': RS, 'cells': cells, 'game': game_of(cells, MS, RS) if cells else None}
    # the explorer's verdict now (wakeup_matrix.json, made from engine.ts), by cell
    NOW = {(c['a'], c['d'], bool(c['tr']), bool(c.get('call'))): c['side']
           for c in json.loads((Path(__file__).resolve().parent / 'wakeup_matrix.json').read_text(encoding='utf-8'))['cells']}
    # the links: main cells
    for name, r in results(end1):
        if 'end' not in r or not r.get('end'):
            continue
        a, d, tr, call = r['a'], r['d'], r['tr'], r['call']
        if a in SKIP or d in SECOND.get(a, ()) and not (call and d in ('nj', 'fj', 'cnj', 'cfj')):
            continue
        e = r['end']
        cls = main_class(r)
        key = f'{a}|{d}|{int(tr)}|{int(call)}'
        if (a, d) in FORCE:
            out['links']['main'][key] = {'base': FORCE[(a, d)], 'end': ['open', 'Ryu free from frame 3 (measured in the step)']}
            continue
        if cls[0] != 'open':
            continue
        # a cell the explorer gives Ryu (his reversal, jab or throw lands) ends the scenario there
        if NOW.get((a, d, bool(tr), bool(call))) == 'R':
            continue
        base = None if call else MAIN.get((a, d, tr))
        if base is None and call:
            who, n, gap = lead_gap(e)
            base = ('cor_close' if gap is not None and gap <= 150 else 'cor_mid') if who == 'ryu' else 'tech_thr4' if a == 'thr4' else None
        if base:
            out['links']['main'][key] = {'base': base, 'end': cls}
        else:
            out['open'].append({'cell': key, 'end': cls, 'why': 'no step for it'})
    # second-step cells
    for name, r in results(end2):
        if 'res' not in r or 'state' not in r:
            continue
        res = r['res']
        cls = classify(res['k'], res.get('free'), res.get('at_ryu'), res.get('at_mag'))
        if cls[0] != 'open':
            continue
        key = f"{r['state']}|{r['m']}|{r['r']}"
        base, why = third(res, r['r'], call=r['state'].endswith('+call'), rec=r)
        if base:
            out['links']['two'][key] = {'base': base, 'end': cls}
        else:
            out['open'].append({'cell': key, 'end': cls, 'why': why})
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    n = sum(len(row) for B in out['bases'].values() for row in B['cells'].values())
    print(f'{OUT}: {n} cells in {len(out["bases"])} steps; links: {len(out["links"]["main"])} main, '
          f'{len(out["links"]["two"])} second-step; {len(out["open"])} open cells without a step')
    for b in bad:
        print('  did not count:', *b)
    for o in out['open']:
        print('  open, no step:', o['cell'], o['why'])


if __name__ == '__main__':
    main(sys.argv[1:])

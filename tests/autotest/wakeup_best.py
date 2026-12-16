"""The best wake-up options, from the all-pairs test results: web/src/design/best_wakeup.json.

  python tests/autotest/wakeup_best.py

Reads each pair's matrix (tests/autotest/wakeup/<character>.json: its setups, options and cells), the
test results (tests/autotest/wakeup_results/<attacker>_<defender>.json: damage, pass) and the measured
verdicts (tests/autotest/wakeup_measured.json: who is ahead after the cell, measured). A cell's outcome is
its measured verdict where there is one, else the matrix's, which the test confirmed; only cells the tests
played and passed count. 'M' the attacker comes out ahead (a hit, a throw, a punish), 'R' the defender, 'N'
even. A cell is marked measured when its verdict comes from a measurement (wakeup_measured.json, or a
matrix cell whose basis is measured) rather than the box model alone.

  defenders   each character waking up against Magneto's setups (the original game, no True Reversals;
              the reversal with True Reversals as its own option): per option the setups that beat it
              and those it beats, the damage taken and dealt; the safest option (fewest setups beat it,
              then least damage taken) and the best rewarded (most setups it beats, then most damage)
  magneto     Magneto's setups over every defender and option: how many they beat, and the characters
              whose options beat them
  attackers   each character's own setups against Ryu waking up: how many of Ryu's options each beats,
              and the ones Ryu beats
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, 'web', 'src', 'design', 'best_wakeup.json')


def load(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


MEAS = load(os.path.join(HERE, 'wakeup_measured.json'))['cells']


def pair_cells(mx, att, de):
    """(a, d, tr) -> the outcome, from the matrix side mx (asAttacker / asDefender of a matrix file)."""
    rp = os.path.join(HERE, 'wakeup_results', f'{att}_{de}.json')
    res = {(c['a'], c['d'], bool(c['tr'])): c for c in load(rp)['cells']} if os.path.exists(rp) else {}
    meas = MEAS.get(f'{att}|{de}', {})
    out = {}
    for c in mx['cells']:
        k = (c['a'], c['d'], bool(c['tr']))
        r = res.get(k)
        if not r or r.get('result') != 'PASS':
            continue
        m = meas.get(f"{c['a']}|{c['d']}|{1 if c['tr'] else 0}")
        side = m['side'] if m else c['side']
        dmg = r.get('damage') or {}
        dkey = de + ' (defender)' if de == att else de
        out[k] = {'side': side, 'short': (m or c)['short'], 'title': c['title'] if not m else (m.get('title') or c['title']),
                  'measured': bool(m) or c.get('basis') == 'measured',
                  'taken': dmg.get(dkey, 0) or 0, 'dealt': sum(v or 0 for n, v in dmg.items() if n != dkey)}
    return out


def names(mx):
    return ({a['id']: a['name'] for a in mx['attacks']}, {d['id']: d['name'] for d in mx['defences']},
            {a['id']: a.get('short', a['name']) for a in mx['attacks']}, {d['id']: d.get('short', d['name']) for d in mx['defences']})


def options_of(cells, mx):
    """per defender option (the reversal with True Reversals its own): what beats it, what it beats"""
    an, dn, ash, dsh = names(mx)
    rows = []
    for d in [x['id'] for x in mx['defences']]:
        for tr in (False, True):
            cs = [(a, cells[(a, d, tr)]) for a in an if (a, d, tr) in cells]
            if not cs or (tr and (d != 'srk' or dn[d].startswith('Reversal (none'))):
                continue
            rows.append({
                'd': d + (' TR' if tr else ''), 'name': dn[d] + (' (True Reversals)' if tr else ''), 'short': dsh[d] + (' TR' if tr else ''),
                'played': len(cs),
                'beatenBy': [{'a': a, 'name': ash[a], 'm': c['measured']} for a, c in cs if c['side'] == 'M'],
                'beats': [{'a': a, 'name': ash[a], 'm': c['measured']} for a, c in cs if c['side'] == 'R'],
                'even': sum(1 for _, c in cs if c['side'] == 'N'),
                'taken': sum(c['taken'] for _, c in cs), 'dealt': sum(c['dealt'] for _, c in cs)})
    return rows


def pick(rows):
    safe = min(rows, key=lambda r: (len(r['beatenBy']), r['taken'], -len(r['beats']), -r['dealt']))
    best = max(rows, key=lambda r: (len(r['beats']), r['dealt'], -len(r['beatenBy']), -r['taken']))
    return safe['d'], best['d']


def picks(rows):
    """the original game's picks (no True Reversals), and those with True Reversals where they differ"""
    safe, best = pick([r for r in rows if not r['d'].endswith(' TR')])
    safe_tr, best_tr = pick([r for r in rows if r['d'] != 'srk'])
    return {'safest': safe, 'best': best, 'safestTR': safe_tr if safe_tr != safe else None, 'bestTR': best_tr if best_tr != best else None}


def main():
    idx = sorted(f[:-5] for f in os.listdir(os.path.join(HERE, 'wakeup')) if f.endswith('.json') and f != 'index.json')
    defenders, attackers = [], []
    mag = {}            # setup -> counts and who beats it
    for slug in idx:
        J = load(os.path.join(HERE, 'wakeup', f'{slug}.json'))
        name = J.get('character', {}).get('name', slug) if isinstance(J.get('character'), dict) else slug
        mx = J['asDefender']
        cells = pair_cells(mx, 'magneto', slug)
        if cells:
            rows = options_of(cells, mx)
            defenders.append({'slug': slug, 'name': name, **picks(rows), 'options': rows,
                              'measured': sum(1 for c in cells.values() if c['measured']), 'cells': len(cells)})
            an, dn, ash, dsh = names(mx)
            for (a, d, tr), c in cells.items():
                if tr:
                    continue
                g = mag.setdefault(a, {'a': a, 'name': an[a], 'short': ash[a], 'M': 0, 'N': 0, 'R': 0, 'lose': {}})
                g[c['side']] += 1
                if c['side'] == 'R':
                    g['lose'].setdefault(d, []).append({'c': name, 'm': c['measured']})
        mxa = J['asAttacker']
        cells = pair_cells(mxa, slug, 'ryu')
        if cells:
            an, dn, ash, dsh = names(mxa)
            ss = []
            for a in an:
                cs = [(d, cells[(a, d, False)]) for d in dn if (a, d, False) in cells]
                if not cs:
                    continue
                ss.append({'a': a, 'name': an[a], 'short': ash[a], 'played': len(cs),
                           'beats': [{'d': d, 'name': dsh[d], 'm': c['measured']} for d, c in cs if c['side'] == 'M'],
                           'loses': [{'d': d, 'name': dsh[d], 'm': c['measured']} for d, c in cs if c['side'] == 'R']})
            if ss:
                top = max(ss, key=lambda s: (len(s['beats']) - len(s['loses']), len(s['beats'])))
                attackers.append({'slug': slug, 'name': name, 'best': top['a'], 'setups': ss,
                                  'measured': sum(1 for c in cells.values() if c['measured']), 'cells': len(cells)})
    dshort = {}
    for d in defenders:
        for r in d['options']:
            dshort.setdefault(r['d'], r['short'] if r['short'] != 'No rev.' else 'Reversal')
    magneto = sorted(({**g, 'lose': [{'d': d, 'name': dshort.get(d, d), 'chars': v} for d, v in g['lose'].items()]} for g in mag.values()),
                     key=lambda g: (-(g['M'] - g['R']), g['R']))
    # the summary: how often each option is the safest / best, and Magneto's setups in order
    tally = lambda k: sorted(((sum(1 for d in defenders if d[k] == o), o) for o in {d[k] for d in defenders}), reverse=True)
    opt_name = {}
    for d in defenders:
        for r in d['options']:
            opt_name.setdefault(r['d'], r['name'])
    summary = {
        'defenders': len(defenders), 'attackers': len(attackers),
        'cells': sum(d['cells'] for d in defenders) + sum(a['cells'] for a in attackers),
        'measured': sum(d['measured'] for d in defenders) + sum(a['measured'] for a in attackers),
        'safest': [{'d': o, 'name': opt_name[o], 'n': n} for n, o in tally('safest')],
        'best': [{'d': o, 'name': opt_name[o], 'n': n} for n, o in tally('best')],
    }
    out = {'note': 'Made by tests/autotest/wakeup_best.py from the all-pairs test results. Do not edit by hand.',
           'summary': summary, 'defenders': defenders, 'magneto': magneto, 'attackers': attackers}
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    print(f"{len(defenders)} defenders, {len(attackers)} attackers, {summary['cells']} cells "
          f"({summary['measured']} measured) -> {os.path.relpath(OUT, ROOT)}")


if __name__ == '__main__':
    sys.exit(main())

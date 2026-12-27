"""real_nat.json: where each attacker's knockdown leaves both fighters, from test_real_setup.py's probes (build/sim/real/probe,
nobody placed or held) and, for Magneto's slam on the defenders his usual combo drops on, the combos that worked
(build/sim/real/slam and /find). real_kd.py plays from it.

  python tests/autotest/real_nat.py
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REAL, OUT = ROOT / 'build' / 'sim' / 'real', HERE / 'real_nat.json'
CHARS = [p.stem for p in sorted((HERE / 'wakeup').glob('*.json')) if p.stem != 'index']
IDS = {c['slug']: c['id'] for c in json.loads((ROOT / 'web/src/design/profiles.json').read_text(encoding='utf-8'))['chars']}
WALK = json.loads((ROOT / 'web/src/design/game_tables.json').read_text(encoding='utf-8'))['walk_spd_tbl']
FREE = {0, 1, 4, 5, 6, 7, 8, 9}


def read(p):
    t, cur, i, fr = json.loads(p.read_text(encoding='utf-8')), {}, 0, []
    rows = t['rows']
    for v in range(rows[0][0], rows[-1][0] + 1):
        while i < len(rows) and rows[i][0] <= v:
            cur = {**cur, **rows[i][2]}
            i += 1
        fr.append(cur)
    hits = [j for j in range(1, len(fr)) if fr[j]['d_hp'] < fr[j - 1]['d_hp']]
    if not hits:
        return None
    up = next((j for j in range(hits[-1], len(fr)) if fr[j]['d_act'] == 0x11 and fr[j]['d_r1'] == 0), None)
    if up is None:
        return None
    f1 = next((j for j in range(up, len(fr)) if fr[j]['d_act'] != 0x11), None)
    go = next((j for j in range(hits[-1], len(fr)) if fr[j]['a_act'] in FREE and fr[j]['a_r1'] == 0 and fr[j]['a_y'] <= 0), None)
    if f1 is None or go is None:
        return None
    lie = next((j for j in range(hits[-1], up) if fr[j]['d_act'] == 0x17 and fr[j]['d_r1'] == 0), None)
    d = fr[max(go, up)]['a_x'] - fr[max(go, up)]['d_x']
    return {'free': go - f1 + 1, 'dist': round(abs(d), 1), 'cross': d < 0, 'lie': lie - f1 + 1 if lie is not None else None, 'rise': f1 - up}


def main():
    out = {}
    probes = sorted((REAL / 'probe').glob('*.json'))
    # (a slam whose usual combo never launched him has no probe)
    probes += [REAL / 'probe' / f'magneto_{d}_slam.json' for d in CHARS if not (REAL / 'probe' / f'magneto_{d}_slam.json').exists()]
    for p in probes:
        name, kd = p.stem.rsplit('_', 1)
        att = next(a for a in sorted(CHARS, key=len, reverse=True) if name.startswith(a + '_') and name[len(a) + 1:] in CHARS)
        d = name[len(att) + 1:]
        n, way = read(p) if p.exists() else None, ['dash', 60]
        if kd == 'slam' and n is None:
            for q, w in ((REAL / 'slam' / f'{d}_30_1.json', ['dash', 30]), (REAL / 'find' / f'{d}_dash_30.json', ['armour', 30]),
                         (REAL / 'find' / f'{d}_lplkhp_150.json', ['magic', 150])):
                m = read(q) if q.exists() else None
                if m and m['free'] <= -20:
                    n, way = m, w
                    break
        if n is None:
            print(att, d, kd, ': no knockdown')
            continue
        w = WALK[IDS[att]]
        out[f'{att}|{d}|{kd}'] = {**n, 'walk': round(abs(w[0]) * 5 / 3 / 256, 2), 'back': round(abs(w[1]) * 5 / 3 / 256, 2), **({'slam': way} if kd == 'slam' else {})}
    OUT.write_text('{\n' + ',\n'.join(f'{json.dumps(k)}: {json.dumps(v)}' for k, v in sorted(out.items())) + '\n}\n', encoding='utf-8', newline='\n')
    for a in sorted({k.split('|')[0] for k in out}):
        for kd in ('sweep', 'slam'):
            l = [v for k, v in out.items() if k.startswith(a + '|') and k.endswith(kd)]
            if l:
                print(a, kd, len(l), 'free', sorted({v['free'] for v in l}), 'dist', min(v['dist'] for v in l), max(v['dist'] for v in l), 'crosses', sum(v['cross'] for v in l), 'lies', sorted({v['lie'] for v in l}, key=str), 'rise', {v['rise'] for v in l})


if __name__ == '__main__':
    main()

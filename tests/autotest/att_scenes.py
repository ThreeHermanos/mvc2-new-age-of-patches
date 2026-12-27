"""The explorer's scenes of an attacker's setups from the real knockdown, as Flycast played them: test_pair_att.py's traces made
into docs/wakeup/<attacker>_<defender>.js (cast_scenes.py's format). A cell whose punish lands in the
second pass is drawn from that play, every other one from the first.

  python tests/autotest/att_scenes.py sentinel [defender ...]
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import att_measured as M  # noqa: E402
import cast_scenes as C  # noqa: E402
from att_try import landed  # noqa: E402

ONE, TWO = C.ROOT / 'build' / 'sim' / 'att', C.ROOT / 'build' / 'sim' / 'att2'


def play_of(one, two):
    if not two.exists():
        return one
    t, t2 = (json.loads(f.read_text(encoding='utf-8')) for f in (one, two))
    return two if (M.goes_low(t, t2) if t2['plan'].get('keeps') else landed(t, t2)) else one


def pair(q):
    att, slug = q
    misses, name = [], f'{att}_{slug}'
    ids = {'r': C.IDS[slug], 'm': C.IDS[att], 'p': 0x08, 'c': 0x00 if slug == 'captain_commando' else 0x38}
    paths = [play_of(p, TWO / name / p.name) for p in sorted((ONE / name).glob('trace_*.json'))]
    # (a super's hit can come long after the first contact: every scene runs to the frame its verdict names)
    raw = (C.OUT / f'{att}_cells.js').read_text(encoding='utf-8')
    said = json.loads(raw[raw.index('=', raw.index(f').{att}')) + 1:raw.rindex(';')]).get(slug) or {}
    until = {f'{a}_{d}' + ('_tr' if tr == '1' else ''): v['ev'].get('at') for (a, d, tr), v in ((k.split('|'), v) for k, v in said.items()) if v != 1}
    table, cells = C.packed(paths, slug, ids, misses, until=until)
    js = json.dumps({'runs': table, 'cells': cells}, separators=(',', ':'))
    (C.OUT / f'{name}.js').write_text('/* Made by tests/autotest/att_scenes.py from Flycast traces. Do not edit by hand. */\n'
                                     f'(window.MVC2_WAKEUP=window.MVC2_WAKEUP||{{}}).{name}={js};\n', encoding='utf-8', newline='\n')
    return len(cells), len(js), misses


def main(att, only):
    C.OUT.mkdir(parents=True, exist_ok=True)
    # (Magneto against Ryu has its own scenes, with the assist's among them: cast_scenes.py and ryu_real.py)
    todo = [d.name[len(att) + 1:] for d in sorted(ONE.glob(f'{att}_*')) if d.name[len(att) + 1:] in C.IDS and d.name != 'magneto_ryu']
    with ProcessPoolExecutor(6) as ex:
        got = list(ex.map(pair, [(att, s) for s in todo if not only or s in only]))
    misses = [m for g in got for m in g[2]]
    print(f'{sum(g[0] for g in got)} scenes, {sum(g[1] for g in got) // 1024} KB; frames whose sprite the animation lacks: {len(misses)}', misses[:8])


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2:])

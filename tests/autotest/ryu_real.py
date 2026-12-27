"""Magneto against Ryu, the first-level cells whose punish has no second step to hold it (the shimmy, the raw tags, a missed
Shoryuken): their verdicts and scenes from the real knockdown (docs/wakeup/magneto_cells.js, test_pair_att.py's traces), into
web/src/design/ryu_real.json and docs/wakeup/magneto_ryu_real.js. The scenes of his EM Disruptor column go in the second file
too (ownsets.ts takes its verdicts from magneto_cells.js). Every other cell of his is engine.ts's own.

  python tests/autotest/ryu_real.py       (after att_measured.py magneto)
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import att_scenes as S  # noqa: E402
import cast_scenes as C  # noqa: E402

CELLS = ['bait|mash|0', 'bait|srk|1', 'bait|tag|0', 'bait|tag|1', 'bait|tech|0', 'bait|up_hadouken|0', 'bait|up_shoryuken|0', 'dashpsy|up_shoryuken|0',
         'late|tag|0', 'late|tag|1', 'meaty|tag|1', 'slp|tag|1', 'tjf|tag|1', 'tjx|tag|1']


def main():
    raw = (C.OUT / 'magneto_cells.js').read_text(encoding='utf-8')
    said = json.loads(raw[raw.index('=', raw.index(').magneto')) + 1:raw.rindex(';')])['ryu']
    out = {k: {q: said[k][q] for q in ('side', 'short', 'title', 'ev')} for k in CELLS}
    (C.ROOT / 'web' / 'src' / 'design' / 'ryu_real.json').write_text(json.dumps(
        {'note': 'Made by tests/autotest/ryu_real.py from Flycast traces. Do not edit by hand.', 'cells': out}, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')
    name = {k: '{}_{}{}'.format(*k.split('|')[:2], '_tr' if k.endswith('1') else '') for k in CELLS}
    misses, ids = [], {'r': C.IDS['ryu'], 'm': C.IDS['magneto'], 'p': 0x08, 'c': 0x38}
    name.update({k: '{}_{}{}'.format(*k.split('|')[:2], '_tr' if k.endswith('1') else '') for k in said if k.startswith('proj|')})
    paths = [S.play_of(S.ONE / 'magneto_ryu' / f'trace_{n}.json', S.TWO / 'magneto_ryu' / f'trace_{n}.json') for n in name.values()]
    table, cells = C.packed(paths, 'ryu', ids, misses, until={n: said[k]['ev'].get('at') for k, n in name.items() if said[k] != 1})
    js = json.dumps({'runs': table, 'cells': cells}, separators=(',', ':'))
    (C.OUT / 'magneto_ryu_real.js').write_text('/* Made by tests/autotest/ryu_real.py from Flycast traces. Do not edit by hand. */\n'
                                               f'(window.MVC2_WAKEUP=window.MVC2_WAKEUP||{{}}).magneto_ryu_real={js};\n', encoding='utf-8', newline='\n')
    print(len(cells), 'cells,', len(js) // 1024, 'KB, frames without a sprite:', len(misses), [n for n in name.values() if n not in cells])


if __name__ == '__main__':
    main()

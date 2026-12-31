#!/usr/bin/env python3
"""Writes web/src/data/assists.json: the name of each character's three assist moves (alpha,
beta, gamma), for Mod Builder's Quick Start picker.

    python tools/assist_names.py

They come from docs/move_list.js (tools/move_list.py), which reads what each assist type
starts from the game's code. PATCHED has the patches that give an assist another move: change
it with them.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
from magic_rom_gen import NAMES, slug  # noqa: E402

LIST, OUT = ROOT / 'docs' / 'move_list.js', ROOT / 'web' / 'src' / 'data' / 'assists.json'
TYPES = 'αβγ'

# where the move list's name says too little on its own: (character, type) -> name
CLEARER = {
    ('amingo', 'α'): 'Healing Fruit', ('amingo', 'β'): 'Defense-up Fruit',   # one special, two fruits
    ('jin', 'γ'): 'Standing MP',
}
# feature -> {character: {type: the move it gives}}
PATCHED = {
    'amingo_assist': {'amingo': {'α': 'Crouching HP', 'β': 'Joy of Green'}},
    'jill_assist': {'jill': {'α': 'Sliding kick (crouching HK)'}},
}


def main():
    moves = json.loads(LIST.read_text(encoding='utf-8').split('window.MVC2_MOVE_LIST=', 1)[1].strip().rstrip(';'))
    chars = {c['id'] for c in json.loads(OUT.with_name('select.json').read_text(encoding='utf-8'))['cells']}
    base = {}
    for cid, name in enumerate(NAMES):
        key = slug(cid)
        if key not in chars:
            continue
        got = {}
        for m in moves[str(cid)]:
            hit = re.match(r'Assist ([αβγ/]+): (.+)$', m['name'])
            for t in hit[1].split('/') if hit else ():
                got[t] = CLEARER.get((key, t), hit[2])
        if sorted(got) != sorted(TYPES):
            sys.exit(f'{name}: the move list has assists {sorted(got)}, not all three')
        base[key] = [got[t] for t in TYPES]
    if set(base) != chars:
        sys.exit(f'no assists for {sorted(chars - set(base))}')
    patched = {f: {c: [ts.get(t) for t in TYPES] for c, ts in cs.items()} for f, cs in PATCHED.items()}
    rows = ',\n'.join(f'  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}' for k, v in sorted(base.items()))
    OUT.write_text(f'{{"base": {{\n{rows}\n}},\n"patched": {json.dumps(patched, ensure_ascii=False)}}}\n',
                   encoding='utf-8', newline='\n')
    print(f'wrote {OUT.relative_to(ROOT).as_posix()}: {len(base)} characters')


if __name__ == '__main__':
    main()

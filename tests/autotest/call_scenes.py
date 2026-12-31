"""The explorer's scenes with Captain Commando called, as Flycast played them: test_pair_call.py's traces made
into docs/wakeup/<attacker>_<defender>_call.js (cast_scenes.py's format), loaded when the call is switched on.

  python tests/autotest/call_scenes.py [attacker_defender ...]
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cast_scenes as C  # noqa: E402
from call_measured import pairs, split  # noqa: E402


def main(only):
    C.OUT.mkdir(parents=True, exist_ok=True)
    total, size, misses = 0, 0, []
    for d in pairs(only):
        att, slug = split(d.name)
        ids = {'r': C.IDS[slug], 'm': C.IDS[att], 'p': 0x08, 'c': 0x00 if slug == 'captain_commando' else 0x38}
        table, cells = C.packed(sorted(d.glob('trace_*.json')), slug, ids, misses)
        js = json.dumps({'runs': table, 'cells': cells}, separators=(',', ':'))
        (C.OUT / f'{d.name}_call.js').write_text('/* Made by tests/autotest/call_scenes.py from Flycast traces. Do not edit by hand. */\n'
                                                f'(window.MVC2_WAKEUP=window.MVC2_WAKEUP||{{}}).{d.name}_call={js};\n', encoding='utf-8', newline='\n')
        total, size = total + len(cells), size + len(js)
    print(f'{total} scenes, {size // 1024} KB; frames whose sprite the animation lacks: {len(misses)}', misses[:8])


if __name__ == '__main__':
    main(sys.argv[1:])

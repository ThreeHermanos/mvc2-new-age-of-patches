"""What Flycast showed of Magneto's own setups (test_pair_own.py's traces, build/sim/pairs/magneto_*):
web/src/design/own_measured.json, which web/src/design/ownsets.ts plays the matrix by.

  python tests/autotest/pair_own_measured.py [traces folder]      (after pair_own_setups.ts and the traces)

For each defender, 'setup|defence|tr': 1 where the rules' verdict is what happened, else the verdict
the trace gives: the first contact (a hit on both on one frame is a trade), or none. pair_own_setups.json
has the rules' verdicts, made without this file (pair_own_setups.ts sets MVC2_NO_OWN_MEASURED)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TRACES = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'build' / 'sim' / 'pairs'
OUT = ROOT / 'web' / 'src' / 'design' / 'own_measured.json'
WANT = {'hitR': 'def_hit', 'blk': 'def_block', 'hitM': 'att_hit', 'trade': 'def_hit', 'arm': 'def_dmg', 'thrR': 'def_hit'}
CROUCH = {'cg', 'pb', 'mash', 'srk'}
# a whiff's contact later than this is the next exchange (his own next move, the test's probes)
LATER = 30
ARMOUR = {'sentinel', 'hulk', 'juggernaut'}


def verdict(slug, d, at, stun):
    """at: the first frame of each kind of contact; stun: of the defender's hit stun"""
    hits = {k: t for k, t in at.items() if t <= LATER}
    if not hits:
        return {'side': 'N', 'short': 'whiffs', 'title': 'It passes over him', 'ev': {'k': 'none'}}
    t = min(hits.values())
    if hits.get('def_dmg') == t and slug in ARMOUR and (stun is None or stun > t):
        back = at.get('att_hit')
        return {'side': 'R' if back else 'N', 'short': 'armour', 'title': 'Armour takes it' + (f'; he hits back on frame {back}' if back else ''),
                'ev': {'k': 'arm', 'at': t, 'how': 'cr' if d in CROUCH else 'hi', 'by': 'att',
                       **({'back': {'at': back, 'by': 'jab' if d == 'mash' else 'rev' if d == 'srk' else 'step'}} if back else {})}}
    if hits.get('def_hit') == t and hits.get('att_hit') == t:
        return {'side': 'N', 'short': 'trade', 'title': 'Trade', 'ev': {'k': 'trade', 'at': t, 'then': t}}
    if hits.get('def_hit') == t:
        return {'side': 'M', 'short': 'hit', 'title': f'Hit on frame {t}',
                'ev': {'k': 'hitR', 'at': t, 'how': 'cr' if d in CROUCH else 'hi', 'by': 'att'}}
    if hits.get('att_hit') == t:
        by = {'mash': 'jab', 'pb': 'chp'}.get(d, 'rev')
        return {'side': 'R', 'short': 'reversal' if by == 'rev' else 'hits back',
                'title': f'The {dict(jab="jab", chp="crouching HP", rev="reversal")[by]} hits Magneto', 'ev': {'k': 'hitM', 'at': t, 'by': by}}
    return {'side': 'N', 'short': 'block', 'title': f'Blocked on frame {t}',
            'ev': {'k': 'blk', 'at': t, 'from': t, 'crouch': d in CROUCH, 'by': 'att'}}


def main():
    setups, out, n, off = json.loads((ROOT / 'tests/autotest/pair_own_setups.json').read_text(encoding='utf-8')), {}, 0, 0
    for slug, own in setups.items():
        for o in own:
            for c in o['cells']:
                if c['d'] == 'tag' or c['d'].startswith('up_'):
                    continue              # cast_measured.py's
                key = f"{o['id']}|{c['d']}|{int(c['tr'])}"
                p = TRACES / f'magneto_{slug}' / f"trace_{o['id']}_{c['d']}{'_tr' if c['tr'] else ''}.json"
                if not p.exists():
                    continue
                at, stun = {}, None
                for t, e in json.loads(p.read_text(encoding='utf-8'))['events']:
                    if e == 'def_stun' and stun is None:
                        stun = t
                    if e in ('def_dmg', 'def_hit', 'def_block', 'att_hit', 'att_block') and t > 0:
                        at.setdefault(e, t)
                want, first = WANT.get(c['ev']['k']), min(at.values(), default=99)
                if want is None:
                    ok = first > LATER
                else:
                    ok = want in at and abs(at[want] - c['ev']['at']) <= 1 and at[want] == first and (
                        c['ev']['k'] != 'hitR' or at.get('att_hit') != at[want])
                if want == 'def_dmg':
                    back = (c['ev'].get('back') or {}).get('at')
                    ok = ok and (abs(at.get('att_hit', 99) - back) <= 3 if back else 'att_hit' not in at)
                n += 1
                off += not ok
                # (the same exchange a frame off: on its own frame)
                same = ok and want in at and c['ev']['at'] != at[want]
                out.setdefault(slug, {})[key] = ({k: c[k] for k in ('side', 'short', 'title')} | {'ev': {**c['ev'], 'at': at[want]}} if same
                                                 else 1 if ok else verdict(slug, c['d'], at, stun))
    OUT.write_text(json.dumps(out, separators=(',', ':'), sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    print(f'{n} cells of {len(out)} defenders, {off} not as the rules have them')


if __name__ == '__main__':
    main()

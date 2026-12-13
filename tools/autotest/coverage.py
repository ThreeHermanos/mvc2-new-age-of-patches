"""Which Marvelous Mayhem features, settings and characters the autotests cover.

    python tools/autotest/coverage.py            write tests/autotest/COVERAGE.md, print the totals
    python tools/autotest/coverage.py --check    the same, then exit 1 if anything required is untested

Read-only: it reads patches/features.txt, the generators' settings (tools/<gen>.py)
and the test files (tests/autotest/test_*.py, without running them). It never
builds and never writes patches/.

What counts as covered:
  - a feature: a test builds it (or a feature that needs it, for the shared .core
    features and options) and runs it on a point character it applies to. A
    per-character feature (parry.ryu) counts only for the characters on point in a
    test that builds it: partners on the bench don't show the feature.
  - a setting (FEATURE.<char><suffix>=VALUE): "non-default" when a test sets it,
    "default" when a test builds the feature it tunes for that character and leaves
    the setting out (the "without <setting>" twin of a test).
  - a conflict (!feature): checked by the build checks below (tools/autotest/
    run.py --suite regression runs them): the build must refuse the pair.
  - a dependency (+feature): a test builds the feature, so the build pulled the need in.
--check fails when a Mayhem feature family, a setting kind or a REQUIRED
character has no test, so a new feature can't land untested.
"""
import argparse
import importlib
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mvc2  # noqa: E402
import run   # noqa: E402

OUT = ROOT / 'tests' / 'autotest' / 'COVERAGE.md'
SKIP = {'quick_start'}                   # the test convenience every test builds

# The characters each family must be tested on: the ones it treats differently
# (tools/magic_rom_gen.py, tools/flight.py, tools/shadow_projectiles.py headers).
REQUIRED = {
    'magic_rom': ['ryu', 'cyclops', 'charlie', 'chun_li', 'sentinel', 'akuma'],
    #  Ryu: the plain case; Cyclops keeps his own air down+LK; Charlie's down+LK
    #  takes the Magic ROM hit on his own move; Chun-Li's forward air dash becomes
    #  the 8-way one (dash first); Sentinel: a heavy that flies; Akuma: his own
    #  hit records for air LK / MK.
    'air_dash': ['ryu', 'storm', 'iron_man', 'chun_li', 'zangief', 'juggernaut'],
    #  Storm: her own 8-way dash (only marked picked); Iron Man: his own slow dash
    #  takes the 8-way route; Chun-Li: forward-only own dash replaced; Zangief:
    #  the dash is tried before his lariat (P+P); Juggernaut: a heavy.
    'custom_combo': ['ryu', 'iron_man', 'cable', 'sentinel'],
    #  shadow projectiles (custom_combo.<char> holds shadow_projectiles/<char>):
    #  Ryu's Hadouken, Iron Man's Unibeam, Cable's Viper Beam, Sentinel's drones.
    'flight': ['ryu', 'sentinel', 'juggernaut'],
    'parry': ['ryu', 'sentinel'],
    'super_armor': ['ryu', 'juggernaut'],
    'hyper_armor': ['ryu', 'juggernaut'],
    'extra_jump': ['ryu', 'sentinel'],
    'short_jump': ['ryu', 'juggernaut'],
    'wall_jump': ['ryu', 'juggernaut'],
    'infinite_air': ['ryu', 'sentinel'],
    'universal_cancel': ['ryu', 'sentinel'],
    'speed_up': ['ryu', 'juggernaut'],
    'ground_combos': ['ryu', 'wolverine'],
}


# The family each generator's settings tune, per character: the default of a
# setting is tested when a test builds <family>.<char> and leaves the setting out.
TUNES = {
    'flight_time': ['flight'], 'flight_speed': ['flight'], 'flight_takeoff': ['flight'],
    'extra_jump_count': ['extra_jump'], 'custom_combo_shadows': ['custom_combo'],
    'air_dash_speed': ['air_dash_forward', 'air_dash_back_cancel'],   # forward-only dashes
}


def point_chars(t):
    """The characters on point in a test (first of each team), as feature slugs."""
    return {team.split('+')[0].split(':')[0] for team in (t.p1, t.p2)}


def family(fid):
    return fid.split('.')[0]


def setting_kinds(gens):
    """{generator feature: [(suffix, name, default)]}; quick_start's teams aren't settings."""
    out = {}
    for fid, g in gens.items():
        if fid in SKIP:
            continue
        m = mvc2.generator(g)
        rows = []
        if hasattr(m, 'row_char_settings'):
            rows = m.row_char_settings()
        elif hasattr(m, 'row_char_setting'):
            rows = [m.row_char_setting()]
        out[fid] = [(r['suffix'], r['name'], r['default']) for r in rows] or [('', 'value', 'the character\'s own')]
    return out


def split_setting(token, chars):
    """'flight_takeoff.ryu_frames=8' -> ('flight_takeoff', 'ryu', '_frames', '8')."""
    left, val = token.split('=', 1)
    fid, _, key = left.partition('.')
    for c in sorted(chars, key=len, reverse=True):
        if key.startswith(c):
            return fid, c, key[len(c):], val
    return fid, key, '', val


def collect():
    feats, default, order, needs, conflicts, gens = mvc2.load_features(files=False)
    mayhem = [f for f in order if f not in default and f not in SKIP]
    chars = sorted({f.split('.', 1)[1] for f in mayhem if '.' in f and f.split('.', 1)[1] not in ('core', 'all', 'only', 'freeze')})
    tests = [t for t in run.load_tests() if not t.manual]
    kinds = setting_kinds(gens)

    cov = defaultdict(set)              # mayhem feature id -> test ids
    set_nd = defaultdict(set)           # (gen, char, suffix) -> {(value, test id)}
    set_def = defaultdict(set)          # (gen, char, suffix) -> test ids (left at default)
    for t in tests:
        plain = [x.split('=')[0].rsplit('.', 1)[0] if '=' in x else x for x in t.features]
        built = mvc2.with_needs([p for p in plain if p in feats], needs)
        pts = point_chars(t)
        for f in built:
            if f in default or f in SKIP:
                continue
            c = f.split('.', 1)[1] if '.' in f else None
            if c is None or c not in chars or c in pts:
                cov[f].add(t.id)
        given = set()
        for x in t.features:
            if '=' in x:
                g, c, suf, v = split_setting(x, chars)
                set_nd[(g, c, suf)].add((v, t.id))
                given.add((g, c, suf))
        for g, ks in kinds.items():
            for c in pts:
                if g in TUNES:
                    on = any(f'{fam}.{c}' in built for fam in TUNES[g])
                else:                       # stamina: every character always has a value
                    on = g not in built
                if on:
                    for suf, _, _ in ks:
                        if (g, c, suf) not in given:
                            set_def[(g, c, suf)].add(t.id)
    return dict(feats=feats, default=default, order=order, needs=needs, conflicts=conflicts, gens=gens,
                mayhem=mayhem, chars=chars, tests=tests, kinds=kinds, cov=cov, set_nd=set_nd, set_def=set_def)


def features_data():
    """Only what conflict_pairs needs (no tests loaded)."""
    feats, default, order, needs, conflicts, gens = mvc2.load_features(files=False)
    return dict(default=default, conflicts=conflicts,
                mayhem=[f for f in order if f not in default and f not in SKIP])


def conflict_pairs(d):
    """One (a, b) per pair of families that conflict, with a per-character pair when
    both families have one: what the build checks try."""
    fam = defaultdict(set)
    for f in d['mayhem'] + d['default']:
        for x in d['conflicts'][f]:
            a, b = sorted((family(f), family(x)))
            fam[(a, b)].add(tuple(sorted((f, x))))
    out = []
    for (a, b), pairs in sorted(fam.items()):
        whole = [p for p in pairs if '.' not in p[0] and '.' not in p[1]]
        each = sorted(p for p in pairs if '.ryu' in p[0] and '.ryu' in p[1])
        out.append(((a, b), (whole[:1] or sorted(pairs)[:1]) + each[:1]))
    return out


def report(d):
    fams = defaultdict(list)
    for f in d['mayhem']:
        fams[family(f)].append(f)
    gaps, L = [], []
    tot = dict(families=0, families_tested=0, ids=0, ids_tested=0, kinds=0, kinds_nd=0, kinds_def=0,
               required=0, required_tested=0)
    rows = []
    for fam, ids in fams.items():
        tested = [f for f in ids if d['cov'].get(f)]
        per_char = sorted(f.split('.', 1)[1] for f in tested if '.' in f and f.split('.', 1)[1] in d['chars'])
        tids = sorted(set().union(*(d['cov'][f] for f in tested))) if tested else []
        req = REQUIRED.get(fam, ['ryu'] if any('.' in f and f.split('.', 1)[1] in d['chars'] for f in ids) else [])
        miss = [c for c in req if f'{fam}.{c}' in ids and not d['cov'].get(f'{fam}.{c}')]
        tot['families'] += 1
        tot['families_tested'] += bool(tested)
        tot['ids'] += len(ids)
        tot['ids_tested'] += len(tested)
        tot['required'] += len([c for c in req if f'{fam}.{c}' in ids])
        tot['required_tested'] += len([c for c in req if f'{fam}.{c}' in ids]) - len(miss)
        if not tested:
            gaps.append(f'{fam}: no test builds it')
        for c in miss:
            gaps.append(f'{fam}.{c}: required (behaves differently), no test on point')
        rows.append((fam, len(ids), len(tested), per_char, miss, len(tids)))

    srows = []
    for g, ks in sorted(d['kinds'].items()):
        for suf, name, dflt in ks:
            nd = sorted({(c, v) for (gg, c, s), vs in d['set_nd'].items() if gg == g and s == suf for v, _ in vs})
            df = sorted({c for (gg, c, s) in d['set_def'] if gg == g and s == suf})
            tot['kinds'] += 1
            tot['kinds_nd'] += bool(nd)
            tot['kinds_def'] += bool(df)
            if not nd:
                gaps.append(f'{g}.<char>{suf} ({name}): never set to a non-default value')
            if not df:
                gaps.append(f'{g}.<char>{suf} ({name}): never tested at its default ({dflt})')
            srows.append((g, suf, name, dflt, df, nd))

    cps = conflict_pairs(d)
    deps = sorted({(family(f), family(x)) for f in d['mayhem'] for x in d['needs'][f]
                   if family(x) != family(f)})

    L.append('# Marvelous Mayhem test coverage\n')
    L.append('Generated by `python tools/autotest/coverage.py` from patches/features.txt, the '
             'generators\' settings and tests/autotest/test_*.py. Do not edit by hand; '
             '`--check` fails on any gap listed at the end.\n')
    L.append('A per-character feature counts only for characters on point in a test that builds it. '
             f'Automatic tests: {len(d["tests"])}.\n')
    L.append('## Totals\n')
    L.append('| | covered | of | |')
    L.append('|---|---:|---:|---|')
    L.append(f'| feature families | {tot["families_tested"]} | {tot["families"]} | at least one test |')
    L.append(f'| feature ids (every character) | {tot["ids_tested"]} | {tot["ids"]} | per-character ids on point |')
    L.append(f'| required characters | {tot["required_tested"]} | {tot["required"]} | REQUIRED in coverage.py |')
    L.append(f'| setting kinds at a non-default value | {tot["kinds_nd"]} | {tot["kinds"]} | |')
    L.append(f'| setting kinds at their default | {tot["kinds_def"]} | {tot["kinds"]} | |')
    L.append(f'| conflicting family pairs | {len(cps)} | {len(cps)} | generated: run.py --suite regression asks the build for each pair and expects a refusal |')
    dep_ok = [(a, b) for a, b in deps if any(d['cov'].get(f) for f in fams[a])]
    for a, b in deps:
        if (a, b) not in dep_ok:
            gaps.append(f'{a} (needs {b}): no test builds it')
    L.append(f'| cross-family dependencies | {len(dep_ok)} | {len(deps)} | a test builds the feature, so the need is pulled in |')
    L.append('')
    L.append('## Features\n')
    L.append('| family | ids | ids tested | characters on point | required, untested | tests |')
    L.append('|---|---:|---:|---|---|---:|')
    for fam, n, nt, pc, miss, nti in rows:
        L.append(f'| {fam} | {n} | {nt} | {", ".join(pc) or ("(one feature)" if nt else "-")} | '
                 f'{", ".join(miss) or "-"} | {nti} |')
    L.append('')
    L.append('## Settings\n')
    L.append('| setting | name | default | tested at default (characters) | tested non-default (character=value) |')
    L.append('|---|---|---|---|---|')
    for g, suf, name, dflt, df, nd in srows:
        L.append(f'| {g}.&lt;char&gt;{suf} | {name} | {dflt} | {", ".join(df) or "-"} | '
                 f'{", ".join(f"{c}={v}" for c, v in nd) or "-"} |')
    L.append('')
    L.append('## Conflicts (the build must refuse each pair)\n')
    L.append('| families | pairs tried |')
    L.append('|---|---|')
    for (a, b), ps in cps:
        L.append(f'| {a} ! {b} | {"; ".join(" + ".join(p) for p in ps)} |')
    L.append('')
    L.append('## Dependencies across families\n')
    L.append('| feature family | needs |')
    L.append('|---|---|')
    for a, b in deps:
        L.append(f'| {a} | {b} |')
    L.append('')
    L.append('## Gaps\n')
    L += [f'- {g}' for g in gaps] or ['None.']
    L.append('')
    return '\n'.join(L), tot, gaps


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--check', action='store_true', help='exit 1 if any gap is listed')
    ap.add_argument('--out', default=str(OUT))
    args = ap.parse_args()
    d = collect()
    text, tot, gaps = report(d)
    Path(args.out).write_text(text, encoding='utf-8')
    print(f'families {tot["families_tested"]}/{tot["families"]}, ids {tot["ids_tested"]}/{tot["ids"]}, '
          f'required characters {tot["required_tested"]}/{tot["required"]}, settings non-default '
          f'{tot["kinds_nd"]}/{tot["kinds"]}, at default {tot["kinds_def"]}/{tot["kinds"]}; {len(gaps)} gap(s) '
          f'-> {Path(args.out).relative_to(ROOT) if Path(args.out).is_relative_to(ROOT) else args.out}')
    if args.check and gaps:
        for g in gaps:
            print('  gap:', g)
        sys.exit(1)


if __name__ == '__main__':
    main()

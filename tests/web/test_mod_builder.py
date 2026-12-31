"""Mod Builder's tests, without a browser or a disc:

  python tests/web/test_mod_builder.py

1. mod_builder_check.ts (bundled with web/'s rolldown, run with node): every patch with every value of
   each setting survives saving and loading, what doesn't fit is named, and the saved mods' rules.
2. Every build command it wrote is read by the build itself (tools/mvc2.py): each feature is known,
   each setting is taken, and nothing in it conflicts. No disc is built.
3. Quick Start refuses a bad mode or team.
Exit 1 if anything fails. It needs web/node_modules (npm ci in web/) and your game files.
"""
import contextlib
import io
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import mvc2  # noqa: E402
import quick_start  # noqa: E402

OUT = ROOT / 'build' / 'web_test'


def refusal(fn, *a):
    """The reason fn stops with, or None."""
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            fn(*a)
    except SystemExit as e:
        return str(e)
    return None


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    js, cmds = OUT / 'mod_builder_check.mjs', OUT / 'commands.json'
    npx = 'npx.cmd' if os.name == 'nt' else 'npx'
    subprocess.run([npx, 'rolldown', str(Path(__file__).with_name('mod_builder_check.ts')), '-o', str(js),
                    '--format', 'esm', '--platform', 'node'], cwd=ROOT / 'web', check=True, stdout=subprocess.DEVNULL)
    cmds.unlink(missing_ok=True)
    fails = subprocess.run(['node', str(js), str(cmds)]).returncode != 0

    F = mvc2.load_features(files=False)
    order, gens = F[2], F[5]

    def takes(cmd):
        chosen, settings, _ = mvc2.build_selection(cmd.split(' build ')[1].split(), F)
        for f in order:
            if f in chosen and f in gens:
                mvc2.generator(gens[f]).edits(settings.get(f, {}))

    commands = json.loads(cmds.read_text()) if cmds.exists() else {}
    unique = {c: n for n, c in commands.items()}
    said = [(n, why) for c, n in unique.items() if (why := refusal(takes, c))]
    print(f'build commands: {len(unique)} read by the build, {len(said)} refused')
    for n, why in said[:40]:
        print(f'  FAIL {n}: {why[:300]}')

    team = {'p1': 'ryu+ken+akuma', 'p2': 'guile+charlie+dan'}
    bad = [{}, {'p1': team['p1']}, {**team, 'mode': 'arcade'}, {**team, 'mode': ''}, {**team, 'p1': 'ryu+ken'},
           {**team, 'p2': 'ryu+ken+goku'}, {**team, 'p2': 'ryu+ken+akuma:z'}, {**team, 'stage': '3'}]
    let = [p for p in bad if not refusal(quick_start.edits, p)]
    modes = {m: quick_start.edits({**team, 'mode': m})[0][3][-1] for m in quick_start.MODES}
    plain = quick_start.edits(team)[0][3][-1]
    quick = not let and modes == {'training': 2, 'versus': 1} and plain == 2
    print(f'quick start: {len(bad) - len(let)}/{len(bad)} bad commands refused, modes {modes}' + ('' if quick else '  FAIL'))
    ok = not fails and commands and not said and quick
    print('PASSED' if ok else 'FAILED')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()

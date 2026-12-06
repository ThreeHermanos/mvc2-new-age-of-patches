"""MvC2 hack toolkit.

  python tools/mvc2.py list                 list files on the disc
  python tools/mvc2.py extract [FILE ...]   extract files into game/ (all if none given)
  python tools/mvc2.py build [FEATURE ...]  build/ = original disc + the features' patches + mods/
                                            (no FEATURE: the [base] features; "all": every one,
                                             minus those that conflict with an earlier one;
                                             "none": no patches)
                                            a generated feature takes settings as
                                            FEATURE.KEY=VALUE, e.g. stamina.ryu=40 or
                                            flight_time.frames=900
  python tools/mvc2.py features             list the features (patches/features.txt)
  python tools/mvc2.py check                check that every patch applies alone and none overlap
  python tools/mvc2.py selftest             check EDC/ECC code against the original disc

Inputs for build:
  rom/              your own Redump dump of the game: the .cue and its three .bin tracks
  patches/*.patch   byte patches with original-byte checks (see patches/README.md);
                    a file may grow into the unused end of its last sector
  patches/features.txt  which patches make up each feature, which features each
                    needs (+feature) or can't be built with (!feature), and which
                    tools/<name>.py generates a feature's edits (@name)
  mods/<disc path>  whole-file replacements, e.g. mods/SELTEX.BIN (same size only)
"""
import hashlib, os, shutil, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gdrom import HDTrack, fix_mode1_sector, SECTOR  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
NAME = 'Marvel vs. Capcom 2 (USA)'
ROM = ROOT / 'rom'                        # your own disc dump goes here (not in git)
CUE = ROM / f'{NAME}.cue'                 # name of the cue written to build/
if not CUE.exists():                      # original may have been renamed (e.g. "- orig.cue")
    CUE = next(iter(sorted(ROM.glob(f'{NAME}*.cue'))), CUE)
TRACKS = [ROM / f'{NAME} (Track {i}).bin' for i in (1, 2, 3)]
TRACK_SIZES = (705600, 1589952, 1185760800)   # the Redump dump's tracks, in bytes
BUILD = ROOT / 'build'
GAME = ROOT / 'game'
PATCHES = ROOT / 'patches'
MODS = ROOT / 'mods'

# 1ST_READ.BIN is loaded to this address in Dreamcast RAM.
LOAD_ADDR = {'/1ST_READ.BIN': 0x8C010000}


def cmd_list(_):
    t = HDTrack(TRACKS[2])
    for p, (lba, sz) in sorted(t.files().items()):
        print(f'{lba:>7} {sz:>10}  {p}')


def cmd_extract(names):
    t = HDTrack(TRACKS[2])
    files = t.files()
    want = ['/' + n.lstrip('/').upper() for n in names] or sorted(files)
    for p in want:
        if p not in files:
            sys.exit(f'not on disc: {p}')
        out = GAME / p.lstrip('/')
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(t.read_file(*files[p]))
    print(f'extracted {len(want)} file(s) to {GAME}')


def parse_patch(path):
    """Patch file format (one per line, '#' comments):
         file /1ST_READ.BIN
         <address or offset> <original hex bytes> -> <new hex bytes>
         <offset> -- -> <new hex bytes>      append at the end of the file
       Addresses >= the file's load address are converted to file offsets."""
    entries, cur = [], None
    for n, line in enumerate(path.read_text().splitlines(), 1):
        line = line.split('#', 1)[0].strip()
        if not line:
            continue
        if line.lower().startswith('file '):
            cur = '/' + line[5:].strip().lstrip('/').upper()
            continue
        if cur is None:
            sys.exit(f'{path.name}:{n}: "file" line needed first')
        try:
            addr, rest = line.split(None, 1)
            o_txt, n_txt = rest.split('->')
            append = o_txt.strip() == '--'
            orig = None if append else bytes.fromhex(o_txt)
            new = bytes.fromhex(n_txt)
        except ValueError:
            sys.exit(f'{path.name}:{n}: expected "<addr> <orig hex> -> <new hex>"')
        if not append and len(orig) != len(new):
            sys.exit(f'{path.name}:{n}: original and new are different lengths')
        a = int(addr, 16)
        off = a - LOAD_ADDR.get(cur, 0) if a >= LOAD_ADDR.get(cur, 1 << 40) else a
        entries.append((cur, off, orig, new, f'{path.name}:{n}'))
    return entries


def patch_files():
    """Every patch: patches/*.patch and patches/<folder>/*.patch (not patches/archive/)."""
    return sorted(p for p in PATCHES.rglob('*.patch')
                  if p.relative_to(PATCHES).parts[0] != 'archive')


def patch_stem(p):
    """patches/magic_rom/ryu.patch -> 'magic_rom/ryu'."""
    return p.relative_to(PATCHES).with_suffix('').as_posix()


def load_features():
    """patches/features.txt -> ({feature: [patch stems]}, [default features],
    [all in order], {feature: [features it needs]}, {feature: {features it
    conflicts with}} (both ways), {feature: generator module name})."""
    feats, default, order, needs, group = {}, [], [], {}, None
    conflicts, gens = {}, {}
    path = PATCHES / 'features.txt'
    for n, line in enumerate(path.read_text().splitlines(), 1):
        line = line.split('#', 1)[0].strip()
        if not line:
            continue
        if line.startswith('[') and line.endswith(']'):
            group = line[1:-1].strip()
            continue
        fid, sep, rest = line.partition(':')
        fid = fid.strip()
        if not sep or not fid or not rest.split() or group is None:
            sys.exit(f'features.txt:{n}: expected "<feature>: <patch> ... +<feature> '
                     f'!<feature> @<generator>" inside a [group]')
        if fid in feats:
            sys.exit(f'features.txt:{n}: {fid} listed twice')
        toks = rest.split()
        feats[fid] = [t for t in toks if t[0] not in '+!@']
        needs[fid] = [t[1:] for t in toks if t.startswith('+')]
        conflicts.setdefault(fid, set()).update(t[1:] for t in toks if t.startswith('!'))
        gs = [t[1:] for t in toks if t.startswith('@')]
        if len(gs) > 1:
            sys.exit(f'features.txt:{n}: {fid} has more than one @generator')
        if gs:
            if not (Path(__file__).parent / f'{gs[0]}.py').exists():
                sys.exit(f'features.txt:{n}: @{gs[0]}: tools/{gs[0]}.py does not exist')
            gens[fid] = gs[0]
        order.append(fid)
        if group == 'base':
            default.append(fid)
    owner = {}
    for fid, stems in feats.items():
        for s in stems:
            if s in owner:
                sys.exit(f'features.txt: {s}.patch is in both {owner[s]} and {fid}')
            if not (PATCHES / f'{s}.patch').exists():
                sys.exit(f'features.txt: {fid}: patches/{s}.patch does not exist')
            owner[s] = fid
    for fid, ns in needs.items():
        for x in ns:
            if x not in feats:
                sys.exit(f'features.txt: {fid} needs +{x}, which is not a feature')
    for fid, cs in list(conflicts.items()):
        for x in cs:
            if x not in feats:
                sys.exit(f'features.txt: {fid} conflicts with !{x}, which is not a feature')
            conflicts.setdefault(x, set()).add(fid)
    for fid in feats:
        conflicts.setdefault(fid, set())
        clash = conflicts[fid] & with_needs([fid], needs)
        if clash:
            sys.exit(f'features.txt: {fid} both needs and conflicts with {", ".join(sorted(clash))}')
    loose = [s for s in map(patch_stem, patch_files()) if s not in owner]
    if loose:
        sys.exit('features.txt: not in any feature: ' + ', '.join(f'{s}.patch' for s in loose))
    return feats, default, order, needs, conflicts, gens


def generator(name):
    """tools/<name>.py: edits(settings) -> patch entries, check_params() -> settings
    that touch every byte it can write."""
    import importlib
    return importlib.import_module(name)


def with_needs(chosen, needs):
    """The chosen features plus everything they need, recursively."""
    out, todo = set(), list(chosen)
    while todo:
        f = todo.pop()
        if f not in out:
            out.add(f)
            todo += needs[f]
    return out


def patch_order(stems, feats, needs):
    """Patches in build order: a feature's patches come after the patches of the
    features it needs, so a patch may change bytes a needed patch wrote (its old
    bytes are then that patch's new bytes; `check` verifies it)."""
    owner = {s: f for f, ss in feats.items() for s in ss}
    depth = {}

    def d(f):
        if f not in depth:
            depth[f] = 1 + max((d(x) for x in needs[f]), default=-1)
        return depth[f]
    return sorted(stems, key=lambda s: (d(owner[s]), s))


def cmd_features(_):
    feats, default, order, needs, conflicts, gens = load_features()
    for fid in order:
        mark = '*' if fid in default else ' '
        toks = (feats[fid] + ['+' + x for x in needs[fid]] + ['!' + x for x in sorted(conflicts[fid])]
                + (['@' + gens[fid]] if fid in gens else []))
        print(f'{mark} {fid:<28} {" ".join(toks)}')
    print('\n* = built when no feature is named; +needs, !conflicts with, @generated by tools/<name>.py')


def copy_if_needed(src, dst):
    if dst.exists() and dst.stat().st_size == src.stat().st_size and \
            dst.stat().st_mtime >= src.stat().st_mtime:
        return False
    shutil.copyfile(src, dst)
    return True


def cmd_build(args):
    feats, default, order, needs, conflicts, gens = load_features()
    names = [a for arg in args for a in arg.split(',') if a]
    settings = {}                             # generated feature -> {key: value}
    plain = []
    for t in names:
        if '=' in t:                          # FEATURE.KEY=VALUE
            left, val = t.split('=', 1)
            fid, _, key = left.rpartition('.')
            if fid not in gens or not key:
                sys.exit(f'{t}: only a generated feature takes settings '
                         f'({", ".join(sorted(gens)) or "none"}), as FEATURE.KEY=VALUE')
            if key in settings.setdefault(fid, {}):
                sys.exit(f'{t}: {fid}.{key} given twice')
            settings[fid][key] = val
            plain.append(fid)
        else:
            plain.append(t)
    names = list(dict.fromkeys(plain))
    if names == ['all']:
        names = []
        for f in order:
            if conflicts[f] & set(names):
                print(f'all: leaving out {f} (conflicts with {", ".join(sorted(conflicts[f] & set(names)))})')
            else:
                names.append(f)
    none = names == ['none']                  # the original game (plus mods/)
    if none:
        names = []
    unknown = [n for n in names if n not in feats]
    if unknown:
        sys.exit(f'unknown feature(s): {", ".join(unknown)}\n'
                 f'run "python tools/mvc2.py features" for the list')
    chosen = set() if none else with_needs(names or default, needs)
    clash = sorted({tuple(sorted((f, x))) for f in chosen for x in conflicts[f] & chosen})
    if clash:
        sys.exit('these features can\'t be built together: '
                 + '; '.join(f'{a} and {b}' for a, b in clash))
    stems = {s for f in chosen for s in feats[f]}
    generated = {f: generator(gens[f]).edits(settings.get(f, {}))   # checks the settings first
                 for f in order if f in chosen and f in gens}
    print('features: ' + (' '.join(f for f in order if f in chosen) or '(none)'))

    BUILD.mkdir(exist_ok=True)
    copy_if_needed(CUE, BUILD / f'{NAME}.cue')
    for src in TRACKS:
        copy_if_needed(src, BUILD / src.name)
    orig = HDTrack(TRACKS[2])
    files = orig.files()

    # Start every touched file from the ORIGINAL disc so builds are repeatable.
    new_files = {}
    for mod in sorted(MODS.rglob('*')) if MODS.exists() else []:
        if mod.is_file():
            p = '/' + mod.relative_to(MODS).as_posix().upper()
            if p not in files:
                sys.exit(f'mods/: {p} is not a file on the disc')
            new_files[p] = bytearray(mod.read_bytes())
    for pf in [PATCHES / f'{s}.patch' for s in patch_order(stems, feats, needs)]:
        for p, off, o, n, where in parse_patch(pf):
            if p not in files:
                sys.exit(f'{where}: {p} is not a file on the disc')
            buf = new_files.setdefault(p, bytearray(orig.read_file(*files[p])))
            if o is None:                       # '--': append at the end of the file
                if off != len(buf):
                    sys.exit(f'{where}: append offset {off:#x} is not the end of '
                             f'{p} ({len(buf):#x})')
                buf += n
                print(f'  {where}: {p} +{off:#x}: appended {len(n)} byte(s)')
                continue
            if buf[off:off + len(o)] != o:
                sys.exit(f'{where}: original bytes do not match at offset {off:#x} '
                         f'(found {buf[off:off+len(o)].hex()})')
            buf[off:off + len(n)] = n
            print(f'  {where}: {p} +{off:#x}: {o.hex()} -> {n.hex()}')
        print(f'applied {pf.name}')
    for fid, entries in generated.items():
        for p, off, o, n, where in entries:
            buf = new_files.setdefault(p, bytearray(orig.read_file(*files[p])))
            if buf[off:off + len(o)] != o:
                sys.exit(f'{where}: original bytes do not match at offset {off:#x} '
                         f'(found {buf[off:off+len(o)].hex()})')
            buf[off:off + len(n)] = n
            print(f'  {where}: {p} +{off:#x}: {o.hex()} -> {n.hex()}')
        print(f'applied {fid} (tools/{gens[fid]}.py)')

    # Any file that is NOT modified now must match the original in build/,
    # so restore previously-touched sectors by re-copying the track when needed.
    stamp = BUILD / '.touched'
    prev = set(stamp.read_text().split()) if stamp.exists() else set()
    if prev - set(new_files):
        print('restoring track 3 (a previously modified file is no longer modified)')
        shutil.copyfile(TRACKS[2], BUILD / TRACKS[2].name)

    out = HDTrack(BUILD / TRACKS[2].name, 'r+b')
    built = out.files()                   # sizes currently in build/ (may be grown)
    for p, data in sorted(new_files.items()):
        lba, sz = files[p]
        n = out.write_file(lba, sz, bytes(data))
        print(f'wrote {p}: {n} sector(s) changed')
        if built[p][1] != len(data):
            out.set_size(p, len(data))
            print(f'  {p}: size {built[p][1]} -> {len(data)} (directory record updated)')
    out.close()
    stamp.write_text('\n'.join(sorted(new_files)))
    print(f'\nbuild ready: {BUILD / (NAME + ".cue")}')


def cmd_check(_):
    """Every patch must apply to the original disc plus the patches of the features
    it needs (usually none), and no two other patches may touch the same bytes (or
    append to the same file), so any selection of features builds. A patch may
    change bytes that a feature it needs wrote: it is applied after it, and
    features that conflict (!feature) may share bytes, since they are never built
    together. A generated feature is checked with settings that touch every byte
    it can write. Edits from
    different patches within NEAR bytes of each other are listed for a human look
    (e.g. two fields of one hit record)."""
    NEAR = 32
    feats, _, _, needs, conflicts, gens = load_features()  # every patch is in exactly one feature
    owner = {s: f for f, ss in feats.items() for s in ss}
    owner.update({'@' + g: f for f, g in gens.items()})
    same = {'air_dash': 'magic_rom',      # one generator, one table: a family together
            'flight_time': 'flight'}      # flight_time rewrites a literal inside flight's code
    family = {s: same.get(f.split('.')[0], f.split('.')[0]) for s, f in owner.items()}
    orig = HDTrack(TRACKS[2])
    files = orig.files()
    cache, bases, spans, bad = {}, {}, {}, 0

    def base_for(deps):
        """The touched files of the original disc with the deps' patches applied."""
        key = frozenset(deps)
        if key not in bases:
            b = {}
            for st in patch_order([x for f in deps for x in feats[f]], feats, needs):
                for p, off, o, n, where in parse_patch(PATCHES / f'{st}.patch'):
                    buf = b.setdefault(p, bytearray(orig.read_file(*files[p])))
                    if o is None:
                        buf += n
                    else:
                        buf[off:off + len(n)] = n
            bases[key] = b
        return bases[key]

    sources = [(patch_stem(pf), lambda pf=pf: parse_patch(pf)) for pf in patch_files()]
    sources += [('@' + g, lambda g=g: generator(g).edits(generator(g).check_params()))
                for g in gens.values()]
    for stem, entries in sources:
        deps = with_needs([owner[stem]], needs) - {owner[stem]}
        base = base_for(deps)
        for p, off, o, n, where in entries():
            if p not in files:
                sys.exit(f'{where}: {p} is not a file on the disc')
            buf = base[p] if p in base else cache.setdefault(p, orig.read_file(*files[p]))
            what = 'original' + (' + ' + ', '.join(sorted(deps)) if deps else '')
            if o is None:
                if off != len(buf):
                    print(f'ALONE   {where}: append at {off:#x}, but {p} ({what}) ends at {len(buf):#x}')
                    bad += 1
                spans.setdefault(p, []).append((off, off + len(n), stem, where, True))
            else:
                if buf[off:off + len(o)] != o:
                    print(f'ALONE   {where}: bytes differ at {p} +{off:#x} ({what})')
                    bad += 1
                spans.setdefault(p, []).append((off, off + len(o), stem, where, False))
    stacked = shared = 0
    near = []
    for p, ss in sorted(spans.items()):
        ss.sort()
        apps = sorted({s[2] for s in ss if s[4]})
        if len(apps) > 1:
            print(f'APPEND  {p}: appended by {", ".join(apps)}')
            bad += 1
        for i, a in enumerate(ss):
            for b in ss[i + 1:]:
                if b[0] >= a[1] + NEAR:
                    break
                if a[2] == b[2]:
                    continue
                if b[0] < a[1]:
                    fa, fb = owner[a[2]], owner[b[2]]
                    if fa in with_needs([fb], needs) or fb in with_needs([fa], needs):
                        stacked += 1              # applied in order; old bytes checked above
                        continue
                    if fb in conflicts[fa]:
                        shared += 1               # never built together
                        continue
                    print(f'OVERLAP {p} +{b[0]:#x}: {a[3]} and {b[3]}')
                    bad += 1
                elif family[a[2]] != family[b[2]] and owner[b[2]] not in conflicts[owner[a[2]]]:
                    # same family (two magic_rom characters) or conflicting: by design
                    near.append(f'NEAR    {p} +{a[0]:#x}/+{b[0]:#x}: {a[3]} and {b[3]}')
    print('\n'.join(near))
    n = len(patch_files())
    print(f'{n} patches + {len(gens)} generated feature(s): {bad} problem(s), '
          f'{len(near)} near pair(s) to look at, {stacked} edit(s) stacked on a needed '
          f'patch, {shared} shared by conflicting features')
    sys.exit(1 if bad else 0)


def cmd_selftest(_):
    t = HDTrack(TRACKS[2])
    import random
    for n in [16, 17, 100, 5000] + random.sample(range(1000, 400000), 20):
        raw = t.read_raw(n)
        fixed = bytearray(raw)
        fixed[0x810:SECTOR] = b'\0' * (SECTOR - 0x810)
        fix_mode1_sector(fixed)
        if fixed != raw:
            sys.exit(f'EDC/ECC mismatch on sector {n}')
    print('EDC/ECC regenerated identically on 24 sectors: OK')


def cmd_hash(_):
    for p in [BUILD / tr.name for tr in TRACKS]:
        h = hashlib.sha1()
        with open(p, 'rb') as f:
            for chunk in iter(lambda: f.read(1 << 22), b''):
                h.update(chunk)
        print(h.hexdigest(), p.name)


def need_disc():
    """Stop with a plain explanation if the original disc files aren't in place."""
    files = [CUE] + TRACKS
    missing = [p.name for p in files if not p.exists()]
    wrong = [f'{p.name} is {p.stat().st_size:,} bytes, expected {n:,}'
             for p, n in zip(TRACKS, TRACK_SIZES) if p.exists() and p.stat().st_size != n]
    if missing or wrong:
        sys.exit('\n'.join(
            ['The original disc is needed in ' + str(ROM)]
            + [f'  missing: {m}' for m in missing]
            + [f'  wrong size: {w}' for w in wrong]
            + ['Put your own Redump-format dump of Marvel vs. Capcom 2 (USA) there',
               '(a .cue and three .bin tracks, named as above). See rom/README.md.']))


if __name__ == '__main__':
    cmds = {'list': cmd_list, 'extract': cmd_extract, 'build': cmd_build,
            'selftest': cmd_selftest, 'hash': cmd_hash, 'check': cmd_check,
            'features': cmd_features}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds:
        sys.exit(__doc__)
    if sys.argv[1] not in ('features', 'hash'):
        need_disc()
    cmds[sys.argv[1]](sys.argv[2:])

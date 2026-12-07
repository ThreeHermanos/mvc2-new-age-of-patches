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
                                            --pack: place the features' new code anew
                                            instead of at its tested addresses
                                            (tools/caves.py), e.g. to test the linker
  python tools/mvc2.py features             list the features (patches/features.txt)
  python tools/mvc2.py check                check that every patch applies alone and none overlap
  python tools/mvc2.py selftest             check EDC/ECC code against the original disc

The executable release (mvc2.exe, or mvc2 on macOS and Linux; tools/release.py
builds it) takes the same commands, with its folders next to it.

Inputs for build:
  rom/              your own Redump dump of the game: the .cue and its three .bin tracks
  patches/*.patch   byte patches with original-byte checks (see patches/README.md);
                    a file may grow into the unused end of its last sector
  patches/features.txt  which patches make up each feature, which features each
                    needs (+feature) or can't be built with (!feature), and which
                    tools/<name>.py generates a feature's edits (@name)
  mods/<disc path>  whole-file replacements, e.g. mods/SELTEX.BIN (same size only)
"""
import hashlib, importlib, importlib.util, os, re, shutil, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gdrom import HDTrack, fix_mode1_sector, SECTOR  # noqa: E402
import caves  # noqa: E402

# Frozen (the executable release, tools/release.py): the folders sit next to the
# executable, patches/ included. Otherwise they are the repository's.
FROZEN = getattr(sys, 'frozen', False)
ROOT = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent.parent
PROG = './' + Path(sys.executable).stem if FROZEN else 'python tools/mvc2.py'   # in messages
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


TOKEN = re.compile(r'\{[^}]*\}|[0-9A-Fa-f]{2}|\S+')


def parse_bytes(text, where):
    """Hex bytes, with {name}, {name+N} (4-byte address) and {bra name} / {bt name} /
    ... (2-byte branch) holes -> bytes, or a caves.Tmpl if there are holes."""
    t = caves.Tmpl()
    for tok in TOKEN.findall(text):
        if tok.startswith('{'):
            kind, _, rest = tok[1:-1].strip().partition(' ')
            if kind in caves.BRANCH:
                t.add((kind, caves.parse_sym(rest)))
            else:
                t.add(('abs', caves.parse_sym(tok[1:-1])))
        elif len(tok) == 2:
            t.add(bytes.fromhex(tok))
        else:
            sys.exit(f'{where}: "{tok}" is not a hex byte or a {{name}}')
    plain = t.plain()
    return plain if plain is not None else t


def read_patch(path):
    """A patch file -> (edits, pieces). Format (one per line, '#' comments):
         file /1ST_READ.BIN
         <address or offset> <original hex bytes> -> <new hex bytes>
         <offset> -- -> <new hex bytes>      append at the end of the file
         <piece name>[+N] <original> -> <new>  an edit inside a piece
         piece <name> [@<address>]           a piece (tools/caves.py), then its
         label <name>:<label> +<offset>      labels and its bytes, as
         +<offset>  <hex bytes>              lines of offset + bytes
       New bytes may hold {name} holes (tools/caves.py). Addresses >= the file's
       load address are converted to file offsets. An edit is (file, offset or
       caves.Sym, original bytes or None, new bytes or caves.Tmpl, where)."""
    edits, pieces, cur, pc = [], [], None, None
    for n, line in enumerate(path.read_text().splitlines(), 1):
        where = f'{path.name}:{n}'
        line = line.split('#', 1)[0].strip()
        if not line:
            continue
        if line.lower().startswith('file '):
            cur, pc = '/' + line[5:].strip().lstrip('/').upper(), None
            continue
        if cur is None:
            sys.exit(f'{where}: "file" line needed first')
        if line.startswith('piece '):
            f = line.split()
            at = None
            if len(f) == 3 and f[2].startswith('@'):
                at = int(f[2][1:], 16)
            elif len(f) != 2:
                sys.exit(f'{where}: expected "piece <name> [@<address>]"')
            if cur != caves.FILE:
                sys.exit(f'{where}: pieces go in {caves.FILE}')
            pc = caves.Piece(f[1], caves.Tmpl(), at=at, where=where)
            pc.file = cur
            pieces.append(pc)
            continue
        if line.startswith('label '):
            f = line.split()
            if pc is None or len(f) != 3 or not f[2].startswith('+') or not f[1].startswith(pc.name + ':'):
                sys.exit(f'{where}: expected "label {pc.name if pc else "<piece>"}:<label> +<offset>" '
                         'inside a piece')
            pc.labels[f[1]] = int(f[2][1:], 16)
            continue
        if line.startswith('+'):
            if pc is None:
                sys.exit(f'{where}: piece bytes outside a piece')
            off, _, rest = line[1:].partition(' ')
            if int(off, 16) != len(pc.data):
                sys.exit(f'{where}: offset +{off} but the piece has {len(pc.data):#x} bytes so far')
            b = parse_bytes(rest, where)
            for part in (b.parts if isinstance(b, caves.Tmpl) else [b]):
                pc.data.add(part)
            continue
        pc = None
        try:
            addr, rest = line.split(None, 1)
            o_txt, n_txt = rest.split('->')
            append = o_txt.strip() == '--'
            orig = None if append else bytes.fromhex(o_txt)
        except ValueError:
            sys.exit(f'{where}: expected "<addr> <orig hex> -> <new hex>"')
        new = parse_bytes(n_txt, where)
        if not append and len(orig) != len(new):
            sys.exit(f'{where}: original and new are different lengths')
        try:
            a = int(addr, 16)
            off = a - LOAD_ADDR.get(cur, 0) if a >= LOAD_ADDR.get(cur, 1 << 40) else a
        except ValueError:
            off = caves.parse_sym(addr)       # inside a piece
            if append or cur != caves.FILE:
                sys.exit(f'{where}: {addr}: an edit inside a piece must change bytes of {caves.FILE}')
        edits.append((cur, off, orig, new, where))
    return edits, pieces


def parse_patch(path):
    """The edits of a patch file (see read_patch) that have plain addresses and bytes.
    Exits on a patch with pieces or {name} holes: those need the linker (build)."""
    edits, pieces = read_patch(path)
    if pieces or any(not isinstance(e[1], int) or not isinstance(e[3], bytes) for e in edits):
        sys.exit(f'{path.name}: has pieces or {{name}} holes; read it with read_patch')
    return edits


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
            if FROZEN and importlib.util.find_spec(gs[0]) is None:
                sys.exit(f'features.txt:{n}: @{gs[0]}: not in this executable; '
                         'it needs a newer release (or run tools/mvc2.py with Python)')
            if not FROZEN and not (Path(__file__).parent / f'{gs[0]}.py').exists():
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


class BuildError(Exception):
    pass


def compose(F, chosen, settings, orig, files, mods=None, log=print, read=None, pack=False):
    """The chosen features' patches, generated edits and pieces applied to the
    original disc's files -> ({path: bytearray} of the touched files,
    {piece name: address}, [pieces]). Raises BuildError. pack: ignore the pieces'
    @addresses and pack them all (tools/caves.py)."""
    feats, _, order, needs, _, gens = F
    read = read or (lambda p: orig.read_file(*files[p]))
    owner = {s: f for f, ss in feats.items() for s in ss}
    patches = []
    for st in patch_order({s for f in chosen for s in feats[f]}, feats, needs):
        edits, ps = read_patch(PATCHES / f'{st}.patch')
        for pc in ps:
            pc.feature = owner[st]
        patches.append((f'{st}.patch', edits, ps))
    generated = [(f'{f} (tools/{gens[f]}.py)', generator(gens[f]).edits(settings.get(f, {})))
                 for f in order if f in chosen and f in gens]
    pieces = [pc for _, _, ps in patches for pc in ps]
    if pack:
        for pc in pieces:
            pc.at = None
    new_files = {p: bytearray(b) for p, b in (mods or {}).items()}

    def buf(p):
        if p not in files:
            raise BuildError(f'{p} is not a file on the disc')
        if p not in new_files:
            new_files[p] = bytearray(read(p))
        return new_files[p]

    placed, mats = {}, {}
    if pieces:
        bad = caves.check_disc(read(caves.FILE))
        if bad:
            raise BuildError(f'{caves.FILE}: the free ranges {", ".join(bad)} (tools/caves.py) do not '
                             'hold the original disc\'s bytes: is this the right disc?')
        try:
            placed = caves.link(pieces)
        except caves.LinkError as e:
            raise BuildError(str(e) + '\n' + space_text(pieces))
    syms = caves.symbols(pieces, placed)
    addr_of = caves.resolver(syms)
    try:
        for pc in pieces:
            mats[pc.name] = bytearray(pc.data.resolve(addr_of, placed[pc.name]))
    except caves.LinkError as e:
        raise BuildError(f'{pc.where}: {e}')
    load = LOAD_ADDR[caves.FILE]
    spans = sorted((placed[pc.name], placed[pc.name] + len(pc), pc.name) for pc in pieces)

    def apply(p, off, o, n, where):
        try:
            if isinstance(off, caves.Sym):
                at = addr_of(off)
                hit = [x for x in spans if x[0] <= at and at + len(n) <= x[1]]
                if not hit:
                    raise BuildError(f'{where}: {off.text()} ({len(n)} bytes) is not inside one piece')
                b, k = mats[hit[0][2]], at - hit[0][0]
            else:
                b, k, at = buf(p), off, off + LOAD_ADDR.get(p, 0)
                if p == caves.FILE and o is not None and any(
                        a < at + len(o) and at < e for a, e in caves.free_ranges()):
                    raise BuildError(f'{where}: writes into free space (tools/caves.py) at {at:08X}; '
                                     'put new code in a piece instead')
            if isinstance(n, caves.Tmpl):
                n = n.resolve(addr_of, at)
        except caves.LinkError as e:
            raise BuildError(f'{where}: {e}')
        if o is None:                           # '--': append at the end of the file
            if k != len(b):
                raise BuildError(f'{where}: append offset {k:#x} is not the end of {p} ({len(b):#x})')
            b += n
            log(f'  {where}: {p} +{k:#x}: appended {len(n)} byte(s)')
            return
        if b[k:k + len(o)] != o:
            raise BuildError(f'{where}: original bytes do not match at '
                             + (f'{off.text()}' if isinstance(off, caves.Sym) else f'offset {k:#x}')
                             + f' (found {b[k:k + len(o)].hex()})')
        b[k:k + len(n)] = n
        log(f'  {where}: ' + (f'{off.text()} ({at:08X})' if isinstance(off, caves.Sym) else f'{p} +{k:#x}')
            + f': {o.hex()} -> {n.hex()}')

    for name, edits, ps in patches:
        for e in edits:
            apply(*e)
        for pc in ps:
            log(f'  {pc.where}: piece {pc.name}: {len(pc)} bytes at {placed[pc.name]:08X}')
        log(f'applied {name}')
    for name, entries in generated:
        for e in entries:
            apply(*e)
        log(f'applied {name}')
    if pieces:
        b = buf(caves.FILE)
        for a, e, name in spans:
            b[a - load:e - load] = mats[name]
    return new_files, placed, pieces


def space_text(pieces):
    """How much free space each feature's pieces take."""
    by = {}
    for pc in pieces:
        by[getattr(pc, 'feature', '?')] = by.get(getattr(pc, 'feature', '?'), 0) + len(pc)
    total = sum(b - a for a, b in caves.free_ranges())
    L = [f'free space: {sum(by.values())} of {total} bytes used by these features']
    L += [f'  {n:6d}  {f}' for f, n in sorted(by.items(), key=lambda x: -x[1])]
    return '\n'.join(L)


def layout_text(placed, pieces):
    L = ['# Where this build put the features\' new code (tools/caves.py).', '']
    for pc in sorted(pieces, key=lambda p: placed[p.name]):
        a = placed[pc.name]
        moved = '' if pc.at in (None, a) else f'   (its @{pc.at:08X} was taken)'
        L.append(f'{a:08X}-{a + len(pc):08X}  {len(pc):4d}  {pc.name}{moved}')
    if pieces:
        L += ['', space_text(pieces)]
    return '\n'.join(L) + '\n'


def cmd_build(args):
    feats, default, order, needs, conflicts, gens = load_features()
    pack = '--pack' in args
    names = [a for arg in args if arg != '--pack' for a in arg.split(',') if a]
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
                 f'run "{PROG} features" for the list')
    chosen = set() if none else with_needs(names or default, needs)
    clash = sorted({tuple(sorted((f, x))) for f in chosen for x in conflicts[f] & chosen})
    if clash:
        sys.exit('these features can\'t be built together: '
                 + '; '.join(f'{a} and {b}' for a, b in clash))
    for f in order:                           # check the settings before anything else
        if f in chosen and f in gens:
            generator(gens[f]).edits(settings.get(f, {}))
    print('features: ' + (' '.join(f for f in order if f in chosen) or '(none)'))

    BUILD.mkdir(exist_ok=True)
    copy_if_needed(CUE, BUILD / f'{NAME}.cue')
    for src in TRACKS:
        copy_if_needed(src, BUILD / src.name)
    orig = HDTrack(TRACKS[2])
    files = orig.files()

    # Start every touched file from the ORIGINAL disc so builds are repeatable.
    mods = {}
    for mod in sorted(MODS.rglob('*')) if MODS.exists() else []:
        if mod.is_file():
            p = '/' + mod.relative_to(MODS).as_posix().upper()
            if p not in files:
                sys.exit(f'mods/: {p} is not a file on the disc')
            mods[p] = bytearray(mod.read_bytes())
    try:
        new_files, placed, pieces = compose((feats, default, order, needs, conflicts, gens),
                                            chosen, settings, orig, files, mods, pack=pack)
    except BuildError as e:
        sys.exit(str(e))
    (BUILD / 'layout.txt').write_text(layout_text(placed, pieces))
    if pieces:
        print(f'pieces: {sum(len(p) for p in pieces)} bytes in {len(pieces)} pieces placed in free '
              f'space; map in {BUILD / "layout.txt"}')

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
    (e.g. two fields of one hit record).
    Pieces (tools/caves.py): every feature is built on its own (with what it
    needs), which places its pieces and checks the edits inside them; no plain
    edit may write into free space, and no piece or edit may hold the address of
    free space as a plain number (it would go stale when pieces move). Then every
    feature together ("all") is placed, to show how much free space is left."""
    NEAR = 32
    F = load_features()                    # every patch is in exactly one feature
    feats, _, order, needs, conflicts, gens = F
    owner = {s: f for f, ss in feats.items() for s in ss}
    owner.update({'@' + g: f for f, g in gens.items()})
    same = {'air_dash': 'magic_rom'}      # one generator, one table: a family together
    family = {s: same.get(f.split('.')[0], f.split('.')[0]) for s, f in owner.items()}
    orig = HDTrack(TRACKS[2])
    files = orig.files()
    cache, bases, spans, bad = {}, {}, {}, 0
    read = lambda p: cache.setdefault(p, orig.read_file(*files[p]))
    load = LOAD_ADDR[caves.FILE]
    free = caves.free_ranges()

    def plain_edits(st):
        return [e for e in read_patch(PATCHES / f'{st}.patch')[0] if isinstance(e[1], int)]

    def base_for(deps):
        """The touched files of the original disc with the deps' plain edits applied."""
        key = frozenset(deps)
        if key not in bases:
            b = {}
            for st in patch_order([x for f in deps for x in feats[f]], feats, needs):
                for p, off, o, n, where in plain_edits(st):
                    buf = b.setdefault(p, bytearray(read(p)))
                    n = bytes(len(n)) if isinstance(n, caves.Tmpl) else n
                    if o is None:
                        buf += n
                    else:
                        buf[off:off + len(n)] = n
            bases[key] = b
        return bases[key]

    bad_disc = caves.check_disc(read(caves.FILE))
    if bad_disc:
        print(f'CAVES   tools/caves.py: free ranges {", ".join(bad_disc)} don\'t hold the original bytes')
        bad += 1
    sources = [(patch_stem(pf), lambda pf=pf: read_patch(pf)) for pf in patch_files()]
    sources += [('@' + g, lambda g=g: (generator(g).edits(generator(g).check_params()), []))
                for g in gens.values()]
    for stem, contents in sources:
        deps = with_needs([owner[stem]], needs) - {owner[stem]}
        base = base_for(deps)
        edits, pieces = contents()
        for pc in pieces:
            data = pc.data.plain() or b''.join(x for x in pc.data.parts if isinstance(x, bytes))
            for k, v in caves.stray_addresses(data):
                print(f'STRAY   {pc.where}: piece {pc.name} +{k:#x} holds {v:08X}, an address in free '
                      'space, as a plain number: use {name} so it follows the piece')
                bad += 1
        for p, off, o, n, where in edits:
            if p not in files:
                sys.exit(f'{where}: {p} is not a file on the disc')
            if not isinstance(off, int):
                continue                      # inside a piece: checked by building the feature
            plain = n.plain() if isinstance(n, caves.Tmpl) else n
            if p == caves.FILE and plain is not None:
                for k, v in caves.stray_addresses(plain):
                    print(f'STRAY   {where}: holds {v:08X}, an address in free space, as a plain '
                          'number: use {name}')
                    bad += 1
            if p == caves.FILE and o is not None and any(
                    a < off + load + len(o) and off + load < e for a, e in free):
                print(f'CAVE    {where}: writes into free space (tools/caves.py) at {off + load:08X}')
                bad += 1
            buf = base[p] if p in base else read(p)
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

    # Each feature on its own (pieces placed, edits inside them checked), then all of them.
    params = {f: generator(g).check_params() for f, g in gens.items()}
    linked = 0
    for f in order:
        chosen = with_needs([f], needs)
        if not any(read_patch(PATCHES / f'{s}.patch')[1] for x in chosen for s in feats[x]) \
                and not any(x in gens for x in chosen):
            continue                          # plain patches only: checked above
        try:
            compose(F, chosen, params, orig, files, log=lambda *a: None, read=read)
            linked += 1
        except BuildError as e:
            print(f'BUILD   {f}: ' + str(e).splitlines()[0])
            bad += 1
    every = []
    for f in order:
        if not conflicts[f] & set(every):
            every.append(f)
    try:
        _, placed, pieces = compose(F, with_needs(every, needs), params, orig, files,
                                    log=lambda *a: None, read=read)
        kept = sum(1 for pc in pieces if pc.at == placed[pc.name])
        print(f'free space with every feature ("all"): {sum(len(pc) for pc in pieces)} of '
              f'{sum(e - a for a, e in free)} bytes in {len(pieces)} pieces ({kept} at their tested '
              f'@address); tools/caves.py lists the space')
        compose(F, with_needs(every, needs), params, orig, files, log=lambda *a: None, read=read,
                pack=True)
    except BuildError as e:
        print('NOTE    every feature together ("all") does not fit in the free space; selections '
              'that leave some out still build:\n        ' + str(e).replace('\n', '\n        '))
    n = len(patch_files())
    print(f'{n} patches + {len(gens)} generated feature(s): {bad} problem(s), '
          f'{len(near)} near pair(s) to look at, {stacked} edit(s) stacked on a needed '
          f'patch, {shared} shared by conflicting features; {linked} feature(s) with pieces '
          'built on their own')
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


def usage():
    """The docstring, with the executable's name in place of "python tools/mvc2.py"
    (descriptions kept in their column)."""
    if not FROZEN:
        return __doc__
    py = 'python tools/mvc2.py'
    return re.sub(re.escape(py) + r' (\S.*?)( {2,})',
                  lambda m: f'{PROG} {m[1]}{" " * max(2, len(m[2]) + len(py) - len(PROG))}', __doc__)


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
        sys.exit(usage())
    if sys.argv[1] not in ('features', 'hash'):
        need_disc()
    cmds[sys.argv[1]](sys.argv[2:])

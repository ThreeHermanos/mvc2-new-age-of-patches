"""Rebuild the patch-notes tables in patch_notes.html from patch_notes.xlsx.

  python tools/patch_notes.py [path/to/patch_notes.xlsx]

Sheet 'Patches' (header row 4: Type, Patch, Problem, Fix, Consequences,
Feature ID) replaces the data array between the /*P*/ markers (New Age of
Patches page). Sheet 'Marvelous Mayhem' (header row 4: Type, Patch, Description,
Feature ID) replaces the array between the /*M*/ markers (Marvelous Mayhem page).
Feature IDs must be the ids in patches/features.txt: the page's checkboxes turn
them into a `./mvc2 build FEATURE ...` command (or `python tools/mvc2.py build
FEATURE ...`, picked on the page). The character lists
of the features picked by character (between the /*R*/ markers) come from
tools/magic_rom_gen.py and tools/flight.py; their magic_rom.*, air_dash.* and
flight.* features are picked on the Magic ROM, 8-Way Air Dash and Flight rows,
not rows of their own.
Feature conflicts (/*X*/) and the settings of generated features such as stamina
(/*G*/, from tools/<generator>.py page_data()) come from patches/features.txt.
Features that are versions of one patch (VARIANTS, /*V*/) share a row: the row's
setting picks which feature id goes into the build command. A generated feature
can also be a number setting of another feature's row (ROW_SETTINGS, /*S*/, from
tools/<generator>.py row_setting()), such as Flight's flight time.
"""
import json, re, sys
from pathlib import Path
from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mvc2 import load_features, parse_patch, generator, PATCHES  # noqa: E402
import magic_rom_gen as mg  # noqa: E402
import flight  # noqa: E402
import flight_time  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
xlsx = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'patch_notes.xlsx'
html = ROOT / 'patch_notes.html'

wb = load_workbook(xlsx, data_only=True)


def text(v):
    return v.strip() if isinstance(v, str) else ('' if v is None else str(v))


rows = []
for r in wb['Patches'].iter_rows(min_row=5, values_only=True):
    t, n, p, f, c, fid = [text(v) for v in r[:6]]
    if not n:
        continue
    kind = 'chr' if t.lower().startswith('char') else 'sys'
    rows.append([kind, t or ('Character' if kind == 'chr' else 'Gameplay'), n, p, f, c, fid])

mayhem = []
for r in wb['Marvelous Mayhem'].iter_rows(min_row=5, values_only=True):
    t, n, ch, fid = [text(v) for v in r[:4]]
    if n:
        kind = 'chr' if t.lower().startswith('char') else 'sys'
        mayhem.append([kind, t or ('Character' if kind == 'chr' else 'Gameplay'), n, ch, fid])

# Versions of one feature shown as a setting of its row instead of rows of their own:
# row feature id -> (setting name, [(feature id, option), ...]); the first option is
# the row's own id. The versions are built alone, so they conflict with each other.
VARIANTS = {
    'universal_cancel': ('Buttons', [('universal_cancel', 'LP+HK'),
                                     ('universal_cancel_pp', 'LP+HK or LP+HP')]),
}

# Generated features set by a number on another feature's row instead of a row of
# their own: row feature id -> the generator's row_setting() (feature, key, name,
# default, min, max, presets [[label, value], ...]).
ROW_SETTINGS = {'flight': flight_time.row_setting()}

feats, default, order, needs, conflicts, gens = load_features()
ids = [r[-1] for r in rows] + [r[-1] for r in mayhem]
vids = {v for f, (_, opts) in VARIANTS.items() for v, _ in opts[1:]}
sids = {s['feature'] for s in ROW_SETTINGS.values()}
problems = [f'"{r[2]}" has no feature id' for r in rows if not r[-1]]
problems += [f'"{r[2]}" has no feature id' for r in mayhem if not r[-1]]
problems += [f'unknown feature id {i} (not in patches/features.txt)' for i in ids if i and i not in feats]
problems += [f'feature id {i} is on more than one row' for i in sorted(set(ids)) if i and ids.count(i) > 1]
problems += [f'{i} has no row on either page' for i in order
             if i not in ids and i not in vids and i not in sids and not i.startswith(('magic_rom.', 'air_dash.', 'flight.'))]
problems += [f'variant {v} of {f}: not in patches/features.txt' for f, (_, opts) in VARIANTS.items()
             for v, _ in opts if v not in feats]
problems += [f'{f}: its first option must be its own id' for f, (_, opts) in VARIANTS.items() if opts[0][0] != f]
problems += [f'{f} has no row for its {name} setting' for f, (name, _) in VARIANTS.items() if f not in ids]
problems += [f'{f} has no row for its {s["name"]} setting' for f, s in ROW_SETTINGS.items() if f not in ids]
problems += [f'{s["feature"]} (the {s["name"]} of {f}) is not a generated feature in patches/features.txt'
             for f, s in ROW_SETTINGS.items() if s['feature'] not in gens]
problems += [f'{r[-1]} is a [base] feature but sits on the Marvelous Mayhem sheet'
             for r in mayhem if r[-1] in default]
problems += [f'{r[-1]} is not a [base] feature but sits on the Patches sheet'
             for r in rows if r[-1] in feats and r[-1] not in default]
if problems:
    sys.exit('patch_notes.xlsx:\n  ' + '\n  '.join(problems))

def roster(ids, orig, all_id, rec=None):
    """chars: [key, name]; orig: the characters the plain feature id builds; all: the
    id for every character (None: the plain id is every character); rec: the
    'Recommended' button's characters (None: no button); default: picked when the
    feature is checked (every character)."""
    keys = lambda c: [mg.slug(i) for i in c]
    return {'chars': [[mg.slug(i), mg.NAMES[i]] for i in sorted(ids, key=lambda i: mg.NAMES[i])],
            'orig': keys(orig), 'all': all_id, 'rec': keys(rec) if rec else None,
            'default': keys(ids)}


# Recommended 32 = the first Magic ROM lineup, for Magic ROM and the air dash alike.
rom = {'magic_rom': roster(mg.CANDIDATES, mg.ORIGINAL, 'magic_rom.all', mg.ORIGINAL),
       'air_dash': roster(mg.CANDIDATES, mg.CANDIDATES, None, mg.ORIGINAL),
       'flight': roster(flight.IDS, flight.IDS, None)}
for f, tool in (('magic_rom', 'magic_rom_gen'), ('air_dash', 'magic_rom_gen'), ('flight', 'flight')):
    problems = [f'{f}.{c} is not in patches/features.txt' for c, _ in rom[f]['chars']
                if f'{f}.{c}' not in feats]
    if problems:
        sys.exit(f'run python tools/{tool}.py:\n  ' + '\n  '.join(problems))

# Conflicting features: the page unchecks one when the other is checked. Versions of
# one row are picked by its setting, so they're left out.
conf = {f: sorted(c - vids) for f, c in conflicts.items() if f not in vids and c - vids}
var = {f: {'name': name, 'opts': [list(o) for o in opts]} for f, (name, opts) in VARIANTS.items()}
# Generated features with a settings editor on the page; presets = the values the
# patches of conflicting features write (e.g. damage_taken_cap's 112% cap).
gen = {}
for fid, g in gens.items():
    mod = generator(g)
    if hasattr(mod, 'page_data'):
        gen[fid] = mod.page_data({c: [e for s in feats[c] for e in parse_patch(PATCHES / f'{s}.patch')]
                                  for c in sorted(conflicts[fid])})

src = html.read_text(encoding='utf-8')
for mark, data in (('P', rows), ('M', mayhem), ('R', rom), ('X', conf), ('G', gen), ('V', var), ('S', ROW_SETTINGS)):
    new = f'/*{mark}*/' + json.dumps(data, ensure_ascii=False, indent=None if mark in 'RXGVS' else 0) + f'/*{mark}*/'
    pat = re.escape(f'/*{mark}*/') + r'.*?' + re.escape(f'/*{mark}*/')
    src, k = re.subn(pat, lambda m: new, src, flags=re.S)
    if k != 1:
        sys.exit(f'marker /*{mark}*/ not found in patch_notes.html')
html.write_text(src, encoding='utf-8')
print(f'{len(rows)} patches, {len(mayhem)} Marvelous Mayhem rows written to {html.name}')

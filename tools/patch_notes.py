"""Rebuild the patch notes page (patch_notes.html) from patch_notes.xlsx.

  python tools/patch_notes.py [path/to/patch_notes.xlsx] [--no-build]

The page is the React app in web/ (see web/README.md). This writes its data,
web/src/data/notes.json, then builds the app into patch_notes.html with npm (Node.js);
--no-build only writes the data. The parts of the data, by key (the /*X*/ markers
below are their old names, from when the data sat inside the page):

Sheet 'Patches' (header row 4: Type, Patch, Problem, Fix, Consequences,
Feature ID) is 'patches' (/*P*/, the New Age of
Patches page). Sheet 'Marvelous Mayhem' (header row 4: Type, Patch, Description,
Details, Feature ID) is 'mayhem' (/*M*/, the Marvelous Mayhem
page): Description is the short text on the card, Details the full explanation in
the dialog the expanded card's Details button opens. Sheet 'Utility' has the same
columns and is 'utility' (the Utility page: conveniences, not gameplay changes). Sheet 'Basics' (header row 4:
Topic, Text) is 'basics': the page's Basics dialog, the facts many cards lean on, which a
card's "(see Basics)" opens. 'rosters' is /*R*/,
'conflicts' /*X*/, 'generated' /*G*/, 'variants' /*V*/, 'rowSettings' /*S*/ and
'rowOptions' /*O*/.
Feature IDs must be the ids in patches/features.txt: the page's checkboxes turn
them into a `./mvc2-nap build FEATURE ...` command (or `python tools/mvc2.py build
FEATURE ...`, picked on the page). The character lists
of the features picked by character (between the /*R*/ markers) come from
tools/magic_rom_gen.py, tools/flight.py, tools/speed_up.py, tools/ground_combos.py,
tools/short_jump.py and tools/char_table.py (Infinite air moves, Parry, Universal
Cancel); their <row>.<character> features are picked on those rows, not rows of their own.
A roster can also give each character a style ('styles', [[feature prefix, label]], the
first the row's own): Air Dash's 8-way, slow and forward only (tools/magic_rom_gen.py
row_styles()), picked per character with buttons that set it for all. And a roster
can have per-character settings of generated features ('csets': feature, key suffix,
name, default, options [[label, value]]), Flight's takeoff and speed
(tools/flight_takeoff.py, tools/flight_speed.py), Custom Combo's shadows
(tools/custom_combo_shadows.py) and Armor's type (tools/armor_type.py): a menu each beside every
character, and one for everyone; a value other than the default adds
FEATURE.<character><suffix>=VALUE to the command.
Feature conflicts (/*X*/) and the settings of generated features such as stamina
(/*G*/, from tools/<generator>.py page_data()) come from patches/features.txt.
Features that are versions of one patch (VARIANTS, /*V*/) share a row: the row's
setting picks which feature id goes into the build command. A generated feature
can also be a number setting of another feature's row (ROW_SETTINGS, /*S*/, from
tools/<generator>.py row_setting()); none does now), and a feature
can be an on/off option of another row (ROW_OPTIONS, /*O*/, from tools/<generator>.py
row_options()), such as Speed-Up's pause and ground-only options, shown on the
row when it is expanded. 'teams' gives a feature that takes two teams of three (Quick
Start: FEATURE.p1=A+B+C FEATURE.p2=D+E+F) the characters it accepts, [[id, name]],
from its generator's BY_SLUG: the row picks the six, each with its assist type.
"""
import json, shutil, subprocess, sys
from pathlib import Path
from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mvc2 import load_features, parse_patch, generator, generate, PATCHES  # noqa: E402
import magic_rom_gen as mg  # noqa: E402
import flight  # noqa: E402
import speed_up  # noqa: E402
import ground_combos  # noqa: E402
import short_jump  # noqa: E402
import flight_time  # noqa: E402
import custom_combo  # noqa: E402
import custom_combo_shadows  # noqa: E402
import speed_up_command  # noqa: E402
import flight_command  # noqa: E402
import quick_start  # noqa: E402
import universal_cancel  # noqa: E402
import char_table  # noqa: E402
import flight_speed  # noqa: E402
import flight_takeoff  # noqa: E402
import extra_jump_count  # noqa: E402
import air_dash_speed  # noqa: E402
import rogue_plus_bar  # noqa: E402
import wall_jump  # noqa: E402
import armor_type  # noqa: E402
import tandem  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
_args = [a for a in sys.argv[1:] if not a.startswith('--')]
xlsx = Path(_args[0]) if _args else ROOT / 'patch_notes.xlsx'
html = ROOT / 'patch_notes.html'
WEB = ROOT / 'web'
DATA = WEB / 'src' / 'data' / 'notes.json'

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


def brief_rows(sheet):
    """A sheet of Type, Patch, Description, Details, Feature ID."""
    out = []
    for r in wb[sheet].iter_rows(min_row=5, values_only=True):
        t, n, ch, det, fid = [text(v) for v in r[:5]]
        if n:
            kind = 'chr' if t.lower().startswith('char') else 'sys'
            out.append([kind, t or ('Character' if kind == 'chr' else 'Gameplay'), n, ch, det, fid])
    return out


mayhem = brief_rows('Marvelous Mayhem')
utility = brief_rows('Utility')

# The Basics dialog: [topic, text], in the sheet's order.
basics = []
if 'Basics' in wb.sheetnames:
    for r in wb['Basics'].iter_rows(min_row=5, values_only=True):
        topic, body = [text(v) for v in r[:2]]
        if topic:
            basics.append([topic, body])

# Versions of one feature shown as a setting of its row instead of rows of their own:
# row feature id -> (setting name, [(feature id, option), ...]); the first option is
# the row's own id. A version is built alone, so it conflicts with the others,
# or needs the row's own id (tandem_timed).
VARIANTS = {'tandem': tandem.row_variants()}

# Generated features set by numbers on another feature's row instead of a row of
# their own: setting id -> the generator's row_setting() (feature, key, name,
# default, min, max, unit, fps (optional: show seconds), presets [[label, value], ...])
# plus 'row', the row's feature id. A row can have several.
ROW_SETTINGS = {}

# Features that are on/off options of another feature's row instead of rows of their
# own: row feature id -> [[feature id, label, explanation, on by default], ...] (from
# the generator's row_options()). A ticked option adds its feature id to the build
# command; one on by default is ticked to start, and unticking it adds its id.
ROW_OPTIONS = {'speed_up': speed_up.row_options(),
               'universal_cancel': universal_cancel.row_options()}

# Generated features set per character on a roster row (its 'csets', from the
# generators' row_char_setting(s)): Flight's takeoff, speed and time. A setting's
# 'own' ({character: value}) is where those characters start instead of 'default'.
ROSTER_SETTINGS = [flight_takeoff.row_char_settings(), [flight_speed.row_char_setting()],
                   [flight_time.row_char_setting()],
                   custom_combo_shadows.row_char_settings(), [extra_jump_count.row_char_setting()],
                   [air_dash_speed.row_char_setting()], [speed_up_command.row_char_setting()],
                   [flight_command.row_char_setting()], [armor_type.row_char_setting()]]

# Rows picked by character through tools/char_table.py: row feature id -> its generator.
CHAR_TABLE = {'infinite_air': 'infinite_air', 'parry': 'parry', 'universal_cancel': 'universal_cancel',
              'extra_jump': 'extra_jump', 'wall_jump': 'wall_jump',
              'armor': 'armor', 'rogue_plus_bar': 'rogue_plus_bar'}

generate()                       # the generated patches (not committed) are read below
feats, default, order, needs, conflicts, gens = load_features()
ids = [r[-1] for r in rows + mayhem + utility]
vids = {v for f, (_, opts) in VARIANTS.items() for v, _ in opts[1:]}
sids = {s['feature'] for s in ROW_SETTINGS.values()}
oids = {o[0] for opts in ROW_OPTIONS.values() for o in opts}
problems = [f'"{r[2]}" has no feature id' for r in rows if not r[-1]]
problems += [f'"{r[2]}" has no feature id' for r in mayhem + utility if not r[-1]]
problems += [f'unknown feature id {i} (not in patches/features.txt)' for i in ids if i and i not in feats]
problems += [f'feature id {i} is on more than one row' for i in sorted(set(ids)) if i and ids.count(i) > 1]
problems += [f'{i} has no row on either page' for i in order
             if i not in ids and i not in vids and i not in sids and i not in oids and not i.startswith(('magic_rom.', 'air_dash.', 'flight.', 'speed_up.', 'ground_combos.', 'short_jump.', 'custom_combo.', 'start_commands.', 'partner_play.',
                                    *(f + '.' for f in CHAR_TABLE), *(s for s, _ in mg.row_styles()[1:])))
             and i not in {s['feature'] for r in ROSTER_SETTINGS for s in r}]
problems += [f'variant {v} of {f}: not in patches/features.txt' for f, (_, opts) in VARIANTS.items()
             for v, _ in opts if v not in feats]
problems += [f'{f}: its first option must be its own id' for f, (_, opts) in VARIANTS.items() if opts[0][0] != f]
problems += [f'{f} has no row for its {name} setting' for f, (name, _) in VARIANTS.items() if f not in ids]
problems += [f'{s["row"]} has no row for its {s["name"]} setting' for s in ROW_SETTINGS.values() if s['row'] not in ids]
problems += [f'{o[0]} (an option of {f}) is not in patches/features.txt'
             for f, opts in ROW_OPTIONS.items() for o in opts if o[0] not in feats]
problems += [f'{o[0]} (an option of {f}) also has a row of its own' for f, opts in ROW_OPTIONS.items()
             for o in opts if o[0] in ids]
problems += [f'{f} has no row for its options' for f in ROW_OPTIONS if f not in ids]
problems += [f'{s["feature"]} (the {s["name"]} of {s["row"]}) is not a generated feature in patches/features.txt'
             for s in ROW_SETTINGS.values() if s['feature'] not in gens]
problems += [f'{r[-1]} is a [base] feature but sits on the {sheet} sheet'
             for sheet, l in (('Marvelous Mayhem', mayhem), ('Utility', utility)) for r in l if r[-1] in default]
problems += [f'{r[-1]} is not a [base] feature but sits on the Patches sheet'
             for r in rows if r[-1] in feats and r[-1] not in default]
if problems:
    sys.exit('patch_notes.xlsx:\n  ' + '\n  '.join(problems))

def roster(ids, orig, all_id, rec=None, fixed=None, off=None):
    """chars: [key, name]; orig: the characters the plain feature id builds; all: the
    id for every character (None: the plain id is every character); rec: the
    'Recommended' button's characters (None: no button); default: picked when the
    feature is checked (every character); fixed: [key, name, why] of characters who
    have it already, listed with a checkbox that is always checked and can't be changed;
    off: why every other selectable character can't have it, one reason for all or
    {id: reason} (listed with a checkbox that is never checked)."""
    keys = lambda c: [mg.slug(i) for i in c]
    r = {'chars': [[mg.slug(i), mg.NAMES[i]] for i in sorted(ids, key=lambda i: mg.NAMES[i])],
         'orig': keys(orig), 'all': all_id, 'rec': keys(rec) if rec else None,
         'default': keys(ids)}
    if fixed:
        r['fixed'] = [[mg.slug(i), mg.NAMES[i], why] for i, why in fixed]
    rest = [i for i in char_table.IDS if i not in ids and i not in dict(fixed or ())]
    if rest:
        assert off, f'roster leaves out {[mg.NAMES[i] for i in rest]} without saying why'
        r['off'] = [[mg.slug(i), mg.NAMES[i], off[i] if isinstance(off, dict) else off] for i in rest]
    return r


# Recommended 32 = the first Magic ROM lineup, for Magic ROM and the air dash alike.
MAGNETO = 0x2C
rom = {'magic_rom': roster(mg.CANDIDATES, mg.ORIGINAL, 'magic_rom.all', mg.ORIGINAL,
                           fixed=[(MAGNETO, "Magic ROM is Magneto's own kit")],
                           off='Has an air dash of their own'),
       'air_dash': {**roster(mg.AIR_IDS, [i for i in mg.AIR_IDS if i not in mg.OWN_DASH], 'air_dash.all', mg.ORIGINAL,
                             off="Their own air dash works differently and can't be replaced"),
                    'styles': mg.row_styles(), 'own': mg.own_styles(),
                    'csets': [air_dash_speed.row_char_setting()]},
       'flight': {**roster(flight.IDS, flight.NEW_IDS, None,
                           off="Their own moves use the game's flying flag"),
                  'own': {mg.slug(i): 0 for i in flight.FLYERS},
                  'csets': flight_takeoff.row_char_settings() + [flight_speed.row_char_setting(),
                                                                 flight_time.row_char_setting(),
                                                                 flight_command.row_char_setting()]},
       'speed_up': {**roster(speed_up.IDS, speed_up.IDS, None,
                             fixed=[(0x07, 'Has his own Berserker Charge'), (0x31, 'Has her own Speed Dance')]),
                    'csets': [speed_up_command.row_char_setting()]},
       'custom_combo': {**roster(custom_combo.IDS, custom_combo.IDS, None),
                        'csets': custom_combo_shadows.row_char_settings()},
       'ground_combos': roster(ground_combos.IDS, ground_combos.IDS, None),
       'short_jump': roster(short_jump.IDS, short_jump.IDS, None),
       **{f: roster(char_table.IDS, char_table.IDS, None) for f in CHAR_TABLE}}
rom['extra_jump']['csets'] = [extra_jump_count.row_char_setting()]
rom['armor']['csets'] = [armor_type.row_char_setting()]
_wall = wall_jump.native((ROOT / 'game' / '1ST_READ.BIN').read_bytes())   # they wall jump already
rom['wall_jump'] = roster([i for i in char_table.IDS if i not in _wall], [i for i in char_table.IDS if i not in _wall], None,
                          fixed=[(i, 'Already wall jumps in the original game') for i in _wall])
rom['rogue_plus_bar'] = {**roster(rogue_plus_bar.IDS, rogue_plus_bar.START, 'rogue_plus_bar.all', off=rogue_plus_bar.OFF),
                         'default': [mg.slug(i) for i in rogue_plus_bar.START]}
for f, tool in (('magic_rom', 'magic_rom_gen'), ('air_dash', 'magic_rom_gen'), ('flight', 'flight'),
                ('speed_up', 'speed_up'), ('custom_combo', 'custom_combo'), ('ground_combos', 'ground_combos'), ('short_jump', 'short_jump'),
                *CHAR_TABLE.items()):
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

# Features that take two teams of three, picked on their row: the characters they accept.
teams = {'quick_start': sorted(([k, mg.NAMES[i]] for k, i in quick_start.BY_SLUG.items()), key=lambda c: c[1])}
# ... and where such a feature can start, FEATURE.mode: [[value, label], ...], the default first.
team_modes = {'quick_start': quick_start.row_modes()}

data = {'patches': rows, 'mayhem': mayhem, 'utility': utility, 'basics': basics, 'rosters': rom, 'conflicts': conf, 'generated': gen,
        'variants': var, 'rowSettings': ROW_SETTINGS, 'rowOptions': ROW_OPTIONS, 'teams': teams, 'teamModes': team_modes}
DATA.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print(f'{len(rows)} patches, {len(mayhem)} Marvelous Mayhem and {len(utility)} Utility rows written to {DATA.relative_to(ROOT).as_posix()}')

# The page itself is the React app in web/, built into one file: patch_notes.html.
if '--no-build' in sys.argv:
    sys.exit()
npm = shutil.which('npm')
if not npm:
    sys.exit('npm (Node.js) not found: install Node.js, then run  npm --prefix web ci  and  npm --prefix web run build')
if not (WEB / 'node_modules').is_dir():
    subprocess.run([npm, 'ci'], cwd=WEB, check=True)
subprocess.run([npm, 'run', 'build'], cwd=WEB, check=True)
print(f'{html.name} rebuilt')

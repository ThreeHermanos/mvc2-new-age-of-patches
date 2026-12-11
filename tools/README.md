# Tools

## For players

| Tool | What it does | Needs |
|---|---|---|
| `mvc2.py` | Builds the patched disc (`build`), lists the features (`features`), checks the patches (`check`); the releases' `mvc2.exe` / `mvc2` is this script packaged with its modules | Python 3.8+, the original disc |
| `gdrom.py` | Reads and writes the GD-ROM image (used by `mvc2.py`) | — |
| `stamina.py` | Makes the edits for the `stamina` feature (`stamina.ryu=40` …); run through `mvc2.py build` | — |
| `flight_time.py` | Makes the edit for the `flight_time` feature (`flight_time.ryu=900`, or `flight_time.frames=900` for everyone: how long flight lasts); run through `mvc2.py build` | — |
| `flight_speed.py` | Makes the edits for the `flight_speed` feature (`flight_speed.ryu=800`: a Flight character's flight speed; 600 normal, Sentinel's 800); run through `mvc2.py build` | — |
| `flight_takeoff.py` | Makes the edits for the `flight_takeoff` feature (`flight_takeoff.ryu=hold`, `.ryu_frames=24`: a Flight character's takeoff: cancellable, no cancel or instant, and its length); run through `mvc2.py build` | — |
| `extra_jump_count.py` | Makes the edits for the `extra_jump_count` feature (`extra_jump_count.ryu=3`: an Extra Jump character's jumps in all, 2 a double jump, 3 a triple); run through `mvc2.py build` | — |
| `custom_combo_shadows.py` | Makes the edits for the `custom_combo_shadows` feature (`custom_combo_shadows.shadows=3`, `.delay=6`: how many Custom Combo shadows and how many frames apart); run through `mvc2.py build` | — |
| `caves.py` | The free space in `1ST_READ.BIN` for new code, and the linker the build uses to place the features' code there (see [patches/README.md](../patches/README.md#new-code-pieces)); `python tools/caves.py` shows the space | — |

You only ever run `mvc2.py`, or the release's program made from it. See the main [README](../README.md).

## For patch authors

| Tool | What it does | Needs |
|---|---|---|
| `magic_rom_gen.py` | Writes `patches/air_dash.patch`, `patches/air_dash/*.patch` (air dash, 8-way), `patches/air_dash_slow/*.patch` and `patches/air_dash_forward/*.patch` (its slow and forward-only styles), `patches/air_dash_back_cancel.patch` (option), `patches/magic_rom.patch`, `patches/magic_rom/*.patch` (Magic ROM, which needs the air dash) and their block in `patches/features.txt` | `game/` (extracted files) |
| `flight.py` | The same for flight: `patches/flight.patch`, `patches/flight/*.patch` (characters who already fly can take ours instead) | `game/` |
| `parry.py` | Writes `patches/parry.patch` (Parry, beta: `parry.core`), `patches/parry/<character>.patch` (`parry.<character>`) and the parry block of `features.txt` | `game/` |
| `universal_cancel.py` | Writes `patches/universal_cancel.patch` (`universal_cancel.core`), `patches/universal_cancel_pp.patch` (the LP+HP option), `patches/universal_cancel/<character>.patch` and the universal_cancel block of `features.txt` | `game/` |
| `infinite_air.py` | Writes `patches/infinite_air.patch` (Infinite air moves: `infinite_air.core`), `patches/infinite_air/<character>.patch` and the infinite_air block of `features.txt` | `game/` |
| `extra_jump.py` | Writes `patches/extra_jump.patch` (Extra Jump: `extra_jump.core`), `patches/extra_jump/<character>.patch` and the extra_jump block of `features.txt` | `game/` |
| `char_table.py` | Shared by `infinite_air.py`, `parry.py`, `universal_cancel.py` and `extra_jump.py`: the per-character patches (a byte per character id in the feature's table) and their `features.txt` block | — |
| `short_jump.py` | Writes `patches/short_jump.patch` and `patches/short_jump/*.patch` (Short Jump: tap up for a lower jump, per character) | `game/` |
| `speed_up.py` | Writes `patches/speed_up.patch` and `patches/speed_up/*.patch` (Speed-Up: Wolverine's speed-up for any character) | `game/` |
| `quick_training.py` | Writes `patches/quick_training.patch` (Quicker Training Mode: infinite gauge on by default; player 2's Start at Training's character select joins them as side 2) | `game/` |
| `tac.py` | Writes `patches/tac.patch` (MvC2 TAC: tag during a normal or special, also from the air) | `game/` |
| `custom_combo.py` | Writes `patches/custom_combo.patch` (Custom Combo: half circle back + LP+HP, cancels on impact; whether each character's hits cancel automatically is `custom_combo_shadows.<character>_cancel`) | `game/` |
| `custom_combo_draw.py` | Writes `patches/custom_combo_draw.patch` (Custom Combo's blue shadows: as many and as far apart as `custom_combo.config` says, 2 and 8 frames by default) | `game/` |
| `ground_combos.py` | Writes `patches/ground_combos/*.patch` (Extended ground combos for any character: ground normals count like air normals toward the infinite limit) | `game/` |
| `patch_notes.py` | Writes the page's data (`web/src/data/notes.json`) from `patch_notes.xlsx`, the generators and `patches/features.txt`, then builds the React app in `web/` into `patch_notes.html` (`--no-build`: only the data) | `openpyxl`, Node.js |
| `release.py` | Builds the patcher program for this OS (`mvc2.py`, `gdrom.py`, `caves.py` and the generators named by `@` in `patches/features.txt`, frozen with PyInstaller) and its release zip in `dist/`; [`.github/workflows/release.yml`](../.github/workflows/release.yml) runs it on Windows and Linux (macOS left out for now) when a `v*` tag is pushed | `pyinstaller` |
| `custom_combo_hits.py` | Writes `patches/custom_combo_hits.patch` (Custom Combo's shadows' hits: each hit or block the character lands comes back once per shadow, through the game's own contact routine) | `game/` |
| `shadow_projectiles.py` | Writes `patches/shadow_projectiles.patch` and `patches/shadow_projectiles/<character>.patch` (Custom Combo's shadows' projectiles: each shadow throws its own copy of a projectile the character throws, from where the shadow is). Part of Custom Combo, not a feature of its own: the shared patch is in `custom_combo.core` and each character's in `custom_combo.<character>` (`custom_combo.write_features()`, which both tools call) | `game/` |

The generated patches are not committed: `mvc2.py build`, `mvc2.py check` and
`patch_notes.py` run the generators listed in `GENERATED` in `mvc2.py` first,
so every build, the player's included, applies what the current tools write
(about 3 seconds). The generators read the game's files through `game_files.py`:
from `game/` when `python tools/mvc2.py extract` has written it, otherwise
straight from the disc in `rom/`. Edit the generator, not the patches it writes. New
code goes in pieces, which the build places in free space (`caves.py`), not at
addresses picked by hand.

## For research (reverse engineering)

These read or record the game while it runs in Flycast (Windows only) or
disassemble its code. Recordings go to `ram/`, which git ignores.

| Tool | What it does | Needs |
|---|---|---|
| `sh4.py` | SH-4 disassembler helpers for `1ST_READ.BIN` (`dis`, `func`, `calls`, `lit`) | `capstone`, `game/` |
| `flymem.py` | Reads/writes Dreamcast RAM inside a running Flycast; snapshots and recordings of the character structs | Windows, Flycast running |
| `framerec.py` | Frame-exact recording of the 6 character structs | as `flymem.py` |
| `objrec.py` | Like `framerec.py`, plus the proximity-guard threat lists and their objects | as `flymem.py` |
| `threatrec.py` | Timed recording of the threat lists and character structs | as `flymem.py` |
| `snapram.py` | Timed snapshots of any RAM range | as `flymem.py` |
| `analyze.py` | Finds jump-related fields in a `flymem.py` recording | a recording |
| `aircount.py` | Classifies how each character's code uses the air-attack allotment | `game/` |
| `vmu.py` | Lists, imports and exports saves in a Flycast VMU image | — |
| `sprite_dump.py` | Writes each character's sprites, palettes, animations, boxes and hit records to `docs/sprites/` for the move viewer (`docs/moves.html`); `docs/sprites/` is the game's art, so git ignores it | `game/` |

`docs/memory_map.html` maps the RAM, the character struct and the character
data files; `docs/moves.html` plays any character's moves with their boxes and
frame data. They are pages of the React app in `web/` (see `web/README.md`),
built into `docs/` with `npm run build:tools` in `web/`; the move viewer loads
its data beside it at run time (`move_names.js`, `move_sequences*.js`,
`anim_audit.js` and `sprites/`). Both open from a local web server (the browser
won't load the sprite files from disk): `python -m http.server --directory docs`,
then http://localhost:8000/moves.html, or `npm run dev` in `web/`, then
http://localhost:5173/moves.html. The move viewer needs `sprite_dump.py` run
first.

`flycast.lua` is a Flycast Lua test helper: P2 auto-blocks incoming characters,
and their state is logged. Flycast runs it when it's in Flycast's own config
folder (next to `flycast.exe` in a portable install), so copy it there to use
it. It isn't needed to play.

```
pip install capstone openpyxl     # only for sh4.py and patch_notes.py
pip install pyinstaller           # only for release.py
```

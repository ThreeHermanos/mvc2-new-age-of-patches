# Tools

To call these from your own code, see [docs/toolkit-api.md](../docs/toolkit-api.md).

## For players

| Tool | What it does | Needs |
|---|---|---|
| `mvc2.py` | Builds the patched disc (`build`), lists the features (`features`), checks the patches (`check`), opens the patcher window (`window`); the releases' `mvc2-nap.exe` / `mvc2-nap` is this script packaged with its modules, and opens the window when started with no command | Python 3.8+, the original disc |
| `patcher.py` | The patcher window (tkinter): locate the disc's `.cue`, paste a build command from the site, PATCH!; it reads the command with `mvc2.py`'s own `build_selection` and builds with `cmd_build`, into `build/` | Python with tkinter |
| `gdrom.py` | Reads and writes the GD-ROM image (used by `mvc2.py`) | — |
| `game_files.py` | Where the toolkit's folders are, in the repository and in the release, and the game's files for the generators (from `game/`, or the disc in `rom/` or wherever `use_disc` points) | — |
| `stamina.py`, `flight_time.py`, `flight_speed.py`, `flight_takeoff.py`, `extra_jump_count.py`, `custom_combo_shadows.py`, `air_dash_speed.py`, `speed_up_command.py`, `flight_command.py` | The settings tools: each makes the edits for its feature's `FEATURE.KEY=VALUE` settings (`stamina.ryu=40`, `flight_time.ryu=900`, `custom_combo_shadows.ryu_delay=6` …), run through `mvc2.py build`. The settings and their values are in [docs/command-line.md](../docs/command-line.md#settings) | — |
| `caves.py` | The free space in `1ST_READ.BIN` for new code, and the linker the build uses to place the features' code there (see [patches/README.md](../patches/README.md#new-code-pieces)); `python tools/caves.py` shows the space | — |

You only ever run `mvc2.py`, or the release's program made from it. See the main [README](../README.md).

## For patch authors

| Tool | What it does | Needs |
|---|---|---|
| `magic_rom_gen.py` | Magic ROM and Air Dash: `patches/magic_rom.patch`, `patches/magic_rom/`, `patches/air_dash.patch`, `patches/air_dash/` (8-way), `patches/air_dash_slow/`, `patches/air_dash_forward/`, `patches/air_dash_back_cancel/` and their block in `patches/features.txt` | `game/` (extracted files) |
| `flight.py` | Flight: `patches/flight.patch`, `patches/flight/` | `game/` |
| `parry.py` | Parry: `patches/parry.patch` (`parry.core`), `patches/parry/` | `game/` |
| `universal_cancel.py` | Universal Cancel: `patches/universal_cancel.patch` (`universal_cancel.core`), `patches/universal_cancel_pp.patch` (the LP+HP option), `patches/universal_cancel/` | `game/` |
| `infinite_air.py` | Infinite Air Moves: `patches/infinite_air.patch` (`infinite_air.core`), `patches/infinite_air/` | `game/` |
| `extra_jump.py` | Extra Jump: `patches/extra_jump.patch` (`extra_jump.core`), `patches/extra_jump/` | `game/` |
| `wall_jump.py` | Wall Jump: `patches/wall_jump.patch` (`wall_jump.core`), `patches/wall_jump/` | `game/` |
| `armor.py` | Armor: `patches/armor.patch`, `patches/armor/` (types: `armor_type.py`) | `game/` |
| `char_table.py` | Shared by `infinite_air.py`, `parry.py`, `universal_cancel.py`, `extra_jump.py`, `wall_jump.py` and `armor.py` (and the `features.txt` block of `rogue_plus_bar.py`): the per-character patches (a byte per character id in the feature's table) and their `features.txt` block | — |
| `start_commands.py` | The start command list that Custom Combo, Speed-Up and Flight (and any later feature with a start command) let each character choose from: the shared command records (`patches/start_commands.patch`, feature `start_commands.core`), the per-character menu, and `python tools/start_commands.py`, which lists the commands each character already has a move on | `game/` |
| `short_jump.py` | Short Jump: `patches/short_jump.patch`, `patches/short_jump/` | `game/` |
| `speed_up.py` | Speed-Up: `patches/speed_up.patch`, `patches/speed_up/` and its two options | `game/` |
| `ground_combos.py` | Extended ground combos for any character: `patches/ground_combos/` | `game/` |
| `custom_combo.py` | Custom Combo: `patches/custom_combo.patch`, `patches/custom_combo/` (the command, the cancels, the dizzy cost of repeats) | `game/` |
| `custom_combo_hits.py` | Custom Combo's shadows' hits (`patches/custom_combo_hits.patch`): each hit or block lands again once per shadow, with the shadow's lower damage | `game/` |
| `custom_combo_draw.py` | Custom Combo's blue shadows (`patches/custom_combo_draw.patch`): as many and as far apart as `custom_combo_shadows` sets | `game/` |
| `shadow_projectiles.py` | Custom Combo's shadows' projectiles: `patches/shadow_projectiles.patch` and `patches/shadow_projectiles/`. Part of Custom Combo, not a feature of its own: the shared patch is in `custom_combo.core` and each character's in `custom_combo.<character>` (`custom_combo.write_features()`, which both tools call) | `game/` |
| `tac.py` | MvC2 TAC: `patches/tac.patch` | `game/` |
| `true_reversal.py` | True Reversals: `patches/true_reversal.patch` | `game/` |
| `partner_play.py` | A partner that plays from the point's controller, shared by Variable Cross and Always Escape Win Poses: `patches/partner_play.patch` | `game/` |
| `variable_cross.py` | Variable Cross: `patches/variable_cross.patch` | `game/` |
| `samurai_teleport.py` | Silver Samurai: Teleport: `patches/samurai_teleport.patch` | `game/` |
| `captain_shield_throws.py` | Captain America: the low and upward Shield Slashes: `patches/captain_shield_throws.patch` | `game/` |
| `rogue_steal_moves.py` | Rogue: Borrowed Moves: `patches/rogue_steal_moves.patch` | `game/` |
| `rogue_plus_bar.py` | Rogue: Gauge Up: `patches/rogue_plus_bar.patch` (`rogue_plus_bar.core`), `patches/rogue_plus_bar/` | `game/` |
| `quick_training.py` | Quicker Training Mode: `patches/quick_training.patch` | `game/` |
| `patch_notes.py` | Writes the page's data (`web/src/data/notes.json`) from `patch_notes.xlsx`, the generators and `patches/features.txt`, then builds the React app in `web/` into `patch_notes.html` (`--no-build`: only the data) | `openpyxl`, Node.js |
| `build_site.py` | Builds the whole website (the patch notes, the move viewer, the memory map, the sources) into `site/` for a static host; see [docs/hosting.md](../docs/hosting.md) | Node.js |
| `release.py` | Builds the patcher program for this OS (`mvc2-nap`: `mvc2.py`, `gdrom.py`, `caves.py`, `patcher.py`, and the generators named by `@` in `patches/features.txt`, frozen with PyInstaller) and its release zip in `dist/`; [`.github/workflows/release.yml`](../.github/workflows/release.yml) runs it on Windows and Linux (macOS left out for now) when a `v*` tag is pushed | `pyinstaller` |

The generated patches are not committed: every build runs the generators in
`GENERATED` (`mvc2.py`) first, about 3 seconds (see
[patches/README.md](../patches/README.md#new-code-pieces)). Edit the generator,
not the patches it writes.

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
| `ram_watch.py` | Watches the RAM the memory map calls unused while you play, to prove it free | as `flymem.py` |
| `sprites.py` | Draws any character's move as the game draws it (body, overlays such as Magneto's cape, projectiles and sparks), or a wake-up explorer scene of Magneto against Ryu, as a GIF, video, contact sheet or frames; also a Python library. See `docs/sprite-rendering.md` | `docs/sprites/`, Node and `npm install` in `web/` |
| `hit_marks.py` | Draws the game's hit and guard marks (the sparks where a blow lands or is blocked) from its own 3D models, frame by frame, as pictures or from Python; its docstring explains the model files | `game/` (`EFKYPOL.BIN`, `EFKYTEX.BIN`) |
| `sprite_plan.ts` | What the site draws on each game frame of a move or an explorer scene, as JSON, from the site's own code (`web/src/moves/render.ts`, `web/src/design/scene.ts`); `sprites.py` bundles and runs it | as `sprites.py` |
| `hit_data.py` | Every character's normals with the hit record each one sets: reaction, strength, hit stop, hitstun, blockstun, slide, start-up/active/total and the advantage on hit and block, as the game's code reads them (its docstring explains the rules). `python tools/hit_data.py` lists every s.HP sorted by advantage on hit; `--move c.HP`, a character's slugs for all its normals, `--odd` for the records whose strength the game doesn't handle, `--records` for the raw bytes, `--json`. `tests/autotest/test_hp_stun.py` checks its figures in the game | `game/` (or the disc); `docs/move_sequences.js` for the command normals |
| `sprite_dump.py` | Writes each character's sprites, palettes, animations, boxes and hit records to `docs/sprites/` for the move viewer (`docs/moves.html`); `docs/sprites/` is the game's art, so git ignores it | `game/` |
| `select_screen.py` | Reads the arcade's character select from the disc for Mod Builder's picker: where each portrait stands goes to `web/src/data/select.json`, the art to `docs/sprites/select.js` (not in git) |
| `assist_names.py` | Writes each assist's move name to `web/src/data/assists.json` from `docs/move_list.js`, for Mod Builder's tooltips |
| `move_list.py`, `move_sequences.py`, `move_effects.py`, `anim_audit.py`, `anim_groups.py` | Write the move viewer's data (`docs/move_list.js`, `docs/move_sequences.js`, …) from the game's code. `anim_groups.py` also reads `tools/anim_verdicts.json`: animations read by hand from the code, with where and how the game plays each one, or why nothing does | a checkout of the NAOMI decompilation (their `PATH`), `game/` |
| `memory_map_data.py` | Writes the memory map's bulk data (`web/src/memory/dcmap.ts`) | the decompilation |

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

A character's body sprite is not all the game draws with him: `MVC2_OVERLAYS` in
`docs/move_effects.js` are round-long pieces (Magneto's cape, Ryu's and Ken's hyper
fists) and `MVC2_EFFECTS` what a move makes (projectiles, sparks). To draw moves
outside the site, use `sprites.py`, which gets every frame's layers from the move
viewer's own code; `docs/sprite-rendering.md` explains the data, the transforms and
the API.

`flycast.lua` is a Flycast Lua test helper: P2 auto-blocks incoming characters,
and their state is logged. Flycast runs it when it's in Flycast's own config
folder (next to `flycast.exe` in a portable install), so copy it there to use
it. It isn't needed to play.

```
pip install capstone openpyxl     # only for sh4.py and patch_notes.py
pip install pyinstaller           # only for release.py
```

# Tools

## For players

| Tool | What it does | Needs |
|---|---|---|
| `mvc2.py` | Builds the patched disc (`build`), lists the features (`features`), checks the patches (`check`); the releases' `mvc2.exe` / `mvc2` is this script packaged with its modules | Python 3.8+, the original disc |
| `gdrom.py` | Reads and writes the GD-ROM image (used by `mvc2.py`) | — |
| `stamina.py` | Makes the edits for the `stamina` feature (`stamina.ryu=40` …); run through `mvc2.py build` | — |
| `flight_time.py` | Makes the edit for the `flight_time` feature (`flight_time.frames=900`: how long flight lasts); run through `mvc2.py build` | — |
| `caves.py` | The free space in `1ST_READ.BIN` for new code, and the linker the build uses to place the features' code there (see [patches/README.md](../patches/README.md#new-code-pieces)); `python tools/caves.py` shows the space | — |

You only ever run `mvc2.py`, or the release's program made from it. See the main [README](../README.md).

## For patch authors

| Tool | What it does | Needs |
|---|---|---|
| `magic_rom_gen.py` | Writes `patches/air_dash.patch`, `patches/air_dash/*.patch` (8-way air dash), `patches/magic_rom.patch`, `patches/magic_rom/*.patch` (Magic ROM, which needs the air dash) and their block in `patches/features.txt` | `game/` (extracted files) |
| `flight.py` | The same for flight: `patches/flight.patch`, `patches/flight/*.patch` | `game/` |
| `parry.py` | Writes `patches/parry.patch` (Parry, beta) | `game/` |
| `universal_cancel.py` | Writes `patches/universal_cancel.patch` and `patches/universal_cancel_pp.patch` (the LP+HP version) | `game/` |
| `short_jump.py` | Writes `patches/short_jump.patch` (Short Jump: tap up for a lower jump) | `game/` |
| `patch_notes.py` | Rebuilds the tables in `patch_notes.html` from `patch_notes.xlsx` | `openpyxl` |
| `release.py` | Builds the patcher program for this OS (`mvc2.py`, `gdrom.py`, `caves.py` and the generators named by `@` in `patches/features.txt`, frozen with PyInstaller) and its release zip in `dist/`; [`.github/workflows/release.yml`](../.github/workflows/release.yml) runs it on Windows and Linux (macOS left out for now) when a `v*` tag is pushed | `pyinstaller` |

The generated patches are committed, so players never run the generators. Before
running one, extract the disc files with `python tools/mvc2.py extract` (writes
`game/`, which git ignores). Edit the generator, not the patches it writes. New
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

`flycast.lua` is a Flycast Lua test helper: P2 auto-blocks incoming characters,
and their state is logged. Flycast runs it when it's in Flycast's own config
folder (next to `flycast.exe` in a portable install), so copy it there to use
it. It isn't needed to play.

```
pip install capstone openpyxl     # only for sh4.py and patch_notes.py
pip install pyinstaller           # only for release.py
```

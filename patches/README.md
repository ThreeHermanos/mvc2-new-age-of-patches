# Patches

Each `*.patch` file belongs to one feature in `features.txt`. The build applies the
patches of the features it is given to the original disc files:

```
python tools/mvc2.py build                      # the [base] features (New Age of Patches)
python tools/mvc2.py build magic_rom medium_stun  # exactly these features
python tools/mvc2.py build all                  # every feature
python tools/mvc2.py build none                 # the original game
python tools/mvc2.py features                   # list them
python tools/mvc2.py check                      # every patch applies alone, none overlap
```

The patch notes page (patch_notes.html) builds this command from its checkboxes.
A new patch must be added to a feature in `features.txt`, or the build stops.
A feature can hold several patches: Permanent Unfly (`unfly_refill`) is
`unfly_refill.patch` and `dhalsim_dive_unfly.patch`, an in-place edit of Dhalsim's
six code copies (`S_PL25A` to `F`) that gives his dive kicks from a super jump the
unfly allowance; it only acts when Dhalsim is picked.

Magic ROM and flight are picked by character: `tools/magic_rom_gen.py` and
`tools/flight.py` write a shared core patch plus one patch per character, and
`magic_rom.<character>` / `flight.<character>` build any mix of them:

```
python tools/mvc2.py build flight.ryu flight.guile   # flight for just these two
```

Flight has per-character switches: a byte per character id in the piece
`flight.rules`, written by that character's `flight.<character>` patch. Bit 1 keeps
the character's jump animation playing through Flight's movement animations
(Anakaris's leg loop). Bit 2 makes an air normal that sets a vertical speed or
gravity end the flight, so a dive drops to the ground; with it clear, every normal
keeps flight. Only Anakaris has them. To switch one on for another character, add
its id to `KEEP_JUMP` or `NORMALS_END` in `tools/flight.py`. Bit 2 would end flight
on every air normal of Tron's and likely Storm's, on Hulk's and Cable's j.HP and
Doom's j.HK, and on the dives (↓ + LP of Zangief; ↓ + HK of Morrigan, Wolverine,
Rogue, Hayato, Chun-Li, Shuma-Gorath, War Machine, Iron Man, Thanos, Jin and Bone
Wolverine); see `docs/memory-layout.md`.

Some features are generated instead of written as a `.patch` file (`@name` in
`features.txt`: `tools/name.py` makes the edits) and take settings:

```
python tools/mvc2.py build stamina.ryu=40 stamina.akuma=36   # custom stamina
```

Features marked `!other` in `features.txt` can't be built together (e.g. `stamina`
and `damage_taken_cap`, which set the same bytes); the build refuses the pair and
the patch notes page unchecks one when the other is checked.

```
file /1ST_READ.BIN
# <RAM address or file offset>  <original bytes> -> <new bytes>
8C0123A4  01 E1 -> 02 E1   # mov #1,r1  ->  mov #2,r1
```

- Addresses at or above 0x8C010000 are RAM addresses (1ST_READ.BIN loads there);
  smaller numbers are file offsets.
- The build refuses to apply a patch if the original bytes don't match, so a wrong
  address can't silently corrupt the game.
- SH-4 is little-endian: the instruction `E1 02` (mov #2,r1) is stored as bytes `02 E1`.

Appending (the file grows into the unused end of its last sector; the build
updates the size in the disc directory):

```
file /S_PL02A.BIN
# <offset = current end of file>  --  -> <new bytes>
000039BC  -- -> 22 4f ...
```

## New code: pieces

A Marvelous Mayhem feature that adds code (Flight, Parry, Universal Cancel, the
8-way air dash) writes it as **pieces**: blocks of bytes with no fixed address.
The build places the chosen features' pieces into free space in `1ST_READ.BIN`
(the list is in `tools/caves.py`) and fills in every address that points at one.
So a selection only needs its own new code to fit, not every feature's at once.
Each build writes where everything went to `build/layout.txt`.

```
file /1ST_READ.BIN
8C047918  f8 06 05 8c -> {flight.land}     # a hook: the new bytes hold a piece's address
piece flight.land @8C11FAF0                # a piece; @address = where it was play-tested
label flight.land:timer +0012              # a name for an offset inside it
+0000  18 90 4c 00 5a 88 {flight.data} ...  # its bytes, 16 to a line, from offset +0000
flight.data+05  00 -> 5a                   # an edit inside a piece (here a table entry)
```

- `{name}` is 4 bytes: the address of a piece or label, plus or minus a hex number
  if written `{name+10}`. `{bra name}`, `{bt name}`, `{bf name}`, `{bt/s name}`,
  `{bf/s name}` are 2-byte branches to it (a bra reaches 4 KB, the others 256
  bytes; the build keeps such pieces close).
- A piece goes to its `@address` when that space is free, so the play-tested
  layout stays as it was. Otherwise, and for pieces without one, the build packs
  it into the free space left. `python tools/mvc2.py build --pack ...` packs all
  of them, to test that.
- A piece can only move by a multiple of 4 bytes (its PC-relative loads depend on
  that), so it lands on an address with the same remainder mod 4 as its
  `@address`.
- Plain edits must not write into free space, and nothing may hold an address of
  free space as a plain number (it would go stale when the piece moves):
  `python tools/mvc2.py check` reports both.
- If a selection doesn't fit, the build says how much space it needs and which
  features take the most. More space is more ranges in `tools/caves.py`.

The generators (`tools/flight.py`, `parry.py`, `universal_cancel.py`,
`magic_rom_gen.py` and the others in `mvc2.GENERATED`) write these patches; their
assembler leaves a hole wherever code takes the address of another piece
(`caves.Sym`).

**Generated patches are not committed.** `build`, `check` and
`tools/patch_notes.py` remove every generated patch (one whose header says
"Generated by tools/X.py") and run the generators again, from the game's files
(`game/` if extracted, otherwise the player's disc: the one chosen in the
patcher window, or the one in `rom/`), so a player's build always
applies what the current tools write. Git ignores them (`.gitignore`); only the
hand-written patches and `features.txt` are in the repository.

## How to add a feature with new code

For developers and for AI assistants working on this repository. Follow these
steps whenever a feature needs code or data that isn't in the game, instead of
picking free addresses by hand.

**First, is new code the right call?** New Age of Patches (the `[base]`
features) are fixes, and they should change the game's own bytes where they
are: rewrite a branch, a constant or a table entry. A fix that needs new code
must say so up front, and is a candidate to leave out. Marvelous Mayhem
features may use pieces freely.

**1. Write a generator**, `tools/<feature>.py`, that assembles the code and
writes the patch. Never hand-write piece bytes. Read the game's files with
`game_files.read('1ST_READ.BIN')` and write under `game_files.PATCHES`, so it
works in the release too. Add it to `GENERATED` in `tools/mvc2.py` (after any
generator it imports) and its patches to `.gitignore`; `check` names any you
miss. Start from a small existing one
(`tools/universal_cancel.py`), or from this outline:

```python
import struct, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import Asm          # SH-4: labels, literal pools, branches
import caves                           # piece_lines, edit_line, free space
from caves import Sym                  # an address the build fills in

ROOT = Path(__file__).resolve().parent.parent
LOAD = 0x8C010000                      # 1ST_READ.BIN loads here
HOOK_LIT = 0x8C0XXXXX                  # a literal the game calls through (a routine's address)
ORIG = 0x8C0YYYYY                      # what it holds now: the routine to go on to


def code():
    a = Asm(0x8C000000)                # any 4-aligned base: the piece is placed later
    # ... the feature's code (r4 = character, say) ...
    a.movl(1, 'STATE')                 # mov.l STATE,r1    the data piece's address
    # ...
    a.movl(0, 'ORIG')                  # mov.l ORIG,r0
    a.w(0x402B)                        # jmp @r0           on to the original routine
    a.w(0x0009)                        #  nop
    a.long('STATE', Sym('myfeat.state'))   # another piece: a hole, filled in by the build
    a.long('ORIG', ORIG)               # a game address: a plain number
    return a.build(), a.relocs


def main():
    d = (ROOT / 'game' / '1ST_READ.BIN').read_bytes()
    assert struct.unpack_from('<I', d, HOOK_LIT - LOAD)[0] == ORIG
    code_, relocs = code()
    L = ['# My feature (Marvelous Mayhem). Generated by tools/myfeat.py; edit that, not this file.',
         '', 'file /1ST_READ.BIN',
         caves.edit_line(HOOK_LIT, d[HOOK_LIT - LOAD:HOOK_LIT - LOAD + 4], '{myfeat.code}',
                         'the game calls our code first')]
    L += caves.piece_lines('myfeat.code', code_, relocs, note='what it does')
    L += caves.piece_lines('myfeat.state', bytes(16), note='a byte per character, starts as 0')
    (ROOT / 'patches' / 'myfeat.patch').write_text('\n'.join(L) + '\n')


if __name__ == '__main__':
    main()
```

**2. Follow these rules in the code:**

- **Name every piece** `<feature>.<part>` (`flight.gate`, `parry.table`). Names
  must be unique among features that can be built together. A label inside a
  piece is `<piece>:<label>` (pass `labels=` to `piece_lines`).
- **Any address of new code or data is a `Sym`**, never a number: in the code
  (`a.long('X', Sym('myfeat.state'))`, `Sym('myfeat.state', -0x10)` for an
  offset) and in hooks (`{myfeat.code}` in `edit_line`). `check` reports a
  free-space address written as a number (`STRAY`), because it would go stale
  when the piece moves.
- **Jump between pieces through a literal** (`mov.l` the `Sym`, then `jmp @r0` or
  `jsr @r0`), which reaches anywhere. PC-relative instructions (`mov.l`/`mov.w`
  loads, `mova`, `bra`, `bt`, `bf`) only reach inside their own piece. The
  exception is a short branch between pieces that has to stay (see
  `tools/parry.py`'s `Frags`, which turns it into a `{bt name}` hole): the build
  then keeps the two pieces within reach of each other, which makes them harder
  to place.
- **Hook the game with the smallest edit you can.** Best is a 4-byte literal the
  game already calls through (point it at your piece and go on to the original
  routine from there). Next best is a few instructions rewritten into
  `mov.l @(disp,PC),r0 / jmp @r0` with the literal after them. Plain edits like
  these go outside free space; `check` stops any that write into it (`CAVE`).
- **Data that changes while the game runs** (timers, state) is a piece of its
  own that starts as zeros, or bytes in the character struct that no code on
  the disc uses (Flight's `+0x560`).
- **Per-character choices** (`feature.<character>`): a table piece in the core
  patch, and one small patch per character that edits its entry:
  `myfeat.table+05  00 -> 5a` (see `tools/flight.py`).
- **A setting chosen at build time** (`feature.key=value`) is a generator listed
  as `@name` in `features.txt`. Its `edits()` returns edits whose offset is a
  `Sym` into a piece (see `tools/flight_time.py`).
- **Leave out `@address`** (the `at=` argument of `piece_lines`): the build
  places new pieces. `@address` only keeps play-tested features where they were
  tested.

**3. Add the feature** to `patches/features.txt` under `[mayhem]`, and to
`patch_notes.xlsx` (then `python tools/patch_notes.py`) if players should see it.

**4. Check and test:**

```
python tools/mvc2.py extract                 # optional: game/, which the generators read faster than the disc
python tools/myfeat.py                       # writes patches/myfeat.patch (check and build also run it)
python tools/mvc2.py check                   # 0 problems; builds it alone and with everything
python tools/caves.py                        # how much space it takes, how much is left
python tools/mvc2.py build myfeat            # build/; where its pieces went: build/layout.txt
python tools/mvc2.py build myfeat parry flight --pack   # moved around with others: play-test this too
```

Play-test in an emulator: the build only proves the code is placed and linked,
not that it does the right thing.

**If it doesn't fit:** the build lists what each chosen feature takes. Make the
code smaller, or add free space: a range of `1ST_READ.BIN` that no code or data
on the disc refers to and that never runs (proved with a tripwire play test:
freeze-and-report stubs in every candidate block, then play every mode). Add it
to `FREE` in `tools/caves.py` with the CRC-32 of its original bytes.

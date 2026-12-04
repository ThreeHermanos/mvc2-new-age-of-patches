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

Magic ROM and flight are picked by character: `tools/magic_rom_gen.py` and
`tools/flight.py` write a shared core patch plus one patch per character, and
`magic_rom.<character>` / `flight.<character>` build any mix of them:

```
python tools/mvc2.py build flight.ryu flight.guile   # flight for just these two
```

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

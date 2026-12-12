# Build command reference

Most people don't need this page. The
[patch notes page](https://threehermanos.com/mvc2-new-age-of-patches) builds the
command for you: tick the patches you want, click **Generate command**, copy
the command and run it. This page is for typing or changing the command yourself.

Run every command in a terminal opened in the patcher's folder (see
[Build the patched game](install-program.md#build-the-patched-game)). The commands
here are for the patcher program, `./mvc2`; in the old Windows Command Prompt
(cmd), type `mvc2` without `./`.

**With Python**, write `python tools/mvc2.py` in place of `./mvc2` and run it
in the repository folder: `python tools/mvc2.py build` and so on. On macOS and
Linux, use `python3` in place of `python` if `python` isn't found. Both do
exactly the same.

## The basics

```
./mvc2 features                       # list every feature
./mvc2 build                          # New Age of Patches (the default set)
./mvc2 build none                     # the original game, unpatched
./mvc2 build all                      # every feature that can be combined
./mvc2 build medium_stun cammy_kba    # only the features you name
```

With no feature named, the build makes **New Age of Patches**: every bug fix
and balance patch. In the `features` list these are marked `*`.

Naming any feature means **only** the named features are built. To add
Marvelous Mayhem features on top of New Age of Patches, list the New Age
features too. The patch notes page writes that full list for you.

## Marvelous Mayhem features

```
./mvc2 build magic_rom                # Magic ROM, original lineup
./mvc2 build magic_rom.all            # Magic ROM for every eligible character
./mvc2 build magic_rom.ryu magic_rom.cammy    # Magic ROM for just these
./mvc2 build air_dash                 # 8-way air dash alone, every eligible character
./mvc2 build air_dash.ryu air_dash.hulk      # 8-way air dash alone, for just these
./mvc2 build flight                   # flight for all 48 characters who can't fly
./mvc2 build flight.ryu flight.guile  # flight for just these
./mvc2 build infinite_air             # unlimited air normals in normal jumps
./mvc2 build blackheart_dash_cancel   # Blackheart can act after his dash
```

Magic ROM includes the 8-way air dash: `magic_rom.ryu` also builds
`air_dash.ryu`. Use `air_dash` for characters who should get the dash without
the Magic ROM air attacks.

Character names are written in lowercase with underscores, such as
`captain_america`, `bb_hood` and `m_bison`. `./mvc2 features`
lists them all.

## Settings

Some features take settings, written `FEATURE.KEY=VALUE` (no spaces). The patch
notes page writes them from its menus; these are the same settings by hand. A
setting needs the feature it belongs to in the same command (`flight_time` needs
`flight` or `flight.<character>`, and so on). Characters you don't name keep the
default.

| Setting | Values | Default |
|---|---|---|
| `stamina.<character>=N` | Damage that character takes, in 1/32 steps (32 is 100%, 40 is 125%): 1 to 255 | the game's own (24 to 44) |
| `air_dash_speed.<character>=N`, `air_dash_speed.all=N` | A forward-only air dash's speed (`air_dash_forward.<character>` or `air_dash_back_cancel.<character>`): 300 to 3000, or 0 | 0, the style's own |
| `flight_time.<character>=N`, `flight_time.frames=N` (everyone) | How long flight lasts, in frames: 1 to 32767 | 600, or a flyer's own |
| `flight_speed.<character>=N` | Flight speed: 100 to 2000 | 600 (Sentinel 800) |
| `flight_takeoff.<character>=cancel\|hold\|instant` | The takeoff: cancellable, no cancel, or none | `cancel` |
| `flight_takeoff.<character>_frames=N` | The takeoff's length: 4 to 48 frames | 16 |
| `extra_jump_count.<character>=N` | Jumps in all: 2 is a double jump, 3 a triple; 2 to 5 | 2 |
| `custom_combo_shadows.<character>=N`, `custom_combo_shadows.shadows=N` (everyone) | How many shadows: 0 to 3 | 2 |
| `custom_combo_shadows.<character>_delay=N`, `.delay=N` | Frames between shadows: 1 to 32 | 8 |
| `custom_combo_shadows.<character>_cancel=0`, `.cancel=0` | 0: no automatic cancelling | 1 |
| `custom_combo_shadows.<character>_dash=1`, `.dash=1` | 1: a cancel can dash | 0 |

```
./mvc2 build stamina.ryu=40 stamina.akuma=36
./mvc2 build flight flight_time.frames=900 flight_speed.ryu=800
./mvc2 build custom_combo custom_combo_shadows.shadows=3 custom_combo_shadows.ryu_delay=4
```

What the numbers mean in play (frames and seconds, each character's own values)
is on the [patch notes page](https://threehermanos.com/mvc2-new-age-of-patches),
in each feature's card.

## Features that can't be combined

A few features change the same thing, so they can't be built together; for
example `stamina` and `damage_taken_cap`. The build stops and names the pair,
and the patch notes page unticks one for you. `build all` leaves out the later
feature of each such pair.

## Other commands

```
./mvc2 check      # check that every patch applies on its own and none overlap
./mvc2 hash       # SHA-1 checksums of the built tracks in build/
./mvc2 list       # list the files on the disc
```

## Errors

| Message | What to do |
|---|---|
| `unknown feature(s): ...` | Check the spelling against `./mvc2 features`. |
| `these features can't be built together` | Leave one of the named pair out. |
| `only a generated feature takes settings` | Only the settings in [Settings](#settings) take `=` values; remove the `=...` from the other feature. |
| `not enough free space for piece ...` | The Marvelous Mayhem features you picked add more new code than fits in the game's free space. The message lists how much each one takes; leave one out. |

For errors about the disc itself, see
[Troubleshooting](install-program.md#troubleshooting) in the patcher program guide
(or [the Python guide](install-python.md#troubleshooting)).

# Build command reference

Most people don't need this page. The
[patch notes page](https://threehermanos.com/mvc2-new-age-of-patches) builds the
command for you: tick the patches you want, click **Generate command**, copy
the command and paste it into the patcher's window. This page is for typing or
changing the command yourself.

A `build` command can be pasted into the window, which reads it exactly as the
command line does. Every command also runs in a terminal opened in the
patcher's folder (see
[Build from a terminal](install-program.md#build-from-a-terminal-advanced)). The
commands here are for the patcher program, `./mvc2-nap`; in the old Windows
Command Prompt (cmd), type `mvc2-nap` without `./`. Run with no command, the
program opens its window (`./mvc2-nap window` does too).

**With Python**, write `python tools/mvc2.py` in place of `./mvc2-nap` and run it
in the repository folder: `python tools/mvc2.py build` and so on. On macOS and
Linux, use `python3` in place of `python` if `python` isn't found. Both do
exactly the same.

## The basics

```
./mvc2-nap features                       # list every feature
./mvc2-nap build                          # New Age of Patches (the default set)
./mvc2-nap build none                     # the original game, unpatched
./mvc2-nap build all                      # every feature that can be combined
./mvc2-nap build medium_stun cammy_kba    # only the features you name
```

With no feature named, the build makes **New Age of Patches**: every bug fix
and balance patch. In the `features` list these are marked `*`.

Naming any feature means **only** the named features are built. To add
Marvelous Mayhem features on top of New Age of Patches, list the New Age
features too. The patch notes page writes that full list for you.

## Marvelous Mayhem features

```
./mvc2-nap build magic_rom                # Magic ROM, original lineup
./mvc2-nap build magic_rom.all            # Magic ROM for every eligible character
./mvc2-nap build magic_rom.ryu magic_rom.cammy    # Magic ROM for just these
./mvc2-nap build air_dash                 # 8-way air dash alone, every eligible character
./mvc2-nap build air_dash.ryu air_dash.hulk      # 8-way air dash alone, for just these
./mvc2-nap build flight                   # flight for all 48 characters who can't fly
./mvc2-nap build flight.ryu flight.guile  # flight for just these
./mvc2-nap build infinite_air             # unlimited air normals in normal jumps
./mvc2-nap build blackheart_dash_cancel   # Blackheart can act after his dash
```

Magic ROM includes the 8-way air dash: `magic_rom.ryu` also builds
`air_dash.ryu`. Use `air_dash` for characters who should get the dash without
the Magic ROM air attacks.

Character names are written in lowercase with underscores, such as
`captain_america`, `bb_hood` and `m_bison`. `./mvc2-nap features`
lists them all.

## Utility features

These are conveniences for testing and practice, not gameplay changes.

```
./mvc2-nap build quick_start quick_start.p1=magneto+storm:b+sentinel:g quick_start.p2=cable+cyclops+captain_commando
./mvc2-nap build quick_start quick_start.mode=versus quick_start.p1=ryu+ken+akuma quick_start.p2=guile+charlie+dan
```

Quick Start boots straight into a fight with both teams chosen: three
characters a side, point first, `:b` or `:g` after one for its beta or gamma
assist. It needs all six. `quick_start.mode` is `training` (the default) or
`versus`, which starts on a random stage with the options' settings.

## Settings

Some features take settings, written `FEATURE.KEY=VALUE` (no spaces). The patch
notes page writes them from its menus; these are the same settings by hand. A
setting needs the feature it belongs to in the same command (`flight_time` needs
`flight` or `flight.<character>`, `armor_type.<character>` needs `armor.<character>`, and so on). Characters you don't name keep the
default.

| Setting | Values | Default |
|---|---|---|
| `quick_start.p1=A+B+C`, `quick_start.p2=D+E+F` | Quick Start's two teams, point first; `:b` or `:g` after a character for its assist type | none: both are needed |
| `quick_start.mode=training\|versus` | Where Quick Start starts the game | `training` |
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
| `custom_combo_shadows.<character>_command=N`, `.command=N` | Custom Combo's start command: 1 to 8 from the start command list below | 0, its default |
| `speed_up_command.<character>=N`, `speed_up_command.all=N` | Speed-Up's start command: 1 to 8 from the start command list below | 0, its default |
| `flight_command.<character>=N`, `flight_command.all=N` | Flight's command, which starts and ends flight: 1 to 8 from the start command list below | 0, quarter circle back + LK+HK |
| `armor_type.<character>=super\|hyper\|heavy` | The armour `armor.<character>` gives: Super Armor (Juggernaut's, Hulk's and Sentinel's), Hyper Armor (Colossus's Super Armor) or Heavy Armor (Mecha Zangief's, no blocking) | `super` |

The start command list, shared by every feature with a start command setting
(arrows for a character facing right, PP both punches and KK both kicks, as the
patch notes page writes them):

| N | Command | Arrows |
|---|---|---|
| 1 | Half circle back + LP+HP (Custom Combo's default) | →↘↓↙← + PP |
| 2 | Back, down, down-back + LP+HP (Custom Combo's default for Zangief, Doom and M. Bison) | ←↓↙ + PP |
| 3 | Half circle back + LK+HK | →↘↓↙← + KK |
| 4 | Back, down, down-back + LK+HK (Speed-Up's default for flyers, characters with a move on 5, and characters whose Flight is on 5 or 3) | ←↓↙ + KK |
| 5 | Quarter circle back + LK+HK (Speed-Up's and Flight's default) | ↓↙← + KK |
| 6 | Quarter circle back + LP+HP | ↓↙← + PP |
| 7 | Half circle forward + LP+HP | ←↙↓↘→ + PP |
| 8 | Half circle forward + LK+HK | ←↙↓↘→ + KK |

```
./mvc2-nap build stamina.ryu=40 stamina.akuma=36
./mvc2-nap build flight flight_time.frames=900 flight_speed.ryu=800
./mvc2-nap build custom_combo custom_combo_shadows.shadows=3 custom_combo_shadows.ryu_delay=4
./mvc2-nap build speed_up.ryu speed_up_command.ryu=3 custom_combo custom_combo_shadows.m_bison_command=3
./mvc2-nap build flight.ryu flight_command.ryu=3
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
./mvc2-nap check      # check that every patch applies on its own and none overlap
./mvc2-nap hash       # SHA-1 checksums of the built tracks in build/
./mvc2-nap list       # list the files on the disc
```

## Errors

| Message | What to do |
|---|---|
| `unknown feature(s): ...` | Check the spelling against `./mvc2-nap features`. |
| `these features can't be built together` | Leave one of the named pair out. |
| `only a generated feature takes settings` | Only the settings in [Settings](#settings) take `=` values; remove the `=...` from the other feature. |
| `not enough free space for piece ...` | The Marvelous Mayhem features you picked add more new code than fits in the game's free space. The message lists how much each one takes; leave one out. |

For errors about the disc itself, see
[Troubleshooting](install-program.md#troubleshooting) in the patcher program guide
(or [the Python guide](install-python.md#troubleshooting)).

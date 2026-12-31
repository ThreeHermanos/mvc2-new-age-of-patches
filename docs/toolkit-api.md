# Toolkit API

What this repository gives you for working on **Marvel vs. Capcom 2 (USA, Dreamcast)**, and how
to call it. It is written for developers and for AI assistants, whether you are changing this
project or building something of your own.

Every Python example runs from the repository's top folder. The tools aren't a package, so each
example puts `tools/` on the path first. Full details stay in each tool's own docstring and in
the guides linked here.

- [Pick a tool](#pick-a-tool)
- [Set up](#set-up)
- [Game facts to know first](#game-facts-to-know-first)
- [Ready-made data, no disc needed](#ready-made-data-no-disc-needed)
- [The game's files](#the-games-files)
- [Hit records and frame data](#hit-records-and-frame-data)
- [Reading and writing SH-4 code](#reading-and-writing-sh-4-code)
- [Patches and builds](#patches-and-builds)
- [Drawing moves](#drawing-moves)
- [Playing sounds](#playing-sounds)
- [Simulated scenes](#simulated-scenes)
- [Testing in the real game](#testing-in-the-real-game)
- [Filming clips](#filming-clips)
- [Reading a running game](#reading-a-running-game)
- [Rules for AI assistants](#rules-for-ai-assistants)

## Pick a tool

| I want to | Use | Needs |
|---|---|---|
| Look up a move, its input or its animations | `docs/move_list.js` | nothing |
| Look up what a RAM address or struct field is | [`docs/memory-layout.md`](memory-layout.md), `web/src/memory/data.ts` | nothing |
| Read walk speeds, jumps, weights and other character tables | `web/src/design/game_tables.json` | nothing |
| Read a file from the disc | `game_files.read()` | disc |
| Get hitstun, blockstun, startup or advantage | `hit_data` | disc |
| Disassemble the game, or find who calls a routine | `sh4` | disc |
| Assemble new SH-4 code | `sh4asm` | nothing |
| Change bytes in the game | a `.patch` file and `mvc2.py` | disc |
| Add new code to the game | a generator that writes pieces | disc |
| Draw a move as pictures, a GIF or a video | `sprites` | disc, Node.js |
| Play or export a sound | `sounds` | disc |
| Make an animated scene with sound | `simulate` | disc, Node.js |
| Prove what the game does, frame by frame | `tools/autotest/run.py` | disc, Flycast |
| Record a clip of real gameplay | `tools/autotest/film.py` | disc, Flycast |
| Read or change RAM while you play | `flymem` | disc, Flycast |

**Simulated or real?** `simulate` plays scenes by rules read from the game's code, and it can be
wrong. The Flycast tests run the game itself. Use a test when you need to be sure.

[`tools/README.md`](../tools/README.md) lists every tool, including the generators.

## Set up

1. Get Python. Building the game needs 3.8 or newer and no packages. The Flycast tests need 3.10.
2. Put your own disc dump in `rom/`, named as in the
   [Python guide](install-python.md#setup). The repository has no game data.
3. Install only what your task needs:

| For | Install |
|---|---|
| `sh4` | `pip install capstone` |
| `sprites` | `pip install pillow`, [Node.js](https://nodejs.org/) 20.19 or newer, and `npm ci` in `web/` |
| `hit_marks`, screenshots and clips | `pip install pillow` |
| `sounds` | `pip install numpy` |
| `simulate` | everything for `sprites` and `sounds` |
| `.mp4` files | [ffmpeg](https://ffmpeg.org/) on your PATH |
| Tests, clips and live memory | Windows and [Flycast](https://github.com/flyinghead/flycast) |

4. Write the game's files out, for the tools that read them from `game/` or `docs/sprites/`:

```
python tools/mvc2.py extract        # game/: every file on the disc
python tools/sprite_dump.py         # docs/sprites/: sprites, palettes, animations, boxes
```

## Game facts to know first

- **Addresses.** `1ST_READ.BIN` is the main program and loads at `0x8C010000`. An address in it is
  its file offset plus `0x8C010000`. The CPU is an SH-4 and is little-endian.
- **Characters.** Each has a number, 0 (Ryu) to 58 (Servbot). 24 to 26 are the boss, Abyss. Tools
  also take a slug, such as `magneto`, `bb_hood` or `captain_america`.
- **Character structs.** Six in a row from `0x8C268340`, `0x5A4` bytes each. The struct for a
  fighter is number `member * 2 + side`. Side is 0 or 1, and member is 0 for the character who
  starts on point.
- **Animations.** An animation is a group and a number, written `7/2`. That one is a standing HP.
- **Units.** Positions in RAM are game units. Pictures use sprite dots. Multiply by 3/5 across and
  7/15 up to go from game units to dots.
- **Buttons.** LP, HP, LK, HK, A1 and A2. There are no medium buttons. Mediums only come
  out of the magic series (LP, then LP again), so there is no MP or MK to press.
- **Speed.** At the default turbo speed the game runs two of its own frames on every 4th screen
  frame, so a screen frame and a game frame aren't the same thing. Say which one you counted.

Some field offsets, all from the start of a character struct:

| Offset | Type | What |
|---|---|---|
| `+0x001` | u8 | character number |
| `+0x034`, `+0x038` | f32 | x, y |
| `+0x1D0` | u8 | action (0 stand, 0x12 guard, 0x14 normal, 0x15 special, 0x1D hyper) |
| `+0x1DE` | u8 | guard timer |
| `+0x1F9` | u8 | stance (0 standing, 1 crouching, 2 in the air) |
| `+0x420` | s16 | health, 144 when full |

`FIELDS` in `tools/autotest/dsl.py` has the ones the tests use.
[`docs/memory-layout.md`](memory-layout.md) has the sources and findings, and the memory map page
(`docs/memory_map.html`) shows the struct, the globals and the tables.

## Ready-made data, no disc needed

These files are in the repository, so any program can read them. The `.js` files each assign one
or more JSON objects, keyed by character number. The comment at the top of each explains every
key.

| File | Object | What |
|---|---|---|
| `docs/move_list.js` | `MVC2_MOVE_LIST` | every move: name, input, section, animations |
| `docs/move_sequences.js` | `MVC2_NORMALS`, `MVC2_ANIM_RECS`, `MVC2_SEQUENCES` | which animation and hit record each normal uses, and the animations a move chains |
| `docs/move_effects.js` | `MVC2_EFFECTS`, `MVC2_OVERLAYS` | projectiles, beams and sparks, and pieces that are always on, such as Magneto's cape |
| `docs/anim_groups.js` | `MVC2_ANIM_GROUPS` | every animation, sorted and named |
| `docs/anim_audit.js` | `MVC2_ANIM_AUDIT` | what code can play each animation |
| `docs/move_names.js` | `MVC2_MOVE_NAMES` | names of special moves and hit records |
| `docs/palette_names.js` | `MVC2_PALETTES` | what each palette is for |
| `web/src/design/game_tables.json` | plain JSON | speeds, jumps, weights, pushback. `tools/game_tables.py` explains the units |

Read one from Python:

```python
import json, re
from pathlib import Path

def load(name, var):
    text = Path('docs', name).read_text(encoding='utf-8')
    start = re.search(rf'window\.{var}\s*=\s*', text).end()
    return json.JSONDecoder().raw_decode(text, start)[0]

moves = load('move_list.js', 'MVC2_MOVE_LIST')
for m in moves['0']:                       # 0 is Ryu
    print(m['section'], m['name'], m['input'], m['anims'])
```

Most of this data comes from gibletto's
[mvc2-naomi-dc](https://github.com/gibletto/mvc2-naomi-dc), a decompilation of the game. Go there
for how a routine works. Every outside source is credited on the
[Sources page](https://threehermanos.com/mvc2-new-age-of-patches/docs/sources.html).

## The game's files

`game_files.read(name)` returns the original bytes of any file on the disc. It uses `game/` if you
extracted it, and the disc in `rom/` if not.

```python
import sys; sys.path.insert(0, 'tools')
import game_files

LOAD = 0x8C010000
main = game_files.read('1ST_READ.BIN')
address = 0x8C0123A4
print(main[address - LOAD:][:2].hex())     # the two bytes at that address
```

To go through the disc itself, use `gdrom.HDTrack`:

```python
import sys; sys.path.insert(0, 'tools')
import game_files
from gdrom import HDTrack

track = HDTrack(game_files.TRACKS[2])      # the data is on track 3
files = track.files()                      # {'/1ST_READ.BIN': (sector, size), ...}
data = track.read_file(*files['/PL00_DAT.BIN'])
track.close()
print(len(files), len(data))
```

`HDTrack` can write too, but let `mvc2.py build` do it. It copies the disc first and checks every
original byte.

## Hit records and frame data

`hit_data` reads every character's normals the way the game's code does.

```python
import sys; sys.path.insert(0, 'tools')
import hit_data as H

ryu = H.BY_SLUG['ryu']
row = H.all_rows([ryu], 's.HP')[0]         # leave the move out for every normal
print(row['damage'], row['strength_name'], row['hitstop'], row['hitstun'])

c = H.Char(ryu)
print(c.timing(7, 2))                      # (startup, active, total) of animation 7/2
print(H.blockstun(c.record(2)))            # record 2 is his standing HP
```

From a terminal:

```
python tools/hit_data.py --move c.HP       # one normal, every character, sorted by advantage
python tools/hit_data.py wolverine         # every normal of one character
python tools/hit_data.py --json hits.json  # everything, for another program
```

The rules for turning a record into hitstun are in the tool's docstring. It covers normals. For
what a special does, write a [test](#testing-in-the-real-game).

## Reading and writing SH-4 code

`sh4` works on `game/1ST_READ.BIN`, so extract the disc first.

```python
import sys; sys.path.insert(0, 'tools')
import sh4

sh4.dis(0x8C0529EC, 12)                            # prints 12 instructions
start, end = sh4.func_bounds(0x8C0529EC)           # a good guess at where the routine starts and ends
print([hex(a) for a in sh4.calls_to(0x8C0529EC)])  # who calls it
refs = [hex(a) for a in sh4.lit_refs(0x8C2895F0)]  # code that loads this address
print(len(refs), refs[:5])
```

From a terminal it is `python tools/sh4.py dis 8C0529EC 12`, and `func`, `calls` and `lit` work the
same way. `calls` finds direct calls. A routine that is only reached through a table won't show up.

`sh4asm.assemble` turns text into bytes:

```python
import sys; sys.path.insert(0, 'tools')
from sh4asm import assemble

code, relocs = assemble('''
    mov.w   =0x1F7,r0        ! a constant, placed after the code
    mov.b   @(r0,r4),r0      ! r4 is often the character struct
    rts
    nop
''')
print(code.hex(' '), relocs)
```

It knows only the instructions the project uses, and stops with the line if it meets another one.

## Patches and builds

A patch is a text file of byte changes. Each line has the original bytes too, so a wrong address
stops the build:

```
file /1ST_READ.BIN
8C14F6D2  a0 00 -> 50 00   # Amingo's jump-in distance, 160 -> 80
```

```
python tools/mvc2.py features              # every feature you can build
python tools/mvc2.py build medium_stun     # the original game plus this feature, in build/
python tools/mvc2.py build stamina.ryu=40  # a feature with a setting
python tools/mvc2.py check                 # every patch applies, and none overlap
python tools/autotest/build.py OUT medium_stun   # the same build in a folder of your choice
```

- **To change bytes the game already has,** write `patches/<name>.patch` and add it to
  `patches/features.txt`.
- **To add new code,** write a generator that uses `sh4asm` or `magic_rom_gen.Asm`, and
  `caves.piece_lines`. The build finds free space and fills in the addresses. Never pick a free
  address by hand.

[`patches/README.md`](../patches/README.md) has the full format and a working outline of a
generator. [`docs/command-line.md`](command-line.md) lists every setting. `python tools/caves.py`
shows how much free space is left, once a build or `check` has written the generated patches.

## Drawing moves

`sprites` draws any move the way the game does, with projectiles, capes and sparks.

```python
import sys; sys.path.insert(0, 'tools')
import sprites as S

clip = S.render('magneto', 'hyper grav', colour='LP', scale=2)
clip.save('build/hyper_grav.gif')          # or .webp, .mp4, or a folder of PNGs
clip.sheet(every=4).save('build/hyper_grav.png')
print(len(clip.frames), clip.feet)         # one picture a game frame, and where the feet are

for m in S.moves('magneto')['moves']:      # the names you can ask for
    print(m['name'], m['input'])
S.render('ryu', '7/2').save('build/shp.gif')   # or an animation by its number
```

The first call bundles the site's drawing code with Node.js. Let it finish before you start
others at the same time. To place several pieces on one canvas, use `S.Stage` and `S.Track`.
[`docs/sprite-rendering.md`](sprite-rendering.md) covers both. `hit_marks` draws the hit and guard
sparks from the game's 3D models.

## Playing sounds

```python
import sys; sys.path.insert(0, 'tools')
import sounds as A

effect = A.se(42)                          # common sound 42
voice = A.voice('ryu', 1)                  # one of a character's voices
mix = A.Mix(2.0)                           # two seconds
mix.add(0.2, effect, db=-6)
mix.at_frame(30, voice, pan=A.screen_pan(100))   # at game frame 30, toward the left
mix.save('build/mix.wav')
print(A.anim_sounds('ryu', 7, 2))          # what an animation's frames ask for
```

`python tools/sounds.py --list voice ryu` lists a character's voices.
[`docs/sound-rendering.md`](sound-rendering.md) has the rest.

## Simulated scenes

`simulate` makes a scene with movement, contacts and sound, without an emulator. You can take one
from the wake-up explorer:

```python
import sys; sys.path.insert(0, 'tools')
import simulate as M

scene = M.explorer('meaty', 'sg', tr=False)     # Magneto's meaty low against Ryu's standing guard
print(scene.name, scene.free)                   # free: the frame that is Ryu's frame 1
print(scene.states[0][scene.free])              # a fighter's animation, place and facing on it
M.frame(scene, scene.free).save('build/frame.png')

pair = M.pair('cable', 'magneto', 'meaty', 'sg')   # the attacker, then the defender
print(pair.name)
```

Or write your own:

```python
import sys; sys.path.insert(0, 'tools')
import simulate as M
import sounds as A

s = M.Script(length=54)
ryu = s.actor('ryu', 120)                  # x, in dots
t = ryu.walk(0, 200, speed=3)              # returns the frame he arrives on
ryu.play(t, 7, 2)                          # a standing HP
s.cue(t + 6, A.se(4), x=ryu.x(t))          # its swing, 6 frames in
s.save('build/walk.mp4')
```

A `Script` plays what you tell it and applies no rules, so it can show things the game wouldn't
do. It has only the sounds you add with `cue`. It draws slowly, so keep a first try short and look
at one frame with `s.frame(20)`. [`docs/media-simulation.md`](media-simulation.md) explains the rules the explorer's scenes
follow and how they are scored against the game.

## Testing in the real game

`tools/autotest` builds a disc, starts a private copy of Flycast on a hidden desktop, plays inputs
on exact frames and checks the game's memory. Your own Flycast setup is left alone. Save this as
`tests/autotest/test_example.py`:

```python
from dsl import test

@test('example', 'Ryu standing HP does 13 damage', features=[],
      p1='ryu+ken+akuma', p2='ryu+ken+akuma')
def _(s):
    s.close_in(80)                         # walk side 1 in
    s.watch('w', hp=s.pt[1].health)        # log side 2's health when it changes
    s.p1.press('HP')
    s.wait(60)
    s.unwatch('w')
    s.check('damage', lambda r: r.eq(r.drops('w', 'hp'), [13], 'damage'))
```

```
python tools/autotest/run.py --flycast PATH\TO\flycast.exe --file example   # the path is remembered
python tools/autotest/run.py --file example
python tools/autotest/run.py --list -k custom_combo
```

- `features` is what to build. An empty list is the original game.
- `s.p1.motion('236', 'LP')` plays a command. Directions are numpad, and 6 is toward the opponent.
- `s.pt[side]` is a side's point character. Any name from `FIELDS` works on it, or
  `.field(offset, type)`.
- `original=True` also runs the test without the feature, to prove that the test can tell the two
  apart.
- The report is `build/autotest/report.md`, and `report.json` for a program.

[`tools/autotest/README.md`](../tools/autotest/README.md) covers checkpoints, screenshots, video
and running tests side by side.

## Filming clips

`film.py` films a test as an MP4 with the game's sound:

```
python tools/autotest/film.py example --draft --out build/clips    # 640x480, quicker
python tools/autotest/film.py example --out build/clips            # 1280x960
```

From Python, with `tools/autotest` on the path, `film.film('example', out='build/clips')` returns a `path` and a list of `problems`
for each test. The sound is recorded while the game plays at normal speed, so it can be heard on your
speakers. `--no-sound` skips it.

## Reading a running game

`flymem` reads and writes the RAM of a Flycast that is already running the game. Windows only. It
needs `game/` to find the game in memory.

```python
import struct, sys; sys.path.insert(0, 'tools')
from flymem import CHAR_BASE, CHAR_SIZE, Flycast

fc = Flycast()                             # stops the program if the game isn't running
for n in range(6):                         # side 1 and side 2 in turn, points first
    c = fc.read(CHAR_BASE + CHAR_SIZE * n, CHAR_SIZE)
    x, y = struct.unpack_from('<2f', c, 0x34)
    health, = struct.unpack_from('<h', c, 0x420)
    print(n, 'character', c[1], 'x', round(x), 'y', round(y), 'health', health)
```

`fc.write(address, data)` changes RAM. Reads aren't lined up with the game's frames, so use a test
when the exact frame matters. `framerec.py`, `objrec.py` and `snapram.py` record over time.

## Rules for AI assistants

Read [`AGENTS.md`](../AGENTS.md) before you change this repository. These matter wherever you
use the tools:

- **Never commit or publish the game's data.** That covers `rom/`, `game/`, `build/`,
  `docs/sprites/`, and any picture, sound or clip made from them. Ask the person first.
- **Look it up.** Don't rely on memory for an address, a frame count or a move's input. The data
  files above and the decompilation have the answer.
- **Say how you know.** Code you read, a simulation and a passing test are different levels of
  proof.
- **Don't edit generated files.** If a header says `Generated by tools/X.py`, change `tools/X.py`.
- **Never write a free address by hand.** New code goes in pieces.
- **Run `python tools/mvc2.py check`** after changing a patch or a generator. It must report 0
  problems.
- **Don't write to a game someone is playing** with `flymem` unless they asked you to.

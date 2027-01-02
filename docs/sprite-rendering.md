# Drawing the game's sprites

One piece of code decides what is drawn on each game frame and how:
`web/src/moves/render.ts`. Its users:

- the move viewer (`docs/moves.html`, `web/src/moves/Stage.tsx`);
- the wake-up explorer's scenes of Magneto against Ryu, and of every pair
  (`docs/design.html#explorer`, `web/src/design/scene.ts` and `Duel.tsx`);
- `tools/sprites.py`, which draws the same frames as pictures and videos outside the site.

Each draws a character as the game does: his body, his round-long overlays (Magneto's cape, Ryu's
and Ken's hyper fists) and what his move makes (projectiles, beams, sparks, dust). The three can't
disagree, because a picture from any of them comes from the same code.

The pictures are the game's art, made from your own disc: keep them, and `docs/sprites/`, out of
the repo.

## Quick start

Once per checkout:

```
python tools/sprite_dump.py          # docs/sprites/PLxx.js from game/ (your own disc)
cd web && npm install                # the viewer's code, which tools/sprites.py runs in Node
```

Then:

```
python tools/sprites.py magneto --list                         what can be drawn
python tools/sprites.py magneto "hyper grav" -o hg.gif          a move as an animated GIF
python tools/sprites.py magneto "hyper grav" -o hg.mp4          ... as a video (needs ffmpeg)
python tools/sprites.py magneto "magnetic tempest" --sheet t.png --every 4   a contact sheet
python tools/sprites.py magneto --anim 0/0 --frame 0 -o stand.png --scale 3  one frame
python tools/sprites.py ryu "shinkuu hadouken" --colour HP --face left -o ryu.webp
python tools/sprites.py magneto "em disruptor" --variant H -o em.gif
python tools/sprites.py mega --group 25 -o g25.png               every animation of a group, to find one by what it shows
python tools/sprites.py --scenes                                the explorer's attacks and defences
python tools/sprites.py --scene meaty "stand guard" -o s.mp4    a wake-up scene, Magneto against Ryu
python tools/sprites.py --scene psy srk --no-tr --sheet s.png --every 4   without True Reversals
```

| Option | What it does |
|---|---|
| `CHARACTER` | a name as `docs/sprites/index.js` has it (`magneto`, `spider-man`, `bb hood`; the start of a name will do when only one matches), or an id (`44`, `0x2C`) |
| `MOVE` | a move list name, or part of one (`hyper grav`); `catalogue: NAME` for the animation catalogue; `showcase: NAME`; or `G/I` for animation I of group G |
| `--anim G/I` | animation I of group G, followed through what it goes on to |
| `--group G` | a sheet of every animation of group G, each in a row labelled `G/I` (`-o` the PNG) |
| `--variant` | a move's variant, by its label (`L`, `H`, `air`…) or number |
| `-o` | `.gif` or `.webp` (animated), `.mp4`, `.png` (a sheet; one frame with `--frame`), or a folder (one PNG a frame) |
| `--sheet` | a contact sheet PNG as well, every `--every`-th frame, numbered |
| `--frame N` | game frame N only |
| `--colour` | `LP` `LK` `HP` `HK` `A1` `A2`, or 0–5 |
| `--scale` | a whole number keeps pixels sharp (default 2) |
| `--face` | `right` (default) or `left` |
| `--no-projectiles`, `--no-particles` | leave out what the move sends out, or its sparks and dust |
| `--body-only` | the body sprite alone, without overlays or effects: not what the game shows |
| `--bounds` | the window, `back,up,forward,down` in dots from the feet (default `640,480,640,240`), or `all` |
| `--bg` | the background for GIFs, videos and sheets (`#rrggbb`), or `none` for transparent |
| `--scene ATTACK DEFENCE` | a wake-up explorer scene: Magneto's attack against Ryu's defence, by id or part of a name (`--scenes` lists them); no `CHARACTER` |
| `--no-tr` | a scene in the original game, without True Reversals |

A name that matches several moves stops with the list of them: `--list` shows every name.

## As a library

```python
import sys; sys.path.insert(0, 'tools')
import sprites as S

clip = S.render('magneto', 'hyper grav', colour='LP', scale=2)
len(clip)            # game frames (60 a second)
clip.frames[t]       # RGBA picture of game frame t; every frame the same size
clip.feet            # (x, y) of the character's feet in those pictures
clip.plan            # what was drawn: see "The plan" below
clip.save('hg.gif')                      # or .webp, .mp4, .png (a sheet), a folder
clip.sheet(every=4).save('hg.png')
clip.on('#000000')                       # the frames over a colour

S.moves('magneto')                       # the move list, catalogue and showcases
S.find('magneto', 'em disruptor', 'H')   # a move's pick: {'t': 'list', 'n': 41, 'v': 1}
S.plan(44, {'t': 'anim', 'gr': 0, 'ix': 0})
S.render(44, {'t': 'grp', 'g': 3, 'n': 0})
S.render('cyclops', 'optic blast', kinds=('body', 'projectile'))   # no particles
S.render('magneto', {'t': 'clip', 'gr': 0, 'ix': 0, 'n': 90})   # an animation as a scene plays it

S.scenes()                               # the explorer's attacks and defences
clip = S.scene('meaty', 'stand guard', tr=True, scale=2)
clip.plan['verdict']                     # 'The low hits a standing guard'
clip.plan['free']                        # the game frame Ryu is free to act
clip.save('meaty.mp4')
```

`scene(attack, defence, tr=True, scale=2, kinds=..., floor=True, bg='#0b080d')` draws a wake-up
explorer scene as `design/Duel.tsx` does:

- the explorer's view of the stage, with the floor;
- every actor (Magneto, Ryu, Psylocke for the assist setups) with his overlays and effects;
- the hit's white flash and the invincibility glow;
- where hits and blocks land, the game's own hit and guard marks (below); a tech or a whiff, which
  the game doesn't mark, as the explorer's eight rays.

`clip.feet` is the middle of the floor. `clip.plan` also has the scene's name, its labels and the
actors.

`render(who, move, variant=None, colour=0, scale=1, face='right', kinds=('body', 'projectile',
'particle'), overlays=True, pad=4, bounds=STAGE)`:

- `move` is a name for `find()` or a pick (below).
- `kinds` chooses the layers: `'body'` is the character and his overlays.
- `overlays=False` leaves out the overlays.
- `bounds` (back, up, forward, down) in dots from the feet caps the picture, so shots that fly off
  screen don't make it huge; `None` keeps all of it.

Lower down:

- `char(who)` returns a `Char`: its `sprite(no, colour, add)` gives one sprite as `(image, (x0,
  y0))` with no transforms.
- `layer_matrix(C, layer, face_right)` is the exact transform the viewer uses for a plan layer.
- `draw_layers(C, layers, colour, scale, face_right, kinds)` draws one frame's layers.
- `sprite(no, colour, add, lines)` and a layer's `lines` key take `{line: file palette}` for the
  lines the game has recoloured (below).

Picks are the move viewer's:

| Pick | What it is |
|---|---|
| `{'t': 'anim', 'gr': G, 'ix': I}` | animation I of group G, followed through what it goes on to |
| `{'t': 'list', 'n': N, 'v': V}` | move N of the move list (`docs/move_list.js`), variant V |
| `{'t': 'grp', 'g': G, 'n': N}` | item N of group G of the animation catalogue (`docs/anim_groups.js`) |
| `{'t': 'show', 'n': N}` | showcase N (`web/src/moves/showcase.ts`) |
| `{'t': 'clip', 'gr': G, 'ix': I, 'n': N}` | animation G/I as a scene plays it: N game frames, round its loop; `'hold': True` stops on its last frame |

### Stages: pieces played over time

A `Stage` is a canvas that `Track`s play on, a game frame (60 a second) at a time: the way to draw
helpers, items and pictures that no move plan holds, moving along paths, with floor shadows,
and to save them as a video or as transparent frames.

```python
st = S.Stage(1920, 1080, floor=968, scale=3)         # canvas pixels; the floor's row; pixels a dot
st.add(S.Track('mega', (25, 19), path=S.motion(-48, 259, vx=4), face='right'))   # Beat flying
st.add(S.Track('mega', [(0, 0, 2), (90, 21, 12)], path=S.keyframes([(0, -48, 0), (90, 267, 0)]),
               body=True, face='right', shadow=36, z=5))                   # Mega Man: walk, then 21/12
st.frame(t)                     # stage frame t: RGBA, transparent unless bg='#rrggbb'
st.save('out/')                 # 0000.png on, transparent, 30 a second (step=2); or .mp4, .gif, .png
st.save('out.mp4', audio=mix)   # with a tools/sounds.py Mix (or a WAV) under it, from t0
```

`Stage(width, height, floor, scale=2, line=None, kinds=...)`: x counts dots from the canvas's left
edge, y dots up from the floor; `line` draws a floor line in that colour. `len(stage)` is the last
frame a track shows on, plus one; a track without `end` lasts to the end of its last animation's
first pass.

`Track(who, plays=None, path=(0, 0), start=0, end=None, body=False, face='right', colour=0, add=0,
lines=None, kind=None, shadow=0, alpha=1.0, show=None, z=0, name=None, pick=None, variant=None,
kinds=None, clock=None, adjust=None, path_from=None)`:

| Argument | Meaning |
|---|---|
| `who` | the character whose file holds the animations; helpers and items come from their maker's file |
| `plays` | `[(t, G, I), ...]`: the animation it starts at its own frame t, as `pl_char_set` does; `(G, I)` alone plays from 0 |
| `path` | `t -> (x, y)` in dots (`motion()`, `keyframes()`, any function), or a fixed `(x, y)` |
| `start`, `end` | the stage frames it shows on; its own t counts from `start` |
| `path_from` | the stage frame its path's t counts from (`start` by default): a walk and the stand after it share one path and one `path_from`, so he stays where the walk stops |
| `body` | `True` draws through the move viewer's plan (a `clip` pick), with the character's overlays and effects; `False` draws the animation's sprite alone (helpers, items, pictures) |
| `face` | `'right'` or `'left'`; the data faces left |
| `colour`, `add`, `lines` | colour 0–5 or `'LP'`...; palette lines added; `{line: file palette}` |
| `shadow` | the width in dots of a soft shadow on the floor under it, shown within 48 dots of the floor and fainter with height |
| `alpha`, `show` | 0 to 1 or `t -> alpha`; `t -> False` on frames it is hidden |
| `z` | drawing order: higher in front, the same z in the order added |
| `pick`, `variant` | in place of `plays`, any move the viewer shows (a move list name, `'G/I'` or a pick dict, as `find()` takes), drawn through its plan with its effects |
| `kinds` | the layer kinds of it to draw (`'body'`, `'particle'`, `'projectile'`...); `{'particle', 'projectile'}` draws a move's effects without the body, `{'body'}` the body without them |
| `clock` | own t -> the frame to show of what it plays: hold a frame, slow it, start part-way (a negative frame hides it) |
| `adjust` | `(layer, own t) -> layer` changed, or `None` to leave it out: anything the rest doesn't cover. `stretch(factor, x0)` makes effect layers `factor` times as long forward of `x0` dots, each moved out and drawn that much wider, so a beam made of parts stays joined |

One character's effects on another's body: Ryu's Shinkuu Hadouken beam from Mega Man's buster,
his Charged Mega Buster holding its firing frame while the beam lasts:

```python
st.add(S.Track('mega', (21, 0), path=(96, 0), body=True, kinds={'body'},
               clock=lambda k: k if k < 14 else (14 if k < 120 else k - 106)))
st.add(S.Track('ryu', pick='shinkuu hadouken', variant='ground', path=(23, -9), start=-10,
               kinds={'particle', 'projectile'}))     # the beam's head on the buster at frame 22
```

Facing left from the right of the stage, the beam goes the other way from Ryu's feet 73 dots
behind Mega Man's; `adjust=S.stretch(1.5, 101)` makes it half as long again, past the left edge
of a 640-dot stage from a buster at 516.

Sounds: `stage.cue(t, sound, db=0, pan=0)` puts a `tools/sounds.py` sound at stage frame t
(`sounds.screen_pan(x, width)` pans as the game does); `stage.mix(t0, t1)` gives them as a `Mix`
from t0, and `stage.save('out.mp4')` puts them under the picture when no `audio` is given.

Paths:

```python
walk = S.keyframes([(0, -48, 0), (62, 170, 0)])     # 3.5 dots a frame, then held at 170
st.add(S.Track('mega', (0, 2), path=walk, end=62, body=True))
st.add(S.Track('mega', (0, 0), path=walk, path_from=0, start=62, body=True))   # stands at 170
```

- `motion(x0, y0, vx, vy, ax, ay, floor=None)`: as the game moves a work each frame (`pos += spd`,
  then `spd += acc`), in dots, y up; `floor` stops a fall there.
- `keyframes([(t, x, y), ...])`: straight lines between points, held at both ends.

Animations:

- `anim(who, G, I)` gives an `Anim`: `frames` (before the loop) and `loop`, each frame
  `(duration, sprite, cg_prm, cg_type, zoom record, cg_se)`, following each animation's `next` until one
  repeats, or holding the last frame when nothing follows. `sprite(t)` and `frame(t)` give what
  shows t game frames after it starts (a frame of duration 0 never shows); `len()` is the first
  pass; `marks()` the frames that carry a `cg_type` mark; `layer(t, ...)` a plan layer.
- `uses(who, sprite)` lists the animations `(G, I)` that show a sprite.
- A frame's `cg_se` is the sound it asks for when it starts: `tools/sounds.py` plays it
  (`cg_sound`, `anim_sounds`; `docs/sound-rendering.md`).
- `group_sheet(who, G, scale, colour, add, lines)` draws every animation of a group, a row each,
  labelled `G/I` (the CLI's `--group`).

Recoloured lines: `ef_color_set(w, no, col, cnt)` (`pl_char.c`) copies effect palette `col` into
line `no` of the character's window. In the file, the effect palettes come after the 48 colour
lines and the 8 status sets of `col_cnt` lines, so `ef_line(col, col_cnt=1)` gives the file palette:
Mega Man's wins set line 7 to `57 + 87 × colour`, drawn with `lines={7: S.ef_line(57 + 87 * colour)}`.

An animation nothing plays has no move to recolour it, so it takes the lines the game's code gives
its pictures where they are played: `anim_groups.js` gives such an entry `lines` (`{line: [file
palette for LP..A2]}`) and `lines_from`, worked out by `tools/anim_groups.py`
(`recolour_unsorted`). A move's recolours are the `ef_color_set` calls of the routines its
catalogue item names and those they call, plus its effects' own (`move_effects.js` `pal_expr`);
an effect also takes the recolours of the move that spawns it. A played sprite keeps a recolour
when every played animation drawing it gives that line the same one. An unplayed animation takes,
line by line, what its played sprites have, or else what played sprites drawing the same sprite
parts in that line have; a line no played sprite shows in its own colours takes the recolour of
the nearest played animation in the table that draws it. `render()` applies them to an animation
drawn alone (`anim_lines()`; a `Track`, and so `simulate.py`'s `Actor.play`, takes them when it plays one such animation and is given no `lines`), and the viewer's `palFor` does the same (`linesOf`). SonSon's 27/25
comes out as the Monkey King, Sakura's 27/0 as Kei, Blackheart's 22/2 as the Heart of Darkness
puff. Played animations are drawn in their lines' own colours.

A cell line past a colour's 8 (Blackheart's 23/10 has 26) is, in the game, the same line of a
palette further along the window, another player's (`sprite.c`: `col_no * 16` + the cell's
line). Both renderers draw it with the character's own line, `line & 7`.

## How it works

### The site's code (`web/src/moves/render.ts`)

| Function | What it does |
|---|---|
| `layersAt(C, body, fx, t, kinds)` | a game frame's layers: the effect layers behind him, his body frame, the effect layers in front |
| `moveLayers(C, move, t)` | the layers of a move of the viewer (`buildMove`) at game frame t |
| `clipOf(C, g, i, n, hold)` | an animation as a scene plays it: n game frames round its loop (or held on its last frame), with its overlays (`playTimeline`, open-ended) and effects (`moveFx`); cached |
| `clipLayers(C, clip, t)` | a clip's layers at game frame t |
| `partPainter(C, pix, pal, hex)` | each sprite part as a canvas in a palette, made on first use; its `odd` picks a flickering status's palette |
| `drawSprite`, `drawLayers` | a sprite, or a frame's layers, at their places: the order, flips and transforms below |

A `Layer` is `{fr, x, y, pal, sx, sy, kind, name, fx}`: the frame (sprite and zoom record), the place
in dots from the feet facing right with y up, the palette lines added, the piece's own size, what it
is, and the effect layer it comes from (`null` for the body).

`web/src/design/scene.ts` builds on it for the explorer:

- A scene's actors each play a script of segments (`Seg`: animation g/i from frame `from`, n frames,
  moving between two places, facing a side).
- `poseAt(actor, t)` gives the segment, place and layers. The segment's clip starts at its
  animation's first frame, so overlays and effects keep their timing; a segment that starts at
  frame `from` shows from there on.
- `sceneLayers(scene, t)` lists every sprite of the frame in order, each with its actor, the feet's
  place, facing, white flash and glow. A scene played by the game's contact rules (`scene.rules`)
  has no white flash: the game doesn't flash a fighter hit.
- The explorer's main scenes go through `hitsim.ts` (`playRules`: hit stops as segment freezes
  `fz`, the shake and slide as per-frame offsets `dx`, the record's hit mark on each spark) and
  `measured.ts` (`playMeasured`: measured paths as `dx`/`dy`, measured stretches as one-frame
  segments from game frame `e0`), then `push.ts` (`playPush`: overlapping push boxes parted, as
  more `dx`). docs/media-simulation.md has the rules.
- A projectile or spark that doesn't follow its maker (`follows`) stays where it was made while he
  moves on.

### The Python side

1. **`tools/sprite_plan.ts`** runs that code in Node and prints a plan as JSON: for a move, the
   layers of each game frame; for a scene, every sprite of each game frame. For scenes it runs the
   explorer's own scene builder too (`design/engine.ts`: `resolve`, `sceneOf`; `design/frames.ts`:
   `loadAll`). `document` is stubbed so the site's `loadScript()` runs the data files from `docs/`.
2. **`tools/sprites.py`** bundles it into `build/sprite_plan.mjs` with rolldown (from `web/`'s
   packages). It rebuilds whenever that file is missing or older than the script or any `.ts` file
   in `web/src/moves/` and `web/src/design/`, then runs it with `node`.
3. `sprites.py` draws each sprite from `docs/sprites/PLxx.js` with the same transforms.

A change to how the site plays a move or a scene shows up in the pictures at once.

### The plan

`node build/sprite_plan.mjs docs ID plan PICK` gives `{id, name, total, after, frames}`:

- `frames` has one entry per game frame, `{k, layers}`: `k` is the move's frame shown.
- `layers` are in drawing order: what is behind the body, the body, then what is in front.
  - An effect's side comes from its `layer` in `move_effects.js`, which is the game's draw
    priority. `disp.c` gives each priority a depth (`prio_z`), and the nearer depth is drawn over.
  - Players have priorities 1 to 6 (depths 17 to 27).
  - Priorities 0 and 8 to 11 (depths 15 and 10 to 13) are nearer than every player. They cover
    the body even when that hides him. Example: the front piece of Wolverine's and Bone
    Wolverine's Fatal Claw slash, which is priority 11 (`shl07_02.c`).
  - Priorities 7 and 12 to 15 (depths 29 to 33) are behind every player.
  - An effect with no `layer` is drawn in front.
- Each layer is `{spr, z, x, y, pal, sx, sy, kind, name}`:

| Field | Meaning |
|---|---|
| `spr` | sprite number; the 0x8000 bit marks a sprite-set sprite and is masked off |
| `z` | zoom record number; 0 for none |
| `x`, `y` | place in dots from the character's feet, facing right, y up |
| `pal` | palette lines added to every cell's own line |
| `sx`, `sy` | the piece's own size (a timeline's `s`) |
| `kind` | `body` (the character and his overlays), `projectile` or `particle` |
| `name` | the character's name, an overlay's label or an effect's label |

`list` gives the move list (with each move's number `n`, name, section, input and variant labels),
the catalogue groups and the showcases.

`node build/sprite_plan.mjs docs scenes` lists the explorer's attacks and defences. `node
build/sprite_plan.mjs docs scene '{"a":"meaty","d":"sg","tr":true}'` gives one scene:

- top level: `{name, verdict, total, free, view, actors: [{id, name, colour}], frames, sparks, labels}`;
- `frames` holds each game frame's sprites in drawing order: a layer as above plus `a` (the actor),
  `fx, fy` (his feet on the stage, dots from the middle of the floor, y up), `face` (1 right, -1
  left), `white` and `glow`;
- `view` is the part of the stage the explorer shows (`x0, x1, y0, y1`, dots, y down).

### The sprite data (`docs/sprites/PLxx.js`)

`tools/sprite_dump.py` writes one file per character, `window.MVC2_SPRITES[id] = {...}`:

- **`pixels`**: every part's 4-bit pixels, zlib then base64. Two pixels a byte, the low nibble
  first.
- **`parts`**: `[offset, w, h]` for each cell; the offset counts pixels.
- **`sprites`**: for each sprite, its cells `[x, y, part, flags, line]`.
  - `x, y` is the cell's top left from the sprite's origin.
  - Flags: 2 mirrors the cell left to right, 1 flips it top to bottom.
  - `line` is its palette line.
  - The first cell is in front: draw them last to first.
- **`palettes`**: 16 colours each, as 48 hex digits (`rgb` a colour, one digit a channel, times
  17). Index 0 is see-through.
  - Colour C (LP 0, LK 1, HP 2, HK 3, A1 4, A2 5) uses palettes C×8 + line.
  - A layer's `pal` is added to the line.
  - A line past the end falls back to C×8 (`palFor` in `model.ts`).
- **`leftover`**: timed frames in section 5 that no table and no animation reaches, by offset, in the
  shape of `anims`: `[frames, next]`.
  - A third value, 1, marks a part only another of these goes on to.
  - 183 runs in all. The game never plays them.

`sprites` holds every drawing in the file, and many are in no animation. The move viewer's Drawings
tab shows them all by number, marks the ones no animation shows, and plays any run of them:
`moves.html#27/spr/433-458-4` is Chun-Li's drawings 433 to 458 for 4 game frames each, and
`moves.html#27/left/OFFSET` plays leftover frames with their own timing (`web/src/moves/drawings.ts`).
Its Full screen button shows the whole list over the window, at three sizes.
- **`anims`**: `anims[offset] = [frames, next]`. A frame is `[duration, sprite, hex]`.
  - Byte 13 of `hex` (`hex[26:28]`) is the zoom record.
  - Byte 0 is `cg_prm` and byte 1 is `cg_type`: the marks effects wait for.
  - `groups[G][I]` is the offset of animation G/I.
- **`zoom`**: `[zx‰, zy‰, angle, ox, oy, flags]`.
  - `angle` counts 65536 to a turn.
  - Flag 1 mirrors.
  - `ox, oy` is the point it turns about.
- **`name`**, plus the boxes and hit records the viewer uses for its frame data.

The data faces left, with y down. Game units are not dots: a dot is 5/3 of a unit across and 15/7
down, so units × 3/5 and units × 7/15 give dots.

### Overlays and effects (`docs/move_effects.js`)

**`MVC2_OVERLAYS[id]`** are round-long pieces kept with the character by the shared code:

- Magneto's cape (`pls2c_00`, layer `back`);
- Ryu's and Ken's hyper fists.

Each has a timeline per body animation (`anims['G/I']`), a `pal` and a `layer`. The viewer plays
an overlay's timeline open-ended: when the recording ends while the piece still shows, it keeps
showing and its animation keeps stepping. A stance longer than the recording, such as Magneto's
730-frame stance against a 150-frame recording, keeps its cape.

**`MVC2_EFFECTS[id]`** are what moves make. Each entry has:

| Field | Meaning |
|---|---|
| `at` | when it is made: `event` (a mark such as `pl_w->cg_type`, or the animation's end) or `frame` |
| `every` | made again every N frames (Magnetic Tempest's rocks) |
| `repeat` | made at each mark |
| `pos`, `spd` | in game units |
| `layer` | `front` or `back`; `layer_all`: of every fighter, not only its maker (below) |
| `turned`, `fixed` | its own facing (below) |
| `kind` | `projectile` or `particle` |
| `tl`, `tls` | timelines (`tls`: one per later copy, for effects drawn with random numbers) |
| `engine`, `unseen` | not drawn |

A timeline (`tl`) has these keys:

| Key | Format | Meaning |
|---|---|---|
| `e` | `[frame, G, I, start]` | starts animation G/I at that frame |
| `e` | `[frame, -n]` | steps the animation n times, one per frame |
| `v` | `[from, to)` | ranges where the piece shows |
| `p` | `[frame, x, y, dx, dy]` | places in units, moving dx, dy a frame |
| `z` | `[frame, rec]` | zoom records that override the frame's own |
| `s` | `[frame, sx, sy]` | sizes |
| `a` | `[frame, alpha]` | how solid it is drawn from then (1 before the first) |

`playTimeline()` in `model.ts` plays one as `pl_char.c` steps animations.

### Facing, layers, see-through pieces and the hyper stop

What `move_effects.py` reads from the code, and how the renderers draw it:

- **Facing** (`turned`, `fixed`). Each effect runs twice, with the player facing right and facing
  left, and the piece's `disp_dir` is read when its first animation is set. Facing the other way
  in the second run, the piece faces with the player, or against him (`turned`: the code turns
  it, `disp_dir ^= 1`, as Iron Man's Repulsor Blast rods and the side pillars of Captain
  Commando's Corridor). Facing left in both runs (`disp_dir = 0`), the code still picks its
  pictures by the player's facing almost everywhere (Omega Red's coil negates its direction when
  he faces right, `shl30_01.c`), so the game shows the mirror image with him facing left: the
  piece is `turned`, relative to him. `layersAt` mirrors a turned piece. Only effects in
  `FACING_FIXED` (`move_effects.py`) show the same pictures whichever way he faces and keep their
  facing on the screen (`fixed`): `drawLayers` (and `layer_matrix` in `sprites.py`) mirrors a
  fixed piece again when the character faces left. Fatal Claw makes two such slash pieces at the
  same place and time:
  - piece 0 faces right at priority 11, in front of every fighter;
  - piece 1 faces left at priority 12, behind every fighter.

  The game shows the Corridor's mirrored side pillars, the Repulsor Blast's rods out to both
  sides and the coil reaching forward either way (`tests/autotest/test_effect_layers.py`).
- **Layers** (`layer`, `layer_all`). The game draws priorities 0 to 15 at depths (`prio_z`, `disp.c`;
  `col_send` in `sprite.c`): 0 to 7 at 15 to 29 by twos, 8 to 11 at 10 to 13 (nearest), 12 to 15
  at 30 to 33 (furthest); a smaller depth is nearer. The fighters are at 1 to 6, sorted every frame
  by `pl_prio_set`: a value of `team × 5 − pl_no + cg_prio − prio_ofs`, plus 16 for a normal, 32 for
  a special or hyper, 8 in the air, less 32 hit, blocking or down; the largest gets 6, the nearest.
  An effect copies its maker's priority when made, or sets its own. One at 0 or 8 to 11 is in front
  of every fighter, one at 7 or 12 to 15 behind every fighter (`layer_all`): the explorer's
  `sceneLayers` draws those before or after all its actors, the rest with their maker.
- **See-through** (timeline key `a`). Every sprite goes to the translucent list with
  `spr.trnsl = w->alpha`; the palettes' alpha nibbles are all 15, so only the work's `alpha`
  makes a piece see-through. An effect starts at its maker's 1.0 (`CHAR_PART_COPY`), and some
  code sets it lower or fades it: Cable's Viper Beam at 0.5 (`pls17_00.c`), Hayato's Engetsu and
  Guren pieces at 0.3 (`shl12_00.c`), Guile's Sonic Hurricane ring fading by 0.05 a frame
  (`shl02_01.c`), Marrow's Stinger Bones mark by 0.012 (`pls16_04.c`). The game shows Cable's Viper Beam burst
  see-through, his gun behind it (`tests/autotest/test_effect_layers.py`). The timeline keeps the
  alpha where it changes, `playTimeline` plays it and `drawSprite` (and `draw_layers` in
  `sprites.py`) draws the piece that solid. A piece the code ends when its alpha reaches 0 lasts
  as long as its fade.
- **The hyper stop** (`Scene.dim`). While the game is stopped for a hyper combo's or a snapback's
  flash (`vs_sys_work.game_stop`), `all_move.c` sets the stage to half brightness
  (`bright_set(0.5)`), `back_color.c` draws the background black under a hyper background, and
  `pl_hyper_flash` (and the snapback's, the team hyper's) gives the other team's fighters colour 2
  (`pl_color_set`): `col_send` halves each colour's red, green and blue (`(c >> 1) & mask`) and
  keeps its alpha. A scene's `dim` lists the stops (`{at, n, team}`: from game frame `at`, n
  frames, `team` the side drawn dark); `sceneLayers` marks that side's sprites `dim`, `Duel.tsx`
  draws them and the floor at half, and so do `sprites.py`'s `scene()` (`dim`, `stopped`) and
  `simulate.py`'s video frames.

### Drawing a layer (`render.ts` `drawSprite`)

Each sprite is composed first: its cells, last to first, each mirrored or flipped by its flags,
coloured by its palette. Then one affine transform puts the sprite in the world. In canvas order
(`layer_matrix` in `sprites.py`):

1. `scale(-1, 1)` to face right (left in the data);
2. `translate(-x, -y)`, the layer's place;
3. `scale(sx, sy)`, the piece's own size;
4. the zoom record, if any:
   - flag 1: `scale(-1, 1)`;
   - an angle: `translate(ox·zx, oy·zy)`, `scale(3/5, 7/15)`, `rotate(-angle)`,
     `scale(5/3, 15/7)`, `scale(zx, zy)`, `translate(-ox, -oy)`. The game turns sprites in
     world units, so a turn of a sprite that isn't square in dots shears it a little;
   - otherwise `scale(zx, zy)`.

`sprites.py` samples nearest pixel, as the viewer does with smoothing off.

### Hit and guard marks (`tools/hit_marks.py`)

The sparks where a blow lands or is blocked aren't sprites. They are small textured 3D models in
the effect model file `EFKYPOL.BIN`, with their textures in `EFKYTEX.BIN` (both in `game/`,
from `python tools/mvc2.py extract`). `hit_marks.py` reads them and draws a mark's frame as the
game builds it in the NAOMI decompilation:

- **Hit mark 0** (a light normal's, `hit_mark.c`): a flash, a second flash, a ring that turns and
  flattens, a star that steps through six models from frame 3, and 10 chips thrown out.
- **Hit marks 1 and 2** (medium, heavy; `hit_mark_1.c`): a flash, a flash that grows, and two stars
  that step through their models; mark 1 at 0.8 of the size, the chips faster for a stronger mark.
  Marks 3 and 8 are the same without the chips.
- **Hit marks 4 to 6** (the spark, 19 frames; `hit_spark.c`): turned about the screen's axis by
  the hit record's vector (0 to 31, mirrored when the blow comes from the other side; `vector=`),
  a quarter turn less. A burst (model 124) and a piece (128) that flies out along it turning
  over; bursts 125, 126 and 127 from frames 3, 6 and 9; six stars stepping through models 0x81
  to 0xA4 from frames 4 to 14. EM Disruptor's and Cable's Viper Beam's hits use it.
- **Hit mark 7** (20 frames; `hit_flash.c hit_burst_set`): two rings (models 23 and 24, from frames
  2 and 10) growing by 0.8 a frame for 10 frames. No hit record uses it; Zangief's code does.
- **Hit marks 9 to 16** (12 frames; `hit_mark_ring.c`): a ring (model 95) turned by the mark and
  the defender's facing, stretched across and flattened. Its second piece (94) is scaled by a
  scale the code never sets (0, as `work_get` clears the work) and doesn't show.
- A record's mark of 255 (below 0) draws nothing (`dm_hitmark_set`); `frames()` gives 0 for it.
- **The guard mark** (`guard_ef.c`): a flash, a ring that swells and chips, turned 225 or 315
  degrees about the upright axis by the side the defender faces.
- **A hyper combo's flash** (`'hyper'`, 33 frames; `hyper_spark.c hyper_flash_set`, started by
  `pl_hyper_flash`): 13 sparks (models 44 to 56) fly in to the player from `hyper_spark_ofs`
  over 15 frames, shrinking by 1/30 a frame, and meet in a starburst. Those that start nearer than
  the camera are off screen until they pass it. On frame 16 a ring (model 42) grows from 0.5 of
  its size (speed 0.4, less 0.04 a frame) and fades over 11 frames; on frame 17 a glow (model 43)
  grows by 0.02 a frame and fades over 16.

The mark number is the hit record's `hit_mark` (byte 0x0B of a section 8 record in `PLxx_DAT.BIN`:
0, 1, 2 for a light, medium and heavy normal; the records use 0 to 6, 8 to 16 and 255). A drawn
frame is kept (`draw()` caches by mark, frame, scale, facing and part), so a clip draws each
mark's frames once. Each piece's fade and size follow the code's curves
frame by frame. A textured piece adds its light to what is under it (PVR blend SRC_ALPHA, ONE);
the chips are lit by the fight's light (direction (0, 1, 1), ambience 1) and drawn over it. A
model unit is 10 game units (the effect lists place a model at a tenth of its position): 6 dots
across and 4.67 down. The fight camera's perspective (81.24 model units away) enlarges what comes
towards it.

```python
import hit_marks
hit_marks.put(im, x, y, 'hit', e=3, no=0, scale=2)        # frame 3 of hit mark 0 on im at (x, y)
hit_marks.put(im, x, y, 'guard', e=3, face_right=False)
light, over, (cx, cy) = hit_marks.draw('hit', 3)          # the light to add, the chips over it
hit_marks.put(im, x, y, 'guard', 6, part='back')          # before the fighters: what lies behind
hit_marks.put(im, x, y, 'guard', 6, part='front')         # after them: the rest and the chips
```

A mark sits at the defender's depth, and the game's depth test hides the part of it that lies
behind him: the guard ring is turned towards the screen's side, so its far half goes behind the
defender's sprite and only its near half shows, a crescent towards the attacker. `part='back'`
before drawing the fighters and `part='front'` after gives that. The game places a mark halfway
between the attack box's leading edge and the defender's hurt box (`hit_pos_get` in `pl_dmg.c`),
at the front of the defender's body.

`python tools/hit_marks.py --sheet marks.png` draws every frame of hit marks 0 to 2 and the guard
mark.

The site draws the same marks. `python tools/hit_marks.py --web` (also run by
`tools/sprite_dump.py`) writes every frame of hit marks 0 to 2 and of the guard mark, facing
each way, to `docs/sprites/marks.js`. Like the rest of `docs/sprites/`, that's the game's art,
made from your disc and never committed. Each frame is cut into its back light, its front light
(JPEGs, added to what is under them) and its chips (a PNG drawn over), at 2 pixels a dot.
`design/marks.ts` draws them in `design/Duel.tsx`:

- a hit draws the `hit_mark` of the attacker's hit record, read from the animation he plays at
  that frame (marks 3 and 8 are mark 2 without its chips; mark 0 when it can't tell);
- the guard mark is turned by the side the defender faces;
- the back light goes before the fighters, the rest after them;
- a tech or a whiff keeps the eight rays, and so does every spark on a page without the file. In `sprites.py`, `scene()` draws them where its hits and blocks land; a scene's plan doesn't
say which hit mark the attack makes, so its hits draw mark 0.

### Gotchas

- **The body sprite alone is wrong.** Magneto's cape is a separate piece behind him, Ryu's hyper
  fists a separate piece in front. A sprite list made by hand, or `anims` read directly, gets
  neither. Go through the plan (`render()`), which adds them.
- **Rotation**: zoom records turn sprites: Cyclops's 21/8 a quarter turn, and pieces of Strider's
  (22/7 to 22/11), Sentinel's, Ruby Heart's, SonSon's and B.B. Hood's moves at other angles. Code
  that only scales them draws those wrong.
- **Projectiles fly far.** Magnetic Tempest's rocks go thousands of dots up; the default window
  (`--bounds`) keeps a stage's width each way.
- **Places are snapped to 1/100 dot.** Units × 3/5 gives 31.998 where the game means 32; flooring
  that leaves 1-pixel seams between a beam's pieces (Ryu's Shinkuu Hadouken).
- **Colour**: palette = colour × 8 + line + the layer's `pal` (a line past 8 taken as `line & 7`),
  falling back to colour × 8.
  Lines the game recolours with `ef_color_set` need `lines` (`ef_line()`); without it, Rush's
  colour-in and Dr. Light's picture in Mega Man's and Roll's wins come out in the wrong colours.
- **Pictures with words** (Mega Man's item names 27/13 to 27/15, Spider-Man's taunt bubbles
  23/26 to 23/35) read the right way round in the data's facing: draw them with `face='left'`.
  The game draws Spider-Man's played bubble (23/29) turned, so its text reads that way in play.

### What isn't drawn

These are the move viewer's limits too:

- **Some sprite-set sprites.** Sprites with the 0x8000 bit (`SPR_NO_SET`) are drawn from a set the
  game builds while running (`sprite_set_put` in `sprite.c`). A few of them, such as Magneto's
  sprite 67 in Hyper Grav, have dumped cells of one colour, and draw as flat shapes.
- **A facing worked out from the opponent.** Effects in `FACING_UNSURE` (`move_effects.py`) take
  their facing from an aim or a place the run cannot know (Cyclops's beams, `shl06_01.c`, from
  the aim `beam_dir`; Ruby Heart's Fantome, `shl13_00.c`, from where the opponent is), so they
  draw facing the character.
- **The order between fighters as the game sorts it each frame.** `pl_prio_set` (`pl_sub.c`)
  gives the fighters priorities 1 to 6 every frame from what each is doing (attacking nearer,
  hit or blocking further, see below); the explorer draws its actors in a fixed order, and
  draws an effect at the player's own priority with its maker.
- **Status colours** (burning, shocked flashes) outside the move viewer.
- **The opponent in the move viewer**, the stage and the camera.

The site's wake-up explorer (`design/Duel.tsx`) draws rays of its own where hits and blocks land;
`sprites.py` draws the game's marks there (above).

## How it is checked

- **Pixel match against the earlier video renderer** (`features/*/src/sprites.py`, outside the
  repo), which composited overlays itself. Every frame matches exactly:
  - Magneto's stance (730 frames, cape included);
  - Magneto's walk;
  - Cyclops's, Ryu's, Zangief's and Ken's stances, and Cyclops's, Ryu's and Zangief's walks.
- **The same bytes with and without the stage additions**: `render()`, `Char.sprite()` and
  `draw_layers()` without `lines` give byte-identical pictures for Magneto's stance (40 frames),
  Ryu's Shinkuu Hadouken and Mega Man's 19/1.
- **Side by side with `docs/moves.html`**:
  - Magneto's Hyper Grav (shots, rings, sparks; the flat sprite 67 in both);
  - Strider's 22/7, a turned zoom record: the same beam angle.
- **Side by side with the wake-up explorer**: "Hold ← (stand guard) against Meaty cr.LK" at game
  frame 80. The poses and places match, with Magneto's cape in both.

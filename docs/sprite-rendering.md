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
python tools/sprites.py --scenes                                the explorer's attacks and defences
python tools/sprites.py --scene meaty "stand guard" -o s.mp4    a wake-up scene, Magneto against Ryu
python tools/sprites.py --scene psy srk --no-tr --sheet s.png --every 4   without True Reversals
```

| Option | What it does |
|---|---|
| `CHARACTER` | a name as `docs/sprites/index.js` has it (`magneto`, `spider-man`, `bb hood`; the start of a name will do when only one matches), or an id (`44`, `0x2C`) |
| `MOVE` | a move list name, or part of one (`hyper grav`); `catalogue: NAME` for the animation catalogue; `showcase: NAME`; or `G/I` for animation I of group G |
| `--anim G/I` | animation I of group G, followed through what it goes on to |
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

Picks are the move viewer's:

| Pick | What it is |
|---|---|
| `{'t': 'anim', 'gr': G, 'ix': I}` | animation I of group G, followed through what it goes on to |
| `{'t': 'list', 'n': N, 'v': V}` | move N of the move list (`docs/move_list.js`), variant V |
| `{'t': 'grp', 'g': G, 'n': N}` | item N of group G of the animation catalogue (`docs/anim_groups.js`) |
| `{'t': 'show', 'n': N}` | showcase N (`web/src/moves/showcase.ts`) |
| `{'t': 'clip', 'gr': G, 'ix': I, 'n': N}` | animation G/I as a scene plays it: N game frames, round its loop; `'hold': True` stops on its last frame |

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
  place, facing, white flash and glow.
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
| `layer` | `front` or `back` |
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

`playTimeline()` in `model.ts` plays one as `pl_char.c` steps animations.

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
- **The guard mark** (`guard_ef.c`): a flash, a ring that swells and chips, turned 225 or 315
  degrees about the upright axis by the side the defender faces.

The mark number is the hit record's `hit_mark` (byte 0x0B of a section 8 record in `PLxx_DAT.BIN`:
0, 1, 2 for a light, medium and heavy normal). Each piece's fade and size follow the code's curves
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
- **Colour**: palette = colour × 8 + line + the layer's `pal`, falling back to colour × 8.

### What isn't drawn

These are the move viewer's limits too:

- **Translucency and blending.** The game draws some pieces see-through (`spr.trnsl = w->alpha`
  in `sprite.c`); both draw them solid.
- **Some sprite-set sprites.** Sprites with the 0x8000 bit (`SPR_NO_SET`) are drawn from a set the
  game builds while running (`sprite_set_put` in `sprite.c`). A few of them, such as Magneto's
  sprite 67 in Hyper Grav, have dumped cells of one colour, and draw as flat shapes.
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
- **Side by side with `docs/moves.html`**:
  - Magneto's Hyper Grav (shots, rings, sparks; the flat sprite 67 in both);
  - Strider's 22/7, a turned zoom record: the same beam angle.
- **Side by side with the wake-up explorer**: "Hold ← (stand guard) against Meaty cr.LK" at game
  frame 80. The poses and places match, with Magneto's cape in both.

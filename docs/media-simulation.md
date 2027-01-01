# Media simulation

The wake-up explorer's main scenes (Magneto vs Ryu, every cell of the first decision) play by the
game's own contact rules and its measured motion. The rules are the site's code, and
`tools/simulate.py` reads the same scenes:

- `web/src/design/hitsim.ts` (`playRules`) applies the contact rules to a planned scene;
- `web/src/design/measured.ts` (`playMeasured`) applies the measured motion after them;
- `web/src/design/push.ts` (`playPush`) pushes overlapping fighters apart last;
- `web/src/design/engine.ts` `sceneOf` plays every main cell through all three;
- `tools/sprite_plan.ts` `scene` and `sceneset` give Python the played scene: its frames, each
  fighter's pose a frame and its contacts;
- `tools/simulate.py` draws a scene with the sprite API (docs/sprite-rendering.md), adds the hit
  marks and the sounds (docs/sound-rendering.md), and scores it frame by frame against a Flycast
  trace of the same cell.

A second step (`second.ts` `secondPlan`) plays through the same three in `secondsim.ts`
`secondSim`, joined to the first level (`sceneFrom`) on the frame before the step's first input
or stop: until then the game plays the first level's cell whatever the step's cell is. The
explorer's second step (`second.ts` `secondScene`) is that scene, so the explorer and the clips
show the same frames (`tests/autotest/explorer_parity_check.ts` compares the two frame by frame:
the sprite shown and the place); its step starts on the decision frame, where the explorer's
first level ends.

At the join, a slide that the first level's last contact started on its defender goes on into
the step, unless the step plays that contact's reaction itself (a combo's first hit, replayed
from the measured run, carrying him at least half as far as the first level's slide over the
same frames, and the same way): then he takes the run's slide, lined up on the contact, and the
step's reaction makes up the difference from the first level's place at the join by its end. A
step's reaction that slides him the other way (its plan doesn't know a cross-up turned him) loses
its slide, and the first level's goes on. A guard in the air that the first level's last frames
start (the throws' s.HP on a jump) goes on in the step from the same contact (`airGuard`, below).
A measured run
(a traced segment) is where the game had him: the rules' slides move the plan's places up to
it, not past it; it starts from where the rules leave him the frame before, and the planned
segments after it go on from where its last frame leaves him. A launch out of a ground reaction
that a run draws takes the measured frames and heights, and the run's places across. After a
hit, once Ryu is free he holds his answer: `sg` and `thr` (the ← of ←+HP, with no s.HP of his
logged) walk back, and guard while an attack of
Magneto's side is out, the assist's too (Psylocke's blade from its first frame until she starts
to fall). A held-back run on the ground plays its steps one after the other from where the last
left him, each at its own pace (a guard holds his place, and a block's push is the contact's).
Straight out of a guard stun, holding back, the stun's guard (5/3) holds while an attack is out (the
light's frames with the attack flag, held by its hit stop, and no longer than Magneto stays in it:
his free frame or the measured run that cancels it), a frame more as Ryu reads Magneto's last frame;
then the guard's end (5/2) for 6 frames, then the walk (crhp_sblk+call none sg: 5/3 to 37, 5/2 from
38, the walk from 44, as the trace has him). The first level's hold (holdback.ts) keeps the stun's
guard the same way. So
does a run on the ground held down-back, mashed or push-blocking (`cg`, `mash`, `pb`): a crouch
holds his place, and the run's straight line from its first frame to its last has the pushes in it,
not where he is between them. A
block once he is free (the blade after a combo) is drawn as the blocks before the hit are.

Third steps (`ThirdStep.tsx` `stepScene`) cut the scene before
them where each side is first free again and play their measured tracks from there as they are.

Everything drawn or played is the game's own art and audio. Keep the output out of the repo.

## Command line

```
python tools/simulate.py meaty sg --no-tr -o meaty.mp4          a cell, drawn, with its sound
python tools/simulate.py meaty sg --no-tr --call -o meaty.mp4   with Ryu's assist call
python tools/simulate.py meaty sg --no-tr --score               scored against its trace
python tools/simulate.py meaty sg --no-tr --side-by-side OUT.mp4 --before DUMP
python tools/simulate.py --dump DIR                             every cell's scene, as JSON
python tools/simulate.py meaty sg --no-tr --preview DIR          a small MP4, the key and last frames
python tools/simulate.py --regress [--update]                   the hash regression set
python tools/measure_motion.py                                  the measured motion, from the traces
```

Every MvC2 clip goes through `simulate.py`: an explorer cell, a trace, or a script (below).

The first two words are the explorer's attack and defence ids. `--no-tr` picks the scene without
True Reversals, and `--call` the one with Ryu's assist call.

- `--score` prints, for each fighter, the body sprite match and the place error against the
  cell's trace, `build/sim/trace_<cell>.json`. One shift lines the trace up with the scene: Ryu's
  place on the first frame both show (before any contact or push), so a push moves only the score
  of the fighter pushed (`from_trace` anchor 'start'; the motion measurements line up on Ryu's
  frame 1, anchor 'frame1').
- `--side-by-side` writes three panels a frame, lined up on Ryu's frame 1: the Flycast footage, the
  `--before` scene (a dump from `--dump`, else the scene itself) and the scene, with its sound.
- `--dump` writes `scene_<cell>.json` for every cell, the input of `load`.

## Library

```python
import simulate as M
G = M.explorer('meaty', 'sg', tr=False)             # the scene as the site plays it
B = M.load('build/sim/before/scene_meaty_sg.json')  # a scene dumped by --dump
T = M.from_trace(M.trace_path('meaty', 'sg', False, False), G)   # the game, on G's frames
M.compare(G, T)        # {fighter: {frames, sprite %, mean and largest place error in dots}}
M.score(G, T, -10, 40) # (sprite %, mean place error) over all fighters, frames -10 to 40
M.save(G, 'g.mp4')     # drawn, with its sound
M.frame(G, 60)         # one frame as a PIL image
M.frame(G, 60, scale=3, bg=None, size=(1920, 1080), floor=1040, band=False)   # a card's canvas
M.discontinuities(G, T)   # jumps and restarts the game doesn't show
M.preview(G, 'out', 'meaty_sg')   # a small MP4 and stills at the key and the last frame
```

### Scripted scenes

A `Script` is a scene from a script rather than the explorer, played on a `tools/sprites.py`
`Stage` (each piece a `Track`), so its frames are drawn as every other clip's are:

```python
sc = M.Script(1920, 1080, 1040, 3)                  # the canvas: pixels, the floor's row, scale
mm = sc.actor('mega', 100, face='right', shadow=36)
t = mm.walk(10, 400, speed=2.0)                     # 0/2 to x 400, then 0/0 held there
mm.play(t + 20, 21, 0, face='left', clock=lambda k: min(k, 14))   # an animation, its frame held
item = sc.prop('mega', (27, 11), path=(600, 30), face='left')     # an item's sprite alone
sc.pickup(item, mm, (27, 13))                       # taken when his front reaches it
sc.effect(mm, 'ryu', 'shinkuu hadouken', at=t + 8, offset=(-73, -9), variant='ground',
          to_edge=101, sounds=[(28, 72)])           # another move's effects, to the edge he faces
sc.hyper(t + 8, mm)                                 # the hyper combo flash (hit_marks 'hyper')
sc.cue(30, A.se(42), x=300)                         # a sound, panned by place
sc.states()                                         # {name: [state a frame]}
sc.frame(40)                                        # transparent unless bg
sc.save('clip.mp4')
```

- **Ends hold.** A walk stops where it ends and the next segment carries on from there. A
  segment's animation holds its last frame when it ends, and only a looping animation loops.
  Nothing wraps.
- **Facing.** A forward walk (0/2) faces the way it goes and a back walk (0/3) faces away. An
  effect faces its actor's way, placed along his facing, and `to_edge` makes it reach the canvas
  edge he faces.
- **Pickups** follow `pls1c_05_box_ck`: the prop ends when the actor's front (14 dots ahead)
  reaches its back. Common sound 42 plays there, and the name (27/13 to 27/15) holds 32 frames
  before flying off to the right, 2 dots a frame faster each frame (`pls1c_00_t7`).

### Files and sound

- **Mastering.** Every mix is brought down, as a whole, to a true peak of −1 dBTP (`master`,
  `CEILING_DB`). `loudness(path)` measures integrated loudness and true peak. Videos with music
  aim at −17.6 LUFS integrated (`LOUDNESS_LUFS`).
- **Tags.** Every video is remuxed with its tags cut to the generic ones (`clean`), and
  `extra_tags(path)` lists any others.
- **Regression.** `--regress` hashes the five traced cells (every 4th frame) and a walk and stand
  script (every 5th frame, and its places) against `tests/autotest/sim_hashes.json`. It also
  fails if the script's place jumps.

`M.cells()` lists the 290 cells: 10 attacks against 14 defences, with and without the call (a tag
only without it), and True Reversals against the Shoryuken. `M.stem(a, d, tr, call)` names a cell's files.

### The state model

A `Scene` holds its fighters (`id`, `name`, `colour`, `front`) and a state for each fighter each
frame, or None. A scene from the explorer also keeps its plan (each frame's layers, its sparks and
its contacts) and its sounds, as (frame, sound, x). `free` is the frame that is Ryu's frame 1.

`discontinuities(sc, truth)` lists the frames where a fighter's place jumps more than `JUMP` (10)
dots (or than the game's fastest frame of that animation in the measured paths, `FASTEST`, and a
dot), or his animation starts over, with no jump, restart or change of animation in the trace
within `NEAR` (2) frames. Frames past the trace count too, so a scene's end and hold are checked.
`compare` gives the count per fighter as `jumps`.

A state holds:

- `g`, `i`: the animation (group and number);
- `e`: the game frame into the animation;
- `spr`: the body sprite shown;
- `x`, `y`: the feet, in dots from the middle of the floor, y up;
- `face`: 1 for right.

`from_trace(path, like)` reads a trace on the frames, floor and fighters of `like`. Its `e`
follows the game: on through every frame but the hit stop's, then set to the frame whose sprite
the game shows.

## The rules (`hitsim.ts`)

Contacts stay on the explorer's frames, which are measured. What happens around a contact follows
the game's code and data:

- **Records.** The attack's hit record comes from `MVC2_ANIM_RECS` (docs/move_sequences.js):
  normals and specials, by animation. It takes the first record with a hit stop that isn't a
  miss's. Ryu's stepping punch (20/0) names none there: its two hits take records 1 and 2, whose
  hit stops (10, 12), reactions and slides match the traces (the spark's `rec`).
- **Attacker.** A contact's attacker is the nearest fighter of the other side whose animation has
  a record; a spark can name whose hit it is (`by`: the point or the assist) where the nearest
  isn't the attacker (Ryu's stepping punch, with Captain Commando between him and Magneto; a
  punish's block of Ryu's attack). A spark makes a contact only on a segment tinted its own kind,
  so a frame with both a hit and a block (the blade on Captain Commando and on a guarding Ryu)
  gives each its own.
- **The stepping punch blocked.** Its two hits are blocked STEP_SECOND (14) frames apart, by
  records 1 and 2.
- **Hit stop.** Both fighters freeze for the record's `hit_stop` (byte 5).
  - The attacker's animation and motion stop for `hit_stop` frames. Frames with a jump code
    (`cg_prm` bit 7) play on, as `pl_frame_jump` does.
  - The defender stops for one frame more.
  - Their later segments start that much later. If a later contact of theirs comes first, the
    segments between give the frames back, so that contact keeps its frame.
- **Reaction.** A ground hit's reaction is the group 13 animation `dm_char_set` picks
  (`hit_data.reaction_anim`). It lasts as long as that animation.
- **Shake.** A hit shakes the defender a dot a hit stop frame, as `dm_ko_shake` does. That is 1,
  2, 1, 0 dots forwards for a hit stop of 10, and the last offset stays.
- **Slide.** A ground hit or guard slides the defender along the attacker's facing.
  - The steps come from the record's step table (`hit_data.BACK_STEPS`, dots a frame).
  - A guard's slide starts on the first frame after the hit stop, a hit's on the second. It
    stops at the defender's next hit or guard, which sets a slide of its own (`guard_back_set`).
  - It takes the place of the planned slide. The defender's later segments move by the
    difference.
- **Throw.** A throw has no record. Its hit stop is the measured 10 for both: the thrower's
  animation stops, and the thrown fighter's comes from the measured motion.
- **Push block** (the `pb` defence). The guard that pushes keeps the record's hit stop and the
  defender's guard, but not the slide: the measured push takes its place.
- **Marks.** The spark is the record's hit mark (byte 0x0B), or the guard mark, from the frame
  after the contact (`MARK_DELAY`). The guard mark turns by the side the defender faces. The
  fighter hit doesn't flash.
- **Sounds** (`simulate.py`).
  - A hit plays `hit_se_tbl[hit_se]` (byte 0x0D) and the victim's voices 42 and 43.
  - A guard plays common sound 37.
  - Each animation frame plays its own `cg_se` on the frame it starts.

## Measured motion (`measured.ts`)

What the game's data alone doesn't give the scene is measured in Flycast and kept in
`web/src/design/measured_motion.json` by `tools/measure_motion.py`:

- **Paths.** Every animation that carries its fighter by itself (jumps, dashes, the air dash, the
  Shoryuken, the Psy-Blade's rise and fall, an assist's jump-in and hop) follows its measured path,
  by its own game frame, so a hit stop holds the fighter where he is. Each path is the frame by
  frame median of the traces' runs, the still ones included: an animation whose median doesn't
  move (Psylocke's landing, 21/14, moved only where she was pushed) has no path. A move runs from where the plan starts it; one that the plan
  carries somewhere (a jump or dash in, a cross-up) is eased over its frames onto where the plan
  ends it, and an assist's jump-in, from off the screen, runs to where it lands. A planned move
  longer than its path in the air (a jump the game turns into an air dash) keeps the plan's path.
  A jump's flight (1/0, 1/1, 1/2) that the traces' runs leave in the air (most back jumps meet a
  guard) goes on by its own speeds until the feet are down: across as on its last frame, up less
  the jump's gravity each frame (`pl_jump_move`). A run the second step replays (second.ts) keeps
  its own motion (`traced`): a jump run there is drawn on the parabola through its first frame,
  its top and its last.
- **A move out of a dash.** LP+HP with a direction held is a dash, and the button then its move:
  the move goes on with the dash's slide, its own path kept as `<g>/<i>/dash` and the dash's first
  frames as `2/<i>`. Ryu's back dash (2/1, 11 dots in 2 frames) into his cr.HP (9/2) slides a
  further 99 dots, slowing to a stop 18 frames in. With Ryu's call pressed on frame 1, the push
  block's LP+HP with nothing to block is that dash.
- **Air hits and launches**, by the attack and the one hit. A fighter hit in the air, or launched,
  takes the game's reaction from where he is: an s.LP's 13/10, an s.HP's launch (13/12, 13/18,
  13/23), the Shoryuken's on Magneto (13/12, 13/16, 13/21), then 13/30 and the landing. He goes
  away from the attacker, facing him. A standing Ryu the Psy-Blade hits goes from 13/0 into its
  launch 6 frames later; a crouching one from his own crouching reaction, 13/6. A fighter hit out
  of a measured path in the air (the Shoryuken's fall) starts from where the path has him on the
  frame before the contact: the plan's own reaction starts on the floor, at the move's start.
- **The jump.** A jump flies by `jump_spd_tbl` (profile.ts `jumpHeight`, `jumpX`): on frames 1 to
  3 Ryu is on the ground in the jump's pre-jump, from frame 4 in the air, and he lands on frame 4 +
  `jumpAir` (the frames his feet are above the floor). Ryu straight up and forwards lands on 50,
  back on 52, as the traces have him.
- **A jump held.** Holding ↑, ↗ or ↖ (`nj`, `fj`, `ub`), a point who lands free (the plan's last
  stand, straight after his jump or his air guard) jumps again, and again on each landing to the
  scene's end: the jump's landing (1/3, 1/4, 1/5 after 1/0, 1/1, 1/2) for its one frame, then
  `act_jump` with the lever as it is held (↑ straight up; ↗ and ↖ forwards or back by where the foe
  is now, as he faces him), its pre-jump and its flight. A forward jump that has crossed the foe
  turns first, a frame of the walk back (0/3). At the eye's wall the jump goes straight up (bait_ub:
  Ryu reaches the wall on 40, lands on 52, is in the air again on 56 and lands on 104; the scene
  is within 2 dots of the trace). The chicken guards hold ← after the jump starts, so they don't.
- **The air guard with no contact.** Holding ↖ (`ub`), from his jump's second frame in the air, on
  the frame an attack of the other side is out (holdback.ts `attackOut`) he guards in the air:
  6/0 until its last entry (7 frames for Ryu), 6/1 for a frame and on while an attack is out, then
  the jump's fall (1/9) to the landing. His flight is the jump's (late ub: 6/0 from 5, 6/1 on 12,
  1/9 from 13, as the trace has him).
- **The back jump held through a guard.** Holding ↖ (up-back), the jump turned into a guard on its
  first frame: when the guard stun is over the fighter jumps back, in the air 2 frames after the
  stun's last frame, in the air guard (6/0) for 7 frames, 6/1 for one, then 1/9: 4.12 dots a frame
  back, on a parabola 123.6 dots high whose top is 24 frames after the stun's last frame.
- **The air guard.** A fighter who guards in the air (6/2) holds through the hit stop, then goes
  back from the attacker at the knock-back's speed (`back_spd_tbl` at the record's power, byte 9,
  moved by the two weights; profile.ts `airGuardBack`) held to his jump's backward limit
  (`jump_limit_tbl`, `sjump_limit_tbl`; `jumpBackLimit`). `pl_jump_move` and `back_move_wall`
  both add that speed while the guard time lasts (the record's byte 0x14, else 18, 14 or 11;
  `guardTime`), so he goes twice as fast then (Ryu: 10 dots a frame for 18 frames against the
  throws' s.HP), and `pl_jump_move` alone after it. He falls from where the jump had him at the
  contact (a rising jump's speed is cut to none) by his jump's gravity (`jump_spd_tbl`'s fall,
  `jumpGravity`), in 6/2 for the guard time after the hit stop, then 6/1 while an attack is out or
  else the jump's fall (1/9), lands in 1/9 for 2 frames (holding ↑, ↗ or ↖: the held jump's own
  landing, then the next jump), and what the plan has him do on the floor goes on
  from there (a jump of his after it included), up to the stage's end and the eye's walls. The
  rules' slide for that guard goes. The guards play in time order, so a second one in the air (the
  EM Disruptor after the s.HP) starts from where the first has him; a second step's join leaves a
  guard in the air to the second step, first's slide for it included.
- **Out of an air recovery.** The recovery (13/30, `act_air_recover`) sets the super jump's flag,
  and Ryu has no jump in the air: holding back or down-back he falls in the air guard (6/0) where
  the recovery left him, 10.1 dots on his first free frame and 0.33 more each frame after
  (profile.ts `REC_FALL`, measured in the crhp_hi traces; second.ts draws it in place of a jump).
  A guard in that fall takes the super jump's limit (Ryu 4 dots, so 8 a frame while the guard
  time lasts) and keeps the fall's gravity. In crhp_hi:crhp:ub the trace has him 8 dots a frame
  for 18 frames from 59 dots up, landing on 82 146 dots back from where he guarded; the scene is within 7 dots of it
  through the fall, and he jumps back again from the landing.
- **Magneto's approaches.** Before frame 1 each row plays what the trace shows. Every row opens
  with his fall from the knockdown (drawn as 1/10) to land (1/3) at 31 on −25. In the meaty rows
  (cr.LK, cr.HP, s.LP, the late cr.LK) he walks in (0/2) for 2 frames and floats in 0/4 (sinking 6
  dots) until his attack, a crouching one after 2 frames of 3/0. In the bait row he plays his whole
  landing (20 frames). In the tri-jump rows he crouches (3/0) for 2 frames and super jumps, its
  first 4 frames on the floor: straight up (1/6) in front, landing on −18, forward (1/7) for the
  cross-up, landing on −25; then the air dash down-forward (26/7) and the j.LK from −2 or j.HK from
  −7, which meets Ryu on frame 1. In front it all comes a frame earlier against a fighter
  crouching on frame 1, and the j.LK holds where Ryu's push box leaves it (3) through the hit stop
  and lands (1/4) the frame after it, crouching (3/0) at 9. In the bait row he walks back (0/3)
  from −6, holding ←. In the throw rows he walks in (see the push). In the Dash+A row
  he comes down from the knockdown (the trace's j.HP, drawn as his fall, since an option shows no attack but its own), lands on −25 calling Psylocke, jumps forward and air dashes (26/8)
  over Ryu from −8 to 15 at the jump's height (about 75 dots), then falls straight down behind
  him, landing on 36. In the Psy-Blade row he lands on −25 calling her and walks back (0/3) to
  frame 0.
- **The Corridor's launch.** Magneto on the floor that the Corridor hits (on 36) takes the game's
  frames from the contact on, standing (13/2) or crouching (13/8): 14 frames held (the hit stop of
  12 and two more), then launched along the way Captain faces in 13/17, at 7.65 dots a frame
  across (12.76 world units) and rising 22 a frame at first, slowing by about 0.75 a frame each
  frame, 321 dots up by frame 70. The traces go on past the scene's end: he peaks about 790 world
  units up on 82 (13/22), falls in 13/30 from 90. A single Corridor hit. He leaves the top of the
  view as the game's camera follows him up (see The camera).
- **Throws.** The thrown fighter follows the thrower frame by frame: lifted at once, the throw's
  holds (16/0, 16/3, 16/4), and the fling (13/0), placed against the thrower.
- **The push block.** The blocked attacker plays on in his attack instead of a guard and is pushed
  back by the measured distances (about 197 dots, from 12 frames after the contact); the defender
  goes back 6 to 8 dots.
- **Walking pace.** A planned walk with no contact of the walker's after it goes at the fighter's
  measured pace (Ryu 0/3 3 dots a frame, 0/2 4; Magneto 0/3 2.5, 0/2 3), up to the stage's end; the
  eye's walls hold him there (camera.ts `playWalls`). The pace counts only the frames where the
  walker is clear of the other point (more than 56 dots apart): walking into him, the push moves
  them both by half the overlap (2 dots a frame for Ryu's 4), and that is `playPush`'s. The tech
  row's walk in before the stepping punch (4 frames) goes at that pace too.
- **The walk.** Ryu still holding the arrow after his guard stun or a ground hit walks that way:
  `sg` holds ← on the screen, `xg` → (the cross-up guard). He walks forwards (0/2, 4 dots a frame)
  when that way is the way he faces, else back (0/3, 3 dots a frame), up to the stage's end and
  the eye's walls. The chicken guards (`cnj`, `cfj`) walk back (0/3) from
  the landing of their air guard, back from the way he faces whichever way that is on the screen
  (measure_motion.py's `'back'`); he lands facing the way he guarded, so a cross-up the plan had
  in that jump is gone. Against the thr1 and thr4 traces Ryu's place in those rows is within 2.5
  to 8 dots on average, and he walks on to −258 to −336, as the game has him (−271 to −342).
- **Magneto after the throws' s.HP.** The trace holds → from his landing, so free after the s.HP
  he walks on at his pace (0/2). He crouches (3/1) instead where the test holds ↙ by then: from 2
  frames after his hit, and from frame 20 with Ryu's call.

After a measured stretch the scene goes on as planned, moved to where the stretch ends.

docs/memory-layout.md ("Contacts, frame by frame") has the measurements behind these rules.

## Push boxes (`push.ts`)

Each frame, after the rules and the measured motion, fighters whose push boxes overlap are pushed
apart as `pl_push_ck` does. The box is the character's `hit_box_tbl` push box for his stance
(standing, crouching, in the air, down). Two on the ground or two in the air share the overlap, up
to 32 dots a frame; one in the air against one on the ground, the one in the air moves, up to 16.
There is no push while a fighter throws or is thrown, while both are in a hit stop, or while an
assist hops off. The cross-up j.HK's slide, half of it into Magneto, ends there.

A segment marked `pushed` (Magneto's runs a second step replays from the traces, and Ryu's hit
reactions there, which the game has already pushed) keeps its place: only the other fighter moves.
The walks' pace (measured.ts) leaves such a walk its own way too. So in the tjx shimmy Magneto's
walk after the cross-up stops at Ryu and goes on with his measured slide, as the trace has it
(both move the same way frame for frame: Ryu's slide back into Magneto first, then Magneto's walk
taking Ryu with him at half its pace).

## Assists

Ryu's call brings Captain Commando in from behind Ryu, facing the way Ryu faces Magneto: in the air
from frame 2, on the floor on 23. If Ryu is hit or thrown on 23, Captain leaves from 24; else his
Corridor starts on 24 and reaches Magneto on 37. Magneto, free, guards it from 24: crouching
(5/4, 5/5 from 33, 5/7 for the guard on 37, 5/6 from 68, crouching from 74), or standing after the
bait and the Psy-Blade (5/0, 5/1 from 31, 5/3, then 5/5 and 5/6). In the tech row's call cells
the Corridor is guarded and Ryu's stepping punch, from 25, hits the guarding Magneto twice, on 47
(13/7, hit stop 10) and 61 (13/8, hit stop 12): he stays on the floor and slides about 80 dots,
crouching again from 98. Leaving, an assist stands in 24/4 for 42 frames
(`act_change_assist_end`'s timer of 40) and then hops back off the screen (24/2, 10 dots a frame,
85 high).

Each assist lands by its own `change_in_ofs` (`chrdef.c` `change_in_ofs_tbl`): Captain Commando
48 dots in front of Ryu's place at the call, Psylocke 80 in front of Magneto's, crossing at 640
units over 21 frames (`measured.ts`), from where the pushes have left the caller at the call
(the assists land in the order they were called, each reading the scene as `playPush` plays it).

Magneto's Psylocke comes in over 20 frames (to frame −3), lands (0/0) on −2 and her Psy-Blade
(21/12) starts on −1. Whiffed, she rises to 85 until frame 21, falls (1/9) on 22 to 42, lands
(21/14) on 43 to 57, stands on 58 and goes into 24/4 on 59. The blade hits on 2 and again on 9
(a standing guard or a hit; it passes over a crouch), and each hit's stop (4) holds her place
while her animation plays on (`pl_frame_jump`). She stays in 24/4 for as long as the traces run.

### Not modelled

- The guard's length. It depends on how long ← is held.
- What follows a throw or a launch once the trace ends. The plan goes on from where the measured
  stretch leaves him.
- Moves the plan draws differently from the game: Magneto's dash under Ryu before the Psy-Blade
  (the game jumps, then air dashes) and his tri-jump air dash (26/2, where the game plays 1/7 then
  26/7) keep their planned paths.
- Magneto's bait: the trace holds ← from frame −5, so he walks back (0/3) until something comes or
  the two are as far apart as they get. The plan stands him still, where its punishes are drawn.
- Captain Commando hit by Magneto (first possible on frame 33; hit on 33 or 36 he leaves on 56 or
  59): no cell of the first decision does it.
- `heavy_se` swaps, metal guard sounds, and `dm_voice_req`'s random voice.

## Where a first-level scene ends

A first-level scene ends on its cell's second decision and holds that frame (engine.ts `sceneOf`,
decision.ts `decisionAt`): the frame the cell's second step starts, the first side free
(ThirdStep.tsx `startOf`), from the step the explorer opens from that cell (a measured second step
in wakeup2.json, after a block or a hit, or a new one from wakeup3.json). So nothing the second
step decides plays in it: the Corridor where it comes later, Magneto's follow-up, Ryu's landing
after a jump-out. ↙ guard against the s.LP holds on frame 3, during the whiff. Where the plan
starts a follow-up move before that frame, the scene ends the frame before it starts (the s.LP
blocked standing ends on 19, its measured free frame being 21).

A cell with no second step ends:
- where Ryu is hit (`endAtHit`): the contact, his hit stop (H + 1 frames) and 8 frames of his
  reaction (`HIT_SHOWN`), or the frame before another fighter's next contact if that comes first.
- where another move follows the first block or hit (`endAtFollow`): the same length, or the frame
  before the next move starts. A move's own later hits (the Psy-Blade's second, a mashed jab) are
  not another move.
- otherwise where both points are free (`endAtFree`): the first frame, after the first contact
  (frame 1 if there is none), on which both stand, crouch, walk or hold a guard with no stun,
  shown for 8 frames.
Throws, Shoryukens and the Corridor's guard stuns that last past frame 70 run to frame 70.

Whatever its decision frame, a scene shows the hit its verdict names (`showsVerdict`): Ryu hit,
Magneto hit, a trade, a punish, the Psy-Blade's hit, or the Corridor hitting Magneto. It runs at
least to that contact, its hit stop and 8 frames of the reaction. A punish after a block is named
as the block, so it adds nothing. The Corridor hitting Magneto is shown even where the cell's
second step (Magneto's cancel of his blocked move) starts earlier: the one first level that plays
past its second decision. The second step still starts on its own decision frame, so its clips
play the first level to that frame and then the step.

## Joining a shared step

A step from wakeup3.json is measured once, from one path, and shared by every cell that ends close
to it. ThirdStep.tsx `spliceScene` plays it after the earlier scene:
- Each side takes the step over on his own frame (the step's free frame for him, shifted to this
  path); until then he plays on with the earlier scene's move.
- The side that takes over first stays where the earlier scene shows him (its hit stops and pushes,
  the actor's per-frame `dx`, included); Ryu when both do at once. The step's tracks are shifted by
  that one amount.
- The step's measured distance between them can differ from this path's: the two Corridor steps,
  cor_close (measured after the shimmy) and cor_mid (after the dash-in Psylocke), each stand for
  every cell the Corridor holds Magneto in. The other side is carried from where the earlier scene shows him to where the shifted
  track takes him over, evenly over the frames he is still busy (a guard stun, a move's end), as a
  push would, through his per-frame `dx`. No one jumps on the join.
- A step measured with the two on the other sides of each other is played mirrored: each x turned
  about the middle and each facing turned. The game plays the same either way round.
- The earlier scene's per-frame offsets end on each side's takeover frame: from there his track is
  the measured one.

`tests/autotest/second_scene_check.ts` checks every join: the earlier scene's sprites up to each
side's own frame and its places up to the step's start, and no frame across the join moving a side
more than 12 dots beyond the faster of the two scenes' own motion there.

## Holding back

holdback.ts plays a held ← or ↙ frame by frame (pl_guard_req_ck):
- With nothing of the other side's out, the holder walks back at his measured pace (0/3) or
  crouches (3/1), up to the stage's end (the eye's walls hold him there).
- He guards (5/0 then 5/1, crouching 5/4 then 5/5) while an attack is out. An attack is out when
  its animation frame has cg_atck_flag (byte 10) & 0xE0 at least 0x80, which moves set from their
  first start-up frame (em_atck_out_ck). Assists count.
- A guard stun ends in the guard's end (5/2, crouching 5/6) before he walks again.
The plan's own attacks, guard stuns, reactions and jumps stay as planned, and what follows them
moves on with him. Magneto holds back when he waits (the bait), from frame −4: he lands from the
knockdown's jump and walks back from there in the traces, 2.5 dots a frame. Ryu holds his ← and ↙
rows from frame 1, at 3 dots a frame. In the traces the guard starts on the attack's first frame
for the jab and the Shoryuken, and a frame later for the stepping punch and the cr.HP. The
simulation guards on the first frame.

The verdict follows the same rule: a block followed by Magneto's attack is a block with him ahead
(`firstLevel`), and with Ryu's call, a block or hit before the Corridor reaches Magneto (37) is the
cell's outcome, as without the call. The scene's `hitEnd` is its last frame. `scenes(whole=True)`
plays a cell to frame 70 past its first decision. `--regress` keeps one hash for every cell's
scene.

## The camera

camera.ts plays the game's fight camera (scr.c) over a scene, and each dumped scene carries it
(`cam`: the eye across and its rise, in dots, a frame):
- Across, the goal moves only when a point is more than 200 units from it, toward that point by
  the overshoot; with the points more than 400 apart it is their midpoint. The eye moves an eighth
  of the way a frame.
- Up, the goal rises by how far the higher point's top (his height plus his size_top) is above
  350 units; the eye moves a quarter of the way a frame, between 95 and 900. The size_top is the
  traced eye's fit: 205 units for Ryu (launched by the cr.HP), 310 for Magneto (launched by the
  Corridor or a Shoryuken).
- A hit whose record has FLY_SCREEN (damage_type 0x20) makes the camera follow the flown point
  alone once the hit stops differ or are over, across at half the way a frame. No traced cell has
  such a hit, so this rule is the code's, unchecked.
- The eye starts on Ryu: the knockdown before a scene's first frame flew him and the eye with him,
  and the dead zone keeps it there.
The traces record the eye (`cam_x`, `cam_y`, eye_now at 8C1F9CD8). Played over the traced
positions, these rules give the traced eye exactly across and to under a unit up in every cr.HP
cell. The explorer and the clips start the eye on Ryu on frame 1 and hold it there before
(`sceneCamera`): the frames before frame 1 draw Magneto's approach as stand-ins, and the traced eye
holds on Ryu through them. A point a snapback sends off (13/34) is out of the eye's reckoning
from then on (`snappedFrom`): the eye holds on the other, as the trace has it while he flies off,
and no wall holds him. Over the second steps with a trace, the eye is within 3.2 dots across and
12.1 up on average; the larger gaps follow the scenes' own motion (a launch the scene doesn't
carry as high, a walk that goes further).

The renderers follow the eye: Duel.tsx, `sprites.scene` and `simulate.frame` move the view by the
eye's motion from frame 1, to the nearest dot (`viewShift`; a dumped scene carries it as
`shift`), so a scene whose eye holds still is drawn as the fixed view (`VIEW`) draws it, and a
fighter carried far across or high up stays on the screen as he does in the game.

Where a fighter can be is the stage's (camera.ts `STAGE`): the stage's ends (±1280 units) less
the eye's half screen (320) plus how far past the eye a fighter goes (`pl_wall_ck`, 285), −601 to
893 dots in the scene's frame. Within it the eye's walls hold each point (camera.ts `playWalls`,
the last pass of the explorer's scenes and the second steps): from frame 1 on, no more than 171
dots (285 units) from the eye of the frame before, and what he does after goes on from where the
wall held him. The eye is the scene's own, played again over the held places until the two agree;
a scene no wall stops is as it was. The walls keep the two points at most 342 dots apart (the
measured `apart` is 345.6); no other rule holds them apart.

## Traces

`tests/autotest/test_sim_trace.py` plays every cell exactly as `test_wakeup.py` does: the
knockdown, the setup, both options and the follow-up, with Ryu's assist team for the call cells.
It writes `build/sim/trace_<cell>.json`, with the clip's place and the rows of changed fields per
game frame.

```
WAKEUP_NOCP=1 python tools/autotest/run.py --file sim_trace --video
```

A Flycast clip shows each traced frame's state one frame later (`FOOTAGE_LAG`, which
`side_by_side` applies to the footage).

## Recorded scenes (`traced.ts`)

Magneto's pages in the wake-up explorer play each cell as Flycast played it, not as the rules below work it out. The
wake-up tests log every frame of every cell, and `tests/autotest/cast_scenes.py` turns the logs into
`docs/wakeup/magneto_<defender>.js` (about 170 KB a defender), which the page loads with the pair:

| Tests | Cells |
|---|---|
| `test_pair_trace.py` | the shared setups against every defender |
| `test_pair_own.py` | his own setups, and the shared ones after his air-combo slam against a roll |
| `test_pair_tag.py` | the Raw tag row (`tag_read.py` says what came of it, for every attacker) |
| `test_sim_trace.py`, `test_wakeup_tag.py` | Magneto against Ryu |

A fighter is a list of straight runs: an animation from one of its frames, going on or held, between two places.
Hit stops, shakes, pushes and the camera's eye are in them, so no contact rule runs over a recording. `traced.ts` works out two
things: the record each contact hits with (the spark's mark and the sound) and where the spark lands.

- **End:** 24 frames after the tested follow-up lands. Where a follow-up only tried and reached nothing, the frame before
  it. Otherwise frame 70, or 59 for the shimmy.
- **An "up, then a move" row** (`truelow.json`) ends 24 frames after the punish, or after the first thing that lands, however late (up to frame 330: a
  hyper's flash holds the hit back). It plays from recordings only.
- **Magneto's place before frame 0:** the harness puts both points in place on frame 0. Where his move has pushed him
  back by then (the EM Disruptor), the frames before are drawn from the place he is put in.
- **Magneto against Ryu:** a scene ends where the worked-out one does, and the second step goes on from the worked-out one, unless
  it is a recorded one (`ryusecond.ts`), which plays whole from its recording. The
  cr.HP's hit confirms stay worked out: their launcher combo isn't in the recording.
- **Effects:** the common animations (standing, jumping, dashing, guarding, hit, held, getting up) draw only the body's own
  layers. An effect a move makes over one of them, such as Hulk's Gamma Charge after-image over his stand, is that move's.
- **No recording:** the cell is worked out (`pairplay.ts`). The Raw tag row has recordings only.

`cast_measured.py` holds each cell's verdict against its recording and writes `cast_measured.json`: it confirms the verdict,
moves it to its own frame, or replaces it, and the page tags the cell as tested. A punish counts only if it hits the
defender inside his own move; `bait_punish.py` picks the shimmy's punish from a run with each of Magneto's normals. The "up, then a move" rows
take their verdict from the recording itself (`up_seen`), their punish from `up_punish.py`, and the other attackers' from
`up_measured.json`; `up_infer_check.ts` holds the cells worked out for the rest (`allchars.ts upCell`) against those: 803 of 838
the same, 17 different, 16 left open, 2 a frame or more apart. `traced_check.ts` checks that every
scene draws its fighters on every frame and has the contact its verdict names on that frame.

**With the assist called** (Magneto's, Sentinel's, Storm's and Iron Man's pages, every defender): `test_pair_call.py` plays every option but the raw tag with
A1 pressed in the get-up (`call_cells.ts` lists the cells, `call_tune.json` the spacings and presses that differ from the plain setup).
`call_measured.py` reads the verdicts from the traces into `call_measured.json`, `call_scenes.py` makes `docs/wakeup/<attacker>_<defender>_call.js`,
and `called.ts` puts both on the page. The first exchange decides a cell and what the assist did is said after it. A scene runs to
the end of the Corridor's block (84), or past the attacker's punish or a hyper's delayed landing. `call_check.py` compares them with the cells
without the call, and `traced_check.ts --call` checks their scenes. They play from recordings only.

## An attacker's matrix from his own knockdowns (`att_*`)

Magneto's and Sentinel's cells against every defender are played in Flycast from the knockdown itself, with nobody put in place:

1. `real_kd.py` holds the knockdown, the distance it leaves (`real_nat.json`) and the walk to the setup's spacing.
2. `att_tune.py` picks each defender's timing for the setups that need one, from `test_att_tune.py`'s runs, and writes
   `att_tune.json` and the page's `att_setups.json`. A setup that never reaches gets its tested reason instead.
3. `att_cells.ts` lists the cells, and `test_pair_att.py` plays them.
4. `att_measured.py --plans` works out who is ahead and from when. The second pass (`ATT_PASS=2`) plays that side's punish. The
   losing side guards from the moment his own move has started. `att_try.py` tries every normal, plain and out of a dash, where the first choice lands nothing.
5. `att_measured.py` writes the verdicts to `docs/wakeup/<attacker>_cells.js`, and `att_scenes.py` the recordings to
   `docs/wakeup/<attacker>_<defender>.js`. A punish play whose loser does something else than in the first pass is not used.

### Magneto's second step (`second_*`)

What Magneto goes on with after a setup hit or was blocked, for every defender, from the same knockdowns:

1. `second_plan.py states` groups the first step's recordings by what they leave (who is free when, how far apart, in the air or not).
2. `second_plan.py probe` and `tune` plan each follow-up at several timings, and `test_pair_second.py` plays them (`SEC_ROUND=<name>`
   reads `build/second/<name>.json`). `retune` and `low` plan more timings where a defender's combo does less than it should for
   his defense, and `keep <name>` takes over the ones that do more.
3. `second_plan.py matrix` plans the full set: the combos after a hit, both sides' choices after a block.
4. `second_scenes.py` reads the plays (`second_read.py`), solves the blocked states as Ryu's are, and writes
   `docs/wakeup/magneto_<defender>_2.js`, which `OwnSecond.tsx` shows. Ryu's page has `wakeup2.json`, and
   `ryusecond.ts` adds to it from his file, which keeps only what follows a hit: the two air combos into the slam, the snapback, and
   every follow-up of the "up, then a move" rows and of the cr.HP.

**The snapback** is a follow-up of its own, listed only where one combo runs through to its hit and the defender leaves the screen.
`second_call.py snap0` plans its routes on one hit of each kind, `snap0b` the slower ones where none of those works, `snap0h` the one by way
of Psylocke's blade after the cr.HP, and `snap0f` and `snap0g` give every other hit the route that works on its kind.

**With the assist called** (`second_call.py`, Captain Commando, or Ryu when Captain Commando defends) the same steps start from
`test_pair_call.py`'s recordings (`CALL_REAL=<attacker>`: from the real knockdown), and nothing is carried over from the plays without the call:

1. `states` groups them by what they leave. A third kind joins the hits and the blocks: the assist hits Magneto (`cor`).
2. `probe` and `probeb` play the combos, `snap`, `snapb`, `snapf` and `snapg` the snapbacks, `block` both sides' choices after a block, and
   `cor` and `cor2` the defender's own hit joined to the assist's and Magneto's cancel into Flight.
3. `double` finds each double snapback's route; `double1` and `double2` try other routes and timings where that missed. `launch` plays the route
   each one is shown with on into the relaunch (`test_pair_second.py` relaunch): the assist launched over and over to the KO. `launch1` has other
   heights and timings for a play that loses him. The page's scene shows the first two launchers, ends as the assist falls to the third and loops. The assist is never knocked down there: he leaves the stage off it.
4. `second_scenes.py --call` writes `docs/wakeup/magneto_<defender>_2_call.js`. `OwnSecond.tsx` and `ryusecond.ts` show it.

**Storm, Iron Man and Sentinel** (`second_any.py`, `SEC_ATT=<attacker>`) have what follows their hits, with the call and without. A blocked setup shows the first step only.

1. `second_plan.py states` and `second_call.py states` group their recordings the same way.
2. `lab` plays every follow-up each attacker's moves allow on a few defenders: chains into a launcher and an air chain, Psylocke, the snapback by
   every route, a special cancelled into a hyper, and links off a landing. `both` has Storm's routes that catch the assist too: a chain or a cancel a few
   frames later, and the snapback as both fall from Psylocke's blade. A follow-up is a list of stages, each with what the attacker waits for (the hit,
   being free, a height) and the presses that come then (`test_pair_second.py` do).
3. `next <round>` gives every other state the follow-ups that work on the most states of its setup, and goes on to others where those miss.
4. `relaunch <round> few` plays each double snapback on into the assist launched over and over, by every way in `ways()`: a dash into s.HK,
   cr.LK chained to it, the dash buffered with two punches through the snapback's recovery, and s.HK pressed again at a height or mashed.
   `relaunch <round> all:1:1` gives each state the way that wins most on its setup. Run it again for the next way on the states still without a KO.
   The assist lands about 47 frames after the snapback hits him and leaves about ten later. A launcher that catches him in the air sends him high enough to
   repeat, and one that catches him on the floor doesn't.
5. `second_scenes.py` writes `docs/wakeup/<attacker>_<defender>_2.js` and `_2_call.js`. Each follow-up carries its own words, taken from its recording
   (`said()`): only the moves that came out and hit in the combo are named, at the strength the game gave them. After s.LP a light kick is s.LK, and after
   cr.LK it is a medium.
6. `second_check.py [--call]` holds every follow-up on the page against its recording: the moves its words name, hit stun on every frame of the combo,
   the defender off the screen, the assist hit and launched to the KO, and each hit marked in the scene.

**What a hit comes to** (`best.ts`) is its kind, never its damage: a double snapback, a hit confirm, a snapback, or a hit nothing follows.
`second_read.py goes_on` calls a combo a hit confirm where one of its hits launches the defender, or the attacker is free while the defender is
still in its hit stun off the floor. For Storm, Iron Man and Sentinel being free in time isn't enough, because every follow-up of theirs is played out: a hit has to launch the defender high, or lift him with the attacker free while he is still up. A launch or a snapback that lands after the defender has recovered is not part of the combo. A double snapback leads only where `second_read.py after_launch` sees the assist stay
on the stage to his KO.

**Where a scene stops** (`decided.ts`): with the Guaranteed outcome setting off, on the moment that decides the cell and a short hold after it, before
anyone's next action. With it on, at the end of the follow-up. It is a cut in the playback of the same scene.

### How often a defender's option works with frame skip (`def_clock`)

Every other recording has the extra step off. This one plays at turbo, on each of the 8 places the clock can be in as the defender comes down from the
knockdown: the extra step's place in its 4 pictures, and the side that moves first. The defender presses on the same picture on all 8, as a player does.
The attacker's press is the one that lands his setup on that place, so a miss is the defender's.

1. `test_setup_clock.py` with `CLOCK_ROUND=nat PAIR_ATT=<attacker>` measures each get-up in steps, and `setup_clock.py nat` writes `clock_nat.json`.
   `CLOCK_ROUND=1` and `2` play the setups, and `setup_clock.py hands` writes the attacker's press for each place to `clock_hands.json`. Where no press
   gives the exact frame, a loose setup (the late low, the mistimed throw, the Psy-Blade after a dash) goes one frame later, never sooner.
2. `test_def_clock.py` with `CLOCK_ROUND=table` plays each timed option around the extra step. `def_clock.py table` reads when it comes out, and
   `def_clock.py timings` picks the press that is in time on the most places after each knockdown.
3. `def_clock.py cells`, then `CLOCK_ROUND=cells`, plays the cells the defender doesn't already lose: a timed option on the places where it is not in time,
   a mashed one (mash, push block, throw tech) on all 8. `def_clock.py rest`, then `CLOCK_ROUND=cells4`, plays the timed ones on
   the places where they are in time (a raw tag with one side moving first: the order never changed who wins in 2,236 pairs of plays). `def_clock.py again`, then `CLOCK_ROUND=cells2`, plays the mashed ones that fail with a second timing.
   `def_clock.py rehand`, then `CLOCK_ROUND=cells3`, replays the plays whose attacker's press in `clock_hands.json` is another one now.
4. `def_clock.py read --write` writes the places missed to `web/src/design/defclock.json`, which `clock.tsx` shows under an option's name and beside a picked cell, only where it isn't 0.

A cell fails on a place when the exchange ends worse for the defender than with the extra step off. The first hit, throw, tech or trade decides it, and
where none lands, the first block. An option that comes out sooner than planned is no failure. A play whose get-up is not on the pictures its clock gives
is thrown out. A cell that fails on a place where the attacker stands more than 20 units from where he stands with the extra step off gets no number:
that loss is his dash's or his jump's, not the option's (mostly Sentinel's dash-in setups). The matrix with the assist called is not measured.

## Any pair's scenes (`pairplay.ts`)

`pairscene.ts` plans a cell of the all-character matrix, and `pairplay.ts` plays it: held guards
(`holdback.ts`), contacts (`hitsim.ts`), measured and coded motion (`measured.ts`, `course.ts`),
launches, throws and later hits (`flight.ts`, `blow.ts`), push boxes and walls. `ownScene` does the same
for an attacker's own setups. Every cell has a scene, an attacker's own setups and shared ones alike.

What the game does, and where the rule is:

- **Frames of length 0** are skipped (`moves/model.ts dur`), and an animation ends on its first
  `CG_END` frame (`holdback.ts startOf`).
- **Acts show a frame on.** Groups 0, 1, 2, 3, 5 and 26 have moved a frame when they first show, points only
  (`SHOWN_ON`).
- **Guards take turns.** A held guard comes up on the attack's frame or the one after, by the parity
  of the game's frame counter (`seenLate`).
- **Air normals.** One that ends in the air falls on at 0.375 dots a frame each frame, after one
  frame at the jump's own gravity (`hitsim.ts normalFall`). The hit stop's jump-code frames bring its
  end sooner. One that met no one sinks 20 dots past the floor (`blow.ts SINK`).
- **Air recovery.** A punch pressed in 13/30 is an air normal (`Scene.airPress`): he then moves back no faster
  than `jump_limit_tbl` allows, and past the top falls at his super jump's gravity (`sjump_fall_tbl`).
- **Armour.** 6 frames more hit stop for the defender, a shake of 4 dots, then 5 frames of slide
  under what he is doing (`ARMOUR_WAIT`, `ARMOUR_SHAKE`, `ARMOUR_BACK`).
- **Later hits** are found by the boxes (`boxstep.ts`): none lands in the attacker's own hit stop, and
  a shot's hit stops only the victim (`Contact.shot`).
- **A trade** holds both for the longer hit stop, and a reversal is struck where its path has it
  by then, in the air if it has left the floor.
- **Follow-ups** (`follow.ts`). The attacker lets go of ← as his last guard stun ends, and walks once the guard's
  end has played. Where a reversal lands after frame 70 the scene runs on to the punish (`Cell.span`).
- **LP+HP held as a push block** gives Zangief his lariat, and SonSon and Silver Samurai their mashed
  specials out of the crouching HP (`TWO_PUNCH`).

`own_measured.json` (`tests/autotest/pair_own_measured.py`) holds the outcome Flycast gave each of
Magneto's own setups: it confirms the rules' verdict or replaces it, and the page tags it as tested.

**Checks.** `pair_trace_check.ts` compares scenes with the traces of `test_pair_trace.py` and
`test_pair_own.py`, frame by frame up to the test's own follow-up. Over Magneto against all 56
defenders (6,381 cells):

| Share of frames | Setup | Frame 1 to the contact | After the contact |
|---|---|---|---|
| Magneto's animation | 96.8% | 99.0% | 96.5% |
| Magneto's sprite | 85.6% | 89.3% | 93.0% |
| Defender's animation | 99.9% | 98.8% | 97.2% |
| Defender's sprite | 99.6% | 82.9% | 91.0% |

After the contact the places are 5 dots across and 2 up from the game's on average for Magneto, 4 and 1 for
the defender. `pair_scene_check.ts` checks that every scene draws both fighters on every frame.

**Known limits.**

- Of the later hits the boxes add, about 7% don't happen in the game. They are in multi-hit specials: Guile's flash
  kick, SonSon's and Silver Samurai's mashed specials, Captain America's and Spider-Man's reversals.
- Where the test's script moves a fighter after an even block, the scene doesn't follow it.

## Adding a character

The rules ask `web/src/design/profile.ts` for a character's values, by character number and
animation, not by name. It reads the game's tables where the game keeps a value, and a value
measured in Flycast (`measured_motion.json`) takes its place where there is one.

**Read from the game's data, for every character:**

- Animations, frame counts, hit and hurt boxes, push boxes (`docs/sprites/PLxx.js`,
  `hit_box_tbl`), and each attack's record: hit stop, reaction, slide step table, sound, spark
  (`MVC2_ANIM_RECS`, `hitsim.ts`).
- The hit stop's frames that play on (`cg_prm` bit 7), the shake, the slide, and who moves in a
  push (`pl_push`).
- Walking pace forwards and back (`walk_spd_tbl`; `walkPace`). Ryu's 4 and 3 dots a frame and
  Magneto's 3 and 2.5 are the table's, and the traces measure the same.
- Where an assist lands when called, by character and assist type (`change_in_ofs_tbl`;
  `calledIn`): Captain Commando's β 48 dots in front of his caller, Psylocke's α 80.
- Jump arcs (`jump_spd_tbl`; `profile.ts jumpHeight`).
- An act that waits on a marked frame for the ground, with its speeds and hits (`landWaitOf`). The
  Shoryukens of Ryu, Ken and Akuma are read from their acts' init code. The rise, the wait on the
  marked frame, the landing and the distance forward follow from those speeds (`landWaitFlight`,
  `engine.ts landWait`).
- The common animations (stand 0/0, walk 0/2 and 0/3, crouch 3/1, guard 5/0 and 5/4, jumps 1/x,
  dashes 2/x, reactions 13/x, held 16/0, get-up 17/0; `pairscene.ts GEN`), and the throw and air
  dash by name from the animation groups (`anim_groups.js`).

**Measured, a trace per character:**

- Paths of animations that carry their fighter: dashes, special moves, an assist's jump-in. Also
  air-hit reactions by attacker, move and defender, throws, and the push block's distances
  (`tools/measure_motion.py`, from `build/sim/trace_*.json`).
- The back jump held through a guard (`backJumpOf`; measured for Ryu only, other characters keep
  the plan's jump).
- How long the attacker takes to be free after his sweep (`wakeup_free.json`).

For a new pair:

1. Record the wake-up cells: `ALLCHARS_TRACE=1 ALLCHARS_TRACE_FROM=-1 ALLCHARS_TRACE_TO=72
   python tools/autotest/run.py --file wakeup_all -k "def <slug>: <d> vs <a>"`. Each result's
   `trace` holds both points' place and act a frame.
2. For the paths, `test_pair_trace.py` and `test_pair_own.py` trace a pair's cells to
   `build/sim/pairs`, and `tools/pair_motion.py` reads `pair_motion.json` from them: moves that carry
   their fighter, what they go on to, his throw, and a throw's fling.
3. `node build/sprite_plan.mjs DOCS pair '{"att":44,"def":39,"a":"meaty","d":"srk","tr":true}'`
   plays an any-pair scene (`pairscene.ts`) through the same rules (`playRules`, `playMeasured`,
   `playPush`). `M.load` on its output renders it.

**Still written for the current four** (Magneto, Ryu, Captain Commando, Psylocke):

- `engine.ts` and `second.ts` plan the explorer's options for Magneto against Ryu by hand. This
  covers the tri-jump's timings (`TJ_*`), the throws' walk-in push (`THR_PUSH`), the Psy-Blade's
  rise and fall (`PSY_*`), Flight, the Corridor's guard and launch, the stepping punch's step
  and second hit, the cancel's start, and the answers each side holds.
- Rules that name animations by the engine's names (`CAP_HURT`, the `ANIM` tables). Other pairs
  go through `pairscene.ts`, which names the common animations by number.
- The second step's measured runs, which exist for Magneto and Ryu only.

# Automated tests in Flycast

`tools/autotest/` builds the game with the features under test, boots it in
Flycast, plays scripted inputs and checks what the game's memory shows. The test
cases are in `tests/autotest/`.

```
python tools/autotest/run.py --flycast PATH\TO\flycast.exe   # the first time; the path is remembered
python tools/autotest/run.py                  # every test
python tools/autotest/run.py --priority       # the features that haven't been play-tested yet
python tools/autotest/run.py -k custom_combo  # tests whose feature or title contains this text
python tools/autotest/run.py --list           # list the tests without running anything
python tools/autotest/run.py -k x --realtime --linger 6   # watch them at normal speed
```

The results are printed as each run finishes. They are also written to
`build/autotest/report.md` and `report.json`. Each session's raw log is in
`build/autotest/session.log`.

## Regression suite

```
python tools/autotest/run.py --suite regression   # after any change: exit 1 if anything regressed
python tools/autotest/run.py --suite full         # the same plus frame data and the wake-up matrices (hours)
python tools/autotest/coverage.py                 # only rewrite tests/autotest/COVERAGE.md
```

`--suite regression` does three things:
1. **Coverage check** (`tools/autotest/coverage.py --check`, a few seconds). It
   rewrites `tests/autotest/COVERAGE.md`, the table of Marvelous Mayhem feature ×
   setting × character → tests. It fails on a gap: a Mayhem feature family with
   no test, a setting never tried at its default or at another value, or a
   character in its `REQUIRED` list (the ones a family treats differently) never
   tested on point. So a new feature can't land untested. The check reads the game's
   files, so a new worktree is given the main checkout's first. If it stops on an
   error, the suite's result names the error.
2. **Conflict checks.** For every pair of features that `!conflict` in
   `patches/features.txt`, the build must refuse the pair. It refuses before it
   writes anything.
3. **Tests.** It runs the base parity, Quick Start, Mayhem, Variable Cross, Custom Combo,
   punish and framework tests at the default `--jobs`, without the wake-up
   matrices or probes. It prints `suite regression: N tests (… PASS, … FAIL)`,
   lists every failure, and ends with `suite PASSED` (exit 0) or `suite FAILED`
   (exit 1).

`--suite` picks the test files itself, so it can't be combined with `--file`.
`-k`, `--jobs` and `--video` still apply. `--repeat 2` runs the tests a second
time and fails on any difference in a result or a measured value between the runs.
Tests must be deterministic, so a regression test shows 0 differences.
`tools/autotest/compare.py A/report.json B/report.json` compares any two reports.

### The per-character sweep

```
python tools/autotest/run.py --suite chars --jobs 3
```

This suite runs one short smoke test for every per-character Mayhem feature id:
`magic_rom.<char>`, `air_dash.<char>`, `parry.<char>` and so on, about 900 of
them. `tests/autotest/test_chars_sweep.py` generates the tests from
`patches/features.txt`, the same table `coverage.py` reads, so a new character or
per-character feature is covered without an edit, as long as its family has a
check in that file's `FAMILY` table.

Each test builds the one id, puts the character on point (side 2 for parry and
armor), and checks that the feature visibly does its thing. For example, the air
dash's direction and speed, the second jump, or the bar spent and the timer for
Speed-Up. It takes about 3 seconds a test. The sweep is not part of
`--suite regression`.

## Sparring with Dhalsim's counters

`tools/autotest/spar.py` opens Flycast on the screen for a person to play Dhalsim
while a Lua script (`dhalsim_spar.lua`) plays Ryu on side 2. Ryu attacks into each
counter Dhalsim starts with what that counter catches (`--wrong`: with what it
doesn't), or on his own every few seconds (`--drill`). Each attack and whether it was
countered are printed as they happen. Build the disc first, then:

```
python tools/mvc2.py build quick_start quick_training dhalsim_counter quick_start.p1=dhalsim+ken+akuma quick_start.p2=ryu+ken+akuma
python tools/autotest/spar.py build                 # Ryu attacks into each counter
python tools/autotest/spar.py build --drill all     # Ryu attacks on his own, each kind in turn
python tools/autotest/spar.py build --selftest --stop-after 60   # the script plays both sides
```

It doesn't take the autotest lock, so don't start it while a test run is going. Its
sandbox is `spar/flycast/` in the disc folder (`build/spar/flycast/` for `build`).

## A sparring partner that knocks you down

`tools/autotest/knockdown_spar.py` opens Flycast on the screen for a person to play side 1
while a Lua script (`knockdown_spar.lua`) plays side 2's point. Every few seconds (`--gap`,
3 by default), with both points free on the ground, side 2 steps into range and trips
(crouching HK) or throws (forward + HP), in turn if both are given to `--moves`. Each of
side 1's get-ups is printed with its animation (17/0 in place, 17/1 the short roll, 17/2
the long one, 17/3 the back roll), the button that picked a roll and its length in screen
frames. A trip always ends in 17/0. Roll out of a throw with back, down-back or down and a
button. Build the disc first, then:

```
python tools/mvc2.py build quick_start quick_training quick_rise quick_start.p1=anakaris+sakura+morrigan quick_start.p2=ryu+ryu+ryu
python tools/autotest/knockdown_spar.py build --moves throw
```

Like `spar.py`, it doesn't take the autotest lock, and its sandbox is `spar/flycast/` in
the disc folder.

## Parry practice

`tools/autotest/parry_demo.py` builds a disc with Parry and opens Flycast on the screen. It loops a scripted
scene: Ryu parries every hit of a hyper, then punishes. With `--practice` you play side 1 instead. Every few
seconds Ken taunts, then does Shoryu Reppa, and each round says how many hits you parried and how early or late
the tap that missed was.

```
python tools/autotest/parry_demo.py iron_man          # Ryu parries Iron Man's Proton Cannon
python tools/autotest/parry_demo.py ken               # Ryu parries Ken's Shoryu Reppa
python tools/autotest/parry_demo.py ken --practice    # you parry it
python tools/autotest/parry_demo.py team --practice   # against Sentinel, Ryu and Chun-Li: snap in the one you want
```

It doesn't take the autotest lock either. The disc and its sandbox are in `build/parry_demo/`.

## How it works

1. **Group the tests.** Tests that need the same build (the same features and the
   same six characters) share one session.
2. **Build.** `build.py` runs `mvc2.py build` with the session's features plus
   `quick_start` (which boots straight into Training with both sides played by
   people). The disc goes to `build/autotest/disc/`, so the `build/` you play is
   never touched. A build takes about 10 s.
3. **Boot.** `flycast.py` keeps a copy of Flycast in `build/autotest/flycast/`
   with an `emu.cfg` of its own:
   - its own VMU folder, holding a copy of your save for the game;
   - sound muted; no Discord, no boxart;
   - your keyboard and pads routed to port D, which has nothing plugged in.

   It writes `session.lua`, which is the session's plan followed by
   `runner.lua`, and starts Flycast with the disc.
4. **Play.** `runner.lua` runs on Flycast's Lua vblank callback, once a screen
   frame:
   - It waits for the round to go live: round phase 4 at `0x8C2895F0`, and both
     points' `+0x004` = 1.
   - It lets the round's first 48 frames pass: they refuse every throw (bit 8 of
     `0x8C2895F1`), so a state saved in them would too.
   - It runs each test's steps in turn: inputs (`flycast.input`, ports 1 and 2),
     waits, memory pokes, snapshots, and watches (a value logged each frame it
     changes).
   - Once the round is live it saves a state in RAM (Flycast's quick save,
     F5 in the sandbox). Before every test after the first it loads it again
     (F8), so each test starts from the same frame: positions, camera, health,
     meter, timers, everything. Lua can't call Flycast's save or load (see
     Limits), so the runner writes `REQ n save|load` to `results.txt`;
     `flycast.py` sends the key to the window and answers in `ack.txt`. If the
     load doesn't come back, the runner falls back to its own reset: full
     health, start positions held for a second, camera and screen edges
     (`0x8C26A524` and copies, `0x8C26A5A0` / `0x8C26A5A4`), gauge, Speed-Up's
     timer and Custom Combo's state.
5. **Check.** `run.py` reads `results.txt` and runs each test's checks. It runs
   them only after every session has finished, and runs the tests on the
   original game (`original:` / `without ...:`) first, so a test can compare
   itself with the same inputs on a build without the feature.

Why Flycast's Lua and not the alternatives:
- It is synchronised to the game's frames, so inputs land on exact frames and
  reads come from the same frame.
- It doesn't take over the OS mouse and keyboard.
- Flycast's GDB server can't inject input.
- Reading memory from outside (`tools/flymem.py`) isn't frame-exact.

Limits:
- Flycast can't save a state from inside the Lua callback: it fails with
  "Resource deadlock avoided" and the emulator stops. The save and load are
  hotkeys instead (above). Tests that change the teams (Variable Cross, TAC, a
  snapback) still get a boot of their own (`isolate=True`).
- The boot is fast-forwarded: Flycast's fast-forward is a hotkey Lua can't reach,
  so `flycast.py` maps it to Tab in the sandbox and sends Tab to the Flycast window
  (a window message, not OS input; it works with the window in the background),
  with frame skip on (`ta.skip = 3`, drawing only). The fight is live about 5 s
  after launch instead of 20. The runner then waits (`FFWAIT`) until the speed is
  back to normal and drawing every frame before the first test.
  `--no-fast-boot` turns this off.
- **Parallel sessions.** `--jobs N` (default 3) plays N sessions at once, each in
  a Flycast, folder and disc of its own (`build/autotest/`, then `job2/`, `job3/`;
  a new job copies the disc once, 1.2 GB). Builds still go one at a time, behind
  `build/autotest_build.lock`, because a build writes the generated patches into
  `patches/`; that lock holds across run.py processes too. Anything else that
  regenerates `patches/` (`tools/mvc2.py check`, `tools/patch_notes.py`) should
  run under it while tests may be running, or a run's build can find a patch
  missing: `python tools/autotest/locked.py python tools/mvc2.py check`. Hotkeys go to each
  Flycast's own windows, so the instances don't disturb each other. 16 tests in
  8 sessions: 95 s on 1 job, 43 s on 3.
- **Flycast slots (`slots.py`).** Any number of runs can go at once, from any checkout:
  each Flycast waits for one of the PC's slots (3 by default) and gives it back when it
  closes. The pool is `build/flycast_slots/` in the main checkout, which every worktree
  finds through git. A free slot goes to the waiting run with the fewest Flycasts
  going, then to the one that has waited longest, so a clip doesn't sit behind an
  hour of tests. `python tools/autotest/slots.py` lists who is running and who is
  waiting, and `--set N` changes how many run at once. Each slot is an OS file lock: a
  run that dies gives its slots back. Runs in the same checkout share
  `build/autotest/`, so they go one after another (`build/autotest_run.lock`): give
  each session a worktree of its own. `--dry` and `--list` don't wait. A new worktree's
  first run links the disc and the game's files in from the main checkout, and uses its
  Flycast path.
- **Filming (`film.py`).** The one command for a finished clip:
  `python tools/autotest/film.py kos -k "struck before rogue" --out DIR`, or
  `film.film('kos', k=['rogue'], out=DIR)` from Python. It films the tests at 1280x960,
  records their sound, checks both and lists each clip with anything wrong with it. It is
  `run.py --video --sound --height 960` underneath.
  - **Drafts.** `--draft` (or `height=film.DRAFT`) films at 640x480, which is quicker. The
    frames and the sound are the same, so slides and timings made with a draft clip still fit
    when it is filmed again at full size. `film.py --drafts DIR` lists the clips in a folder
    that are still drafts, and its exit code is 1 if there are any: run it before a final render.
- **Filming a sample.** The wake-up matrix files (`wakeup`, `wakeup_hit`,
  `wakeup_cancel`) run unfilmed by default, then film a stable 2% of their tests
  (`--video-sample PCT`, chosen by a hash of the test id, so the same ones each run)
  plus any `--film TEXT` tests in a second pass, `report_video.json`. `--video`
  films every test; `--video-sample 0` films none. `--ids FILE` runs exactly the test
  ids in a JSON list.
- **How many at once (`--jobs`, default 3).** `tools/autotest/perf.py` times the
  base suite (75 tests, 37 sessions) at each level, on a warm boot cache with
  nothing else running. On an 8-core / 16-thread machine with an integrated GPU:

  | jobs | wall (s) | tests/min | longest session (s) | CPU mean / max % | Flycast memory (MB) |
  |---|---|---|---|---|---|
  | 1 | 189-200 | 23 | 13 | 16-19 / 25-39 | 280 |
  | 2 | 133 | 34 | 14 | 24 / 48 | 540 |
  | 3 | 75 | 60 | 14 | 36 / 48 | 755 |
  | 4 | 114 | 39 | 58 | 29 / 58 | 1010 |
  | 6 | 61, 87, 108 | 42-74 | 54 | 34-54 / 72-81 | 1430 |
  | 8 | 85 | 53 | 56 | 43 / 86 | 1860 |

  Past 3, a session takes up to 4 times as long (probably the integrated GPU, which
  every Flycast draws on, fast-forwarding), and throughput stops rising and varies
  from run to run. About 1 Flycast launch in 100 stalls for about 33 s before its
  Lua starts. Every level gives the same results, detail for detail.

  So: 3 for one run on its own. When several sessions share the machine, keep the
  total across them at about 3-4 Flycasts.
- **Boot cache (on by default; `--no-boot-cache` turns it off).** A session's first
  boot of a build keeps the fight's start in `build/autotest/bootcache/<sources>/<build>.state`
  (Flycast's disk state, about 7 MB). The build key covers the features and the
  characters, and `<sources>` is a digest of `patches/`, the build tools, the game
  files and `runner.lua` (which picks the frame it is saved on). A later session of
  the same build loads that state from Flycast's disk slot instead of booting: the fight is ready in about 1.6 s instead of 6. If it isn't
  ready within 2 s of the load, the session boots as usual. If the fight never starts,
  the state is deleted and the session boots again. Folders for older sources are
  deleted at the start of a run. Tests that need the round intro (`preround`) always
  boot.

  The cache also makes runs repeatable. Two fresh boots don't start the tests on the
  same game frame: the wait for fast-forward to end is wall-clock, so a few idle
  frames more or less run first, enough to flip results that sit on a 1-frame
  boundary (Colossus's delay 0, Sentinel's laser counts). So every session of a
  build, the one that saved the cache included, goes back to the cached frame just
  before the tests' start state, and the session's first test starts on that frame
  without loading it again. The tests start from that disk state, and checkpoints
  go in Flycast's memory slot. The disk state is used for starts because a memory
  save lands whenever Flycast reads the key, a few idle frames later or sooner
  from run to run.

  The base suite (75 tests, `--jobs 3`) takes about 1.6 min from the cache and
  about 4.6 min without it. A session reaches the fight in about 1.6 s from the
  cache, 6.4 s from a boot.
- **Pictures come from Flycast's renderer.** Every screenshot (`s.shot`) and every
  video frame is Flycast's own screenshot: its `btn_screenshot`, bound to F10 in
  the sandbox's key map. It reads the emulator's last rendered frame, so the picture
  is the game's 640x480 frame without the overlay or the fast-forward ">>", and it
  doesn't depend on the desktop: it works on the hidden desktop (the default) and
  with the window parked or minimized (`AUTOTEST_WINDOW=off` / `=min`). Capture
  while the PC is locked is untested.
  - **Where Flycast saves it.** In the Screenshots folder of the Windows profile it
    runs in, as `Flycast-<date> <time>.png` (to the second). Each sandbox runs with a
    profile folder of its own (`USERPROFILE` = `<sandbox>/home`), so no Flycast sees
    another's pictures, any number film side by side, and nothing goes in the user's
    Screenshots. A sandbox checks that Windows gives it that folder before it starts.
  - **Frames that save late.** On a few frames (about 1 in 60, the same frames on
    every run) Flycast's window thread is itself waiting for the held frame. Its
    screenshot, and a window capture too, come only once the frame is let go. That
    late file is the held frame's own picture: it differs from both neighbours, and
    in clips no frame repeats. The capture releases the frame and waits for that file
    (about 0.75 s).
  - **Saved in the background.** The game is held only until Flycast's PNG is whole and out of
    its folder. Turning it into the clip's JPEG and checking it happens on other threads
    while the game plays on (`Sandbox._keep`), and the session waits for the last of them before its
    clip is made. The frame stays held 5 ms longer (40 around a late picture) for Flycast's window
    thread to get back to waiting: with no pause, runs of 4 and 6 late pictures came up.
  - **A whole clip of late pictures.** Now and then (3 of about 22 runs of one clip) every picture from the
    second on comes late, and the clip takes about 4 times as long. The pictures are right. What starts it
    isn't known: it isn't the pause or fast-forward. After three late ones in a row the frame is held
    0.25 s for each instead of 0.6.
  - A late picture is waited for on the spot, so that it can't be taken for the
    next frame's.
  - `AUTOTEST_CAPTURE=window` uses the window's picture instead (PrintWindow, which
    needs the desktop and includes the overlay).
- **Every picture is checked** (`captures.jsonl` in the sandbox, then report.json's
  `captures` per test):
  - how it was taken;
  - whether the PC was locked at that moment (the input desktop isn't the user's,
    OpenInputDesktop);
  - whether it looks like a game frame. Black or one flat colour is rejected; a
    window capture is also rejected as smeared when its edge energy (Pillow
    FIND_EDGES mean at 320x240) is under 15. Game frames on the test stage measure
    24-29, and a frame drawn at a quarter size and stretched back measures 13. A
    half-size smear (23) isn't caught.

  A test with a rejected picture gets `needs_recapture: true` and goes into
  `build/autotest/recapture.json`. Its checks read game memory, so its pass or fail
  stands. `--recapture` runs only those tests again and merges them into
  report.json. `--recapture-on-unlock` waits, if the PC is locked at the end of a
  run with rejected pictures, until it's unlocked (up to 12 h), then recaptures.
- **Video (`--video`).** Every test is filmed frame by frame, one picture a
  vblank, with the emulator held while each is saved:
  - From its first step, after loading the fight's start state, so a test's clip
    on the original game and on the fix starts on the same game frame.
  - Or from its checkpoint, when it resumes there.
  - Or between `s.clip_start()` and `s.clip_stop()`, if the test has them.

  ffmpeg makes `build/autotest/clips/<feature>/<test>/original.mp4` and `fixed.mp4`
  (60 frames a second), then `side_by_side.mp4` (original left, fix right; the
  shorter holds its last frame) and `clip.json`:
  - the feature and the test;
  - each side's result, detail, clip, `start_vbl` and frames;
  - each `s.shot` label's 0-based frame index on each side.

  report.json's `clip` per test gives `path`, `fps`, `start_vbl`, `state_vbl`,
  `start_gframe`, `frames` and `shots`. Frame k of a clip (1-based) is the picture
  taken at vblank `start_vbl + k - 1`. A picture shows the game one vblank behind
  its own vblank, as the game had finished it, so frame k shows the state that the
  watch rows and marks log at `state_vbl + k - 1` (`state_vbl = start_vbl - 1`).
  For example, Ryu's y reaches 0 at vblank start+24 and first shows on the floor at
  0-based frame 25. `s.shot` pictures lag the same way. The game itself sometimes
  draws a pose for one frame that looks out of place (Ryu standing for one frame
  in the middle of a fall, with the rest of the scene carrying on), so check a
  frame against its neighbours before calling it a capture fault. A missing
  frame repeats the one before, so frame k stays frame k. About 80 ms a frame at 640x480
  and 160 at 1280x960 (a 200-frame test takes about 16 s, or 32), up to 1500 frames a test. Example:
  `python tools/autotest/run.py --file base -k wavedash --video`.
- **Sound (`--sound`, `sound.py`).** The pictures are taken with the emulator held, so a
  clip has no sound of its own. With `--sound` each filmed session is played once more at
  normal speed with no pictures, and that Flycast's sound alone is recorded (WASAPI
  process loopback), so other windows and other runs don't get into it. `sound.mp4` is the
  clip with that stretch under it. A Flycast's sound runs 60 to 270 ms late, a different
  time on every start, so each take measures its own delay: the sound chip is muted up to
  the clip's first frame and after its last, so the recording begins one delay after the
  first frame and is as long as the clip. That length is the check. On a busy PC the sound
  can slip: from some point in the clip on it plays 23 ms later, or a few times that, and is
  that much longer than the clip's frames. That is Flycast running out of sound for a moment: it
  plays one or more blocks of silence (11.6 ms each) and the rest comes after them, with nothing lost.
  A clean take is within 2 ms of the clip's length. In one more than 6 ms long the holes are looked
  for: up to three that add up to the whole slip are cut out, and the sound is back in time. Any other is
  recorded again, five times at most. A clip whose first or last frames
  are quiet is shorter in every take: it passes once two takes agree. A clip that starts on a
  state load is heard one frame early, as the load brings the volume back: the runner notes
  that (`.early`) and the frame is left out.
  Without `--video` it records the sound of clips already filmed.
- **Turbo.** The tests run fast-forwarded too (about 300 screen frames a second,
  5 times real time): the Lua callback still runs once an emulated frame, so
  inputs and reads are frame-exact all the same; only the drawing skips frames.
  `--realtime` plays them at normal speed, to watch. Flycast draws 1 frame in 9
  (frame skip 8; `AUTOTEST_SKIP` and, for the boot, `AUTOTEST_BOOT_SKIP` change
  it): against skip 3 that boots about 1 s sooner and plays tests 10-20% faster.
  More skip gains nothing: the emulation itself is the limit. Screenshots and checkpoint
  saves turn frame skip off around themselves and hold the emulator inside the
  callback until `flycast.py` has acted, so a screenshot is the frame of its step
  and a checkpoint is saved 1 frame after its step (measured, turbo or not).
- **The game's own turbo.** At the default speed the game runs two logic frames on
  one pad reading every 4th screen frame (`vs_sys_work.speed_rate` = 4 at
  `0x8C289620`, `speed_cnt` counting down at `0x8C289621`; s_play.c `play_move`),
  so a 1-frame input can count for 2 game frames. The runner logs both at the
  start of each session. A state load restores them, so tests from one state see
  the same doubled frames; `s.sync_speed()` waits for the frame after a doubled
  one, to line inputs up with them. Watches sample once a screen frame.
- **Flycast runs on a desktop you never see.** Windows can hold more than one
  desktop in your session, and only one is ever on screen. Each Flycast starts on a
  desktop of its own, `mvc2-autotest`, created by `tools/autotest/hidden_desktop.py`
  (`STARTUPINFO.lpDesktop`). Its window never appears or flashes on your screen and
  can't take the focus, and nothing needs to be moved or parked.
  - It runs exactly as on screen, with the same timings: the renderer draws, Lua
    and the hotkeys work, fast-forward reaches it, and both kinds of pictures work.
  - Window messages don't cross desktops. The window lookups, hotkeys and window
    pictures run on one thread that has joined that desktop. There, Flycast's
    process also has Windows' input-indicator windows, so the game's window is
    found by its class, `SDL_app`.
  - `AUTOTEST_WINDOW=show` puts Flycast back on your screen, behind your other
    windows, to watch or debug.
  - `=off` opens it on your desktop and parks it with its top-left pixel in the
    bottom-right corner, behind everything (it shows at mid-screen for a moment
    as it launches), and `=min` keeps it minimized.
- **Where a session's time goes** (printed per session: seconds from launch to the
  window, the Lua runner, the live fight and DONE): Flycast starts in about 1 s;
  the boot is the disc's SEGA licence screen (drawn by its IP.BIN boot code), the
  memory card load, the game loading, the VS screen and the round intro, about
  3.7 s fast-forwarded; then the tests. `--boot-shots` saves the window every 0.1 s
  until the fight is live (`<job>/boot/`).
- A session that stops logging for 150 s is stopped and reported as an error. A
  session whose fight never starts is booted once more.

## Writing a test

```python
from dsl import test, manual

@test('feature_id', 'what it should do', features=['feature_id'], p1='ryu+ken+akuma', p2='ryu+ken+akuma')
def _(s):
    s.meter(0, bars=3)                        # side 1: 3 bars, infinite gauge off
    s.close_in(80)                            # walk side 1 in, as far as the push boxes let it
    s.watch('w', hp=s.pt[1].health, act=s.pt[0].act)
    s.p1.motion('236', 'LP')                  # numpad, relative to facing; LP HP LK HK A1 A2
    s.wait(60)
    s.unwatch('w')
    s.check('hit', lambda r: r.ge(len(r.drops('w', 'hp')), 1, 'hits'))
```

- **Inputs.** `s.p1` / `s.p2` are the pads. Directions are numpad (6 = forward,
  4 = back), relative to facing:
  - `seq([(dir, [buttons], vblanks), ...])` plays a sequence.
  - `motion('236', 'LP')` plays a command.
  - `press(...)`, `jump()` and `dash()` are shorthands.
  - `hold(d, *buttons)` holds until `release()`. 6 and 4 stay as the point faced
    when the hold began, even after the other side crosses over. This is on
    purpose: it tests what a fixed direction does against a cross-up.
  - `hold(d, *buttons, track=True)` reads both points' x on every frame instead:
    6 is toward the other point and 4 away from it, switching the frame they
    cross.
  - `guard('crouch' | 'stand', track=True)` guards as a player would: ↙ or ←,
    away from the opponent, so a cross-over is blocked (`track=False` is a plain
    `hold(1)` or `hold(4)`).
  - A `seq` that runs while a tracked hold is on uses its own directions, set by
    facing.
  - Measured on Akuma's walk-in throw against Ryu's forward jump: Ryu lands
    behind Akuma and walks in with cr.LK. A plain held ↙ is hit; a tracked one
    blocks it.
- **Characters.** `s.pt[side]` is a side's current point; `s.c[slot]` is a fixed
  character struct (slot = member × 2 + side). Their fields come from
  `dsl.FIELDS` (`health`, `act`, `x`, `y`, `stun`, `fly` ...), or use
  `.field(offset, type)`.
- **Values.** `s.bars(side)` and `s.fill(side)` are the meter; `s.sym('piece')`
  is a piece's address in this build.
- **Checks.** A check gets the results `r`: snapshots as `r['snap.key']`, plus
  `r.values`, `r.drops`, `r.peaks`, `r.first`, `r.marks`. Compare with
  `r.eq/ge/le/between/true`, which record what was expected and what was seen.
- **Manual tests.** `manual(feature, title, reason)` lists a test that can't be
  automated yet, with the reason.
- **Checkpoints.** `s.checkpoint()` saves the game at that step, once a session:
  the first test to reach it saves a state (in whichever slot doesn't hold the
  fight's start: the memory slot when the boot cache supplies the start on disk,
  else the disk slot, F6/F7 in the sandbox) and loads it straight
  back. Every later test whose steps up to it are the same (the same set-up
  function, the same arguments) loads it instead of playing them: a knockdown set
  up once for a whole page of wake-up tests, say. run.py runs those tests one
  after another. Watches, pins and held directions from before it are set up
  again, and watch rows start from the checkpoint in every test. Snaps and marks
  can't come before it. Flycast saves it 1 frame after the step (the key goes
  through the window; the emulator is held until it is sent). Every test that loads it, the saving one included, carries on from that
  frame, so timing after a checkpoint is the same in all of them.
  `s.checkpoint(name, keep=True, settle=N)` is the kind that skips further into a
  test. keep: every test sharing it also gets what the saving test logged before it
  (watch rows of the game frames before the saved one, marks, notes), moved onto its
  own screen frames, so its log runs from its first frame as if it had played them;
  marks may come before it. settle: every test, the saving one too, carries on from
  the game frame N after the step, so the save's landing frame doesn't move what
  follows; nothing may play on either port there (a running sequence skips the
  checkpoint: the test plays on whole) and a test without it waits the same N frames.
  A test may have two checkpoints (a knockdown, then a later one): one that loads
  skips to the last of its own that is saved. The second-layer wake-up tests
  (`test_wakeup2.play`) put one just before both sides' second choices, a state's
  tests sharing it: their verdicts and every watched value on every frame are the same
  as when each test plays whole, and a state runs about a fifth faster. A filmed run
  (`--video`) plays every test whole, and `AUTOTEST_DECISION_CP=0` turns it off.
- **Screenshots.** `s.shot('label')` saves a picture of the game window to
  `build/autotest/shots/`: the emulator is held on that frame until it is taken
  (PrintWindow draws the window even under others). For a test that also runs on the original game, the report
  links a side-by-side picture per test in `shots/pairs/`: the original game's
  screenshot on the left, the fix's on the right, one row per label. Every test
  of a fix should take shots where the difference can be seen, so a person can
  check the result, not only the memory values.
- **The original game.** `original=True` runs the test a second time on a build
  without the feature under test (other features it lists stay, Flight for a
  Flight option, say). The copy is titled `original: ...` (or `without
  feature: ...`) and runs with `s.original` true. A test of a fix checks that
  the bug shows there, and that it is gone on the fixed build; a test of a new
  feature checks that the inputs do something else without it. A check that
  would pass on both builds proves nothing. Values measured on the original can
  be kept in a module dict for the fixed build's checks: those run later.
- **Choosing the follow-up at run time.** `s.punish(pad, candidates, left=None,
  fallback=None, dist=None, name='choice', lag=0)` picks a move on the frame the
  step runs and starts its input on that same frame.
  - **A candidate** is `{'name', 'seq', 'startup', 'reach', 'beats', 'approach'}`:
    - `seq` is its inputs, `[(dir, [buttons], vblanks)]`. Mash them (press every
      other frame, as `test_wakeup.py` does) so the first frame the move can start
      takes it.
    - `reach` is a distance in the units of `dist` (default `s.dist()`, the two
      points, in game units; convert dots yourself). It is one number, or
      `{'stand', 'crouch', 'air'}`: how far the move reaches into the other side's
      hurt box in that stance. A stance left out is one the move misses
      (Magneto's s.LP passes over a crouching Ryu).
    - `beats` is the guards it gets through: `['stand']` for a low, `['crouch']`
      for an overhead, `['stand', 'crouch']` for a throw, `['any']`. The default
      is none, a mid.
    - `approach` is none, `{'kind': 'dash', 'seq', 'frames', 'dist'}` (its inputs,
      the frames from its first input to the move's first press, the distance it
      covers by then), or `{'kind': 'walk', 'speed', 'timeout'}`. A walk holds
      toward the other point (tracked, as `hold(track=True)`) until the move
      reaches, then plays the move. A point that has just landed over the other
      side still faces the old way for a few frames, so forward as faced would
      walk it away.
  - **The runner reads**, on that frame:
    - the distance;
    - whether the other side is guarding (action 0x12) and its stance (`+0x1F9`:
      0 standing, 1 crouching, 2 in the air; measured by the calibration test in
      `test_punish.py`);
    - `left`, if given: a Lua expression for the frames from this one to the
      other side's first free frame. With none there is no deadline, which suits
      a guard held in one stance. Expressions can read `VBL()` (this screen
      frame) and `MARKS.<name>` (the screen frame of an earlier `s.mark`).
  - **A candidate fits** when its reach for that stance covers the distance
    (plus a dash's distance; a walk closes any gap at its speed), it beats the
    guard (anything does against a side that isn't guarding), and it is active in
    time: `lag + approach frames + startup <= left`. `lag` is the frames a press
    takes to reach the game (2 with the game's turbo off). A press that reaches the
    game on frame P starts a move that is active from P + startup - 1.
  - **The pick** is the soonest active, then one with no approach, then the
    longer reach. If none fits, the steps that `fallback(s)` adds run instead.
  - **Results**: `r['choice.index']` (1-based, 0 = the fallback), `.dist`,
    `.left`, `.guard` (`none`, `stand`, `crouch`, `air`) and `.frames` (the pick's
    frames to its first active frame). The log has a note with every candidate's
    verdict: "fits, active in 3", "blocked by a standing guard", "reach 156.7 <
    194.5", "no reach on a crouching target".
  - **When to call it.** Run it `lag` frames before the first frame the gainer can
    start a move, or earlier with a mashed `seq`. After a block that is the frame
    after his guard timer reads 0: on that frame he can guard, but a press doesn't
    start a move (Magneto's guard timer reads 0 on 71, and his s.LP starts on
    72). So wait with an `s.until` on the guard timer reaching `lag - 1`.
  - **Reach the pose it will hit.** Ryu's arm stays out through the →+HP's
    recovery (hurt front 97 dots, against 30 standing), which is why Magneto's
    s.LP hits him from 264 units.
  - **Proof, `tests/autotest/test_punish.py`.** Magneto vs Ryu, with Magneto's
    five normals from the disc data, each low also offered with a dash and a
    walk:
    - **Tech vs bait:** s.LP chosen on frame 70, hits on 74 (s.HP would be
      active on 77, Ryu's free frame).
    - **Standing guard vs the tri-jump in front:** cr.LK, hits on 15; the mids
      are "blocked by a standing guard".
    - **Guarding the cross-up:** cr.LK, hits on 19.
    - **Standing guard vs Psylocke:** cr.LK after a dash from 268 units, hits on
      28.
    - **Jab mash vs bait:** cr.LP, no dash, chosen for Magneto's first attack
      frame (27), hits on 30. It beats the
      hand-written dash and cr.LK (35) by 5 frames: Ryu crouches as he mashes,
      and the cr.LP reaches a crouching Ryu from 222 units.

    Each one also checks the damage and that Magneto isn't hit back.
    `test_framework.py` checks the choice and the fallback.
- **Options.** A generated feature's settings go in `features` as
  `'feature.key=value'`. Use `isolate=True` for a test that changes the teams,
  and `preround=True` to hold forward through the round intro (`PRE_MOVE`) and the
  first 60 frames after it (`LIVE_MOVE1` and `LIVE_MOVE2`: the frame each side first
  steps, counted from the frame the round goes live).

Useful game facts the tests rely on (from the calibration and traces):
- **Pad.** X = LP, Y = HP, A = LK, B = HK; the triggers (axes 5 and 6) are A1 and A2.
- **Actions.** 0 stand, 1 walk/crouch, 3 jump, 0x0A forward dash, 0x0E super jump,
  0x12 guard, 0x14 normal, 0x15 special, 0x18 flight, 0x1A air dash, 0x1C tag,
  0x1D hyper.
- **Push boxes.** Two Ryus can't get closer than 80 apart.
- **Ryu damage.** His standing HP does 13 to a 100%-stamina character.
- **Partners.** A partner is in play while its struct's `+0x000` (`be`) is 1. An
  assist's goes back to 0 about 160 screen frames after the call. `+0x12C` stays
  1 even off screen.

# Where the simulation's answers come from

This file covers the wake-up explorer (`web/src/design/`) and its simulation API (`tools/simulate.py`). For each part it lists what the answer comes from now, and which game table or decompiled function should give it instead. The goal is a simulation that works its answers out from the game's own data and code. The Flycast traces then serve only as the check.

**Sources**

- **Game data:** the per-character files (`PLxx_DAT.BIN`), read by `tools/sprite_dump.py`, `tools/move_list.py` and `web/src/moves/model.ts`.
  - Section 3: hold positions (`catch_pos_tbl`).
  - Section 5: animation frames.
  - Sections 6 and 7: boxes.
  - Section 8: hit records.
- **Shared tables:** in `1ST_READ.BIN`. The decompilation's `symbols_dc.txt` gives their Dreamcast addresses.
- **Decompiled code:** the NAOMI decompilation, `gibletto/mvc2-naomi-dc` (`src/pl_*.c`, `hit.c`, `scr.c`, `s_plXX.c`).

**Confidence:** *found* means the function or table was read and holds the value. *likely* means the function exists but the number wasn't traced to it.

**Effort:** S is a constant or small function, M is a routine to port, L is a structural change.

## Already from the game

| Part | Source |
|---|---|
| Animation frames: length, sprite, chaining, pre-jump flag, attack flag, hold index | Section 5 (`model.ts`) |
| Attack, hurt, throw and push boxes per frame | Sections 6 and 7; `pl_data.h` `PUSH_BOX` |
| Hit records: hit stop, damage kind, power, vector, mark, sound, guard time, `FLY_SCREEN` | Section 8 (`HIT_DATA`) |
| Which animations a thrower's grips put the victim in (the list only, not the positions) | Section 3 |
| Ground hit reaction and its length | `pl_dmg.c dm_char_set` (`hitsim.ts`) |
| Hit-stop shake; frames that play through a hit stop | `dm_ko_shake`; `pl_sub.c pl_frame_jump` (missing its 0x40 branch) |
| Slide on hit and guard | `pl_dmg.c guard_back_set`, `back_step_tbl` |
| Guard stun | `pl_dmg.c guard_char_set` (`profile.ts guardTime`) |
| Push between fighters | `pl_sub.c pl_push`, `push_both`, `push_one` (no wall branch) |
| Camera and walls | `scr.c scr_x_normal`, `scr_y_normal`, `scr_x_limit`; `pl_sub.c pl_wall_ck` |
| Jump arc formula; assist jump-in; air-guard knock-back | `pl_jump_spd_set`, `pl_jump_move`; `pl_act.c pl_assist_in_set`; `dm_back_no_get` |
| Auto guard while an attack is out | `pl_act.c em_atck_out_ck`, `pl_guard_req_ck` (`holdback.ts`) |
| Per-frame box overlap with 5/3 scaling; cross-up dead zone | `hit.c box_ck`; `pl_turn_ck` `DOT_X(14)` (`allchars.ts`) |
| Armour rule | `pl_dmg.c armor_ck` |
| Throw-break hop | `pl_act.c act_escape` |
| Snapback flight past the trace: gravity, landing, slide off | `pl_dm.c dm_snap_init`, `dm_snap_fly`, `dm_snap_down`, `dm_snap_out` |
| Assist exit | `pl_main.c act_change_assist_end`, `act_change_out_bound` |
| Shoryuken speeds (Ryu, Ken, Akuma) | `s_pl00.c shouryu_init` and the matching functions for Ken and Akuma |

## 1. Wrong now: values that disagree with the decomp (all S)

| Where | Now | The game | Source |
|---|---|---|---|
| `second.ts` Ryu's walk back | 1.5 dots a frame | 3 | `chrmove.c walk_spd_tbl` (found) |
| `second.ts` Magneto's throw walk-in and shimmy walk-back | 3.7 and 3 | 3 and 2.5 | `walk_spd_tbl` (found) |
| `holdback.ts:96` | A character with no measured walk walks 0 | Table speed | `pl_sub.c pl_walk_spd_set` (found) |
| Push block: `engine.ts` (140 dots, capped at 205), `second.ts` (120, linear), `pairscene.ts` (140), `measured.ts pushBlock` (arrays) | Four different versions | 212 dots over 27 frames, 16 down to 1 a frame, attacker only, stopped by the wall | `pl_main.c act_guard_back` `guard_back_tbl` (found) |
| `pairscene.ts:325 stunOf`; `allchars.ts:571 stunOf` | Heavy guard stun 14; specials get 11 or 14 | 18; specials and hypers use the record's value | `guard_char_set` via `guardTime()` (found) |
| `second.ts` Magneto's cr.HK slide | 94 dots | About 102 dots: 5 a frame, slowing 0.125 a frame | `s_pl2c.c kick_move` (found) |
| `camera.ts` eye rise | Resets to 95 | Held until init | `scr.c scr_y_normal` (found; check against traces) |
| `hitsim.ts` (missing) | Defender in the corner slides anyway | The slide moves the attacker | `pl_dmg.c dm_back_move`, `back_move_push` (found) |
| Roll rule (`engine.ts W.rollNone`, `allchars.ts ROLL_LACK`) | "The slam doesn't set `ukemi_flag`" | `dm_slam` → `dm_down_set` sets it to 120, so the measured "no roll" has another cause | `pl_dmg.c dm_down_set`, `pl_com.c sjump_ukemi_ck` (found; to resolve) |

## 2. Copied numbers with a known source (S)

| Where | Now | Source |
|---|---|---|
| `engine.ts HELD_X/HELD_Y` | 65, 54 dots | Section 3 grips. `sprite_dump.py` parses them but doesn't export the x, y, facing and priority (found) |
| `camera.ts` eye height per character | Fitted: Ryu 205, Magneto 310 | `chrdef.c pl_size_tbl` × 15/7: 205.7 and 308.6 (found) |
| `profile.ts` back jump through a guard | x 4.12, top 123.6, half 24 | Ryu's `jump_spd_tbl` back entry: 4.125, 123.5, 24 (found) |
| `profile.ts`, `hitsim.ts` pasted tables: `walk_spd_tbl`, `jump_spd_tbl` (acc.x dropped, no super jumps), `jump_limit_tbl`, `back_step_tbl`, `back_spd_tbl`, `weight_tbl`, `change_in_ofs_tbl` | Copies in TypeScript | One reader for `1ST_READ.BIN` at the `symbols_dc.txt` addresses. It would also bring in `sjump_spd_tbl`, `sjump_fall_tbl` and the Speed-Up tables (found) |
| `engine.ts BLOCK_ADV`, `LEAD_AFTER`; `allchars.ts MEASURED_ADV` | Measured | Through `hitsim` from guard time and hit stop; at least load `magneto_ryu.json` (found) |
| `engine.ts SRK_LAND` 55 | Copied | `landWait()`, which already gives `SRK_X` (found) |
| `engine.ts` Corridor hit stop 12, guard end 68 | Copied | The Corridor's hit record: hit stop and guard time (found) |
| `second.ts STOP_HOLD` 10, snapback freeze 55 | Labelled measured | `hyper_ef.c hyper_ef_nml_move` (10 after the stop); `hyper_ef_nml_init` timer 44 + 1 (found / likely) |
| `second.ts CAP_EDGE` 211 | Labelled measured | `pl_wall_ck` (eye ±285 units), `pl_dm.c dm_away_scr_ck` (found) |
| `second.ts CAP_LAND` 23 | Measured | `pl_assist_in_set`: 64 dots up, 640 units over 21 frames, falling 0.75; landing in `act_change_assist_move` (found / likely) |
| `second.ts` air guard stun 16; `stunAfter` copied from neighbouring cells | Copied | `guard_char_set` (found) |
| `hitsim.ts` throw hit stop 10 | Measured | `pl_main.c` throw routines take it from the record (found) |
| `allchars.ts ARMOUR` {50, 60}; armour weight fallback | Copied | `chrdef.c armor_tbl`; the record's `jug` byte (found) |
| `allchars.ts AIR8`/`AIRF`, `MASH_SP`, `isCharge`/`isTwoButton` (a regex over move names) | Lists | Scan `s_plXX.c` for `DASH8_CK`/`pl_air_dash_sw_ck`, `com_renda_ck`, and the command tables read by `pl_com.c` (found) |
| `frames.ts MOVES` | Animation and record numbers picked by hand | `MVC2_ANIM_RECS` / `move_list.js` (found) |
| `simulate.py` hit sounds | Copied | `sound.c hit_se_tbl`, `guard_mark_set` (found) |
| `measured_motion.json apart` 345.6 | Measured | 2 × 285 units = 342 dots (found) |

## 3. Routines to port (M)

| Part | Now | Port |
|---|---|---|
| Launches and air hits (`measured.ts airHit`, `second.ts launches`, the replayed rows `snap`, `shock`, `crmpsnap`, the psy follow-ups, `REC_FALL`) | Replayed from traces | `pl_dmg.c dm_blow_set`, `dm_blow_spd_set`, `blow_spd_nml`, `dm_spd_get` (`dm_pow_tbl`, `back_spd_tbl`, the record's vector); `pl_dm.c dm_buttobi_init`, `dm_blow_move`; `pl_main.c act_air_recover` (found). Retires most of `measured_motion.json` and lets new pairs work without new traces |
| Throws and the thrown fighter's path | 10 + 14 frames held, a drawn knock-down | Section 3 grips by the thrower's frame; `pl_dm.c catch_pos_set`, `catch_blow_spd_set` (found) |
| Assists: fly-in, landing place, leave-or-attack, the Corridor, the Psy-Blade's first active frame (`PSY_AT`, `PSY_LATE`) | Measured fates and frames | `pl_com.c partner_ck`, `pl_assist_in_set` + `change_in_ofs_tbl`, `act_change_assist_move` (leaves if the point is caught or hit), `s_pl38.c corridor_init`/`corridor_move`, `s_pl08.c` assist and `sp_spin` (found) |
| Magneto's tri-jump and Flight (`second.ts TJ_*`, Flight rise) | Copied speeds | `pl_fly.c fly_start4` → `fly_spd_set(1250, 20)`; `s_pl2c.c fly_init`, `fly_pos_move(600)`, `pl_wall_ck` (128 dots up, pulled back by d/8) (found) |
| Throw break timing (`allchars.ts TECH_AFTER`, `THROW_HIT_BY`) | Per thrower | `pl_act.c pl_catch_escape` (a 4-frame window, a 10-frame wait) and the 10-frame grab freeze (`hit.c`) (found); per-thrower `CATCH_ESC_NG` (likely) |
| Hand-drawn knocks (`Track.knock {h, d}`, about 10 sites; `pairscene.ts`) | Invented heights | Same as launches |
| Air-guard knock-back details | Missing acc.x, `ATR_BACK`, `NO_VEC` | `pl_dmg.c back_set_nml`, `dm_back_set` (found) |
| Landing and air-guard landing lengths (`measured.ts` 1, 2, 3 frames) | Hand-set | `pl_act.c pl_land_set` and the landing animations; `act_air_guard_start` (found) |
| Get-up timing (`profiles.json kd`) | Measured | `pl_dm.c dm_sweep_move`, `pl_main.c act_get_up_*` (likely) |
| Throw camera | Missing | `scr.c scr_x_catch`, `scr_x_caught` (found) |

## 4. Structural (L): a frame stepper in the game's order

Most hand-written parts exist because outcomes are planned rather than stepped. A stepper would run each frame in the game's order:

1. `pl_team.c pl_list_set` picks who moves first (by `game_timer0 & 1`).
2. `s_play.c play_move` runs the moves, then `hit.c catch_ck` (throws: refuses guarding fighters; `catch_stance_ck`; the get-up's `nml_catch_ng_timer` = 4).
3. `hit_ck0` / `box_ck` check hits on each frame's boxes.
4. `pl_dmg.c guard_ck` (the guard type against stance and ↓) and `pl_com.c sp_ok_ck` (specials and cancels).

`hitsim`, `holdback`, `push` and the box helpers in `allchars.ts` are already parts of it. It would replace these:

| Part | Size now |
|---|---|
| `engine.ts judgeCell`: hand-written cell verdicts | About 94 |
| `allchars.ts judgeAll`: verdict branches (these use box and frame data, but the branching is hand-written) | About 235 |
| `allchars.ts MEASURED`, `MODEL_GAPS` and per-pair patches (`bhFiends`, `chunFwd`, `shumaShk`, `XUP_POSTURE`, `THEN_LOW`, `BH_FIENDS`) | 39 overridden cells and a dozen patches |
| `hitsim.ts`: contacts taken from the plan's sparks, not found by box overlap; stance guessed from the animation group | Every scene |
| `second.ts`: the per-option drawing for Magneto's follow-ups and Ryu's answers | About 15 options and 8 answer rows |
| `secondsim.ts sceneFrom`, `ThirdStep.tsx spliceScene`, `wakeup3_results.py third()`: joining a later step onto shared measured bases | Every later step: each step would restart from `stateAt()` of its own cell |

Moves that live in each character's own code (dashes, specials, the stepping punch) need their own port, or a general reader of the frames' `cg_type`/`cg_prm` codes. That's about 59 `s_plXX.c` files.

## What stays measured

- **The inputs:** when each button is pressed, the probes' chosen delays, the mash and motion patterns.
- **Input-read lag:** a press on frame 1 is lost; light 3, heavy 2.
- **The scenes' starting state:** where the fighters and the camera are after the knockdown.
- **The scoring and verdict policy:** `best.ts`, the score solver, what counts as a happy birthday.
- **The Flycast traces:** kept as the check. `simulate.py --score` compares each clip with the game frame by frame.

## Suggested order

1. **Section 1 fixes.** These are visible errors: walk speeds, the push block, guard stun, the cr.HK slide, the corner slide.
2. **The `1ST_READ.BIN` table reader and the section 3 grip export.** One reader replaces every pasted table and the hold positions.
3. **Launches, air hits and the snapback.** These retire most measured motions and replayed rows.
4. **Assists.** This gives the Corridor and the Psy-Blade without measured fates.
5. **The frame stepper.** Start with the first-level matrix and score every cell against the traces. Then restart the later steps from `stateAt()`.

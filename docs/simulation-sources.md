# Where the simulation's answers come from

This file covers the wake-up explorer (`web/src/design/`) and its simulation API (`tools/simulate.py`). For each part it lists where the answer comes from, and which game table or decompiled function should give it instead. The goal is a simulation that works its answers out from the game's own data and code. The Flycast traces then serve only as the check.

**Sources**

- **Game data:** the per-character files (`PLxx_DAT.BIN`), read by `tools/sprite_dump.py`, `tools/move_list.py` and `web/src/moves/model.ts`.
  - Section 3: hold positions (`catch_pos_tbl`).
  - Section 5: animation frames.
  - Sections 6 and 7: boxes.
  - Section 8: hit records.
- **Shared tables:** in `1ST_READ.BIN`, read by `tools/game_tables.py` into `web/src/design/game_tables.json` (addresses in `docs/memory-layout.md`, Shared character tables).
- **Decompiled code:** the NAOMI decompilation, `gibletto/mvc2-naomi-dc` (`src/pl_*.c`, `hit.c`, `scr.c`, `s_plXX.c`).

**Confidence:** *found* means the function or table was read and holds the value. *likely* means the function exists but the number wasn't traced to it.

**Effort:** S is a constant or small function, M is a routine to port, L is a structural change.

## Already from the game

| Part | Source |
|---|---|
| Animation frames: length, sprite, chaining, pre-jump flag, attack flag, hold index | Section 5 (`model.ts`) |
| Attack, hurt, throw and push boxes per frame | Sections 6 and 7; `pl_data.h` `PUSH_BOX` |
| Hit records: hit stop, damage kind, power, vector, mark, sound, guard time, `FLY_SCREEN` | Section 8 (`HIT_DATA`) |
| Throw holds: each grip's x, y, victim animation, facing, priority and turn (`grips` in each character's file) | Section 3 (`sprite_dump.py hold_table`) |
| Ground hit reaction and its length | `pl_dmg.c dm_char_set` (`hitsim.ts`) |
| Hit-stop shake; frames that play through a hit stop | `dm_ko_shake`; `pl_sub.c pl_frame_jump`, the step back every hit stop frame (missing its 0x40 branch) |
| Slide on hit and guard | `pl_dmg.c guard_back_set`, `back_step_tbl` (`game_tables.json`) |
| Guard stun, in every verdict, advantage note and drawn blockstun (`frames.ts guardStunOf`) | `pl_dmg.c guard_char_set` (`profile.ts guardTime`) |
| Push between fighters | `pl_sub.c pl_push`, `push_both`, `push_one` (no wall branch) |
| Camera and walls; each fighter's top from `pl_size_tbl`; the rise set to 0 each frame | `scr.c scr_x_normal`, `scr_y_normal`, `scr_x_limit`, `scr_normal_move`; `pl_sub.c pl_wall_ck` |
| Jump arc formula; assist jump-in; air-guard knock-back | `pl_jump_spd_set`, `pl_jump_move`; `pl_act.c pl_assist_in_set`; `dm_back_no_get` |
| Auto guard while an attack is out | `pl_act.c em_atck_out_ck`, `pl_guard_req_ck` (`holdback.ts`) |
| Per-frame box overlap with 5/3 scaling; cross-up dead zone | `hit.c hit_box_ck`; `pl_turn_ck` `DOT_X(14)` (`allchars.ts`) |
| Armour rule and values | `pl_dmg.c armor_ck`; `armor_tbl` |
| Throw-break hop | `pl_act.c act_escape` |
| Frames of length 0 skipped; an animation's end at its first `CG_END` frame | `pl_char.c pl_char_move`, `pl_char_set` (`model.ts dur`, `holdback.ts startOf`) |
| The fall after an air normal's animation ends in the air: 0.375 dots a frame each frame | `pl_act.c` `acc.y = -DOT_Y(0.375f)` (`hitsim.ts normalFall`), traced with Magneto's j.LK |
| A shot's hit stops the shot, not its owner (unless `HIT_OWNER`) | `pl_dmg.c` `at_w->hit_stop` (`hitsim.ts Contact.shot`) |
| Which side sees an attack first, by the frame | `pl_team.c pl_list_set`, `game_timer0 & 1` (`holdback.ts seenLate`) |
| Armour's longer hit stop, shake and 5-frame slide | `pl_dmg.c armor_ck`, `armor_back_set`, `armor_back_move` (`hitsim.ts`) |
| Moves of the other characters that carry them, and their throws | Traced (`pair_motion.json`, `tools/pair_motion.py`) |
| Snapback flight past the trace: gravity, landing, slide off | `pl_dm.c dm_snap_init`, `dm_snap_fly`, `dm_snap_down`, `dm_snap_out` |
| Assist exit | `pl_main.c act_change_assist_end`, `act_change_out_bound` |
| Shoryuken speeds (Ryu, Ken, Akuma) | `s_pl00.c shouryu_init` and the matching functions for Ken and Akuma |
| Walking speeds, in the plans, the later steps and when holding back | `walk_spd_tbl` (`profile.ts walkPace`) |
| Jump speeds, gravity and limits; the back jump held through a guard | `jump_spd_tbl`, `jump_limit_tbl`, `sjump_limit_tbl` |
| Weights and air-guard knock-back speeds; where an assist lands | `weight_tbl`, `weight_diff_tbl`, `back_spd_tbl`; `change_in_ofs_tbl` |
| Push block: the attacker's slide, and the defender's own slide cut short at its start | `pl_main.c act_guard_back` (`guard_back_tbl`), `act_guard_back_init` (`guard_back_end`) |
| Magneto's cr.HK slide (102.5 dots) | `s_pl2c.c kick_move` |
| Roll: taken only as the knocked-down fighter lands | `pl_dm.c dm_buttobi_down`, `dm_slam_down`; `pl_dmg.c dm_blow_set`, `dm_down_set` |
| Air guard stun, in the first level and the later steps | `guard_char_set`, `pl_main.c act_air_guard_hold` (`frames.ts guardStunOf`) |
| Captain Commando's Corridor: hit stop 12 and guard stun 18, so Magneto blocking on 37 is free on 68 | Record 64 of his file (`shl38_00.c shl38_00_corridor_init`: an assist's shot) |
| An assist's fall in: 21 frames, landing on 23 when called on 1 | `pl_act.c pl_assist_in_set` (`profile.ts assistInFrames`) |
| A throw grab's 10-frame freeze | Each thrower's catch set-up (`s_pl2c.c pl2c_catch_set`, `s_pl00.c nml_p_set`) |
| The second step's contact hit stop | The first step's move's record (all 10) |
| Hit sounds | `sound.c hit_se_tbl` (`game_tables.json`) |
| Throw holds' place for Magneto's throw on Ryu (65, 54 dots) | His grip 13 (section 3); the plan keeps the numbers, which equal it |
| Which characters air dash, 8-way or forward; which punch mash starts a special | Checked against the callers of `pl_air_dash_sw_ck` / `pl_air_dash_ck` and of `com_renda_ck` |
| Armour count per hit | The record's `jug` byte (every bundled profile has it) |
| Launches and air hits in the main scenes (the air hits and the Corridor's launch of `measured.ts`): the speed, the fall, the air recovery and its end, the fall limit, the landing (1/3) or lying (13/26) | `pl_dmg.c dm_blow_set`, `dm_back_no_get`, `blow_spd_nml`, `dm_spd_get` (`dm_pow_tbl`, the weights); `pl_dm.c dm_buttobi_fly`, `dm_blow_move`; `pl_main.c act_air_recover`; `pl_act.c pl_sjump_ret`, `pl_fall_limit`, `pl_land_set` (`blow.ts`; `blow_check.ts` holds it to every traced flight) |

## 1. Values that disagree with the decomp

| Where | In the code | The game | Source |
|---|---|---|---|
| `hitsim.ts` (missing) | A cornered defender slides anyway (the eye's wall then holds him) | The slide moves the attacker instead | `pl_dmg.c dm_back_move` (found). No explorer scene has a cornered defender to check it against |
| `pl_sub.c pl_frame_jump` port (`hitsim.ts jumpCodes`) | Only the jump back | Also the 0x40 jump forward | `pl_sub.c pl_frame_jump` (found) |

## 2. Copied numbers with a known source (S)

| Where | Value | Source |
|---|---|---|
| `engine.ts BLOCK_ADV`, `LEAD_AFTER`; `allchars.ts MEASURED_ADV` | Measured | Through `hitsim` from guard time and hit stop; at least load `magneto_ryu.json` (found) |
| `engine.ts SRK_LAND` | 55 | `landWait()` over Ryu's animation; the plan has no character data for it (found) |
| `second.ts STOP_HOLD` 10, snapback freeze 55 | Measured | `hyper_ef.c hyper_ef_nml_move` (10 after the stop); `hyper_ef_nml_init` timer 44 + 1 (found / likely) |
| `second.ts CAP_EDGE` 211 | Measured | `pl_wall_ck` (eye ±285 units), `pl_dm.c dm_away_scr_ck` (found) |
| `second.ts stunAfter` fallback | 24 frames when no blocked cell of the same option has one | The option's last move's record through `guardHeldOf` (found) |
| `frames.ts MOVES` | Animation and record numbers picked by hand | `MVC2_ANIM_RECS` / `move_list.js` (found) |

## 3. Routines to port (M)

| Part | In the code | Port |
|---|---|---|
| The rest of the launches (`measured.ts` launches by a later hit out of the ground reaction, the `/g` rows; `second.ts launches`; the replayed rows `snap`, `shock`, `crmpsnap`, the psy follow-ups; `REC_FALL`; the rows after a landing) | Replayed from traces | `blow.ts` has the flight. Left: the later hit's place in the ground reaction (`from`, `after`); the down and the get-up after 13/26 (`pl_dm.c dm_buttobi_down`, `pl_main.c act_down`: the record's byte 7 to `down_timer`); `REC_FALL`'s fall is the 10-dot limit and `sjump_fall_tbl` (Ryu 0.3125 dots against the measured 0.33), still to check in the air guard. Then new pairs work without new traces |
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

| Part | Size |
|---|---|
| `engine.ts judgeCell`: hand-written cell verdicts | About 94 |
| `allchars.ts judgeAll`: verdict branches (these use box and frame data, but the branching is hand-written) | About 235 |
| `allchars.ts MEASURED`, `MODEL_GAPS` and per-pair patches (`bhFiends`, `chunFwd`, `shumaShk`, `XUP_POSTURE`, `THEN_LOW`, `BH_FIENDS`) | 39 overridden cells and a dozen patches |
| `hitsim.ts`: contacts taken from the plan's sparks, not found by box overlap; stance guessed from the animation group | Every scene |
| `second.ts`: the per-option drawing for Magneto's follow-ups and Ryu's answers | About 15 options and 8 answer rows |
| `secondsim.ts sceneFrom`, `ThirdStep.tsx spliceScene`, `wakeup3_results.py third()`: joining a later step onto shared measured bases | Every later step: each step would restart from `stateAt()` of its own cell |

**Started: contacts by the boxes.** `boxstep.ts boxContacts` steps a scene frame by frame and finds each contact by the shown frames' attack and hurt boxes and the shots' (`hit.c hit_ck_side`, `box_ck`):

- A fighter is hittable unless his `dm_flag` is clear (`pl_main.c`): getting up, throwing or thrown, or an assist from his jump in to the second frame after he lands (`act_get_up`, `act_change_assist` keep `catch_ng_timer` set).
- An attack hits a fighter once until it is re-armed: a new animation, its boxes going out, or a new frame whose `cg_type` code is set and differs from the frame before (the move's own code clears `hit_flag`: `s_pl00.c` stand_mk, `s_pl08.c spin_move`).
- Shots are the projectile layers the scene draws, with their frames' boxes; the pieces of one effect share one hit (`HIT_OWNER`). Sentinel's rocket arm's head (`shl34_03.c`, the piece its parts are `part_of`) enters the hit list only in its init, before it has a box, so it never strikes; its parts do.
- Each attacker strikes once a frame: after its first contact it is spent, and a fighter struck that frame is out of the other attackers' checks (`hit_ck_side`).
- A thrown fighter (act 0x1F) can't be hit through his fall and the floor, until he gets up.
- On a contact frame both fighters are checked in the pose of the act the hit cut, not their reactions' first frames. An act ending that frame goes on one more: a jab cut as it comes out still strikes, and both hits of a trade land.
- Boxes meet as `hit_box_ck` has it: strictly, on both axes.

`tests/autotest/box_contacts.ts` holds it against the planned contacts of all 520 first-level cells: all 683 meet on the planned frame, and the boxes find 15 the plan lacks. What is left:

| Gap | Cells | Next |
|---|---|---|
| The Corridor on Magneto on 37 in the call cells, where the plan has no contact: the call runs logged the hit as part of a combo | 14 | Run the call cells again |
| The True Reversals Shoryuken with the call against the Psy-Blade: the call run has the Shoryuken, the trace a crouching guard | 1 | Record the cell again |

`tests/autotest/pair_contacts.ts` does the same for any pair's scenes (`pairscene.ts`), each cell's named contact against the boxes. Over the 110 measured pairs, 2,687 of the measured cells' contacts meet on their frame, 34 a frame or more before it, 90 after it and 46 not at all; in 50 measured cells the boxes meet where the cell names no contact. What is left:

| Gap | Cells | Next |
|---|---|---|
| The bait's punishes (mash, Shoryuken, tech) a few frames off: the cell's frame is the judge's, not a measured one | About 110 | Measure the punish's frame |
| The push block against the s.LP: the boxes meet where the cell names no contact | 23 | Trace a pair |
| The throws (thr1, thr4) against the jumps and the guards: a back jump or a walked-back guard against the proximity guard, and ↖ escaping some attackers' s.HP on frame 1 | About 30 | Trace Sentinel's cells: the guard's reach by `chain_no` |
| Sentinel's rocket arm: its parts are checked only on odd `game_timer0` frames, a parity the cells don't record | A few | Trace Sentinel's cells |

Moves that live in each character's own code (dashes, specials, the stepping punch) need their own port, or a general reader of the frames' `cg_type`/`cg_prm` codes. That's about 59 `s_plXX.c` files.

## What stays measured

- **The inputs:** when each button is pressed, the probes' chosen delays, the mash and motion patterns.
- **Input-read lag:** a press on frame 1 is lost; light 3, heavy 2.
- **The scenes' starting state:** where the fighters and the camera are after the knockdown.
- **The scoring and verdict policy:** `best.ts`, the score solver, what counts as a happy birthday.
- **The Flycast traces:** kept as the check. `simulate.py --score` compares each clip with the game frame by frame.

## Suggested order

1. **Section 2's copied numbers.** Each has its source; the assist ones (`CAP_LAND`, `CAP_EDGE`, the Corridor) lead into step 3.
2. **The rest of the launches and the snapback.** The flight is ported (`blow.ts`); the later-hit launches, the down and get-up, and the replayed rows remain.
3. **Assists.** This gives the Corridor and the Psy-Blade without measured fates.
4. **The frame stepper.** Start with the first-level matrix and score every cell against the traces. Then restart the later steps from `stateAt()`. The corner slide (section 1) goes in with it.

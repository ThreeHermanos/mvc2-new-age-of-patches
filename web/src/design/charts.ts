/* The state charts, in Mermaid's stateDiagram-v2 text: StateChart.tsx draws them, and the text
   pastes unchanged into any Mermaid viewer. Names are the code's (act_st, routine_1). */

/** one frame of a fight (play_move, all_work_move): the order the game runs things in */
export const FRAME_LOOP = `stateDiagram-v2
%% one frame of the fight, play_move (src/s_play.c) and all_work_move (src/all_move.c)
[*] --> VBlank
VBlank --> Fighters : controls read once (jamma_read)
Fighters --> Team_changes : pl_work_move, six fighters
Team_changes --> Effects : tags, assists, snapbacks carried out
Effects --> Camera : lists PLS, PLS_ST, SHL, SHL_ST
Camera --> Hit_signup : scr_move
Hit_signup --> Hit_check : pl_hit_work_set
Hit_check --> Fight_steps : hit_ck0 records who hit whom
Fight_steps --> Turbo_check : vs_sys_move, clock and KO
Turbo_check --> Fighters : every 6th (4th in turbo) frame runs again
Turbo_check --> Draw : otherwise
Draw --> VBlank : SysTrans
VBlank : the vertical blank reads the sticks and buttons (jamma_read)
Fighters : each fighter's player_move: input, command check, hit stop, timers, its act; the side that goes first alternates each frame, and a fighter whose act changes runs a second pass
Team_changes : team_change_ck carries out the change requests the fighters wrote
Effects : shots and effects move after the fighters, so a new fireball moves the frame it is made
Hit_signup : works that can hit or be hit this frame sign up
Hit_check : the hits are recorded now and played out in each fighter's move next frame
Turbo_check : speed_rate 6 (normal) or 4 (turbo): an extra game frame before drawing
`;

/** a fighter's frame, player_move (src/pl_main.c) */
export const PLAYER_FRAME = `stateDiagram-v2
[*] --> Read_controls
Read_controls --> Command_check : pl_sw_set (point fighter only)
Command_check --> Slot_0 : pl_wait_com_ck
Slot_0 --> Hit_stop : character's every-frame routine, mash check
Hit_stop --> Walls : hit_stop above 0, counts down
Hit_stop --> Timers : no hit stop
Timers --> Routine : cancel_timer and the rest
Routine --> Walls : routine_1 table, then act_st table
Walls --> [*]
Command_check : a finished special motion is noticed whatever the fighter is doing
Hit_stop : the move and the timers are skipped; buttons are kept; jump-code frames still step
Routine : PL_NORM runs the act; PL_CATCH, PL_CAUGHT, PL_DAMAGE run their own
`;

/** the fighter's states: routine_1 and, in PL_NORM, act_st */
export const CHAR_STATES = `stateDiagram-v2
[*] --> STAND
STAND --> WALK : stick forward or back
WALK --> STAND : stick at rest
STAND --> CROUCH : down
CROUCH --> STAND : let go
STAND --> GUARD : back while an attack is out
CROUCH --> GUARD : down-back while an attack is out
GUARD --> STAND : no attack out
STAND --> DASH : forward twice or 2P
STAND --> BACK_DASH : back twice or back 2P
DASH --> STAND
BACK_DASH --> STAND
STAND --> JUMP : up (after the pre-jump)
STAND --> SJUMP : down then up
CROUCH --> SJUMP : up
JUMP --> AIR_GUARD : back in the air
SJUMP --> AIR_DASH : forward twice or 2P (some characters)
JUMP --> AIR_DASH : forward twice or 2P (some characters)
SJUMP --> FLY : flight command
AIR_DASH --> JUMP : the dash ends
JUMP --> LAND : ground
SJUMP --> LAND : ground
FLY --> LAND : the flight ends
LAND --> STAND
STAND --> NML_ATCK : a button
CROUCH --> NML_ATCK : a button
JUMP --> NML_ATCK : a button
STAND --> CMD_ATCK : down-forward HP (launcher)
NML_ATCK --> NML_ATCK : chain
NML_ATCK --> SPECIAL : cancel
STAND --> SPECIAL : motion and button
SPECIAL --> SUPER : hyper cancel
STAND --> SUPER : motion, 2 buttons, 1 level
STAND --> CATCH : forward or back + HP or HK, target in reach
GUARD --> PUSH_BLOCK : LP+HP after a blocked hit
PUSH_BLOCK --> STAND : 27 frames
CATCH --> STAND
STAND --> DAMAGE : hit
GUARD --> GUARD : guard stun
DAMAGE --> STAND : recovers
DAMAGE --> DOWN : knocked down
DAMAGE --> STUN_POP : stun_cnt at 0
STUN_POP --> AIR_RECOVER : falling
DAMAGE --> AIR_RECOVER : launched (automatic)
AIR_RECOVER --> SJUMP : the recovery ends
DAMAGE --> DIZZY : a dizzy hit (reaction 16)
DOWN --> GET_UP : down_timer over
DAMAGE --> GET_UP : recovery roll entered
GET_UP --> STAND : get-up ends
DIZZY --> STAND
STAND --> CAUGHT : thrown
CAUGHT --> DOWN : slammed
STAND --> CHANGE : tag, assist, counter, team hyper
SUPER --> CHANGE : delayed hyper (DHC)
CHANGE --> STAND
STAND : N_STAND, free on the ground
GUARD : N_GUARD and N_AIR_GUARD: only while the opponent has an attack out
NML_ATCK : N_NML_ATCK: the normals and their chains
CMD_ATCK : N_CMD_ATCK: the down-forward attack (launcher)
SPECIAL : N_SPECIAL: sp_ok_ck refuses it in guard stun, while hit, thrown or getting up
SUPER : N_SUPER: a hyper combo, the freeze
CATCH : routine_1 PL_CATCH: throwing
CAUGHT : routine_1 PL_CAUGHT: being thrown
DAMAGE : routine_1 PL_DAMAGE: the reaction dm_tbl picks
DOWN : N_DOWN: on the floor
GET_UP : N_GET_UP: rise (30 frames), forward roll (42) or, after an OTG, back roll (30); invincible throughout
STUN_POP : reaction 3: the stun-out pop, invincible all the way (the anti-infinite)
AIR_RECOVER : N_AIR_RECOVER: automatic, no input; normals and guard allowed, specials not
PUSH_BLOCK : N_GUARD sub-state 3: moves the attacker away, act_guard_back
CHANGE : N_CHANGE: coming in or going out
`;

/** the wake-up: from the knockdown to the first frames Ryu is free (pl_dm.c, pl_main.c act_down
 *  and act_get_up, pl_act.c pl_stand_ret) */
export const WAKE_UP = `stateDiagram-v2
[*] --> Knocked_down
Knocked_down --> Landing : hits the floor
Landing --> Lying : 12 frames, can be hit (OTG)
Landing --> Roll_forward : back, down-back, down + button entered while knocked down
Lying --> Rise : down_timer over, or mashed out
Lying --> Roll_back : after an OTG
Rise --> Frame_1 : 30 frames
Roll_forward --> Frame_1 : 42 frames
Roll_back --> Frame_1 : 30 frames
Frame_1 --> Guard : back held, an attack out
Frame_1 --> Jump : up or up-forward held (up-back with nothing out)
Frame_1 --> Normal : a fresh button press
Frame_1 --> Reversal : True Reversals: a buffered special
Frame_1 --> Frame_2 : otherwise
Frame_2 --> Reversal : a special pressed now (the original game's earliest)
Frame_2 --> Frame_4 : two more frames
Frame_4 : the first frame a normal throw can take him (nml_catch_ng_timer at 0)
Landing : the knockdown animation (Char_Damage 26); the recovery roll can still be entered
Lying : N_DOWN: 2 frames invincible, then hittable until it gets up
Rise : N_GET_UP: invincible and unthrowable every frame (catch_ng_timer 1)
Roll_forward : N_GET_UP: invincible, 15 units a frame forward, no pushing
Frame_1 : the get-up's last frame: pl_stand_ret picks guard, jump, crouch, walk or a normal; Ryu can be hit
Jump : 4 pre-jump frames on the ground, but with the jump's hurt box from frame 1: lows pass under; with back held an attack turns it into a guard
Reversal : a special or hyper; its invincibility is its frames' missing boxes
`;

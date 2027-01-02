/* The design document's text: one entry per section, each mechanic as a Spec card (what starts
   it, its numbers, the code that does it, what it means in play). Code links point into the
   decompilation at a fixed commit; tool links into this repository. */
import type { ReactNode } from 'react';
import { CHAR_STATES, FRAME_LOOP, PLAYER_FRAME, WAKE_UP } from './charts';
import { fallbackMoves, type MoveKey } from './frames';
import { Agree, Cite, Code, Info, Spec, Tool, Warn } from './parts';
import { StateChart } from './StateChart';
import { MODEL_GAPS } from './allchars';
import { BestWakeup } from './BestWakeup';

export interface Section { id: string; title: string; subs?: [string, string][]; body: ReactNode }

/** the frame data the explorer uses, as this page reads it from the disc's animations */
function FrameTable({ keys }: { keys: [MoveKey, string, string][] }) {
  const F = fallbackMoves();
  return <table className="grid"><thead><tr><th>Move</th><th>Animation</th><th>First active frame</th><th>Active</th><th>Total</th><th>Invincible</th><th>Guard</th><th>Damage</th></tr></thead>
    <tbody>{keys.map(([k, name, note]) => { const m = F[k]; return <tr key={k}>
      <td>{name}{note && <div className="sub">{note}</div>}</td><td className="num">{m.anim.join('/')}</td>
      <td className="num">{m.startup || '–'}</td><td className="num">{m.active || '–'}</td><td className="num">{m.total}</td>
      <td className="num">{m.inv ? `1–${m.inv}` : '–'}</td><td>{m.rec?.guard ?? '–'}</td><td className="num">{m.rec?.damage ?? '–'}</td></tr>; })}</tbody></table>;
}

/** the generic wake-up interaction chart: w, l, e from the defender's side */
const RPS: [string, ...[string, 'w' | 'l' | 'e'][]][] = [
  ['Guard (the right height)', ['Blocks; the attacker keeps his turn', 'e'], ['Thrown: with nothing out he isn\'t guarding', 'l'], ['Nothing happens', 'e']],
  ['Invincible reversal (frame 1)', ['Goes through and hits', 'w'], ['Can\'t be thrown; hits', 'w'], ['Blocked; punished', 'l']],
  ['Jump ↑ or ↗', ['A low passes under; a high or mid hits', 'e'], ['A one-frame race', 'e'], ['Escapes', 'e']],
  ['Back dash', ['Hit: it has hurt boxes throughout', 'l'], ['Out of reach, if far enough', 'e'], ['Escapes', 'e']],
  ['Throw tech (→+HP)', ['Holding → isn\'t a guard: hit', 'l'], ['Teched: both reset', 'e'], ['Stepping punch blocked; punished', 'l']],
  ['Mash a fast normal', ['The meaty is active first', 'l'], ['Throws are settled first', 'l'], ['Blocked or misses', 'e']],
];

export const SECTIONS: Section[] = [
  {
    id: 'intro', title: 'About this document', body: <>
      <p className="lead">Marvel vs. Capcom 2 (Dreamcast) as a set of rules: each mechanic, what starts it, its numbers, the
        code that does it, and what it means in a match. The rules are read from the NAOMI decompilation <Cite id="decomp" /> (its
        code is the Dreamcast build's) and from this project's own disassembly and patches. Where an outside source disagrees
        with the code, the code wins.</p>
      <ul>
        <li><b>Frames.</b> A frame is one step of the game, 1/60 s at the base rate; frame counts here are steps.{' '}
          <Info title="Extra steps">The game adds an extra step every 6 (normal speed) or 4 (turbo) pictures
            (<Code f="src/s_play.c" l="302-340" fn="play_move" />), so it runs 7 steps every 6 pictures, or 5 every 4 at turbo.</Info></li>
        <li><b>Units.</b> Positions are in world units (u). Character data is in dots of Capcom's older 384×224 boards: a dot is
          5/3 u across and 15/7 u up (<Code f="include/player.h" l="53-54" />). The play area is 570 u wall to wall; a screen is 640 u.</li>
        <li><b>Names</b> are the code's: <code>act_st</code> is the action (stand, guard, jump…), <code>routine_1</code> whether
          the fighter is free, throwing, thrown or hit.</li>
        <li><b>Frame data</b> is read from the disc's animations: an attack's first active frame counts the move's first frame as
          1 (SuperCombo counts the frames before it, plus one <Cite id="scGloss" />).{' '}
          <Info title="Frame data checked in the game">Played in the game (<code>tests/autotest/test_framedata.py</code>), the
            start-up, active frames and length of every move the wake-up explorer uses match the disc's to the frame; only the
            Shoryuken runs 15 frames longer, its fall to the ground.</Info></li>
        <li><b>The patches.</b> Where this project's default build (New Age of Patches) or its opt-in set (Marvelous Mayhem)
          changes a rule, the card says so, with the tool that writes the change.</li>
      </ul>
      <p>The <a href="#explorer">wake-up explorer</a> puts the defence rules together: Ryu getting up against Magneto, every
        pair of options worked out and played with the game's own sprites.</p>
    </>,
  },
  {
    id: 'loop', title: 'The game loop', subs: [['loop-frame', 'One frame'], ['loop-input', 'Input and commands']], body: <>
      <h3 id="loop-frame">One frame</h3>
      <StateChart src={FRAME_LOOP} title="One frame of the fight" />
      <Spec name="Frame order" tags={['every frame']}
        trigger="Each picture: the controls are read once in the vertical blank, then the fight steps once (twice on the extra-step frames)."
        numbers={<ul><li>Order inside a step: all six fighters move, then team changes (tags, assists, snapbacks), effects and shots, the camera, then one hit check, then the clock and KO check.</li>
          <li>The side that moves first alternates every frame (<code>game_timer0 &amp; 1</code>).</li>
          <li><b>The extra step</b> comes every <code>speed_rate</code> pictures: 6 at normal speed, 4 at turbo.</li></ul>}
        more={<ul><li>Fighters being thrown move after everyone else, so a throw always carries its victim the same frame.</li>
          <li><code>speed_rate</code>: 6 at normal speed (setting 0), 4 at turbo (1), 2 at setting 2. Training starts at turbo. Both steps use the one reading of the controls, and the game frame counter (<code>game_timer0</code>) counts the picture once.</li>
          <li>Throws are settled inside the thrower's own move, not in the hit check.</li>
          <li>An animation frame of length 0 is never shown: the step that reaches it goes straight on to the next
            (<code>pl_char_move</code>). An animation is over at its first frame marked as an end, and frames after that never play.</li>
          <li>Because the sides take turns, a held guard comes up on the frame an attack starts or on the one after, by whether the
            game's frame counter is even or odd.</li>
          <li>On an extra-step picture a button pressed for one picture counts for two steps, so whether a 1-frame link works can depend
            on where the extra step falls. That is the usual Capcom turbo <Cite id="turbo" />; the code gives MvC2's intervals.</li>
          <li>The second step of a doubled picture doesn't read the pad, so a press meant for it comes out a step late. A defender getting up can meet
            8 clocks: 4 places of the extra step, and either side moving first. The <a href="#explorer">wake-up explorer</a> notes how often each timed option comes out late (measured).</li>
          <li>With True Reversals a reversal has frames to spare, and almost every one works on all 8 clocks with one timing. A jump into a move on frame 2 has no spare
            frame, and with some knockdowns no timing works on more than 2 of the 8 (measured).</li>
          <li>A ↓↑ charge move with one button has spare frames in the original game too. Guile's Somersault Kick, Charlie's Somersault Shell and Jin's Saotome Dynamite
            come out on frame 1 or 2 from a press on any of 3 frames, so one timing works on all 8 clocks (measured).</li></ul>}
        code={<><Code f="src/s_play.c" l="302-340" fn="play_move" />, <Code f="src/vs_sys.c" l="564-577" />, <Code f="src/all_move.c" l="15-50" fn="all_work_move" />, <Code f="src/pl_team.c" l="54-101" fn="pl_work_move" />, <Code f="src/hit.c" l="34-42" fn="hit_ck0" /></>}
        play={<>Everything moves, then boxes are compared once: two attacks that connect on the same frame both hit (a trade). A
          hit's reaction starts on the victim's next frame. <b>Throws are not part of the hit check</b>: a throw on frame N beats an
          attack that would be active on frame N.</>} />
      <Spec name="The second pass" tags={['same frame']}
        trigger="A fighter whose action changes during its move (pl_act_set) runs its whole frame a second time."
        numbers="Its timers count down twice that frame; on the second pass no button reads as newly pressed."
        code={<><Code f="src/pl_act.c" l="1192-1212" fn="pl_act_set" />, <Code f="src/pl_team.c" l="66-84" /></>}
        play={<>A new action starts with no frame of delay: a get-up that ends in a guard is already guarding that frame. It is also
          why, in the original game, a special can't come out on the get-up's last frame (see <a href="#wake">Wake-up</a>).</>} />
      <StateChart src={PLAYER_FRAME} title="One fighter's frame (player_move)" />
      <Spec name="Hit stop" tags={['freeze']}
        trigger="A hit or a block sets both fighters' hit_stop to the hit record's byte 5."
        numbers={<ul><li>Same value on hit and on guard. Ryu's light and medium normals 10, heavies 12; Magneto's normals 10 <Cite id="anotakMag" />; Hadouken 6; Shin Shoryuken 18.</li>
          <li>The stop goes to what struck: hit by a shot, only the victim freezes and its owner goes on (measured: the second hits
            of Guile's and Charlie's flash kicks, Cable's bullets, B.B. Hood's missiles). In a trade both wait out the longer stop.</li>
          <li>Throws: the thrower freezes 10 (<Code f="src/s_pl00.c" l="2121" fn="nml_k_set" />). A KO hit: 10 each, then half-speed slow motion.</li></ul>}
        more={<p>During hit stop the action is skipped, but the command check still runs and buttons are kept (<code>pl_stop_now</code>): the chain buffer.</p>}
        code={<><Code f="src/pl_dmg.c" l="176-178" fn="pl_damage" />, <Code f="src/pl_main.c" l="253-261" /></>}
        play="A special can be completed during your own hit stop and comes out when it ends; chains are buffered through it." />

      <h3 id="loop-input">Input and commands</h3>
      <Spec name="Input words" trigger="pl_sw_set, once per frame for the point fighter."
        numbers={<ul><li>Held this frame, held last frame, and newly pressed; "forward" is toward the opponent.</li>
          <li>Buttons: LP, HP, LK, HK, A1, A2. There is no medium button: a medium comes only from the magic series, the light pressed again in a chain (cr.LK, then LK again: cr.MK). A second light of the other kind also gives a medium, of the button pressed: after Magneto's s.LP hits, ↓+LK comes out as cr.MK (measured, test_wakeup_hit.py). A script that presses MK or MP has no button to press.</li>
          <li>A light that touches nothing chains nothing: LK again after a whiffed cr.LK is another cr.LK. Magneto's cr.LK at Captain Commando as he lands (23) whiffs; one active on 33, his first frame that can be hit, chains into the cr.MK (measured).</li>
          <li>No input history: each command has its own small state machine.</li></ul>}
        code={<Code f="src/pl_sub.c" l="722-734" fn="pl_sw_set" />}
        play="Directions are judged by the facing at the moment they are read: on a cross-up, a motion entered before Magneto crosses keeps its old meaning." />
      <Spec name="The Start button" tags={['0x8000', 'taunt']}
        trigger="Start in the input words (bit 0x8000, above the stick's 0x3C00)."
        numbers={<ul><li>The taunt (<code>pl_chouhatsu_ck</code>): Start on the arcade, Start + LK by default on the Dreamcast, where Start alone pauses unless LK is held (<code>pause_sw_ck</code>). A pad button set to TAUNT in the Dreamcast's button config presses Start + LK for the fighter (<code>key_func_tbl</code>) and never pauses, because the pause reads the pad's own Start. With <Tool f="patches/start_taunt.patch">start_taunt</Tool> that button presses Start alone. Dan can also taunt in the air while rising. His taunts come from a table by stance, and the crouching one (21/15) is never picked: the check sets every fighter but Servbot to standing first. The Marvelous Mayhem patch <Tool f="patches/dan_crouching_taunt.patch">dan_crouching_taunt</Tool> lets him keep his crouch. Sentinel's and Magneto's standing HP pass over that taunt (measured).</li>
          <li>Moves on Start: Dan's ↓↘→ + Start rolling taunt (Zenten Chouhatsu), ↓↙← + Start back roll taunt (Kouten Chouhatsu) and ↓↘→↓↘→ + Start hyper taunt (Chouhatsu Densetsu). Servbot's ↓↘→ + Start paper plane (<code>shl3a_02_move</code>). It flies on for up to 80 frames while Start is held, and ↑ or ↓ held moves it up or down 0.75 dots a frame. Once Start is let go, or the 80 frames run out, it slows and blinks for 40 frames, then bursts. Its flight frames (23/34) carry no attack box. The burst frame (23/35) is the one that does, and the plane is put in the hit list on that frame, so the burst is what hits. Touching the floor or being struck makes it fall away with no burst.</li>
          <li>Taunts kept up by Start: Cable's loops while Start is pressed during the loop. Silver Samurai's lasts 60 frames, or as long as Start is held.</li>
          <li>Jin's taunt hits, and pressing attack buttons 8 times in a second during it raises a charge, up to 3, with a voice at each level and sparks at 3.</li>
          <li>Spider-Man's taunt bubble is picked by the stick held as it appears: forward 23/26, back 23/27, down 23/28, none a random one of the three (23/29 to 23/31 for the other facing). 23/32 to 23/35 are copies of four of them that no code sets.</li>
          <li>Taunt cancels: the taunt check passes <code>sp_ok_ck</code>, so every taunt cancels out of a normal the same way a special does. A taunt is a special act (<code>N_SPECIAL</code>, <code>cancel_timer</code> -1), so a hyper combo can cancel it on the frames its animation marks as an attack (+0x14A &amp; 0xE0 = 0x80, <code>sp_ok_hyper_ck</code>). Six taunts have such frames: Psylocke's (20/5, all of it), Chun-Li's (20/7, its first 21 frames), Sakura's (20/0, the first 40 of its 44), Jin's fully charged swing (20/7, 5 frames), Rogue's (20/22, all of it) and Silver Samurai's (21/37, all of it, as long as it is held). Rogue's and Silver Samurai's carry no attack box. Every other taunt has no such frames. Measured: all six cancel into a hyper combo, and Akuma's taunt does not. The attack phase also asks for proximity guard (<code>pl_guard_req_ck</code>), so an opponent holding back near a taunting Rogue blocks it though nothing can hit (measured), the same as Storm's captured poses before <Tool f="patches/storm_captured_guard.patch">storm_captured_guard</Tool>.</li>
          <li>Taunt knockouts: Chun-Li's (record 0x56) and Sakura's (0x3C) taunt hits carry <code>NO_KO</code> (hit_flag 0x20) and leave 1 vital. Psylocke's (0x31), Jin's charged swing (0x4C) and Servbot's plane burst (0x7B) do not, and a hit always does at least 1 damage (<code>dm_calc</code>), so they can finish a fighter. Measured in Versus: Psylocke's taunt knocks out Jin at 1 vital, Servbot's plane burst knocks out Akuma at 1, and Chun-Li's taunt leaves Sakura at 1. Training sets <code>no_ko_flag</code>, so nothing knocks out there.</li>
          <li>Taunt chip: every taunt hit is a special (atck_kind 0x10), so a guarded one still does damage (<code>guard_ef_set</code>: the damage over 8, at least 1), and that can knock out too. Chun-Li's and Sakura's also carry <code>NO_CHIP</code> (hit_flag 0x02) and do nothing through a guard. Measured in Versus: Jin's fully charged taunt knocks out a Jin at 1 vital, guarding or not.</li>
          <li>The winner's Start ends the win pose and gives control back until the fade (<code>pl_win_end_ck</code>), after a KO with nobody else of the team on the screen. It does nothing after a win on time, with a partner on the screen or against Abyss, and some poses ignore it: Morrigan's with Lilith and Marrow's cracked screen never let go, and Rogue's leap lets go as she lands. Measured over the whole cast with Start held. The Marvelous Mayhem feature <Tool f="tools/escape_win_poses.py">escape_win_poses</Tool> frees every one of them except against Abyss, and adds 450 frames to the 130 before the fade.</li>
          <li>Anakaris: Start held as Pharaoh Magic's last coffin is set sets its <code>dir</code> (+0x22) to 1, which the coffin's code never reads.</li>
          <li>Ruby Heart's Schwarzaile and hyper flight turn by the held stick shifted right by 10, with nothing masking it: a held Start adds 32, past the end of the 16-flight table. Schwarzaile then reads the hyper's automatic path as speeds and animations (up to animation 226), and the hyper flight reads near-zero speeds and stops in the air. The New Age of Patches fix <Tool f="patches/ruby_heart_flight_start.patch">ruby_heart_flight_start</Tool> keeps the four stick bits. Storm's Lightning Attack picks its direction from the held stick the same way but masks it to the four stick bits.</li></ul>}
        code={<><Code f="src/pl_com.c" fn="pl_chouhatsu_ck" />, <Code f="src/s_pl13.c" fn="schwarz_next, flammeile_next" />, <Code f="src/s_pl23.c" fn="com_zenten, com_kouten, com_densetsu, chouhatsu_init" />, <Code f="src/s_pl3a.c" fn="com_plane" />, <Code f="src/shl3a_02.c" />, <Code f="src/s_pl17.c" fn="chouhatsu_loop" />, <Code f="src/s_pl2f.c" fn="sp_chouhatsu" />, <Code f="src/s_pl37.c" fn="chouhatsu_charge" />, <Code f="src/s_pl04.c" fn="magic_shot" />, <Code f="src/pl_com.c" fn="sp_ok_hyper_ck" />, <Code f="src/pl_dmg.c" fn="dm_calc, guard_ef_set" />, <Code f="src/pl_act.c" fn="act_st_set" />, <Code f="src/vs_sys.c" fn="pl_win_end_ck" /></>}
        play="Start is a button of its own in a handful of moves. Every character has one taunt routine, started by its own check." />
      <Spec name="Motion commands" tags={['specials', 'hypers']}
        trigger="Each direction of the motion must be held exactly (down-back does not count as down), each within a timer; then the button."
        numbers={<ul><li>12 to 17 frames per step, drawn at random each step (usually 12 or 13).</li>
          <li>After the last direction: about 11 frames for a heavy button, 13 for a light.</li>
          <li><b>Negative edge:</b> a press or a release finishes every special and hyper.</li></ul>}
        more={<ul><li>Directions that match nothing in between are ignored.</li>
          <li>The button may come on the same frame as the last direction.</li>
          <li>The button test is "changed this frame", which is why a release counts.</li>
          <li>Two-button hypers allow 2 frames between the buttons; dash, tag and push block need both on the same frame.</li>
          <li>A Shoryuken motion repeated blind through a guard stun can read as ↓↘→ + LP, a Hadouken; so can one entered from a walk forward with a neutral frame in it (the held → finishes the quarter circle). The motion over the stun's last 4 frames, LP on the first free frame, is the Shoryuken. A → held for a walk is too old to start the motion: the LP is a cr.LP (measured).</li></ul>}
        code={<><Code f="src/pl_com.c" l="567-638" fn="com_nml_ck" />, <Code f="src/pl_com.c" l="974-983" fn="com_sw_ok" />, <Code f="src/pl_com.c" l="1115-1131" /></>}
        play="If the move is refused (blockstun, hit, getting up), the reader keeps waiting at the button step: another press or a release before its timer runs out still completes it. That is the original game's only input buffer." />
      <Spec name="Command priority" trigger="The character's command check runs every frame, before its action, in a fixed order; the first success wins."
        numbers={<ul><li>Standing actions, in order: super jump, dash, down-forward attack, normal (the throw first), guard, turn, jump, crouch, walk.</li>
          <li>Several buttons on one frame: HK beats HP beats LK beats LP.</li></ul>}
        more={<><ul><li>Ryu: team hyper, assist, tag, crossover counter, Shin Shoryuken, Shinkuu Hadouken, Shinkuu Tatsumaki, Shoryuken, Hadouken, Tatsumaki, air moves, snapback, taunt, dash, super jump.</li>
          <li>Magneto: team hyper, assist, tag, crossover counter, Shockwave, Tempest, air Magnetic Blast, Forcefield, EM Disruptor, Hyper Grav, flight, snapback, taunt, air dash, dash, super jump.</li></ul>
          <p>A walk forward counts as the first →: walking in and going straight into ↓↘→ + both punches gives Ryu's Shin Shoryuken,
            not his Shinkuu Hadouken, and ↓↘→ + both kicks gives dark Sakura's Ashura Senkuu (measured). With the stick at rest for
            20 frames first, the same input gives the Shinkuu Hadouken.</p></>}
        code={<><Code f="src/s_pl00.c" l="105-123" fn="pl00_com_ck" />, <Code f="src/s_pl2c.c" l="117-134" fn="pl2c_com_ck" />, <Code f="src/pl_main.c" l="396-410" fn="act_stand_ck" /></>}
        play="→↓↘→ + P gives a Shoryuken (it is checked before the Hadouken and extra directions are ignored); a motion with both punches and no meter gives the heavy special." />
    </>,
  },
  {
    id: 'states', title: 'The fighter\'s states', body: <>
      <p>A fighter is in one of four routines (free, throwing, thrown, hit); a free fighter is in one action. Hover a state to
        see its edges.</p>
      <StateChart src={CHAR_STATES} title="Character state machine (routine_1 and act_st)" />
      <Spec name="Free again: pl_stand_ret" tags={['end of every move']}
        trigger="Any move, guard or get-up that ends calls pl_stand_ret, which reads the stick held at that moment."
        numbers="Order: flight, turn, guard (back held, an attack out), jump (up held), crouch (down held), walk, a fresh button for a normal."
        code={<Code f="src/pl_act.c" l="39-79" fn="pl_stand_ret" />}
        play="A held direction acts on the very frame a move ends: holding up-back as a get-up ends is a guard if an attack is out, else a jump. This is the engine's only buffer for directions." />
      <Spec name="May a special start: sp_ok_ck" trigger="Every special, hyper, assist call, tag and snapback asks it."
        numbers={<ul><li>Refused in blockstun, while hit, thrown or throwing, during a special or a change, and in the actions marked in <code>sp_ng_act_tbl</code>.</li>
          <li>Not refused during normals, dashes, jumps or landing: a special cancels any frame of a normal unless the frame is marked <code>CG_ATCK_NG</code>.</li>
          <li>Hyper cancels ask <code>sp_ok_hyper_ck</code>, the same tests plus one level. Neither reads <code>hit_flag</code>: hit, block and whiff are alike. Magneto's frames never set <code>CG_ATCK_NG</code>, so every frame of his normals cancels.</li></ul>}
        more={<><p>The actions in <code>sp_ng_act_tbl</code>: air recovery, get-up, win, down, throw escape, hyper, throws and damage.</p>
          <p>The command check runs every frame, hit stop included, so a cancel's button pressed in the hit stop is read there and
            the move starts as the hit stop ends. Measured: Magneto's cr.HP or throw-whiff s.HP blocked by Ryu, cancelled into the
            EM Disruptor, the Magnetic Shockwave or Flight with the button 1 or 5 frames after the contact, starts the move 11 frames
            after the contact.</p></>}
        code={<><Code f="src/pl_com.c" l="1022-1038" fn="sp_ok_ck" />, <Code f="src/pl_com.c" l="1062-1083" fn="sp_ok_hyper_ck" />, <Code f="src/pl_main.c" l="244-261" />; measured: <code>tests/autotest/test_wakeup_cancel.py</code></>}
        play="Every normal is special-cancellable on whiff too. No special can start while getting up, which is where a reversal comes from." />
    </>,
  },
  {
    id: 'hits', title: 'Hits', subs: [['hits-guard', 'Guarding'], ['hits-damage', 'Damage'], ['hits-after', 'After the hit']], body: <>
      <Spec name="Boxes and contact" trigger="Each animation frame names a box set: an attack box, a second attack box (or, when negative, a throw-reach box), up to four hurt boxes, and the box a throw takes hold of."
        numbers={<ul><li>Boxes are a centre and half-sizes in dots, turned with the facing.</li>
          <li>Contact needs overlap on both sides in each direction; each active frame's boxes count on their own.</li>
          <li>One contact per attack until the move re-arms it.</li><li>A player's attacks pass through shots; shots hit shots.</li></ul>}
        more={<ul><li>A box that starts beyond the target misses it: Silver Samurai's s.LP's last active box, 92 to 152 dots out, passes Ryu 69 dots away.</li>
          <li>Boxes that only touch don't make contact: a hit (<code>hit_box_ck</code>) needs the centres' distance under the
            half-sizes' sum on both axes, so Akuma's s.LP, its bottom 68 dots up, misses Ryu's crouch, its top at 68 (measured).
            A throw's test (<code>catch_box_ck</code>, through <code>box_ck</code>) accepts an equal distance.</li>
          <li>Omega Red's s.HP opens with a box 101 to 169 dots out that passes Ryu 54 away, and hits with the next one, 52 to 222, on 15.</li>
          <li>An attack strikes one fighter a frame: its first contact spends it, and a fighter struck that frame is out of the
            other attackers' checks. A thrown fighter can't be hit through his fall and the floor, until he gets up.</li>
          <li>The check runs on the boxes of the frame's acts, before any reaction: on a contact frame both fighters are checked in
            the pose of the act the hit cuts, so a jab cut as it comes out still strikes and both hits of a trade land.</li></ul>}
        code={<><Code f="src/hit.c" l="51-67" fn="hit_ck_side" />, <Code f="src/hit.c" l="135-168" fn="hit_set" />, <Code f="src/hit.c" l="226-260" fn="hit_box_ck" />, <Code f="src/hit.c" l="354-380" fn="box_ck" /></>}
        play={<>Invincibility on a move is simply frames with no hurt box: Ryu's Shoryuken has none on its first 13 frames. The move
          viewer draws them.</>} />
      <h3 id="hits-guard">Guarding</h3>
      <Spec name="Proximity guard" tags={['the only block']}
        trigger="Stick held away from the opposing point fighter, and any attack of the other side out: some work's frame in last frame's hit list flagged as an attack."
        numbers={<ul><li>No distance check: an attack anywhere on screen, a fireball in flight, an assist's attack, all count.</li>
          <li>The attack flag (byte 10 of the frame, <code>cg_atck_flag</code> 0x80) is set from the attack's first start-up frame, so the guard is up before it is active.</li>
          <li>"Away" has a 14-dot dead zone on the facing side: the opponent must be more than 14 dots past for back to flip.</li>
          <li>A free fighter with the opponent that far past turns before anything else (<code>pl_turn_ck</code>): standing he turns in
            N_TURN, crouching in N_CROUCH_TURN, and the act ends there, before it reads the stick. A get-up ends standing, so a
            cross-up on frame 1 hits him standing whatever he holds (measured: Magneto's tri-jump j.HK).</li>
          <li>With nothing out, back is a walk back and down-back a crouch.</li></ul>}
        more={<p>Anotak's data lists a per-animation ProximityBlock field <Cite id="anotak" />: this flag.</p>}
        code={<><Code f="src/pl_act.c" l="723-741" fn="pl_guard_req_ck" />, <Code f="src/pl_act.c" l="823-835" fn="em_atck_out_ck" /></>}
        play="There is no blocking without a threat: a throw beats a player who is only holding back, because he is walking, not guarding."
        note={<>This project's <Tool f="patches/proximity_guard_backdash.patch">proximity_guard_backdash</Tool> lets a fighter in
          proximity guard dash or back-dash out of it; LP+HP during real blockstun still push-blocks.</>} />
      <Spec name="Guard check" trigger="When a hit connects: the defender must be in the guard action and free, and the attack's guard type must suit his stance."
        numbers={<ul><li>Guard type is byte 2 of the hit record: 0 mid (any guard), 2 overhead (fails crouching with down held), 4 low (fails standing without down), 8 unblockable.</li>
          <li>Ryu's crouching kicks are lows; his jumping normals and →+HP are overheads; the rest mids.{' '}
            <Info title="The stepping punch">Measured for the →+HP (stepping punch): it hits Magneto crouch-guarding and is
              blocked standing (wake-up tests, tech row). Its step is partly code: 2 dots a frame on its 19th to 30th frames, 24 in
              all, counted outside the hit stops, and the rest of the 64 dots in the sprites; both of its hit stops lengthen it
              (traced).</Info></li>
          <li><b>The direction the attack comes from is never checked.</b></li></ul>}
        code={<><Code f="src/pl_dmg.c" l="428-453" fn="guard_ck" />, <Code f="src/pl_dmg.c" l="160-219" fn="pl_damage" /></>}
        play="There are no left/right unblockables from an assist: a true unblockable needs a high and a low at once. A cross-up works only by turning the defender's back around (the 14-dot rule above)." />
      <Spec name="Blockstun and hitstun" trigger="A blocked hit sets guard_timer; a hit plays the reaction animation for its strength."
        numbers={<ul><li>Blockstun: the record's byte 0x14 if set; otherwise light normals 11, mediums 14, heavies and every special or hyper 18.</li>
          <li>Hitstun on the ground (reaction 0: the low 5 bits of the record's byte 1) is the victim's own reaction animation in
            group 13: 11, 18 or 24 frames (light, medium, heavy), the same for every character. Byte 3's strength (0x70) picks it;
            a few heavy buttons carry a lighter strength.</li>
          <li>Reaction 1 knocks the victim into the air instead: he can act once byte 6's frames (24 for most) have run and he is
            falling, by recovering in the air.</li>
          <li>Both start after the hit stop. Landing in air blockstun gives 8 frames of automatic guard.</li>
          <li>When guard_timer reaches 0 the defender can act (dash, jump, attack) from the guard action itself, the next frame.</li></ul>}
        more={<><h5>Strength 0x40</h5>
          <p>dm_char_set adds 1 for 0x20 and 2 for 0x30, and nothing for any other value, so a strength of 0x40 plays the light
            reaction while the blockstun stays 18 and the slide takes the longest table (Pushback below). Chun-Li's s.HP and c.HP and
            Wolverine's and Bone Wolverine's c.HP carry 0x40: Ryu can't act for 11 frames after their hit stop, against 24 after every
            other single-hit s.HP and c.HP that keeps him on the ground (measured, every character on Ryu; <Tool f="tools/hit_data.py">hit_data.py</Tool> reads them).</p>
          <h5>Other heavy buttons with a lighter strength</h5>
          <p>Single hits that keep the victim on the ground: Thanos's s.HK is medium (18 frames, −18 on hit); Ryu's j.HK with up held
            is light (11), where Ken's is heavy (24) and Akuma's medium; Iceman's j.HK and ↓+j.HK and Marrow's j.HK are light; Ryu's
            →+s.HK is light where Akuma's, the same animation, is medium. Most j.HP and j.HK are medium (18). Measured on Ryu for
            Thanos, the jump kicks of Ryu, Ken, Akuma and Iceman.</p>
          <p>Ryu's, Ken's and Akuma's j.HK is two moves (jump_kick in s_pl00.c, s_pl27.c, s_pl1e.c): with up held at the press, in
            any jump (up-forward too), the common record 17; otherwise their own record, medium for all three. Ryu's record 17 is
            light (0x10, a value the reaction code knows), byte for byte the record Iceman, Anakaris, SonSon and Amingo use (Amingo's
            and SonSon's damage aside); Jill, Ruby Heart, Cable, Sabretooth and Spiral have it with 0x30. On Ryu, from an up-forward
            jump-in: 11 frames of hitstun (12 crouching), −1 hit low and +3 hit high, so a c.LK combos only after a high hit and an
            s.HP or Hadouken never; the same jump-in without up is medium (18, +5 and +10), and c.LK and s.HP combo after it, a
            Hadouken after a high hit. Iceman's light kicks leave him +3 (+4 on a crouching Ryu): c.LK and s.HP still combo, Ice Beam
            doesn't (it doesn't after a medium jump-in either) (measured).</p>
          <h5>Leaving the guard</h5>
          <p>The defender leaves the guard action only when he does something or lets go of back.</p>
          <h5>When the formula is off</h5>
          <ul><li>The attacker's animation doesn't always stand still in the hit stop. On a frame with a jump code (cg_prm bit 7),
            pl_frame_jump steps the frame each hit stop frame and, with the code's low bits n, starts the frame n − 1 back again
            (every frame: its "same frame" test compares an unsigned copy with the signed byte, so it never passes). The move
            can end sooner after contact than its frame count says, or hold: Psylocke's Psy-Blade holds its 0x81 frame through
            both hit stops and hits again on frame 9, guarded or not (measured). Magneto's s.LP ends 2 frames early when blocked; his cr.LK doesn't (measured).</li>
          <li>A move can hit more than once: Magneto's s.HK is blocked twice, on its 7th frame and again on its 19th, just after the
            first hit stop, and the second block sets guard_timer again (measured).</li>
          <li>Measured blocked on their first active frames: Magneto's cr.LK −1 (11 − 12, the formula's figure; +2 on its last active
            frame), s.LP +2 (the formula says 0) and s.HK −9 (the formula, counting one block, says −17). Two frames are enough there:
            a cr.LK pressed at once after the blocked s.LP is active on frame 21, inside Ryu's guard stun, and the low hits a standing
            guard (measured). One or two frames for the defender after a cr.LK, hit or blocked, are not: Ryu's fastest jab, pressed at
            once, is blocked (measured).</li></ul>
          <h5>The light reaction on a heavy costs a combo</h5>
          <p>Ryu's s.HP is +6 on hit and combos into his Hadouken, Tatsumaki, Shoryuken and Shinkuu Hadouken. Chun-Li's s.HP is −9 on
            hit (−2 blocked) and slides Ryu 90 dots in its 11 frames. Only Hyakuretsukyaku and the chain into her ↘+HK launcher combo
            after it. Ryu blocks Kikou Ken, Sen'en Shuu, Kikoushou and Senretsukyaku, and Tenshoukyaku and Hazan Tenshoukyaku miss.
            Wolverine's c.HP is −4 on hit and +3 blocked. Tornado Claw and Berserker Barrage combo after it. Ryu blocks Berserker
            Slash, Weapon X, Berserker Barrage X and Fatal Claw. Measured from point blank at normal speed and at turbo, each move
            cancelled in the hit stop and Ryu holding back from the hit on (<Tool f="tests/autotest/test_hp_stun.py">test_hp_stun.py</Tool>).</p>
          <p>The combo counter goes back to 0 when the victim recovers, and a hyper that hits him after that counts from 1. A high
            count alone doesn't show that the hit before the hyper was part of the combo.</p></>}
        code={<><Code f="src/pl_dmg.c" l="527-555" fn="guard_char_set" />, <Code f="src/pl_dmg.c" l="1568-1592" fn="dm_char_set" />, <Code f="src/pl_dm.c" l="298-345" fn="dm_buttobi_fly" />, <Code f="src/pl_main.c" l="924-966" fn="act_guard_hold" />, <Code f="src/pl_main.c" l="253-260" fn="hit stop" />, <Code f="src/pl_sub.c" l="1410-1431" fn="pl_frame_jump" /></>}
        play="Advantage on block = blockstun − the frames the attacker has left after contact, unless the attacker's animation runs on through the hit stop or the move is blocked twice. A heavy with the light reaction often drops its combo."
        note={<>This project's medium_stun (<Tool f="patches/strider_bison_smk.patch">strider_bison_smk</Tool> and two more patches)
          makes four normals the data marks light into mediums. Its heavy_stun (<Tool f="patches/chun_li_hp_stun.patch">chun_li_hp_stun</Tool>,{' '}
          <Tool f="patches/bone_wolverine_chp_stun.patch">bone_wolverine_chp_stun</Tool>) gives Chun-Li's s.HP and c.HP and Bone
          Wolverine's c.HP 0x30, and Ryu's up-held j.HK and Iceman's j.HK and ↓+j.HK 0x20 (<Tool f="patches/ryu_jhk_stun.patch">ryu_jhk_stun</Tool>,{' '}
          <Tool f="patches/iceman_jhk_stun.patch">iceman_jhk_stun</Tool>).{' '}
          <Info title="heavy_stun in play">
            <p>Chun-Li's s.HP and c.HP and Bone Wolverine's c.HP at 0x30: 24 frames of hitstun, Chun-Li's +4 on hit and Bone
              Wolverine's +9, with the blockstun still 18 and a heavy's slide (78 dots). Both of hers then combo into Kikou Ken,
              Tenshoukyaku and Senretsukyaku, and his c.HP combos into Berserker Barrage X and links into his s.LK and s.HP. Ryu still
              blocks her Sen'en Shuu and Kikoushou and his Weapon X, and her Hazan Tenshoukyaku hits on some timings only (measured).</p>
            <p>Wolverine's c.HP keeps 0x40: sped up (his Berserker Charge, or Speed-Up for anyone), a normal's routine runs twice a
              frame (<Code f="src/pl_main.c" l="1121-1131" fn="act_nml_atck" />), so a heavy c.HP links into itself, its step forward
              matching the push back, until the speed-up ends: 19 or 20 hits on Zangief and Roll, midscreen and in the corner
              (measured; <code>tests/autotest/test_heavy_stun_loops.py</code>). Bone Wolverine has no speed-up in the game; with
              Marvelous Mayhem's Speed-Up his heavy c.HP loops the same way. A sped-up Chun-Li's s.HP and c.HP land twice at most.</p>
            <p>Ryu's up-held j.HK and Iceman's j.HK and ↓+j.HK at 0x20: 18 frames of hitstun, Ryu's up-forward jump-in +6 hit low and
              +10 high, Iceman's +10, and Ryu's s.HP and Hadouken combo after it (measured).</p></Info></>} />
      <Spec name="Super Armor" tags={['Hulk', 'Juggernaut', 'Sentinel']} trigger="A hit that isn't guarded, on an armoured fighter who is on the ground and acting freely (not already hit, throwing or thrown, in the air, down or dizzy)."
        numbers={<ul><li>Always on for Hulk, Juggernaut and Sentinel. Zangief, Rogue, Silver Samurai and Jin have it only during particular moves.</li>
          <li>Each hit adds its record's byte 0x0F (jug) to a count; the armour takes the hit while the count stays under 60, and 50 frames with no hit clear it. On the disc lights add 20, heavies 50, sweeps 90.</li>
          <li>A taken hit does its damage and its hit mark, with no hitstun; then what the fighter was doing goes on.</li>
          <li><b>A two-hit move breaks it:</b> each hit adds its jug, so a heavy's second hit makes 100.</li>
          <li>The guard check comes first, so a guarded hit stays a block. Throws never reach it.</li></ul>}
        more={<ul><li>Their main routine sets armor_timer to 2 every frame. Mega Man, Roll, Captain America, Sakura and Colossus block with some moves through armor_guard.</li>
          <li>armor_tbl: 50 and 60 for everyone. One light or one heavy is taken, a second light within 50 frames too (40), a third or a heavy after a light breaks it.</li>
          <li>A taken hit: 6 more frames of hit stop than the attacker, shaking 4 dots to and fro, then a 5-frame slide back (<code>armor_back_timer</code>) under whatever he is doing. A pre-jump frame counts as standing, so the armour takes a hit there and the jump goes on.</li>
          <li>Magneto's s.HK hits twice (6 active frames, 2 empty, then a second box): on Hulk, Juggernaut and Sentinel the armour takes the first kick, and the second hits on frame 13 with hitstun, whatever the defender started (measured, all-pairs s.HK cells).</li>
          <li>An armoured attacker's move goes on through a hit in its start-up: Ryu's cr.HP hits Hulk, Juggernaut and Sentinel on
            12, and their attack, frozen for the hit stop and the 6 frames more, lands 16 frames after its own first active frame:
            Hulk's s.HP on 30, Juggernaut's →+s.HP and Sentinel's late cr.LK on 29 (measured).</li>
          <li>The same 16 frames hold up an armoured defender's own move, and the attacker stays in his hit stop (16 less
            the 6) on top of his recovery. After Magneto's late cr.LK on 6, the mashed jab (due on 9, 11 for Juggernaut)
            comes out on 25 (27) and still hits him. After the tri-jump's ↓+LK on 1, he lands and blocks it (measured).</li>
          <li>Against Magneto's wake-up setups: his cr.LK, s.LP and j.LK add 20, his s.HK and s.HP and the Psy-Blade 50. A taken hit
            still does its damage, so the results count it as damage, apart as absorbed: Magneto's cr.LK on Sentinel's sweep does 3
            and the sweep still knocks him down (measured).</li></ul>}
        code={<><Code f="src/pl_dmg.c" l="263-273" fn="pl_damage" />, <Code f="src/pl_dmg.c" l="2571-2585" fn="armor_ck" />, <Code f="src/pl_dmg.c" l="2527-2559" fn="armor_hit_wait" />, <Code f="src/pl_main.c" l="294-304" />, <Code f="src/s_pl29.c" l="243" fn="pl29_main" />, <Code f="src/chrdef.c" l="154" fn="armor_tbl" /></>}
        play={<>Against Magneto's wake-up setups every single hit is taken; only his instant overhead on Juggernaut (j.HK, 60) breaks
          it in one. So a jump or a jab that a meaty stops on Ryu goes on for these three: the all-character matrices mark those
          cells "armour".</>} />
      <Spec name="Hyper Armor" tags={['Colossus']} trigger="Any hit that isn't guarded, on a fighter whose armor_flag is set: on the ground, in the air or in the middle of a move."
        numbers={<ul><li>Colossus's Super Armor hyper combo (↓↙← + 2P) sets armor_flag to ARMOR_ON (0x01) for 600 frames (10 s), with a timer gauge and a glow. A knock-out, a win pose or the 600 frames end it.</li>
          <li>Every hit is taken, with no count and no limit. It does its damage and its hit mark, with no hitstun, and the fighter shakes as on Super Armor.</li>
          <li>The guard check comes first, so the fighter can still block. Throws never reach it.</li>
          <li>Silver Samurai at element level 2 or more gets the same ARMOR_ON from his power-up. Below level 2 the power-up gives him Super Armor's timed armour for 1152 frames instead.</li></ul>}
        more={<ul><li>pl_damage: once the hit's damage is taken (dm_data_set), any nonzero armor_flag goes to the armour's knock-back and hit mark and returns, before the reaction. A hit while held in a hold puts the fighter back on his feet (or into his jump) first.</li>
          <li>The shake is armor_move, run each frame while armor_flag or armor_timer_flag is set.</li>
          <li>Marvelous Mayhem's Armor feature gives any character this type: bit 0x40 of armor_flag, a bit the game never uses, is set only while pl_damage runs (tools/armor.py).</li></ul>}
        code={<><Code f="src/pl_dmg.c" l="263-273" fn="pl_damage" />, <Code f="src/s_pl32.c" l="1359-1368" fn="sp_armor_move" />, <Code f="src/s_pl32.c" l="266-280" fn="armor_glow" />, <Code f="src/s_pl2f.c" l="1694-1695" /></>}
        play={<>No hit stops Colossus's moves while it is on, and he can still block, so a throw is the only way to stop him without taking hits back.</>} />
      <Spec name="Heavy Armor" tags={['Zangief']} trigger="Any hit, on a fighter in Mecha Zangief's form: on the ground, in the air or in the middle of a move. No guard can start."
        numbers={<ul><li>Zangief's Mecha Zangief hyper combo sets armor_flag to ARMOR_HEAVY (0x80), and the next one clears it. Giant SonSon and King Servbot also have it. A tag-in clears it.</li>
          <li>Every hit is taken, as on Hyper Armor: its damage and hit mark, no hitstun, a shake.</li>
          <li>The fighter can't block at all: pl_guard_req_ck, pl_air_guard_req_ck, pl_guard_req_now_ck and pl_guard_ok refuse while ARMOR_HEAVY is set, and pl_damage skips its guard check. The computer doesn't guard either.</li>
          <li>Throws never reach it.</li></ul>}
        more={<ul><li>ARMOR_HEAVY also picks Mecha Zangief's own stance and walk pictures (animations +6), the slower walk_spd_armor_tbl, heavy hit sounds (heavy_se_tbl) and a screen quake on landing and on each step.</li>
          <li>guard_ng_timer (+0x1F0) also stops every guard while it is set, and the frame routine counts it down, but nothing in the game sets it. Marvelous Mayhem's Heavy Armor sets it to 2 every frame and takes hits as its Hyper Armor does, so no fighter takes Mecha Zangief's pictures or sounds (tools/armor.py).</li></ul>}
        code={<><Code f="src/s_pl01.c" l="3798-3799" fn="iron_move" />, <Code f="src/pl_dmg.c" l="204" fn="pl_damage" />, <Code f="src/pl_act.c" l="730-782" fn="pl_guard_req_ck" />, <Code f="src/pl_main.c" l="269" />, <Code f="src/pl_sub.c" l="776-781" fn="pl_walk_spd_set" /></>}
        play={<>Every attack on Mecha Zangief does its damage, since he can't block, but none stops him: the opponent trades hits or throws him.</>} />
      <Spec name="Abyss's hits" tags={['Abyss']} trigger="Any hit on one of Abyss's three forms (the boss, ids 0x18 to 0x1A)."
        numbers={<ul><li>ABYSS_CK sends every hit to abyss_damage, so the shared reactions (dm_tbl, dm_char_set, dm_air_char_set) never run for him: no knockdown, no launch, no dizzy, no air hit.</li>
          <li>A hit in his normal state or in the air goes on his armour count (abyss_jug, else jug) and he plays no reaction.</li>
          <li>A hit during one of his moves, or the knock-out blow, plays abyss_dm_zuri: 13/0, 13/1 or 13/2 by the hit's strength, as dm_char_set picks the standing upper-body reaction.</li>
          <li>Throws pass him by: catch_ck and the command-throw check return 0 for him.</li></ul>}
        more={<ul><li>So the rest of group 13 and groups 16 and 17 are never played for him. Most of those entries point to the same data as 13/0 to 13/2;
            the rest share data or pictures with animations he does play (13/28 in the first form has his walk back's pictures, 13/6 in the second his win pose's, 13/6 in the third his air guard's). Only 13/9 in the first form, a fall to the floor, is never seen.</li>
          <li>In the first and third forms 13/2 points to 13/1's data, so a heavy hit looks like a medium there.</li></ul>}
        code={<><Code f="src/pl_dmg.c" l="170-173" fn="pl_damage" />, <Code f="src/pl_dmg.c" l="2465-2521" fn="abyss_damage" />, <Code f="src/pl_dmg.c" l="1206-1224" fn="abyss_dm_zuri" />, <Code f="src/hit.c" l="331-333" fn="catch_ck" />, <Code f="src/pl_act.c" l="712" /></>}
        play={<>Nothing knocks Abyss down, launches him or dizzies him, and nothing throws him: damage and the armour count are the only ways through.</>} />
      <Spec name="Pushback" trigger="A ground hit or block slides the defender back by a step table."
        numbers={<table className="grid"><thead><tr><th>Strength</th><th>Distance</th><th>Frames</th></tr></thead><tbody>
          <tr><td>Light</td><td className="num">30 dots</td><td className="num">11</td></tr><tr><td>Medium</td><td className="num">54 dots</td><td className="num">16</td></tr>
          <tr><td>Heavy</td><td className="num">78 dots</td><td className="num">20</td></tr>
          <tr><td>0x40 (Chun-Li's s.HP and c.HP, Wolverine's c.HP, Hulk)</td><td className="num">110 dots (90 on a hit: the slide stops with the 11-frame reaction)</td><td className="num">20</td></tr>
          <tr><td>0x08 set, any strength</td><td className="num">68 dots</td><td className="num">12</td></tr></tbody></table>}
        more={<ul><li>Magneto's s.HK blocked twice by Ryu leaves Ryu 9 frames ahead but about 255 units (150 dots) away, and his
            blocked Shoryuken pushes Magneto about 220 units, so Magneto has to walk in before his punish (measured, with the
            follow-ups played out in the wake-up tests).</li>
          <li>Reach can beat the pushback: Magneto's s.LP throws a magnetic blast whose hit box runs 102 dots ahead of him (on the
            move itself, not a projectile); it hits Ryu's recovering stepping punch about 264 units away on its third frame,
            because Ryu's arm stays out through that recovery: his hurt box reaches 97 dots in front of him from the move's frame 27
            to its end, against 30 standing (read from the boxes).</li>
          <li>The blast passes over a crouch: against a crouching Ryu, Magneto's longest reach is his cr.LP, 133 dots (222 units). It
            punishes a crouching jab mash from about 195 units on frame 30, where the jab itself reaches only 70 dots (measured,
            chosen by the runner's punish step).</li>
          <li>After Ryu's stepping punch is blocked twice, Magneto is free on 71 and Ryu not until 77, so the blast hits his recovery
            on 74 across that gap (measured); walking in first would be too slow.</li></ul>}
        code={<><Code f="src/pl_dmg.c" l="699-720" fn="guard_back_set" />, <Code f="src/pl_dmg.c" l="872-912" fn="dm_back_move" /></>}
        play="In the corner the attacker is pushed back instead (unless the record has NO_ZU), on hit and on block. Pushback decides whether frame advantage can be used; a long reach can still punish across it." />
      <h3 id="hits-damage">Damage</h3>
      <Spec name="Damage" trigger="dm_calc, for each hit that isn't blocked."
        numbers={<><p>Base damage (out of 144 life, the same for everyone), then in order:</p><ol>
          <li>Combo scaling by the defender's hit count (the first hit counts as 1): <table className="grid"><tbody><tr><th>Hit</th><td>1–3</td><td>4</td><td>5</td><td>6</td><td>7</td><td>8</td><td>9</td><td>10</td><td>12</td><td>14</td><td>16+</td></tr>
            <tr><th>/32</th><td>32</td><td>30</td><td>28</td><td>26</td><td>24</td><td>16</td><td>14</td><td>12</td><td>8</td><td>4</td><td>1</td></tr></tbody></table>
            Hypers use their own table (32 for the first three hits, then slowly down); the second and third hypers of a DHC start at 24/32.</li>
          <li>+2/32 if the defender is a partner on screen (an assist, a counter, a DHC partner).</li>
          <li>The defender's damage taken: Ryu 32/32, Magneto 34/32.</li>
          <li>Low life: 24/32 at 36 or less, 20/32 at 19 or less.</li>
          <li>The damage setting, a team hyper's ×0.875, power-ups. At least 1.</li></ol></>}
        code={<><Code f="src/pl_dmg.c" l="298-424" fn="dm_data_set, dm_calc" /></>}
        play="Long combos do very little per hit after the 8th, so damage comes from hypers, which scale gently; low life makes a character harder to finish."
        note={<>This project's <Tool f="patches/damage_taken_cap.patch">damage_taken_cap</Tool> caps damage taken at 112.5% (Servbot excepted).</>} />
      <Spec name="Chip and red life" trigger="A blocked special or hyper chips; every hit leaves red life."
        numbers={<ul><li>Chip: the full damage calculation ÷ 8, at least 1; normals never chip; chip comes off both bars, so it never comes back.</li>
          <li>Red life: a hit takes ¾ of its damage off the red bar and all of it off the life, so a quarter of each hit is recoverable.</li>
          <li>Recovery only off screen: the first point about 300 frames after leaving, then 1 every 51. It is lost when the fighter becomes point again.</li>
          <li>Damage an assist takes on screen is all red.</li></ul>}
        code={<><Code f="src/pl_dmg.c" l="1020-1063" fn="guard_ef_set" />, <Code f="src/pl_dmg.c" l="2036-2066" fn="dm_red_set" />, <Code f="src/pl_dmg.c" l="2245-2264" fn="vital_red_recover" /></>}
        play="Tagging out a hurt character banks its red life, slowly; a snapback (300 frames of no recovery) or bringing it back in early loses it." />
      <Spec name="The hit record" trigger="Each attack points at a 28-byte record."
        numbers={<table className="grid"><tbody>
          <tr><th>0</th><td>damage</td><th>1</th><td>reaction (push back, launch, sweep, dizzy, slam…) and flags</td></tr>
          <tr><th>2</th><td>guard type, special 0x10, hyper 0x20</td><th>3</th><td>strength 0x70 (light, medium, heavy), element</td></tr>
          <tr><th>4</th><td>stun points</td><th>5</th><td>hit stop</td></tr>
          <tr><th>6</th><td>frames before an air recovery</td><th>7</th><td>extra lying-down frames</td></tr>
          <tr><th>8, 9</th><td>knock-back angle (32 steps: (40 − angle) × 11.25°, 0° = toward the attacker, 180° = straight away, 270° = straight down) and strength</td><th>0x0E</th><td>meter (0x40: none for the attacker)</td></tr>
          <tr><th>0x12</th><td>flags: no chip, no scaling, not a combo hit, no KO, launcher, air-combo ender</td><th>0x14</th><td>blockstun (0 = by strength)</td></tr>
          <tr><th>0x16</th><td>frames both fighters can't be hit or thrown after it</td><th>0x18</th><td>hits shown on the combo counter</td></tr></tbody></table>}
        code={<><Code f="include/pl_data.h" l="15-43" />, <Code f="data/hit_dt00.c" l="41-137" /></>}
        play={<>The <a href="moves.html">move viewer</a> shows every record of every character.</>} />
      <h3 id="hits-after">After the hit</h3>
      <Spec name="Stun and the stun pop" trigger="Each hit takes its stun points (byte 4, plus 0 to 2 at random) off a meter of 80."
        numbers={<ul><li>The meter refills to 80 after 60 free frames without a hit.</li>
          <li>A hit of under 20 stun can't take the last point: a meter at its stun or less (but not at 1) goes to 1, and the next hit with any stun empties it.</li>
          <li>At 0 the victim pops up <b>invincible</b> and goes straight to an air recovery: the game's anti-infinite. Only once per combo.</li>
          <li>True dizzy is a separate reaction (16) a few moves have: 150 frames, shortened by mashing.</li>
          <li>Specials and hypers carry almost no stun (Ryu's Hadouken: 0 a hit, measured), so a loop of specials never empties the meter.</li></ul>}
        code={<><Code f="src/pl_dmg.c" l="357-368" fn="dm_data_set" />, <Code f="src/pl_dmg.c" l="1331-1350" fn="dm_piyo" /></>}
        play="Infinite combos end themselves once enough stun has been dealt; light normals carry the most stun (4) and heavies the least (1)."
        note={<>This project's <Tool f="patches/infinite_rework.patch">infinite_rework</Tool> resets the meter to 40, so it empties in about half the hits.</>} />
      <Spec name="Launch" trigger="A hit whose reaction knocks the fighter flying (reactions 1, 2 and 21; in the air, most hits)."
        numbers="The record's angle and strength (bytes 8 and 9), moved by the two weights, give the speed: across strength × cos / 150 dots a frame, up strength × sin / 125, the strength from 400 to 4000. The attacker's own speed is added (up, all of it; half in a super jump). Then the speed falls 0.6875 dots a frame, from the frame after the hit stop."
        code={<><Code f="src/pl_dmg.c" fn="blow_spd_nml" />, <Code f="src/pl_dm.c" fn="dm_buttobi_fly" /></>}
        play="A Shoryuken's launch carries the Shoryuken's own rise: Ryu's adds 8 dots a frame up and 6 across to what the record gives." />
      <Spec name="Air recovery" tags={['automatic']}
        trigger="A launched fighter recovers on its own once its byte-6 timer (16 by default) has run out and it is falling fast enough."
        numbers="No input is read. The recovered fighter is in a super-jump state: unlimited air normals, guard allowed, specials not. He keeps the launch's speed until the recovery animation ends, then falls no faster than 10 dots a frame."
        code={<><Code f="src/pl_dm.c" l="298-344" fn="dm_buttobi_fly" /></>}
        play="Air combos end in an air-combo ender (an AERIAL_FINISH hit from a super jump), which sends the victim down unrecoverable." />
      <Spec name="OTG" trigger="A lying fighter can be hit in its 12-frame knockdown landing and after the 2 invincible frames of lying down."
        numbers="One OTG per knockdown: after it the fighter is invincible for the rest of that knockdown and gets up with a back roll."
        code={<><Code f="src/pl_dmg.c" l="142-151" />, <Code f="src/pl_dm.c" l="348" /></>}
        play="Any attack that reaches the lying hurt boxes can OTG; the classic is a low into a launcher. Throws can't take a lying fighter." />
      <Spec name="Combo words and the announcer" trigger="A combo of 3 hits or more ends, 30 frames after its last hit."
        numbers={<ul><li>The word by the combo's hits: 3, 4, 6, 8, 10, 30, 50 and 100 or more each have their own. 8 and 9 hits give VERY GOOD.</li>
          <li>Each word asks for an announcer line from bank 0x3D (<code>na_req</code>), by the table <code>ef12_se_tbl</code> (0x8C160AF0 on the disc): lines 16, 17, 19, 18, 20, 21, 22 and 23 in that order. Line 23, the 100-hit combo's, is "Marvelous!" (heard on a test disc that gave it to 8-hit combos).</li>
          <li>One word work for each side (<code>ef12</code>), run by <code>ef12_main</code> through a table of four states. A word is its kind in <code>size_top</code> (+0x13C) and <code>type</code> 3. Under the word, outside versus play and for a side a person plays, the combo's bonus points (<code>work3</code>).</li></ul>}
        more={<>Marvelous Mayhem's Tea Bag Balance (<Tool f="tools/teabag.py">teabag</Tool>) starts VERY GOOD and line 23 from the word work's own state routine, with no bonus line.</>}
        code={<><Code f="src/ef12.c" fn="ef12_hit_end" />, <Code f="src/sound.c" fn="na_req" /></>}
        play="The longer the combo, the bigger the word and the line." />
      <Warn>No wall bounce: the code has a bounce reaction for a few moves, but a launched fighter that meets the wall only stops. No guard break meter either.</Warn>
    </>,
  },
  {
    id: 'meter', title: 'Meter', body: <>
      <Spec name="Gain" trigger="Starting an attack, and landing a hit. Blocked hits give no meter to either side."
        numbers={<ul><li>One bar per side, 144 per level, up to 5 levels.</li>
          <li>Starting a normal, hit or miss: light 2, medium 6, heavy 8. Ryu's specials when they start: Hadouken 5, Shoryuken 10, Tatsumaki 10; throws 8.</li>
          <li>On a hit: the defender gains the record's amount (8 for specials and throws if unset); the attacker the same, scaled down through the combo (full, 30/32, 28/32, ½, ¼, then smaller). Hypers give the attacker nothing.</li></ul>}
        code={<><Code f="src/pl_dmg.c" l="603-641" fn="gauge_add" />, <Code f="src/pl_dmg.c" l="663-695" fn="dm_gauge_add" /></>}
        play="Pressing buttons builds meter; long combos don't build much more. Getting hit builds meter for the defender." />
      <Spec name="Hyper combo" trigger="Motion + two buttons of a pair, 1 level (3 for level-3 hypers such as Shin Shoryuken); checked before specials."
        numbers={<ul><li>Freeze: 46 frames (<code>hyper_ef</code>'s timer is 44; measured: <code>game_stop</code> set from 29 to 74 under Magneto's Magnetic Shockwave, from 30 to 75 under his snapback) in which the other side, its assist included, doesn't move, its timers stop and no hits are checked. Then the opponents not being thrown get 10 frames of hit stop; a hit in them sets its own (the snapback hits on their 5th frame). A snapback's flash is the same; the EM Disruptor, a special, has none.</li>
          <li>After the freeze the user can't be hit or thrown for 12 frames.</li>
          <li>No invincibility before the freeze from code; any would be its frames' boxes.</li>
          <li>From a special: during its active frames, or a move's own cancel window.</li></ul>}
        code={<><Code f="src/pl_sub.c" l="1200-1228" fn="pl_hyper_start" />, <Code f="src/hyper_ef.c" l="86-101" /></>}
        play="A hyper on reaction to anything thrown during the freeze. Shinkuu Hadouken has hurt boxes from its start; its safety is the 12 frames after the freeze." />
      <Spec name="DHC" trigger="During a hyper's active frames, the next partner's hyper motion."
        numbers="Up to 3 hypers. The partner flies in invincible and its hyper starts on landing; the second and third hypers do 75% (24/32) damage."
        code={<><Code f="src/pl_act.c" l="1690-1713" fn="pl_delay_hyper_ck" />, <Code f="src/pl_team.c" l="428-478" fn="change_hyper" /></>}
        play={<>The ludo.guide FAQ's "25% less damage" for a DHC'd hyper <Cite id="ludo" /> is this table.</>} />
      <Spec name="The hyper's dark screen and DHC window" tags={['hypers']}
        trigger="pl_hyper_start opens both for 16 frames; the hyper's own routine renews them every frame it runs and closes them when it ends."
        numbers={<ul><li>Each frame of the hyper: <code>delay_timer</code> = 2, <code>hyper_bg_tm</code> = 5; when nothing renews them they run out 2 and 5 frames later.</li>
          <li>The dark screen's colour is the hyper's place in a DHC run: 1 blue, 2 green, 3 red, and 4 white for a team hyper.</li>
          <li>Air hypers count as the jump's air special (<code>jump_com_cnt</code>): one per normal jump, any number in a super jump.</li></ul>}
        more={<ul><li><code>delay_timer</code> (+0x3F8) counts down every frame and clears <code>delay_flag</code> (+0x3F9, the DHC window) at 0; <code>hyper_bg_tm</code> (+0x328) does the same for the dark screen.</li>
          <li>At the hyper's end all four are set to 0 (Akuma's Tenma Gou Zankuu, Dan's ground Buraiken), or nothing renews them.</li>
          <li>The colour is the low four bits of <code>vs_sys_w-&gt;hyper_bg_req</code> (+0x76), read every frame. The Marvelous Mayhem feature <Tool f="tools/chun_li_shichisei.py">chun_li_shichisei</Tool> steps it through red, green, red and white in the last 64 frames of Chun-Li's Shichisei freeze.</li>
          <li>Dan's unused air Hisshou Buraiken (<code>sp_jburaiken</code>) does none of this: its screen and window would close 16 frames after the flash. Its hit count also reads <code>cg_prm</code>, which its animation never sets, so it would never end. The Marvelous Mayhem feature dan_air_buraiken finishes it by having its routine renew them every frame.</li></ul>}
        code={<><Code f="src/pl_main.c" l="284" />, <Code f="src/ef06.c" l="160-200" />, <Code f="src/s_pl1e.c" l="318-331" fn="tenma_ck" />, <Code f="src/s_pl1e.c" l="1644-1707" fn="tenma_wait" />, <Code f="src/s_pl23.c" l="2383-2450" fn="sp_jburaiken" /></>}
        play="A DHC is possible for as long as the hyper's routine keeps renewing the window, not just in the first 16 frames." />
      <Spec name="Multi-hit hypers on a standing opponent" tags={['hypers']}
        trigger="Each hit's record (byte 1, the reaction) decides whether a standing opponent is still reeling when the next hit comes."
        numbers={<ul><li>Dan's ground Hisshou Buraiken: records 0x42 to 0x4B are reaction 5, and all ten land mid-screen; against Ryu 4, 4, 4, 3, 3, 3, 3, 3, 3, 10 = 40 of 144.</li>
          <li>His unused air version uses record 0x4D at reaction 0: a standing Ryu recovers between kicks and guards every kick after the first.</li></ul>}
        more={<ul><li>On the ground, <code>buraiken_move</code> puts the opponent 64 px in front of Dan on the first hit. The damage is scaled by the combo count (<code>dm_hit_cnt</code>, +0x270).</li>
          <li>The air version holds Dan in place (no speed or gravity), a kick every 13 frames. Against a standing Ryu the combo count goes back to 1 on each kick, and mid-screen the knock-back slides him out of reach after one. In the corner ten kicks land, 4 each and 14, unscaled (50).</li>
          <li>Measured with 0x4D set to reaction 5 (0x85, the Marvelous Mayhem feature dan_air_buraiken): the ten kicks are one combo mid-screen and in the corner, even with Ryu guarding, and deal the ground version's 40.</li>
          <li>On an airborne opponent (his cr.HP launcher, then a super jump toward Ryu) the reaction-5 kicks hold Ryu where they meet him: started at his height all ten land, started just after take-off the first misses. A super jump straight up leaves Ryu about 290 units away, out of reach.</li>
          <li>dan_air_buraiken ends it on his j.HP (its animation, 11/2, played for the last hit) with record 0x4E set to reaction 18, the slam, at angle 18 (22.5° forward of straight down): a standing Ryu is knocked flat where he stands; in the air he reaches the floor 14 or 15 frames after the hit, about 100 units forward, and lies down.</li></ul>}
        code={<><Code f="src/s_pl23.c" l="1924-1963" fn="buraiken_move" />, <Code f="src/s_pl23.c" l="2393-2405" fn="jburaiken_init" />, <Code f="src/pl_dmg.c" l="385-424" /></>}
        play="A hyper's later hits only keep a grounded opponent if their reaction holds him; a fast flurry with a light reaction can be guarded after its first hit." />
      <Spec name="A shot from a work of its own" tags={['hypers']}
        trigger="A move asks for a shot's work (shlXX_YY_set) each time it fires; a work's routine (jmp_addr, +0x10) runs once a frame until it frees itself."
        numbers={<ul><li>The pool has 256 works of 0x1D0 bytes; <code>work_get</code> leaves the last 10 to <code>Pull_work</code>'s other callers.</li>
          <li>Morrigan's Finishing Shower (the Marvelous Mayhem feature <Tool f="tools/morrigan_shower.py">morrigan_shower</Tool>): 16 bats in bursts of 6, 12 frames apart; a punch pressed before the second burst leaves adds one, up to 20. Each leaves along her facing at 9 dots a frame, fanned 40° up to 20° down by its place in the burst (the first, faster bat level), flies straight 6 frames, then steers at its own point on the opponent, picked with the game's generator (<code>nlRand</code>) up to 12 dots across and 25 up or down from his middle, so each aims at his body. A bat turns at most 3° a frame, and gives up and flies straight off the screen once its point is more than 120° off its heading or turning on would take it more than 90° from the way it set out: from right above or beside him the bats miss. Each burst's sixth bat's record has <code>NO_CHIP</code>: guarded, the other bats chip 1 each. She holds her finish 48 frames, so a second Shower doesn't combo after the first. On the ground it is also a delayed hyper combo: during a partner's hyper the same command brings her in, and she does it as she lands. Against Ryu across the screen from a jump straight up, 14 of 16 hit as one combo, 41 damage; on the ground, 14, 41; mashed early, all 20, 47; guarded, 14 chips of 1; from a jump right over him, 5 hit, and from a super jump over him none.</li></ul>}
        more={<ul><li><code>shl03_00_set</code> (Morrigan's Soul Fist) returns nothing: r0 is left nonzero unless no work was free. The new work is the last on the shots' chain, <code>Work_chain_end[CHAIN_SHL]</code>, where <code>work_get</code> puts it.</li>
          <li>The air Soul Fist's flight (<code>shl03_00_jsoul_fly</code>) moves the work by its speed, bursts on a hit (<code>hit_flag</code> or <code>hit_box_no</code>) or below her floor, and is freed once it leaves the screen. morrigan_shower keeps that flight, gives each bat its own place, record, animation and point on the opponent on its first frame, and turns its speed toward that point every frame it flies.</li>
          <li>Its bats' animation (22/3) opens with 9 frames (11 game frames) with no boxes. A bat aimed only once, as it leaves, flies to where a knocked-away opponent was, and part of the barrage misses. Turning at most 3° a frame, a bat follows a knocked-away Ryu; a super jump forward as she spreads her wings, from 300 units away, makes them all lose him.</li>
          <li>A delayed hyper combo is read by the partner's <code>pl_tbl[13]</code> (<code>TBL_DELAY_CK</code>), which <code>pl_delay_hyper_ck</code> runs during the point's hyper, never by its command check (<code>pl_tbl[1]</code>): a new hyper is a delayed hyper only if that entry checks its command too. It sets <code>delay_sp_type</code>, which <code>act_change_hyper_move</code> starts once the partner lands, so a delayed hyper always starts on the floor. A partner coming in has <code>team_type</code> 6, and its hyper keeps <code>stop_move_flag</code> set to the flash so it moves through the point's.</li>
          <li><code>shl03_00_set</code>'s last argument only goes into the work's <code>sub_type</code> (+0x21), which <code>shl03_00</code> never reads: morrigan_shower keeps each bat's launch point, its place in the burst, whether it is the first and the way it set out there. A bat's burst is 22/4 (<code>pl_char_set(Char_Super, 4)</code>); the air Soul Fist's is 21/14, and 22/6 is one of Morrigan's own poses, with her voice.</li>
          <li>Her flash stops the fight for 36 frames, and her own routine doesn't run in them, so no bat leaves until the stop ends; the opponent then has 10 frames of hit stop, and the first bat leaves with 6 of them left.</li>
          <li>A dot is 1.667 units across and 2.143 up, so an aim at a fixed speed is worked out in dots and turned back into units.</li></ul>}
        code={<><Code f="src/shl03_00.c" l="13-24" fn="shl03_00_set" />, <Code f="src/shl03_00.c" l="175-197" fn="shl03_00_jsoul_fly" />, <Code f="src/hit_work.c" l="73-77" fn="work_get" /></>}
        play="A shot aimed once, as it leaves, misses an opponent the barrage has knocked away; one that steers follows him. One that can turn only so sharply can still be dodged." />
      <Spec name="A ground hit's slide" tags={['hypers']}
        trigger="A hit with reaction 0 (dm_zuri) on a standing or crouching opponent pushes him away along the ground."
        numbers={<ul><li>The slide is the step table of the record's strength (<code>guard_back_set</code>, as a guard's): 30 dots for light, 54 for medium, 78 for heavy. Measured: a heavy hit from a shot slides Ryu 130 units.</li>
          <li>If the striking work's <code>atck_attr</code> (+0x1AC) has <code>ATR_BACK_WORK</code> (0x1000), the slide is a speed instead, <code>back_spd_tbl</code> by the record's power (byte 9) and the two weights, slowed each frame, away from that work. morrigan_shower's first bat has it, with power 0 and the heavy strength: Ryu takes the 24-frame heavy reaction on his feet and moves under 10 units.</li></ul>}
        code={<><Code f="src/pl_dmg.c" l="1193-1200" fn="dm_zuri" />, <Code f="src/pl_dmg.c" l="700-722" fn="guard_back_set" />, <Code f="src/pl_dmg.c" l="818-833" fn="back_set_catch" /></>}
        play="A heavy hit's stun is long, but its slide also carries the opponent out of reach of anything aimed where he stood." />
      <Spec name="Crossover counter" trigger="← ↙ ↓ + A1 or A2 while guarding on the ground in blockstun, 1 level."
        numbers="The partner comes in as the new point: 44-frame freeze, invincible coming in and for 30 frames after. No meter gained during it."
        more={<ul><li>The motion must be entered while guarding (<code>act_st</code> N_GUARD, on the ground) and the counter comes only in block stun (<code>guard_timer</code> not 0): the hit stop and the guard stun of each blocked hit, 12 + 18 frames against Captain Corridor.</li>
          <li>Also needed: no partner of the caller's on screen (<code>be_cnt</code> 1) and slot 1's <code>vital_red_wait</code> at 0.</li>
          <li>Not from the recovery of one's own normal: that is N_NML_ATCK, and there is no guarding in it (<code>guard_ck</code> needs N_GUARD already, and auto-guard is refused while the move's own frames are on). Not in Flight either: no guard while flying.</li></ul>}
        code={<><Code f="src/pl_com.c" l="482-513" fn="vcounter_ck" />, <Code f="src/pl_team.c" l="341-367" fn="change_vcounter" />, <Code f="src/pl_dmg.c" l="437" fn="guard_ck" /></>}
        play="The only guard cancel into an attack. Magneto's are EM Disruptor, the light Hyper Grav and the launcher (by his assist type)." />
      <Spec name="Team hyper" trigger="A1+A2 within 2 frames, on the ground, 1 level per member."
        numbers="Members = levels, up to 3; damage ×0.875 with 2 or more. Magneto's is Shockwave (α) or Tempest (β, γ); Ryu's Shinkuu Hadouken or Shinkuu Tatsumaki."
        code={<><Code f="src/pl_com.c" l="289-321" fn="pl_v_combi_ck" />, <Code f="src/s_pl2c.c" l="1420-1436" fn="pl2c_sp_unison" /></>}
        play="It is checked first of all commands, so A1+A2 never calls an assist." />
    </>,
  },
  {
    id: 'team', title: 'Team', body: <>
      <Spec name="Assists" tags={['α', 'β', 'γ']} trigger="Tap A1 or A2: the call fires on the release, if it comes within 15 frames of the press."
        numbers={<ul><li>The partner flies in from 640 u off screen and lands about 20 frames later, invincible on the way in, at its type's offset in front of the point.</li>
          <li>While attacking and in its 41-frame exit pose it can be hit, takes +2/32 damage, all red, and can't block or be thrown.</li>
          <li>No cooldown timer: it must have left the screen, and it can't be called while its earlier hits are still part of the opponent's combo.</li>
          <li>Magneto: α EM Disruptor (heavy), β Hyper Grav (<b>light</b>), γ launcher. Psylocke α: the heavy Psy-Blade.</li></ul>}
        more={<ul><li>The offsets in front of the point for Ryu: −48, 80, 16 dots.</li>
          <li>It looks at its point once, on the frame it lands: if the point's <code>routine_1</code> is PL_CAUGHT (being
            thrown) or PL_DAMAGE (hit stun, a launch, a knockdown) it stands and leaves without attacking; otherwise, guarding
            included, it starts its type's move, and nothing checks the point again: the move plays out whatever happens to the
            point after. Hitting the assist itself is the only way to stop it then.</li>
          <li>Measured with Captain Commando (β), called in Ryu's get-up and landing on 23: a single cr.LK hit on frame 1 holds
            Ryu in hit stun to 22, so he is free on 23 and the Corridor comes; a chained hit, a sweep, a launch or a throw on 4
            keeps Ryu hit or thrown on 23, and Captain leaves on 24; Ryu hit on 35, after the landing, and the Corridor still hits
            Magneto on 37; Captain hit on 33 or 36 stops the Corridor and he leaves. True Reversals changes none of it (it buffers
            attack buttons only, and doesn't touch the landing check).</li>
          <li>An assist leaving (act 28, N_CHANGE) can still be hit as he goes. Measured with Captain leaving from 24:
            Magneto's normals hit him up to 41 frames into his leave. A snapback's or a hyper's flash stops the other side
            (46 frames, then 10 frames of hit stop: <code>hyper_ef.c</code>), Captain with it, so a snapback hits him up to 85
            screen frames into the leave, about 30 of his own. A double snapback is a snapback (↓↘→ + A1 or A2, one level) that hits both the
            point and the assist, on its own or at the end of a chain. After the meaty
            cr.LK hit (standing or low), LP again (the cr.MP chained to it) cancelled into the snapback does it against every
            answer of Ryu's, 10 damage to Captain; against a crouching Ryu the snapback reaches only Captain. After the front
            tri-jump's ↓+LK hit, cr.LP → cr.MP hits Ryu and Captain together on 37 and pops them up; the snapback pressed 24
            or 25 frames after Magneto lands (on 14) cancels it and hits both on 99 or 100, against a crouching Ryu as well.
            Pressed a frame sooner it reaches only Captain against the crouch; 26 or 27 frames after, the motion is lost; from
            28, after the cr.MP's recovery, it hits both again (measured). Where Psylocke's
            blade (A1 in the chain) has launched both, the snapback cancelling the cr.MK catches them together in the air. The
            explorer's starts the frame after her last blade hit: on 38 after the meaty and the slp (her last hit on 37), 43 after
            the late (42), 53 after the cross-up tri-jump (52); it hits both after its flash, on 95, 100 and 110. Started two
            frames later after the meaty and the slp, or one after the late, it hits Ryu alone; one later after the tri-jump it
            misses both; started earlier it is under way while her blade still hits (measured, <code>test_wakeup_hit.py</code>
            'snp probe'). Captain, in hit stun beside Ryu from the blade (about 22 dots on Magneto's side, 24 after the late,
            level with him after the tri-jump), is launched with him. After the dash over (Dash+A) with the call, the blade
            launches Ryu alone: he lands on 46, and from 23 Captain stands about 38 dots from him on Magneto's side. The
            snapback freezes both sides 8 frames after it starts, so it has to start by 37 to hold Ryu in the air. Magneto, down
            from the air dash → on 36, is 178 dots from Ryu: started on 37, the earliest, it reaches Captain (140 dots) but
            not Ryu. An air dash ↘ on −10 instead lands him on 23 about 110 dots behind Ryu, and a snapback pressed from 24 to
            33 hits both; but then he is low behind Ryu on frame 1, and the True Reversals Shoryuken turns and hits him on 4
            (measured).</li>
          <li>A light that touches only the assist sets <code>hit_flag</code> too, so it chains: Magneto's cr.LP that whiffs Ryu
            and hits Captain chains into the cr.MP (measured).</li>
          <li>The point can call during his own normal. Measured with Psylocke (α, Psy-Blade) called by Magneto: A1 and LK
            pressed together on frame 2 of a meaty cr.LK that hit chain the cr.MK (it hits on 14) and bring Psylocke in from
            frame 4; her blade starts on 26 and hits Ryu on 30 and 37, launching him, so Ryu is in hit stun from 1 to 85: one
            combo. After the cross-up j.HK hit, the same call on landing (16) with cr.LK → cr.MK hits on 20 and 33, and her
            blade on 44 and 51.</li>
          <li>For one frame the called assist stands on his point's own spot, and his body counts: an opponent beside the point is pushed out to where
            the two bodies no longer overlap. Captain Commando pushes Storm out to 93.3 units from him and Psylocke to 80, up to 17 units in one frame (measured). It can
            take a close hit or a throw out of reach.</li>
          <li>The jump in (<code>pl_assist_in_set</code>) starts 64 dots up and 640 units behind, crosses in 21 frames and falls
            0.75 dots a frame more each frame, its rise set to come down in 20: the assist is down on its 21st frame (Captain
            Commando called on 1 lands on 23, measured). Captain's Corridor as an assist takes record 64 of his file
            (<code>shl38_00_corridor_init</code>): hit stop 12 and guard stun 18, so a fighter blocking it on 37 is free on 68
            (measured).</li></ul>}
        code={<><Code f="src/pl_com.c" l="325-421" fn="partner_ck" />, <Code f="src/pl_act.c" l="1080-1097" fn="pl_assist_in_set" />, <Code f="src/pl_main.c" l="1637-1655" fn="act_change_assist_move" />, <Code f="src/s_pl2c.c" l="1456-1474" fn="pl2c_sp_assist" />; measured: <code>tests/autotest/test_assist_rule.py</code>, <code>tests/autotest/test_wakeup_hit.py</code></>}
        play={<>An assist's attack counts for proximity guard and keeps attacking while the point does something else: it covers
          a reversal, extends pressure, and makes high/low mix-ups (<a href="#explorer">explorer</a>).</>}
        note={<>3pwood's FAQ gives Magneto's β as the short (LK) Hyper Grav <Cite id="faq3p" />; a SuperCombo extract says HK <Cite id="scMag" />.
          The code sets <code>atck_level = 0</code>, the light version.</>} />
      <Spec name="Tag" trigger="LP+LK (partner 1) or HP+HK (partner 2) on the same frame, on the ground and free."
        numbers="The outgoing fighter is invincible; the change happens 17 frames after the input; the incoming one does its tag-in attack and can be hit doing it. Refused with a partner on screen, so never once an assist has been called. The outgoing fighter's partner number (team_no) changes as the tag starts, and from then on it doesn't read the pad (a partner on screen as an assist doesn't either)."
        more={<ul><li><b>When it is refused:</b> in the air, lying down, in the get-up, with the partner out, and while any partner is on the
            screen (<code>be_cnt</code> above 1). Measured: LP+LK after calling an assist does nothing, with True Reversals or without.</li>
          <li><b>On wake-up (measured, Ryu to Captain Commando):</b> in the original game the earliest press that counts is frame 2, and
            the tag starts there. An earlier one is lost: on frame 1 it gives a normal, and holding the buttons does nothing. With True
            Reversals a press on exactly frame 1 starts it on frame 1; one held or pressed sooner still does nothing.</li>
          <li><b>Safe going out:</b> attacks and throws pass through him from the tag's first frame. In the original game that is a frame
            too late for a meaty; from frame 1 it goes through every setup.</li>
          <li><b>The partner isn't safe:</b> Captain Commando is on screen from frame 19, his kick arrives on 28 to 33, he lands on 49 and is
            free on 89. Blocked on 31, it leaves Magneto free on 59, 30 frames ahead: his s.LP, s.HP, s.HK, dash cr.LK and dash launcher
            all land (measured).</li>
          <li><b>What it beats:</b> a cr.HP or a throw attempt, whose s.HP leaves Magneto still recovering when the kick arrives, and
            Psylocke's blade: the kick hits her.</li>
          <li><b>It is the same for the whole cast (measured, all 55 others against Magneto):</b> with True Reversals the kick arrives on 25 to 34 whoever tags,
            hits after a cr.HP, a throw attempt or an EM Disruptor, and is blocked and punished after a light meaty, a tri-jump or a shimmy.</li>
          <li><b>Armour (Hulk, Juggernaut, Sentinel):</b> it takes the meaty's hit on frame 1, and in the original game the tag still starts on 2. The hit stop
            holds it back, so the kick arrives on 46 to 49, and Magneto blocks and punishes it. Until the hit stop ends he can still be hit: the later hits
            of Iron Man's Unibeam (on 16) and Storm's Typhoon (on 8 or 9) break the armour and stop the tag (measured).</li>
          <li><b>A kick that misses is punished too:</b> it passes under Iron Man's instant overhead, and he lands and hits the partner, who
            is still recovering (on 57 with True Reversals, measured).</li></ul>}
        code={<><Code f="src/pl_com.c" l="424-464" fn="pl_change_ck" />, <Code f="src/pl_team.c" l="238-265" fn="change_tag" />; measured: <code>tests/autotest/test_wakeup_tag.py</code>, <code>test_pair_tag.py</code></>}
        play={<>It is checked before the normals, so LP+LK never gives a kick on the ground. As a wake-up it is the <a href="#explorer">explorer</a>'s Raw tag row: it
          gets the point out, at the price of a partner who can be punished.</>} />
      <Spec name="Snapback" trigger="↓ ↘ → + A1 or A2, 1 level (paid hit or miss)."
        numbers="On hit the point is sent out and the chosen partner (A1 slot 1, A2 slot 2) comes in; the one snapped out can't come back or recover red life for 300 frames."
        more={<ul><li><b>Double snapback:</b> the snapback hits the point and the called assist both. The change waits for the assist: the point
            goes and the chosen partner comes in 30 frames after the assist is off the screen, with A1 or A2 (measured).</li>
          <li><b>The assist left behind, Magneto on Captain Commando (measured):</b> Magneto is free 31 frames after the snapback's hit. Captain comes down 47 to 51
            after it, starts to leave at 60 to 64 and is off the screen at 75 to 79. A dash and a cr.LK pressed 18 frames into it hits him as he lands,
            still in hit stun, and chains into the cr.HP launcher. Then the cr.HP again each time he falls past y 320, every 54 to 60
            frames, until he is KO'd: on launcher 11, 634 frames after the snapback's hit (Ryu as the assist 653). While he is on the stage the partner can't come in.</li>
          <li><b>Storm, Iron Man and Sentinel do it too (measured):</b> their s.HK launches the assist again each time he falls. The KO comes on launcher 11 or 12 for Storm,
            12 for Iron Man and 7 for Sentinel. It works after 729 of Storm's 752 different double snapbacks, 271 of Iron Man's 281 and all 382 of Sentinel's. Storm's misses are
            20 cross-up tri-jumps and 3 dashes.</li>
          <li><b>Storm's ways into it from a cr.LK (measured on every defender):</b> cr.LK → cr.MP into the snapback catches both where the defender is wide enough: 90 of 150 meaties.
            Captain Commando lands beside her on frame 23 and pushes her back 34 dots. Ryu then stands 237 away, and the snapback reaches him up to about 235. cr.LK → cr.MP with Psylocke's call,
            then the snapback as both fall from her blade, has no such limit: together they cover 142 of the 150, and all 178 late lows.
            A late low can also be cancelled straight into the snapback a few frames after it hits.
            The 8 meaties left are against small characters: Servbot, SonSon, Roll, Felicia and Sakura.</li>
          <li><b>Iron Man's cr.MP pops the defender up a little (measured):</b> with the assist called, the s.HK after it can reach the assist alone, and the defender lands and recovers.
            cr.LK straight into s.HK launches him.</li>
          <li><b>Why he can't get out:</b> an assist can't guard. After a launcher his hit stun ends 42 frames after the hit, still in the air, and the next
            launcher meets him before he lands, or, midscreen after the dash with Psylocke's call, just as he does. His stun meter moves 1 or 2 of 80 a launcher, so no dizzy comes before the KO, and Magneto has recovered 43 frames after his hit. In the corner the push
            doesn't matter. Midscreen Magneto walks in under him, and loses him if he stands still.</li>
          <li><b>What lets him leave:</b> being knocked to the floor, as an air combo into the slam does, or landing. He then runs off and the partner comes in.</li>
          <li>It works the same with Captain knocked to either side, and after each route into the snapback: his light alone, a chain, or Psylocke's blade.
            The EM Disruptor, the Hyper Grav, a tri-jump and a super jump from his first free frame don't reach Captain.</li>
          <li><b>Ways into it, Magneto (measured on every defender):</b> cr.LP again (the cr.MP) chained to his light and cancelled into the snapback, or
            Psylocke's blade first. After the cr.HP only the blade works: the cr.HP doesn't cancel into the snapback, the button calls Psylocke, and
            the snapback catches the defender as he falls from her blade. With Captain on the screen her blade meets him instead. The s.HP does cancel
            into it, but the defender has flown out of its reach.</li></ul>}
        code={<><Code f="src/pl_com.c" l="523-537" />, <Code f="src/pl_team.c" l="511-528" fn="change_snap" /></>}
        play="With no meter the same input is an assist call (on the release)." />
      <Spec name="Who is the point" trigger="Each character's team_no (+0x411): 0 the point, 1 or 2 a partner."
        numbers={<ul><li>It changes the moment the point stops being the point: a tag (as it starts), a snapback, a crossover counter, a knock-out (the knocked-out point gets 2, the incoming partner 0).</li>
          <li>The game's own frame reads the pad and the commands only for team_no 0: the input refresh runs for the point alone, never for a partner on screen as an assist.</li>
          <li>Training leaves 1 life instead of a knock-out while <code>Sys-&gt;no_ko_flag</code> (+0xA6) is set.</li></ul>}
        code={<><Code f="src/pl_team.c" l="238-265" fn="change_tag" />, <Code f="src/pl_team.c" l="341-367" fn="change_vcounter" />, <Code f="src/pl_team.c" l="511-528" fn="change_snap" /></>}
        play="Anything that follows the point (the pad, the command reader, a mode like Custom Combo) has to watch team_no, not the character slot."
        note={<>The Marvelous Mayhem feature <Tool f="tools/variable_cross.py">variable_cross</Tool> gives its partners team_no 0 for their own frames, so two characters of a side are at 0 then, and when its time is up team_no is swapped between the point and the called partner. <Tool f="tools/tandem.py">tandem</Tool> does the same for the one partner that plays the recorded moves, and never swaps. <Tool f="tools/custom_combo.py">custom_combo</Tool> ends Custom Combo for any character whose team_no leaves 0, and for the point when Variable Cross starts.</>} />
      <Spec name="Incoming character" trigger="After a KO or a snapback."
        numbers="Falls in from above the screen edge in a falling-jump state: one air attack, no air dash; 22 frames without specials; can't be normal-thrown for 30 frames; can be hit on the way down."
        code={<><Code f="src/pl_team.c" l="270-302" fn="change_in" /></>}
        play="The incoming mix-up: the defender can block only so much in a normal jump."
        note={<>This project's <Tool f="patches/incoming_super_jump.patch">incoming_super_jump</Tool> brings the incoming character in a super jump instead.</>} />
    </>,
  },
  {
    id: 'move', title: 'Movement and defence', subs: [['move-ground', 'Ground and air'], ['move-def', 'Defence']], body: <>
      <h3 id="move-ground">Ground and air</h3>
      <Spec name="Walk and dash" trigger="Stick forward or back; a dash is forward twice, back twice, or LP+HP on the same frame (back held: back dash)."
        numbers={<ul><li>Walk: Ryu 4 forward and 3 back dots a frame; Magneto 3 and 2.5.</li>
          <li>Ryu's dash: about 37 frames and 312 u; back dash about 33 frames and 330 u. Magneto's: 25 frames at 20 u a frame (about 500 u) then a 16-frame stop; back 25 frames at 21.7 u.</li>
          <li>Every frame of a dash can turn into another dash, a super jump, a normal, a guard, a jump or a crouch; specials too. No throw during a forward dash or for 5 frames after it.</li>
          <li>The back dash has hurt boxes throughout: no invincibility.</li></ul>}
        more={<p>Sentinel (measured): he walks 5 u a frame in strides with stops between them, 40 u in the first 22 frames and 100 in
          46; his dash moves 13.3 u a frame for 21 frames (285 u), from 3 frames after the second tap shows.</p>}
        code={<><Code f="src/pl_com.c" l="55-113" fn="pl_dash_ck" />, <Code f="src/pl_main.c" l="671-694" fn="act_dash" /></>}
        play="Magneto's dash crosses most of the screen and can stop into anything: the start of his high/low game." />
      <Spec name="Jump" trigger="Up held (not pressed): a jump starts on any frame up is held."
        numbers={<ul><li>4 pre-jump frames on the ground first (Zangief 5): the fighter can be thrown there, and the guard check still runs (with back held).</li>
          <li>From the first pre-jump frame the hurt boxes are the jump's: Ryu's is one box 30 to 90 dots up. A low passes under every frame of a jump, its pre-jump frames included.</li>
          <li>Ryu: up 9.5 dots a frame, gravity 0.42, about 46 frames; Magneto 9.19, 0.47, about 40.</li>
          <li>Up still held on landing jumps again: the landing picture shows for one frame, then the next pre-jump (measured: Ryu
            holding up-back lands on 52 and is in the air again on 56, straight up at the edge of the screen). A forward jump that
            crossed over turns first, one frame.</li>
          <li>Up-back held with an attack of the other side out guards in the air with no contact, from the jump's second frame in
            the air: the guard's start (7 frames for Ryu), one frame of its hold, then the jump's fall to the landing; the flight
            doesn't change (measured: Ryu against the late cr.LK).</li>
          <li>An air normal can be pressed on the first frame in the air.</li>
          <li>One air normal per normal jump (a chain refunds it); after an air normal or air special the jump can't air-guard, and after an air guard it can't attack.</li>
          <li>A missed air normal falls about 20 dots further before landing.</li>
          <li>An air normal whose animation ends in the air drops back into the fall, which speeds up by 0.375 dots a frame
            whatever the jump's own gravity (measured: Magneto's instant overhead j.LK, blocked on 1, falls from 23 and lands on 52).</li></ul>}
        more={<ul><li>Ryu's jump box is box set 6; standing, his lowest box reaches the floor. Once the jump has left the ground the box
            rises with it: Magneto's late cr.LK, active on 6, two frames after Roll's and Servbot's jumps leave the ground, passes
            under them, as Guile's, Jin's, Sentinel's and Tron's late lows pass under Ryu's (measured).</li>
          <li>The speeds are per character in <code>jump_spd_tbl</code>: for each of the three directions the rise, the fall, the
            sideways speed and its change, in 1/256 dot (Ryu straight up: 2432 and −108; Zangief 2304 and −136; Anakaris 688 and −15).
            Each frame the position takes the speed before the fall is added to it, so after n frames in the air the feet are
            n·v + g·n(n−1)/2 (over 256) dots up.</li>
          <li>Sideways, the direction (<code>jump_dir</code> −1, 0, 1) picks the entry and the animation (1/0 straight up, 1/1 forward,
            1/2 back): Ryu 960 forward and 1056 back, 3.75 and 4.125 dots a frame (×5/3 game units); Zangief 768 both ways; Hulk and
            Gambit 640 back. Measured from the first airborne frame at those speeds; the sideways change in the table shows no effect over 12 frames.</li>
          <li>A forward jump is stopped by the opponent's push box while the two overlap in height: the airborne fighter alone is
            pushed out (<code>pl_push</code>), using his air push box (<code>hit_box_tbl[PUSH_BOX + STANCE_AIR]</code>). Akuma's
            forward jump holds 46 dots from Magneto (16 + 30) on frames 6 to 9, then goes on once his air push box is above
            Magneto's standing one (measured).</li>
          <li>Each jump picture has its own hurt boxes: Hulk's pre-jump boxes reach the floor, his airborne one is 58 to 140 dots up,
            so Magneto's s.HP after a frame-4 throw catches his jump on 12, not 9 (measured). Ryu's, Jin's and Gambit's stay one box
            throughout.</li>
          <li>Nothing waits for height: <code>jump_atck_ck</code> only counts the air normals and air guards used.</li></ul>}
        code={<><Code f="src/pl_main.c" l="520-540" fn="act_jump" />, <Code f="src/pl_act.c" l="780-797" fn="pl_guard_ok, jump_atck_ck" />, <Code f="src/pl_sub.c" l="739-765" fn="pl_jump_spd_set" />, <Code f="src/pl_sub.c" l="544-640" fn="pl_push" />, <Code f="src/chrmove.c" l="189" fn="jump_spd_tbl" />, <Code f="src/move_sub.c" l="35-39" fn="move_pos_spd" /></>}
        play={<>Jumping up or up-forward on wake-up beats a meaty low: the jump has its legless box on frame 1. It loses to a meaty
          high or mid and to a throw on frame 4, the last pre-jump frame. Up-back with an attack out is a standing guard, which a
          low beats (see <a href="#wake-jump">the jump start</a>).</>}
        note={<>Mazroth's FAQ calls the air-guard limit the normal-jump guard break <Cite id="faqMaz" />. This project's <Tool f="patches/throw_tech_super_jump.patch">throw_tech_super_jump</Tool> and incoming_super_jump put those falls in a super jump.</>} />
      <Spec name="Super jump" trigger="Down, then up within 15 frames; or up held as a launcher hits."
        numbers="Up 16 dots a frame; no steering for 7 frames; unlimited air normals and air guards; the first hit taken slows the rise. Some air normals clear the super jump: Dhalsim's ↓ + HP and ↓ + K drills, Morrigan's, Wolverine's and Bone Wolverine's ↓ + HK, Doom's j.HK, Jin's j.HK and the dives of Zangief, Anakaris, Rogue, Hayato, Shuma-Gorath, War Machine, Iron Man and Thanos. Most end on the ground. One that leaves the fighter in the air (a bounce off a hit or block, a drill whose time runs out, Jin's j.HK every time) leaves a normal jump's fall with the air normals and air guard it had left, usually none (Dhalsim's ↓ + HP from a super jump: none, measured). Chun-Li's stomp gives a fresh normal jump on contact."
        code={<><Code f="src/pl_com.c" l="203-286" fn="pl_sjump_ck, pl_sjump_set" />; measured: <code>tests/autotest/test_wakeup_hit.py</code> (PSY_FU, the 'hk probe' tests), <code>test_wakeup.py</code> (LAUNCH)</>}
        more={<><p>Measured: Magneto's cr.HP launcher hitting Ryu on frame 1 (hit stop to frame 11), with ↑ held through the hit
          stop: his super jump's pre-jump is frames 12 to 15 and he is in the air from 16, whatever Ryu was doing as he got up
          (a hit confirm). His j.LK pressed on 20 hits Ryu on 22. The infinite's setup, the explorer's confirm: j.HK pressed on
          17 hits Ryu on 23 (Magneto 112 dots up, Ryu 157) and knocks him away; the air dash ↘ (LP+HP) pressed on 25, in the
          j.HK's hit stop, moves from 32, down to 17 dots up by 47 and on at that height to 57, and Magneto lands on 67, about
          180 dots further forward. Pressed before the j.HK hits (4 or 6 frames after it is pressed), the dash cancels the j.HK and nothing
          lands. Ryu hits the floor on 49 about 125 dots back, rights himself in the air (action 15) and lands on 81, about 175
          dots beyond Magneto. Heights in the explorer's traces are about 2 game units a dot up, 5/3 across.</p>
          <p>The 15 frames count from the first frame <code>pl_sjump_ck</code> sees ↓ with no window open; a ↓ held longer opens
          the next window only once that one runs out. Measured: with ↓ still held from his A1 + cr.MK chain, ↓ ↗ on Magneto's
          first free frame gives a plain jump; with the lever let go 6 frames before, the same ↓ ↗ gives the super jump
          (take-off 3 frames, in the air 3 frames after that).</p>
          <p>Measured follow-ups once Psylocke's Psy-Blade (A1, called with the chained cr.MK) has launched Ryu, Ryu crouch
          guarding: close, the super jump with j.LK pressed 6 to 12 frames after Magneto is free hits Ryu in the air (8 frames:
          the hit 10 frames after he is free, 3 damage), after his meaty or late cr.LK, s.LP, and both tri-jumps. After the
          front tri-jump with the call the blade doesn't launch Ryu and nothing follows. Far, after a dash, assist, jump over:
          a dash as Magneto lands and cr.LK 12 frames later hits Ryu as he comes down (frame 50, 4 damage). After his own
          Psylocke setup the dash waits 20 frames and the cr.LK comes 16 after it (frame 47): earlier, Ryu is still in the
          air and it misses.</p></>}
        play="Air combos happen in super jumps; a super jump is also the safe way to block in the air." />
      <Spec name="Instant overhead" tags={['per character']}
        trigger="A jump, and an air normal pressed on its first frame in the air, against a crouching guard."
        numbers={<ul><li>Air normals are guarded overhead (guard type 2). One reaches a crouching guard when its hit box, at the height
            the jump has risen to by its first active frame, comes below the top of the guard's boxes. Ryu's crouching guard tops out 68 dots up.</li>
          <li>Against Ryu some characters have one and others, Magneto (j.HK, 83) among them, don't.{' '}
            <Info title="Instant overheads against Ryu" label="list">
              <p>From the disc data and <code>jump_spd_tbl</code> (the lowest-reaching air normal; its first active frame in the
                air): it reaches for Sentinel (j.HK, 14 dots up on its 11th frame), Anakaris (j.HP, 17), Servbot (22), Amingo (51),
                Iron Man (54), Tron (55), Roll (57), Morrigan (j.LP, 58), Thanos (58), Hulk (61), Felicia (62), Strider, Wolverine,
                Bone Wolverine, War Machine and Shuma-Gorath (63), Captain America, B.B. Hood and Sakura (65), Spiral (66), Mega Man
                and Jin (67).</p>
              <p>It doesn't for the rest, among them Magneto (j.HK, 83) and Storm (j.LK, 84), Ryu himself (79) and Cable (100).
                Spider-Man (57) and Silver Samurai (55) come low enough but don't reach far enough forward.</p></Info></li>
          <li>The defender's height matters: Magneto's j.HK (first active 7 frames into the jump) reaches only the tall crouching
            guards, Hulk, Tron, Juggernaut, Sentinel and Thanos.</li></ul>}
        more={<ul><li>Counted with the press on the first frame in the air; a frame later puts the box about 7 dots higher, so the cases
            within a few dots of 68 are close calls.</li>
          <li>Against Ryu's Shoryuken (L) with True Reversals the rising normal's own boxes count, frame by frame: its hit boxes meet
            the instant overhead's hurt boxes on frame 4 for Amingo, Anakaris, Wolverine, Thanos and 11 more, but only on 8 for
            Captain America, Hulk, Jin, Morrigan, Strider and War Machine, risen clear of its first active boxes (measured).</li></ul>}
        code={<><Code f="src/pl_sub.c" l="739-765" fn="pl_jump_spd_set" />, <Code f="src/pl_act.c" l="791-797" fn="jump_atck_ck" />, guard types from the hit records (byte 2); <Tool f="web/src/design/allchars.ts">allchars.ts</Tool> works it out per pair</>}
        play="A fast-rising, low-reaching air normal is a high/low mix-up without a meter or an air dash. Magneto's comes from the tri-jump instead; Storm and he have no instant overhead against Ryu." />
      <Spec name="Ground overheads" tags={['per character']}
        trigger="A stand or crouch normal whose hit record is guarded overhead (guard type 2), usually a stick + button."
        numbers={<ul><li>From the disc data: Ryu →+HP (first active on frame 23), Charlie ←+HK (23), Anakaris ←+LK (23), Akuma →+HP (27),
            Sakura →+HK (29), Ken →+HK (31), Chun-Li ↙+HK (33). No other character has one.</li>
          <li>Ryu's →+HP is also what a failed forward throw turns into (the stepping punch).</li></ul>}
        more={<p>Three meet a crouch some frames after they come out (measured as meaties on Ryu). Anakaris's ←+LK starts with a box 88
          to 124 dots up, over the crouch, and puts one at 21 to 41 out on its 7th active frame: the crouch is hit on 7. Charlie's
          ←+HK is a hop: he is 19 dots up on frame 1 and 8 on 7, where the box (59 to 77 dots above his feet) comes below the
          crouch's top (68). Chun-Li's ↙+HK is a flip whose box is at her feet: 140 dots up on frame 1, falling about 6 a frame and
          moving 2 forward, it meets a standing Ryu on 9 and a crouching one on 12. Ryu's jab hits Anakaris and Charlie on 5, before
          that; Chun-Li is above it.</p>}
        code={<>the normals' hit records (byte 2 &amp; 15); <Code f="src/pl_act.c" l="195-200" fn="pl_nml_atck_ck" /></>}
        play="Slow, so they are seen coming; as a meaty most beat a crouching guard on the first free frame. Anakaris's, Charlie's and Chun-Li's reach the crouch later, leaving a jab time to hit the first two." />
      <Spec name="Close and far normals" tags={['Dhalsim']}
        trigger="The same button gives a close or a far normal by the sideways distance to the opponent as it is pressed."
        numbers="Dhalsim: close within 186.67 units (112 dots) sideways, for every standing, crouching and jumping normal; his jump LP and HP also need the opponent within 171.43 and 205.71 below. Only the distance across counts for the rest."
        code={<><Code f="src/pl_sub.c" l="1558-1565" fn="pl_far_ck" />, <Code f="src/s_pl25.c" l="393-399" fn="near_range" /></>}
        play="His far normals are the stretching limbs; up close the same buttons give short punches and kicks." />
      <Spec name="Air dash and the tri-jump" tags={['Magneto']}
        trigger="LP+HP in the air with any of 8 directions (Magneto, Storm, Doom, Dhalsim, War Machine, Iron Man: their code calls pl_air_dash_sw_ck). Forward only for Morrigan, Rogue, Spider-Man, Venom, Tron, SonSon, Chun-Li and Omega Red; none for the rest."
        numbers={<ul><li>One per jump. Magneto needs to be 56 dots up; 25 frames, about 421 u forward; a normal can start on the dash's 2nd frame and keeps its speed.</li>
          <li>A downward dash skims at 16 dots instead of landing; the normal hands over to jump physics and lands.</li>
          <li>A cross-up keeps the facing of the jump, so it hits with the back of the attack boxes. On frame 1 it needs the attacker more than 14 dots behind the defender, and the window is narrow.</li>
          <li>In the air, j.LK with ↓ held is its own move for Magneto, lower than the j.LK: his tri-jump in front uses it.</li></ul>}
        more={<><h5>Other air dashers</h5>
          <p>Blackheart's code calls pl_air_dash_sw_ck too, but his dash (pl_fly.c fly_start5) keeps only forward or back: it rises 3
            dots a frame, slowing, and moves 8 dots a frame until its animation ends, so he has no dash down (measured: down-forward,
            down, forward and up-forward give the same path). Anakaris's code calls the 8-way check too (s_pl04.c), but
            tools/magic_rom_gen.py treats his dash as forward only; which his dash does with the direction isn't checked.</p>
          <h5>Timing (measured)</h5>
          <ul><li>As an approach: from a forward jump with LP+HP sent 12 frames in, Magneto has gone 45 u when the dash shows, 202 u 20 frames after the jump is sent and 466 u by 37, where the dash ends.</li>
            <li>The dash lasts 23 frames from whatever height it starts, a downward one skimming at 16 dots once it gets there, and
              Magneto then falls for 10 frames and lands; a button ends it sooner, but as an air normal. After the Ryu knockdown the
              earliest empty tri-jump (a super jump on Magneto's first free frame, the dash 10 frames into it) lands on Ryu's frame 19:
              straight down in front of him, down-forward past him.</li></ul>
          <h5>The cross-up</h5>
          <ul><li>Measured: a frame-1 cross-up needs Magneto more than 14 dots behind before the defender's frame 1 runs, because the
              defender moved first in the tests (the order swaps every frame); a super jump forward, an air dash down-forward 10 frames
              before frame 1 and j.HK 6 frames before it do that, and the j.HK reaches back far enough to hit.</li>
            <li>Magneto's j.LK box runs from 13 to 95 dots in front of him and 70 to 94 above his origin: on the way past he has to be
              within 13 dots behind the defender's front edge, nearly over him, and low enough that 70 dots up is under the top of the
              guard (Ryu's: 94 standing, 68 crouching). Read from the boxes; the explorer's scenes for every pair place the attacker this way.</li>
            <li>Measured (wake-up tests): once Ryu has turned to face him, Magneto's j.HK box (3 to 83 dots ahead of him) can only clip
              the front of Ryu's turned crouch (front edge 32 dots), from up to 29 dots behind; the crouch can't guard it (a jump attack
              is an overhead). 15 dots behind on frame 0 it hits on frame 2, 28.8 dots on frame 3; 20 dots on frame 0 (the dash carries
              him on) misses by under a dot. The wake-up tests end the air dash one frame earlier with the j.HK for that reason.</li>
            <li>Measured (all-pairs tests, both points placed): the defender's front edge (F dots) has to reach the box's near edge (b
              dots ahead of the attacker) from more than 14 dots behind, so it works only when F − b is over 14. Magneto's j.HK (b 3)
              against Ryu crouching (F 32): up to 29 dots. From 28 units (17 dots) behind on frame 0 it hit on frame 1 for 13; from 35
              units behind it touched nothing; from 24 units in front it wasn't a cross-up and was blocked. Storm's j.HK starts 25 dots
              ahead (F − b = 7): her cross-up never touches.</li>
            <li>Magneto's cross-up j.HK (startup 7) pressed on −5 is out from frame 1, Magneto falling through 35.8 dots up on 1, 28.0
              on 2, 19.9 on 3 and 11.4 on 4; from 74 dots it meets every crouching guard on frame 1, the lowest (Omega Red's, 56) among
              them, so the frame comes from the measurement, not the box's 29-dot bottom. Five defenders need it a frame sooner (−6) and
              from further: Iron Man and War Machine (74 dots; on −5 they are hit on 4), Dhalsim (89), Cyclops (94) and Colossus (104);
              on −5 the dash carries Magneto 33 to 43 dots behind them by frame 0, and Cyclops and Dhalsim are never touched (measured:
              gap 64 to 104 × press −5 to −7). Against Ryu the tri-jump is the one-character test's, its j.HK starting on −2: Magneto
              is 40.1 dots up on frame 1 and the j.HK hits the crouching Ryu then (measured).</li>
            <li>Timed for the crouching guard, the cross-up meets other postures differently (measured): the crouch that ends the →↓↘
              motion is hit on 4 for Iron Man and War Machine and not touched for Captain Commando, and their pre-jump gets away
              untouched.</li>
            <li>A cross-up that can't touch misses whatever the defender does (measured: Dhalsim's and Storm's j.HK against Ryu): his
              jumps, his push block and his guards meet nothing. A throw attempt (→ held, HP mashed) brings out his →+HP on 5, active
              on 27, which hits the attacker after the landing.</li>
            <li>Measured: a jump attack is an overhead (its hit data's guard), so the crouching guard that a reversal motion's ↘ turns
              into doesn't stop it. Magneto's j.HK hit Ryu on frame 3 that way, clipping the front of his turned crouch by under a dot.
              At the Magneto vs Ryu tests' spacing it misses by a hair.</li></ul>
          <h5>The tri-jump in front: ↓+j.LK</h5>
          <p>Jump LK with ↓ held (move_sequences.js: Jump LK's "↓" entry, animation 12/3, hit record 18): startup 3, active 11, an
            overhead, its box 47 to 69 dots above his feet and 33 to 91 in front, against the j.LK's 70 to 94 and 13 to 95. In front,
            the tri-jump presses it 2 frames after the air dash down-forward, so it is out before frame 1; timed for Ryu, the dash
            carries Magneto through −2.1 dots on frame 1, −10.3 on 2 and −18.8 on 3 (below the floor line), and he lands on 4. Its
            bottom, 44.9 dots up on frame 1, is under every standing and crouching top but Servbot's crouch (42), which it meets on 2;
            the whole jump a frame sooner meets that on 1 too (measured: 'cg vs tjf' per defender, the jump 0 to 3 frames sooner; 3
            sooner, he has landed by frame 1).</p></>}
        code={<><Code f="src/pl_com.c" l="162-184" fn="pl_air_dash_sw_ck" />, <Code f="src/pl_fly.c" l="418-439" fn="fly_start4" /></>}
        play={<>The tri-jump is a super jump cancelled into a down-forward air dash and a normal as soon as he is high enough: an
          overhead that comes down almost at once, in front or, a little further, as a cross-up <Cite id={['scMag', 'romneto', 'magTut']} />.
          The code has no name for it; this is the community's.</>}
        note={<>Mazroth's FAQ calls this the "triangle jump" <Cite id="faqMaz" />; the ludo.guide FAQ uses the same words for a wall jump <Cite id="ludo" />.</>} />
      <Spec name="Flight and unfly" tags={['Magneto']} trigger="↓ ↙ ← + LK+HK, on the ground or in the air; the same again ends it."
        numbers={<ul><li>600 frames, counted while free. 8-way steering, unlimited normals and air dashes, no air guard. A hit, a throw or a tag ends it; landing does not.</li>
          <li>Most air normals set no vertical speed or gravity of their own, so a flier stays at his height through them. Some do:
          every air normal of Tron's (gravity) and Storm's (her float); Hulk's j.HP (a hop up and back down: top vertical speed 16,
          measured), Cable's j.HP and Doom's j.HK; and the dives, Zangief's ↓ + LP and the ↓ + HK of Morrigan, Wolverine, Bone
          Wolverine, Rogue, Hayato, Chun-Li, Shuma-Gorath, War Machine, Iron Man, Thanos, Jin and Anakaris (several only from a
          height). Anakaris's plain normals also set gravity, but only when it is 0, which in a jump it never is.</li></ul>}
        more={<p>Sentinel's flight is the same command with both kicks (one kick does nothing: the command word has COM_ALL_SW,
          measured), lasts 900 frames and steers at 800 (everyone else 600). Measured on him after his sweep: the take-off shows on
          the frame the kicks are pressed, lasts 16 frames and rises to 59 units (35 dots); a button from its 9th frame ends it and
          starts nothing, and the next press is the air normal. Flying forward he covers about 13 units a frame (Magneto 10), moving
          from 14 frames after the kicks are sent (Magneto, whose take-off is longer, 30); unflying from 34 units up he falls for 10
          frames and lands, and a press on the landing frame is lost.</p>}
        code={<><Code f="src/s_pl2c.c" l="993-1012" fn="fly_init" />, <Code f="src/pl_fly.c" l="53-98" fn="pl_fly" />, <Code f="src/s_pl10.c" l="416-429" fn="jump_atck_ck" />, <Code f="src/s_pl0d.c" l="720-725" /></>}
        play={<>Unfly drops him into a fall; after an air recovery the fall keeps unlimited air normals, the basis of flight combos <Cite id="unfly" />.</>}
        note={<>This project's <Tool f="patches/unfly_refill.patch">unfly_refill</Tool> gives the same allowance on any flight start, and on Dhalsim's dive kicks from a super jump.</>} />
      <h3 id="move-def">Defence</h3>
      <Spec name="Push block" trigger="LP+HP on the same frame while guarding, after a blocked hit, still in blockstun (it can be entered during the hit stop)."
        numbers={<ul><li>Moves the <b>attacker</b> (the fighter whose hit was blocked) back about 212 dots (353 u) over 27 frames, 16 dots a frame slowing to 1 (<code>guard_back_tbl</code>), from the second frame after the guard's hit stop; nobody at a wall is moved.</li>
          <li>It ends the defender's own guard slide: its start (<code>act_guard_back_init</code>) points his slide at an empty table, so he keeps only the one step he took the frame before (6 dots after Magneto's cr.LK, measured).</li>
          <li>The defender's remaining blockstun becomes a fixed 27 frames, guarding anything that comes; then he is free.</li>
          <li>Out of guard, the same LP+HP is a dash, or a back dash with back held, but only standing: with ↙ or ↓ held it is a crouching normal.</li></ul>}
        more={<p>A crouch checks normals first (<code>act_crouching</code>), so with ↙ or ↓ held LP+HP is a crouching normal (Ryu's cr.HP, measured).</p>}
        code={<><Code f="src/pl_com.c" l="188-200" fn="dash_cancel_ck" />, <Code f="src/pl_main.c" l="990-1029" fn="act_guard_back, act_guard_back_init" /></>}
        play="It ends block pressure by distance. Against an assist it pushes the assist."
        note={<>SuperCombo gives push block 23 frames <Cite id="scSystem" />; the code's push table has 27 steps. This page goes with 27.</>} />
      <Spec name="Throws" trigger="Forward or back + HP or HK: tried before the normal each time the button is pressed."
        numbers={<ul><li>No start-up: the grab is on the input frame, if the thrower's frame has a throw-reach box over the target's throw box.</li>
          <li>The target's throw box moves with its animation.</li>
          <li>Can't throw a target that is guarding, hit, thrown, throwing, invincible, a partner, lying down, in the air (ground throws), or in its first frames after waking (<code>nml_catch_ng_timer</code>).</li>
          <li>A failed throw is the button's normal: Ryu's →+HP stepping punch, Magneto's s.HP.</li>
          <li>Each character's code picks its throws by stance.</li></ul>}
        more={<ul><li>Ryu's throw reaches 41 dots into Magneto during the start-up of his cr.LK, against 34 when he stands, so a meaty
            cr.LK pressed late (on frame 5) is thrown by Ryu holding →+HP from a spacing where a standing Magneto would be out of
            reach. Measured, also with the knockdown from a real sweep: Ryu throws him every time. The wake-up explorer's own engine
            has the stepping punch coming out there instead; the all-character matrix has the throw.</li>
          <li>A stepping punch steps in its sprites, not its position: the head's hurt box ends 45 dots forward in Ryu's →+HP
            (the explorer's Magneto against Ryu scenes use about 64, judged by eye). Measured the same way: Juggernaut's →+HP 77,
            Marrow's s.HP 43, Jin's 39, Chun-Li's →+HP 38, Akuma's 37, Cammy's s.HP 36, Psylocke's 26, Colossus's 24.
            Anakaris's long s.HP adds an arm box and moves nothing else.</li>
          <li>Measured (all-pairs tests): a fighter walking back can still be thrown. Against an attacker who backs off from 5 frames
            before the get-up ends (the shimmy), →+HP on frame 5 throws him if the defender's throw reaches him then. The distance
            follows each side's walking speed (<code>walk_spd_tbl</code>, chrmove.c, set by <code>pl_walk_spd_set</code>): 135.8
            units with Magneto backing off Ryu, plus the attacker's back speed for about 10 frames, less the defender's forward speed
            for about 4. That predicted all 11 pairs played. Zangief, Juggernaut, Amingo and Colossus are thrown by Ryu. Zangief,
            Colossus and Venom throw Magneto. Venom (reach 81 against 86.5), Spider-Man and Ken back off out of Ryu's reach, and
            Hulk's reach falls short of Magneto.</li>
          <li>Measured mid-screen: when Ryu's →+HP stepping punch is blocked after his tech attempt, it hits the guard twice (27 and
            about 40; its 50 frames stretched by the two hitstops), and the attacker ends about 255 units away, free on 71 against
            Ryu's 77. Magneto's s.LP, whose box runs 102 dots forward, still punishes it: pressed on his first free frame it hits
            Ryu's recovery on 74 from 264 units (the recovery's hurt boxes are about 56 dots further forward than the punch's first
            active frame's). An attacker who walks in first spends the 6 frames and misses. Magneto's own s.HP, blocked once, is
            punished on 44.</li>
          <li>Cyclops's air throw: forward or back + HP in the air, only once he is more than 64 dots above his floor; lower down the button gives his air normal.</li>
          <li>Where the thrown fighter is held and flung: the thrower's frame names a grip, and the thrower's hold table gives that
            grip's place for the victim's character; with the thrower's <code>disp_dir</code> set the place's x is taken from the
            thrower's, otherwise added (<Code f="src/pl_dm.c" l="38-73" fn="catch_pos_set" />). Let go, the victim flies along the
            throw record's vector (+8, 32 steps a turn), its x negated by the thrower's <code>pl_dir</code>, whichever way the victim
            faces (<Code f="src/pl_dmg.c" l="1838-1849" fn="catch_blow_spd_fix" />). Chun-Li's unused air hyper shows both: grip 9
            (82 dots for Ryu) holds him on the side away from her kick, and record 0x22's vector 4 flings him on that way (measured;
            the Mayhem feature <Tool f="tools/chun_li_shichisei.py">chun_li_shichisei</Tool> mirrors both). Magneto's throw (15/0)
            names grip 13 on its first frame, held through the grab's 10-frame freeze: 65 dots in front of him and 54 up for Ryu,
            where the throw-break trace has Ryu.</li></ul>}
        code={<><Code f="src/pl_act.c" l="195-200" fn="pl_nml_atck_ck" />, <Code f="src/hit.c" l="287-343" fn="pl_catch_ck, catch_ck" />, <Code f="src/s_pl06.c" l="2183-2244" fn="pl06_catch_ck, jump_catch_ck" /></>}
        play={<>Throws beat a defender who blocks, because a guarding fighter only guards while something is out <Cite id="sirlin" />. "Throws on frame 1" <Cite id="scSystem" /> agrees with the code.</>} />
      <Spec name="Throw tech" trigger="Forward or back held + HP or HK pressed while being thrown."
        numbers={<ul><li>Only after the thrower's 10-frame freeze, for 4 frames. Not for throws marked unbreakable.</li>
          <li>Both are knocked apart; the escaper can't be hit for 4 frames. Throws that fling the victim have a second 4-frame window on landing.</li></ul>}
        more={<ul><li>When the break lands depends on the thrower (measured, Ryu breaking a throw on frame 4): knocked apart on 27 by most; on 17 by Wolverine's, Bone Wolverine's, Servbot's and Silver Samurai's; on 32 by Roll's. Juggernaut's and Roll's throws hit before they can be broken (Ryu takes damage on 26 and 25), and the break still follows.</li>
          <li>Measured on Ryu's wake-up, a push-block mash (↙ + LP+HP) that gets thrown: thrown on frame 4, broken apart on frame 27, the same as mashing →+HP.</li></ul>}
        code={<Code f="src/pl_act.c" l="347-473" fn="pl_catch_escape" />}
        play="The tech is the throw input, so mashing a throw both throws and techs. The 10-frame wait means a press right as the grab lands is too early. Down-back counts as back: a push-block mash that gets thrown breaks the throw too." />
      <Spec name="Holding a thrown fighter" tags={['throws']}
        trigger="From the grab to the let-go, the thrower runs PL_CATCH and the victim PL_CAUGHT; the thrower's catch routine runs each frame and the victim follows it."
        numbers={<ul><li>The thrower must set <code>catch_flag</code> every frame of the throw. A frame without it and the victim drops.</li>
          <li>Each frame the engine calls the thrower's hold routine on the victim to place him, at the grip the thrower's frame names.</li>
          <li>While the throw holds, neither fighter can be hit, by the opponent or by an assist. Once the thrower lets go (sets the victim's <code>catch_type</code>), the victim can be hit and juggled.</li>
          <li>The throw check refuses a lying target, but the throw start, <code>pl_catch_set</code>, does not: code can grab an opponent off the floor.</li></ul>}
        more={<ul><li><code>pl_catch_set</code> links the two, calls the thrower's catch set-up, and copies the thrower's <code>catch_no</code> to the victim; the thrower's catch and hold routines pick the throw by it.</li>
          <li>The Marvelous Mayhem feature <Tool f="tools/colossus_lift.py">colossus_lift</Tool> gives Colossus his overhead lift from Children of the Atom as a command throw, from his unused animations 15/10, 15/11, 15/12, 15/19 and 15/20:
            ↓↙← + punch next to the opponent, standing, crouching or lying, reaching 70 units past his throw box (the engine's throw check run with his position moved forward); out of reach he lunges at the air (15/20) for 41 frames. Both punches with the same motion stay his Super Armor. Holding him overhead, Colossus jumps or super jumps (↓ then ↑, leaning back with him on 15/12) inside his catch routine, which keeps setting <code>catch_flag</code>; each landing hits him for 6 (12 after a super jump) through <code>catch_damage</code> and <code>combo_hit</code>, with a hit mark drawn on him and the sound of a body hitting a wall.
            ↓ + punch or kick hands the hold to his kick throw (a pile driver, its record swapped for one of 22), ← + punch to his punch throw (a bridge suplex, 16), → or no direction + punch hurls him (24, the screen staying), and kick throws him high across the screen (28, peaking at 857, the screen following him; from a normal jump it doesn't follow); each throw has one of his yells.
            300 game frames after the grab, or once the victim has mashed 24 new presses before a throw and 120 game frames (two seconds) have passed, a victim still held goes straight into an air recovery (measured: on the ground and in a super jump).
            Its anti-air twin, ←↓↙ + punch, reaches up and brings his arms back down (15/10, rewritten from 15/19's frames) and grabs only an opponent in the air, from 120 units behind him to 360 ahead and up to 340 up, the higher the nearer (ahead and up 530 at most), in its game frames 6 to 19, by calling <code>pl_catch_set</code> from the special move itself; the pickup then ends on the lift's hold. With no one there the reach is a 39-frame whiff. The engine waits only 15 frames for a command's button after its last direction, so the anti-air adds 8 to its own wait</li></ul>}
        code={<><Code f="src/pl_act.c" l="556-600" fn="pl_catch_set" />, <Code f="src/pl_main.c" l="1778-1812" fn="pl_caught" />, <Code f="src/pl_main.c" l="308-309" fn="pl_main" />, <Code f="src/hit.c" l="287-345" fn="pl_catch_ck, catch_stance_ck, catch_ck" />, <Code f="src/s_pl32.c" l="2286-2293" fn="pl32_hold" />, <Code f="src/pl_com.c" l="567-625" fn="com_nml_ck, com_nml_sw" />, <Code f="src/pl_com.c" l="974-983" fn="com_sw_ok" />, <Code f="src/pl_com.c" l="1151-1157" fn="lever_sw_renda_ck" />, <Code f="src/pl_dmg.c" l="2171-2177" fn="catch_damage" />, <Code f="src/hit_mark.c" l="118-127" fn="hit_mark_set" />, <Code f="src/sound.c" l="763-771" fn="down_se_req" /></>}
        play="A throw can carry its victim anywhere its routine moves the thrower, as long as the routine keeps holding him, and both fighters are out of reach of every hit until it lets go." />
      <Spec name="Counter stances" tags={['defence']}
        trigger="A fighter with ATR_COUNTER in dm_attr, on a frame whose second attack box is a counter box, catches any opponent fighter's attack box that touches it. The check runs before the hit check each frame."
        numbers={<ul><li>The counterer freezes 10 frames and the attacker 11. The attack can't land that frame, the counterer can't be hit or thrown for 8 frames, and the flag is cleared.</li>
          <li>The check takes any attack of a fighter on the other side, assists included; projectiles never. The move that set the flag decides what it lets through.</li>
          <li>Cammy's Cannon Revenge sets it over her animation's marked frames, flashing through nine palettes; Magneto's Forcefield for 16 frames (20 for the light one).</li></ul>}
        more={<ul><li>The Marvelous Mayhem feature <Tool f="tools/dhalsim_counter.py">dhalsim_counter</Tool> gives Dhalsim three counters from his unused poses 21/8 to 21/10:
            ←↓↙ + punch the medium counter and ←↓↙ + kick the low counter on the ground, ←↓↙ + any button the air counter in the air, where he drifts as in an air Yoga Fire. Each pose lasts 60 frames. The stance turns the flag on only while no opponent has an attack under way it doesn't counter (lows for the low counter, anything but a low for the medium, anything for the air counter, hyper combos never), and Dhalsim blinks white while it is on.
            LP and LK catch on frames 3 to 42 and knock down (18 on Ryu). HP and HK catch on frames 3 to 22 and pop the attacker straight up helpless (Sabretooth's HP Berserker Claw hit, 18), peaking 416 units up; Dhalsim teleports up beside him and falls free in a super jump before he lands (from Yoga Float, flying flag +0x201 set, he flies on and +0x1FC stays 0). A counter that catches nothing ends in 10 frames Dhalsim can be hit in and can't act in.</li></ul>}
        code={<><Code f="src/hit.c" fn="push_ck_all, push_ck" />, <Code f="src/s_pl24.c" fn="sp_revenge" />, <Code f="src/s_pl2c.c" fn="sp_field" /></>}
        play="A counter is a flag and a box: whatever touches the box while the flag is up is caught, so a counter that should only take some attacks has to drop the flag while the others are coming." />
      <Spec name="Invincibility" trigger="One timer, catch_ng_timer: while it runs the fighter can't be hit or thrown."
        numbers={<table className="grid"><tbody>
          <tr><td>Get-up, rise or roll</td><td>every frame</td></tr><tr><td>Lying down</td><td>2 frames, then hittable</td></tr>
          <tr><td>After an OTG</td><td>the rest of that knockdown</td></tr><tr><td>Stun pop</td><td>all of it</td></tr>
          <tr><td>After a hyper's freeze</td><td>12</td></tr><tr><td>Crossover counter partner</td><td>coming in + 30</td></tr>
          <tr><td>Tag, assist, DHC entries; all exits</td><td>every frame (an assist: to his landing and the frame after)</td></tr><tr><td>Throwing, or being thrown</td><td>not a timer: all of it</td></tr><tr><td>Throw tech</td><td>4</td></tr>
          <tr><td>A move's own invincibility (Shoryuken)</td><td>not a timer: frames with no hurt box</td></tr></tbody></table>}
        code={<><Code f="src/pl_main.c" l="306-309" />, <Code f="src/pl_main.c" l="835-893" fn="act_get_up_*" /></>}
        play="There is no reversal flag or reversal invincibility in the code: a reversal is a move whose first frames have no hurt box, done on the first frame it is allowed." />
    </>,
  },
  {
    id: 'chars', title: 'Ryu and Magneto', body: <>
      <table className="grid"><thead><tr><th></th><th>Ryu (0x00)</th><th>Magneto (0x2C)</th></tr></thead><tbody>
        <tr><td>Life / damage taken</td><td>144 / 100%</td><td>144 / 106.25% <Cite id="anotak" /></td></tr>
        <tr><td>Body size (top, front, back; dots)</td><td>96, 64, 48</td><td>144, 64, 64</td></tr>
        <tr><td>Walk forward / back</td><td>4 / 3 dots a frame</td><td>3 / 2.5</td></tr>
        <tr><td>Jump (rise, gravity, frames)</td><td>9.5, 0.42, ~46</td><td>9.19, 0.47, ~40</td></tr>
        <tr><td>Super jump</td><td>16 up, peak ~41 frames</td><td>16 up, steers twice as hard</td></tr>
        <tr><td>Air dash</td><td>none</td><td>8-way, 56 dots up, 25 frames</td></tr>
        <tr><td>Flight</td><td>none</td><td>600 frames; floats when standing</td></tr>
        <tr><td>Assists α / β / γ</td><td>Shoryuken / Hadouken / Tatsumaki (all heavy)</td><td>EM Disruptor / Hyper Grav (light) / launcher</td></tr>
        <tr><td>Get-up rise / forward roll / back roll</td><td colSpan={2}>30 / 42 / 30 frames for both</td></tr>
        <tr><td>Hitstun light / medium / heavy</td><td colSpan={2}>11 / 18 / 24 for both</td></tr>
      </tbody></table>
      <p>The moves the explorer uses, read from the disc's animations and hit records:</p>
      <FrameTable keys={[
        ['ryuSrkL', 'Ryu: Shoryuken (LP)', 'no hurt box or throw box on its first 13 frames'], ['ryuSrkH', 'Ryu: Shoryuken (HP)', ''],
        ['ryuCrLP', 'Ryu: cr.LP', ''], ['ryuSHP', 'Ryu: s.HP', ''], ['ryuStepHP', 'Ryu: →+HP stepping punch', 'an overhead'],
        ['ryuGetUp', 'Ryu: get-up', 'invincible by code, not boxes'], ['ryuRollF', 'Ryu: forward roll', ''], ['ryuJump', 'Ryu: jump', '4 frames on the ground first'],
        ['magCrLK', 'Magneto: cr.LK', 'Magnetro: "1-frame start-up"'], ['magSLK', 'Magneto: s.LK', ''], ['magCrMK', 'Magneto: cr.MK', ''],
        ['magSHP', 'Magneto: s.HP', 'what a failed throw becomes'], ['magLaunch', 'Magneto: launcher', ''], ['magJLK', 'Magneto: j.LK', ''],
        ['magThrow', 'Magneto: throw', ''], ['magDash', 'Magneto: dash', ''], ['psyBlade', 'Psylocke: Psy-Blade (assist α)', ''],
      ]} />
      <Agree>Magnetro gives Magneto's cr.LK a 1-frame start-up <Cite id="magnetro" />: one frame before the attack box, which is on its
        second frame. The same move, counted two ways.{' '}
        <Info title="Magnetro">Magnetro is David Avila <Cite id={['combovid', 'palmod']} />, co-author of PalMod.</Info></Agree>
    </>,
  },
  {
    id: 'wake', title: 'Wake-up', subs: [['wake-rules', 'The rules'], ['wake-jump', 'The jump start'], ['wake-own', 'Each attacker\'s own setups'], ['wake-chart', 'Interaction chart'], ['wake-best', 'Best options'], ['wake-second', 'The second step'], ['wake-later', 'Later steps'], ['wake-os', 'Option selects'], ['wake-tr', 'True Reversals']], body: <>
      <h3 id="wake-rules">The rules</h3>
      <StateChart src={WAKE_UP} title="From knockdown to the first free frames" />
      <Spec name="Getting up" trigger="A knockdown: the 12-frame landing, lying down, then the get-up."
        numbers={<ul><li>Lying ends when its timer (the record's byte 7, usually 0) runs out, or mashing empties a count of 10.</li>
          <li>Rise 30 frames for everyone (measured).</li>
          <li>Forward roll 42 (back, down-back or down + a button during the knockdown, taken as he lands: the throws' catches and every knock-flying or slam reaction set <code>ukemi_flag</code>, <code>dm_buttobi_ukemi_ng</code> clears it); back roll 30, only after an OTG.</li>
          <li>An air hit that knocks down sets <code>down_hit_flag</code>, so lying down ends at once: after an air-combo slam the get-up starts 12 frames after landing.</li>
          <li>Every get-up frame: can't be hit or thrown.</li>
          <li>The stance (<code>pl_stance</code> +0x1F9) is lying down (3) only until the lying animation ends: the get-up's setup (<code>act_get_up</code>, 0x8C0538D2) makes it crouching (1). A knocked-out fighter stays lying.</li></ul>}
        more={<ul><li>The rise ends on the frame marked END, where <Code f="src/pl_char.c" l="97" fn="pl_char_move" /> returns below 0 and <Code f="src/pl_main.c" l="867" fn="act_get_up_rise" /> stands him up. What the animation goes on to after it never plays, so the frame lengths added past END overcount (Guile's 36, Thanos's 32).</li>
          <li>Measured: after Ken's and Magneto's sweeps Ryu rolls straight from the hit reaction, about 500 units forward, without lying down, while the sweeper is still recovering, so no wake-up setup can be in place for it. Magneto's air-combo slam gave no roll.</li>
          <li>Training's dummy with air recovery on techs every knock-back into the air: <Code f="src/pl_com.c" l="236-252" fn="sjump_ukemi_ck" /> sets
            its <code>ukemi_flag</code> to -1 at once, and the landing goes straight to the get-up. Even with that held off, a launcher
            alone doesn't keep him down: the hit's down time is 0, and a hit in the air sets <code>down_hit_flag</code>, which ends
            the lying state at once (<Code f="src/pl_act.c" l="1584-1603" fn="act_down" />). Hulk, Spiral and Blackheart have no
            normal that knocks down, so the all-pairs tests knock Ryu down with their launcher and hold those four values through
            the fall. Measured: he then lies and rises exactly as after a sweep, frame 1 coming 29 frames after he leaves the floor.</li>
          <li>Blackheart's s.HP (the all-pairs launcher for him) sends fiends that hold on to the opponent (<Code f="src/shl35_04.c" fn="shl35_04_hp_hold" />). Once they connect his <code>hold_timer</code> is set to 120, counted down by <Code f="src/s_pl35.c" fn="pl35_main" />. While it runs, each fiend whose animation loop ends on an odd frame calls <Code f="src/shl35_04.c" fn="shl35_04_dm_ck" />: if the opponent's <code>routine_1</code> is 0 (not in a hit reaction, lying or thrown), <Code f="src/pl_dmg.c" fn="hold_damage" /> takes 1 health and 1 red health, with no hit reaction or hit stop, and sets <code>vital_fill_cnt</code> back to 50. Measured: five fiends hold Ryu after the launcher. The drain starts with his get-up, 29 frames before frame 1, and takes a point every 10 to 14 frames into his first free frames. It goes on through a guard and through the defender's own hit stop when his attack connects. The all-pairs tests don't count a 1-point drop outside a hit reaction, a throw, or a guard in hit stop (a blocked hit's chip) as a hit or as damage.</li>
          <li>A move's code can step its animation more than once a frame, so its frames come sooner than their lengths add up to. Guile's Somersault Kick (<Code f="src/s_pl02.c" l="1240-1300" fn="smr_init, smr_start, smr_jump" />): the start counts its first frame at once, and on the take-off frame the animation is stepped twice. Its first hit box is on its 7th frame, not the 9th (measured). It also throws a crescent with hit boxes of its own (<Code f="src/shl02_06.c" fn="shl02_06_init" />), placed 160 units ahead and 64 dots up.</li></ul>}
        code={<><Code f="src/pl_main.c" l="835-893" fn="act_get_up" />, <Code f="src/pl_com.c" l="236-251" fn="sjump_ukemi_ck" /></>}
        play="The fastest wake-up from a knockdown is about 43 frames from touching the floor (12 + 1 + 30): a fixed, known time to set up on."
        note="Measured in the wake-up tests (Magneto's cr.HP, super jump, j.LK, air dash, j.LP, j.HP on Ryu): no roll from that slam, and every run gives the same timing, the first free frame 42 frames after the frame he lands." />
      <Spec name="The first free frames" tags={['frame 1 = the get-up\'s last frame']}
        trigger="The get-up's last frame runs pl_stand_ret, and Ryu's second pass that frame makes him an ordinary standing fighter."
        numbers={<ul><li><b>Frame 1:</b> guard (back held and an attack out), jump, crouch or walk. He can be hit. A button pressed on frame 1 itself starts nothing: the earliest normal (a throw too) starts on frame 2.{' '}
            <Info title="Buttons on frame 1">The buttons are read while he is still getting up, and normals are not held over
              (measured: a single cr.LP press on each frame from −4 to 1 starts nothing, one on 2 starts and is active on 5). A jab
              mash that presses every other frame from frame -4 lands its presses on the even frames: the first jab starts on frame 2,
              a frame behind a press made on frame 1 itself (measured in all 567 all-pairs mash cells that jabbed). A jab that hits or
              is blocked chains: the next press after its hit stop is Ryu's cr.MP, from 16, active on 22, and it hits again in the
              jab's stun; one that whiffs is followed by the next jab a frame later, every 16 frames (traced).</Info></li>
          <li><b>Jump:</b> up held starts the jump on frame 1, and its hurt box (no legs) is in place for frame 1's hit check.</li>
          <li><b>Specials:</b> not on frame 1 in the original game: the command check runs while he is still getting up, and the second pass sees no new press. The earliest is frame 2, a one-frame window.{' '}
            <Info title="The frame-2 Shoryuken">The explorer's Shoryuken row without True Reversals is that best case: the motion as
              the get-up ends and LP on exactly frame 2 (<code>tests/autotest/test_wakeup.py</code>). Measured: it beats the s.LP
              (which passes over the frame-1 crouch), the throws on frame 4 and 1 and the late low, hitting Magneto on frame 5; it
              hits Psylocke on 9 through her blade; it is blocked and punished against a waiting Magneto; the meaty cr.LK, cr.HP and
              both tri-jumps hit on frame 1, before it starts; and against the dash-in cross-up Ryu turns as the get-up ends, the
              motion reads the other way and no Shoryuken comes out.</Info></li>
          <li><b>Throws:</b> <code>nml_catch_ng_timer</code> starts at 4 and counts 3, 2, 1: the first frame a normal throw can take him is frame 4 (frame 5 when the thrower moves first that frame).{' '}
            <Info title="Who moves first">Which side moves first swaps every frame (the game frame counter's lowest bit, <Code f="src/pl_team.c" l="129-160" fn="pl_list_set" />). Measured, Magneto throwing Ryu: on frame 4 his →+HP throws when Ryu's side moves first and comes out as s.HP when Magneto's does.</Info></li>
          <li><b>An assist call</b> pressed anywhere from frame −13 to −2 brings the partner in on frame 1, and calling doesn't stop the guard.{' '}
            <Info title="Assist calls on wake-up">An assist press is kept for 16 frames (<Code f="src/pl_com.c" fn="partner_ck" />): the
              get-up refuses the call, and the count carries it to frame 1's second pass, the first command check with Ryu standing
              (measured with Captain Commando; pressed on −14 the count runs out there and no partner comes; pressed on frame 1 he
              comes on 4). That check tries the call before any special (every character's <Code f="src/s_pl00.c" fn="pl00_com_ck" />{' '}
              and its kin) and stops when it goes through. Captain Commando lands on
              23 and his Captain Corridor reaches Magneto on 37: it hits Magneto still recovering from a blocked cr.HP or s.HP, and is
              blocked otherwise. A partner looks at his point only on the frame he lands: if the point is hit or thrown then, he leaves without attacking (<Code f="src/pl_main.c" fn="act_change_assist_move" />); if not, his attack plays out whatever happens to the point after. A single light hit on frame 1 frees Ryu on 23, so the Corridor still comes,
              and his body pushes the opposing point aside as he lands (measured: about 35 units, enough that Magneto's dash cr.LK
              misses; <code>tests/autotest/test_wakeup_assist.py</code>).</Info>{' '}
            <Info title="The call for every defender" label="list"><p>Measured in Flycast: all 56 defenders against Magneto's and Sentinel's setups, every option
              but the raw tag, with Captain Commando called (Ryu when Captain Commando defends; <code>tests/autotest/test_pair_call.py</code>).</p><ul>
              <li><b>A guard wins against a slow attack.</b> The Corridor hits Magneto after his blocked cr.HP and EM Disruptor, and Sentinel after his blocked
                s.HK, instant overhead, flight j.HK and late cr.LK: they are still recovering on 37.</li>
              <li><b>It is blocked after a quick one:</b> Magneto's cr.LK, s.LP and tri-jump, Sentinel's meaty cr.LK, s.LP and Rocket Punch.</li>
              <li><b>A light hit on 1 doesn't stop it.</b> The defender is free on 23, so the Corridor still comes, and the attacker blocks it. After a launch, a
                heavy hit or a throw on 4 the partner leaves.</li>
              <li><b>The call takes frame 1 from a charge reversal.</b> Guile's Flash Kick and Charlie's Somersault Shell start on 2 with it and hit on 8, so an s.LP active on 1
                hits them first. With True Reversals both the special and the partner come on 1.</li>
              <li><b>Zangief's Double Lariat</b> starts on 1 from its press there, and the partner comes in on 2.</li>
              <li><b>↙ + LP+HP pressed on 1</b> is a back dash with the call, which doesn't guard: Magneto's meaty cr.LK hits 33 of 55. Pressed from 2 or
                3 on, the defender guards on 1 and push-blocks, as without the call. The explorer's ↙ PP row presses from 3. The{' '}
                <a href="#wake-own">19 his sweep slides through</a> get up facing away from him, so it is no back dash for them, and they guard. Hulk takes it with armour, and Wolverine and
                Bone Wolverine aren't touched on 1.</li>
              <li><b>A hyper's flash holds the partner in the air.</b> He lands on 69, not 23, and his attack is active from 83.</li>
              <li><b>Ryu as the partner</b> (Captain Commando's) hits with his Shoryuken from 28, soon enough to hit Sentinel after a blocked meaty cr.LK.</li>
              <li><b>The Corridor misses</b> an attacker the defender has just launched or thrown out of its way.</li>
              <li><b>Some crouch under the attack.</b> Sentinel's s.LP passes over B.B. Hood, Mega Man, Morrigan, Omega Red, Roll, Sakura, Shuma-Gorath, SonSon,
                Spider-Man and Spiral. Magneto's s.HP passes over Mega Man, Morrigan, Omega Red, Roll, Servbot and Spider-Man, and his EM Disruptor over Roll and
                Servbot. The Corridor still comes.</li></ul></Info></li>
          <li><b>Known model gaps:</b> a few cells take their verdict from the measurement, because the box model gets them wrong; the pair grid shows each as measured, with its reason.{' '}
            <Info title="Known model gaps" label="list"><ul>{MODEL_GAPS.map(g => <li key={g.cells}><code>{g.cells}</code>: {g.gap}</li>)}</ul></Info></li></ul>}
        more={<><h5>Mashes and reversals</h5><ul>
          <li><b>A mash that is a special:</b> four punch presses, each within 10 frames of the last (the reader's timer restarts on each press), start Silver Samurai's Hyakuretsutou (<Code f="src/s_pl2f.c" fn="rapid_rapid_ck" />) and SonSon's Fuusetsu Zan (<Code f="src/s_pl14.c" fn="fuusetsu_ck" />) through <code>com_renda_ck</code>, and the presses made during the get-up count. So the mash's press on frame 2 starts the special (act 21), not the cr.LP. Measured: Hyakuretsutou's first box comes on 11, with Silver Samurai standing, so Magneto's attacks hit him first (his late cr.LK and s.HP on 6, his s.LP on 2); Fuusetsu Zan's comes on 6. Chun-Li's Hyakuretsukyaku needs kicks, so her jab mash stays a jab.</li>
          <li><b>The walking-back bait guards as soon as the reversal starts</b> (measured: Magneto in act 18 from frame 2, his walk stopped). Mega Man's Mega Uppercut is a frame ahead of its data (<code>upper_init</code> runs <code>upper_rise</code> at once; first box on 12) and steps him forward 8 dots, then 40 units (<Code f="src/s_pl1c.c" fn="upper_rise" />), so Magneto blocks it on 12. Hayato's Guren (L) is blocked on 13.</li>
          <li><b>M. Bison has no invincible reversal:</b> the reversal input brings out the Bison Warp. Early attacks hit it as it starts. From frame 6 he has no hurt box and comes back down on 40, so a late low or the thr1 s.HP finds nothing (measured).</li>
          <li><b>A True Reversal against the frame-4 throw</b> (measured, all-pairs trace of the throw check's inputs): the throw is taken before the hit, so a special first active on frame 4 itself is thrown (Morrigan's Shadow Blade, Rogue's Rising Repeating Punches); one active on 2 or 3 hits first (Akuma, Ken, Captain America's Stars &amp; Stripes). <code>catch_ck</code> also needs a catch box on the frame (Sonson's Seiten Rengeki has its first on frame 5, and is caught on 5), <code>dm_flag</code> set (Wolverine's and Bone Wolverine's Tornado Claw clear it on frames 1–4 in code, which the frame data doesn't show), and the fighter on the ground (Psylocke's Psy-Blade is airborne from frame 2). A two-button special is read on frame 1 itself, so frame 1 is still the get-up's last and the protection reads 1 on frame 4 (Zangief's Double Lariat). Cable's Psimitar runs a frame ahead of its frame data and Dan's Kouryuuken plays another animation than its first (see Option selects), so both have a catch box on 4 and are thrown then. Omega Red's Omega Strike is thrown on 4 though its frame data has no catch box there: not settled.</li></ul>
          <h5>Per-character meaties</h5><ul>
          <li><b>Chun-Li's →+HP</b> (<Code f="src/s_pl1b.c" fn="stand_punch" />, <code>pl1b_at_fwd_hp</code>) plays animation 21 and sends a palm blast (<code>shl1b_00_set(pl_w, 5, 0)</code>) that carries the hit box, so her own frames have none. Measured in the frame-1 throw setup: it hits Ryu on 12, Ryu's throw on 5 beats it, and his push block's cr.HP trades with it. Her ↙+cr.HK hops: Ryu's up-back air-guards it on 8, and his Shoryuken (L) meets her body on 8.</li>
          <li><b>Shuma-Gorath's meaty s.HK</b> has two hit boxes: the first (frames 1–4) passes over a crouching Ryu and the second reaches him on 5 (measured: a crouching guard blocks on 5, the reversal's crouch is hit on 5, a jab mash trades on 5). Standing, Ryu is hit or blocks on 1.</li>
          <li><b>Omega Red against Magneto's cross-up j.HK</b> (measured): it lands on frame 1, before he turns to face Magneto, so a reversal's held ↘ still points away and guards it. Magneto's s.HP reaches his push block's cr.HP start-up on 6 and hits it.</li>
          <li><b>Magneto's meaty cr.HP</b>, the launcher, is the heavy meaty of his matrices; the other attackers' is the s.HK. Active on frame 1 it launches
            every defender who neither guards nor has armour (measured, all 56 defenders). With True Reversals, Ryu's, Ken's, Akuma's, Cammy's and Cyclops's reversals beat it,
            and Cable's and Psylocke's trade on 4. Guile's and Charlie's charge kicks trade with it on 7, with or without True Reversals.</li>
          <li><b>Sentinel against Magneto's cr.HP</b> (measured): his forward jump carries him into it while it is still out, and he is hit on 6; his neutral jump clears it.
            If he presses →+HP instead, his armour takes the cr.HP, but the arm, 89 to 119 dots up, passes over the crouching Magneto.</li>
          <li><b>Attacks with no catch box</b> can't be thrown: Thanos's cr.LP and cr.HP have none on any frame, so Magneto's frame-4 throw can't take him once he has started either, and →+HP comes out as Magneto's s.HP (measured: the mash's cr.LP hits Magneto on 6; the s.HP hits the push block's cr.HP start-up on 9).</li>
          <li><b>Normals that attack with an effect:</b> Cyclops's s.HP and cr.HP (his visor beam), Iceman's s.HP, cr.HP and
            s.HK (ice), Mega Man's s.HP and cr.HP (the buster), B.B. Hood's s.HK, Iron Man's and War Machine's s.HP and cr.HP,
            and Sentinel's s.HP and cr.HP have no attack box on the body: the box is on an effect the move makes. The matrix
            takes those boxes from the effect, placed frame by frame as the effect's own run has it (move_effects.js: its
            spawn frame, its place and speed, the effect animation's boxes). First active frames from that data: Cyclops 11
            (cr.HP 10), Iceman 9 (s.HK 10), Mega Man 10, B.B. Hood 10, Iron Man 12 (cr.HP 20), War Machine 14 (cr.HP 5),
            Sentinel 15 (cr.HP 11). A shot travels: the s.HK setups take the first frame its boxes reach the standing defender at the setup's
            spacing. B.B. Hood's s.HK shot, out on 1 from her feet, reaches Ryu on 18: he blocks it then, his throw takes her
            on 5, and ↖ jumps clear (a shot still far off doesn't turn ↖ into a guard). A hit on her before it arrives
            doesn't stop it: the jab (5) and the cr.HP (12) trade with it on 18, while the Shoryuken's rise carries him past
            it (measured). Sentinel's rocket arm (<Code f="src/shl34_03.c" fn="shl34_03_init" />) misses a standing Ryu at the frame-1 throw
            spacing and reaches the walking-back Magneto only on 27 (measured). Its boxes are where the model has them (read
            from RAM), but the head enters the hit check only in its init, before it has a box, and the parts, 32 dots apart
            beyond it, only on odd game frames while the head's <code>b</code> is set: up close only the head overlaps, and the
            head never strikes (listed under the known model gaps).</li>
          <li><b>A meaty s.HK against a jump from frame 1</b> (measured): Ryu's pre-jump hurt box is 30 to 90 dots up. Hayato's s.HK opens with a box 9 to 29 up, under it, and its high box comes out on 22, after Ryu has left, so the jump clears it. Silver Samurai's, active on frame 1 only, meets Ryu's last get-up hurt box and hits.</li>
          <li><b>Iceman's assist setup</b> (psy) has its first input on frame −26, the frame his sweep's recovery ends (act 20 through −27, standing up from −26): the input lands on his first free frame, as a player's would, and the assist hits on 2 as modelled (measured).</li>
          <li><b>The front tri-jump against a crouch</b> is timed a frame earlier: timed for a standing Ryu, the ↓+LK reaches a crouching one on frame 2 (measured), inside a frame-2 Shoryuken's invincibility; a frame earlier it meets the crouch on frame 1.</li>
          <li><b>A second tri-jump after the blocked front one</b> starts 3 frames after Magneto is free: a super jump's ↓ on his first frames back on the ground gives a plain jump (measured).</li></ul>
          <h5>Movement and spacing</h5><ul>
          <li><b>A forward or back jump out of the setup</b> carries Ryu far: against Jin he lands 380 to 440 units away and his attack from the landing misses. Venom and Spiral are free in time to block it (57 and 62, measured).</li>
          <li><b>Holding back, or LP+HP from a walk, can move the defender out of reach</b> (measured): Spiral walks 20 units back by frame 4, and the late cr.LK falls short. Shuma-Gorath's ↙ + LP+HP against the dash-in cross-up is a back dash (act 11), 285 units away by frame 3.</li>
          <li><b>Escaping the throw setups by jumping</b> gains only if the jumper's quickest normal is active before the thrower is free: his first input after landing is on landing + 2 (measured: Ryu lands on 50, his cr.LP starts on 52 and hits on 55; Akuma, free on 51 after his →+s.HP, blocks it crouching).</li></ul>
          <h5>Throw setups</h5><ul>
          <li><b>The tech defender</b> (→ held, HP on frame 5) walks in for frames 1-4, so his throw on 5 reaches his throw range plus 4 frames of his forward walk (walk_spd_tbl). →+HP is a throw only for a fighter whose ground throw is on HP: Cable's is on HK and Anakaris has no normal throw, so for them it is the s.HP.</li>
          <li><b>Where a throw setup stands:</b> an attacker walking in to throw stops when the two standing push boxes touch (<code>hit_box_tbl[PUSH_BOX + pl_stance]</code>, <Code f="include/pl_data.h" l="12" />): their fronts added, 48 dots for two Ryus, 56 for Silver Samurai on Ryu, 62 for Magneto on Anakaris (measured in every frame-1 throw setup whose bodies stay on the ground).</li>
          <li><b>The crouch's catch box:</b> a crouching fighter is thrown only if the throw-reach box meets his crouch's
            catch box. Silver Samurai's is centered 16 dots behind him (PL2F_DAT.BIN box 7), so it reaches 14 dots in front (standing, 39) and 46 behind.
            Magneto's throw (reach 39) misses it from the walk-in spacing, 62: →+HP comes out as his s.HP on 9, blocked by a crouching guard or hitting a refused
            reversal or a push block (measured). By the boxes, 53 of the 56 characters' normal throws miss it face to face. Zangief's and Juggernaut's reach (measured), and so does Colossus's.
            Every other crouch is in Magneto's reach. The <code>samurai_crouch_throw</code> fix gives the box his standing one's center and width.</li>
          <li><b>Both edges of the throw:</b> <Code f="src/hit.c" l="354-379" fn="box_ck" /> compares the boxes' centres against their half-widths added, so the target's catch box has to overlap the thrower's throw box, not only be within its front. Silver Samurai's s.HP moves his catch box to 59-101 dots in front of him on its frames 2 to 4: touching Ryu at 56, the box is past Ryu's back and Ryu's →+HP comes out as the s.HP.</li>
          <li><b>Off the ground:</b> <Code f="src/hit.c" l="317-328" fn="catch_stance_ck" /> refuses a ground throw on a fighter in the air or more than 15 dots up. Hayato's s.HP leaves the ground on its 3rd frame, so a frame-5 throw doesn't take him (measured); every other s.HP stays down through frame 5.</li></ul></>}
        code={<><Code f="src/pl_main.c" l="866-893" fn="act_get_up_rise" />, <Code f="src/pl_act.c" l="39-79" fn="pl_stand_ret" />, <Code f="src/pl_com.c" l="1010-1013" fn="sp_ng_act_tbl" /></>}
        play="A meaty is an attack already active on frame 1; it must be blocked (at the right height) or beaten by something invincible from frame 1. In the original game no special is: the earliest Shoryuken starts on frame 2. Against a low, a jump is: see below." />
      <Spec name="The jump start" tags={['the original game\'s answer to a meaty low']} id="wake-jump"
        trigger="Up or up-forward held as the get-up ends (not up-back while an attack is out)."
        numbers={<ul><li>pl_stand_ret checks guard before jump, and guard needs back held: ↑ and ↗ always jump; ↖ jumps only when nothing is out.</li>
          <li>The jump starts on frame 1 (the second pass that frame), and its first animation frame swaps the standing box set (Ryu's 1, 2, 3, down to the floor) for the jump's single box 6, 30 to 90 dots up.</li>
          <li>Magneto's cr.LK hit box covers 0 to 16 dots up, his cr.MK 0 to 23: both pass under. His j.LK, s.HP and Psylocke's rising Psy-Blade reach the box.</li>
          <li>The pre-jump is still on the ground for throws: a throw on frame 4 meets the last pre-jump frame.</li>
          <li>Escaping is all it does: the attacker has recovered long before the jumper lands.</li>
          <li>The chicken guard: ↑ or ↗, then back held in the air. Against a throw on frame 4 or 1 (its s.HP comes out and is
            air-guarded on 12 or 6), the air guard cuts the jump short: Ryu is down and free on 41 or 28, Magneto on 50 or 44. With no
            air guard the s.HP hits him. The wake-up explorer's ↑ and ↗ rows are the chicken guard; the jump with no air guard is a
            second-step choice in those cells, the bad one.</li></ul>}
        more={<ul><li>The throw-reach box must still meet the pre-jump's catch box: Magneto's reaches up to 49 dots, Zangief's pre-jump
            catch box starts at 63, so Zangief's 5-frame pre-jump isn't thrown on 4 and the →+HP comes out as the s.HP, which hits his
            rising jump on 12; holding ↖, the s.HP starting inside the pre-jump makes it a standing guard, which blocks on 9 (measured).</li>
          <li>Measured against Magneto's meaty cr.LK: he has recovered by about frame 14 (frame 18 for a late one) and Ryu lands on
            frame 50 or 51, so Magneto is waiting to guard the jump-in or anti-air it. Both choose again while Ryu is in the air
            (see <a href="#wake-second">the second step</a>).</li>
          <li>Measured, the chicken guard against the throw: Ryu's 9 or 16 frames of lead are real, but the air guard has pushed the
            two apart, and a Shoryuken on landing (its motion entered on the ground from the landing frame, starting on 45 or 32)
            misses Magneto. A motion entered in the air is gone on landing: LP pressed on the landing frame or up to 3 after it
            gives a standing normal.</li>
          <li>Measured: with ↑ held, Guile is in his pre-jump on frame 1, Magneto's meaty cr.LK misses, and he is airborne on 4; the
            same in 82 jump-vs-meaty cells of the all-pairs runs.</li>
          <li><b>Up on 1, a move on 2:</b> a special, hyper or command throw comes out of the jump start on frame 2 with up still held,
            so its motion or charge is done before frame 1. The low of frame 1 has passed under; what decides the rest is the move's own first
            frames. Measured, one row a move (82 moves of 36 characters, the explorer's ↑ rows) against Magneto's meaty cr.LK, active on 1 to 4: 25 hit him
            (Ryu's Shoryuken on 5, Ken's Tatsumaki and Psylocke's Leaping Slash on 4), 2 throw him, 4 take the cr.LK on armour, and 51 are hit on 2.</li>
          <li>Measured, the same 82 against his other setups: what is active on frame 1 and reaches a jump start (cr.HP, s.LP, the
            tri-jumps, the EM Disruptor) hits all but Juggernaut's two armoured moves and Captain Commando's Captain Kick, which
            hits the cross-up on 8. The throw on frame 4 takes 50; 29 hit or throw him first. Of the 82, he blocks or avoids 73 when he
            waits, and punishes 60 of those (each normal tried on the defender's landing and as soon as he is free; Ryu's two are not tried).
            His own normals decide that: Yoga Noogie, Super Sand Splash, Rocket Launcher and Fuusetsu Zan leave him free first, out of reach.</li>
          <li>Measured, everyone's setups against Ryu's two: the Shoryuken (on 5) beats the meaty low of 51 of 55 attackers and loses to
            Guile's, Jin's, Sentinel's and Tron's. The Hadouken (on 9) loses to every one.</li>
          <li>Up-forward gets the same result as up for all 56 against the low, and for all 82 moves but Zangief's three 360s, which come out
            only with straight up (measured from the front).</li>
          <li><b>Crossed up by a low</b> (measured): straight up on 1 gets over it for 53 of 56, as from the front. He turns and starts the
            jump on the same frame. Up-forward and up-back are both hit on 1, and down-back for the new side blocks. A special's motion goes toward the side he
            faced as he fell: Ryu's Shoryuken then hits on 5, and with the motion for the new side it doesn't hit.</li>
          <li>Direction (measured): up-forward carries a short move further than up. Psylocke's heavy Psy-Blade misses at the cr.LK's spacing
            with ↑ and hits on 6 with ↗.</li>
          <li><b>Jump guard cancel</b> (up on 1, guard on 2, a button on 3; measured against Magneto's cr.LK): frame 2 is always a guard frame, because
            <code>act_jump</code> checks for a guard and never for a normal, and a button pressed on the guard's own frame is lost.
            With the low still active on 2 it is only a block: crouching for 53 of 56, while a standing guard is hit. So against Magneto's meaty cr.LK it is a crouching guard.{' '}
            <Info title="When the low is gone by frame 2">If the low's last active frame is 1, a throw comes out on 3 for 51 of 56 (→+HP, Cable's
              →+HK; none for Anakaris, Hulk, Roll, Servbot and Venom), or a light that hits on 4 at the soonest. That happens only when the game updates
              the defender first on the guard frame. In the other order he just jumps, and the player can't choose which. A low that ends on 2 or 3 moves it all one
              frame later each; on 4 only Zangief is still on the ground.</Info></li>
          <li><b>Normals that go over a late low</b> (measured against Magneto's cr.LK started on 2 to 5): Wolverine's and Bone Wolverine's cr.HP, Chun-Li's ↙+HK, Jin's s.HK, and Ryu's and Psylocke's →+HK, pressed on
            2 out of a held guard, leave the floor on their first frame and go over it, whichever fighter is updated first. A low on 1 is blocked by the held guard.</li>
          <li>With the charge kept and ↑ + K in by frame 1, Guile's Flash Kick starts on frame 1 itself, with no pre-jump. The light one has no
            hurt box for its first 6 frames: it goes through the same meaty cr.LK and hits on 7 (measured, True Reversals on or off). With ↑ on 1
            and K on 2 it starts on 2 and hits on 8. With both on 2, a low active on 1 hits him first.</li>
          <li>The same idea is documented for other Capcom games: hurt boxes turning into air boxes on the first pre-jump frame in
            JoJo's Bizarre Adventure HFTF <Cite id="jojoSys" />, and jumps that lows can't hit during start-up in Marvel vs. Capcom:
            Infinite <Cite id="toolAssisted" />. For MvC2 the disc data and the code above settle it.</li></ul>}
        code={<><Code f="src/pl_act.c" l="51-55" fn="pl_stand_ret" />, <Code f="src/pl_main.c" l="520-534" fn="act_jump" />, the box sets of the jump animations (frame bytes 18–19; the move viewer shows them)</>}
        play="A meaty low has an answer with no special at all: jump straight up or forward (measured). A fast special from the jump start, its button on frame 2, turns that into a hit back: Ryu's Shoryuken beats nearly every meaty low. With the button held through the get-up, Guile's Flash Kick starts on frame 1 with no pre-jump and beats it too. Up-back gives none of it against a meaty either, because it guards instead." />

      <Spec name="From a real knockdown" tags={['measured', 'Magneto, Sentinel, Cable, Iron Man and Storm attacking, all defenders']}
        trigger="The attacker sweeps or slams the defender, recovers, walks if he has time, and starts his setup. Nobody is put in place."
        numbers={<ul><li><b>Magneto's sweep:</b> he is free 21 frames before frame 1, 83 to 165 units away. It slides him through 19 wide defenders, so he ends up behind them.</li>
          <li><b>Magneto's air-combo slam:</b> free 22 to 26 frames before frame 1, 113 to 147 units away (Servbot 251).</li>
          <li><b>Sentinel's sweep:</b> free 20 frames before frame 1, 258 to 305 units away. Walking in, he is too slow for his close attacks. Dashing in, his s.HK, his cr.LK and an instant overhead land on frame 1 against all 56 defenders, and his throw takes all 56 standing on frame 4. Only Silver Samurai crouches out of its reach.</li>
          <li><b>Cable's sweep:</b> free 37 frames before frame 1, 130 to 140 units away. His jump-in is still 175 units up on frame 1, so it only reaches the tallest defenders.</li>
          <li><b>Iron Man's sweep:</b> free 38 frames before frame 1, before the defender has come down (frame −35 is his first lying down). That is enough time for a flight, and for a tri-jump that crosses up.</li>
          <li><b>Storm's sweep:</b> free 28 frames before frame 1, 155 to 167 units away. Her cross-up tri-jump uses j.LK, because her j.HK has to be pressed before she is past the defender and runs away from him.</li>
          <li><b>A cross-up</b> has to be more than 14 dots (23.3 units) past the defender when it hits. Nearer than that, holding back still guards it.</li>
          <li><b>Turning round takes frame 1.</b> A defender who gets up facing the wrong way still jumps on frame 1 with ↑. With ↗ or ↖ he walks for a frame and jumps on 2, so a meaty low hits him.</li>
          <li><b>After a guard stun</b> a fighter can attack at once. He can't walk for about 13 frames.</li></ul>}
        more={<ul><li><b>The 19 he slides through:</b> Amingo, Anakaris, Blackheart, Cable, Captain Commando, Colossus, Dhalsim, Doom, Juggernaut, Magneto, Marrow, Omega Red, Sabretooth, Sentinel, Shuma-Gorath, Silver Samurai, Thanos, Venom and Zangief.</li>
          <li><b>Motions and guards read different sides:</b> until he turns, the game reads his motions by the way he still faces, and a guard counts from where the attacker is. So the last ↘ of a reversal motion is ↙ once he has turned, and with no reversal out he guards.</li>
          <li><b>Why ↗ is a frame late:</b> the turning state asks for a command, a normal, a guard and a walk before it asks for a jump (<Code f="src/pl_main.c" l="646" fn="act_turn" />, <Code f="src/pl_act.c" l="476" fn="pl_turn_ck" /> with its 14 dots).</li>
          <li><b>Blocked is not safe:</b> every defender who blocks Magneto's EM Disruptor on frame 1, standing or crouching, can punish it with a normal, and 50 of the 56 can punish his cr.HP. None of the normals of Cyclops, Dan, Guile, Roll, Sentinel or Zangief lands in time after the cr.HP. After Sentinel's dashed-in s.HK, blocked standing or crouching, 46 of the 56 land a normal through his armour. The other 10 are B.B. Hood, Dan, Guile, Mega Man, Roll, Ryu, Sakura, Strider, Tron and Zangief. His blocked cr.LK is safer: 20 of the 56 punish it. A throw tried too early comes out as s.HP, and most defenders punish that too when they block it.</li>
          <li><b>Sentinel's dash-in:</b> forward, forward from frame −21 (LP+HP on his first free frame gives a normal, not a dash). It covers 13.3 units a frame, and a button or ↓ ends it. No throw comes out of a dash, so ↓ on −8 stops it, he walks in from −2, and → + HP goes on 4.</li>
          <li><b>Sentinel up close:</b> his s.LP on frame 1 passes over 10 crouching defenders, who punish it: B.B. Hood, Mega Man, Morrigan, Omega Red, Roll, Sakura, Shuma-Gorath, SonSon, Spider-Man and Spiral. It passes over Servbot standing too. Once a standing guard has blocked it, his low hits 52 defenders who stay standing. His s.HP, a throw tried too early, passes over 42 defenders, and the other 14 block it and punish it.</li>
          <li><b>Iron Man when blocked:</b> every defender can punish his s.HK. Roll and Servbot crouch under it and punish the miss. 47 of the 56 can hit him out of the air after a blocked flight j.HK. After a blocked j.↓+HP he is free 5 frames before a crouching defender. It is no overhead: all 56 guard it crouching.</li>
          <li><b>The Unibeam</b> passes over 12 crouching defenders, who all punish it: B.B. Hood, Cammy, M. Bison, Mega Man, Morrigan, Omega Red, Roll, Sakura, Shuma-Gorath, SonSon, Spider-Man and Spiral. It passes over Servbot standing too.</li>
          <li><b>Storm when blocked:</b> every defender can punish her Typhoon on frame 1. Only Anakaris, Blackheart, Doom and Venom punish her s.HK. Her s.HP on frame 1, a throw tried too early, passes over 14 crouching defenders, who hit her on 8 to 11: B.B. Hood, Bone Wolverine, Cammy, M. Bison, Mega Man, Morrigan, Omega Red, Sakura, Shuma-Gorath, SonSon, Spider-Man, Spiral, Strider and Wolverine.</li>
          <li><b>Storm's Lightning Attack</b> (↘ + HP + LK in the air) starts to dive 10 frames after the press and falls about 17 units a frame. After a forward jump on frame −27 it lands on frame 1 against every defender, and it is guarded high or low. A defender who blocks it is free on 35. Storm bounces up and away and is out of the move on 50, still in the air. 15 defenders can hit her before that from a standing guard, and 17 from a crouching one.</li>
          <li><b>A super flash loses the button:</b> a punish pressed while the flash holds the game still doesn't come out. It has to be pressed after it.</li>
          <li><b>Jump-ins over a crouch:</b> Magneto's jump-in j.HK hits a standing Doom, Magneto or Thanos on frame 1 and passes over them crouching.</li>
          <li><b>Two reversals must be blocked standing:</b> Chun-Li's Sen'en Shuu and Juggernaut's Juggernaut Body Press hit through a crouching guard. Ryu's and Akuma's stepping heavy punch does too.</li>
          <li><b>The Charged Mega Buster needs HP held for 88 frames</b> (<Code f="src/s_pl1c.c" fn="com_buster" />). Being hit doesn't reset the count. So Mega Man has to be holding HP before the sweep hits him.</li>
          <li><b>A blocked Body Press is punished:</b> Magneto and Sentinel both hit Juggernaut before he recovers. Magneto's first hit is taken by the armour, and the next one lands.</li>
          <li><b>How it is tested:</b> each cell is played from the knockdown, then played again with the side that comes out ahead trying a punish (<code>tests/autotest/test_pair_att.py</code>).</li></ul>}
        code={<><Code f="src/pl_main.c" l="646" fn="act_turn" />, <Code f="src/pl_act.c" l="476" fn="pl_turn_ck" /></>}
        play="A cross-up after the sweep also costs the defender his ↗ jump on frame 1. Hold ↑ instead, or guard the other way." />

      <Spec name="Magneto's follow-ups" tags={['measured', 'Magneto and Psylocke, all defenders']} id="wake-followups"
        trigger="One of Magneto's setups hit or was blocked, from his real knockdown. He goes on from the first frame he can, and Psylocke (A1) is there to call."
        numbers={<ul><li><b>A light that hits is a full combo on everyone it stuns.</b> cr.LK with A1, then cr.MK: her blade launches, and he follows with a super jump, an air dash and an air combo into the slam. It does 37 on Ryu after a meaty cr.LK, 39 after the front tri-jump and 48 after the cross-up.</li>
          <li><b>The air dash comes first.</b> The blade leaves the defender about 205 units away. The launcher's usual air combo only lands its j.LK from there. An air dash as soon as the super jump is up closes the distance, and j.LK chains into j.HP.</li>
          <li><b>The cr.HP launcher</b> needs no assist and does 33 on Ryu when it is the setup itself. It is the best follow-up on Servbot (47), whom the blade doesn't carry up, and on Spider-Man by a point (44).</li>
          <li><b>A block guarantees nothing.</b> For every defender without armour, each follow-up has an answer that stops it. Psylocke with cr.LK, cr.MK is the safest: nobody can interrupt it after a blocked cr.LK.</li>
          <li><b>Armour is worse than a guard.</b> It holds Hulk, Juggernaut and Sentinel 5 frames longer than Magneto. After a cr.LK or s.LP on the armour, the chained cr.MK hits on 14, before they can guard.</li></ul>}
        more={<ul><li><b>Damage after a meaty cr.LK, whole combo:</b> 50: Akuma, Bone Wolverine, Roll; 49: Anakaris; 47: Servbot; 46: Strider, Wolverine; 45: Marrow; 44: Spider-Man; 43: Morrigan; 40: Sabretooth; 39: Cable, Cammy, Dan, Dhalsim, Felicia, Iceman, Psylocke, Shuma-Gorath; 38: B.B. Hood, Chun-Li, Hayato, Jill, Ken, Magneto, Mega Man, Spiral, Storm; 37: Amingo, Captain Commando, Charlie, Cyclops, Gambit, Guile, Iron Man, Jin, M. Bison, Ruby Heart, Ryu, Sakura, Venom, War Machine; 36: Doom, Silver Samurai; 33: Captain America, Omega Red, Rogue, Thanos, Tron, Zangief; 32: Blackheart; 29: Colossus.</li>
          <li><b>After the front tri-jump:</b> 53: Akuma, Bone Wolverine, Roll; 49: Anakaris, Spider-Man, Strider, Wolverine; 44: Marrow, Morrigan, SonSon; 41: Dan, Dhalsim, Felicia, Iceman, Shuma-Gorath; 40: B.B. Hood, Hayato, Jill, Ken, Magneto, Mega Man, Sabretooth, Spiral, Storm; 39: Amingo, Cable, Cammy, Captain Commando, Charlie, Cyclops, Gambit, Guile, Iron Man, Jin, M. Bison, Psylocke, Ruby Heart, Ryu, Sakura, Venom, War Machine; 38: Chun-Li; 35: Captain America, Doom, Omega Red, Rogue, Silver Samurai, Thanos, Tron; 32: Blackheart, Zangief; 29: Colossus.</li>
          <li><b>After the cross-up tri-jump:</b> 65: Akuma, Bone Wolverine; 60: Anakaris, Strider, Wolverine; 55: Marrow, Morrigan, SonSon; 51: Dan, Dhalsim, Felicia, Iceman, Shuma-Gorath; 49: B.B. Hood, Hayato, Jill, Ken, Magneto, Mega Man, Sabretooth, Spiral, Storm; 48: Amingo, Cable, Captain Commando, Charlie, Cyclops, Gambit, Guile, Iron Man, Jin, M. Bison, Ruby Heart, Ryu, Sakura, Venom, War Machine; 44: Captain America, Doom, Omega Red, Rogue, Silver Samurai, Thanos, Tron; 40: Hulk, Zangief; 39: Chun-Li; 36: Colossus.</li>
          <li><b>After a blocked meaty cr.LK:</b> a walk-in throw takes a crouching guard on 31 to 40 (all but Cable and Silver Samurai, where it doesn't reach). Another tri-jump hits a crouching guard too, on all but Hulk, Juggernaut, Roll, Sentinel and Servbot, where none of the timings tried reached. The chained cr.MK and cr.HK hit a defender who stands up.</li>
          <li><b>What answers it:</b> the push block sends him out of reach. A mashed cr.LP beats the cr.HK on all 56, and the walk-in throw on all but Juggernaut and Servbot. The shimmy blocks the mash.</li>
          <li><b>After a blocked front tri-jump</b> he is on the ground on 14, so the walk-in throw comes sooner, on 26 to 32, and takes a standing guard too. The defender's own throw takes him first if it is mashed.</li>
          <li><b>Psylocke's dash-over setup:</b> dash in and cr.LK again as the defender comes down.</li></ul>}
        code={<><Code f="src/s_pl2c.c" fn="nml_tbl" />, <Code f="src/pl_com.c" l="325-421" fn="partner_ck" />; measured: <code>tests/autotest/test_pair_second.py</code></>}
        play="Press A1 with the chained cr.MK every time. If the first one hit, it is the best combo Magneto has. If it was blocked, it is his safest way to go on." />

      <Spec name="Each attacker's own setups" tags={['theory', 'all characters']} id="wake-own"
        trigger="In the explorer, each attacker's columns are the setups he really has after a knockdown, each kept only if that knockdown leaves him free in time to start it."
        numbers={<ul><li><b>The bound:</b> a setup's first input comes no earlier than the attacker's first free frame after his own knockdown, as measured in wakeup_free.json. The time before the get-up is never borrowed.</li>
          <li><b>Jump-ins:</b> against Ryu only 8 of the 56 fit: Hulk, Tron, Amingo, B.B. Hood, Silver Samurai, Blackheart, Thanos and Servbot.</li>
          <li><b>Flight high</b> fits for Magneto, Storm, Sentinel, Iron Man, War Machine, Doom and Dhalsim; only Iron Man's and Dhalsim's unfly low fits frame 1.</li>
          <li><b>Through him, dives and drops, projectiles:</b> mostly kept with their timing unknown.</li>
          <li><b>Forward air dash:</b> Spider-Man, Tron and SonSon reach. <b>Teleports:</b> only Strider's (32 frames) fits.</li>
          <li><b>Command grabs</b> can take him on frame 1, in a jump's pre-jump frames and through a guard, and can't be teched (inferred from the code, not tested).</li></ul>}
        more={<ul><li><b>The bound:</b> the knockdown is his sweep, or the launcher or Omega Strike where his sweep doesn't knock down; Magneto's air-combo slam per defender.</li>
          <li><b>Jump-ins:</b> a plain forward jump, its air normal active on frame 1 at the first frame of the fall its hit box reaches
            the standing defender's head (jump_spd_tbl and the disc's boxes). For the rest the jump needs more frames than the
            knockdown leaves: the jumps need 23 to 58 frames before frame 1, and the knockdowns leave the attacker free 18 to 68
            frames before it (most of them 20 to 40).</li>
          <li><b>Flight:</b> ↓↙← with both kicks (one kick does nothing). A button on the take-off's 9th frame ends it and starts
            nothing; the air normal is the next press (measured with Sentinel: kicks on -20, HK on -12, HK on -9, hit on frame 1 from
            his sweep's distance with no drift). M. Bison misses by a frame. Unflying (the flight command again) drops him, about 10
            frames of fall, so the low comes late: Sentinel's cr.LK is active on frame 20 (measured: he lands on 11 and the press on
            the landing frame is lost). The 9th-frame cut and the fall are measured on Sentinel only and assumed for the others.</li>
          <li><b>Through him:</b> body collision (pl_push) is skipped while either fighter's push_ng_timer is set, and the moves
            that travel through set it every frame: Sabretooth's Berserker Claw (a 20- or 32-frame dash that stops early only when
            guarded), Wolverine's Berserker Slash, Venom Fang, Shuma-Gorath's Mystic Smash; and, without attacking, Captain America's
            Cartwheel, Ken's Zenpou Tenshin and SonSon's Hofuku Zenshin. The downed fighter's timer is cleared before the get-up
            (act_down), so a rising fighter has his body again. The cartwheel, roll and crawl take 31 to 51 frames and don't fit
            after a knockdown; the attacks that pass through are kept with their timing unknown (their speed is a table in the
            move code).</li>
          <li><b>Dives, drills and drops:</b> the air command normals (stick ↓, ↘ or →; one per direction) and the air specials
            that dive (Cannon Drill and Strike, Tenma Kuujinkyaku, Dankuukyaku), judged as an air attack in front on frame 1. Their
            travel is set by their move code, so the plain jump's fall gives the bound: only Zangief's j.↓ + LP and j.→ + HP and
            Hayato's j.↓ + HK fit even at that speed; the rest are kept with their timing unknown.</li>
          <li><b>Instant overheads from command normals:</b> the six plain air normals are allchars' search; a command normal that
            reaches lower on its first active frame gets its own column. Only Chun-Li's j.↓ + HK does (its data has it active
            on its first frame: worth a check in the game).</li>
          <li><b>Forward air dash:</b> the nine forward-only dashers get jump, dash, air normal on frame 1, if the dash's height
            ten frames into the jump brings the attack's box down to his head. The ten frames are measured only on Magneto's and
            Storm's super jumps.</li>
          <li><b>Teleports:</b> Akuma's and Sakura's Ashura Senkuu, Dhalsim's Yoga Teleport, M. Bison's Warp and Spiral's teleport
            take 39 to 76 frames.</li>
          <li><b>A low from behind after a teleport:</b> the defender turns as he gets up and every held direction means its mirror (measured
            against the cross-up tri-jump): → is a standing guard and the low beats every held guard; ↑ and ↖ (up-forward after the turn)
            jump over it; and the ↘ a reversal motion leaves held, read as ↙, blocks it when True Reversals is off (inferred).</li>
          <li><b>Command grabs:</b> <code>nml_catch_ng_timer</code>, the 3 frames after the get-up, protects from normal throws only
            (catch_ck); a special catch (pl_sp_catch_ck) is refused only while the defender is invincible, and pl_catch_escape follows
            catch_ck. Most grabs have no box in the data: their catch follows the start animation (Zangief's Spinning Pile Driver: 6
            frames, so the catch is on its 7th). After their own knockdown Zangief's SPD, Morrigan's Vector Drain, Venom's Web Throw,
            Amingo's grab, Felicia's Hell Cat and Colossus's Giant Swing make it; the Flying Power Bomb (68 frames), Spider-Man's Web
            Throw and Spiral Catch don't.</li>
          <li><b>No roll once lying down:</b> the roll is taken only as he lands from the knockdown (<code>dm_buttobi_down</code>,
            <code>dm_slam_down</code>), with the input already read by <code>sjump_ukemi_ck</code>; the slam's reaction sets
            <code>ukemi_flag</code> as every knock-flying one does (<code>dm_blow_set</code>, <code>dm_down_set</code>). Entered while Ryu
            lies there after Magneto's slam, the input does nothing (measured). So the wake-up explorer has no roll row.</li>
          <li><b>Projectiles</b> are effects, with no frames of their own in the bundled data: their columns are judged by rule (guarded
            high or low unless the hit data says low, a jump's start is at their height, an invincible reversal passes through and finds
            the attacker far away), and their timing is unknown.</li></ul>}
        code={<><Code f="src/hit.c" l="287-343" fn="catch_ck" />, <Code f="src/pl_com.c" l="236-251" fn="sjump_ukemi_ck" />, <Code f="src/pl_act.c" l="347-473" fn="pl_catch_escape" />, <Code f="src/pl_sub.c" l="544-615" fn="pl_push_ck, pl_push" />, <Code f="src/pl_main.c" l="1148-1195" fn="act_down" />, <Code f="src/s_pl2b.c" l="1001-1062" fn="berserk_init, berserk_move" />, web/src/design/ownsets.ts, tests/autotest/wakeup_own.ts</>}
        play="A sweep mostly leaves 20 to 40 frames, and a full jump or a teleport takes more. What fits is the ground meaty, a frame-4 throw, a command grab, flight with its take-off cut short, and for the characters with an 8-way air dash, the tri-jump."
        note="Theory: none of these columns has been played in the game. The cells that reuse a measured situation (the meaty low reached by unflying, for one) carry the measured result. A column whose timing rests on a value not measured for that attacker is marked ≈ in the explorer, with the values listed." />

      <h3 id="wake-chart">Interaction chart</h3>
      <p>The wake-up is a guessing game <Cite id="sirlin" />: each defence beats some of the attacker's options and loses to others.
        From the defender's side (green wins, red loses, amber neither):</p>
      <div className="chart-scroll"><table className="grid rps"><thead><tr><th>Defender ↓ / attacker →</th><th>Meaty strike</th><th>Throw on frame 4</th><th>Wait and block</th></tr></thead>
        <tbody>{RPS.map(([name, ...cells]) => <tr key={name}><th>{name}</th>{cells.map(([t, k], j) => <td key={j} className={k}>{t}</td>)}</tr>)}</tbody></table></div>
      <p>Guarding at the wrong height loses to the meaty too, which is what tri-jumps, cross-ups and assists play on.</p>

      <h3 id="wake-best">Best options</h3>
      <BestWakeup />

      <h3 id="wake-second">The second step</h3>
      <p>When Ryu blocks one of Magneto's light setups (the meaty cr.LK, the s.LP and both tri-jumps), both sides choose again as the
        block stun starts; when he jumps up or forward out of the meaty cr.LK, they choose again while he is in the air. Picking
        such a cell in the <a href="#explorer">explorer</a> opens a second matrix, every pair played in Flycast (456 pairs,{' '}
        <code>tests/autotest/test_wakeup2.py</code>), scored by who is hit or thrown first. The other defenders have theirs too, played from Magneto's real knockdowns (<a href="#wake-followups">his follow-ups</a>). After a hit, Ryu's lists have the two air combos into the slam from those as well.{' '}
        <Info title="With the assist called, every defender">With Captain Commando called (Ryu when Captain Commando defends), Magneto's second step is played against all 56 defenders,
          both characters on the screen (<code>tests/autotest/test_pair_second.py</code>). A light or a tri-jump that hits goes into a double snapback in 587 of the 607
          different hits, and his dash with Psylocke's call in 102 of 159; after all 689 of them he launches the assist over and over to the KO, on launcher 11 (10 on 12 of Ryu's), and the assist never leaves the stage. Sentinel is the one
          defender with none, because nothing combos on him. Against Cammy, Jin, Servbot, Storm, SonSon and B.B. Hood some of the hits have none either. The cross-up tri-jump against Dhalsim, Gambit,
          Hayato, Morrigan and Spiral has one hit each whose snapback catches the defender alone. The cr.HP launcher goes into the air combo but no snapback. A blocked cr.HP is hit by
          the Corridor unless he cancels it into his flight, which leaves 44 of the 56 defenders with nothing; a blocked EM Disruptor
          can't cancel, so the Corridor hits and most defenders join it. Without the call, the snapback catches the defender alone after 585 of 597 light and tri-jump hits,
          and after 96 of 108 cr.HP hits, as he falls from Psylocke's blade.</Info>{' '}
        <Info title="The second step's options">Magneto's cr.MK (chained; after a tri-jump, from his landing, the cr.LK →
          cr.MK with Psylocke's call, A1, the bread and butter), cr.HK and cr.HP launcher (not after the front tri-jump), a
          tick throw, a shimmy and another tri-jump; with Ryu's call, his cr.MK or cr.HP on Captain Commando and the
          snapback too. Against Ryu's crouch guard, stand guard, jump back, jab mash, throw mash, push block and heavy fireball
          (↓↘→+HP), which he starts once, on the first frame he is free and facing Magneto: still in a stun then, he goes on
          crouch-guarding. A reversal pressed later than that is a later decision, so the second step has none. The standing
          chain and heavies (s.MK, s.HK, s.HP) are left out: nothing they do the low ones don't do better.</Info></p>
      <ul>
        <li><b>A light that hits</b> decides its cell: it chains into a medium (the same button again) or a heavy (<Code f="src/s_pl2c.c" fn="nml_tbl" />), and everything combos.{' '}
          <Info title="Chains after a hit">Chains work on hit or block. After a meaty cr.LK the chain starts on frame 12, inside the hit
            stun: cr.MK, cr.HK, s.MK, s.HK, s.HP and the cr.HP launcher all combo, whatever Ryu presses. After a tri-jump that hits a
            crouching Ryu, the s.HP passes over him; everything else lands.</Info></li>
        <li><b>Scoring</b>: a hit or throw counts 1 for the side that lands it. With nothing landing the cell is neutral: after
          blocks it notes who is free first, by how many frames (even: the same frame); with no contact at all it is plain neutral.</li>
        <li><b>Blocked</b>, the second step is neutral: Ryu has an answer that nothing lands on, the push block, and the jab
          mash and the heavy fireball too after the meaty cr.LK. After a tri-jump Psylocke's blade (in on 29, or 34 after the
          cross-up; her Psy-Blade starting on 51 or 56) catches the jab mash, the throw mash, the stand guard and the jump back. With Ryu's call the
          push block stays safe only after the cross-up, where Ryu comes out ahead (33 in 100); after the meaty cr.LK, the s.LP
          and the front tri-jump no single answer is safe and the two sides' mixes come out even. The heavy fireball, started
          on Ryu's free frame (24, or 27 after the cross-up), hits another tri-jump every time and the walk-in tick throw after
          the meaty cr.LK; after the s.LP and both tri-jumps the tick throw takes him first. Against the chained cr.MK, cr.HK or
          launcher he is still in block stun on its frames, so it never comes out and he keeps guarding. Holding the first guard loses: a stand guard to cr.MK and cr.HK, a crouch
          guard to the tick throw and another tri-jump.{' '}
          <Info title="Ryu's answer after a block">The push block (LP+HP mashed in the block stun) pushes Magneto out of reach after the cr.LK, the s.LP and the front tri-jump.
            Nothing lands, but who is ahead varies: after a ground light, a cr.HK pushed away leaves Ryu 5 frames ahead (the cr.MK
            and the cr.HP launcher leave Magneto 5 ahead); against the tick throw, the shimmy and another
            tri-jump, with nothing to push, Ryu is still mashing and Magneto is free 16 to 44 frames first. After the cross-up,
            Magneto lands so close that the jab mash and the Shoryuken are safe too.</Info></li>
        <li><b>Jumped out of the meaty cr.LK</b>: Magneto is free on 14 and Ryu lands on 50 or 51. Magneto stands guard,
          anti-airs with s.HP or the cr.HP launcher, or meets the landing with a cr.LK or a throw; Ryu attacks with j.HK, air-guards
          and Shoryukens on landing, Shoryukens on landing, or lands and crouch-guards.{' '}
          <Info title="The jump-out, measured">Straight up, nobody has a safe choice: the j.HK beats the s.HP anti-air but trades with
            the cr.HP; the air guard and the landing Shoryuken beat the cr.HP (Ryu passes over it and Shoryukens Magneto in its
            recovery) but lose to the throw, which catches anything landing from 4 frames after Ryu touches down (on 1 nothing is
            thrown). Forward, Ryu crosses over and the j.HK is safe: no anti-air reaches it, and Magneto's guard, cr.LK and throw
            only leave him 4 frames behind. Straight up, a blocked j.HK leaves Ryu 2 frames ahead.</Info></li>
        <li><b>Specials in block stun</b> are refused (<Code f="src/pl_com.c" fn="sp_ok_ck" />: guard with the guard timer running), but a release counts as well as a
          press, so a Shoryuken whose LP is pressed on the last frame of the stun still starts on the first free frame (measured).</li>
        <li><b>Throws after a block</b> (measured, a crouching Ryu): after the blocked cr.LK and s.LP, Magneto walks in for 10
          frames and throws on Ryu's 11th free frame; after a blocked tri-jump, 7 frames after his block stun ends. A standing guard
          that holds back walks Ryu out of reach.</li>
        <li><b>The shimmy</b>: Magneto walks back (← held) while Ryu can't act yet, then holds ↙ from Ryu's free frame, a
          crouching guard at that range. He never attacks in it: Ryu's throw attempt out of reach is his s.HP, which reaches the
          shimmy and is blocked, and a jab mash or a Shoryuken is blocked or whiffs, leaving Magneto ahead for the next decision.
          On wake-up it is no sure punish against the rest of the cast (measured, each defender guarding as soon as he can): of 53
          jab mashes 22 are punished, of 35 throw attempts whose s.HP he blocks or makes miss 19. The guard pushes him about 270
          units out, so what works is one of s.LP, cr.LP, cr.LK or, against Guile, Doom, Ruby Heart and Tron, s.HP, pressed on his first free frame.
          After a cross-up tri-jump, ← walks toward Ryu, so he is still in throw range when Ryu is free and Ryu's throw lands.
          After the cr.HP launch Ryu is free in the air (52, down on 60): any back held is the same air guard and high or low
          counts only from the landing, so his answers are the jump-out's. His j.HK pressed on 54 hits the shimmy on 61 (on 50
          it is blocked, on 52 or from 56 it misses); the air guard, the Shoryuken on landing and the landing guard are all
          neutral (measured, <code>test_wakeup_hit.py</code> AIR_ROWS and the 'air probe' tests).</li>
      </ul>

      <h3 id="wake-later">Later steps</h3>
      <p>A cell goes on to a next step while it isn't <b>neutral</b>: nobody was hit or thrown, and the side free first can
        touch the other before he is free too (his quickest normal that reaches: its start-up plus the frames walking in to its
        reach; a lead of 3 frames or less is always neutral). Main cells with no second step get one, and second-step cells that
        aren't neutral link to one of six shared third steps (who is ahead, by how much, how far apart), each measured once in
        Flycast from one path that ends that way (<code>tests/autotest/test_wakeup3.py</code>). There is no fourth step: a third
        step that isn't neutral states who leads and by how much.{' '}
        <Info title="How a later step is played">Both choose as the step starts. The side still busy holds his guard (or his
          jump) until he is free, and a mash presses from the start. An attack walks in to its reach and comes out on its side's
          first free frame there. A light is pressed again every 3 frames, so on contact it chains into its medium (the magic
          series): MvC2 has no medium button. A throw waits until the other can be thrown. Every run first replays the earlier
          steps and must meet their measured contacts, or it doesn't count.</Info></p>
      <ul>
        <li><b>Walking and spacing</b> (measured): Ryu walks forward 6.67 game units a frame (4 dots), Magneto 5 (3 dots).
          Their push boxes stop them about 90 units apart.</li>
        <li><b>The guard after a block</b>: Ryu stays in his guard action for a few frames after the guard timer reaches 0, even
          holding forward. He can attack from the frame after it reaches 0 (<Code f="src/pl_main.c" fn="act_guard_hold" />).</li>
        <li><b>The s.LP over a crouch</b>: Ryu is free on frame 3 and Magneto on 13, so Ryu's jab hits on 6, his cr.LK on 7, his
          Shoryuken on 10 and his throw on 15, whatever Magneto guards. Ryu wins the cell.</li>
        <li><b>The True Reversal Shoryuken against the dash and Psy-Blade</b>: Magneto, over Ryu, lands on frame 36 about 258
          units behind him. Ryu lands on 39 and recovers until 56. Magneto's s.HP from where he lands hits on 45, and a dash-in
          throw catches Ryu on 66. Magneto wins the cell. His dash-in cr.LK and cr.HP launcher arrive after Ryu is free and are
          blocked.</li>
        <li><b>Blocks where one side is ahead</b> (the blocked cr.HP, Psy-Blade and dash + Psy-Blade, the throw tech, the
          Corridor): no option of either side beats everything, so these cells stay neutral, each with the options that are safe
          for Ryu. After the blocked Psy-Blade, his guards and his Shoryuken are safe, and the Shoryuken hits the walk-in throw; his jab mash loses to the cr.LK. After the
          throw tech, nothing lands for either side.</li>
        <li><b>Third steps</b>: with Ryu 20–29 ahead and close, every one of his attacks lands (the jab on 54, the throw on 73),
          whatever Magneto does. Ryu 7–15 ahead at mid range, or Magneto ahead, is neutral: each side's attack loses to some
          guard.</li>
      </ul>

      <h3 id="wake-os">Option selects</h3>
      <p>One input that does different things depending on what the game sees <Cite id={['infil', 'seaLeaf', 'ghetto']} />. These
        come from the order the code checks things in:</p>
      <ul>
        <li><b>↖ on wake-up:</b> a guard if an attack is out, else a jump; during the 4 pre-jump frames an attack that appears still turns it into a guard (<Code f="src/pl_main.c" l="520-534" fn="act_jump" />). It loses to meaty lows (it guards standing) and to throws.</li>
        <li><b>↖ with an attack already out:</b> a standing guard only through the guard's first picture (<Code f="src/pl_main.c" l="908-922" fn="act_guard_start" />; 2 frames for Ryu, 4 for Servbot); then the held ↖ jumps out of the guard as an air guard, off the ground on frame 7.{' '}
          <Info title="Up-back out of a guard"><Code f="src/pl_main.c" l="924-966" fn="act_guard_hold" />, with nothing blocked yet,
            checks for a jump before the guard direction. A move active before he leaves is blocked standing; a later one is
            air-guarded if it reaches the rising jump, and misses if it doesn't (measured in the all-pairs frame-1 throw setups:
            Psylocke's s.HP, active on 6, is blocked standing; Akuma's stepping punch, active on 27, passes under the jump).</Info></li>
        <li><b>↑ or ↗ on wake-up:</b> no guard, but the jump's box from frame 1: it beats every meaty low and loses to highs, mids and a frame-4 throw. A charge reversal (Guile's Flash Kick, Charlie's Somersault Shell) held through the get-up comes out on frame 1 itself, with or without True Reversals.{' '}
          <Info title="Charge reversals on frame 1">The charge counts through the knockdown, because the command check runs every
            frame whatever the state (<Code f="src/pl_main.c" l="244" fn="pl_wait_com_ck" />, <Code f="src/pl_com.c" l="670-679" fn="com_tame_hold" />;
            Guile's needs 40 frames of ↓), and its last step reads the button as held, not as a new press (<Code f="src/pl_com.c" l="707-712" fn="com_tame_sw" />).
            So with ↑ and the button held through the get-up, the command is still whole on frame 1, the first frame a special is
            allowed. A motion special's press made during the get-up is lost instead. Measured: Charlie's shell and Guile's kick start
            on frame 1 and hit on 7, with True Reversals on or off, also through a hit already active on frame 1 (see the charge reversal note below). An assist call in the get-up takes frame 1: the special then starts on 2.</Info></li>
        <li><b>Two buttons, no motion (Zangief's Double Lariat, P+P):</b> there is no motion to buffer; a press during the get-up is lost.{' '}
          <Info title="The Double Lariat on wake-up"><p>Measured in the all-pairs tests: one that reaches the game on frame 1 itself
            brings the Lariat out on frame 1, with True Reversals on or off (pressed for frame -2 or 0, Zangief stood on frame 1;
            pressed for frame 1, the Lariat beat Magneto's s.HP on frame 6).</p>
            <p>Measured against the meaties: Zangief's Double Lariat (LP+HP) comes out on frame 1 only with True Reversals: frame 1 is
              still the get-up's last (dm_flag 0), so it runs a frame behind its frame data, its hurt boxes back on 5 and its hit on 6.
              Without True Reversals the press on frame 1 is his s.HP: he stands, and the meaty cr.LK, s.LP, s.HK and the tri-jump hit
              him on frame 2; the shimmying Magneto blocks the s.HP on 17.</p></Info></li>
        <li><b>→ + HP:</b> a throw if the target is in reach and throwable, else the normal. Against a waking Ryu on frames 1–3, or a guarding one, Magneto gets s.HP: a meaty and a throw in one input (<Code f="src/pl_act.c" l="195-200" fn="pl_nml_atck_ck" />).</li>
        <li><b>↙ + LP+HP:</b> a push block after a blocked hit (<Code f="src/pl_com.c" l="188-200" fn="dash_cancel_ck" />), plain guarding while an attack is out, and with nothing out a crouching normal (Ryu's cr.HP), not a back dash.{' '}
          <Info title="The push-block mash on wake-up">↙ is a crouch, and a crouch checks normals before the dash (measured: Ryu's
            cr.HP). On wake-up a normal pressed on frame 1 is lost in the get-up (with an assist called, LP+HP there is a back dash), so the
            row presses from frame 3 and its cr.HP starts there. It hits an attacker still in his move and is blocked from his first free frame on: Cyclops's, Guile's and Ruby Heart's
            s.LP leave him free on 12, when Ryu's cr.HP is active, and they block it; after Magneto's, free on 13, it hits. Its first
            picture stands higher than the crouch: Magneto's s.LP passes over Omega Red's crouch and hits his cr.HP's start-up on
            frame 3 (measured). Each frame's attack boxes meet that frame's cr.HP pictures: Magneto's walk-in s.HP, which reaches the
            settled crouch, passes over Wolverine's, Bone Wolverine's and Spider-Man's cr.HP start-up, and their cr.HP hits him;
            Chun-Li's, Gambit's and Psylocke's s.HP, still out as Ryu's cr.HP comes out on 12, trade with it (measured). Zangief's
            LP+HP is his Double Lariat, not a cr.HP: pressed on 3, it hits on 7, and with no throw box on its first frames it beats
            the frame-4 throw (measured).</Info></li>
        <li><b>Any held direction against a cross-up:</b> the waking fighter turns to face the attacker behind him as the get-up ends, and the stick is read from the new facing (<Code f="src/pl_act.c" l="723" fn="pl_guard_req_ck" /> takes back from the opposing point, wherever it is). A held ↗ becomes up-back, a standing guard with an attack out; the ↘ a reversal motion leaves held becomes ↙, a crouching guard; and a True Reversal special comes out toward the attacker (all measured with Ryu against Magneto's tri-jump and Dash+A).</li>
        <li><b>Mashing → + HP when thrown:</b> the tech input is the throw input, so one mash throws a fighter in reach and techs a throw.</li>
        <li><b>Q.C.F. + assist:</b> a snapback with a level, an assist call (on the release) without.</li>
        <li><b>Motion + two punches:</b> the hyper with a level, else the heavy special.</li>
        <li><b>Negative edge:</b> hold the special's button while getting up and let go on the first frame a special is allowed: the release completes the motion, giving two chances (press, release) at the one frame.</li>
      </ul>
      <p>Measured on wake-up, across all characters:</p>
      <ul>
        <li><b>The tri-jump needs a fast air dash:</b> Magneto's and Storm's down-forward dash puts the j.LK on Ryu's frame 1; Doom, Iron Man and War Machine dash slowly, and an empty tri-jump can't land by frame 4 after a knockdown: about frame 9 at best (measured).{' '}
          <Info title="Tri-jump timing">
            <p>The dash comes out 10 frames into the super jump at the earliest (sooner, LP+HP is an air normal). Magneto's and Storm's
              down-forward dash puts the j.LK on Ryu's frame 1 from a super jump 17 frames before; Doom, Iron Man and War Machine need
              the super jump 24 frames before and the dash at 14. Their forward dash barely moves them, so no cross-up
              from the page's usual spacing, with the tri-jump or with Psylocke (after his own sweep Iron Man has the time, and crosses up with j.LK): called, then jumped and dashed as Magneto does, Doom was still 36 units in front on frame 0
              and 5 on frame 2 (measured).</p>
            <p>The empty tri-jump (a super jump, an air dash down-forward, a low as he lands) can't land by frame 4 after a knockdown
              for Magneto, Storm, Dhalsim, Doom, Iron Man or War Machine. Magneto's dash lasts 23 frames, skimming 16 dots up, and he
              falls for 10 more, so he lands on frame 19 at the earliest. Storm's comes out 10 frames into the super jump at the
              earliest and lands about frame 9, even from her first free frame. Dhalsim's, Doom's, Iron Man's and War Machine's dash
              comes out on -14 at the earliest (ten frames into a super jump from their first free frame, -24) and lasts to frame 3.
              Dhalsim lands on 8; the three fliers are still about 34 units up, so a low pressed on 4 comes out in the air (measured).
              Blackheart's dash has no down-forward.</p>
            <p>Magneto's tri-jump in front is ↓+LK, its box 23 dots lower than the j.LK's: timed for Ryu it meets every crouching
              guard on frame 1 but Servbot's (42 dots), which a jump one frame sooner meets on 1 (measured). Magneto then lands, and
              the kick ends, on frame 4 less the frames it is sooner. A reversal it doesn't reach by then goes through: active by the
              landing frame, it hits him (Psylocke's Psy-Blade on 4); later, he blocks it on the ground (Cammy's Cannon Spike, Guile's
              Somersault Kick, Wolverine's Tornado Claw, Omega Red's Omega Strike, Spider-Man's Spider Sting) (measured).</p></Info></li>
        <li><b>A charge reversal on frame 1</b> (Guile's Somersault Kick, Charlie's Somersault Shell) goes through Magneto's meaty cr.LK, s.LP and s.HK active on frame 1, as their frame data has it: their dm_flag stays set, and the special's first picture has no hurt box (measured).</li>
        <li><b>A reversal is hit only where the attack reaches it:</b> once its hurt boxes are back, on the first frame the attack's boxes reach them, not the first frame they are back.{' '}
          <Info title="Reversals and reach">Morrigan's Shadow Blade starts with one hurt box, 36 dots up, under Magneto's s.LP and
            s.HK, which it hits on 4, and under his tri-jump j.LK, which lands and blocks it. Wolverine's Tornado Claw and Rogue's
            Rising Repeating Punches go through the s.HK or s.LP the same way, and Guile's Somersault Kick and Charlie's Somersault
            Shell through the mistimed cr.LK (measured).</Info></li>
        <li><b>Three specials run differently from their frame data:</b> Cable's Psimitar (L) and Omega Red's Omega Strike are a frame ahead; Dan's Kouryuuken has hurt boxes from its first frame on a wake-up, so Dan has no invincible reversal.{' '}
          <Info title="Psimitar, Omega Strike, Kouryuuken">
            <p>Cable's Psimitar (L): <code>psimitar_init</code> sets the animation and runs <code>psimitar_move</code>, whose
              <code>pl_char_move</code> counts the first frame at once, so his hurt boxes come back and he hits on frame 4, not 5
              (measured: a trade with Magneto's meaty cr.LK and tri-jump on 4).</p>
            <p>Omega Red's Omega Strike: <code>strike_init</code> (<Code f="src/s_pl30.c" fn="strike_init" />) sets the animation and
              runs <code>strike_throw</code>, whose <code>pl_char_move</code> counts the first frame at once. As a True Reversal his
              hurt boxes come back on frame 4 and his first hit box is on 14, not 5 and 15 (measured: hit by Magneto's meaty cr.LK and
              thrown on 4; Magneto's whiffed s.LP ends on 12, and he blocks it on 14).</p>
            <p>Dan's Kouryuuken: <code>kouryuu_init</code> (0x8CE31B34, Dan's code slot) sets 21/37 (L) or 21/39 (H), then counts the
              use in <code>kouryuu_cnt</code> (char +0x2A5, wrapping at 4) and on three uses of four sets 21/3 (L) or 21/5 (H), which
              plays from the first frame. A wake-up reversal is a first use, so 21/3: it has hurt boxes from its first frame
              (measured: Dan's True Reversal is hit on frame 1 by the meaty cr.LK, s.HK and tri-jump, by the Psy-Blade on 2, and hits
              on 5), so his reversal cells use it. The fourth use keeps 21/37 or 21/39, with no hurt box on frames 1–19, and a flash
              colour (palette 8) (from the code).</p></Info></li>
        <li><b>A lead out of reach is no lead:</b> the side free first after a block gains only if something of his lands before the other is free, and the block pushes them apart.{' '}
          <Info title="Sentinel against Magneto">Played out with every approach each side has: after Sentinel's blocked s.HK Magneto
            is free 14 frames first but 415 units away, past his s.HP (328 units); his quickest way in, a dash into s.LP, meets
            Sentinel's guard on 49, 3 frames after Sentinel is free, and the air dash's j.HK on 57. After the blocked sweep (19
            frames, 503 units) the dash is blocked on 82, 2 frames late. Sentinel's own leads go the same way, and one is in time but
            still blocked: after Psylocke's blade he is free 22 frames first and his dash into cr.HK reaches Magneto on 24, but
            Magneto is still in the blade's block stun (to 31) and blocks it (measured).</Info></li>
        <li><b>How long the attacker has after his own knockdown:</b> after his sweep he is free from 20 frames before the defender's get-up starts (B.B. Hood) to 10 after (M. Bison); Magneto 7 after, too late for the cross-up tri-jump and the Psylocke calls, which need the air-combo slam.{' '}
          <Info title="Time after the attacker's own knockdown">
            <p>Counted from the defender's get-up start. Magneto is free 7 frames after it, frame -21 against Ryu. That's too late for
              the cross-up tri-jump (super jump on -24) and the Psylocke calls (-25): those need the air-combo slam, after which Magneto
              falls free in the air from 4–5 frames before the get-up (he can call an assist) and lands 4–7 frames after it. The slam's
              timing depends on the defender, and the combo drops on 20 of them (Strider, Servbot, Sentinel, Juggernaut and others).</p>
            <p>The sweep's doesn't: each sweep's lying time is its own, the same against Sentinel, Zangief, Roll, Juggernaut, Servbot
              and Ryu. Some sweeps give no lying down at all: after Iceman's, Mega Man's, Roll's and Sentinel's the defender rises
              straight from the hit, and Guile's cr.HK, active 38 frames, hits the lying defender again, so he rises from that second
              hit. A launcher with no air combo after it (and no tech) leaves the defender rising 12 frames after he lands, without
              lying down. Rising straight from a hit or a landing takes a frame longer than rising from lying down: 30 frames from the
              get-up's start to his first free frame instead of 29 (after Iceman's, Mega Man's, Roll's and Sentinel's sweeps, the
              untouched launchers, and Magneto's slam against all 36 defenders it knocks down), so the attacker has one frame more
              there (test_wakeup_probe.py, wakeup_free.json).</p>
            <p>Not every character has a normal that knocks down. Shuma-Gorath's sweep (cr.MK, chained from cr.LK) leaves the defender
              standing, but his cr.HP launches: untouched, the defender rises 30 frames after landing without lying down, and
              Shuma-Gorath is free 3 frames before that. Omega Red has no normal that does: his cr.HK misses or leaves the defender
              standing, and his cr.HP, s.HP and s.HK hit without knocking down. His throw doesn't either (the thrown fighter never
              passes through the get-up). His Omega Strike (↓↘→ + K) does: untouched, the defender rises 30 frames after landing
              without lying down, and Omega Red is free 5 frames before that (measured, test_wakeup_probe.py).</p></Info></li>
        <li><b>Psylocke as an assist on wake-up:</b> she stops about 128 units in front of her caller; after Magneto's slam her blade is active on frame 2 to 5, depending on the defender.{' '}
          <Info title="Psylocke on wake-up">Measured, all-pairs traces: she runs in from the screen edge and stops about 128 units in
            front of where her caller stood, or about 50 to 67 units in front of a defender lying in her way. Called from 250 units,
            her blade on frame 2 reached Ryu's crouching guard 124 units from her, missed it at 129, and missed BB Hood's, Sakura's
            and Sonson's crouch at 123. The setups put the defender 30 units nearer. Each caller walks back at his own walk_spd_tbl
            speed (Chun-Li 6.7 units a frame, Akuma 5, Blackheart and Hulk 2.5). After Magneto's air-combo slam the call is pressed
            in the air and she comes when he lands, which depends on the defender: the blade is active on frame 2 against nine
            defenders (Akuma, BB Hood, Captain Commando, Dan, Jill, Jin, Ken, Sakura, Sonson), on 3 against sixteen, on 4 against
            Doom, Thanos, Venom and Zangief, and on 5 against Anakaris, Cable, Marrow, Sabretooth, Shuma-Gorath and Silver Samurai
            (measured: the same frame in each defender's standing-guard, crouching-guard and mash cells, called at once or after a
            dash-in; the Psylocke-α call stays in assist_timer until he lands, from 1 frame after the press for Akuma to 4 for
            Anakaris). Where it is active on 3 or later, nothing is blocked by the push block's press on 3, so ↙+LP+HP is a cr.HP
            and the blade hits its start-up; a cr.LP out with the blade on 5 misses Psylocke, and →+HP, pressed on 5, is hit as it
            starts.</Info></li>
        <li><b>A point still in its move or knockdown can't be placed:</b> the setups place both points once they are free, and the defender again on frame 0.{' '}
          <Info title="Placing the points">It is back a frame later (Omega Red in his sweep, 41 units; a defender lying after
            Blackheart's, Hulk's, Shuma-Gorath's or Spiral's sweep, 60 to 105 units). Guile's cr.HK leaves the lying defender sliding
            10 units a frame until he reaches the corner, about 200 units from Guile on frame 0, and he can't be pushed while he lies,
            so no throw setup on frame 1 or 4 follows it.</Info></li>
        <li><b>Frame 1 without a guard or a reversal:</b> a crouch that isn't a guard starts in its first picture, which can stand taller than the crouch; a refused special ending on → walks forward.{' '}
          <Info title="Frame 1 without a guard">Measured: a crouch that isn't a guard starts on frame 1 in its first picture
            (animation 3/0). Amingo's and Dan's first picture stands taller than their crouch (hurt box tops 104 and 97, for 3 and 4
            frames), so Magneto's s.LP, which passes over the settled crouch, hits them on 1 in the mash and in a refused reversal. A
            refused special whose motion ends on → leaves → held: the fighter walks forward, standing, on frame 1 (Psylocke's and
            Omega Red's ↓↘→+K: hit on 1 by the s.LP, and Omega Red by the walk-in s.HP on 6). With True Reversals, a fighter with no
            invincible special but one on →↓↘ + P (B.B. Hood, Jill, M. Bison, Roll, Sentinel, Spiral, Strider and Tron) starts it on
            frame 1 from the test's →↓↘ + LP, so he neither crouches nor guards: Magneto's s.LP hits Jill, M. Bison and Spiral on 1,
            and the dash-in Psylocke's blade hits on its first active frame. A jab mashed against an attack counts from the first
            frame its own boxes reach: Morrigan's cr.LP reaches Magneto only with its second box, on 7, and his late cr.LK hits her
            on 6.</Info></li>
      </ul>

      <h3 id="wake-tr">True Reversals</h3>
      <Spec name="True Reversals" tags={['Marvelous Mayhem']}
        trigger="A special or hyper whose button was pressed in the last 10 frames of the get-up (or of a roll)."
        numbers={<ul><li>The get-up's rise and roll steps run inside a wrapper that keeps the attack buttons pressed (LP, HP, LK, HK) for 10 frames.</li>
          <li>On the get-up's last frame it makes those buttons read as newly pressed and runs the command check again, now that the fighter stands: the move starts on frame 1.</li>
          <li>Normals are not repeated; only the command reader sees it.</li>
          <li>An assist call still counting on the get-up's last frame (pressed from −13 on, or with the special's button) goes
            through in that same check, which tries the call before the specials and stops there; the wrapper then runs the
            check once more (the call set <code>delay_change_flag</code>), so the special and the partner both come on frame 1.
            Pressed on −14 the call's count runs out in that check and only the special comes (measured with Ryu and Captain
            Commando, <code>tests/autotest/test_tr_assist.py</code>).</li></ul>}
        code={<Tool f="tools/true_reversal.py" />}
        play={<>In the original game a reversal can only start on frame 2, which takes a press on one exact frame, so a meaty active on
          frame 1 beats every reversal. With True Reversals an invincible Shoryuken comes out on frame 1: it goes through any meaty strike and can't be
          thrown, but it still loses to a Magneto who waits and blocks, and to an assist still active after its invincible frames.
          Switch it on and off in the <a href="#explorer">explorer</a>.</>} />
    </>,
  },
  {
    id: 'unused', title: 'Unused engine code', body: <>
      <Spec name="Online match rules" tags={['network mode', 'never on']}
        trigger={<>A network game. When the home mode is HOME_NETWORK, <Code f="src/game.c" fn="game_root_init" /> calls <Code f="src/pl_sw.c" fn="net_rule_set" />, which copies the network game's sixteen rules (<code>net_w.rule</code>, the same on both consoles) into the system work.</>}
        numbers={<table className="grid"><thead><tr><th>Rule</th><th>System work</th><th>What it does</th></tr></thead><tbody>
          <tr><td>0 to 4</td><td>damage_level, time_speed, round_time_no, speed_fix, auto_gauge</td><td>The same settings the options and the home modes set.</td></tr>
          <tr><td>5</td><td>gauge_double (+0x52)</td><td>The hyper combo gauge fills twice as fast.</td></tr>
          <tr><td>6</td><td>red_vital_keep (+0x53)</td><td>Red health never comes back.</td></tr>
          <tr><td>7</td><td>vital_drain (+0x54)</td><td>Each point character loses 1 health and 1 red health every 100 frames, down to 1.</td></tr>
          <tr><td>8</td><td>red_vital_rule (+0x55)</td><td>0 the usual red health. 1 no red health. 2 all the damage turns red.</td></tr>
          <tr><td>9</td><td>guard_dm_rule (+0x56)</td><td>1 a blocked hit does no chip damage. 2 it does double.</td></tr>
          <tr><td>10</td><td>share_vital (+0x57)</td><td>A team shares one health bar. The partners copy the point character's health and fall with him.</td></tr>
          <tr><td>11, bit 1</td><td>one_char (+0x58)</td><td>One character a side. The point character alone counts for the win, and the results name him.</td></tr>
          <tr><td>11, bit 2</td><td>+0xB7</td><td>Nothing reads it.</td></tr>
          <tr><td>12</td><td>delay_hyper_free (+0xAC)</td><td>A character already in the chain of delayed hyper combos may join it again.</td></tr>
          <tr><td>13</td><td>armor_all (+0xB3)</td><td>Every fighter has Super Armor's timed armour.</td></tr>
          <tr><td>14</td><td>+0xB4, and the character select's same_flag</td><td>The same character on both sides. Nothing reads the system work's copy.</td></tr>
          <tr><td>15</td><td>partner_ng (+0xB5), partner_free (+0xB6)</td><td>1 no partner can be called in. 2 a partner can be called in at any time, even with two characters already out.</td></tr>
        </tbody></table>}
        more={<ul><li>Only the network game calls <code>net_rule_set</code>. The US home menu turns HOME_NETWORK into HOME_ARCADE as soon as it is picked (<Code f="src/dc/home_menu.c" fn="home_menu_decide" />), and the network menu's body is switched off (<Code f="src/dc/net_menu.c" />).</li>
          <li>The settings load (<Code f="src/dc/system.c" fn="sys_set_load" />) clears gauge_double through one_char, and nothing else sets them, armor_all, partner_ng or partner_free.</li>
          <li>delay_hyper_free is the one rule that still comes on: training's settings page has it as an item.</li>
          <li>The network defaults (<code>net_rule_init</code>: damage level 1, game speed 1, round time 2, speed fix 1, the rest 0) and the network pause (<code>net_pause_set</code>, <code>net_pause_move</code>) are never called.</li>
          <li>The Japanese Dreamcast release had online play, through Capcom's Matching Service. This code is what the US build kept of it. Which rules the Japanese network menu offered is not checked: no Japanese disc has been read.</li></ul>}
        code={<><Code f="src/pl_sw.c" fn="net_rule_set" />, <Code f="src/pl_dmg.c" fn="gauge_add" />, <Code f="src/pl_dmg.c" fn="guard_ef_set" />, <Code f="src/pl_dmg.c" fn="dm_red_set" />, <Code f="src/pl_dmg.c" fn="vital_red_recover" />, <Code f="src/pl_dmg.c" fn="team_ko_set" />, <Code f="src/vs_sys.c" fn="ko_ck" />, <Code f="src/pl_main.c" fn="pl_move_fight" />, <Code f="src/pl_com.c" fn="partner_ck" />, <Code f="src/pl_act.c" fn="act_st_set" /></>}
        play={<>None of these rules can come on in the US game. Marvelous Mayhem's Armor feature takes the armor_all path per character (<Tool f="tools/armor.py" />).</>}
        note="Read from the decompilation." />
      <Spec name="Short recovery roll" tags={['17/1', 'never plays']}
        trigger="A forward recovery roll: back, down-back or down + a button while ukemi_flag is set, after a throw or a hit reaction that sets it."
        numbers={<ul><li>The command reader's <code>com_sw_set</code> leaves the button's strength in atck_level (+0x1A3): 0 for a light button, 1 for a heavy one. The computer picks at random.</li>
          <li>The get-up's setup (action 17's entry in the action-init table 0x8C14EA7C, at 0x8C0538D2) writes atck_level + 1 into the animation index (+0x158): 17/1 the short roll, 17/2 the long one.</li>
          <li>The branch's delay slot at 0x8C053940 (<code>mov.b r3,@(r0,r14)</code>) then writes 2 over it, so every forward roll is 17/2, 42 frames. 17/1 runs 18 frames.</li></ul>}
        more={<ul><li>The four get-up animations: 17/0 the rise in place (jump_dir -1, after lying down), 17/1 the short forward roll, 17/2 the long forward roll (jump_dir 0, the recovery roll), 17/3 the back roll (jump_dir 1, after an OTG).</li>
          <li>17/1 is one of the get-up animations every character's set carries, so it is in most characters' files though none plays it. <Tool f="tools/anim_groups.py">anim_groups.py</Tool> lists it as never played. <code>tools/anim_audit.py</code> counts it as played, since the index is written before the overwrite.</li>
          <li>For 43 characters 17/1 shows the long roll's pictures. In Morrigan's, Spider-Man's, B.B. Hood's, Storm's, War Machine's, Silver Samurai's and Iron Man's files it has pictures of its own. Five show another animation's pictures: Sakura's thrown slam (13/27), Dan's forward dash (2/0), Magneto's and Thanos's rise in place (17/0) and Shuma-Gorath's throw break (13/33) (<code>docs/anim_groups.js</code>). Anakaris's set has no 17/1 at all, nor have Abyss's three forms.</li>
          <li>Marvelous Mayhem's Quick Rise (<Tool f="patches/quick_rise.patch">quick_rise</Tool>) replaces the store at 0x8C053940 with a nop. A light button rolls 17/1 and a heavy one 17/2 (measured). The computer picks one of the two at random. The training dummy's own recovery sets atck_level to 1, so it rolls 17/2.</li>
          <li>Measured with Quick Rise and the knockdown spar (<Tool f="tools/autotest/knockdown_spar.py">knockdown_spar.py</Tool>), Anakaris, Sakura and Morrigan thrown by Ryu, in screen frames at the training disc's speed: the short roll takes 14 with Sakura or Morrigan on point and 24 for Anakaris, who has no 17/1, as long as the rise in place (24). The long roll takes 35. Anakaris's short roll plays out with no freeze.</li></ul>}
        code={<><Code f="src/pl_act.c" fn="act_get_up" />, <Code f="src/pl_com.c" fn="sjump_ukemi_ck" /></>}
        play="The recovery roll has one length. A light button and a heavy one give the same 42-frame roll. Marvelous Mayhem's Quick Rise gives a light button the 18-frame roll."
        note="The overwrite is in the decompilation and on the disc." />
      <Spec name="guard_ng_timer" tags={['+0x1F0', 'never set']}
        trigger="Any frame on which guard_ng_timer is above 0."
        numbers="No guard can start: the four guard checks refuse, and so does the computer's guard script. The frame routine counts it down."
        code={<><Code f="src/pl_act.c" fn="pl_guard_req_ck" />, <Code f="src/em_script.c" fn="guard" />, <Code f="src/pl_main.c" fn="pl_move_fight" /></>}
        play="Nothing in the game sets it. Marvelous Mayhem's Heavy Armor sets it to 2 every frame (tools/armor.py)."
        note="Read from the decompilation." />
      <Spec name="walk_ng_flag" tags={['+0x29D', 'never set']}
        trigger="A free standing or walking fighter whose walk_ng_flag is set."
        numbers={<><code>pl_stand_ck</code> puts him back in the stand action (N_STAND), after the attack, guard, turn, jump and crouch checks and before the walk check, so he can do anything but walk.</>}
        code={<><Code f="src/pl_act.c" fn="pl_stand_ck" />, <Code f="src/pl_main.c" /></>}
        play="Nothing in the game sets it."
        note="Read from the decompilation." />
      <Spec name="Action 16: fall" tags={['N_FALL', 'never started']}
        trigger="pl_act_set with action 16."
        numbers={<ul><li>The setup puts the fighter in the air with no speed, gravity 0.375 dots a frame, and the jump's animation 9.</li>
          <li>Each frame he moves, may block in the air, and lands at the floor.</li></ul>}
        more="Both action tables have it (the setups at 0x8C14EA7C and the frame routines). On the disc none of pl_act_set's callers (0x8C0532A8, 91 through the literal pools and 98 direct) passes 16."
        code={<><Code f="src/pl_act.c" fn="act_fall" />, <Code f="src/pl_main.c" fn="act_fall" />, <Code f="include/pl_def.h" /></>}
        play="No move or reaction drops a fighter this way. A plain drop from no speed would be a fall with no hit reaction."
        note="The callers are checked on the disc." />
    </>,
  },
  {
    id: 'differ', title: 'Where the sources differ', body: <>
      <table className="grid"><thead><tr><th>Point</th><th>Outside source</th><th>The code</th></tr></thead><tbody>
        <tr><td>Push block length</td><td>23 frames <Cite id="scSystem" /></td><td>27 steps of <code>guard_back_tbl</code>; this page uses 27.</td></tr>
        <tr><td>Magneto's β assist</td><td>short (LK) Hyper Grav <Cite id="faq3p" />; HK <Cite id="scMag" /></td><td><code>atck_level = 0</code>: light. The FAQ is right.</td></tr>
        <tr><td>"Triangle jump"</td><td>Magneto's super jump + air dash <Cite id="faqMaz" />; a wall jump <Cite id="ludo" /></td><td>Not named. Tri-jump here means super jump, then a down-forward air dash.</td></tr>
        <tr><td>Magneto's instant overhead</td><td>5 frames <Cite id="magnetro" /></td><td>From a straight-up jump, none of his air normals reaches Ryu's crouching guard.{' '}
          <Info title="Magneto's instant overhead">His lowest, j.HK, is first active 7 frames in, its box 83 dots up against the
            guard's 68 (<code>jump_spd_tbl</code> and the disc data). It reaches Hulk, Tron, Juggernaut, Sentinel and Thanos. What the
            5 frames count isn't checked.</Info></td></tr>
        <tr><td>Magneto cr.LK start-up</td><td>1 frame <Cite id="magnetro" /></td><td>Attack box on its 2nd frame: the same, counted differently.</td></tr>
        <tr><td>Hyper freeze</td><td>"about 4 frames" <Cite id="scMag" /></td><td>46 frames of freeze (<code>hyper_ef</code>'s timer of 44; measured from <code>game_stop</code>: 29 to 74 under Magneto's Shockwave, 30 to 75 under his snapback), then 10 of hit stop for the opponents not being thrown, the assist included. The extract may mean something else.</td></tr>
        <tr><td>DHC damage</td><td>25% less <Cite id="ludo" /></td><td>The 2nd and 3rd hypers start at 24/32: agree.</td></tr>
        <tr><td>Throw start-up</td><td>frame 1 <Cite id="scSystem" /></td><td>The grab is on the input frame: agree.</td></tr>
        <tr><td>Reversals</td><td>"invincible at the start" <Cite id="scSystem" /></td><td>No reversal rule exists: the Shoryuken's first 13 frames have no hurt box, and on wake-up it can't start before frame 2 unless True Reversals is on.</td></tr>
        <tr><td>Magnetro's name</td><td>sometimes given as "Ali"</td><td>David Avila <Cite id="combovid" />.</td></tr>
      </tbody></table>
      <Warn>Uncertain here: throw-box and push-box sizes (in the data files, not read for this page), so the explorer places Magneto
        by assumption (just outside throw reach for his strikes); and the exact reach of a back dash against a throw. The explorer's notes mark these.</Warn>
      <p>For a wider look at what makes a move dominant, see <Cite id="coreA" />.</p>
    </>,
  },
];

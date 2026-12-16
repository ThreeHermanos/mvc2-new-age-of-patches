/* The design document's text: one entry per section, each mechanic as a Spec card (what starts
   it, its numbers, the code that does it, what it means in play). Code links point into the
   decompilation at a fixed commit; tool links into this repository. */
import type { ReactNode } from 'react';
import { CHAR_STATES, FRAME_LOOP, PLAYER_FRAME, WAKE_UP } from './charts';
import { fallbackMoves, type MoveKey } from './frames';
import { Agree, Cite, Code, Spec, Tool, Warn } from './parts';
import { StateChart } from './StateChart';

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
  ['Guard (the right height)', ['Blocks; the attacker keeps his turn', 'e'], ['Thrown: with nothing out he isn\'t guarding', 'l'], ['Nothing happens', 'e'], ['Nothing happens', 'e']],
  ['Invincible reversal (frame 1)', ['Goes through and hits', 'w'], ['Can\'t be thrown; hits', 'w'], ['Misses; punished', 'l'], ['Blocked; punished', 'l']],
  ['Jump ↑ or ↗', ['A low passes under; a high or mid hits', 'e'], ['A one-frame race', 'e'], ['Escapes', 'e'], ['Escapes', 'e']],
  ['Back dash', ['Hit: it has hurt boxes throughout', 'l'], ['Out of reach, if far enough', 'e'], ['Escapes', 'e'], ['Escapes', 'e']],
  ['Throw tech (→+HP)', ['Holding → isn\'t a guard: hit', 'l'], ['Teched: both reset', 'e'], ['Stepping punch misses; punished', 'l'], ['Stepping punch blocked; punished', 'l']],
  ['Mash a fast normal', ['The meaty is active first', 'l'], ['Throws are settled first', 'l'], ['Misses; punished', 'l'], ['Blocked or misses', 'e']],
];

export const SECTIONS: Section[] = [
  {
    id: 'intro', title: 'About this document', body: <>
      <p className="lead">Marvel vs. Capcom 2 (Dreamcast) as a set of rules: every mechanic named, what starts it, its numbers,
        the code that does it, and what it means in a match. The rules are read from the game's code, the NAOMI decompilation
        <Cite id="decomp" /> (its code is the Dreamcast build's), and from this project's own disassembly and patches. Outside
        sources are cited by number; where one disagrees with the code it says so, and the code wins.</p>
      <ul>
        <li><b>Frames.</b> A frame is one step of the game, 1/60 s at the base rate. The game adds an extra step every 6 (normal
          speed) or 4 (turbo) pictures (<Code f="src/s_play.c" l="302-340" fn="play_move" />), so it runs 7 steps every 6
          pictures, or 5 every 4 at turbo. Frame counts here are steps.</li>
        <li><b>Units.</b> Positions are in world units (u). Character data is in dots of Capcom's older 384×224 boards: a dot is
          5/3 u across and 15/7 u up (<Code f="include/player.h" l="53-54" />). The play area is 570 u wall to wall; a screen is 640 u.</li>
        <li><b>Names</b> are the code's: <code>act_st</code> is the action (stand, guard, jump…), <code>routine_1</code> whether
          the fighter is free, throwing, thrown or hit.</li>
        <li><b>Frame data</b> is read from the disc's animations: an attack's first active frame counts the move's first frame as
          1. SuperCombo writes the frames before it, plus one <Cite id="scGloss" />; the numbers agree once that is allowed for.</li>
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
          <li>Fighters being thrown move after everyone else, so a throw always carries its victim the same frame.</li></ul>}
        code={<><Code f="src/s_play.c" l="302-340" fn="play_move" />, <Code f="src/all_move.c" l="15-50" fn="all_work_move" />, <Code f="src/pl_team.c" l="54-101" fn="pl_work_move" />, <Code f="src/hit.c" l="34-42" fn="hit_ck0" /></>}
        play={<>Everything moves, then boxes are compared once, then damage is applied: two attacks that connect on the same
          frame both hit (a trade). A hit's reaction starts on the victim's next frame. <b>Throws are not part of the hit
          check</b>: they are settled inside the thrower's own move, so a throw on frame N beats an attack that would be active on frame N.</>} />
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
          <li>Throws: the thrower freezes 10 (<Code f="src/s_pl00.c" l="2121" fn="nml_k_set" />). A KO hit: 10 each, then half-speed slow motion.</li>
          <li>During hit stop the action is skipped, but the command check still runs and buttons are kept (<code>pl_stop_now</code>): the chain buffer.</li></ul>}
        code={<><Code f="src/pl_dmg.c" l="176-178" fn="pl_damage" />, <Code f="src/pl_main.c" l="253-261" /></>}
        play="A special can be completed during your own hit stop and comes out when it ends; chains are buffered through it." />

      <h3 id="loop-input">Input and commands</h3>
      <Spec name="Input words" trigger="pl_sw_set, once per frame for the point fighter."
        numbers={<ul><li>Held this frame, held last frame, and newly pressed, with left and right turned by the facing so "forward" is toward the opponent.</li>
          <li>Buttons: LP, HP, LK, HK, A1, A2. There are no medium buttons: a medium is a light pressed again in a chain.</li>
          <li>No input history: each command has its own small state machine.</li></ul>}
        code={<Code f="src/pl_sub.c" l="722-734" fn="pl_sw_set" />}
        play="Directions are judged relative to the facing at the moment they are read, which matters on cross-ups: a motion entered before Magneto crosses keeps its old meaning." />
      <Spec name="Motion commands" tags={['specials', 'hypers']}
        trigger="Each direction of the motion must be held exactly (down-back does not count as down), each within a timer; then the button."
        numbers={<ul><li>12 to 17 frames per step, drawn at random each step (usually 12 or 13). Directions that match nothing in between are ignored.</li>
          <li>After the last direction: about 11 frames for a heavy button, 13 for a light. The button may come on the same frame as the last direction.</li>
          <li><b>Negative edge:</b> the button test is "changed this frame", so a press or a release finishes every special and hyper.</li>
          <li>Two-button hypers allow 2 frames between the buttons; dash, tag and push block need both on the same frame.</li></ul>}
        code={<><Code f="src/pl_com.c" l="567-638" fn="com_nml_ck" />, <Code f="src/pl_com.c" l="974-983" fn="com_sw_ok" />, <Code f="src/pl_com.c" l="1115-1131" /></>}
        play="If the move is refused (the fighter is in blockstun, hit, getting up), the reader keeps waiting at the button step: another press or a release before its timer runs out still completes it. That is the only input buffer the original game has." />
      <Spec name="Command priority" trigger="The character's command check runs every frame, before its action, in a fixed order; the first success wins."
        numbers={<ul><li>Ryu: team hyper, assist, tag, crossover counter, Shin Shoryuken, Shinkuu Hadouken, Shinkuu Tatsumaki, Shoryuken, Hadouken, Tatsumaki, air moves, snapback, taunt, dash, super jump.</li>
          <li>Magneto: team hyper, assist, tag, crossover counter, Shockwave, Tempest, air Magnetic Blast, Forcefield, EM Disruptor, Hyper Grav, flight, snapback, taunt, air dash, dash, super jump.</li>
          <li>Standing actions, in order: super jump, dash, down-forward attack, normal (the throw first), guard, turn, jump, crouch, walk.</li>
          <li>Several buttons on one frame: HK beats HP beats LK beats LP.</li></ul>}
        code={<><Code f="src/s_pl00.c" l="105-123" fn="pl00_com_ck" />, <Code f="src/s_pl2c.c" l="117-134" fn="pl2c_com_ck" />, <Code f="src/pl_main.c" l="396-410" fn="act_stand_ck" /></>}
        play="→↓↘→ + P gives a Shoryuken (it is checked before the Hadouken and extra directions are ignored); a motion with both punches and no meter gives the heavy special." />
    </>,
  },
  {
    id: 'states', title: 'The fighter\'s states', body: <>
      <p>A fighter is in one of four routines (free, throwing, thrown, hit); a free fighter is in one action. The chart shows
        the actions and what moves between them; hover a state to see its edges.</p>
      <StateChart src={CHAR_STATES} title="Character state machine (routine_1 and act_st)" />
      <Spec name="Free again: pl_stand_ret" tags={['end of every move']}
        trigger="Any move, guard or get-up that ends calls pl_stand_ret, which reads the stick held at that moment."
        numbers="Order: flight, turn, guard (back held, an attack out), jump (up held), crouch (down held), walk, a fresh button for a normal."
        code={<Code f="src/pl_act.c" l="39-79" fn="pl_stand_ret" />}
        play="A held direction acts on the very frame a move ends: holding up-back as a get-up ends is a guard if an attack is out, else a jump. This is the engine's only buffer for directions." />
      <Spec name="May a special start: sp_ok_ck" trigger="Every special, hyper, assist call, tag and snapback asks it."
        numbers={<ul><li>Refused in blockstun, while hit or thrown or throwing, during a special or a change, and in the actions marked in <code>sp_ng_act_tbl</code>: air recovery, get-up, win, down, throw escape, hyper, throws and damage.</li>
          <li>Not refused during normals, dashes, jumps or landing: a special cancels any frame of a normal unless the frame is marked <code>CG_ATCK_NG</code>.</li></ul>}
        code={<Code f="src/pl_com.c" l="1022-1038" fn="sp_ok_ck" />}
        play="Every normal is special-cancellable on whiff too. And no special can start while getting up, which is where a reversal comes from." />
    </>,
  },
  {
    id: 'hits', title: 'Hits', subs: [['hits-guard', 'Guarding'], ['hits-damage', 'Damage'], ['hits-after', 'After the hit']], body: <>
      <Spec name="Boxes and contact" trigger="Each animation frame names a box set: an attack box, a second attack box (or, when negative, a throw-reach box), up to four hurt boxes, and the box a throw takes hold of."
        numbers={<ul><li>Boxes are a centre and half-sizes in dots, turned with the facing.</li><li>One contact per attack until the move re-arms it.</li><li>A player's attacks pass through shots; shots hit shots.</li></ul>}
        code={<><Code f="src/hit.c" l="51-67" fn="hit_ck_side" />, <Code f="src/hit.c" l="135-168" fn="hit_set" />, <Code f="src/hit.c" l="363-385" fn="box_ck" /></>}
        play={<>Invincibility on a move is simply frames with no hurt box: Ryu's Shoryuken has none on its first 13 frames. The move
          viewer draws them.</>} />
      <h3 id="hits-guard">Guarding</h3>
      <Spec name="Proximity guard" tags={['the only block']}
        trigger="Stick held away from the opposing point fighter, and any attack of the other side out: some work's frame in last frame's hit list flagged as an attack."
        numbers={<ul><li>No distance check: an attack anywhere on screen, a fireball in flight, an assist's attack, all count.</li>
          <li>The attack flag (byte 10 of the frame, <code>cg_atck_flag</code> 0x80) is set from the attack's first start-up frame, so the guard is up before it is active.</li>
          <li>"Away" has a 14-dot dead zone on the facing side: the opponent must be more than 14 dots past for back to flip.</li>
          <li>With nothing out, back is a walk back and down-back a crouch.</li></ul>}
        code={<><Code f="src/pl_act.c" l="723-741" fn="pl_guard_req_ck" />, <Code f="src/pl_act.c" l="823-835" fn="em_atck_out_ck" /></>}
        play={<>There is no blocking without a threat, which is why a throw beats a player who is only holding back: he is walking,
          not guarding. Anotak's data lists a per-animation ProximityBlock field <Cite id="anotak" />: this flag.</>}
        note={<>This project's <Tool f="patches/proximity_guard_backdash.patch">proximity_guard_backdash</Tool> lets a fighter in
          proximity guard dash or back-dash out of it; LP+HP during real blockstun still push-blocks.</>} />
      <Spec name="Guard check" trigger="When a hit connects: the defender must be in the guard action and free, and the attack's guard type must suit his stance."
        numbers={<ul><li>Guard type is byte 2 of the hit record: 0 mid (any guard), 2 overhead (fails crouching with down held), 4 low (fails standing without down), 8 unblockable.</li>
          <li>Ryu's crouching kicks are lows; his jumping normals and →+HP are overheads; the rest mids.</li>
          <li><b>The direction the attack comes from is never checked.</b></li></ul>}
        code={<><Code f="src/pl_dmg.c" l="428-453" fn="guard_ck" />, <Code f="src/pl_dmg.c" l="160-219" fn="pl_damage" /></>}
        play="There are no left/right unblockables from an assist: a true unblockable needs a high and a low at once. A cross-up works only by turning the defender's back around (the 14-dot rule above)." />
      <Spec name="Blockstun and hitstun" trigger="A blocked hit sets guard_timer; a hit plays the reaction animation for its strength."
        numbers={<ul><li>Blockstun: the record's byte 0x14 if set; otherwise light normals 11, mediums 14, heavies and every special or hyper 18.</li>
          <li>Hitstun on the ground (reaction 0: the low 5 bits of the record's byte 1) is the victim's own reaction animation in
            group 13, 11, 18 or 24 frames (light, medium, heavy), the same for every character. Byte 3's strength (0x70) picks it:
            dm_char_set adds 1 for 0x20 and 2 for 0x30, and nothing for any other value, so a strength of 0x40 plays the light
            reaction while the blockstun stays 18 and the slide takes the longest table (Pushback below). Chun-Li's s.HP and c.HP and
            Wolverine's and Bone Wolverine's c.HP carry 0x40: Ryu can't act for 11 frames after their hit stop, against 24 after every
            other single-hit s.HP and c.HP that keeps him on the ground (measured, every character on Ryu; <Tool f="tools/hit_data.py">hit_data.py</Tool> reads them).</li>
          <li>Other heavy buttons with a lighter strength, single hits that keep the victim on the ground: Thanos's s.HK is
            medium (18 frames, −18 on hit); Ryu's j.HK with up held is light (11), where Ken's is heavy (24) and Akuma's medium;
            Iceman's j.HK and ↓+j.HK and Marrow's j.HK are light; Ryu's →+s.HK is light where Akuma's, the same animation, is
            medium. Most j.HP and j.HK are medium (18). Measured on Ryu for Thanos, the jump kicks of Ryu, Ken, Akuma and
            Iceman.</li>
          <li>Ryu's, Ken's and Akuma's j.HK is two moves (jump_kick in s_pl00.c, s_pl27.c, s_pl1e.c): with up held at the press,
            in any jump (up-forward too), the common record 17; otherwise their own record, medium for all three. Ryu's record
            17 is light (0x10, a value the reaction code knows), byte for byte the record Iceman, Anakaris, SonSon and Amingo use
            (Amingo's and SonSon's damage aside); Jill, Ruby Heart, Cable, Sabretooth and Spiral have it with 0x30. On Ryu,
            from an up-forward jump-in: 11 frames of hitstun (12 crouching), −1 hit low and +3 hit high, so a c.LK combos only
            after a high hit and an s.HP or Hadouken never; the same jump-in without up is medium (18, +5 and +10), and c.LK and
            s.HP combo after it, a Hadouken after a high hit. Iceman's light kicks leave him +3 (+4 on a crouching Ryu): c.LK
            and s.HP still combo, Ice Beam doesn't (it doesn't after a medium jump-in either) (measured).</li>
          <li>Reaction 1 knocks the victim into the air instead (Wolverine's s.HP and many others): he can act once byte 6's frames
            (24 for most) have run and he is falling, by recovering in the air.</li>
          <li>Both start after the hit stop. Landing in air blockstun gives 8 frames of automatic guard.</li></ul>}
        code={<><Code f="src/pl_dmg.c" l="527-555" fn="guard_char_set" />, <Code f="src/pl_dmg.c" l="1568-1592" fn="dm_char_set" />, <Code f="src/pl_dm.c" l="298-345" fn="dm_buttobi_fly" />, <Code f="src/pl_main.c" l="924-966" fn="act_guard_hold" /></>}
        play={<>Advantage on block = blockstun − the frames the attacker has left after contact. Magneto's cr.LK blocked on its first
          active frame: 11 − 12 = −1; on its last, +2.
          The light reaction on a heavy costs a combo. Ryu's s.HP is +6 on hit and combos into his Hadouken, Tatsumaki, Shoryuken and
          Shinkuu Hadouken. Chun-Li's s.HP is −9 on hit (−2 blocked) and slides Ryu 90 dots in its 11 frames: cancelled into Kikou
          Ken or Sen'en Shuu it doesn't combo, and Tenshoukyaku and Hazan Tenshoukyaku miss; Hyakuretsukyaku, Kikoushou,
          Senretsukyaku and the chain into her ↘+HK launcher still combo. Wolverine's c.HP is −4 on hit and +3 blocked; Tornado
          Claw, Berserker Barrage and his hypers still combo after it, Berserker Slash doesn't (measured, each cancelled in the hit stop).</>}
        note={<>This project's medium_stun (<Tool f="patches/strider_bison_smk.patch">strider_bison_smk</Tool> and two more patches) makes four normals the data marks light into mediums.
          Its heavy_stun (<Tool f="patches/chun_li_hp_stun.patch">chun_li_hp_stun</Tool>, <Tool f="patches/bone_wolverine_chp_stun.patch">bone_wolverine_chp_stun</Tool>)
          gives Chun-Li's s.HP and c.HP and Bone Wolverine's c.HP 0x30: 24 frames of hitstun, Chun-Li's +4 on hit and Bone
          Wolverine's +9, with the blockstun still 18 and a heavy's slide (78 dots). Her s.HP then combos into Kikou Ken and
          Tenshoukyaku, and his c.HP links into his s.LK and s.HP (measured); Sen'en Shuu still doesn't combo. Wolverine's c.HP keeps 0x40: sped up (his Berserker Charge, or
          Speed-Up for anyone), a normal's routine runs twice a frame (<Code f="src/pl_main.c" l="1121-1131" fn="act_nml_atck" />),
          so a heavy c.HP links into itself, its step forward matching the push back, until the speed-up ends: 19 or 20 hits
          on Zangief and Roll, midscreen and in the corner (measured; <code>tests/autotest/test_heavy_stun_loops.py</code>).
          Bone Wolverine has no speed-up in the game; with Marvelous Mayhem's Speed-Up his heavy c.HP loops the same way. A
          sped-up Chun-Li's s.HP and c.HP land twice at most. It also gives Ryu's up-held j.HK and
          Iceman's j.HK and ↓+j.HK 0x20 (<Tool f="patches/ryu_jhk_stun.patch">ryu_jhk_stun</Tool>, <Tool f="patches/iceman_jhk_stun.patch">iceman_jhk_stun</Tool>):
          18 frames of hitstun, Ryu's up-forward jump-in +6 hit low and +10 high, Iceman's +10, and Ryu's s.HP and Hadouken
          combo after it (measured).</>} />
      <Spec name="Pushback" trigger="A ground hit or block slides the defender back by a step table."
        numbers={<table className="grid"><thead><tr><th>Strength</th><th>Distance</th><th>Frames</th></tr></thead><tbody>
          <tr><td>Light</td><td className="num">30 dots</td><td className="num">11</td></tr><tr><td>Medium</td><td className="num">54 dots</td><td className="num">16</td></tr>
          <tr><td>Heavy</td><td className="num">78 dots</td><td className="num">20</td></tr>
          <tr><td>0x40 (Chun-Li's s.HP and c.HP, Wolverine's c.HP, Hulk)</td><td className="num">110 dots (90 on a hit: the slide stops with the 11-frame reaction)</td><td className="num">20</td></tr>
          <tr><td>0x08 set, any strength</td><td className="num">68 dots</td><td className="num">12</td></tr></tbody></table>}
        code={<><Code f="src/pl_dmg.c" l="699-720" fn="guard_back_set" />, <Code f="src/pl_dmg.c" l="872-912" fn="dm_back_move" /></>}
        play="In the corner the attacker is pushed back instead (unless the record has NO_ZU), on hit and on block." />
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
          <tr><th>8, 9</th><td>knock-back angle and strength</td><th>0x0E</th><td>meter (0x40: none for the attacker)</td></tr>
          <tr><th>0x12</th><td>flags: no chip, no scaling, not a combo hit, no KO, launcher, air-combo ender</td><th>0x14</th><td>blockstun (0 = by strength)</td></tr>
          <tr><th>0x16</th><td>frames both fighters can't be hit or thrown after it</td><th>0x18</th><td>hits shown on the combo counter</td></tr></tbody></table>}
        code={<><Code f="include/pl_data.h" l="15-43" />, <Code f="data/hit_dt00.c" l="41-137" /></>}
        play={<>The <a href="moves.html">move viewer</a> shows every record of every character.</>} />
      <h3 id="hits-after">After the hit</h3>
      <Spec name="Stun and the stun pop" trigger="Each hit takes its stun points (byte 4, plus 0 to 2 at random) off a meter of 80."
        numbers={<ul><li>The meter refills to 80 after 60 free frames without a hit.</li>
          <li>A hit of under 20 stun can't take the last point: it leaves 1.</li>
          <li>At 0 the victim pops up <b>invincible</b> and goes straight to an air recovery: the game's anti-infinite. Only once per combo.</li>
          <li>True dizzy is a separate reaction (16) a few moves have: 150 frames, shortened by mashing.</li></ul>}
        code={<><Code f="src/pl_dmg.c" l="357-368" fn="dm_data_set" />, <Code f="src/pl_dmg.c" l="1331-1350" fn="dm_piyo" /></>}
        play="Infinite combos end themselves once enough stun has been dealt; light normals carry the most stun (4) and heavies the least (1)."
        note={<>This project's <Tool f="patches/infinite_rework.patch">infinite_rework</Tool> resets the meter to 40, so it empties in about half the hits.</>} />
      <Spec name="Air recovery" tags={['automatic']}
        trigger="A launched fighter recovers on its own once its byte-6 timer (16 by default) has run out and it is falling fast enough."
        numbers="No input is read. The recovered fighter is in a super-jump state: unlimited air normals, guard allowed, specials not."
        code={<><Code f="src/pl_dm.c" l="298-344" fn="dm_buttobi_fly" /></>}
        play="Air combos end in an air-combo ender (an AERIAL_FINISH hit from a super jump), which sends the victim down unrecoverable." />
      <Spec name="OTG" trigger="A lying fighter can be hit in its 12-frame knockdown landing and after the 2 invincible frames of lying down."
        numbers="One OTG per knockdown: after it the fighter is invincible for the rest of that knockdown and gets up with a back roll."
        code={<><Code f="src/pl_dmg.c" l="142-151" />, <Code f="src/pl_dm.c" l="348" /></>}
        play="Any attack that reaches the lying hurt boxes can OTG; the classic is a low into a launcher. Throws can't take a lying fighter." />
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
        numbers={<ul><li>Freeze: about 45 frames (<code>hyper_ef</code> 44) in which nothing else moves and no hits are checked; the opponents then get 10 frames of hit stop.</li>
          <li>After the freeze the user can't be hit or thrown for 12 frames.</li>
          <li>No invincibility before the freeze from code; any would be its frames' boxes.</li>
          <li>From a special: during its active frames, or a move's own cancel window.</li></ul>}
        code={<><Code f="src/pl_sub.c" l="1200-1228" fn="pl_hyper_start" />, <Code f="src/hyper_ef.c" l="86-101" /></>}
        play="A hyper on reaction to anything thrown during the freeze. Shinkuu Hadouken has hurt boxes from its start; its safety is the 12 frames after the freeze." />
      <Spec name="DHC" trigger="During a hyper's active frames, the next partner's hyper motion."
        numbers="Up to 3 hypers. The partner flies in invincible and its hyper starts on landing; the second and third hypers do 75% (24/32) damage."
        code={<><Code f="src/pl_act.c" l="1690-1713" fn="pl_delay_hyper_ck" />, <Code f="src/pl_team.c" l="428-478" fn="change_hyper" /></>}
        play={<>The ludo.guide FAQ's "25% less damage" for a DHC'd hyper <Cite id="ludo" /> is this table.</>} />
      <Spec name="Crossover counter" trigger="← ↙ ↓ + A1 or A2 while guarding on the ground in blockstun, 1 level."
        numbers="The partner comes in as the new point: 44-frame freeze, invincible coming in and for 30 frames after. No meter gained during it."
        code={<><Code f="src/pl_com.c" l="486-513" fn="vcounter_ck" />, <Code f="src/pl_team.c" l="341-367" fn="change_vcounter" /></>}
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
        numbers={<ul><li>The partner flies in from 640 u off screen and lands about 20 frames later, invincible on the way in, at its type's offset in front of the point (Ryu −48, 80, 16 dots).</li>
          <li>On landing it does its type's move; if the point is being hit or thrown then, it just stands.</li>
          <li>While attacking and in its 41-frame exit pose it can be hit, takes +2/32 damage, all red, and can't block or be thrown.</li>
          <li>No cooldown timer: the limits are that it must have left the screen, and that it can't be called while its earlier hits are still part of the opponent's combo.</li>
          <li>Magneto: α EM Disruptor (heavy), β Hyper Grav (<b>light</b>), γ launcher. Psylocke α: the heavy Psy-Blade.</li></ul>}
        code={<><Code f="src/pl_com.c" l="325-421" fn="partner_ck" />, <Code f="src/pl_act.c" l="1080-1097" fn="pl_assist_in_set" />, <Code f="src/s_pl2c.c" l="1456-1474" fn="pl2c_sp_assist" /></>}
        play={<>An assist's attack counts for proximity guard and keeps attacking while the point does something else: it covers
          a reversal, extends pressure, and makes high/low mix-ups (<a href="#explorer">explorer</a>).</>}
        note={<>3pwood's FAQ gives Magneto's β as the short (LK) Hyper Grav <Cite id="faq3p" />; a SuperCombo extract says HK <Cite id="scMag" />.
          The code sets <code>atck_level = 0</code>, the light version: the FAQ is right.</>} />
      <Spec name="Tag" trigger="LP+LK (partner 1) or HP+HK (partner 2) on the same frame, on the ground and free."
        numbers="The outgoing fighter is invincible; the change happens 17 frames after the input; the incoming one does its tag-in attack and can be hit doing it."
        code={<><Code f="src/pl_com.c" l="424-464" fn="pl_change_ck" />, <Code f="src/pl_team.c" l="238-265" fn="change_tag" /></>}
        play="It is checked before the normals, so LP+LK never gives a kick on the ground." />
      <Spec name="Snapback" trigger="↓ ↘ → + A1 or A2, 1 level (paid hit or miss)."
        numbers="On hit the point is sent out and the chosen partner (A1 slot 1, A2 slot 2) comes in; the one snapped out can't come back or recover red life for 300 frames."
        code={<><Code f="src/pl_com.c" l="523-537" />, <Code f="src/pl_team.c" l="511-528" fn="change_snap" /></>}
        play="With no meter the same input is an assist call (on the release)." />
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
        code={<><Code f="src/pl_com.c" l="55-113" fn="pl_dash_ck" />, <Code f="src/pl_main.c" l="671-694" fn="act_dash" /></>}
        play="Magneto's dash crosses most of the screen and can stop into anything: the start of his high/low game." />
      <Spec name="Jump" trigger="Up held (not pressed): a jump starts on any frame up is held."
        numbers={<ul><li>4 pre-jump frames on the ground first (Zangief 5): the fighter can be thrown there, and the guard check still runs (with back held).</li>
          <li>From the first pre-jump frame the hurt boxes are the jump's, not the standing ones: Ryu's is one box 30 to 90 dots up (box set 6), where standing his lowest box reaches the floor. A low passes under every frame of a jump, its pre-jump frames included.</li>
          <li>Ryu: up 9.5 dots a frame, gravity 0.42, about 46 frames; Magneto 9.19, 0.47, about 40.</li>
          <li>One air normal per normal jump (a chain refunds it); after an air normal or air special the jump can't air-guard, and after an air guard it can't attack.</li>
          <li>A missed air normal falls about 20 dots further before landing.</li></ul>}
        code={<><Code f="src/pl_main.c" l="520-540" fn="act_jump" />, <Code f="src/pl_act.c" l="780-797" fn="pl_guard_ok, jump_atck_ck" /></>}
        play={<>Jumping up or up-forward on wake-up beats a meaty low: started on frame 1, the jump already has its legless box
          on frame 1. It still loses to a meaty high or mid, which reaches the box, and to a throw on frame 4, the last pre-jump
          frame. Up-back doesn't get it when an attack is out: the guard check comes first, so it is a standing guard, which a low
          beats (see <a href="#wake-jump">the jump start</a>).</>}
        note={<>Mazroth's 2001 FAQ calls the air-guard limit the normal-jump guard break <Cite id="faqMaz" />. This project's <Tool f="patches/throw_tech_super_jump.patch">throw_tech_super_jump</Tool> and incoming_super_jump put those falls in a super jump.</>} />
      <Spec name="Super jump" trigger="Down, then up within 15 frames; or up held as a launcher hits."
        numbers="Up 16 dots a frame; no steering for 7 frames; unlimited air normals and air guards; the first hit taken slows the rise. Some air normals clear the super jump: Dhalsim's ↓ + HP and ↓ + K drills, Morrigan's, Wolverine's and Bone Wolverine's ↓ + HK, Doom's j.HK, Jin's j.HK and the dives of Zangief, Anakaris, Rogue, Hayato, Shuma-Gorath, War Machine, Iron Man and Thanos. Most end on the ground. One that leaves the fighter in the air (a bounce off a hit or block, a drill whose time runs out, Jin's j.HK every time) leaves a normal jump's fall with the air normals and air guard it had left, usually none (Dhalsim's ↓ + HP from a super jump: none, measured). Chun-Li's stomp gives a fresh normal jump on contact."
        code={<><Code f="src/pl_com.c" l="203-286" fn="pl_sjump_ck, pl_sjump_set" /></>}
        play="Air combos happen in super jumps; a super jump is also the safe way to block in the air." />
      <Spec name="Close and far normals" tags={['Dhalsim']}
        trigger="The same button gives a close or a far normal by the sideways distance to the opponent as it is pressed."
        numbers="Dhalsim: close within 186.67 units (112 dots) sideways, for every standing, crouching and jumping normal; his jump LP and HP also need the opponent within 171.43 and 205.71 below. Only the distance across counts for the rest."
        code={<><Code f="src/pl_sub.c" l="1558-1565" fn="pl_far_ck" />, <Code f="src/s_pl25.c" l="393-399" fn="near_range" /></>}
        play="His far normals are the stretching limbs; up close the same buttons give short punches and kicks." />
      <Spec name="Air dash and the tri-jump" tags={['Magneto']}
        trigger="LP+HP in the air with any of 8 directions (Magneto, Storm, Doom, Dhalsim, War Machine, Iron Man); forward only for others."
        numbers={<ul><li>One per jump. Magneto needs to be 56 dots up; 25 frames, about 421 u forward; a normal can start on the dash's 2nd frame and keeps its speed.</li>
          <li>A downward dash skims at 16 dots instead of landing; the normal hands over to jump physics and lands.</li></ul>}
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
        code={<><Code f="src/s_pl2c.c" l="993-1012" fn="fly_init" />, <Code f="src/pl_fly.c" l="53-98" fn="pl_fly" />, <Code f="src/s_pl10.c" l="416-429" fn="jump_atck_ck" />, <Code f="src/s_pl0d.c" l="720-725" /></>}
        play={<>Unfly drops him into a fall; after an air recovery the fall keeps unlimited air normals, the basis of flight combos <Cite id="unfly" />.</>}
        note={<>This project's <Tool f="patches/unfly_refill.patch">unfly_refill</Tool> gives the same allowance on any flight start, and on Dhalsim's dive kicks from a super jump.</>} />
      <h3 id="move-def">Defence</h3>
      <Spec name="Push block" trigger="LP+HP on the same frame while guarding, after a blocked hit, still in blockstun (it can be entered during the hit stop)."
        numbers={<ul><li>Moves the <b>attacker</b> (the fighter whose hit was blocked) back about 212 dots (353 u) over 27 frames; nobody at a wall is moved.</li>
          <li>The defender's remaining blockstun becomes a fixed 27 frames, guarding anything that comes; then he is free.</li>
          <li>Out of guard, the same LP+HP is a dash, or a back dash with back held.</li></ul>}
        code={<><Code f="src/pl_com.c" l="188-200" fn="dash_cancel_ck" />, <Code f="src/pl_main.c" l="990-1012" fn="act_guard_back" /></>}
        play="It ends block pressure by distance. Against an assist it pushes the assist."
        note={<>SuperCombo gives push block 23 frames <Cite id="scSystem" />; the code's push table has 27 steps. This page goes with 27.</>} />
      <Spec name="Throws" trigger="Forward or back + HP or HK: tried before the normal each time the button is pressed."
        numbers={<ul><li>No start-up: the grab is on the input frame, if the thrower's frame has a throw-reach box over the target's throw box.</li>
          <li>Can't throw a target that is guarding, hit, thrown, throwing, invincible, a partner, lying down, in the air (ground throws), or in its first frames after waking (<code>nml_catch_ng_timer</code>).</li>
          <li>A failed throw is the button's normal: Ryu's →+HP stepping punch, Magneto's s.HP.</li></ul>}
        code={<><Code f="src/pl_act.c" l="195-200" fn="pl_nml_atck_ck" />, <Code f="src/hit.c" l="287-343" fn="pl_catch_ck, catch_ck" /></>}
        play={<>Throws beat a defender who blocks, because a guarding fighter only guards while something is out <Cite id="sirlin" />. "Throws on frame 1" <Cite id="scSystem" /> agrees with the code.</>} />
      <Spec name="Throw tech" trigger="Forward or back held + HP or HK pressed while being thrown."
        numbers={<ul><li>Only after the thrower's 10-frame freeze, for 4 frames. Not for throws marked unbreakable.</li>
          <li>Both are knocked apart; the escaper can't be hit for 4 frames. Throws that fling the victim have a second 4-frame window on landing.</li></ul>}
        code={<Code f="src/pl_act.c" l="347-473" fn="pl_catch_escape" />}
        play="The tech is the throw input, so mashing a throw both throws and techs. The 10-frame wait means a press right as the grab lands is too early." />
      <Spec name="Invincibility" trigger="One timer, catch_ng_timer: while it runs the fighter can't be hit or thrown."
        numbers={<table className="grid"><tbody>
          <tr><td>Get-up, rise or roll</td><td>every frame</td></tr><tr><td>Lying down</td><td>2 frames, then hittable</td></tr>
          <tr><td>After an OTG</td><td>the rest of that knockdown</td></tr><tr><td>Stun pop</td><td>all of it</td></tr>
          <tr><td>After a hyper's freeze</td><td>12</td></tr><tr><td>Crossover counter partner</td><td>coming in + 30</td></tr>
          <tr><td>Tag, assist, DHC entries; all exits</td><td>every frame</td></tr><tr><td>Throw tech</td><td>4</td></tr>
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
      <p>The moves the explorer uses, read from the disc's animations (attack boxes and hurt boxes per frame) and hit records:</p>
      <FrameTable keys={[
        ['ryuSrkL', 'Ryu: Shoryuken (LP)', 'no hurt box or throw box on its first 13 frames'], ['ryuSrkH', 'Ryu: Shoryuken (HP)', ''],
        ['ryuCrLP', 'Ryu: cr.LP', ''], ['ryuSHP', 'Ryu: s.HP', ''], ['ryuStepHP', 'Ryu: →+HP stepping punch', 'an overhead'],
        ['ryuGetUp', 'Ryu: get-up', 'invincible by code, not boxes'], ['ryuRollF', 'Ryu: forward roll', ''], ['ryuJump', 'Ryu: jump', '4 frames on the ground first'],
        ['magCrLK', 'Magneto: cr.LK', 'Magnetro: "1-frame start-up"'], ['magSLK', 'Magneto: s.LK', ''], ['magCrMK', 'Magneto: cr.MK', ''],
        ['magSHP', 'Magneto: s.HP', 'what a failed throw becomes'], ['magLaunch', 'Magneto: launcher', ''], ['magJLK', 'Magneto: j.LK', ''],
        ['magThrow', 'Magneto: throw', ''], ['magDash', 'Magneto: dash', ''], ['psyBlade', 'Psylocke: Psy-Blade (assist α)', ''],
      ]} />
      <Agree>Magnetro gives Magneto's cr.LK a 1-frame start-up <Cite id="magnetro" />: one frame before the attack box, which is on its
        second frame. The same move, counted two ways. Magnetro is David Avila <Cite id={['combovid', 'palmod']} />, co-author of PalMod.</Agree>
    </>,
  },
  {
    id: 'wake', title: 'Wake-up', subs: [['wake-rules', 'The rules'], ['wake-jump', 'The jump start'], ['wake-chart', 'Interaction chart'], ['wake-os', 'Option selects'], ['wake-tr', 'True Reversals']], body: <>
      <h3 id="wake-rules">The rules</h3>
      <StateChart src={WAKE_UP} title="From knockdown to the first free frames" />
      <Spec name="Getting up" trigger="A knockdown: the 12-frame landing, lying down, then the get-up."
        numbers={<ul><li>Lying ends when its timer (the record's byte 7, usually 0) runs out, or mashing empties a count of 10.</li>
          <li>Rise 30 frames; forward roll 42 (entered as back, down-back, down + a button any time during the knockdown); back roll 30, only after an OTG.</li>
          <li>Every get-up frame: can't be hit or thrown.</li></ul>}
        code={<><Code f="src/pl_main.c" l="835-893" fn="act_get_up" />, <Code f="src/pl_com.c" l="236-251" fn="sjump_ukemi_ck" /></>}
        play="The fastest wake-up from a knockdown is about 43 frames from touching the floor (12 + 1 + 30): a fixed, known time to set up on." />
      <Spec name="The first free frames" tags={['frame 1 = the get-up\'s last frame']}
        trigger="The get-up's last frame runs pl_stand_ret, and Ryu's second pass that frame makes him an ordinary standing fighter."
        numbers={<ul><li><b>Frame 1:</b> guard (back held and an attack out), jump, crouch, walk, or a normal on a fresh press. He can be hit.</li>
          <li><b>Jump:</b> up held starts the jump on frame 1, and its hurt box (no legs) is in place for frame 1's hit check.</li>
          <li><b>Specials:</b> not on frame 1 in the original game: the command check ran while he was still getting up, and the second pass sees no new press. The earliest is frame 2.</li>
          <li><b>Throws:</b> <code>nml_catch_ng_timer</code> was 4, and counts 3, 2, 1: the first frame a normal throw can take him is frame 4 (frame 5 when the thrower moves first that frame).</li></ul>}
        code={<><Code f="src/pl_main.c" l="866-893" fn="act_get_up_rise" />, <Code f="src/pl_act.c" l="39-79" fn="pl_stand_ret" />, <Code f="src/pl_com.c" l="1010-1013" fn="sp_ng_act_tbl" /></>}
        play="A meaty is an attack already active on frame 1; it must be blocked (at the right height) or beaten by something invincible from frame 1. In the original game no special is: the earliest Shoryuken starts on frame 2. Against a low, a jump is: see below." />
      <Spec name="The jump start" tags={['the original game\'s answer to a meaty low']} id="wake-jump"
        trigger="Up or up-forward held as the get-up ends (not up-back while an attack is out)."
        numbers={<ul><li>pl_stand_ret checks guard before jump, and guard needs back held: ↑ and ↗ always jump; ↖ jumps only when nothing is out.</li>
          <li>The jump starts on frame 1 (the second pass that frame), and its first animation frame swaps the standing box set (Ryu's 1, 2, 3, down to the floor) for the jump's single box 6, 30 to 90 dots up.</li>
          <li>Magneto's cr.LK hit box covers 0 to 16 dots up, his cr.MK 0 to 23: both pass under. His j.LK, s.HP and Psylocke's rising Psy-Blade reach the box.</li>
          <li>The pre-jump is still on the ground for throws: a throw on frame 4 meets the last pre-jump frame.</li></ul>}
        code={<><Code f="src/pl_act.c" l="51-55" fn="pl_stand_ret" />, <Code f="src/pl_main.c" l="520-534" fn="act_jump" />, the box sets of the jump animations (frame bytes 18–19; the move viewer shows them)</>}
        play={<>A meaty low has an answer with no special at all: jump straight up or forward. It is also why a special whose
          input ends in up is the nearest thing the original game has to a reversal against lows: Guile's Flash Kick (charge ↓, then
          ↑ + K) starts with that low-proof jump on frame 1, and the jump turns into the Flash Kick on frame 2, the first frame a
          special is allowed (a jump's start doesn't refuse specials, and the pre-jump is still a standing fighter for the
          ground version). Up-back gives none of it against a meaty, because it guards instead.</>}
        note={<>The same idea is documented for other Capcom games: hurt boxes turning into air boxes on the first pre-jump frame in
          JoJo's Bizarre Adventure HFTF <Cite id="jojoSys" />, and jumps that lows can't hit during start-up in Marvel vs. Capcom:
          Infinite <Cite id="toolAssisted" />. For MvC2 the disc data and the code above settle it; Guile's case follows from the
          same code but isn't frame-tested on this page.</>} />

      <h3 id="wake-chart">Interaction chart</h3>
      <p>The wake-up is a guessing game <Cite id="sirlin" />: each defence beats some of the attacker's options and loses to others.
        From the defender's side (green wins, red loses, amber neither):</p>
      <div className="chart-scroll"><table className="grid rps"><thead><tr><th>Defender ↓ / attacker →</th><th>Meaty strike</th><th>Throw on frame 4</th><th>Shimmy (step back)</th><th>Wait and block</th></tr></thead>
        <tbody>{RPS.map(([name, ...cells]) => <tr key={name}><th>{name}</th>{cells.map(([t, k], j) => <td key={j} className={k}>{t}</td>)}</tr>)}</tbody></table></div>
      <p>Guarding at the wrong height loses to the meaty too, which is what tri-jumps, cross-ups and assists play on. The
        <a href="#explorer"> explorer</a> works out every pair for Ryu against Magneto, with the frames.</p>

      <h3 id="wake-os">Option selects</h3>
      <p>One input that does different things depending on what the game sees <Cite id={['infil', 'seaLeaf', 'ghetto']} />. These
        come straight from the order the code checks things in:</p>
      <ul>
        <li><b>↖ on wake-up:</b> a guard if an attack is out, else a jump; and during the 4 pre-jump frames an attack that appears still turns it into a guard (<Code f="src/pl_main.c" l="520-534" fn="act_jump" />). It loses to meaty lows (it guards standing instead of jumping) and to throws.</li>
        <li><b>↑ or ↗ on wake-up:</b> no guard at all, but the jump's box from frame 1: it beats every meaty low and loses to highs, mids and a frame-4 throw. A charge special ending in up (Guile's Flash Kick) adds an attack on frame 2 to the same start.</li>
        <li><b>↙ + LP+HP:</b> a push block after a blocked hit, a back dash with nothing out, and plain guarding while an attack is out, because proximity guard wipes the dash input (<Code f="src/pl_com.c" l="188-200" fn="dash_cancel_ck" />).</li>
        <li><b>→ + HP:</b> a throw if the target is in reach and throwable, else the normal. Magneto pressing it against a waking Ryu on frames 1–3, or against a guarding one, gets s.HP: a meaty and a throw in one input (<Code f="src/pl_act.c" l="195-200" fn="pl_nml_atck_ck" />).</li>
        <li><b>Mashing → + HP when thrown:</b> the tech input is the throw input, so one mash throws a fighter in reach and techs a throw.</li>
        <li><b>Q.C.F. + assist:</b> a snapback with a level, an assist call (on the release) without.</li>
        <li><b>Motion + two punches:</b> the hyper with a level, else the heavy special.</li>
        <li><b>Negative edge:</b> hold the special's button while getting up and let go on the first frame a special is allowed: the release completes the motion, giving two chances (press, release) at the one frame.</li>
      </ul>

      <h3 id="wake-tr">True Reversals</h3>
      <Spec name="True Reversals" tags={['Marvelous Mayhem']}
        trigger="A special or hyper whose button was pressed in the last 10 frames of the get-up (or of a roll)."
        numbers={<ul><li>The get-up's rise and roll steps run inside a wrapper that keeps the attack buttons pressed (LP, HP, LK, HK) for 10 frames.</li>
          <li>On the get-up's last frame it makes those buttons read as newly pressed and runs the command check again, now that the fighter stands: the move starts on frame 1.</li>
          <li>Normals are not repeated; only the command reader sees it.</li></ul>}
        code={<Tool f="tools/true_reversal.py" />}
        play={<>In the original game a reversal can only start on frame 2, so a meaty active on frame 1 beats every reversal, and a
          player has to press on one exact frame. With True Reversals an invincible Shoryuken comes out on frame 1: it goes
          through any meaty strike and can't be thrown, but it still loses to a shimmy and to a Magneto who waits and blocks,
          and an assist still active after its invincible frames punishes it. Switch it on and off in the <a href="#explorer">explorer</a>.</>} />
    </>,
  },
  {
    id: 'differ', title: 'Where the sources differ', body: <>
      <table className="grid"><thead><tr><th>Point</th><th>Outside source</th><th>The code</th></tr></thead><tbody>
        <tr><td>Push block length</td><td>23 frames <Cite id="scSystem" /></td><td>27 steps of <code>guard_back_tbl</code>; this page uses 27.</td></tr>
        <tr><td>Magneto's β assist</td><td>short (LK) Hyper Grav <Cite id="faq3p" />; HK <Cite id="scMag" /></td><td><code>atck_level = 0</code>: light. The FAQ is right.</td></tr>
        <tr><td>"Triangle jump"</td><td>Magneto's super jump + air dash <Cite id="faqMaz" />; a wall jump <Cite id="ludo" /></td><td>Not named. Tri-jump here means super jump, then a down-forward air dash.</td></tr>
        <tr><td>Magneto cr.LK start-up</td><td>1 frame <Cite id="magnetro" /></td><td>Attack box on its 2nd frame: the same, counted differently.</td></tr>
        <tr><td>Hyper freeze</td><td>"about 4 frames" <Cite id="scMag" /></td><td>44 frames of freeze (<code>hyper_ef</code>), then 10 of hit stop for the opponents; the extract may mean something else.</td></tr>
        <tr><td>DHC damage</td><td>25% less <Cite id="ludo" /></td><td>The 2nd and 3rd hypers start at 24/32: agree.</td></tr>
        <tr><td>Throw start-up</td><td>frame 1 <Cite id="scSystem" /></td><td>The grab is on the input frame: agree.</td></tr>
        <tr><td>Reversals</td><td>"invincible at the start" <Cite id="scSystem" /></td><td>No reversal rule exists: the Shoryuken's first 13 frames have no hurt box, and on wake-up it can't start before frame 2 unless True Reversals is on.</td></tr>
        <tr><td>Magnetro's name</td><td>sometimes given as "Ali"</td><td>David Avila <Cite id="combovid" />.</td></tr>
      </tbody></table>
      <Warn>Uncertain here: throw-box and push-box sizes (in the data files, not read for this page), so the explorer places Magneto
        by assumption (just outside throw reach for his strikes); the exact reach of a back dash against a throw; and whether an
        upward Shoryuken facing away reaches a cross-up behind Ryu. These are marked in the explorer's notes.</Warn>
      <p>For a wider look at what makes a move dominant, see <Cite id="coreA" />.</p>
    </>,
  },
];

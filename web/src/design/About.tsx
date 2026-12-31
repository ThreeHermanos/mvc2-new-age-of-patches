/* The About tab: what the page is, and the explorer's longer explanations (how to read the matrix
   and its steps), which the explorer links to instead of carrying them in pop-ups. */
import { PICK_PAIRS } from './Explorer';
import { NEUTRAL_RULE } from './ThirdStep';

export function About() {
  return <div className="layout about">
    <nav className="toc" aria-label="Contents">
      <ol><li><a href="#about">About</a></li><li><a href="#about-explorer">Reading the wake-up explorer</a></li>
        <li><a href="#about-steps">The later steps</a></li><li><a href="#about-left-out">Setups left out</a></li></ol>
    </nav>
    <article>
      <section id="about"><h2>About</h2>
        <p className="lead">Marvel vs. Capcom 2 (Dreamcast) as a fighting game design system, read from the game's code.
          Experimental: the design document and the wake-up explorer are still being checked against the game, so expect
          gaps and errors.</p>
        <p>The <a href="#top">design document</a> sets out every mechanic as a functional spec (what triggers it, its
          numbers, the code behind it, how it plays), with the state charts and the wake-up analysis. The{' '}
          <a href="#explorer">wake-up explorer</a> plays out Magneto's wake-up setups against each of Ryu's options, every
          cell measured in the game.</p>
      </section>
      <section id="about-explorer"><h2>Reading the wake-up explorer</h2>
        <p>Ryu is knocked down, and Magneto times each option to land on <b>Ryu's first free frame</b> (a meaty), or waits.
          Rows are Ryu's choices, columns Magneto's. Green means Ryu hits or throws, red means Magneto does, and amber is neutral,
          with nobody hit (a blocked cell names who is ahead on block). <i>TR</i> marks a cell that changes with True Reversals.
          A <span className="two-mark">2</span> opens the second step, where both choose again because the first step isn't
          neutral (a blocked light, a jump out of the meaty, a long lead close enough to act on). A{' '}
          <span className="two-mark">3</span> opens the third, the last.</p>
        <p>A cell with a <span className="two-mark">2</span> is a light Ryu blocks, or a jump out of the meaty: both choose
          again in a <b>second step</b>, which the <span className="two-mark">2</span> opens. The cell itself shows the first step;
          with the Guaranteed outcome setting on, it shows where the later steps end instead. A light that hits is decided in its
          cell (its chain combos).</p>
        <p>With Magneto against anyone else, and with Storm, Iron Man or Sentinel against anyone, a setup that hits has a <span className="two-mark">2</span> as well: it lists what
          follows, the best kind of result first. With the Guaranteed outcome setting on, the cell names the best and any other kind he can choose.</p>
        <p>A hit is one of these, for either side. No damage is shown or counted, because any confirmed hit can go on into a combo that kills.</p>
        <ul>
          <li><b>Double snapback:</b> the snapback catches the defender and the called assist in one combo, and Magneto then launches the assist
            over and over until the assist is KO'd.</li>
          <li><b>Hit confirm:</b> the hit combos into something the attacker can go on from: a launch, an air combo, or being free to act
            while the other is still in hit stun.</li>
          <li><b>Snapback:</b> it catches the defender alone.</li>
          <li><b>Hit, no confirm:</b> it lands and nothing follows, or the combo ends with the other knocked down or free.</li>
        </ul>
        <p>A cell holds its result alone: <b>Hit</b>, <b>Thrown</b>, <b>Punished</b>, <b>Blocked</b> (<b>Blocked, low</b> where he goes low after it), <b>Tech</b>, <b>Trade</b>,{' '}
          <b>Escapes</b>, <b>Neutral</b>, or, for the defender, <b>Hits back</b>, <b>Throws back</b> and <b>Assist hits</b>. Pick a cell for the rest: the detail pane has the
          moves, the frames and the reasons.</p>
        <p><b>Late 25%</b> under a defender's option is about frame skip. The clock can be in 8 places when the defender gets up, and nobody can see which one it is. On 2 of the 8
          the option comes out late or not at all, with the best timing found. A late one can still win, so a picked cell says how often it <b>fails</b> there.</p>
        <p>The matrix itself is played without frame skip. The attacker's setup lands on time in these plays, or one frame late where no press gives the exact frame. No note means
          frame skip changes nothing there. It is also missing for an option that is held or has no single press to time, for a cell the option loses anyway, and where frame skip leaves the
          attacker standing somewhere else. These numbers are for the matrix without the assist called.</p>
        <p>With the Guaranteed outcome setting off, the scene stops on the moment that decides the cell: the first hit, throw, tech, trade or block, or the attack that meets
          nobody. With it on, it plays on through the follow-up.</p>
        <p>The second step's rows and columns name follow-ups in short: <b>BnB</b> (bread and butter) is a light chained to a medium with Psylocke's
          assist (A1) called, and what follows it; <b>BnB slam</b> goes on into an air combo that ends in the slam; <b>BnB snap</b> a light → medium chain cancelled into the snapback, with or
          without her; <b>TJ</b> is the tri-jump, <b>snap</b> the snapback, and → what a move goes on into. The detail
          pane spells each one out, buttons and all.</p>
        <p>The columns are Magneto's own options. Most characters have no air dash, so no tri-jump and no cross-up, and some
          have options he lacks (an instant overhead, a standing overhead){PICK_PAIRS ? ': pick two other characters above the matrix to see theirs' : ''}.</p>
        <p><b>Bad options</b> are Magneto's mistakes (a meaty that comes late, or a throw pressed before Ryu can be thrown). The
          settings gear shows them as the last columns, apart on the right, to show what Ryu gets when the setup is off.</p>
      </section>
      <section id="about-steps"><h2>The later steps</h2>
        <p>Both choose as a step starts: the side still busy goes on with the earlier step's move (he holds his guard or a
          jump) until he is free, and his part of the step starts there. An attack walks in until its reach and starts on the
          first frame its side is free there; a light is pressed again every 3 frames, so on contact it chains into its medium
          (the magic series: MvC2 has no medium button). A throw waits until the other can be thrown. A guard holds its
          direction from the step's start; a mash presses from the step's start until 30 frames after the side is free.
          Every cell is measured in Flycast.</p>
        <p>A cell is Magneto's (red) or Ryu's (green) when he hits or throws first. With nothing landing it is neutral
          (amber): after blocks it names who is free first, by how many frames (even: the same frame); with no contact at
          all it is plain neutral. With the assist called, a double snapback (black) is Magneto's too: his snapback, on its own or
          at the end of a chain, hits Ryu and Captain Commando, who can't guard as an assist, in one combo. A combo that hits both
          without the snapback is a hit confirm marked <b>both hit</b>.</p>
        <p>After a hit, Ryu's answer matters only where Magneto drops the combo, so the second step lists Magneto's follow-ups
          instead of a matrix, the best kind of result first: a follow-up that combos lands whatever Ryu does, and one that drops it
          is shown at its worst, against Ryu's best answer to it. The cell after the hit shows the first in that list.
          Where Psylocke's blade launches Ryu, Magneto follows it up and the scenario ends on that hit: close, a super jump
          after Ryu and j.LK; where the blade hit Captain Commando too (a close setup with Ryu's call), the snapback, which
          catches both, a double snapback; far (after his dash, assist, jump over, or his own Psylocke setup), a dash and
          cr.LK as Ryu comes down.</p>
        <p>The shimmy never attacks: Magneto walks back (← held) while Ryu can't act yet, then holds ↙ from Ryu's free frame,
          a crouching guard at that range. Ryu's jab or Shoryuken is blocked or whiffs, which leaves Magneto ahead: punishing
          it is the next decision, not part of the shimmy.</p>
        <p>The <b>Guaranteed outcome</b> setting (the gear) shows, in each first-level cell, where its later steps end. Where
          Magneto's setup hit Ryu, it is Magneto's best guaranteed outcome: at every step he takes the follow-up whose worst
          result is the best, and Ryu the answer that gives that worst result. The kinds rank in this order: double snapback, hit
          confirm, snapback, a hit nothing follows, neutral. A double snapback leads because the defender is gone and the assist is alone on the screen: it easily kills a
          whole character, usually their best assist. It leads only where Magneto can launch the assist over and over after
          it, and ranks under a hit confirm where he can't. He never uses a combo that knocks the assist down: the assist leaves the stage off it. Between two routes to the same kind, the one that works on the most defenders comes first. Where the setup didn't hit, or every
          follow-up of Magneto's can be punished, nothing is guaranteed and the cell gives the average: the step's sub-game,
          who comes out ahead with both sides mixing their good options (Magneto ahead by more than 5 in 100 is a Magneto
          hit, Ryu by more than 5 a Ryu hit, otherwise neutral). Picking a cell plays the line: the guaranteed one, or the
          follow-up and answer the two mixes play most.</p>
        <p>A second-step cell marked <span className="two-mark">3</span> isn't neutral yet: its third step follows. The
          explorer stops at the third step: a cell there that still isn't neutral only says who leads.</p>
        <p>{NEUTRAL_RULE}</p>
      </section>
      <section id="about-left-out"><h2>Setups left out</h2>
        <p>No column for the <b>empty tri-jump</b> (a super jump, an air dash down-forward and a low as he lands): it can't land
          in time. The air dash comes out 10 frames into the super jump at the earliest and lasts 23 frames, ending 16 dots (34
          units) up, and he then falls for 10 frames: from a super jump on his first free frame after the slam, Magneto lands on
          Ryu's frame 19 at the earliest (measured). A low from there is a late low, not a wake-up setup.</p>
      </section>
    </article>
  </div>;
}

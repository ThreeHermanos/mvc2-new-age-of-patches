/* The design document: every mechanic of the game as a functional spec (trigger, numbers, code,
   play), the state charts, and the wake-up analysis. The sections are in sections.tsx. */
import { refList } from './refs';
import { SECTIONS } from './sections';

export function Doc() {
  return <div className="layout">
    <nav className="toc" aria-label="Contents">
      <ol>{SECTIONS.map(s => <li key={s.id}><a href={'#' + s.id}>{s.title}</a>
        {s.subs && <ol>{s.subs.map(([id, t]) => <li key={id}><a href={'#' + id}>{t}</a></li>)}</ol>}</li>)}
        <li><a href="#sources">Sources</a></li></ol>
    </nav>
    <article>
      {SECTIONS.map(s => <section key={s.id} id={s.id}><h2>{s.title}</h2>{s.body}</section>)}
      <section id="sources"><h2>Sources</h2>
        <p className="lead">The rules come from the game's code: the NAOMI decompilation, whose code matches the Dreamcast
          build, and this project's own disassembly and patches (linked as <code>tools/…</code>). Outside sources are cited
          by number; where one disagrees with the code, the text says so and goes with the code. The summaries are our own.</p>
        <ol className="refs">{refList().map(r => <li key={r.k} id={'ref-' + r.k} value={r.n}>
          <b><a href={r.url}>{r.name}</a></b>{r.by ? <span className="sub"> {r.video ? 'video by' : 'by'} {r.by}</span> : null}
          <div className="sub">{r.what}</div></li>)}</ol>
      </section>
    </article>
  </div>;
}

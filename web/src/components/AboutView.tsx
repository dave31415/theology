// The About page: what Theo is and isn't, what it costs, and what it keeps. The wording is in
// content.ts. No server calls, so the sign-in page can show it too.
import { content } from "../content";

export function AboutView() {
  return (
    <div className="about">
      <h1 className="admin-title">About Theo</h1>
      {content.about.map((s) => (
        <section key={s.heading} className="about-section">
          <h2>{s.heading}</h2>
          {s.paragraphs.map((p, i) => (
            <p key={i}>{p}</p>
          ))}
        </section>
      ))}
    </div>
  );
}

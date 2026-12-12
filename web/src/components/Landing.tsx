// The front page for someone signed out: what Theo is (text/landing.md), real answers to read (public
// links the owner ticked in Admin › Public links, opened without signing in), and the ways in.
// Someone who has signed in on this browser before goes straight to the sign-in form instead
// (Auth.tsx), with a link back here. A link to "#sources" in the text opens the list of sources.
import { OwnerFooter } from "./OwnerFooter";
import { useEffect, useState, type ReactNode } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { getFeatured, type Featured } from "../api";
import { content } from "../content";
import landing from "../text/landing.md?raw";
import tourText from "../text/landing-tour.md?raw";

// The intro is the text before the first "##" heading; the sections follow the examples.
const cut = landing.search(/^## /m);
const intro = cut < 0 ? landing : landing.slice(0, cut);
const sections = cut < 0 ? "" : landing.slice(cut);

/** The screenshots (text/landing-tour.md): each "### " heading, its image, an optional second image
 *  for phones (narrower, so it stays legible), and the text after them. */
export type TourItem = { title: string; src: string; alt: string; phone?: { src: string; alt: string }; text: string };
export function tourItems(text: string): TourItem[] {
  return text
    .split(/^### /m)
    .slice(1)
    .map((part) => {
      const [title, ...rest] = part.split("\n");
      const body = rest.join("\n");
      const [img, small] = [...body.matchAll(/!\[([^\]]*)\]\(([^)\s]+)\)/g)];
      let text = body;
      for (const m of [img, small]) if (m) text = text.replace(m[0], "");
      return {
        title: title.trim(),
        alt: img?.[1] ?? "",
        src: img?.[2] ?? "",
        ...(small ? { phone: { alt: small[1], src: small[2] } } : {}),
        text: text.trim(),
      };
    });
}
const tour = tourItems(tourText);

export function Landing({ signupOpen, onSignIn, onJoin, onAbout, onSources }: {
  signupOpen: boolean;
  onSignIn: () => void;
  onJoin: () => void;
  onAbout: () => void;
  onSources: () => void;
}) {
  const links = {
    a: ({ href, children }: { href?: string; children?: ReactNode }) =>
      href === "#sources" ? (
        <button className="link-btn landing-sources" onClick={onSources}>{children}</button>
      ) : (
        <a href={href}>{children}</a>
      ),
  };
  const [examples, setExamples] = useState<Featured[]>([]);
  useEffect(() => {
    getFeatured().then(setExamples).catch(() => {});
  }, []);
  return (
    <div className="landing">
      <header className="landing-bar">
        <span className="brand">
          <span className="brand-mark" aria-hidden="true" />
          Theo
        </span>
        <button className="btn" onClick={onSignIn}>Sign in</button>
      </header>
      <main className="landing-main">
        <section className="landing-hero">
          <h1 className="welcome-logo">
            <img className="logo-for-light" src="/logo-light.png" alt={content.logoAlt} width="168" height="168" />
            <img className="logo-for-dark" src="/logo-dark.png" alt={content.logoAlt} width="168" height="168" />
          </h1>
          <p className="landing-tagline">{content.tagline}</p>
          <div className="landing-intro">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>{intro}</ReactMarkdown>
          </div>
          <div className="landing-actions">
            {signupOpen && <button className="btn primary" onClick={onJoin}>Create an account</button>}
            <button className={`btn ${signupOpen ? "" : "primary"}`} onClick={onSignIn}>Sign in</button>
          </div>
        </section>
        {tour.length > 0 && (
          <section className="landing-tour" aria-label="A look inside">
            {tour.map((t) => (
              <figure key={t.title} className="landing-shot">
                {t.src && (
                  <a href={t.src} target="_blank" rel="noreferrer" title="Open full size">
                    <picture>
                      {t.phone && <source media="(max-width: 600px)" srcSet={t.phone.src} width="900" height="1200" />}
                      <img src={t.src} alt={t.alt} loading="lazy" width="1600" height="1162" />
                    </picture>
                  </a>
                )}
                <figcaption>
                  <h2>{t.title}</h2>
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>{t.text}</ReactMarkdown>
                </figcaption>
              </figure>
            ))}
          </section>
        )}
        {examples.length > 0 && (
          <section className="landing-examples" aria-labelledby="examples-h">
            <h2 id="examples-h">See some answers</h2>
            <p className="muted small">Questions people have asked, with Theo's answers and the sources it cited.</p>
            <ul>
              {examples.map((x) => (
                <li key={x.key}>
                  <a className="landing-example" href={`/pub/${x.key}`}>
                    <span className="landing-q">{x.question}</span>
                    <span className="muted small">
                      {x.questions > 1 ? `A conversation of ${x.questions} questions` : "Read the answer"} →
                    </span>
                  </a>
                </li>
              ))}
            </ul>
          </section>
        )}
        <section className="landing-more about">
          <ReactMarkdown remarkPlugins={[remarkGfm]} components={links}>{sections}</ReactMarkdown>
        </section>
        <footer className="landing-foot">
          <button className="link-btn" onClick={onAbout}>About Theo</button>
          <span aria-hidden="true">·</span>
          <button className="link-btn" onClick={onSources}>Sources</button>
          <span aria-hidden="true">·</span>
          <button className="link-btn" onClick={onSignIn}>Sign in</button>
        </footer>
        <OwnerFooter />
      </main>
    </div>
  );
}

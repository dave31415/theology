import { createContext, lazy, Suspense, useContext, type ReactNode } from "react";
import ReactMarkdown from "react-markdown";
import rehypeRaw from "rehype-raw";
import rehypeSanitize from "rehype-sanitize";
import remarkGfm from "remark-gfm";
import { linkScripture, useScriptureReady } from "../scripture";
import { markTerms, termId, useGlossary } from "../glossary";
import { TermLink } from "./TermCard";

/** Whether answers underline glossary terms (Settings › Display). */
export const TermsContext = createContext(true);

const MapView = lazy(() => import("./MapView")); // Leaflet loads only with a map
const FamilyView = lazy(() => import("./FamilyView"));
const TimelineView = lazy(() => import("./TimelineView"));

/** The text of a ```map block (or another `lang`), if this <pre> is one. */
function mapBlock(node: unknown, lang = "map"): string | null {
  type El = { tagName?: string; properties?: { className?: unknown }; children?: { value?: string }[] };
  const code = (node as { children?: El[] } | undefined)?.children?.[0];
  const cls = code?.properties?.className;
  if (code?.tagName !== "code" || !Array.isArray(cls) || !cls.includes(`language-${lang}`)) return null;
  return (code.children ?? []).map((c) => c.value ?? "").join("");
}

/** What a link opens in the side panel, if anything: a passage (`#node:ID` in live answers,
 *  `…data/books/<file>#ID` in saved conversations), a Bible reference ("bible:Rom. 8:28"), or a
 *  person's or place's page (`#person:barnabas_1722`, `#place:antioch-1`); or elsewhere: the Bible
 *  reader at a passage (`#read:Romans 1:18–3:20`, in a book's introduction), a book's
 *  introduction (`#intro:Romans`) or a comparison of the confessions (`#harmony:wcf.28.1`). */
export function passageId(href: string | undefined): string | null {
  if (!href) return null;
  const named = href.match(/#(?:user-content-)?(bible|person|place|read|intro|harmony):(.+)$/);
  if (named) return `${named[1]}:${decodeURIComponent(named[2])}`;
  const live = href.match(/#(?:user-content-)?node:(.+)$/);
  if (live) return decodeURIComponent(live[1]);
  const saved = href.match(/data\/books\/[^#]*#(.+)$/);
  return saved ? decodeURIComponent(saved[1]) : null;
}

/** A footnote reference's label (`[^1.1a]` -> "1.1a", as GFM lowercases it), from its link. */
export function footnoteLabel(href: string | undefined): string | null {
  const m = href?.match(/^#(?:user-content-)?fn-(.+)$/);
  return m ? decodeURIComponent(m[1]) : null;
}

type Hast = { type?: string; tagName?: string; properties?: { href?: unknown }; children?: Hast[] };

/** The footnote labels referred to in a block, in order. */
function labelsIn(node: Hast | undefined): string[] {
  if (!node) return [];
  if (node.tagName === "a") {
    const l = footnoteLabel(typeof node.properties?.href === "string" ? node.properties.href : undefined);
    if (l) return [l];
  }
  return (node.children ?? []).flatMap(labelsIn);
}

/** Footnote markers as buttons, and what to show after a paragraph holding them (the proof texts
 *  of a confession, ProofTexts.tsx). */
export type Footnotes = {
  onClick: (label: string) => void;
  open: (label: string) => boolean;
  after: (labels: string[]) => ReactNode;
};

export function Markdown({
  text,
  onPassage,
  terms = false,
  footnotes,
}: {
  text: string;
  onPassage: (id: string) => void;
  /** Underline the first use of each glossary term (an answer's own text, not its Sources). */
  terms?: boolean;
  footnotes?: Footnotes;
}) {
  useScriptureReady(); // re-render once the book names have loaded
  useGlossary(); // and once the glossary has
  const underline = useContext(TermsContext) && terms;
  const linked = linkScripture(text);
  return (
    <div className="md">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={[rehypeRaw, rehypeSanitize]}
        components={{
          // A ```map block (study/CLAUDE.md, mapSpec.ts) is drawn as a small map, a ```family
          // block (familySpec.ts) as a small family tree, and a ```timeline block
          // (timelineSpec.ts) as a small timeline.
          pre({ node, children }) {
            const timeline = mapBlock(node, "timeline");
            if (timeline !== null)
              return (
                <Suspense fallback={<p className="muted small">Loading the timeline…</p>}>
                  <TimelineView source={timeline.trim()} compact onOpen={onPassage} />
                </Suspense>
              );
            const family = mapBlock(node, "family");
            if (family !== null)
              return (
                <Suspense fallback={<p className="muted small">Loading the family tree…</p>}>
                  <FamilyView source={family.trim()} compact onOpen={onPassage} />
                </Suspense>
              );
            const block = mapBlock(node);
            if (block === null) return <pre>{children}</pre>;
            return (
              <Suspense fallback={<p className="muted small">Loading the map…</p>}>
                <MapView source={block.trim()} compact onOpen={onPassage} />
              </Suspense>
            );
          },
          p({ node, children }) {
            const labels = footnotes ? labelsIn(node as Hast) : [];
            return (
              <>
                <p>{children}</p>
                {labels.length > 0 && footnotes?.after(labels)}
              </>
            );
          },
          a({ href, children }) {
            const label = footnotes ? footnoteLabel(href) : null;
            if (label && footnotes)
              return (
                <button
                  className={`footnote-btn${footnotes.open(label) ? " open" : ""}`}
                  aria-expanded={footnotes.open(label)}
                  title="Proof texts"
                  onClick={() => footnotes.onClick(label)}
                >
                  {children}
                </button>
              );
            const term = termId(href); // a glossary term: marked here, or linked by the agent
            if (term)
              return (
                <TermLink id={term} onOpen={onPassage}>
                  {children}
                </TermLink>
              );
            const id = passageId(href);
            if (id)
              return (
                <a
                  href={`#node:${id}`}
                  className={
                    /^(bible|read):/.test(id)
                      ? "passage-link bible-link"
                      : /^(person|place):/.test(id)
                        ? "passage-link name-link"
                        : "passage-link"
                  }
                  onClick={(e) => {
                    e.preventDefault();
                    onPassage(id);
                  }}
                >
                  {children}
                </a>
              );
            if (!href || href.startsWith("#")) return <a href={href}>{children}</a>;
            return (
              <a href={href} target="_blank" rel="noreferrer">
                {children}
              </a>
            );
          },
        }}
      >
        {underline ? markTerms(linked) : linked}
      </ReactMarkdown>
    </div>
  );
}

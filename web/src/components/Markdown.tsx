import { lazy, Suspense } from "react";
import ReactMarkdown from "react-markdown";
import rehypeRaw from "rehype-raw";
import rehypeSanitize from "rehype-sanitize";
import remarkGfm from "remark-gfm";
import { linkScripture, useScriptureReady } from "../scripture";
import { footnoteLabel, labelKey } from "../proofs";
import { labelsIn, markClause, ProofPanel, type FootnoteView } from "./ProofTexts";

const MapView = lazy(() => import("./MapView")); // Leaflet loads only with a map
const FamilyView = lazy(() => import("./FamilyView"));

/** The text of a ```map block (or another `lang`), if this <pre> is one. */
function mapBlock(node: unknown, lang = "map"): string | null {
  type El = { tagName?: string; properties?: { className?: unknown }; children?: { value?: string }[] };
  const code = (node as { children?: El[] } | undefined)?.children?.[0];
  const cls = code?.properties?.className;
  if (code?.tagName !== "code" || !Array.isArray(cls) || !cls.includes(`language-${lang}`)) return null;
  return (code.children ?? []).map((c) => c.value ?? "").join("");
}

/** What a link opens in the side panel, if anything: a passage (`#node:ID` in live answers,
 *  `…data/books/<file>#ID` in saved conversations), or a Bible reference ("bible:Rom. 8:28"). */
export function passageId(href: string | undefined): string | null {
  if (!href) return null;
  const bible = href.match(/#(?:user-content-)?bible:(.+)$/);
  if (bible) return "bible:" + decodeURIComponent(bible[1]);
  const live = href.match(/#(?:user-content-)?node:(.+)$/);
  if (live) return decodeURIComponent(live[1]);
  const saved = href.match(/data\/books\/[^#]*#(.+)$/);
  return saved ? decodeURIComponent(saved[1]) : null;
}

export function Markdown({
  text,
  onPassage,
  footnotes,
}: {
  text: string;
  onPassage: (id: string) => void;
  /** A standard's proof texts: its footnote markers become buttons (ProofTexts.tsx). */
  footnotes?: FootnoteView;
}) {
  useScriptureReady(); // re-render once the book names have loaded
  return (
    <div className="md">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={[rehypeRaw, rehypeSanitize]}
        components={{
          // A ```map block (study/CLAUDE.md, mapSpec.ts) is drawn as a small map, and a ```family
          // block (familySpec.ts) as a small family tree.
          pre({ node, children }) {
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
            if (!footnotes) return <p>{children}</p>;
            const keys = labelsIn(node);
            const hl = footnotes.highlight && keys.includes(footnotes.highlight) ? footnotes.highlight : null;
            const open = keys.filter((k) => footnotes.open.has(k) && footnotes.byKey.has(k));
            return (
              <>
                <p>{hl ? markClause(node, children, hl) : children}</p>
                {open.map((k) => (
                  <ProofPanel key={k} note={footnotes.byKey.get(k)!} onOpen={footnotes.onOpen} />
                ))}
              </>
            );
          },
          a({ href, children }) {
            const label = footnotes ? footnoteLabel(href) : null;
            if (footnotes && label && footnotes.byKey.has(labelKey(label))) {
              const key = labelKey(label);
              const note = footnotes.byKey.get(key)!;
              return (
                <button
                  className={`fn-btn ${footnotes.open.has(key) ? "open" : ""}`}
                  aria-expanded={footnotes.open.has(key)}
                  title={`Proof texts: ${note.text}`}
                  onClick={() => footnotes.toggle(key)}
                >
                  {note.marker}
                </button>
              );
            }
            const id = passageId(href);
            if (id)
              return (
                <a
                  href={`#node:${id}`}
                  className={id.startsWith("bible:") ? "passage-link bible-link" : "passage-link"}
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
        {linkScripture(text)}
      </ReactMarkdown>
    </div>
  );
}

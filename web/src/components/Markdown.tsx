import { lazy, Suspense } from "react";
import ReactMarkdown from "react-markdown";
import rehypeRaw from "rehype-raw";
import rehypeSanitize from "rehype-sanitize";
import remarkGfm from "remark-gfm";
import { linkScripture, useScriptureReady } from "../scripture";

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
 *  `…data/books/<file>#ID` in saved conversations), or a Bible reference ("bible:Rom. 8:28"); or
 *  elsewhere: the Bible reader at a passage (`#read:Romans 1:18–3:20`, in a book's introduction)
 *  or a book's introduction (`#intro:Romans`). */
export function passageId(href: string | undefined): string | null {
  if (!href) return null;
  const other = href.match(/#(?:user-content-)?(read|intro):(.+)$/);
  if (other) return `${other[1]}:${decodeURIComponent(other[2])}`;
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
}: {
  text: string;
  onPassage: (id: string) => void;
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
          a({ href, children }) {
            const id = passageId(href);
            if (id)
              return (
                <a
                  href={`#node:${id}`}
                  className={/^(bible|read):/.test(id) ? "passage-link bible-link" : "passage-link"}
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

import ReactMarkdown from "react-markdown";
import rehypeRaw from "rehype-raw";
import rehypeSanitize from "rehype-sanitize";
import remarkGfm from "remark-gfm";
import { linkScripture, useScriptureReady } from "../scripture";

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
          a({ href, children }) {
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

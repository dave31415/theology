// Settings › Public links: the pages a reader has shared with "Create public link", to copy a
// link again or unpublish one, however long ago it was made.
import { useCallback, useEffect, useState } from "react";
import { errorText, getMyPublicPages, publicTitle, unpublish, type PublicPage } from "../../api";

type Mine = PublicPage & { url: string };

export function PublicLinks() {
  const [pages, setPages] = useState<Mine[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState<string | null>(null);
  const load = useCallback(() => {
    getMyPublicPages()
      .then((d) => setPages(d.pages))
      .catch((e) => setError(errorText(e)));
  }, []);
  useEffect(load, [load]);
  const copy = async (p: Mine) => {
    try {
      await navigator.clipboard.writeText(p.url);
      setCopied(p.key);
    } catch {
      /* open it and copy the address */
    }
  };
  const remove = async (p: Mine) => {
    if (!window.confirm(`Unpublish "${publicTitle(p)}"? The link will stop working.`)) return;
    try {
      await unpublish(p.key);
      load();
    } catch (e) {
      setError(errorText(e));
    }
  };
  if (error) return <p className="error">{error}</p>;
  if (!pages) return null;
  if (pages.length === 0)
    return <p className="muted small">None yet. Under an answer, "Create public link" makes a page you can share.</p>;
  return (
    <ul className="my-public">
      {pages.map((p) => (
        <li key={p.key}>
          <a href={p.url} target="_blank" rel="noreferrer">
            {publicTitle(p)}
          </a>
          <span className="muted small">
            {" "}
            · {p.deleted ? "the link says it was deleted · " : p.questions > 1 ? `${p.questions} questions, up to "${p.last}" · ` : ""}
            {p.created.slice(0, 10)} · opened {p.views} time{p.views === 1 ? "" : "s"}
          </span>
          <span className="public-actions">
            <button type="button" className="link-btn small" onClick={() => copy(p)}>
              {copied === p.key ? "Copied" : "Copy link"}
            </button>
            <button type="button" className="link-btn small" onClick={() => remove(p)}>
              Unpublish
            </button>
          </span>
        </li>
      ))}
    </ul>
  );
}

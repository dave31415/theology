// The owner's list of every public link (Admin › Public links › See all): each page's title opens
// it; who made it, when, how many questions it holds and how often it was opened; whether it is
// one of the front page's examples (what signed-out visitors see); Unpublish.
import { useCallback, useEffect, useState } from "react";
import { errorText, getPublicPages, publicTitle, setFeatured, unpublish, type PublicPage } from "../api";
import { ago } from "./admin/attention";

export function PublicLinksView() {
  const [pages, setPages] = useState<PublicPage[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState("");
  const load = useCallback(() => {
    getPublicPages()
      .then((d) => setPages(d.pages))
      .catch((e) => setError(errorText(e)));
  }, []);
  useEffect(load, [load]);
  const remove = async (p: PublicPage) => {
    if (!window.confirm(`Unpublish "${publicTitle(p)}"? The link will stop working.`)) return;
    try {
      await unpublish(p.key);
      load();
    } catch (e) {
      setError(errorText(e));
    }
  };
  const feature = async (p: PublicPage, on: boolean) => {
    try {
      await setFeatured(p.key, on);
      load();
    } catch (e) {
      setError(errorText(e));
    }
  };
  if (!pages) return error ? <p className="error">{error}</p> : <p className="muted">Loading…</p>;
  const f = filter.trim().toLowerCase();
  const shown = f ? pages.filter((p) => `${p.question} ${p.last} ${p.name ?? ""}`.toLowerCase().includes(f)) : pages;
  return (
    <div className="admin public-links-page">
      <h1 className="admin-title">Public links</h1>
      <p className="muted small">
        Every answer people have shared with "Create public link", newest first. Anyone with a link can read it;
        search engines are asked not to list them. Unpublishing stops a link working.
      </p>
      <p className="muted small">
        Tick <strong>Front page</strong> to show an answer among the examples people see before they sign in (in the
        order you tick them). Choose answers that show what Theo does well.
      </p>
      {error && <p className="error">{error}</p>}
      {pages.length === 0 ? (
        <p className="muted">None yet.</p>
      ) : (
        <>
          <input
            className="public-filter"
            type="search"
            placeholder="Filter by question or name"
            aria-label="Filter the public links"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
          />
          <table className="admin-table public-table">
            <thead>
              <tr>
                <th>Page</th>
                <th>Made by</th>
                <th>When</th>
                <th>Questions</th>
                <th>Opened</th>
                <th>Front page</th>
                <th aria-label="Actions" />
              </tr>
            </thead>
            <tbody>
              {shown.map((p) => (
                <tr key={p.key}>
                  <td>
                    <a href={`/pub/${p.key}`} target="_blank" rel="noreferrer" className={p.deleted ? "muted" : undefined}>
                      {publicTitle(p)}
                    </a>
                    {p.deleted && <div className="muted small">The link now says so.</div>}
                    {!p.deleted && p.questions > 1 && <div className="muted small">… up to: {p.last}</div>}
                  </td>
                  <td>{p.name ?? "someone"}</td>
                  <td title={p.created}>{ago(p.created)}</td>
                  <td>{p.deleted ? "–" : p.questions}</td>
                  <td>{p.views}</td>
                  <td>
                    <input
                      type="checkbox"
                      checked={p.featured !== null}
                      disabled={!!p.deleted}
                      onChange={(e) => feature(p, e.target.checked)}
                      aria-label={`Show "${publicTitle(p)}" on the front page`}
                    />
                  </td>
                  <td>
                    <button className="link-btn small" onClick={() => remove(p)}>
                      Unpublish
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {f && shown.length === 0 && <p className="muted small">None match.</p>}
        </>
      )}
    </div>
  );
}

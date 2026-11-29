import { useEffect, useState } from "react";
import { getPassage, type Passage } from "../api";
import { Markdown } from "./Markdown";
import { readable } from "../passage";

/** The passage a citation points to: on the right on wide screens, a bottom sheet on phones. */
export function PassagePanel({
  id,
  onOpen,
  onClose,
}: {
  id: string;
  onOpen: (id: string) => void;
  onClose: () => void;
}) {
  const [passage, setPassage] = useState<Passage | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    setPassage(null);
    setError(null);
    getPassage(id)
      .then((p) => live && setPassage(p))
      .catch((e) => live && setError(String(e.message ?? e)));
    return () => {
      live = false;
    };
  }, [id]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <aside className="panel" aria-label="Passage">
      <div className="panel-head">
        <nav className="crumbs" aria-label="Where this passage sits">
          {passage?.path.map((p, i) => (
            <span key={p.id}>
              {i > 0 && <span className="sep"> › </span>}
              {i < passage.path.length - 1 ? (
                <button className="crumb" onClick={() => onOpen(p.id)}>
                  {p.heading}
                </button>
              ) : (
                <span className="crumb current">{p.heading}</span>
              )}
            </span>
          ))}
        </nav>
        <button className="icon-btn" onClick={onClose} aria-label="Close passage">
          ✕
        </button>
      </div>
      <div className="panel-body">
        {error && <p className="error">{error}</p>}
        {!passage && !error && <p className="muted">Loading…</p>}
        {passage && (
          <>
            <p className="cite">
              Cite as <strong>{passage.cite}</strong>
            </p>
            <Markdown text={readable(passage.markdown)} onPassage={onOpen} />
          </>
        )}
      </div>
    </aside>
  );
}

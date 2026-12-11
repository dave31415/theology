// The search box at the top of Past conversations: as the reader types (after a short pause), the
// questions in their own conversations that match, each with its conversation's title, date and a
// snippet. With the box empty, the list of conversations shows instead (children).
import { useEffect, useState, type ReactNode } from "react";
import { searchConversations, type ConversationFilters, type ConversationHit } from "../api";
import { dayMonth, markWords, markedPieces, type Piece } from "../conversationSearch";

const PAUSE_MS = 250;

function Marked({ pieces }: { pieces: Piece[] }) {
  return (
    <>
      {pieces.map((p, i) => (p.mark ? <mark key={i}>{p.text}</mark> : <span key={i}>{p.text}</span>))}
    </>
  );
}

export function ConversationSearch({
  current,
  onOpen,
  children,
}: {
  current: string | null;
  onOpen: (hit: ConversationHit) => void;
  children: ReactNode;
}) {
  const [q, setQ] = useState("");
  const [filters, setFilters] = useState<ConversationFilters>({ questionsOnly: false, from: "", to: "" });
  const [showFilters, setShowFilters] = useState(false);
  const [hits, setHits] = useState<ConversationHit[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const searching = q.trim() !== "";

  useEffect(() => {
    if (!searching) {
      setHits(null);
      setError(null);
      return;
    }
    const abort = new AbortController();
    const t = setTimeout(() => {
      searchConversations(q, filters, abort.signal)
        .then((h) => {
          setHits(h);
          setError(null);
        })
        .catch((e) => {
          if (!abort.signal.aborted) setError(e instanceof Error ? e.message : String(e));
        });
    }, PAUSE_MS);
    return () => {
      clearTimeout(t);
      abort.abort();
    };
  }, [q, filters, searching]);

  const filtered = filters.questionsOnly || filters.from || filters.to;
  return (
    <>
      <div className="conv-search">
        <input
          type="search"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => e.key === "Escape" && setQ("")}
          placeholder="Search your conversations…"
          aria-label="Search your conversations"
        />
        <button
          className={`link-btn conv-filters-btn ${filtered ? "on" : ""}`}
          onClick={() => setShowFilters((s) => !s)}
          aria-expanded={showFilters}
          title="Questions only, and dates"
        >
          Filters{filtered ? " •" : ""}
        </button>
      </div>
      {showFilters && (
        <div className="conv-filters">
          <label className="check">
            <input
              type="checkbox"
              checked={filters.questionsOnly}
              onChange={(e) => setFilters({ ...filters, questionsOnly: e.target.checked })}
            />
            Questions only
          </label>
          <label>
            From
            <input type="date" value={filters.from} max={filters.to || undefined}
                   onChange={(e) => setFilters({ ...filters, from: e.target.value })} />
          </label>
          <label>
            To
            <input type="date" value={filters.to} min={filters.from || undefined}
                   onChange={(e) => setFilters({ ...filters, to: e.target.value })} />
          </label>
        </div>
      )}
      {!searching ? (
        children
      ) : (
        <ul className="history conv-hits" aria-label="Search results" aria-live="polite">
          {error && <li className="muted small">{error}</li>}
          {!error && hits && hits.length === 0 && <li className="muted small">Nothing found</li>}
          {hits?.map((h) => (
            <li key={`${h.name}#${h.turn}`}>
              <button
                className={`history-item conv-hit ${h.name === current ? "active" : ""}`}
                onClick={() => onOpen(h)}
                title={h.title}
              >
                <span className="h-title">
                  {h.title} <span className="h-date-inline">· {dayMonth(h.date)}</span>
                </span>
                {h.question !== h.title && (
                  <span className="hit-question">
                    <Marked pieces={markWords(h.question, h.marks)} />
                  </span>
                )}
                {h.snippet && (
                  <span className="hit-snippet">
                    <Marked pieces={markedPieces(h.snippet)} />
                  </span>
                )}
              </button>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

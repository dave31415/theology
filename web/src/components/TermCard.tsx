import { useEffect, useRef, useState, type ReactNode } from "react";
import { termById, useGlossary } from "../glossary";

/** A glossary term in an answer: dotted underline; pointing at it (or focusing it, or tapping it on
 *  a phone) shows its short definition, quoted with its citation, and "More" opens the term in the
 *  side panel. Escape closes the card. */
export function TermLink({ id, children, onOpen }: { id: string; children: ReactNode; onOpen: (target: string) => void }) {
  useGlossary(); // the card's text, once the glossary has loaded
  const t = termById(id);
  const [open, setOpen] = useState(false);
  const hide = useRef<number | undefined>(undefined);
  const wrap = useRef<HTMLSpanElement>(null);
  const openedAt = useRef(0);
  const show = () => {
    window.clearTimeout(hide.current);
    if (!open) openedAt.current = Date.now();
    setOpen(true);
  };
  const later = () => {
    window.clearTimeout(hide.current);
    hide.current = window.setTimeout(() => setOpen(false), 200);
  };
  useEffect(() => () => window.clearTimeout(hide.current), []);
  // a tap elsewhere closes a card opened by a tap
  useEffect(() => {
    if (!open) return;
    const away = (e: PointerEvent) => wrap.current && !wrap.current.contains(e.target as Node) && setOpen(false);
    document.addEventListener("pointerdown", away);
    return () => document.removeEventListener("pointerdown", away);
  }, [open]);

  const more = () => {
    setOpen(false);
    onOpen(`term:${id}`);
  };
  return (
    <span className="term-wrap" ref={wrap} onMouseEnter={show} onMouseLeave={later}>
      <a
        href={`#term:${id}`}
        className="term-link"
        aria-expanded={open}
        onFocus={show}
        onBlur={later}
        onClick={(e) => {
          e.preventDefault();
          // a tap on a phone opens the card (its mouseenter comes just before); a click on an
          // open card, or a second tap, opens More
          if (open && Date.now() - openedAt.current > 400) more();
          else show();
        }}
        onKeyDown={(e) => {
          if (e.key === "Escape" && open) {
            e.stopPropagation(); // not the side panel's Escape too
            setOpen(false);
          }
        }}
      >
        {children}
      </a>
      {open && (
        <span className="term-card" role="tooltip" onFocus={show} onBlur={later}>
          {t ? (
            <>
              <strong className="term-card-name">{t.term}</strong>
              <span className="term-card-quote">“{t.short.quote}”</span>
              <span className="term-card-foot">
                <span className="muted small">{t.short.cite}</span>
                <button type="button" className="link-btn term-more" onClick={more}>
                  More ▸
                </button>
              </span>
            </>
          ) : (
            <span className="muted small">Loading the definition…</span>
          )}
        </span>
      )}
    </span>
  );
}

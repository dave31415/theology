// The print page (/export/<conversation>?…, from ExportMenu): an answer or a whole conversation as
// a document to save as a PDF with the browser's own print dialog. It is a page of the web app
// rather than of the server so that its maps and family trees are drawn, as in the answer, by
// MapView and FamilyView. The text comes from the server (theo.chat.export), built from the
// conversation's transcript. Always in the light theme, without the app around it; the print
// dialog opens once the pictures have loaded.
import { useEffect, useRef, useState } from "react";
import { errorText, getPrintable, type ExportChoice } from "../api";
import { Markdown } from "./Markdown";

const PATIENCE = 10_000; // ms: print anyway after this, whatever hasn't loaded

/** Has everything drawn inside `el` loaded: no "Loading the map…" (or the like) left, and its
 *  pictures (the relief map) complete? */
export function settled(el: HTMLElement): boolean {
  const waiting = [...el.querySelectorAll("p.muted.small")].some((p) => p.textContent?.trim().endsWith("…"));
  const images = [...el.querySelectorAll("img")].every((i) => i.complete);
  return !waiting && images;
}

export function PrintView({ choice }: { choice: ExportChoice }) {
  const [doc, setDoc] = useState<{ filename: string; markdown: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const page = useRef<HTMLElement>(null);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", "light");
    getPrintable(choice)
      .then((d) => {
        document.title = d.filename; // the browser's suggested name for the PDF
        setDoc(d);
      })
      .catch((e) => setError(errorText(e)));
    // the choice comes from the page's address, which doesn't change
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!doc) return;
    const start = Date.now();
    let calm = 0; // checks in a row with everything loaded, so a map that starts late is waited for
    const t = setInterval(() => {
      calm = page.current && settled(page.current) ? calm + 1 : 0;
      if (calm >= 3 || Date.now() - start > PATIENCE) {
        clearInterval(t);
        window.print();
      }
    }, 300);
    return () => clearInterval(t);
  }, [doc]);

  return (
    <main className="print-page" ref={page}>
      <div className="print-bar no-print">
        <button className="btn primary small" onClick={() => window.print()} disabled={!doc}>
          Print or save as PDF
        </button>
        <span className="muted small">In the print dialog, choose “Save as PDF” to keep a copy.</span>
      </div>
      {error && <p className="error">{error}</p>}
      {!doc && !error && <p className="muted">Preparing the document…</p>}
      {doc && <Markdown text={doc.markdown} onPassage={() => {}} />}
    </main>
  );
}

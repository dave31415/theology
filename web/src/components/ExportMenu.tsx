// "Export" under an answer, beside "Create public link": the answer, or the whole conversation, as
// a Markdown file to download or as a PDF (the print page, PrintView, opened in a new tab so the
// conversation stays where it was). Built on the server from the conversation's transcript, with
// the version of the answer shown (Go deeper's when Extended is; the Regular one for Terse).
import { useRef } from "react";
import { exportUrl, printUrl, type ExportChoice } from "../api";

export function ExportMenu({
  conversation,
  question,
  extended,
  terse,
}: {
  conversation: string;
  question: string;
  extended: boolean;
  terse: boolean;
}) {
  const menu = useRef<HTMLDetailsElement>(null);
  const close = () => menu.current?.removeAttribute("open");
  const answer: ExportChoice = { conversation, question, extended };
  const whole: ExportChoice = { ...answer, whole: true };
  const items: [string, string, boolean][] = [
    ["This answer, as Markdown", exportUrl(answer), false],
    ["This answer, as PDF", printUrl(answer), true],
    ["The whole conversation, as Markdown", exportUrl(whole), false],
    ["The whole conversation, as PDF", printUrl(whole), true],
  ];
  return (
    <details className="export-menu" ref={menu}>
      <summary className="link-btn small">Export</summary>
      <ul role="menu">
        {items.map(([label, href, pdf]) => (
          <li key={label} role="none">
            <a
              role="menuitem"
              href={href}
              onClick={close}
              {...(pdf ? { target: "_blank", rel: "noreferrer" } : { download: "" })}
            >
              {label}
            </a>
          </li>
        ))}
        {terse && <li className="muted small export-note">The Regular version of this answer is exported.</li>}
      </ul>
    </details>
  );
}

// The side panel's "My journal": one of the reader's own entries, to read and change, or the list
// of those on a verse. What is typed is saved by the journal itself (journal.ts), so closing the
// panel loses nothing.
import { useEffect, useState } from "react";
import { journal, longDate, passageLabel, STANDARD_TEMPLATE, useJournal, withTemplate, type Entry } from "../journal";
import { errorText } from "../api";
import { JournalItem } from "./JournalView";

const STATUS = {
  saved: "Saved",
  waiting: "Saving…",
  failed: "Not saved yet: trying again",
  refused: "Not saved",
  blank: "",
};

export function JournalPanel({
  target,
  onOpen,
  onTitle,
  onClose,
}: {
  target: string; // an entry's ID, or "at:<key>": the entries beginning at a verse or on a chapter
  onOpen: (t: string) => void;
  onTitle: (t: string) => void;
  onClose: () => void;
}) {
  const { written, ready, error } = useJournal();
  const at = target.startsWith("at:") ? target.slice(3) : null;
  const entry = at ? undefined : journal.find(target);
  const [book, chapter, verse] = at?.split("|") ?? [];
  const place = at ? `${book} ${chapter}${verse ? `:${verse}` : ""}` : entry ? passageLabel(entry.passages) || "New entry" : "";
  useEffect(() => onTitle(place), [place, onTitle]);

  if (at) {
    const here = written.filter((e) =>
      e.passages.some((p) => p.book === book && p.chapter === +chapter && (verse ? p.first === +verse : p.first === null)),
    );
    return (
      <div className="panel-body">
        {here.length === 0 && <p className="muted">Nothing written here.</p>}
        <ul className="journal-list">
          {here.map((e) => (
            <JournalItem key={e.id} entry={e} query="" onOpen={onOpen} />
          ))}
        </ul>
      </div>
    );
  }
  if (!entry)
    return <p className="panel-body muted">{error ?? (ready ? "This entry was deleted." : "Loading…")}</p>;
  return <Editor key={target} entry={entry} moved={entry.id !== target} onOpen={onOpen} onClose={onClose} />;
}

function Editor({ entry, moved, onOpen, onClose }: { entry: Entry; moved: boolean; onOpen: (t: string) => void; onClose: () => void }) {
  const { status, why, template: own } = useJournal();
  const template = own ?? STANDARD_TEMPLATE;
  const [problem, setProblem] = useState<string | null>(null);
  const { id, text } = entry;
  const now = status[id] ?? "saved";
  useEffect(() => () => journal.leave(id), [id]);
  const label = passageLabel(entry.passages);

  const remove = async () => {
    if (text.trim() && !window.confirm("Delete this entry? This can't be undone.")) return;
    try {
      await journal.remove(id);
      onClose();
    } catch (e) {
      setProblem(`It wasn't deleted: ${errorText(e)}`);
    }
  };

  return (
    <div className="panel-body journal-editor">
      <div className="journal-editor-head">
        {label && (
          <button className="link-btn" onClick={() => onOpen(`read:${passageLabel(entry.passages.slice(0, 1))}`)} title="Open in the Bible reader">
            <strong>{label}</strong>
          </button>
        )}
        <span className="muted small">{longDate(entry.created)}</span>
      </div>
      {moved && (
        <p className="small" role="status">
          This entry was also changed somewhere else. Both are kept: this is the one you were writing, and the other is
          in My journal.
        </p>
      )}
      <textarea
        value={text}
        onChange={(e) => journal.write(id, e.target.value)}
        autoFocus={entry.revision === 0}
        aria-label={label ? `Your journal on ${label}` : "Your journal entry"}
        placeholder="Write here. Only you can see it in Theo."
      />
      <div className="journal-editor-foot">
        <span className={`small ${now === "failed" || now === "refused" ? "error" : "muted"}`} role="status">
          {STATUS[now]}
          {now === "refused" && why[id] && `: ${why[id]}`}
          {now === "blank" && entry.revision > 0 && "Empty: your last saved words are kept unless you delete the entry"}
        </span>
        {!text.includes(template.trim()) && (
          <button className="link-btn small" onClick={() => journal.write(id, withTemplate(text, template))} title="Change the template in My journal">
            Add my template
          </button>
        )}
        <button className="link-btn small" onClick={remove}>
          Delete
        </button>
      </div>
      {problem && <p className="error small">{problem}</p>}
    </div>
  );
}

import { useContext } from "react";
import { countItems, splitAnswer } from "../sections";
import { SourcesContext } from "../settings";
import { Markdown } from "./Markdown";

/** An answer as collapsible sections: the answer and Beyond your library open, Sources closed.
 *  An answer with neither extra section (e.g. a clarifying question) is shown plainly. */
export function AnswerView({ text, onPassage }: { text: string; onPassage: (id: string) => void }) {
  const s = splitAnswer(text);
  const sourcesMode = useContext(SourcesContext);
  const sectioned = Boolean(s.beyond || s.sources);
  return (
    <>
      {s.head && <Markdown text={s.head} onPassage={onPassage} />}
      {sectioned ? (
        <>
          {s.main && (
            <details className="section" open>
              <summary>Answer</summary>
              <Markdown text={s.main} onPassage={onPassage} />
            </details>
          )}
          {s.beyond && (
            <details className="section" open>
              <summary>Beyond your library</summary>
              <Markdown text={s.beyond} onPassage={onPassage} />
            </details>
          )}
          {s.sources && sourcesMode !== "hidden" && (
            <details className="section" open={sourcesMode === "expanded"}>
              <summary>
                Sources <span className="count">({countItems(s.sources)})</span>
              </summary>
              <Markdown text={s.sources} onPassage={onPassage} />
            </details>
          )}
        </>
      ) : (
        s.main && <Markdown text={s.main} onPassage={onPassage} />
      )}
      {s.tail && <Markdown text={s.tail} onPassage={onPassage} />}
    </>
  );
}

/** A saved conversation file: the title, then each turn (separated by ---) as an AnswerView. */
export function SavedConversation({ markdown, onPassage }: { markdown: string; onPassage: (id: string) => void }) {
  // conversation.render separates turns with "---", a blank line and a "## " heading; a rule
  // inside an answer is not a turn break.
  const [title, ...turns] = markdown.split(/\n---\n\n(?=## )/);
  return (
    <div className="md-saved">
      <Markdown text={title} onPassage={onPassage} />
      {turns.map((t, i) => (
        <div key={i} className="saved-turn">
          <AnswerView text={t.trim()} onPassage={onPassage} />
        </div>
      ))}
    </div>
  );
}

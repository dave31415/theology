import { useState, type ReactNode } from "react";

/** A section of the admin page: a heading (with a count, buttons on the right, and an ⓘ that shows
 *  what the section is for), then its contents. */
export function Section({
  id,
  title,
  badge,
  help,
  actions,
  children,
}: {
  id?: string;
  title: string;
  badge?: ReactNode;
  help?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
}) {
  const [showHelp, setShowHelp] = useState(false);
  return (
    <section className="admin-section" id={id}>
      <div className="admin-section-head">
        <h2>
          {title}
          {badge}
        </h2>
        {help && (
          <button
            className="admin-help-btn"
            aria-expanded={showHelp}
            aria-label={`About ${title}`}
            title={`About ${title}`}
            onClick={() => setShowHelp((x) => !x)}
          >
            ⓘ
          </button>
        )}
        {actions && <div className="admin-section-actions">{actions}</div>}
      </div>
      {help && showHelp && <p className="muted small admin-help">{help}</p>}
      {children}
    </section>
  );
}

/** "New" beside a row newer than the owner's last look at its section. */
export const New = ({ at, since }: { at: string; since: string | undefined }) =>
  since !== undefined && at > since ? <span className="chip new">New</span> : null;

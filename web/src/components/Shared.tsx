// On a public page (pictures.tsx) a picture has no side panel and no library behind it: what
// would open there is shown as plain text, and searches are left out.
import { createContext, useContext, type ReactNode } from "react";

export const Shared = createContext(false);

export const useShared = () => useContext(Shared);

/** A link-button that opens something in the side panel; on a public page, just its text. */
export function Opener({ onClick, title, children }: { onClick: () => void; title?: string; children: ReactNode }) {
  return useShared() ? (
    <span>{children}</span>
  ) : (
    <button className="link-btn" onClick={onClick} title={title}>
      {children}
    </button>
  );
}

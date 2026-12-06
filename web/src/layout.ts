// The desktop layout's two adjustable parts, remembered per browser (in localStorage, not with the
// account: the right widths depend on the screen): the side panel's width, set by dragging the line
// between it and the chat, and whether the left sidebar is collapsed to a narrow rail.

const PANEL_KEY = "theo.panelWidth";
const SIDEBAR_KEY = "theo.sidebarCollapsed";

export const PANEL_MIN = 300; // narrowest side panel, in px
export const CHAT_MIN = 360; // the chat never gets narrower than this when the panel is dragged

/** A dragged panel width kept between the limits: at least PANEL_MIN, and leaving the chat CHAT_MIN. */
export function clampPanel(width: number, appWidth: number, sideWidth: number): number {
  const max = Math.max(PANEL_MIN, appWidth - sideWidth - CHAT_MIN);
  return Math.round(Math.min(Math.max(width, PANEL_MIN), max));
}

/** The grid column for the panel: the chosen width, or the default share when none is chosen. Still
 * shrinks to leave the chat room if the window is made smaller after the width was chosen. */
export function panelColumn(width: number | null): string | undefined {
  if (width === null) return undefined;
  return `minmax(${PANEL_MIN}px, min(${width}px, calc(100% - var(--side) - ${CHAT_MIN}px)))`;
}

export function loadPanelWidth(): number | null {
  try {
    const n = Number(localStorage.getItem(PANEL_KEY));
    return Number.isFinite(n) && n >= PANEL_MIN ? n : null;
  } catch {
    return null;
  }
}

export function savePanelWidth(width: number | null): void {
  try {
    if (width === null) localStorage.removeItem(PANEL_KEY);
    else localStorage.setItem(PANEL_KEY, String(width));
  } catch {
    /* private mode: not remembered */
  }
}

export function loadSidebarCollapsed(): boolean {
  try {
    return localStorage.getItem(SIDEBAR_KEY) === "1";
  } catch {
    return false;
  }
}

export function saveSidebarCollapsed(collapsed: boolean): void {
  try {
    if (collapsed) localStorage.setItem(SIDEBAR_KEY, "1");
    else localStorage.removeItem(SIDEBAR_KEY);
  } catch {
    /* private mode: not remembered */
  }
}

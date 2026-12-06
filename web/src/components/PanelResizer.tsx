import { useRef } from "react";
import { clampPanel, panelColumn } from "../layout";

const STEP = 24; // px per arrow key press

/** The line between the chat and the side panel: drag it to change the panel's width, double-click it
 * to go back to the default, or focus it and use the arrow keys. While dragging, the width is set on
 * the page directly (not through React, so a long conversation doesn't re-render on every move);
 * onChange gets the final width when the drag ends. */
export function PanelResizer({ width, onChange }: { width: number | null; onChange: (w: number | null) => void }) {
  const handle = useRef<HTMLDivElement>(null);
  const dragged = useRef<number | null>(null);

  const measure = () => {
    const app = handle.current?.closest<HTMLElement>(".app");
    const main = app?.querySelector<HTMLElement>(".main");
    const panel = handle.current?.parentElement;
    if (!app || !main || !panel) return null;
    const a = app.getBoundingClientRect();
    return { app, right: a.right, appWidth: a.width, side: main.getBoundingClientRect().left - a.left, current: panel.getBoundingClientRect().width };
  };

  const onPointerDown = (e: React.PointerEvent) => {
    if (e.button !== 0) return;
    e.preventDefault();
    handle.current?.setPointerCapture(e.pointerId);
    document.body.classList.add("resizing");
    dragged.current = null;
  };
  const onPointerMove = (e: React.PointerEvent) => {
    if (!handle.current?.hasPointerCapture(e.pointerId)) return;
    const m = measure();
    if (!m) return;
    const w = clampPanel(m.right - e.clientX, m.appWidth, m.side);
    dragged.current = w;
    m.app.style.setProperty("--pane", panelColumn(w) ?? "");
  };
  const onPointerUp = (e: React.PointerEvent) => {
    if (!handle.current?.hasPointerCapture(e.pointerId)) return;
    handle.current.releasePointerCapture(e.pointerId);
    document.body.classList.remove("resizing");
    if (dragged.current !== null) onChange(dragged.current);
  };
  const onKeyDown = (e: React.KeyboardEvent) => {
    const m = measure();
    if (!m) return;
    const base = width ?? Math.round(m.current);
    if (e.key === "ArrowLeft") onChange(clampPanel(base + STEP, m.appWidth, m.side));
    else if (e.key === "ArrowRight") onChange(clampPanel(base - STEP, m.appWidth, m.side));
    else if (e.key === "Home" || e.key === "Escape") onChange(null);
    else return;
    e.preventDefault();
  };

  return (
    <div
      ref={handle}
      className="panel-resizer"
      role="separator"
      aria-orientation="vertical"
      aria-label="Resize the side panel (double-click to reset)"
      title="Drag to resize; double-click to reset"
      tabIndex={0}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={onPointerUp}
      onPointerCancel={onPointerUp}
      onDoubleClick={() => onChange(null)}
      onKeyDown={onKeyDown}
    />
  );
}

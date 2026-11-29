// Per-browser settings: display, and answer preferences. They move to the server with accounts.
import { createContext, useEffect, useState } from "react";

export type Theme = "system" | "light" | "dark";
export type FontSize = "small" | "medium" | "large";
export type Length = "terse" | "regular" | "extended";
export type SourcesMode = "collapsed" | "expanded" | "hidden";
/** Sent to the server when a chat starts (src/theo/prefs.py). */
export type AnswerPrefs = { length: Length; shelves: string[]; notes: string };
export type Settings = {
  theme: Theme;
  fontSize: FontSize;
  details: boolean;
  answer: AnswerPrefs;
  sources: SourcesMode; // display only; the agent always cites
};

const KEY = "theo.settings";
const DEFAULTS: Settings = {
  theme: "system",
  fontSize: "medium",
  details: false,
  answer: { length: "regular", shelves: [], notes: "" },
  sources: "collapsed",
};

/** How answers show their Sources section. */
export const SourcesContext = createContext<SourcesMode>("collapsed");

function load(): Settings {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return DEFAULTS;
    const saved = JSON.parse(raw);
    return { ...DEFAULTS, ...saved, answer: { ...DEFAULTS.answer, ...(saved.answer ?? {}) } };
  } catch {
    return DEFAULTS;
  }
}

export function useSettings(): [Settings, (s: Partial<Settings>) => void] {
  const [settings, setSettings] = useState<Settings>(load);
  useEffect(() => {
    const root = document.documentElement;
    if (settings.theme === "system") root.removeAttribute("data-theme");
    else root.setAttribute("data-theme", settings.theme);
    root.setAttribute("data-font", settings.fontSize);
    try {
      localStorage.setItem(KEY, JSON.stringify(settings));
    } catch {
      /* private window etc.: settings just aren't remembered */
    }
  }, [settings]);
  return [settings, (s) => setSettings((old) => ({ ...old, ...s }))];
}

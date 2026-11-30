// Per-browser settings: display, and answer preferences. They move to the server with accounts.
import { createContext, useEffect, useState } from "react";

export type Theme = "system" | "light" | "dark";
export type FontSize = "small" | "medium" | "large";
/** Which version of an answer is shown first. */
export type Length = "terse" | "regular";
export type SourcesMode = "collapsed" | "expanded" | "hidden";
/** Sent to the server when a chat starts (src/theo/prefs.py). */
export type AnswerPrefs = { shelves: string[]; notes: string };
export type Settings = {
  theme: Theme;
  fontSize: FontSize;
  details: boolean;
  answer: AnswerPrefs;
  length: Length; // display: the agent always writes the regular answer
  sources: SourcesMode; // display only; the agent always cites
};

const KEY = "theo.settings";
const DEFAULTS: Settings = {
  theme: "system",
  fontSize: "medium",
  details: false,
  answer: { shelves: [], notes: "" },
  length: "regular",
  sources: "collapsed",
};

/** How answers show their Sources section. */
export const SourcesContext = createContext<SourcesMode>("collapsed");

/** Settings as stored by any earlier version, with defaults for anything missing. */
export function fromStored(raw: string | null): Settings {
  if (!raw) return DEFAULTS;
  try {
    const saved = JSON.parse(raw);
    const { length: oldLength, ...answer } = saved.answer ?? {}; // length used to live in answer
    return {
      ...DEFAULTS,
      ...saved,
      answer: { ...DEFAULTS.answer, ...answer },
      length: saved.length ?? (oldLength === "terse" ? "terse" : "regular"),
    };
  } catch {
    return DEFAULTS;
  }
}

function load(): Settings {
  try {
    return fromStored(localStorage.getItem(KEY));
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

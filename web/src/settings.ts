// Per-browser display settings. Server-side preferences arrive with accounts (Phase B).
import { useEffect, useState } from "react";

export type Theme = "system" | "light" | "dark";
export type FontSize = "small" | "medium" | "large";
export type Settings = { theme: Theme; fontSize: FontSize; details: boolean };

const KEY = "theo.settings";
const DEFAULTS: Settings = { theme: "system", fontSize: "medium", details: false };

function load(): Settings {
  try {
    const raw = localStorage.getItem(KEY);
    return raw ? { ...DEFAULTS, ...JSON.parse(raw) } : DEFAULTS;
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

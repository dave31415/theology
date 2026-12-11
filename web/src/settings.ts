// Settings: display (theme, text size…) kept per browser; answer settings (Settings › Answers
// and About you) kept with the account (/api/prefs), so they follow the reader to any device and
// aren't shared by people using one browser.
import { createContext, useEffect, useState } from "react";
import { savePrefs, type AccountPrefs } from "./api";

export type Theme = "system" | "light" | "dark";
export type FontSize = "small" | "medium" | "large" | "xlarge";
/** Which version of an answer is shown first. */
export type Length = "terse" | "regular";
export type SourcesMode = "collapsed" | "expanded" | "hidden";
/** The Bible answers quote verses from, and the Bible reader opens in (study/reader.yaml bibles). */
export type Bible = "kjv" | "bsb";
export const BIBLES: { id: Bible; label: string; hint: string }[] = [
  { id: "kjv", label: "King James Version", hint: "The Bible of the older authors and the Westminster proof texts" },
  { id: "bsb", label: "Berean Standard Bible", hint: "Modern English" },
];
/** Favoured shelves and the reader's Bible (Settings › Answers). */
export type AnswerPrefs = { shelves: string[]; bible: Bible };

/** Who the reader is and what answers lean towards (Settings › About you, and the lens in
 *  Answers). Stored per browser; sent when a chat starts (chatPrefs). */
// "other" adds nothing to the prompt: answers are written as for the default reader
export type Audience = "" | "child" | "young" | "christian" | "student" | "pastor" | "exploring" | "other";
export type Lens = "reformed" | "own" | "balanced";
export type Profile = {
  audience: Audience;
  tradition: string; // a TRADITIONS id, or "" for not chosen
  lens: Lens;
};

export const AUDIENCES: { id: Exclude<Audience, "">; label: string }[] = [
  { id: "child", label: "A child, with a parent" },
  { id: "young", label: "A young person" },
  { id: "christian", label: "A Christian who wants to understand the faith better" },
  { id: "student", label: "A student of theology, or a serious reader" },
  { id: "pastor", label: "A pastor or teacher" },
  { id: "exploring", label: "Exploring, and not a Christian" },
  { id: "other", label: "Other" },
];

/** reformed: the library's own tradition, deep enough to lead answers. */
export const TRADITIONS: { id: string; label: string; reformed?: boolean }[] = [
  { id: "presbyterian", label: "Presbyterian or Reformed", reformed: true },
  { id: "reformed-baptist", label: "Reformed Baptist", reformed: true },
  { id: "baptist", label: "Baptist or evangelical" },
  { id: "anglican", label: "Anglican or Episcopal" },
  { id: "lutheran", label: "Lutheran" },
  { id: "methodist", label: "Methodist or Wesleyan" },
  { id: "pentecostal", label: "Pentecostal or charismatic" },
  { id: "catholic", label: "Roman Catholic" },
  { id: "orthodox", label: "Eastern Orthodox" },
  { id: "other", label: "Other" },
  { id: "non-christian", label: "Non-Christian" },
  { id: "none", label: "No church background" },
  { id: "unsure", label: "Not sure" },
  { id: "private", label: "Prefer not to say" },
];
/** Church backgrounds that aren't a tradition answers could centre on. */
export const NOT_A_TRADITION = ["other", "non-christian", "none", "unsure", "private"];
export type Settings = {
  theme: Theme;
  fontSize: FontSize;
  details: boolean;
  answer: AnswerPrefs;
  length: Length; // display: the agent always writes the regular answer
  sources: SourcesMode; // display only; the agent always cites
  terms: boolean; // underline words the glossary defines
  profile: Profile;
};

const KEY = "theo.settings";
/** What a new chat is started with (src/theo/prefs.py): favoured shelves and the reader's
 *  choices, which pick fixed wording for the prompt (study/reader.yaml). */
export type ChatPrefs = AnswerPrefs & Pick<Profile, "audience" | "tradition" | "lens">;
export function chatPrefs(s: Settings): ChatPrefs {
  const { audience, tradition, lens } = s.profile;
  return { ...s.answer, audience, tradition, lens };
}

export const DEFAULTS: Settings = {
  theme: "system",
  fontSize: "medium",
  details: false,
  answer: { shelves: [], bible: "kjv" },
  length: "regular",
  sources: "collapsed",
  terms: true,
  profile: { audience: "christian", tradition: "", lens: "reformed" },
};

/** How answers show their Sources section. */
export const SourcesContext = createContext<SourcesMode>("collapsed");
/** The Bible the reader opens chapters in. */
export const BibleContext = createContext<Bible>("kjv");

/** Settings as stored by any earlier version, with defaults for anything missing. */
export function fromStored(raw: string | null): Settings {
  if (!raw) return DEFAULTS;
  try {
    const saved = JSON.parse(raw);
    // length used to live in answer; free-text instructions (notes) are no longer kept or sent
    const { length: oldLength, notes: _notes, ...answer } = saved.answer ?? {};
    return {
      ...DEFAULTS,
      ...saved,
      answer: { ...DEFAULTS.answer, ...answer, bible: answer.bible === "bsb" ? "bsb" : "kjv" },
      // a blank audience was saved by the first Settings build, before it had a default
      profile: { ...DEFAULTS.profile, ...saved.profile, audience: saved.profile?.audience || DEFAULTS.profile.audience },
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

/** The settings kept in the browser; the rest belong to the account. */
const DISPLAY = ["theme", "fontSize", "details", "length", "sources", "terms"] as const;

/** This browser's display settings with the account's answer settings: the account's own if
 *  saved; else, for an account from before they moved to the server (adopt), what this browser
 *  had (an older version kept them here); else the defaults. */
export function withAccount(local: Settings, prefs: AccountPrefs | null | undefined, adopt: boolean): Settings {
  if (prefs) return fromStored(JSON.stringify({ ...local, answer: prefs.answer, profile: prefs.profile }));
  if (adopt) return local;
  return { ...local, answer: DEFAULTS.answer, profile: DEFAULTS.profile };
}

export function useSettings(account: {
  prefs?: AccountPrefs | null;
  adopt_browser?: boolean;
}): [Settings, (s: Partial<Settings>) => void] {
  const [settings, setSettings] = useState<Settings>(() =>
    withAccount(load(), account.prefs, !!account.adopt_browser),
  );
  useEffect(() => {
    // an account taking this browser's settings saves them to the account, once
    if (!account.prefs && account.adopt_browser) savePrefs({ answer: settings.answer, profile: settings.profile }).catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  useEffect(() => {
    const root = document.documentElement;
    if (settings.theme === "system") root.removeAttribute("data-theme");
    else root.setAttribute("data-theme", settings.theme);
    root.setAttribute("data-font", settings.fontSize);
    try {
      localStorage.setItem(KEY, JSON.stringify(Object.fromEntries(DISPLAY.map((k) => [k, settings[k]]))));
    } catch {
      /* private window etc.: display settings just aren't remembered */
    }
  }, [settings]);
  const update = (s: Partial<Settings>) =>
    setSettings((old) => {
      const next = { ...old, ...s };
      if (s.answer || s.profile) savePrefs({ answer: next.answer, profile: next.profile }).catch(() => {});
      return next;
    });
  return [settings, update];
}

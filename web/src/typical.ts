// How long answers usually take (from the server's record of recent answers), for the hint shown
// while Theo works. Fetched once per page load.
import { useEffect, useState } from "react";

export type Typical = { usual: number; long: number; answers: number };
export type TypicalTimes = { answer: Typical; deeper: Typical };

// Until the server answers (or if it can't): the same defaults the server starts from.
const DEFAULTS: TypicalTimes = {
  answer: { usual: 75, long: 180, answers: 0 },
  deeper: { usual: 150, long: 300, answers: 0 },
};

let cached: TypicalTimes | null = null;
let loading: Promise<TypicalTimes> | null = null;

export function useTypicalTimes(): TypicalTimes {
  const [t, setT] = useState<TypicalTimes>(cached ?? DEFAULTS);
  useEffect(() => {
    if (cached) return;
    loading ??= fetch("/api/typical-times")
      .then((r) => (r.ok ? r.json() : DEFAULTS))
      .catch(() => DEFAULTS)
      .then((d: TypicalTimes) => (cached = d));
    let live = true;
    loading.then((d) => live && setT(d));
    return () => {
      live = false;
    };
  }, []);
  return t;
}

/** "about 40 s", "about 1 min" */
export function about(seconds: number): string {
  if (seconds < 55) return `about ${Math.max(10, Math.round(seconds / 10) * 10)} s`;
  return `about ${Math.round(seconds / 60)} min`;
}

/** "up to 3 min" (rounded up) */
export function upTo(seconds: number): string {
  return seconds < 60 ? `up to ${Math.ceil(seconds / 10) * 10} s` : `up to ${Math.ceil(seconds / 60)} min`;
}

/** A clock: "0:42", "2:05". */
export function clock(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

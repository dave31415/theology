// Example questions on the welcome screen: three drawn at random from content.examples, leaving out
// the ones this browser has already asked (clicked, or typed word for word). When too few are left,
// the draw starts over. Remembered per browser, in localStorage.
import { content } from "./content";

const KEY = "theo.askedExamples";

function asked(): Set<string> {
  try {
    return new Set(JSON.parse(localStorage.getItem(KEY) ?? "[]"));
  } catch {
    return new Set();
  }
}

/** Remember that an example question was asked (any other question is ignored). */
export function noteAsked(question: string) {
  const q = question.trim();
  if (!content.examples.includes(q)) return;
  const done = asked();
  done.add(q);
  try {
    localStorage.setItem(KEY, JSON.stringify([...done]));
  } catch {
    /* private window: nothing is remembered */
  }
}

/** n questions from pool, preferring ones not in done; random order. */
export function pick(pool: string[], done: Set<string>, n = 3, random = Math.random): string[] {
  const shuffle = (xs: string[]) => {
    const a = [...xs];
    for (let i = a.length - 1; i > 0; i--) {
      const j = Math.floor(random() * (i + 1));
      [a[i], a[j]] = [a[j], a[i]];
    }
    return a;
  };
  const fresh = shuffle(pool.filter((q) => !done.has(q)));
  const used = shuffle(pool.filter((q) => done.has(q)));
  return [...fresh, ...used].slice(0, n);
}

/** Three examples for the welcome screen. Once every example has been asked, start the list over. */
export function pickExamples(n = 3): string[] {
  const done = asked();
  if (content.examples.every((q) => done.has(q))) {
    try {
      localStorage.removeItem(KEY);
    } catch {
      /* ignore */
    }
    return pick(content.examples, new Set(), n);
  }
  return pick(content.examples, done, n);
}

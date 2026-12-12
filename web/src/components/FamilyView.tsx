// A family tree drawn from a ```family block in an answer (familySpec.ts): small inside the
// answer (`compact`), full size in the side panel's Family section ("family:<block>").
// It is a family explorer: one person at the centre, their parents above, spouses beside them,
// children below (grouped by their other parent: Jacob's by Leah, Rachel, Bilhah and Zilpah) and
// siblings, full and half. Choosing anyone puts them at the centre; Back and the root's button
// retrace the way. Each link's ⓘ shows the evidence for it: the passages that state it, or else
// where Scripture names both, and any note on an inference or a disputed reading
// (data/genealogy.yaml). Beside each name, ↑ and ↓ count the person's known ancestors and
// descendants (st.index.people.lineage). "Open page" opens the person at the centre's page (PersonView). The
// people and links are Theographic's (st.index.people).
import { useEffect, useMemo, useRef, useState } from "react";
import { errorText, getFamily, searchPeople, type BiblePerson, type Family, type Relative } from "../api";
import { familyBlock, familyTitle, lineageText, parseFamilySpec } from "../familySpec";
import { Opener, useShared } from "./Shared";

type Rel = "parents" | "spouses" | "children" | "siblings";

/** The evidence being shown: which link, in words, and its relative. */
interface Shown {
  rel: Rel;
  who: Relative;
}

const akas = (p: BiblePerson, n = 4) =>
  p.aka
    .split(",")
    .map((a) => a.trim())
    .filter((a) => a && a.toLowerCase() !== p.name.toLowerCase())
    .slice(0, n);

function sentence(f: Family, s: Shown): string {
  const a = s.who.title;
  const b = f.title;
  if (s.rel === "parents") return `${a} is ${b}'s ${s.who.gender === "Female" ? "mother" : s.who.gender === "Male" ? "father" : "parent"}.`;
  if (s.rel === "children") return `${a} is ${b}'s ${s.who.gender === "Female" ? "daughter" : s.who.gender === "Male" ? "son" : "child"}.`;
  if (s.rel === "spouses") return `${a} and ${b}: wife or husband (Scripture's word may be wife or concubine).`;
  const kind = s.who.half === true ? "half-" : "";
  const word = s.who.gender === "Female" ? "sister" : s.who.gender === "Male" ? "brother" : "sibling";
  return `${a} is ${b}'s ${kind}${word}${s.who.half === null ? " (whether by both parents isn't known)" : ""}.`;
}

export default function FamilyView({
  source,
  compact = false,
  onOpen,
  onTitle,
}: {
  source: string; // the ```family block's text
  compact?: boolean; // the small tree inside an answer
  onOpen: (t: string) => void;
  onTitle?: (t: string) => void;
}) {
  const spec = useMemo(() => parseFamilySpec(source), [source]);
  const title = familyTitle(spec);
  const [current, setCurrent] = useState(spec.focus || spec.root);
  const [history, setHistory] = useState<string[]>([]);
  const [family, setFamily] = useState<Family | null>(null);
  const [rootId, setRootId] = useState(spec.root); // the root's ID, once a name is looked up
  const [error, setError] = useState<string | null>(null);
  const [shown, setShown] = useState<Shown | null>(null);
  const cache = useRef(new Map<string, Family>());
  const shared = useShared();

  useEffect(() => onTitle?.(title), [title, onTitle]);
  useEffect(() => {
    setCurrent(spec.focus || spec.root);
    setHistory([]);
  }, [spec.root, spec.focus]);

  useEffect(() => {
    let live = true;
    setError(null);
    setShown(null);
    if (!current) return;
    const have = cache.current.get(current);
    if (have) {
      setFamily(have);
      return;
    }
    // waiting a moment, as the block may still be arriving while the answer streams
    const t = setTimeout(() => {
      getFamily(current)
        .then((f) => {
          cache.current.set(current, f);
          cache.current.set(f.id, f);
          if (live) {
            setFamily(f);
            if (current === spec.root) setRootId(f.id);
          }
        })
        .catch((e) => live && setError(errorText(e)));
    }, 250);
    return () => {
      live = false;
      clearTimeout(t);
    };
  }, [current, spec.root]);

  const go = (id: string) => {
    if (!family || id === family.id) return;
    setHistory((h) => [...h, family.id]);
    setCurrent(id);
  };
  const back = () => {
    const prev = history[history.length - 1];
    if (prev === undefined) return;
    setHistory((h) => h.slice(0, -1));
    setCurrent(prev);
  };
  const openLarge = () => onOpen(`family:${familyBlock({ ...spec, root: rootId }, family?.id ?? rootId)}`);

  const chip = (rel: Rel, r: Relative, extra = "") => {
    const isShown = shown?.rel === rel && shown.who.id === r.id;
    const lineage = lineageText(r);
    const evidence = r.link.refs.length > 0 || r.link.note || (r.via?.length ?? 0) > 0;
    return (
      <li key={`${rel}:${r.id}`} className={`fam-chip ${r.gender.toLowerCase()} ${isShown ? "shown" : ""}`}>
        <button className="fam-name" onClick={() => go(r.id)} title={`Show ${r.title}'s family`}>
          {r.title}
        </button>
        {extra && <span className="fam-extra">{extra}</span>}
        {lineage.short && (
          <span className="fam-count" role="img" aria-label={lineage.words} title={lineage.words}>
            {lineage.short}
          </span>
        )}
        {evidence && (
          <button
            className={`fam-info ${r.link.note ? "has-note" : ""}`}
            aria-label={`How we know: ${r.title}`}
            aria-pressed={isShown}
            title={r.link.note ? "Evidence, and a note" : "Evidence"}
            onClick={() => setShown(isShown ? null : { rel, who: r })}
          >
            {r.link.note ? "ⓘ*" : "ⓘ"}
          </button>
        )}
      </li>
    );
  };

  const evidence = (rel: Rel) =>
    family &&
    shown?.rel === rel && (
      <div className="fam-evidence" role="note">
        <p>{sentence(family, shown)}</p>
        {shown.who.link.refs.length > 0 ? (
          <p>
            {shown.who.link.given ? "Stated in " : "Both are named in "}
            {shown.who.link.refs.map((ref, i) => (
              <span key={ref}>
                {i > 0 && "; "}
                <Opener onClick={() => onOpen(`bible:${ref.replace("–", "-")}`)}>{ref}</Opener>
              </span>
            ))}
            {!shown.who.link.given && <span className="muted"> (a guide to where it's said, not proof)</span>}.
          </p>
        ) : (
          shown.who.via &&
          shown.who.via.length > 0 && (
            <p>Through {shown.who.via.length > 1 ? "their parents" : "their parent"} {shown.who.via.map((v) => family.names[v] ?? v).join(" and ")}.</p>
          )
        )}
        {shown.who.link.note && <p className="fam-note">{shown.who.link.note}</p>}
      </div>
    );

  const groups = useMemo(() => {
    if (!family) return [];
    const order = [...family.spouses.map((s) => s.id)];
    const by = new Map<string, Relative[]>();
    for (const c of family.children) {
      const k = c.with ?? "";
      if (!by.has(k)) by.set(k, []);
      by.get(k)!.push(c);
      if (k && !order.includes(k)) order.push(k);
    }
    const keys = [...order.filter((k) => by.has(k)), ...(by.has("") ? [""] : [])];
    return keys.map((k) => ({ with: k, children: by.get(k)! }));
  }, [family]);

  const body = family && (
    <div className="fam">
      <nav className="fam-nav" aria-label="Family tree navigation">
        <button className="link-btn small" onClick={back} disabled={!history.length}>
          ← Back
        </button>
        {rootId && family.id !== rootId && (
          <button className="link-btn small" onClick={() => go(rootId)}>
            ⌂ {cache.current.get(rootId)?.title ?? "Start"}
          </button>
        )}
        {!compact && <PersonSearch onPick={go} />}
      </nav>

      {family.parents.length > 0 && (
        <section className="fam-row">
          <h4>Parents</h4>
          <ul>{family.parents.map((p) => chip("parents", p))}</ul>
          {evidence("parents")}
        </section>
      )}

      <section className="fam-centre">
        <div className={`fam-me ${family.gender.toLowerCase()}`}>
          <strong>{family.title}</strong>
          {akas(family).length > 0 && <span className="muted small"> also {akas(family).join(", ")}</span>}
          <span className="muted small"> · named in {family.verses} verse{family.verses === 1 ? "" : "s"}</span>
          {family.ancestors > 0 && <span className="muted small"> · ↑ {lineageText({ ...family, descendants: 0 }).words}</span>}
          {family.descendants > 0 && <span className="muted small"> · ↓ {lineageText({ ...family, ancestors: 0 }).words}</span>}{" "}
          {!shared && (
            <button className="link-btn small" onClick={() => onOpen(`person:${family.id}`)} title={`${family.title}'s page`}>
              Open page
            </button>
          )}
        </div>
        {family.spouses.length > 0 && (
          <>
            <h4>{family.spouses.length > 1 ? "Spouses" : "Spouse"}</h4>
            <ul>{family.spouses.map((s) => chip("spouses", s))}</ul>
            {evidence("spouses")}
          </>
        )}
      </section>

      {groups.length > 0 && (
        <section className="fam-row">
          <h4>Children</h4>
          {groups.map((g) => (
            <div key={g.with} className="fam-group">
              {groups.length > 1 && (
                <span className="fam-by muted small">
                  {g.with ? (
                    <>
                      by{" "}
                      <button className="link-btn" onClick={() => go(g.with)}>
                        {family.names[g.with] ?? g.with}
                      </button>
                    </>
                  ) : (
                    "other parent not named"
                  )}
                </span>
              )}
              <ul>{g.children.map((c) => chip("children", c))}</ul>
            </div>
          ))}
          {evidence("children")}
        </section>
      )}

      {family.siblings.length > 0 && (
        <section className="fam-row">
          <h4>Siblings</h4>
          <ul>{family.siblings.map((s) => chip("siblings", s, s.half === true ? "half" : ""))}</ul>
          {evidence("siblings")}
        </section>
      )}

      {!family.parents.length && !family.spouses.length && !family.children.length && !family.siblings.length && (
        <p className="muted small">Scripture names no family for {family.title}.</p>
      )}
    </div>
  );

  const status = (
    <>
      {error && <p className="error small">{error}</p>}
      {!family && !error && <p className="muted small">Finding the family…</p>}
    </>
  );

  if (compact)
    return (
      <figure className="map-card fam-card">
        <figcaption>
          <span className="map-card-title">{title}</span>
          <button className="link-btn small" onClick={openLarge} disabled={!family}>
            Larger family tree
          </button>
        </figcaption>
        {body}
        {status}
      </figure>
    );

  return (
    <div className="panel-body fam-view">
      {body}
      {status}
      {family && (
        <p className="muted small map-note">
          Choose anyone to see their family; ↑ and ↓ count the ancestors and descendants Scripture lets us trace; ⓘ shows where Scripture says so, and ⓘ* adds a note on an inference or a
          disputed reading. {family.credit}.
        </p>
      )}
    </div>
  );
}

/** Find someone by name or other name, to show their family. */
function PersonSearch({ onPick }: { onPick: (id: string) => void }) {
  if (useShared()) return null;                     // a public page can't look people up
  return <PersonSearchBox onPick={onPick} />;
}

function PersonSearchBox({ onPick }: { onPick: (id: string) => void }) {
  const [q, setQ] = useState("");
  const [found, setFound] = useState<BiblePerson[]>([]);
  useEffect(() => {
    if (q.trim().length < 2) {
      setFound([]);
      return;
    }
    let live = true;
    const t = setTimeout(() => {
      searchPeople(q.trim())
        .then((p) => live && setFound(p))
        .catch(() => {});
    }, 200);
    return () => {
      live = false;
      clearTimeout(t);
    };
  }, [q]);
  return (
    <div className="fam-search">
      <input
        type="search"
        placeholder="Find someone…"
        aria-label="Find someone in the Bible"
        value={q}
        onChange={(e) => setQ(e.target.value)}
        onKeyDown={(e) => e.key === "Escape" && setQ("")}
      />
      {found.length > 0 && (
        <ul className="fam-found">
          {found.map((p) => (
            <li key={p.id}>
              <button
                className="link-btn"
                onClick={() => {
                  onPick(p.id);
                  setQ("");
                }}
              >
                {p.title}
              </button>
              <span className="muted small">
                {akas(p, 2).length > 0 && ` also ${akas(p, 2).join(", ")}`} · {p.verses} verse{p.verses === 1 ? "" : "s"}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

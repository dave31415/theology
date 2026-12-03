// The map of the places named in a Bible passage, in the side panel's Map section ("map:<ref>"):
// - the base map is drawn from one file of Natural Earth coastlines, lakes and rivers
//   (public/maps/biblical-world.json), in the theme's colours, with no outside map service;
// - each place is where OpenBible.info's best-supported identification puts it. Certain places
//   are solid markers, probable ones lighter, and possible or uncertain ones hollow;
// - choosing a place shows its other proposed sites on the map, every verse naming it and its
//   Bible dictionary entries.
// Leaflet is loaded only with this component (SidePanel loads it lazily).
import type { Feature, FeatureCollection, Point } from "geojson";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useEffect, useRef, useState } from "react";
import { errorText, getPlace, getPlaces, type MapPlace, type PlaceDetail } from "../api";

let base: Promise<FeatureCollection> | null = null;
const baseMap = () => (base ??= fetch("/maps/biblical-world.json").then((r) => r.json()));

const shown = (p: { lon: number | null; lat: number | null }) => p.lon !== null && p.lat !== null;

/** Hide labels that would overlap one already placed; earlier labels (more important) win. */
function declutter(labels: HTMLElement[]) {
  const placed: DOMRect[] = [];
  for (const el of labels) {
    el.style.visibility = "";
    const r = el.getBoundingClientRect();
    const hit = placed.some((p) => r.left < p.right && r.right > p.left && r.top < p.bottom && r.bottom > p.top);
    if (hit) el.style.visibility = "hidden";
    else placed.push(r);
  }
}

export default function MapView({
  reference,
  onOpen,
  onTitle,
}: {
  reference: string;
  onOpen: (t: string) => void;
  onTitle: (t: string) => void;
}) {
  const box = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  const markers = useRef<Map<string, L.CircleMarker>>(new Map());
  const extra = useRef<L.LayerGroup | null>(null);
  const [places, setPlaces] = useState<MapPlace[] | null>(null);
  const [credit, setCredit] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [chosen, setChosen] = useState<string | null>(null);
  const [detail, setDetail] = useState<PlaceDetail | null>(null);

  useEffect(() => onTitle(reference), [reference, onTitle]);

  // the map itself, once
  useEffect(() => {
    if (!box.current) return;
    const m = L.map(box.current, { zoomSnap: 0.25, attributionControl: true, minZoom: 3, maxZoom: 13 });
    m.attributionControl.setPrefix(false);
    m.setView([32, 36], 5);
    map.current = m;
    baseMap()
      .then((fc) => {
        const layer = (name: string) => ({ ...fc, features: fc.features.filter((f: Feature) => f.properties?.layer === name) });
        L.geoJSON(layer("land"), { style: { className: "map-land" }, interactive: false }).addTo(m);
        L.geoJSON(layer("lake"), { style: { className: "map-lake" }, interactive: false }).addTo(m);
        L.geoJSON(layer("river"), { style: { className: "map-river" }, interactive: false }).addTo(m);
        for (const f of layer("sea").features) {
          const [lon, lat] = (f.geometry as Point).coordinates;
          L.marker([lat, lon], {
            interactive: false,
            icon: L.divIcon({ className: "map-sea-label", html: f.properties?.name ?? "", iconSize: [120, 16] }),
          }).addTo(m);
        }
        m.attributionControl.addAttribution("Base map: Natural Earth");
      })
      .catch(() => {});
    const ro = new ResizeObserver(() => m.invalidateSize());
    ro.observe(box.current);
    return () => {
      ro.disconnect();
      m.remove();
      map.current = null;
    };
  }, []);

  // the places in the passage
  useEffect(() => {
    let live = true;
    setPlaces(null);
    setError(null);
    setChosen(null);
    getPlaces(reference)
      .then((d) => {
        if (!live) return;
        setPlaces(d.places);
        setCredit(d.credit);
      })
      .catch((e) => live && setError(errorText(e)));
    return () => {
      live = false;
    };
  }, [reference]);

  // draw them
  useEffect(() => {
    const m = map.current;
    if (!m || !places) return;
    const group = L.layerGroup().addTo(m);
    markers.current = new Map();
    // the most-named places label first, so they keep their labels when crowded
    const order = [...places].filter(shown).sort((a, b) => b.here.length - a.here.length || b.verses - a.verses);
    for (const p of order) {
      const mk = L.circleMarker([p.lat!, p.lon!], {
        radius: p.kind === "region" ? 7 : 5,
        className: `map-place ${p.certainty.replace(" ", "-")} ${p.kind === "region" ? "region" : ""}`,
      })
        .bindTooltip(p.name, { permanent: true, direction: "right", className: "map-label", offset: [6, 0] })
        .on("click", () => setChosen(p.id))
        .addTo(group);
      markers.current.set(p.id, mk);
    }
    const tidy = () =>
      declutter(
        order
          .map((p) => markers.current.get(p.id)?.getTooltip()?.getElement())
          .filter((e): e is HTMLElement => !!e),
      );
    m.on("zoomend moveend", tidy);
    const pts = order.map((p) => L.latLng(p.lat!, p.lon!));
    m.invalidateSize(); // the panel may have just opened: fit to its real size
    if (pts.length) m.fitBounds(L.latLngBounds(pts), { padding: [28, 28], maxZoom: 9 });
    setTimeout(tidy, 0);
    m.attributionControl.addAttribution(credit);
    return () => {
      m.off("zoomend moveend", tidy);
      group.remove();
      m.attributionControl.removeAttribution(credit);
    };
  }, [places, credit]);

  // the chosen place: highlighted, its other proposed sites shown, its details below
  useEffect(() => {
    const m = map.current;
    extra.current?.remove();
    for (const [id, mk] of markers.current) {
      const el = mk.getElement();
      el?.classList.toggle("chosen", id === chosen);
      if (id === chosen) mk.bringToFront();
    }
    setDetail(null);
    if (!m || !chosen) return;
    let live = true;
    getPlace(chosen)
      .then((d) => {
        if (!live) return;
        setDetail(d);
        const g = L.layerGroup().addTo(m);
        for (const a of d.alternatives)
          L.circleMarker([a.lat, a.lon], { radius: 4, className: "map-place alternative" })
            .bindTooltip(`${d.name}? (${a.site})`, { direction: "right", className: "map-label alt", offset: [5, 0] })
            .addTo(g);
        extra.current = g;
        const mk = markers.current.get(chosen);
        if (mk) m.setView(mk.getLatLng(), Math.max(m.getZoom(), 9));
      })
      .catch(() => {});
    return () => {
      live = false;
    };
  }, [chosen]);

  const unshown = places?.filter((p) => !shown(p)) ?? [];
  return (
    <div className="panel-body map-view">
      <div className="map-box" ref={box} role="img" aria-label={`Map of the places named in ${reference}`} />
      {error && <p className="error">{error}</p>}
      {!places && !error && <p className="muted small">Finding the places…</p>}
      {places && places.length === 0 && <p className="muted">No places are named in {reference}.</p>}
      {detail && (
        <div className="place-detail">
          <h3>
            {detail.name} <span className="muted small">({detail.kind})</span>
            <button className="icon-btn" aria-label="Close" onClick={() => setChosen(null)}>
              ✕
            </button>
          </h3>
          <p className="small">{where(detail)}</p>
          {detail.alternatives.length > 0 && (
            <p className="small muted">
              Also proposed: {detail.alternatives.map((a) => `${a.site} (${a.certainty})`).join("; ")}.
            </p>
          )}
          {detail.dictionary.length > 0 && (
            <p className="small">
              In the dictionaries:{" "}
              {detail.dictionary.map((d, i) => (
                <span key={d.id}>
                  {i > 0 && ", "}
                  <button className="link-btn" onClick={() => onOpen(d.id)}>
                    {d.name}
                  </button>
                </span>
              ))}
            </p>
          )}
          <p className="small place-refs">
            Named in {detail.refs.length} verse{detail.refs.length === 1 ? "" : "s"}:{" "}
            {detail.refs.slice(0, 60).map((r, i) => (
              <span key={r}>
                {i > 0 && "; "}
                <button className="link-btn" onClick={() => onOpen(`bible:${r}`)}>
                  {r}
                </button>
              </span>
            ))}
            {detail.refs.length > 60 && ` … and ${detail.refs.length - 60} more`}
          </p>
        </div>
      )}
      {places && places.length > 0 && (
        <ul className="place-list">
          {places.map((p) => (
            <li key={p.id} className={p.id === chosen ? "chosen" : ""}>
              <button className="link-btn" onClick={() => setChosen(p.id === chosen ? null : p.id)}>
                <span className={`dot ${p.certainty.replace(" ", "-")}`} aria-hidden="true" />
                {p.name}
              </button>{" "}
              <span className="muted small">
                {p.certainty}
                {p.site && p.site !== p.name && p.lon !== null ? ` · at ${p.site}` : ""} · v.{" "}
                {p.here.map(([, v]) => v).join(", ")}
              </span>
            </li>
          ))}
        </ul>
      )}
      {unshown.length > 0 && (
        <p className="muted small">Not on the map (no agreed location): {unshown.map((p) => p.name).join(", ")}.</p>
      )}
      <p className="muted small map-note">
        Locations from OpenBible.info: each place is shown at its best-supported identification. Solid markers are
        certain, hollow ones possible or uncertain. Regions are shown at a single point, not as borders.
      </p>
    </div>
  );
}

function where(d: PlaceDetail): string {
  if (d.lon === null) return "No agreed location.";
  const site = d.site && d.site !== d.name ? `, at ${d.site}` : "";
  const what = d.kind === "region" ? ` Shown at one point in the region${site}; the map doesn't draw its borders.` : "";
  const c = { certain: "Location certain", probable: "Location probable", possible: "Location possible", uncertain: "Location uncertain", "not located": "" }[d.certainty];
  return what ? `${c}.${what}` : `${c}${site}.`;
}

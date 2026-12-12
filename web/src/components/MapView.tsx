// A map drawn from a ```map block in an answer (mapSpec.ts): small inside the answer (`compact`),
// full size in the side panel's Map section ("map:<block>").
// - the base map is Natural Earth's land coloured by elevation and climate, with shaded relief
//   (public/maps/biblical-relief.webp), under its coastlines, lakes and rivers
//   (public/maps/biblical-world.json), both built by scripts/basemap.py for the Bible lands
//   (BOUNDS), with no outside map service. It is drawn in the same bright colours in light and
//   dark themes: a lit picture in a dark app;
// - each place is where OpenBible.info's best-supported identification puts it. Certain places
//   are solid markers, probable ones lighter, and possible or uncertain ones hollow. A place the
//   block gives a symbol (`star:` …) is drawn with it instead of a dot, with a legend for meanings;
// - a route joins its places in order, an arrow on each leg showing the way it runs, and a slider
//   (RouteTrace) follows it: the way so far drawn solid, the places still ahead faded;
// - in the side panel, choosing a place shows its other proposed sites on the map and a short
//   summary, with "Open the place page" (PlaceView: its verses, dictionary entries and people).
// Leaflet is loaded only with this component (it is always loaded lazily).
import type { Feature, FeatureCollection, Point } from "geojson";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useEffect, useMemo, useRef, useState } from "react";
import { errorText, getPlace, getPlaces, type MapPlace, type PlaceDetail } from "../api";
import { mapTitle, parseMapSpec, symbolSvg, type MapSpec, type MapSymbol } from "../mapSpec";
import { along, heading, stopsOf, traceAt, type Spot } from "../routeTrace";
import RouteTrace from "./RouteTrace";
import { useShared } from "./Shared";

/** The area basemap.py builds the base map for: Spain to the Indus, Sheba to the Black Sea. */
const BOUNDS = L.latLngBounds([12, -10], [48, 70]);

let base: Promise<FeatureCollection> | null = null;
const baseMap = () => (base ??= fetch("/maps/biblical-world.json").then((r) => r.json()));

const shown = (p: { lon: number | null; lat: number | null }) => p.lon !== null && p.lat !== null;

const ARROW_AT = 0.6; // how far along its leg an arrow sits: past halfway, so there and back don't coincide
const ARROW_ROOM = 30; // pixels: a leg shorter than this on the screen has no room for its arrow

/** The place a block means by `want`: an ID, or a name. */
const finder = (places: MapPlace[]) => (want: string) =>
  places.find((p) => p.id === want) ?? places.find((p) => p.name.toLowerCase() === want.replace(/-/g, " ").toLowerCase());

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
  source,
  compact = false,
  onOpen,
  onTitle,
}: {
  source: string; // the ```map block's text
  compact?: boolean; // the small map inside an answer
  onOpen: (t: string) => void;
  onTitle?: (t: string) => void;
}) {
  const spec = useMemo(() => parseMapSpec(source), [source]);
  const title = mapTitle(spec);
  const box = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  const markers = useRef<Map<string, L.CircleMarker | L.Marker>>(new Map());
  const extra = useRef<L.LayerGroup | null>(null);
  const seaLabels = useRef<HTMLElement[]>([]); // sea names give way to place labels that overlap them
  const [places, setPlaces] = useState<MapPlace[] | null>(null);
  const [missing, setMissing] = useState<string[]>([]);
  const [credit, setCredit] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [chosen, setChosen] = useState<string | null>(null);
  const [detail, setDetail] = useState<PlaceDetail | null>(null);
  const [position, setPosition] = useState<number | null>(null); // along the routes; null: not being traced
  const arrows = useRef<L.Marker[]>([]); // by the stop each leads to
  const routeLines = useRef<L.Polyline[]>([]);
  const shared = useShared();
  const openLarge = () => onOpen(`map:${source}`);
  const openLargeRef = useRef(openLarge);
  openLargeRef.current = openLarge;

  useEffect(() => onTitle?.(title), [title, onTitle]);

  // the map itself, once
  useEffect(() => {
    if (!box.current) return;
    const m = L.map(box.current, {
      zoomSnap: 0.25,
      attributionControl: true,
      minZoom: 3,
      maxZoom: 13,
      scrollWheelZoom: !compact, // inside an answer, scrolling scrolls the answer
      maxBounds: BOUNDS.pad(0.05),
      maxBoundsViscosity: 0.8,
    });
    // the relief in a pane of its own, below the coastlines and places whenever it loads
    m.createPane("relief").style.zIndex = "350";
    L.imageOverlay("/maps/biblical-relief.webp", BOUNDS, { pane: "relief", interactive: false }).addTo(m);
    m.attributionControl.setPrefix(false);
    m.setView([32, 36], 5);
    map.current = m;
    baseMap()
      .then((fc) => {
        const layer = (name: string) => ({ ...fc, features: fc.features.filter((f: Feature) => f.properties?.layer === name) });
        L.geoJSON(layer("land"), { style: { className: "map-coast" }, interactive: false }).addTo(m);
        L.geoJSON(layer("lake"), { style: { className: "map-lake" }, interactive: false }).addTo(m);
        L.geoJSON(layer("river"), { style: { className: "map-river" }, interactive: false }).addTo(m);
        for (const f of layer("sea").features) {
          const [lon, lat] = (f.geometry as Point).coordinates;
          const mk = L.marker([lat, lon], {
            interactive: false,
            icon: L.divIcon({ className: "map-sea-label", html: `<span>${f.properties?.name ?? ""}</span>`, iconSize: [120, 16] }),
          }).addTo(m);
          const el = mk.getElement()?.firstElementChild; // the name itself, not its wider box
          if (el instanceof HTMLElement) seaLabels.current.push(el);
        }
        m.attributionControl.addAttribution("Base map and relief: Natural Earth");
      })
      .catch(() => {});
    const ro = new ResizeObserver(() => m.invalidateSize());
    ro.observe(box.current);
    return () => {
      ro.disconnect();
      seaLabels.current = [];
      m.remove();
      map.current = null;
    };
  }, [compact]);

  // the places (waiting a moment, as the block may still be arriving while the answer streams)
  const key = JSON.stringify([spec.places, spec.passage]);
  useEffect(() => {
    let live = true;
    setError(null);
    setChosen(null);
    if (!spec.places.length && !spec.passage) {
      setPlaces([]);
      return;
    }
    const t = setTimeout(() => {
      getPlaces(spec.places, spec.passage)
        .then((d) => {
          if (!live) return;
          setPlaces(d.places);
          setMissing(d.missing ?? []);
          setCredit(d.credit);
        })
        .catch((e) => live && setError(errorText(e)));
    }, 250);
    return () => {
      live = false;
      clearTimeout(t);
    };
  }, [key]);

  // draw them, and the routes
  const routesKey = JSON.stringify([spec.routes, spec.symbols]);
  const stops = useMemo(() => {
    const find = finder(places ?? []);
    return stopsOf(spec.routes.map((r) => r.map(find).filter((p): p is MapPlace & Spot => !!p && shown(p))));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [places, routesKey]);
  useEffect(() => setPosition(null), [stops]);
  useEffect(() => {
    const m = map.current;
    if (!m || !places) return;
    const group = L.layerGroup().addTo(m);
    markers.current = new Map();
    routeLines.current = [];
    arrows.current = [];
    const find = finder(places);
    for (const r of spec.routes) {
      const pts = r.map(find).filter((p): p is MapPlace => !!p && shown(p)).map((p) => L.latLng(p.lat!, p.lon!));
      if (pts.length > 1) routeLines.current.push(L.polyline(pts, { className: "map-route", interactive: false }).addTo(group));
    }
    const legs = stops.flatMap((to, i) => (to.fresh ? [] : [{ i, from: stops[i - 1], to }]));
    for (const { i, from, to } of legs)
      arrows.current[i] = L.marker(along(from, to, ARROW_AT), {
        interactive: false,
        keyboard: false,
        zIndexOffset: -1000, // below the symbols
        icon: L.divIcon({
          className: "map-arrow-icon",
          html: `<svg class="map-arrow" width="16" height="16" viewBox="-8 -8 16 16" aria-hidden="true"><path d="M6.5 0-5-5.5-2.5 0-5 5.5z" transform="rotate(${heading(from, to).toFixed(1)})"/></svg>`,
          iconSize: [16, 16],
        }),
      }).addTo(group);
    const fitArrows = () => {
      for (const { i, from, to } of legs) {
        const px = m.latLngToLayerPoint([from.lat, from.lon]).distanceTo(m.latLngToLayerPoint([to.lat, to.lon]));
        arrows.current[i].getElement()?.classList.toggle("no-room", px < ARROW_ROOM);
      }
    };
    // places the block names label first (they're the point), then the most-named ones
    const named = new Set(spec.places.map((w) => find(w)?.id));
    const symbols = symbolsById(spec, find);
    const order = [...places]
      .filter(shown)
      .sort((a, b) => +named.has(b.id) - +named.has(a.id) || b.here.length - a.here.length || b.verses - a.verses);
    for (const p of order) {
      const look = `map-place ${p.certainty.replace(" ", "-")} ${p.kind === "region" ? "region" : ""}`;
      const symbol = symbols.get(p.id);
      const size = compact ? 16 : 20;
      const mk = (
        symbol
          ? L.marker([p.lat!, p.lon!], {
              icon: L.divIcon({
                className: "map-symbol-icon",
                html: symbolSvg(symbol, size, `${look} map-symbol`),
                iconSize: [size, size],
                tooltipAnchor: [size / 2 - 4, 0],
              }),
              zIndexOffset: 500, // above the dots
            })
          : L.circleMarker([p.lat!, p.lon!], { radius: p.kind === "region" ? 7 : 5, className: look })
      )
        .bindTooltip(p.name, { permanent: true, direction: "right", className: "map-label", offset: [6, 0] })
        .on("click", () => (compact ? openLargeRef.current() : setChosen(p.id)))
        .addTo(group);
      markers.current.set(p.id, mk);
    }
    const tidy = () =>
      declutter([
        ...order
          .map((p) => markers.current.get(p.id)?.getTooltip()?.getElement())
          .filter((e): e is HTMLElement => !!e),
        ...seaLabels.current,
      ]);
    m.on("zoomend moveend", tidy);
    m.on("zoomend", fitArrows);
    const pts = order.map((p) => L.latLng(p.lat!, p.lon!));
    m.invalidateSize(); // the panel may have just opened: fit to its real size
    if (pts.length) m.fitBounds(L.latLngBounds(pts), { padding: [28, 28], maxZoom: 9 });
    setTimeout(tidy, 0);
    fitArrows();
    m.attributionControl.addAttribution(credit);
    return () => {
      m.off("zoomend moveend", tidy);
      m.off("zoomend", fitArrows);
      group.remove();
      m.attributionControl.removeAttribution(credit);
    };
  }, [places, credit, routesKey, stops, compact]);

  // tracing the routes: the way so far and the traveller, drawn once and moved as the slider moves
  const tracing = position !== null && stops.length > 1;
  const trail = useRef<{ line: L.Polyline; traveller: L.Marker } | null>(null);
  useEffect(() => {
    const m = map.current;
    if (!m || !tracing) return;
    const line = L.polyline([], { className: "map-route travelled", interactive: false }).addTo(m);
    line.bringToBack(); // below the places
    const traveller = L.marker([stops[0].lat, stops[0].lon], {
      interactive: false,
      keyboard: false,
      zIndexOffset: 2000,
      icon: L.divIcon({ className: "map-traveller", iconSize: [16, 16] }),
    }).addTo(m);
    trail.current = { line, traveller };
    return () => {
      line.remove();
      traveller.remove();
      trail.current = null;
    };
  }, [tracing, stops, compact]);
  useEffect(() => {
    const m = map.current;
    const t = tracing ? traceAt(stops, position) : null;
    const reached = new Set(stops.slice(0, t ? t.stop + 1 : stops.length).map((s) => s.id));
    for (const { id } of stops) {
      const mk = markers.current.get(id);
      mk?.getElement()?.classList.toggle("ahead", !reached.has(id));
      mk?.getTooltip()?.getElement()?.classList.toggle("ahead", !reached.has(id));
    }
    arrows.current.forEach((mk, i) => mk.getElement()?.classList.toggle("ahead", !!t && i > (t.next ?? t.stop)));
    for (const l of routeLines.current) l.getElement()?.classList.toggle("ahead", !!t);
    if (!m || !t || !trail.current) return;
    trail.current.line.setLatLngs(t.lines);
    trail.current.traveller.setLatLng(t.at);
    m.panInside(t.at, { padding: [30, 30], animate: false }); // zoomed in, the map follows
  }, [position, tracing, stops, places, credit, routesKey, compact]);

  // the chosen place: highlighted, its other proposed sites shown, its details below
  useEffect(() => {
    const m = map.current;
    extra.current?.remove();
    for (const [id, mk] of markers.current) {
      const el = mk.getElement();
      el?.classList.toggle("chosen", id === chosen);
      if (id === chosen) {
        if (mk instanceof L.CircleMarker) mk.bringToFront();
        else mk.setZIndexOffset(1000);
      } else if (mk instanceof L.Marker) mk.setZIndexOffset(500);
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
  const legend = spec.legend.length > 0 && (
    <ul className="map-legend">
      {spec.legend.map((e) => (
        <li key={`${e.symbol}:${e.label}`}>
          <span dangerouslySetInnerHTML={{ __html: symbolSvg(e.symbol, 14, "map-legend-symbol") }} />
          {e.label}
        </li>
      ))}
    </ul>
  );
  const listSymbols = places ? symbolsById(spec, finder(places)) : new Map<string, MapSymbol>();
  const trace = stops.length > 1 && <RouteTrace stops={stops} position={position} onMove={setPosition} />;
  const status = (
    <>
      {error && <p className="error small">{error}</p>}
      {!places && !error && <p className="muted small">Finding the places…</p>}
      {places && places.length === 0 && !error && <p className="muted small">No places to show.</p>}
    </>
  );

  if (compact)
    return (
      <figure className="map-card">
        <figcaption>
          <span className="map-card-title">{title}</span>
          <button className="link-btn small" onClick={openLarge}>
            Larger map and details
          </button>
        </figcaption>
        <div className="map-box" ref={box} role="img" aria-label={`Map: ${title}`} />
        {trace}
        {legend}
        {status}
      </figure>
    );

  return (
    <div className="panel-body map-view">
      <div className="map-box" ref={box} role="img" aria-label={`Map: ${title}`} />
      {trace}
      {legend}
      {status}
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
          <p className="small">
            Named in {detail.refs.length} verse{detail.refs.length === 1 ? "" : "s"}
            {detail.dictionary.length > 0 && `; in ${detail.dictionary.map((d) => d.name).join(", ")}`}.{" "}
            {!shared && (
              <button className="link-btn" onClick={() => onOpen(`place:${detail.id}`)}>
                Open the place page
              </button>
            )}
          </p>
        </div>
      )}
      {places && places.length > 0 && (
        <ul className="place-list">
          {places.map((p) => (
            <li key={p.id} className={p.id === chosen ? "chosen" : ""}>
              <button className="link-btn" onClick={() => setChosen(p.id === chosen ? null : p.id)}>
                {listSymbols.has(p.id) ? (
                  <span
                    className={`list-symbol ${p.certainty.replace(" ", "-")}`}
                    dangerouslySetInnerHTML={{ __html: symbolSvg(listSymbols.get(p.id)!, 12) }}
                  />
                ) : (
                  <span className={`dot ${p.certainty.replace(" ", "-")}`} aria-hidden="true" />
                )}
                {p.name}
              </button>{" "}
              <span className="muted small">
                {p.certainty}
                {p.site && p.site !== p.name && p.lon !== null ? ` · at ${p.site}` : ""}
                {p.here.length > 0 && ` · v. ${p.here.map(([, v]) => v).join(", ")}`}
              </span>
            </li>
          ))}
        </ul>
      )}
      {unshown.length > 0 && (
        <p className="muted small">Not on the map (no agreed location): {unshown.map((p) => p.name).join(", ")}.</p>
      )}
      {missing.length > 0 && <p className="muted small">Not found: {missing.join(", ")}.</p>}
      <p className="muted small map-note">
        Locations from OpenBible.info: each place is shown at its best-supported identification. Solid markers are
        certain, hollow ones possible or uncertain; a symbol in place of a dot follows the same rule. Regions are shown at a single point, not as borders.
      </p>
    </div>
  );
}

/** Each place's symbol, by place ID (the block may name a place by name). */
function symbolsById(spec: MapSpec, find: (want: string) => { id: string } | undefined): Map<string, MapSymbol> {
  const out = new Map<string, MapSymbol>();
  for (const [want, symbol] of Object.entries(spec.symbols)) {
    const id = find(want)?.id;
    if (id) out.set(id, symbol);
  }
  return out;
}

function where(d: PlaceDetail): string {
  if (d.lon === null) return "No agreed location.";
  const site = d.site && d.site !== d.name ? `, at ${d.site}` : "";
  const what = d.kind === "region" ? ` Shown at one point in the region${site}; the map doesn't draw its borders.` : "";
  const c = { certain: "Location certain", probable: "Location probable", possible: "Location possible", uncertain: "Location uncertain", "not located": "" }[d.certainty];
  return what ? `${c}.${what}` : `${c}${site}.`;
}

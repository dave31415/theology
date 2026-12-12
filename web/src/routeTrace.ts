// Tracing a map's routes (MapView, RouteTrace): the stops of all its routes in order on one
// slider, where the traveller is at any point of it, and the arrows showing which way each leg
// runs. A position is a number from 0 (the first stop) to the last stop's index: 2.5 is halfway
// from the third stop to the fourth. The slider and play go by distance on the map instead
// (distances, distanceAt, positionAt), so the traveller moves at one speed over long legs and short.

export interface Spot {
  id: string;
  name: string;
  lat: number;
  lon: number;
}

/** A stop; `fresh` starts another route somewhere else, so no line leads to it. */
export interface Stop extends Spot {
  fresh: boolean;
}

export type Point = [lat: number, lon: number];

export interface Trace {
  lines: Point[][]; // the way travelled so far, in unbroken pieces
  at: Point; // where the traveller is
  stop: number; // the last stop reached
  next: number | null; // the stop being travelled to, between stops
}

/** The stops of the routes, in the block's order. A route with fewer than two places on the map has
 *  no line, so it is left out; one that starts where the last ended carries on from it. */
export function stopsOf(routes: Spot[][]): Stop[] {
  const out: Stop[] = [];
  for (const route of routes) {
    const spots = route.filter((p, i) => i === 0 || p.id !== route[i - 1].id);
    if (spots.length < 2) continue;
    spots.forEach((p, i) => {
      if (i === 0 && out[out.length - 1]?.id === p.id) return;
      out.push({ id: p.id, name: p.name, lat: p.lat, lon: p.lon, fresh: i === 0 });
    });
  }
  return out;
}

const RAD = Math.PI / 180;
const mercator = (lat: number) => Math.log(Math.tan(Math.PI / 4 + (lat * RAD) / 2));
const latitude = (y: number) => (2 * Math.atan(Math.exp(y)) - Math.PI / 2) / RAD;

/** The point a fraction `f` along the line from a to b, as the map (Web Mercator) draws it. */
export function along(a: Spot, b: Spot, f: number): Point {
  const y = mercator(a.lat) + (mercator(b.lat) - mercator(a.lat)) * f;
  return [latitude(y), a.lon + (b.lon - a.lon) * f];
}

/** Which way the line from a to b runs on the map, in degrees clockwise from east. */
export function heading(a: Spot, b: Spot): number {
  return -Math.atan2(mercator(b.lat) - mercator(a.lat), (b.lon - a.lon) * RAD) / RAD;
}

/** How far along the routes each stop is, as the map draws them. Going from one route to another
 *  takes no distance: no line is drawn there. */
export function distances(stops: Stop[]): number[] {
  let d = 0;
  return stops.map((s, i) => {
    const from = stops[i - 1];
    if (from && !s.fresh) d += Math.hypot(mercator(s.lat) - mercator(from.lat), (s.lon - from.lon) * RAD);
    return d;
  });
}

/** The distance travelled at a position, given the stops' distances. */
export function distanceAt(dist: number[], position: number): number {
  const p = Math.max(0, Math.min(dist.length - 1, position));
  const i = Math.floor(p);
  return i === dist.length - 1 ? dist[i] : dist[i] + (dist[i + 1] - dist[i]) * (p - i);
}

/** The position at a distance travelled. Where one route ends and another starts, the new one's start. */
export function positionAt(dist: number[], distance: number): number {
  const end = dist.length - 1;
  if (distance >= dist[end]) return end;
  let i = 0;
  while (dist[i + 1] <= distance) i++;
  return i + Math.max(0, distance - dist[i]) / (dist[i + 1] - dist[i]);
}

/** How things stand at `position`. Going to a fresh route's start, the traveller waits at the stop
 *  before until it is reached. */
export function traceAt(stops: Stop[], position: number): Trace {
  const p = Math.max(0, Math.min(stops.length - 1, position));
  const stop = Math.floor(p);
  const lines: Point[][] = [];
  for (const s of stops.slice(0, stop + 1)) {
    if (s.fresh || !lines.length) lines.push([]);
    lines[lines.length - 1].push([s.lat, s.lon]);
  }
  const ahead = stops[stop + 1];
  if (p === stop || !ahead || ahead.fresh) return { lines, at: [stops[stop].lat, stops[stop].lon], stop, next: null };
  const at = along(stops[stop], ahead, p - stop);
  lines[lines.length - 1].push(at);
  return { lines, at, stop, next: stop + 1 };
}

/** The position in words: "Stop 3 of 10: Lystra", or "Derbe → Lystra" on the way. */
export function traceText(stops: Stop[], position: number): string {
  const t = traceAt(stops, position);
  return t.next === null
    ? `Stop ${t.stop + 1} of ${stops.length}: ${stops[t.stop].name}`
    : `${stops[t.stop].name} → ${stops[t.next].name}`;
}

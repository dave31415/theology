// The slider under a map with a route (MapView): drag it, or press play, to follow the journey from
// its first stop to its last, at one speed across the map (the slider is spaced by distance). The arrow keys go from stop to stop. Until it is used (`position`
// null) the map shows the whole route.
import { useEffect, useMemo, useRef, useState } from "react";
import { distanceAt, distances, positionAt, traceText, type Stop } from "../routeTrace";

// How long the whole journey plays: longer with more legs to follow, within reason.
const playMs = (legs: number) => Math.max(4000, Math.min(30_000, legs * 1200));
const SETTLE = 0.008; // of the slider's length: this near a stop, a drag settles on it

export default function RouteTrace({
  stops,
  position,
  onMove,
}: {
  stops: Stop[];
  position: number | null;
  onMove: (position: number) => void;
}) {
  const end = stops.length - 1;
  const dist = useMemo(() => distances(stops), [stops]);
  const total = dist[end];
  const [playing, setPlaying] = useState(false);
  const start = useRef(0);
  const move = useRef(onMove);
  move.current = onMove;

  useEffect(() => setPlaying(false), [stops]);
  useEffect(() => {
    if (!playing) return;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches; // stop to stop, no gliding
    const speed = total / playMs(end);
    const from = distanceAt(dist, start.current);
    let began: number | null = null;
    let frame = requestAnimationFrame(function tick(now) {
      began ??= now;
      const p = positionAt(dist, from + (now - began) * speed);
      move.current(still ? Math.floor(p) : p);
      if (p < end) frame = requestAnimationFrame(tick);
      else setPlaying(false);
    });
    return () => cancelAnimationFrame(frame);
  }, [playing, dist, total, end]);

  const play = () => {
    start.current = position === null || position >= end ? 0 : position;
    setPlaying(!playing);
  };
  const go = (p: number) => {
    setPlaying(false);
    onMove(Math.max(0, Math.min(end, p)));
  };
  const at = position ?? end;
  const text =
    position !== null
      ? traceText(stops, position)
      : stops.some((s, i) => i > 0 && s.fresh)
        ? `Trace the routes, one after another: ${stops.length} stops`
        : `Trace the route: ${stops[0].name} to ${stops[end].name}, ${stops.length} stops`;

  return (
    <div className="map-trace">
      <button className="map-trace-play" onClick={play} aria-label={playing ? "Pause" : "Play the route"} title={playing ? "Pause" : "Play the route"}>
        <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">
          <path d={playing ? "M2 1h3v10H2zM7 1h3v10H7z" : "M2 0.5 11 6 2 11.5z"} />
        </svg>
      </button>
      <input
        type="range"
        min={0}
        max={1}
        step="any"
        value={distanceAt(dist, at) / (total || 1)}
        aria-label="Trace the route"
        aria-valuetext={text}
        onChange={(e) => {
          // near a stop, settle on it, so its name is easy to land on
          const d = Number(e.target.value) * total;
          const p = positionAt(dist, d);
          const near = Math.round(p);
          go(Math.abs(dist[near] - d) < SETTLE * total ? near : p);
        }}
        onKeyDown={(e) => {
          const to = {
            ArrowRight: Math.floor(at) + 1,
            ArrowUp: Math.floor(at) + 1,
            ArrowLeft: Math.ceil(at) - 1,
            ArrowDown: Math.ceil(at) - 1,
          }[e.key];
          if (to === undefined) return;
          e.preventDefault();
          go(to);
        }}
      />
      <span className="map-trace-text small">{text}</span>
    </div>
  );
}

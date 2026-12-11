// A picture on a public page (theo.pictures; /pub/<key>/picture/<n>): one map, family tree or
// timeline from a shared answer, drawn in a frame by the app's own component. Its requests go to
// /api/public/<key>/…, which answers only what the page's pictures show; a search or a step
// further than that is refused, and the component says so. The frame tells the page its height.
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";
import "./pictures.css";
import MapView from "./components/MapView";
import FamilyView from "./components/FamilyView";
import TimelineView from "./components/TimelineView";
import { Shared } from "./components/Shared";
import { scoped } from "./scoped";

const el = document.getElementById("picture")!;
const { key = "", kind = "", source = "" } = el.dataset;


const fetchAll = window.fetch.bind(window);
window.fetch = (input: RequestInfo | URL, init?: RequestInit) =>
  fetchAll(typeof input === "string" ? scoped(input, key) : input, init);

const View = { map: MapView, family: FamilyView, timeline: TimelineView }[kind];
const nothing = () => {};

if (View) {
  createRoot(el).render(
    <StrictMode>
      <Shared.Provider value={true}>
        <View source={source} onOpen={nothing} />
      </Shared.Provider>
    </StrictMode>,
  );
  // the picture's own height: the document's would never be less than the frame's
  const tell = () => parent.postMessage({ theoPicture: kind, height: el.getBoundingClientRect().height }, location.origin);
  new ResizeObserver(tell).observe(el);
  tell();
}

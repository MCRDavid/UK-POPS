// The map on the home page (blueprint sections 6.2 and 7.2).
//
// The map is an extra: the page works without it, and the list of all spaces (its own
// page) holds the same spaces. Zoomed out, each space is a dot in its owner's colour;
// zoomed in, it is a symbol whose shape shows what keeps it open and whose colour and
// letter show the owner, and its name appears beside it (the key on the page explains
// them in words). Where a space's outline is known, its area or line is drawn in the
// owner's colour, dashed when it is not known to be open. Selecting any of them opens a
// card built with textContent, never HTML, and never a MapLibre popup. The filters decide
// which spaces the map shows (filters.js sends "spaces-filtered"), and the list beside the
// map follows the part of it on screen (this file sends "map-view" to results.js).
//
// MapLibre GL JS is served from this site (vendor/), never from a script host. The only
// outside host the map may contact is the one listed in assets/config.json ("origins"),
// which is OpenFreeMap on the live site and nothing at all in tests. Nothing is stored on
// the device: no cookies, no local or session storage, no IndexedDB, no Cache Storage and
// no service worker. The map's position lives in the page address after the #, and the
// selected space in ?space=. "Near me" asks the browser for the person's position; it stays
// in this page's memory.

import { loadIndex } from "./space-index.js";
import { distance, labels as spaceLabels, place } from "./space-label.js";

const STEP = 100; // pixels moved by each press of a pan button
const TOUCH = 14; // pixels around a tap or click that still count as on a space
const SAME_SPOT = 25; // metres within which spaces are offered together
const CLOSE_UP = 16; // zoom for one chosen space
const SYMBOL_ZOOM = 13.5; // dots become symbols
const NAME_ZOOM = 15; // names appear
const SHORT_WALK = 800; // metres
const ROUGH = 200; // metres: a position less certain than this gets a warning
const TOO_FAR = 80000; // metres: "Near me" does not move the map to a space beyond this
const PLACE = /^#(\d+(?:\.\d+)?)\/(-?\d+(?:\.\d+)?)\/(-?\d+(?:\.\d+)?)/;
const NOT_SHARED = "Your browser did not share where you are. Search for a postcode instead.";

const container = document.getElementById("map");
const card = document.getElementById("space-details");
const status = document.getElementById("map-status");
const buttons = Array.from(document.querySelectorAll("[data-map]"));
const root = new URL("../../", import.meta.url);
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

let map = null;
let words = null; // the labels in the index
let spaces = new Map(); // id: { ...facts, at: [longitude, latitude] }
let shown = null; // the ids the filters let through; null for every space
let selected = null;

function say(text, { quiet = false } = {}) {
  status.textContent = text;
  status.classList.remove("map-loading");
  status.classList.toggle("visually-hidden", quiet);
}

function fail(text) {
  say(text);
  container.closest(".explore-map").classList.add("no-map");
  // Without a map the list beside it shows every space that matches.
  document.dispatchEvent(new CustomEvent("map-view", { detail: { ids: null } }));
}

function setButtons(enabled) {
  for (const button of buttons) button.disabled = !enabled;
}

// Requests may go only to this site and the listed hosts. Anything else is sent to an
// address on this site that does not exist, so it never leaves.
function requestGuard(origins) {
  const allowed = new Set([window.location.origin, ...origins]);
  return (url) => {
    try {
      if (allowed.has(new URL(url, window.location.href).origin)) return { url };
    } catch {
      // not a web address
    }
    return { url: new URL("blocked-outside-request", window.location.href).href };
  };
}

function hasWebGL2() {
  try {
    return Boolean(document.createElement("canvas").getContext("webgl2"));
  } catch {
    return false;
  }
}

const readJson = async (url) => {
  const response = await fetch(new URL(url, window.location.href).href);
  if (!response.ok) throw new Error(`${url}: ${response.status}`);
  return response.json();
};

async function start() {
  if (!container) return;
  setButtons(false);
  if (!hasWebGL2()) {
    fail("The map cannot be shown because this browser does not support WebGL2.");
    return;
  }
  let config;
  let maplibre;
  let index;
  let osm;
  try {
    [config, index, osm, maplibre] = await Promise.all([
      readJson(container.dataset.config),
      loadIndex(container.dataset.index),
      readJson(container.dataset.osm),
      import("../../vendor/maplibre-gl/maplibre-gl.mjs"),
    ]);
  } catch {
    fail("The map could not be loaded.");
    return;
  }
  words = index.labels;
  const outlines = join(index.spaces, osm);
  const dark = window.matchMedia("(prefers-color-scheme: dark)").matches;
  const configBase = new URL(container.dataset.config, window.location.href);
  const chosen = new URLSearchParams(window.location.search).get("space");
  const placed = readPlace();

  try {
    map = new maplibre.Map({
      container,
      style: new URL(dark ? config.darkStyle : config.style, configBase).href,
      center: placed?.center ?? config.center,
      zoom: placed?.zoom ?? config.zoom,
      maxBounds: config.maxBounds,
      transformRequest: requestGuard(config.origins ?? []),
      attributionControl: { compact: false },
      dragRotate: false,
      pitchWithRotate: false,
      touchPitch: false,
      fadeDuration: reducedMotion ? 0 : 300,
      locale: {
        "Map.Title":
          "Map of the spaces. Its symbols cannot be reached by keyboard; the list beside it follows the map and has the same spaces.",
      },
    });
  } catch {
    fail("The map could not be started.");
    return;
  }

  const options = reducedMotion ? { animate: false } : {};
  const actions = {
    "zoom-in": () => map.zoomIn(options),
    "zoom-out": () => map.zoomOut(options),
    "pan-up": () => map.panBy([0, -STEP], options),
    "pan-down": () => map.panBy([0, STEP], options),
    "pan-left": () => map.panBy([-STEP, 0], options),
    "pan-right": () => map.panBy([STEP, 0], options),
    fit: () => fit(shown ?? [...spaces.keys()]),
    "near-me": nearMe,
  };
  for (const button of buttons) {
    button.addEventListener("click", () => actions[button.dataset.map]?.());
  }

  // The filters may finish before the map loads; keep the newest set of ids.
  document.addEventListener("spaces-filtered", (event) => {
    const { ids, all, searching, reason } = event.detail;
    shown = all ? null : ids;
    if (selected && shown && !shown.includes(selected)) closeCard();
    if (map.getLayer("spaces")) showOnly();
    follow(reason, { ids, all, searching, placed, chosen });
    sendView();
  });
  document.addEventListener("space-select", (event) => {
    goTo(event.detail.id);
    container.scrollIntoView({ block: "nearest", behavior: reducedMotion ? "auto" : "smooth" });
  });
  document.addEventListener("space-point-at", (event) => ring("pointed", event.detail.id));
  map.on("style.load", flatten);
  map.on("moveend", sendView);
  map.on("moveend", writePlace);
  window.addEventListener("hashchange", () => {
    const linked = readPlace();
    if (linked) map.jumpTo(linked);
  });
  map.on("resize", putAway);

  map.on("load", async () => {
    try {
      await loadMarkers(configBase);
      addOutlines(outlines, config.outlines, dark);
      addSpaces(config.outlines, dark);
    } catch {
      setButtons(true);
      say("The map loaded, but the spaces could not be drawn on it. Use the list instead.");
      return;
    }
    document.dispatchEvent(new CustomEvent("spaces-ask"));
    showOnly();
    writePlace();
    setButtons(true);
    say("Map loaded. The list beside it shows the spaces on screen.", { quiet: true });
    if (chosen && spaces.has(chosen)) goTo(chosen, { move: !placed, focus: false });
  });
  map.on("error", () => {
    if (!map.isStyleLoaded()) say("The background map could not be loaded.");
  });
  map.on("click", (event) => {
    const id = nearest(event.point);
    if (!id) {
      closeCard();
      return;
    }
    openCard(id);
    uncover(id);
  });
  map.on("mousemove", (event) => {
    container.classList.toggle("map-pointer", Boolean(nearest(event.point, 4)));
  });
}

// The light background map draws buildings standing up, with dark sides that lie over the
// squares and lanes between them. Draw them flat, which is also less work for a phone.
function flatten() {
  if (!map.getLayer("building-3d") || !map.getLayer("building")) return;
  map.setLayoutProperty("building-3d", "visibility", "none");
  map.setLayerZoomRange("building", map.getLayer("building").minzoom ?? 13, 24);
  map.setPaintProperty("building", "fill-color", "#e2ddd5");
  map.setPaintProperty("building", "fill-outline-color", "#bdb4a5");
}

// Our facts and the OpenStreetMap points and outlines are separate files under separate
// licences. They are joined here, by space id, in the browser only.
function join(list, osm) {
  const points = new Map();
  const shapes = [];
  for (const feature of osm.features) {
    const { id, kind } = feature.properties;
    if (kind === "point") points.set(id, feature.geometry.coordinates);
    if (kind === "outline") shapes.push([id, feature.geometry]);
  }
  for (const space of list) {
    const at = space.point ?? points.get(space.id);
    if (at) spaces.set(space.id, { ...space, at });
  }
  return shapes
    .filter(([id]) => spaces.has(id))
    .map(([id, geometry]) => ({ type: "Feature", geometry, properties: drawn(spaces.get(id)) }));
}

// What the layers need to know about a space.
function drawn(space) {
  // Open spaces are drawn last, so they lie on top of the others.
  const order = { open: 2, unknown: 1 }[space.status_group] ?? 0;
  const { id, name, marker, owner, open, status_group: group } = space;
  return { id, name, marker, owner, open, group, order };
}

async function loadMarkers(base) {
  const names = new Set([...spaces.values()].map((space) => space.marker));
  await Promise.all(
    [...names].map(async (name) => {
      const image = new Image(56, 56);
      image.src = new URL(`markers/${name}.svg`, base).href;
      await image.decode();
      map.addImage(name, image, { pixelRatio: 2 });
    }),
  );
}

function ownerColour(colours) {
  const match = ["match", ["get", "owner"]];
  for (const [group, value] of Object.entries(colours)) match.push(group, value);
  return [...match, colours.unknown];
}

function addSpaces(style, dark) {
  const colour = ownerColour(style.colours);
  const edge = dark ? ownerColour(style.darkColours) : colour;
  const paper = dark ? "#121518" : "#ffffff";
  const isOpen = ["get", "open"];
  map.addSource("spaces", {
    type: "geojson",
    data: {
      type: "FeatureCollection",
      features: [...spaces.values()].map((space) => ({
        type: "Feature",
        geometry: { type: "Point", coordinates: space.at },
        properties: drawn(space),
      })),
    },
  });
  // A ring round the space under the pointer or focus in the list, and the chosen one.
  for (const [id, width] of [["pointed", 3], ["selected", 5]]) {
    map.addLayer({
      id,
      type: "circle",
      source: "spaces",
      filter: ["==", ["get", "id"], ""],
      paint: {
        "circle-radius": ["interpolate", ["linear"], ["zoom"], 9, 10, SYMBOL_ZOOM, 17],
        "circle-color": "#ffd54a",
        "circle-opacity": 0.45,
        "circle-stroke-color": "#1b1f23",
        "circle-stroke-width": width / 2,
      },
    });
  }
  map.addLayer({
    id: "space-dots",
    type: "circle",
    source: "spaces",
    maxzoom: SYMBOL_ZOOM,
    layout: { "circle-sort-key": ["get", "order"] },
    paint: {
      "circle-radius": [
        "interpolate", ["linear"], ["zoom"],
        9, ["case", isOpen, 4.5, 3],
        SYMBOL_ZOOM, ["case", isOpen, 8.5, 6.5],
      ],
      // The three fills of the symbols: solid, pale and white.
      "circle-color": ["match", ["get", "group"], ["not_yet", "closed"], paper, colour],
      "circle-opacity": ["match", ["get", "group"], "unknown", 0.55, 1],
      "circle-stroke-color": ["case", isOpen, "#ffffff", edge],
      "circle-stroke-width": ["case", isOpen, 1.5, 1.8],
    },
  });
  map.addLayer({
    id: "spaces",
    type: "symbol",
    source: "spaces",
    minzoom: SYMBOL_ZOOM,
    layout: {
      "icon-image": ["get", "marker"],
      "icon-allow-overlap": true,
      "icon-ignore-placement": true,
      "symbol-sort-key": ["get", "order"],
    },
  });
  // Names need the background map's lettering, which the plain test map does not have.
  if (!map.getStyle().glyphs) return;
  map.addLayer({
    id: "space-names",
    type: "symbol",
    source: "spaces",
    minzoom: NAME_ZOOM,
    layout: {
      "text-field": ["get", "name"],
      "text-font": ["Noto Sans Regular"],
      "text-size": 13,
      "text-max-width": 11,
      "text-variable-anchor": ["left", "right", "top", "bottom"],
      "text-radial-offset": 1.2,
      "text-justify": "auto",
      "symbol-sort-key": ["-", 0, ["get", "order"]],
    },
    paint: {
      "text-color": dark ? "#ffffff" : "#1b1f23",
      "text-halo-color": paper,
      "text-halo-width": 2,
    },
  });
}

// Outlines lie under the symbols: a see-through fill for an area, a thick line for a
// route, both in the owner's colour, with a dashed edge unless the space is open.
function addOutlines(features, style, dark) {
  const colour = ownerColour(dark ? style.darkColours : style.colours);
  const area = ["match", ["geometry-type"], ["Polygon", "MultiPolygon"], true, false];
  const open = ["get", "open"];
  map.addSource("outlines", { type: "geojson", data: { type: "FeatureCollection", features } });
  const layer = (id, type, filter, paint) => {
    map.addLayer({ id, type, source: "outlines", filter, metadata: { filter }, paint });
  };
  const line = { "line-color": colour, "line-width": style.edgeWidth };
  const route = { ...line, "line-width": style.routeWidth, "line-opacity": 0.7 };
  const dashed = { "line-dasharray": [3, 2] };
  layer("outline-fill", "fill", area, { "fill-color": colour, "fill-opacity": style.fillOpacity });
  layer("outline-edge", "line", ["all", area, open], line);
  layer("outline-edge-dashed", "line", ["all", area, ["!", open]], { ...line, ...dashed });
  layer("outline-route", "line", ["all", ["!", area], open], route);
  layer("outline-route-dashed", "line", ["all", ["!", area], ["!", open]], {
    ...route,
    "line-dasharray": [1.5, 1],
  });
}

const POINT_LAYERS = ["space-dots", "spaces", "space-names"];
const OUTLINE_LAYERS = [
  "outline-fill",
  "outline-edge",
  "outline-edge-dashed",
  "outline-route",
  "outline-route-dashed",
];

function showOnly() {
  if (!map.getLayer("spaces")) return;
  const chosen = shown ? ["in", ["get", "id"], ["literal", shown]] : true;
  for (const id of [...POINT_LAYERS, ...OUTLINE_LAYERS].filter((each) => map.getLayer(each))) {
    const own = map.getLayer(id).metadata?.filter ?? true;
    map.setFilter(id, ["all", own, chosen]);
  }
}

// The space at a point on the screen: the nearest symbol within reach, or else the area
// or route under it.
function nearest(point, reach = TOUCH) {
  if (!map.getLayer("spaces")) return null;
  const box = [
    [point.x - reach, point.y - reach],
    [point.x + reach, point.y + reach],
  ];
  const near = (layers) =>
    map.queryRenderedFeatures(box, { layers: layers.filter((id) => map.getLayer(id)) });
  let best = null;
  let least = Infinity;
  for (const { properties } of near(["space-dots", "spaces"])) {
    const spot = map.project(spaces.get(properties.id).at);
    const away = Math.hypot(spot.x - point.x, spot.y - point.y);
    if (away < least) [best, least] = [properties.id, away];
  }
  if (best) return best;
  const under = map.queryRenderedFeatures(point, {
    layers: ["space-names", "outline-fill"].filter((id) => map.getLayer(id)),
  })[0];
  return under?.properties.id ?? near(OUTLINE_LAYERS.slice(3))[0]?.properties.id ?? null;
}

function metres(a, b) {
  const rad = Math.PI / 180;
  const x = (b[0] - a[0]) * rad * Math.cos(((a[1] + b[1]) / 2) * rad);
  return Math.hypot(x, (b[1] - a[1]) * rad) * 6371000;
}

const isShown = (id) => !shown || shown.includes(id);

// Tell the list which spaces are on screen, nearest the middle first.
function sendView() {
  if (!map) return;
  const bounds = map.getBounds();
  const { lng, lat } = map.getCenter();
  const from = here && bounds.contains(here) ? here : [lng, lat];
  const found = [...spaces.values()]
    .filter((space) => isShown(space.id) && bounds.contains(space.at))
    .map((space) => [space.id, metres(space.at, from)])
    .sort((a, b) => a[1] - b[1]);
  const detail = { ids: found.map(([id]) => id), away: from === here ? new Map(found) : null };
  document.dispatchEvent(new CustomEvent("map-view", { detail }));
}

function move(camera) {
  map.easeTo({ ...camera, duration: 600, animate: !reducedMotion });
}

// The smallest box that holds every point.
function around(points) {
  const across = points.map(([x]) => x);
  const up = points.map(([, y]) => y);
  return [
    [Math.min(...across), Math.min(...up)],
    [Math.max(...across), Math.max(...up)],
  ];
}

// Move the map so every given space is on it.
function fit(ids) {
  const places = ids.map((id) => spaces.get(id)?.at).filter(Boolean);
  if (!places.length) return;
  const camera = map.cameraForBounds(around(places), { padding: 48, maxZoom: CLOSE_UP });
  if (camera) move(camera);
}

// The map's position goes in the page address after the #, as zoom/latitude/longitude, so
// a link can be shared. After "Near me" it is left out, because it would say roughly where
// the person is.
function readPlace() {
  const [, zoom, lat, lng] = (PLACE.exec(window.location.hash) ?? []).map(Number);
  return Math.abs(lat) <= 90 && Math.abs(lng) <= 180 ? { zoom, center: [lng, lat] } : null;
}

function writePlace() {
  if (here) return;
  const { lng, lat } = map.getCenter();
  const zoom = Number(map.getZoom().toFixed(2));
  window.history.replaceState(null, "", `#${zoom}/${lat.toFixed(5)}/${lng.toFixed(5)}`);
}

// Ask the browser where the person is, only when they press "Near me". The position is
// used here, on their own device: it is not sent, stored or put in the page address.
let here = null;

function nearMe() {
  if (!navigator.geolocation) {
    say(NOT_SHARED);
    return;
  }
  say("Finding where you are...");
  navigator.geolocation.getCurrentPosition(({ coords }) => arrive(coords), () => say(NOT_SHARED), {
    enableHighAccuracy: true,
    timeout: 15000,
    maximumAge: 60000,
  });
}

function arrive({ longitude, latitude, accuracy }) {
  const at = [longitude, latitude];
  const near = [...spaces.values()]
    .filter((space) => isShown(space.id))
    .map((space) => ({ at: space.at, away: metres(space.at, at) }))
    .sort((a, b) => a.away - b.away);
  if (!near.length) {
    say("No spaces match your search and filters, so there are none to show near you.");
    return;
  }
  if (near[0].away > TOO_FAR) {
    say(`The nearest space is ${distance(near[0].away)} from you, so the map has not moved.`);
    return;
  }
  here = at;
  const { pathname, search } = window.location;
  window.history.replaceState(null, "", `${pathname}${search}`);
  showPerson();
  // The closest three, or up to twelve within about ten minutes' walk.
  const some = near.filter((space, order) => order < 3 || space.away < SHORT_WALK).slice(0, 12);
  move(map.cameraForBounds(around([at, ...some.map((space) => space.at)]), {
    padding: 60,
    maxZoom: CLOSE_UP,
  }));
  if (accuracy > ROUGH) {
    say(`Your device is only sure of your position to ${distance(accuracy)}, so distances are rough.`);
  } else say("The map shows where you are. The list has the nearest spaces first.", { quiet: true });
}

function showPerson() {
  const data = { type: "Feature", geometry: { type: "Point", coordinates: here }, properties: {} };
  if (map.getSource("person")) {
    map.getSource("person").setData(data);
    return;
  }
  map.addSource("person", { type: "geojson", data });
  const circle = (id, paint) => map.addLayer({ id, type: "circle", source: "person", paint });
  circle("person-halo", { "circle-radius": 24, "circle-color": "#0b57d0", "circle-opacity": 0.22 });
  circle("person", {
    "circle-radius": 8,
    "circle-color": "#0b57d0",
    "circle-stroke-color": "#ffffff",
    "circle-stroke-width": 3,
  });
  // The words, so that the dot is not taken for a space.
  if (!map.getStyle().glyphs) return;
  map.addLayer({
    id: "person-name",
    type: "symbol",
    source: "person",
    layout: {
      "text-field": "You",
      "text-font": ["Noto Sans Bold"],
      "text-size": 14,
      "text-anchor": "bottom",
      "text-offset": [0, -0.9],
      "text-allow-overlap": true,
      "text-ignore-placement": true,
    },
    paint: { "text-color": "#0b3d91", "text-halo-color": "#ffffff", "text-halo-width": 2.5 },
  });
}

let waiting = null;

// After a search or a change of filters, move the map to what it found: at once if none
// of it is on screen or the change was a search or an area, otherwise leave it alone.
function follow(reason, { ids, all, searching, placed, chosen }) {
  clearTimeout(waiting);
  if (reason === "start") {
    if (!all && !placed && !chosen) fit(ids);
    return;
  }
  if (all || !ids.length) return;
  const bounds = map.getBounds();
  const here = ids.filter((id) => spaces.has(id) && bounds.contains(spaces.get(id).at)).length;
  // While someone types, wait until they pause.
  if (searching) waiting = setTimeout(() => fit(ids), reason === "search" ? 500 : 0);
  else if (here < Math.min(3, ids.length)) fit(ids);
}

function ring(layer, id) {
  if (map?.getLayer(layer)) map.setFilter(layer, ["==", ["get", "id"], id ?? ""]);
}

function goTo(id, { move: moving = true, focus = true } = {}) {
  const space = spaces.get(id);
  if (!space) return;
  openCard(id, { focus });
  if (!moving) return;
  move({ center: space.at, zoom: Math.max(map.getZoom(), CLOSE_UP), offset: [0, -hidden() / 2] });
}

// How much of the map's height the card covers, when it leaves no room beside it.
function hidden() {
  const frame = container.getBoundingClientRect();
  const box = card.getBoundingClientRect();
  return box.width > frame.width * 0.6 ? frame.bottom - box.top : 0;
}

// Move the map just enough for a chosen space to show above the card.
function uncover(id) {
  const spot = map.project(spaces.get(id).at);
  const frame = container.getBoundingClientRect();
  const box = card.getBoundingClientRect();
  const right = box.right - frame.left;
  const top = box.top - frame.top;
  const over = spot.y + 24 - top;
  if (over > 0 && spot.x < right + 16) map.panBy([0, over], { animate: !reducedMotion });
}

function writeAddress(id) {
  const params = new URLSearchParams(window.location.search);
  if (id) params.set("space", id);
  else params.delete("space");
  // Keep the slash in an id readable; it is allowed in a query.
  const search = params.toString().replaceAll("%2F", "/");
  const { pathname, hash } = window.location;
  window.history.replaceState(null, "", `${pathname}${search ? `?${search}` : ""}${hash}`);
}

// A summary of one space in a card over the map. It is not modal, so the map and the
// page stay in use. Focus moves into it, Escape closes it, and focus then goes back.
let before = null;

function openCard(id, { focus = true } = {}) {
  const space = spaces.get(id);
  const part = (name) => document.getElementById(`space-details-${name}`);
  part("name").textContent = space.name;
  part("place").textContent = place(space, words);
  part("tags").replaceChildren(...spaceLabels(space, words));
  part("intro").textContent = space.intro;
  const missing = [];
  if (space.owner === "unknown") missing.push("who owns it");
  if (space.basis === "unknown") missing.push("what keeps it open");
  part("unknown").textContent = [
    missing.length ? `Not yet known: ${missing.join(" or ")}.` : "",
    space.where ?? "",
  ]
    .filter(Boolean)
    .join(" ");
  part("link").href = new URL(space.page, root).href;
  part("link").setAttribute("aria-label", `Full details of ${space.name}`);
  writeNeighbours(part("near"), space);
  if (!card.open) before = document.activeElement;
  if (!card.open && focus) card.show();
  else if (!card.open) card.setAttribute("open", "");
  card.scrollTop = 0;
  document.getElementById("map-key").open = false;
  putAway();
  selected = id;
  ring("selected", id);
  writeAddress(id);
}

// Spaces so close together that one symbol covers the others.
function writeNeighbours(box, space) {
  const near = [...spaces.values()].filter(
    (each) => each.id !== space.id && isShown(each.id) && metres(each.at, space.at) < SAME_SPOT,
  );
  box.hidden = !near.length;
  box.querySelector("ul").replaceChildren(
    ...near.map((each) => {
      const item = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      button.className = "button-link";
      button.textContent = each.name;
      button.addEventListener("click", () => {
        openCard(each.id);
        uncover(each.id);
        document.getElementById("space-details-close").focus();
      });
      item.append(button);
      return item;
    }),
  );
}

// On a small map the card can lie over the key or the zoom buttons. Those it touches are
// put away until it closes, so nothing is half covered.
function putAway() {
  const box = card.open ? card.getBoundingClientRect() : null;
  for (const control of container.parentElement.querySelectorAll(".map-key, .map-zoom, .map-here")) {
    control.classList.remove("covered");
    const own = control.getBoundingClientRect();
    const apart =
      !box || own.right < box.left || own.left > box.right || own.bottom < box.top || own.top > box.bottom;
    control.classList.toggle("covered", !apart);
  }
}

function closeCard() {
  if (!card.open) return;
  const inside = card.contains(document.activeElement);
  card.close();
  putAway();
  selected = null;
  ring("selected", null);
  writeAddress(null);
  // What had focus before may be gone by now, such as a search match that is put away.
  const back = before !== document.body && before?.checkVisibility?.() ? before : map.getCanvas();
  if (inside) back.focus({ preventScroll: true });
}

if (card) {
  document.getElementById("space-details-close").addEventListener("click", closeCard);
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && card.open) closeCard();
  });
}

start();

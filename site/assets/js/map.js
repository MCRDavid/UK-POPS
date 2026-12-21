// The map on the home page (blueprint sections 6.2 and 7.2).
//
// The map is an extra: the page works without it, and the list of all spaces (its own
// page) holds the same spaces. Each space is drawn as a symbol whose shape and colour show its access
// basis group, its colour and letter the owner (the key on the page explains them in
// words). Where a space's outline is known, its area is shaded in the owner's colour
// under the symbol, with a dashed edge when it is not open. Selecting either opens a
// dialog built with textContent, never HTML, and never a MapLibre popup. The
// filters decide which spaces the map shows (filters.js sends a "spaces-filtered" event).
//
// The map is an extra: the page works without it. MapLibre GL JS is served from this site
// (vendor/), never from a script host. The only outside host the map may contact is the
// one listed in assets/config.json ("origins"), which is OpenFreeMap on the live site and
// nothing at all in tests. Nothing is stored on the device: no cookies, no local or
// session storage, no IndexedDB, no Cache Storage and no service worker. The map's
// position lives in the page address after the #.

const STEP = 100; // pixels moved by each press of a pan button

const ANSWERS = { yes: "Yes", no: "No", unknown: "Not known" };

const container = document.getElementById("map");
const dialog = document.getElementById("space-details");
const status = document.getElementById("map-status");
const buttons = Array.from(document.querySelectorAll("[data-map]"));

function say(text) {
  status.textContent = text;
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

async function start() {
  setButtons(false);
  if (!container) return;
  if (!hasWebGL2()) {
    say("The map cannot be shown because this browser does not support WebGL2.");
    container.hidden = true;
    return;
  }
  let config;
  let maplibre;
  try {
    const response = await fetch(container.dataset.config);
    config = await response.json();
    maplibre = await import("../../vendor/maplibre-gl/maplibre-gl.mjs");
  } catch {
    say("The map could not be loaded.");
    container.hidden = true;
    return;
  }
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const dark = window.matchMedia("(prefers-color-scheme: dark)").matches;
  const configBase = new URL(container.dataset.config, window.location.href);
  const style = new URL(dark ? config.darkStyle : config.style, configBase).href;

  let map;
  try {
    map = new maplibre.Map({
      container,
      style,
      center: config.center,
      zoom: config.zoom,
      maxBounds: config.maxBounds,
      hash: true,
      transformRequest: requestGuard(config.origins ?? []),
      attributionControl: { compact: false },
      dragRotate: false,
      pitchWithRotate: false,
      touchPitch: false,
      fadeDuration: reducedMotion ? 0 : 300,
      locale: {
        "Map.Title":
          "Map of the spaces. Its symbols cannot be reached by keyboard; the list of all spaces has the same information.",
      },
    });
  } catch {
    say("The map could not be started.");
    container.hidden = true;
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
  };
  for (const button of buttons) {
    button.addEventListener("click", () => actions[button.dataset.map]?.());
  }

  // The filters may finish before the map loads; keep the newest set of ids.
  let shown = null;
  document.addEventListener("spaces-filtered", (event) => {
    shown = event.detail.ids;
    if (map.getLayer("spaces")) showOnly(map, shown);
  });

  map.on("load", async () => {
    try {
      const { points, outlines } = await loadData(container.dataset.spaces, container.dataset.osm);
      await addOutlines(map, outlines, config.outlines);
      await addSpaces(map, configBase, points, config.markers ?? []);
    } catch {
      setButtons(true);
      say("The map loaded, but the spaces could not be drawn on it. Use the list of all spaces instead.");
      return;
    }
    document.dispatchEvent(new CustomEvent("spaces-ask"));
    if (shown) showOnly(map, shown);
    setButtons(true);
    say("Map loaded. Its symbols and shaded areas match the list of all spaces.");
  });
  map.on("error", () => {
    if (!map.isStyleLoaded()) say("The background map could not be loaded.");
  });
  // A symbol sits above an area, so a click on both opens the symbol's space.
  map.on("click", (event) => {
    const layers = ["spaces", "outline-fill"].filter((id) => map.getLayer(id));
    const feature = map.queryRenderedFeatures(event.point, { layers })[0];
    if (feature) openDetails(feature.properties, configBase, map);
  });
  for (const layer of ["spaces", "outline-fill"]) {
    map.on("mouseenter", layer, () => container.classList.add("map-pointer"));
    map.on("mouseleave", layer, () => container.classList.remove("map-pointer"));
  }
}

async function loadMarker(map, base, name) {
  const image = new Image(56, 56);
  image.src = new URL(`markers/${name}.svg`, base).href;
  await image.decode();
  map.addImage(name, image, { pixelRatio: 2 });
}

// Our facts (spaces.geojson) and the OpenStreetMap points and outlines
// (osm-geometry.geojson) are separate downloads under separate licences. The map joins
// them by space id in the browser: a space placed from OpenStreetMap takes its point from
// the second file, and each outline takes the details of its space from the first.
async function loadData(spacesUrl, osmUrl) {
  const read = async (url) => {
    const response = await fetch(new URL(url, window.location.href).href);
    if (!response.ok) throw new Error(`${url}: ${response.status}`);
    return response.json();
  };
  const [facts, osm] = await Promise.all([read(spacesUrl), read(osmUrl)]);
  const byId = new Map(facts.features.map((feature) => [feature.properties.id, feature]));
  const osmPoints = new Map();
  const outlines = [];
  for (const feature of osm.features) {
    const space = byId.get(feature.properties.id);
    if (!space) continue;
    if (feature.properties.kind === "point") osmPoints.set(space.properties.id, feature.geometry);
    if (feature.properties.kind === "outline") {
      outlines.push({
        type: "Feature",
        geometry: feature.geometry,
        properties: { ...space.properties, outline_from: feature.properties.from },
      });
    }
  }
  const points = [];
  for (const feature of facts.features) {
    const geometry = feature.geometry ?? osmPoints.get(feature.properties.id);
    if (geometry) points.push({ type: "Feature", geometry, properties: feature.properties });
  }
  return {
    points: { type: "FeatureCollection", features: points },
    outlines: { type: "FeatureCollection", features: outlines },
  };
}

async function addSpaces(map, base, points, names) {
  await Promise.all(names.map((name) => loadMarker(map, base, name)));
  map.addSource("spaces", {
    type: "geojson",
    data: points,
    promoteId: "id",
  });
  map.addLayer({
    id: "spaces",
    type: "symbol",
    source: "spaces",
    layout: {
      "icon-image": ["get", "marker"],
      "icon-allow-overlap": true,
      "icon-ignore-placement": true,
    },
  });
}

// Outlines are drawn under the symbols: a see-through fill in the owner's colour and an
// edge, solid for open spaces and dashed for the rest.
async function addOutlines(map, outlines, style) {
  if (!style) return;
  const colour = ["match", ["get", "owner_group"]];
  for (const [group, value] of Object.entries(style.colours)) colour.push(group, value);
  colour.push(style.colours.unknown);
  map.addSource("outlines", {
    type: "geojson",
    data: outlines,
    promoteId: "id",
  });
  map.addLayer({
    id: "outline-fill",
    type: "fill",
    source: "outlines",
    paint: { "fill-color": colour, "fill-opacity": style.fillOpacity },
  });
  map.addLayer({
    id: "outline-edge",
    type: "line",
    source: "outlines",
    filter: ["==", ["get", "open"], true],
    paint: { "line-color": colour, "line-width": style.edgeWidth },
  });
  map.addLayer({
    id: "outline-edge-dashed",
    type: "line",
    source: "outlines",
    filter: ["!=", ["get", "open"], true],
    paint: { "line-color": colour, "line-width": style.edgeWidth, "line-dasharray": [3, 2] },
  });
}

function showOnly(map, ids) {
  const chosen = ["in", ["get", "id"], ["literal", ids]];
  map.setFilter("spaces", chosen);
  if (!map.getLayer("outline-fill")) return;
  map.setFilter("outline-fill", chosen);
  map.setFilter("outline-edge", ["all", chosen, ["==", ["get", "open"], true]]);
  map.setFilter("outline-edge-dashed", ["all", chosen, ["!=", ["get", "open"], true]]);
}

// A summary of one space in a modal dialog: the browser moves focus into it, makes the
// rest of the page inert and closes it on Escape. Focus then returns to the map.
function openDetails(properties, base, map) {
  if (!dialog) return;
  const text = (id, value) => {
    document.getElementById(id).textContent = value;
  };
  text("space-details-name", properties.name);
  text("space-details-basis", properties.access_basis_label);
  text("space-details-status", properties.status_label);
  text("space-details-owner", properties.owner_label);
  text("space-details-free", ANSWERS[properties.free_to_enter] ?? "Not known");
  const link = document.getElementById("space-details-link");
  link.href = new URL(`../${properties.page}`, base).href;
  link.textContent = `Read the full page about ${properties.name}`;
  dialog.showModal();
  dialog.addEventListener("close", () => map.getCanvas().focus(), { once: true });
}

if (dialog) {
  document.getElementById("space-details-close").addEventListener("click", () => dialog.close());
}

start();

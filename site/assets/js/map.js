// The map preview on the home page (blueprint task 3).
//
// The map is an extra: the page works without it. MapLibre GL JS is served from this site
// (vendor/), never from a script host. The only outside host the map may contact is the
// one listed in assets/config.json ("origins"), which is OpenFreeMap on the live site and
// nothing at all in tests. Nothing is stored on the device: no cookies, no local or
// session storage, no IndexedDB, no Cache Storage and no service worker. The map's
// position lives in the page address after the #.

const STEP = 100; // pixels moved by each press of a pan button

const container = document.getElementById("map");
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
        "Map.Title": "Map preview. It shows no spaces yet; use the buttons to zoom and move it.",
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
  map.on("load", () => {
    setButtons(true);
    say("Map preview loaded. It shows no spaces yet.");
  });
  map.on("error", () => {
    if (!map.isStyleLoaded()) say("The background map could not be loaded.");
  });
}

start();

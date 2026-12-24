// The list beside the map: the spaces on the part of the map now on screen, open ones
// first and then nearest the middle, or nearest the person after "Near me". It gives keyboard and screen reader users what the
// map's symbols give everyone else. filters.js says which spaces match, map.js which of
// those are on screen. The full list of every space has its own page.

import { loadIndex } from "./space-index.js";
import { distance, item } from "./space-label.js";

const PAGE = 12;
const list = document.getElementById("results");
const count = document.getElementById("results-count");
const more = document.getElementById("results-more");
const root = new URL("../../", import.meta.url);

let index = null;
let matching = null; // ids that match the filters, best first
let onScreen; // ids on the map; null when there is no map, undefined until it is known
let away = null; // metres from the person to each space, after "Near me"
let size = PAGE;
let drawn = "";

function rows() {
  const byId = new Map(index.spaces.map((space) => [space.id, space]));
  if (!onScreen) return matching.ids.map((id) => byId.get(id));
  const found = onScreen.map((id) => byId.get(id));
  if (matching.searching) {
    const rank = new Map(matching.ids.map((id, place) => [id, place]));
    return found.sort((a, b) => rank.get(a.id) - rank.get(b.id));
  }
  if (away) return found;
  // The sort is stable, so within each group the nearest stay first.
  return found.sort((a, b) => b.open - a.open);
}

function draw() {
  if (!index || !matching) return;
  // The page comes with the list for the map's first view. Keep it until the map answers.
  if (onScreen === undefined && matching.all && !drawn) return;
  const found = rows();
  const some = found.slice(0, size);
  const key = some.map((space) => space.id + (away?.get(space.id) ?? "")).join();
  if (key !== drawn) {
    drawn = key;
    list.replaceChildren(
      ...some.map((space) => {
        const row = item(space, index.labels, root);
        if (away) {
          const far = document.createElement("span");
          far.className = "space-meta";
          far.textContent = `${distance(away.get(space.id), "A")} from you`;
          if (space.rough) far.textContent += ", but we know only its general area";
          row.lastElementChild.append(far);
        }
        return row;
      }),
    );
  }
  const total = matching.ids.length;
  if (!total) count.textContent = "Nothing matches. Try fewer words or clear the filters.";
  else if (!onScreen) count.textContent = `${total} spaces match.`;
  else if (!found.length) count.textContent = `None in this part of the map; ${total} elsewhere.`;
  else {
    let order = away ? "Nearest to you first" : "Open ones first";
    if (matching.searching) order = "Best match first";
    count.textContent = `${found.length} on this part of the map. ${order}.`;
  }
  more.hidden = found.length <= size;
  more.textContent = `Show ${Math.min(PAGE, found.length - size)} more`;
}

document.addEventListener("spaces-filtered", (event) => {
  matching = event.detail;
  size = PAGE;
  // map.js answers with "map-view", unless there is no map.
  draw();
});
document.addEventListener("map-view", (event) => {
  onScreen = event.detail.ids;
  away = event.detail.away;
  size = PAGE;
  draw();
});

more.addEventListener("click", () => {
  const next = size;
  size += PAGE;
  draw();
  list.children[next]?.querySelector("a").focus();
});

// Show on the map which space a row is about.
function pointAt(event) {
  const row = event.target.closest?.(".space-item");
  const id = event.type === "mouseleave" || event.type === "focusout" ? null : row?.dataset.id;
  document.dispatchEvent(new CustomEvent("space-point-at", { detail: { id } }));
}
for (const type of ["mouseover", "mouseleave", "focusin", "focusout"]) {
  list.addEventListener(type, pointAt);
}

try {
  index = await loadIndex(document.getElementById("map").dataset.index);
  document.dispatchEvent(new CustomEvent("spaces-ask"));
  draw();
} catch {
  // the links to each area and to the full list stay
}

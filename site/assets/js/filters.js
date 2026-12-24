// Search and filters for the map page and the list of all spaces (blueprint section 6.3).
//
// Without JavaScript the form stays hidden and the full list shows. With it, each change
// applies the filters to assets/space-index.json. On the list page the items that do not
// match are hidden. On the map page a "spaces-filtered" event tells the map and the list
// beside it which spaces to show, and the best matches for a search are offered under the
// box. The filters live in the page address (?q=...&council=...&type=...&basis=...
// &level=...&status=...&owner=...&hours=...&has=...&free=yes&hide=customers_only), written with
// history.replaceState, so a filtered view can be shared, and the link to the other page
// keeps them. Nothing is stored on the device.

import { loadIndex, plain, score } from "./space-index.js";

const form = document.getElementById("filters");
const count = document.getElementById("filter-count");
const none = document.getElementById("no-matches");
const switcher = document.getElementById("filter-switch");
const toggle = document.getElementById("filter-toggle");
const panel = document.getElementById("filter-panel");
const done = document.getElementById("filter-done");
const active = document.getElementById("filter-active");
const clear = document.getElementById("filter-clear");
const suggestions = document.getElementById("search-matches");
const chipBox = document.getElementById("filter-chips");
const chips = Array.from(document.querySelectorAll(".chip[data-filter]"));
const SELECTS = ["status", "type", "council", "owner", "basis", "hours", "has", "level"];
const KEYS = ["q", ...SELECTS, "free", "hide"];
const SUGGESTIONS = 6;

let index = null;
let last = null;
let matching = []; // the spaces that match now, best first

// A filter the build left out (nothing to choose from) has no field in the form.
const field = (name) => form.elements[name];

function current() {
  const filter = { q: field("q").value.trim() };
  for (const name of SELECTS) filter[name] = field(name)?.value ?? "";
  filter.free = field("free")?.checked ?? false;
  filter.hide = field("hide")?.checked ?? false;
  return filter;
}

function fits(space, filter, except) {
  const wants = (name) => (name === except ? "" : filter[name]);
  const owner = wants("owner");
  const owners = index.sets.owner[owner] ?? [owner];
  if (owner && !owners.includes(space.owner)) return false;
  const basis = wants("basis");
  if (basis && space.basis !== basis && space.basis_group !== basis) return false;
  if (wants("status") && space.status_group !== filter.status) return false;
  if (wants("type") && space.type !== filter.type) return false;
  if (wants("council") && space.council !== filter.council) return false;
  if (wants("hours") && space.hours_kind !== filter.hours) return false;
  if (wants("has") && !space.has?.includes(filter.has)) return false;
  if (wants("level") && space.level !== filter.level) return false;
  if (filter.hide && space.basis === "customers_only") return false;
  if (filter.free && space.free !== "yes") return false;
  return true;
}

// The spaces that answer the search, best match first; every space when there is none.
function searched(filter) {
  const words = plain(filter.q).split(" ").filter(Boolean);
  if (!words.length) return index.spaces;
  return index.spaces
    .map((space) => [score(space, words, index.labels), space])
    .filter(([points]) => points > 0)
    .sort((a, b) => b[0] - a[0])
    .map(([, space]) => space);
}

function query(filter, start = new URLSearchParams()) {
  for (const key of KEYS) start.delete(key);
  if (filter.q) start.set("q", filter.q);
  for (const name of SELECTS) if (filter[name]) start.set(name, filter[name]);
  if (filter.free) start.set("free", "yes");
  if (filter.hide) start.set("hide", "customers_only");
  const text = start.toString();
  return text ? `?${text}` : "";
}

function writeAddress(filter) {
  const search = query(filter, new URLSearchParams(window.location.search));
  window.history.replaceState(null, "", `${window.location.pathname}${search}${window.location.hash}`);
}

// How many spaces each choice would show, given the search and the other filters.
function writeCounts(filter, found) {
  for (const name of SELECTS) {
    const select = field(name);
    if (!select) continue;
    const rest = found.filter((space) => fits(space, filter, name));
    for (const option of select.options) {
      option.dataset.label ??= option.textContent.trim();
      const total = option.value
        ? rest.filter((space) => fits(space, { [name]: option.value })).length
        : rest.length;
      option.textContent = `${option.dataset.label} (${total})`;
    }
    for (const chip of chips.filter((each) => each.dataset.filter === name)) {
      const on = filter[name] === chip.dataset.value;
      const total = rest.filter((space) => fits(space, { [name]: chip.dataset.value })).length;
      chip.setAttribute("aria-pressed", String(on));
      chip.querySelector("[data-count]").textContent = total;
    }
  }
}

// A choice made in the panel shows as an extra chip, so it is in sight and one tap
// removes it when the panel is closed.
function writeExtraChips(filter) {
  for (const extra of chipBox.querySelectorAll("[data-extra]")) extra.remove();
  for (const name of SELECTS) {
    if (!filter[name] || chips.some((c) => c.dataset.filter === name && c.dataset.value === filter[name])) {
      continue;
    }
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "chip";
    chip.dataset.extra = name;
    chip.setAttribute("aria-pressed", "true");
    chip.textContent = field(name).selectedOptions[0].dataset.label;
    chip.addEventListener("click", () => {
      field(name).value = "";
      apply("filter");
      toggle.focus();
    });
    chipBox.prepend(chip);
  }
}

function writeSummary(filter, shown) {
  const all = index.spaces.length;
  if (!shown.length) count.textContent = "No spaces match.";
  else if (shown.length === all) count.textContent = `All ${all} spaces`;
  else count.textContent = `${shown.length} of ${all} spaces`;
  done.textContent = shown.length ? `Show ${shown.length} spaces` : "Close the filters";
  const used = SELECTS.filter((name) => filter[name]).length + filter.free + filter.hide;
  active.replaceChildren();
  active.hidden = !used;
  if (used) {
    const word = document.createElement("span");
    word.className = "visually-hidden";
    word.textContent = " on";
    active.append(String(used), word);
  }
  clear.hidden = !used && !filter.q;
  if (none) none.hidden = shown.length > 0;
  if (switcher) switcher.href = `${switcher.dataset.base}${query(filter)}`;
}

// On the list page: hide the items that do not match, then any council left empty. The
// list keeps its order by area, so a search also puts copies of its best matches on top.
function writeList(shown, searching) {
  const ids = new Set(shown.map((space) => space.id));
  const best = document.getElementById("best");
  best.hidden = !searching || shown.length <= SUGGESTIONS;
  const copies = best.hidden ? [] : shown.slice(0, SUGGESTIONS);
  best.querySelector("ul").replaceChildren(
    ...copies.map(({ id }) => {
      const copy = document.querySelector(`.space-group [data-id="${CSS.escape(id)}"]`).cloneNode(true);
      copy.hidden = false;
      return copy;
    }),
  );
  for (const item of document.querySelectorAll(".space-group .space-item")) {
    item.hidden = !ids.has(item.dataset.id);
  }
  for (const group of document.querySelectorAll(".space-group")) {
    const left = group.querySelectorAll(".space-item:not([hidden])").length;
    group.hidden = !left;
    group.querySelector("[data-group-count]").textContent = left;
    const jump = document.querySelector(`.area-list a[href="#${group.id}"]`);
    if (!jump) continue;
    jump.closest("li").hidden = !left;
    jump.nextElementSibling.textContent = left;
  }
}

// On the map page, on small screens: the best matches as buttons under the search box.
function writeSuggestions(filter, shown) {
  if (!suggestions) return;
  suggestions.replaceChildren();
  suggestions.hidden = !filter.q || !shown.length || document.activeElement !== field("q");
  if (suggestions.hidden) return;
  for (const space of shown.slice(0, SUGGESTIONS)) {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    const name = document.createElement("strong");
    name.textContent = space.name;
    const area = document.createElement("span");
    area.className = "space-meta";
    area.textContent = index.labels.council[space.council];
    button.append(name, area);
    button.addEventListener("click", () => {
      suggestions.hidden = true;
      document.dispatchEvent(new CustomEvent("space-select", { detail: { id: space.id } }));
    });
    item.append(button);
    suggestions.append(item);
  }
}

function send(reason) {
  if (last) document.dispatchEvent(new CustomEvent("spaces-filtered", { detail: { ...last, reason } }));
}

function apply(reason) {
  if (!index) return; // start() applies what was chosen once the spaces are here
  const filter = current();
  const found = searched(filter);
  const shown = found.filter((space) => fits(space, filter));
  writeCounts(filter, found);
  writeExtraChips(filter);
  writeSummary(filter, shown);
  if (form.dataset.page === "list") writeList(shown, Boolean(filter.q));
  if (reason !== "start") writeAddress(filter);
  if (reason === "search") writeSuggestions(filter, shown);
  matching = shown;
  last = {
    ids: shown.map((space) => space.id),
    all: shown.length === index.spaces.length,
    searching: Boolean(filter.q),
  };
  send(reason);
}

function openPanel(open) {
  panel.hidden = !open;
  toggle.setAttribute("aria-expanded", String(open));
}

function readAddress() {
  const params = new URLSearchParams(window.location.search);
  // Keep anything typed while the page was loading.
  field("q").value ||= params.get("q") ?? "";
  for (const name of SELECTS) {
    const value = params.get(name);
    if (value && Array.from(field(name)?.options ?? []).some((option) => option.value === value)) {
      field(name).value = value;
    }
  }
  if (field("free")) field("free").checked = params.get("free") === "yes";
  if (field("hide")) field("hide").checked = params.get("hide") === "customers_only";
}

// The form works from the first moment: what is typed or chosen while the spaces load is
// applied when they arrive.
async function start() {
  if (!form) return;
  toggle.addEventListener("click", () => openPanel(panel.hidden));
  // On a phone the open panel fills the screen, so its last button goes to what was found.
  done.addEventListener("click", () => {
    openPanel(false);
    toggle.focus({ preventScroll: true });
    count.scrollIntoView({ block: "start" });
  });
  field("q").addEventListener("input", () => apply("search"));
  panel.addEventListener("change", () => apply("filter"));
  for (const chip of chips) {
    chip.addEventListener("click", () => {
      const select = field(chip.dataset.filter);
      select.value = select.value === chip.dataset.value ? "" : chip.dataset.value;
      apply("filter");
    });
  }
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (suggestions) suggestions.hidden = true;
    field("q").blur(); // puts a phone's keyboard away
    send("submit");
  });
  // The reset button clears the form first; apply once the fields are empty.
  form.addEventListener("reset", () => {
    field("q").focus();
    setTimeout(() => apply("clear"), 0);
  });
  if (suggestions) {
    field("q").addEventListener("focus", () => writeSuggestions(current(), matching));
    form.addEventListener("keydown", (event) => {
      if (event.key === "Escape") suggestions.hidden = true;
      const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
      if (!step || suggestions.hidden) return;
      const stops = [field("q"), ...suggestions.querySelectorAll("button")];
      const at = stops.indexOf(document.activeElement);
      if (at < 0) return;
      event.preventDefault();
      stops[Math.min(Math.max(at + step, 0), stops.length - 1)].focus();
    });
    // Away from the box and its matches, put them away; the wait lets a tap land first.
    form.addEventListener("focusout", () => {
      setTimeout(() => {
        const inside = document.activeElement === field("q") || suggestions.contains(document.activeElement);
        if (!inside) suggestions.hidden = true;
      }, 200);
    });
  }
  try {
    index = await loadIndex(form.dataset.index);
  } catch {
    form.hidden = true; // every space still shows
    return;
  }
  readAddress();
  apply("start");
}

// The map and the list beside it ask for the current choice when they are ready.
document.addEventListener("spaces-ask", () => send("start"));

start();

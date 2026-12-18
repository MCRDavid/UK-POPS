// Filters for the map page and the list of all spaces (blueprint section 6.3).
//
// Without JavaScript the full list shows and the filter form stays hidden. With it, the
// form appears and each change applies the filters. On the list page they hide the list
// items that do not match, reading each item's data- attributes. The map page has no
// list, so it reads the same facts from assets/space-filters.json (the form's
// data-index). The filters live in the page address (?q=...&council=...&basis=...
// &level=...&status=...&owner=...&free=yes&hide=customers_only), written with
// history.replaceState, so a filtered view can be shared, and the link to the other page
// keeps them. Nothing is stored on the device. After each change a "spaces-filtered"
// event tells the map which spaces to show.

const form = document.getElementById("filters");
const count = document.getElementById("filter-count");
const none = document.getElementById("no-matches");
const switcher = document.getElementById("filter-switch");
const SELECTS = ["council", "basis", "level", "status", "owner"];

// Each space: its id, the facts the filters test and, on the list page, its list item.
let spaces = Array.from(document.querySelectorAll(".space-item[data-id]")).map((element) => ({
  id: element.dataset.id,
  facts: element.dataset,
  element,
}));
let ready = false;

function current() {
  const filter = { q: form.elements.q.value.trim(), hide: form.elements.hide.checked };
  filter.free = form.elements.free.checked;
  for (const name of SELECTS) filter[name] = form.elements[name].value;
  return filter;
}

function matches(facts, filter) {
  const query = filter.q.toLowerCase();
  if (query && !facts.name.toLowerCase().includes(query)) return false;
  for (const name of SELECTS) {
    if (filter[name] && facts[name] !== filter[name]) return false;
  }
  if (filter.hide && facts.basis === "customers_only") return false;
  if (filter.free && facts.free !== "yes") return false;
  return true;
}

function query(filter) {
  const params = new URLSearchParams();
  if (filter.q) params.set("q", filter.q);
  for (const name of SELECTS) if (filter[name]) params.set(name, filter[name]);
  if (filter.free) params.set("free", "yes");
  if (filter.hide) params.set("hide", "customers_only");
  const text = params.toString();
  return text ? `?${text}` : "";
}

function writeAddress(filter) {
  const address = `${window.location.pathname}${query(filter)}${window.location.hash}`;
  window.history.replaceState(null, "", address);
}

let shown = null;

function apply({ write = true } = {}) {
  const filter = current();
  shown = [];
  for (const space of spaces) {
    const match = matches(space.facts, filter);
    if (space.element) space.element.hidden = !match;
    if (match) shown.push(space.id);
  }
  // On the list page, hide a council's heading and list when none of its spaces match.
  for (const list of document.querySelectorAll(".space-list")) {
    const empty = !list.querySelector(".space-item:not([hidden])");
    list.hidden = empty;
    const heading = list.previousElementSibling;
    if (heading && /^H[23]$/.test(heading.tagName)) heading.hidden = empty;
  }
  if (none) none.hidden = shown.length > 0;
  if (shown.length === spaces.length) count.textContent = `Showing all ${spaces.length} spaces.`;
  else if (shown.length === 0 && !none) count.textContent = "No spaces match these filters.";
  else count.textContent = `Showing ${shown.length} of ${spaces.length} spaces.`;
  if (switcher) switcher.href = `${switcher.dataset.base}${query(filter)}`;
  if (write) writeAddress(filter);
  document.dispatchEvent(new CustomEvent("spaces-filtered", { detail: { ids: shown } }));
}

function readAddress() {
  const params = new URLSearchParams(window.location.search);
  form.elements.q.value = params.get("q") ?? "";
  for (const name of SELECTS) {
    const select = form.elements[name];
    const value = params.get(name);
    if (value && Array.from(select.options).some((option) => option.value === value)) {
      select.value = value;
    }
  }
  form.elements.free.checked = params.get("free") === "yes";
  form.elements.hide.checked = params.get("hide") === "customers_only";
}

async function start() {
  if (!form) return;
  if (!spaces.length && form.dataset.index) {
    try {
      const response = await fetch(form.dataset.index);
      spaces = (await response.json()).map((facts) => ({ id: facts.id, facts }));
    } catch {
      return; // the form stays hidden; the map shows every space
    }
  }
  if (!spaces.length) return;
  readAddress();
  form.hidden = false;
  form.addEventListener("submit", (event) => event.preventDefault());
  form.addEventListener("input", () => apply());
  form.addEventListener("change", () => apply());
  // The reset button clears the form first; apply once the fields are empty.
  form.addEventListener("reset", () => setTimeout(() => apply(), 0));
  ready = true;
  apply({ write: false });
}

// The map asks for the current choice when it has loaded. Until the filters are ready
// it shows every space; they send their choice as soon as they are.
document.addEventListener("spaces-ask", () => {
  if (ready && shown) {
    document.dispatchEvent(new CustomEvent("spaces-filtered", { detail: { ids: shown } }));
  }
});

start();

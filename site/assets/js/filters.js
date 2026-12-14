// Filters for the list of spaces on the home page (blueprint section 6.3).
//
// Without JavaScript the full list shows and the filter form stays hidden. With it, the
// form appears and each change hides the list items that do not match. The filters live
// in the page address (?q=...&council=...&basis=...&level=...&status=...&owner=...&free=yes
// &hide=customers_only), written with history.replaceState, so a filtered view can be
// shared. Nothing is stored on the device. After each change a "spaces-filtered" event
// tells the map which spaces to show.

const form = document.getElementById("filters");
const items = Array.from(document.querySelectorAll(".space-item[data-id]"));
const count = document.getElementById("filter-count");
const none = document.getElementById("no-matches");
const SELECTS = ["council", "basis", "level", "status", "owner"];

function current() {
  const filter = { q: form.elements.q.value.trim(), hide: form.elements.hide.checked };
  filter.free = form.elements.free.checked;
  for (const name of SELECTS) filter[name] = form.elements[name].value;
  return filter;
}

function matches(item, filter) {
  const query = filter.q.toLowerCase();
  if (query && !item.dataset.name.toLowerCase().includes(query)) return false;
  for (const name of SELECTS) {
    if (filter[name] && item.dataset[name] !== filter[name]) return false;
  }
  if (filter.hide && item.dataset.basis === "customers_only") return false;
  if (filter.free && item.dataset.free !== "yes") return false;
  return true;
}

function writeAddress(filter) {
  const params = new URLSearchParams();
  if (filter.q) params.set("q", filter.q);
  for (const name of SELECTS) if (filter[name]) params.set(name, filter[name]);
  if (filter.free) params.set("free", "yes");
  if (filter.hide) params.set("hide", "customers_only");
  const query = params.toString();
  const address = `${window.location.pathname}${query ? `?${query}` : ""}${window.location.hash}`;
  window.history.replaceState(null, "", address);
}

function shownIds() {
  return items.filter((item) => !item.hidden).map((item) => item.dataset.id);
}

function apply({ write = true } = {}) {
  const filter = current();
  for (const item of items) item.hidden = !matches(item, filter);
  // Hide a council's heading and list when none of its spaces match.
  for (const list of document.querySelectorAll(".space-list")) {
    const empty = !list.querySelector(".space-item:not([hidden])");
    list.hidden = empty;
    const heading = list.previousElementSibling;
    if (heading && heading.tagName === "H3") heading.hidden = empty;
  }
  const shown = shownIds();
  none.hidden = shown.length > 0;
  count.textContent =
    shown.length === items.length
      ? `Showing all ${items.length} spaces.`
      : `Showing ${shown.length} of ${items.length} spaces.`;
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

if (form && items.length) {
  readAddress();
  form.hidden = false;
  form.addEventListener("submit", (event) => event.preventDefault());
  form.addEventListener("input", () => apply());
  form.addEventListener("change", () => apply());
  // The reset button clears the form first; apply once the fields are empty.
  form.addEventListener("reset", () => setTimeout(() => apply(), 0));
  apply({ write: false });
}

// The map asks for the current list when it has loaded.
document.addEventListener("spaces-ask", () => {
  document.dispatchEvent(new CustomEvent("spaces-filtered", { detail: { ids: shownIds() } }));
});

// Filters for the list of spaces on the home page (blueprint section 6.3).
//
// Without JavaScript the full list shows and the filter form stays hidden. With it, the
// form appears and each change hides the list items that do not match. The filters live
// in the page address (?q=...&council=...&basis=...&hide=customers_only), written with
// history.replaceState, so a filtered view can be shared. Nothing is stored on the device.
// After each change a "spaces-filtered" event tells the map which spaces to show.

const form = document.getElementById("filters");
const items = Array.from(document.querySelectorAll(".space-item"));
const count = document.getElementById("filter-count");

function current() {
  return {
    q: form.elements.q.value.trim().toLowerCase(),
    council: form.elements.council.value,
    basis: form.elements.basis.value,
    hide: form.elements.hide.checked,
  };
}

function matches(item, filter) {
  if (filter.q && !item.dataset.name.toLowerCase().includes(filter.q)) return false;
  if (filter.council && item.dataset.council !== filter.council) return false;
  if (filter.basis && item.dataset.basis !== filter.basis) return false;
  if (filter.hide && item.dataset.basis === "customers_only") return false;
  return true;
}

function writeAddress(filter) {
  const params = new URLSearchParams();
  if (filter.q) params.set("q", form.elements.q.value.trim());
  if (filter.council) params.set("council", filter.council);
  if (filter.basis) params.set("basis", filter.basis);
  if (filter.hide) params.set("hide", "customers_only");
  const query = params.toString();
  const address = `${window.location.pathname}${query ? `?${query}` : ""}${window.location.hash}`;
  window.history.replaceState(null, "", address);
}

function apply({ write = true } = {}) {
  const filter = current();
  const shown = [];
  for (const item of items) {
    const show = matches(item, filter);
    item.hidden = !show;
    if (show) shown.push(item.dataset.id);
  }
  // Hide a council's heading and list when none of its spaces match.
  for (const list of document.querySelectorAll(".space-list")) {
    const empty = !list.querySelector(".space-item:not([hidden])");
    list.hidden = empty;
    const heading = list.previousElementSibling;
    if (heading && heading.tagName === "H3") heading.hidden = empty;
  }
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
  const pick = (select, value) => {
    if (value && Array.from(select.options).some((option) => option.value === value)) {
      select.value = value;
    }
  };
  pick(form.elements.council, params.get("council"));
  pick(form.elements.basis, params.get("basis"));
  form.elements.hide.checked = params.get("hide") === "customers_only";
}

if (form && items.length) {
  readAddress();
  form.hidden = false;
  form.addEventListener("submit", (event) => event.preventDefault());
  form.addEventListener("input", () => apply());
  form.addEventListener("change", () => apply());
  apply({ write: false });
}

// The map asks for the current list when it has loaded.
document.addEventListener("spaces-ask", () => {
  const ids = items.filter((item) => !item.hidden).map((item) => item.dataset.id);
  document.dispatchEvent(new CustomEvent("spaces-filtered", { detail: { ids } }));
});

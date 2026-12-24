// One space as a list item, built with textContent, never HTML. The labels are the same
// as in the templates (macros.html.j2): in words, and only for what is known.

export function label(text, name) {
  const span = document.createElement("span");
  span.className = `tag tag-${name}`;
  span.textContent = text;
  return span;
}

export function labels(space, words) {
  const found = [label(words.status[space.status], `status-${space.status_group}`)];
  if (space.basis !== "unknown") found.push(label(words.basis[space.basis], space.basis_group));
  if (space.owner !== "unknown") found.push(label(words.owner[space.owner], `owner-${space.owner}`));
  return found;
}

export function place(space, words) {
  return `${words.type[space.type]}, ${words.council[space.council]}`;
}

// A distance in words: metres for a walk, miles beyond that, as on British signs.
export function distance(metres, first = "a") {
  const near = Math.max(50, Math.round(metres / 50) * 50);
  if (near < 1000) return `${first}bout ${near} metres`;
  const miles = metres / 1609.344;
  return `${first}bout ${miles < 10 ? miles.toFixed(1) : Math.round(miles)} miles`;
}

// base is the address of the assets folder's parent (the site's own root).
export function item(space, words, base) {
  const element = document.createElement("li");
  element.className = "space-item";
  element.dataset.id = space.id;
  const image = document.createElement("img");
  image.className = "marker";
  image.src = new URL(`assets/markers/${space.marker}.svg`, base).href;
  image.alt = "";
  image.width = 28;
  image.height = 28;
  const box = document.createElement("div");
  const link = document.createElement("a");
  link.href = new URL(space.page, base).href;
  link.textContent = space.name;
  const meta = document.createElement("span");
  meta.className = "space-meta";
  meta.textContent = place(space, words);
  const tags = document.createElement("span");
  tags.className = "tags";
  tags.append(meta, ...labels(space, words));
  box.append(link, tags);
  element.append(image, box);
  return element;
}

// Every space, read once from assets/space-index.json and shared by the search, the
// filters, the map and the lists. Nothing is stored on the device.
//
// The file holds our own facts only. Points and outlines from OpenStreetMap stay in
// data/osm-geometry.geojson, which has its own licence (map.js reads it).

const loads = new Map();

export function loadIndex(url) {
  const address = new URL(url, window.location.href).href;
  if (!loads.has(address)) {
    loads.set(
      address,
      fetch(address).then((response) => {
        if (!response.ok) throw new Error(`${address}: ${response.status}`);
        return response.json();
      }),
    );
  }
  return loads.get(address);
}

// Lower case, no accents, and every other sign as a space, so "St. Peter's" is found by
// "st peters" and by "peter".
export function plain(text) {
  return text
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/['\u2019]/g, "")
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

// How well a space answers a search: 0 for not at all, more for a better match. Every
// word must start a word somewhere: "bury" does not find "Newbury".
export function score(space, words, labels) {
  if (!words.length) return 1;
  space.words ??= {
    name: ` ${plain([space.name, ...space.also].join(" "))}`,
    place: ` ${plain([labels.council[space.council], labels.type[space.type], space.near ?? ""].join(" "))}`,
    text: ` ${plain(space.text)}`,
  };
  let total = 0;
  for (const word of words) {
    const start = ` ${word}`;
    if (space.words.name.startsWith(start)) total += 5;
    else if (space.words.name.includes(start)) total += 4;
    else if (space.words.place.includes(start)) total += 3;
    else if (space.words.text.includes(start)) total += 1;
    else return 0;
  }
  return total;
}

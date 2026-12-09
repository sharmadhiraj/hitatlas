const REF_WIDTH = 960;
const PADDING = 20;
const MAX_FEED_ITEMS = 40;
const TOP_COUNTRIES = 5;
const LAND_URL = "https://cdn.jsdelivr.net/npm/world-atlas@2.0.2/land-110m.json";

const isDemo =
  new URLSearchParams(location.search).has("demo") ||
  location.protocol === "file:" ||
  location.hostname.endsWith(".github.io");

const $ = (id) => document.getElementById(id);
const countryNames = new Intl.DisplayNames(["en"], { type: "region" });

const svg = d3.select("#map-svg").attr("preserveAspectRatio", "xMidYMid meet");
const landPath = svg.append("path").attr("class", "land");
const pingLayer = svg.append("g");
const scale = (REF_WIDTH - 2 * PADDING) / (2 * Math.PI);
const projection = d3.geoEquirectangular().scale(scale);
const toPath = d3.geoPath(projection);

function isLargeLandmass(polygon) {
  const lats = polygon.flatMap((ring) => ring.map(([, lat]) => lat));
  const lngs = polygon.flatMap((ring) => ring.map(([lng]) => lng));
  const isAntarctica = Math.max(...lats) < -60;
  const isAntimeridianSliver = Math.max(...lngs) >= 179.9 && lngs.length < 50;
  return !isAntarctica && !isAntimeridianSliver;
}

async function drawMap() {
  try {
    const topology = await d3.json(LAND_URL);
    const land = topojson.feature(topology, topology.objects.land).features[0];
    land.geometry.coordinates = land.geometry.coordinates.filter(isLargeLandmass);

    const [[, minLat], [, maxLat]] = d3.geoBounds(land);
    const top = -(maxLat * Math.PI) / 180;
    const bottom = -(minLat * Math.PI) / 180;
    projection.translate([REF_WIDTH / 2, PADDING - top * scale]);
    svg.attr("viewBox", `0 0 ${REF_WIDTH} ${(bottom - top) * scale + 2 * PADDING}`);
    landPath.attr("d", toPath(land));
  } catch {
    $("map-error").hidden = false;
  }
}

const stats = { hits: 0, visitors: new Set(), countries: new Map() };
const startedAt = performance.now();

function flag(code) {
  if (!/^[A-Z]{2}$/.test(code || "")) return "🌐";
  return String.fromCodePoint(...[...code].map((c) => 0x1f1e6 + c.charCodeAt(0) - 65));
}

function countryName(code) {
  try {
    return countryNames.of(code);
  } catch {
    return code;
  }
}

function formatPlace(hit) {
  return [hit.city, hit.country].filter(Boolean).join(", ") || "Unknown location";
}

function formatDuration(ms) {
  const s = Math.floor(ms / 1000);
  if (s >= 3600) return `${Math.floor(s / 3600)}h ${Math.floor((s % 3600) / 60)}m`;
  if (s >= 60) return `${Math.floor(s / 60)}m ${s % 60}s`;
  return `${s}s`;
}

function formatAgo(ms) {
  const s = Math.floor(ms / 1000);
  if (s < 5) return "now";
  if (s < 60) return `${s}s`;
  if (s < 3600) return `${Math.floor(s / 60)}m`;
  return `${Math.floor(s / 3600)}h`;
}

function renderStats() {
  $("stat-hits").textContent = stats.hits.toLocaleString();
  $("stat-visitors").textContent = stats.visitors.size.toLocaleString();
  $("stat-countries").textContent = stats.countries.size.toLocaleString();
  $("uptime").textContent = `Live for ${formatDuration(performance.now() - startedAt)}`;
}

function renderTopCountries() {
  const top = [...stats.countries].sort((a, b) => b[1] - a[1]).slice(0, TOP_COUNTRIES);
  const max = top.length ? top[0][1] : 1;
  $("top-list").replaceChildren(
    ...top.map(([code, count]) => {
      const row = document.createElement("li");
      row.style.setProperty("--share", `${(count / max) * 100}%`);
      row.innerHTML = "<span class='name'></span><span class='count'></span>";
      row.firstChild.textContent = `${flag(code)} ${countryName(code)}`;
      row.lastChild.textContent = count.toLocaleString();
      return row;
    }),
  );
}

function addFeedItem(hit, at) {
  const item = document.createElement("li");
  item.dataset.at = at;
  item.innerHTML = "<span class='place'></span><span class='meta'></span><time></time>";
  item.children[0].textContent = `${flag(hit.country)} ${formatPlace(hit)}`;
  item.children[1].textContent = hit.ip || "";
  item.children[2].textContent = formatAgo(Date.now() - at);
  $("feed-list").prepend(item);
  $("feed-empty").hidden = true;
  while ($("feed-list").children.length > MAX_FEED_ITEMS) $("feed-list").lastChild.remove();
}

function refreshFeedTimes() {
  for (const item of $("feed-list").children) {
    item.lastChild.textContent = formatAgo(Date.now() - Number(item.dataset.at));
  }
}

function pingMap(hit) {
  const point = projection([hit.lng, hit.lat]);
  if (!point) return;
  const group = pingLayer.append("g").attr("transform", `translate(${point})`);
  group.append("title").text(`${formatPlace(hit)}${hit.ip ? `\n${hit.ip}` : ""}`);
  group.append("circle").attr("class", "ripple").attr("r", 4);
  group.append("circle").attr("class", "dot").attr("r", 2.5);
  setTimeout(() => group.remove(), 2600);
}

function handleHit(hit, { replay = false, at = Date.now() } = {}) {
  stats.hits += 1;
  stats.visitors.add(hit.id || hit.ip);
  if (hit.country) stats.countries.set(hit.country, (stats.countries.get(hit.country) || 0) + 1);
  renderStats();
  renderTopCountries();
  if (!replay) pingMap(hit);
  addFeedItem(hit, at);
}

function setStatus(label, state) {
  $("status").textContent = label;
  $("status").dataset.state = state;
}

let historyLoaded = false;

function connect() {
  const source = new EventSource("events");
  source.onopen = () => setStatus("Live", "live");
  source.onerror = () => setStatus("Reconnecting", "down");
  source.onmessage = (event) => handleHit(JSON.parse(event.data));
  source.addEventListener("history", (event) => {
    if (historyLoaded) return;
    historyLoaded = true;
    for (const hit of JSON.parse(event.data)) {
      handleHit(hit, { replay: true, at: Date.now() - hit.age });
    }
  });
}

drawMap();
renderStats();
setInterval(() => {
  renderStats();
  refreshFeedTimes();
}, 1000);

if (isDemo) {
  setStatus("Demo", "demo");
  $("credit").hidden = true;
  startDemo(handleHit);
} else {
  connect();
}

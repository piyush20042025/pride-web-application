// Maps for the MIS: our own Bengaluru map file and our own road routes, both served by the PRIDE API.
import L from "leaflet";
import { leafletLayer } from "protomaps-leaflet";
import { api } from "./api.js";

const API = import.meta.env.VITE_API || `${import.meta.env.BASE_URL}api`;
const BASEMAP = `${API}/routing/basemap/bengaluru.pmtiles`;
let own = null; // whether our own map file can be reached: null until checked

function osm(map) {
  return L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "© OpenStreetMap contributors" }).addTo(map);
}
function ours(map) {
  try {
    const layer = leafletLayer({ url: BASEMAP, flavor: "light", lang: "en", maxDataZoom: 15, attribution: "© OpenStreetMap contributors · Protomaps · PRIDE map server" });
    layer.addTo(map);
    map.setMinZoom(10);
    map.setMaxBounds([[12.70, 77.28], [13.25, 77.92]]);
    return layer;
  } catch { return osm(map); }
}

/** Draw the Bengaluru map from our own file; fall back to the public OpenStreetMap tiles. */
export function addBasemap(map) {
  if (own === true) return ours(map);
  if (own === false) return osm(map);
  fetch(BASEMAP, { headers: { Range: "bytes=0-126" } })
    .then((r) => { own = r.ok; if (map._container) (own ? ours : osm)(map); })
    .catch(() => { own = false; if (map._container) osm(map); });
  return null;
}

/** The shortest road route between two [lat, lng] points, or null if the routing server can't be reached. */
export async function roadRoute(a, b, mode = "scooter") {
  try {
    return await api("/routing/route", { method: "POST", body: { start: { lat: a[0], lng: a[1] }, end: { lat: b[0], lng: b[1] }, mode, lang: "en" } });
  } catch { return null; }
}

export const dot = (color, label = "") => L.divIcon({
  className: "", iconSize: [26, 26], iconAnchor: [13, 13],
  html: `<span class="map-dot" style="background:${color}">${label}</span>`,
});
export const km = (m) => (m == null ? "—" : `${(m / 1000).toFixed(1)} km`);
export const mins = (s) => (s == null ? "—" : `${Math.max(1, Math.round(s / 60))} min`);

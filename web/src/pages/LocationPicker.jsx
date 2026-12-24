import { useEffect, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import L from "leaflet";
import {
  apiBaseUrl,
  formatAccuracy,
  geolocationErrorMessage,
  mapTokenErrorStatus,
  validateZoneSelection,
} from "../locationUtils.js";

const API_BASE = apiBaseUrl(import.meta.env.VITE_API, import.meta.env.BASE_URL);
const GMAPS_KEY = (import.meta.env.VITE_GMAPS_KEY || "").trim();
const BENGALURU_CENTER = { lat: 12.9716, lng: 77.5946 };

const pinIcon = L.divIcon({
  className: "",
  iconSize: [34, 42],
  iconAnchor: [17, 42],
  html: `<div class="loc-pin" aria-hidden="true"><span></span></div>`,
});

function loadGoogleMaps(key) {
  if (window.google?.maps) return Promise.resolve(window.google.maps);
  if (window.__prideGmapsPromise) return window.__prideGmapsPromise;
  window.__prideGmapsPromise = new Promise((resolve, reject) => {
    const cb = "__prideGmapsInit";
    window[cb] = () => {
      resolve(window.google.maps);
      delete window[cb];
    };
    const s = document.createElement("script");
    s.src = `https://maps.googleapis.com/maps/api/js?key=${encodeURIComponent(key)}&callback=${cb}`;
    s.async = true;
    s.defer = true;
    s.onerror = () => reject(new Error("Failed to load Google Maps."));
    document.head.appendChild(s);
  });
  return window.__prideGmapsPromise;
}

async function reverseGeocodeLeaflet(lat, lng) {
  try {
    const res = await fetch(
      `https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${encodeURIComponent(lat)}&lon=${encodeURIComponent(lng)}`,
      { headers: { Accept: "application/json" } }
    );
    if (!res.ok) return "";
    const data = await res.json();
    return (data.display_name || "").slice(0, 255);
  } catch {
    return "";
  }
}

export default function LocationPicker() {
  const { token = "" } = useParams();

  const [phase, setPhase] = useState("loading"); // loading | ready | submitted | invalid
  const [tokenError, setTokenError] = useState(null);
  const [config, setConfig] = useState(null);

  const [coords, setCoords] = useState(BENGALURU_CENTER);
  const [accuracy, setAccuracy] = useState(null);
  const [address, setAddress] = useState("");
  const [mapMode, setMapMode] = useState("street"); // street (Road Map default) | hybrid (Satellite)
  const [locating, setLocating] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");
  const [errorMsg, setErrorMsg] = useState("");
  const [whatsappUrl, setWhatsappUrl] = useState("https://wa.me/");
  const [provider, setProvider] = useState(GMAPS_KEY ? "google" : "leaflet");
  const [publishedBoundaries, setPublishedBoundaries] = useState(null);
  const [boundariesState, setBoundariesState] = useState("loading"); // loading | ready | empty | error

  const mapHostRef = useRef(null);
  const leafletRef = useRef({ map: null, marker: null, satLayer: null, lblLayer: null, streetLayer: null, refGroup: null });
  const googleRef = useRef({ map: null, marker: null, geocoder: null });
  const submittedRef = useRef(false);
  const lastValidRef = useRef(BENGALURU_CENTER);
  const configRef = useRef(null);

  useEffect(() => {
    configRef.current = config;
  }, [config]);

  // 1. Validate token via GET /api/location/{token}
  useEffect(() => {
    let cancelled = false;
    submittedRef.current = false;
    setPhase("loading");
    setTokenError(null);
    setErrorMsg("");
    setStatusMsg("");

    fetch(`${API_BASE}/location/${encodeURIComponent(token)}`)
      .then(async (res) => {
        const data = await res.json().catch(() => ({}));
        if (cancelled) return;
        if (!res.ok) {
          setTokenError(mapTokenErrorStatus(res.status, data.detail));
          setPhase("invalid");
          return;
        }
        setConfig(data);
        configRef.current = data;
        const existing = data.existing_location || {};
        const fallback = data.default_center || BENGALURU_CENTER;
        let start = fallback;
        if (existing.lat != null && existing.lng != null) {
          const check = validateZoneSelection(
            Number(existing.lat),
            Number(existing.lng),
            data.zone,
            data.bounds,
            data.polygon_mode || "enforce"
          );
          if (check.ok) start = { lat: Number(existing.lat), lng: Number(existing.lng) };
        }
        lastValidRef.current = start;
        setCoords(start);
        setAddress(existing.location_address || "");
        setPhase("ready");
      })
      .catch(() => {
        if (!cancelled) {
          setTokenError(mapTokenErrorStatus(0, "Network error. Please check your internet connection and reopen the link."));
          setPhase("invalid");
        }
      });

    return () => {
      cancelled = true;
    };
  }, [token]);

  // 1b. Fetch active published boundaries (display_geojson) for map visualization
  useEffect(() => {
    let cancelled = false;
    setBoundariesState("loading");
    fetch(`${API_BASE}/location/boundaries`)
      .then(async (res) => {
        if (!res.ok) throw new Error("Unable to load published service boundaries.");
        const fc = await res.json();
        if (cancelled) return;
        const feats = Array.isArray(fc?.features) ? fc.features : [];
        setPublishedBoundaries({ type: "FeatureCollection", features: feats });
        setBoundariesState(feats.length ? "ready" : "empty");
      })
      .catch(() => {
        if (!cancelled) {
          setPublishedBoundaries(null);
          setBoundariesState("error");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

  const moveMarkerVisual = (lat, lng, zoom = null) => {
    if (googleRef.current.map && googleRef.current.marker) {
      const pos = { lat, lng };
      googleRef.current.marker.setPosition(pos);
      googleRef.current.map.panTo(pos);
      if (zoom) googleRef.current.map.setZoom(zoom);
      return;
    }
    if (leafletRef.current.map && leafletRef.current.marker) {
      leafletRef.current.marker.setLatLng([lat, lng]);
      if (zoom) leafletRef.current.map.setView([lat, lng], zoom, { animate: true });
      else leafletRef.current.map.panTo([lat, lng], { animate: true });
    }
  };

  // Helper to validate & apply pin selection (restricts marker outside zone in enforce mode)
  const applySelection = (lat, lng, newAcc = null, zoom = null) => {
    const cleanLat = Number(lat);
    const cleanLng = Number(lng);
    const cfg = configRef.current;
    const mode = cfg?.polygon_mode || "enforce";
    const check = validateZoneSelection(cleanLat, cleanLng, cfg?.zone, cfg?.bounds, mode);

    if (!check.ok) {
      setErrorMsg(check.message);
      setStatusMsg("");
      moveMarkerVisual(lastValidRef.current.lat, lastValidRef.current.lng);
      return false;
    }

    lastValidRef.current = { lat: cleanLat, lng: cleanLng };
    setCoords({ lat: cleanLat, lng: cleanLng });
    setAccuracy(newAcc);
    setErrorMsg("");
    if (check.warning) setStatusMsg(check.warning);

    moveMarkerVisual(cleanLat, cleanLng, zoom);

    if (googleRef.current.geocoder) {
      googleRef.current.geocoder.geocode({ location: { lat: cleanLat, lng: cleanLng } }, (results, st) => {
        if (st === "OK" && results?.[0]?.formatted_address) {
          setAddress(results[0].formatted_address.slice(0, 255));
        }
      });
    } else if (leafletRef.current.map) {
      reverseGeocodeLeaflet(cleanLat, cleanLng).then((addr) => {
        if (addr) setAddress(addr);
      });
    }
    return true;
  };

  // 2. Initialize map (Road Map default + Satellite toggle + visible zone polygon)
  useEffect(() => {
    if (phase !== "ready" || !mapHostRef.current) return;
    let disposed = false;
    const zoneFeature = config?.zone?.display_feature || config?.zone?.feature;

    const initLeaflet = () => {
      if (disposed || !mapHostRef.current) return;
      setProvider("leaflet");
      const map = L.map(mapHostRef.current, { zoomControl: true }).setView([coords.lat, coords.lng], 14);
      const streetLayer = L.tileLayer(
        "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
        { maxZoom: 19, attribution: "© OpenStreetMap contributors" }
      );
      const satLayer = L.tileLayer(
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        { maxZoom: 19, attribution: "Tiles © Esri" }
      );
      const lblLayer = L.tileLayer(
        "https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}",
        { maxZoom: 19 }
      );

      if (mapMode === "hybrid") {
        satLayer.addTo(map);
        lblLayer.addTo(map);
      } else {
        streetLayer.addTo(map);
      }

      if (zoneFeature?.geometry) {
        const worldRing = [[-180, -90], [180, -90], [180, 90], [-180, 90], [-180, -90]];
        const g = zoneFeature.geometry;
        const outerRings = g.type === "Polygon"
          ? [g.coordinates[0]]
          : (g.coordinates || []).map((poly) => poly[0]).filter(Boolean);
        if (outerRings.length) {
          L.geoJSON(
            { type: "Feature", geometry: { type: "Polygon", coordinates: [worldRing, ...outerRings] } },
            { interactive: false, style: { stroke: false, fillColor: "#0f172a", fillOpacity: 0.28 } }
          ).addTo(map);
        }
        const polyLayer = L.geoJSON(zoneFeature, {
          interactive: false,
          style: { color: "#0f766e", weight: 3, fillColor: "#14b8a6", fillOpacity: 0.12 },
        }).addTo(map);
        const b = polyLayer.getBounds();
        if (b.isValid()) {
          map.fitBounds(b, { padding: [24, 24], maxZoom: 15 });
          map.setMaxBounds(b.pad(0.35));
          map.setMinZoom(11);
        }
      }

      const refGroup = L.layerGroup().addTo(map);
      const marker = L.marker([coords.lat, coords.lng], { draggable: true, icon: pinIcon }).addTo(map);
      marker.on("drag", () => {
        const p = marker.getLatLng();
        const cfg = configRef.current;
        const check = validateZoneSelection(p.lat, p.lng, cfg?.zone, cfg?.bounds, cfg?.polygon_mode || "enforce");
        if (!check.ok) {
          setErrorMsg(check.message);
          marker.setLatLng([lastValidRef.current.lat, lastValidRef.current.lng]);
        }
      });
      marker.on("dragend", () => {
        const p = marker.getLatLng();
        applySelection(p.lat, p.lng, null);
      });
      map.on("click", (ev) => {
        applySelection(ev.latlng.lat, ev.latlng.lng, null);
      });

      leafletRef.current = { map, marker, satLayer, lblLayer, streetLayer, refGroup };
      reverseGeocodeLeaflet(coords.lat, coords.lng).then((addr) => {
        if (!disposed && addr) setAddress((prev) => prev || addr);
      });
    };

    if (GMAPS_KEY) {
      loadGoogleMaps(GMAPS_KEY)
        .then((gmaps) => {
          if (disposed || !mapHostRef.current) return;
          setProvider("google");
          const map = new gmaps.Map(mapHostRef.current, {
            center: coords,
            zoom: 14,
            mapTypeId: mapMode === "hybrid" ? "hybrid" : "roadmap",
            streetViewControl: false,
            fullscreenControl: false,
            mapTypeControl: false,
          });
          if (zoneFeature?.geometry) {
            map.data.addGeoJson(zoneFeature);
            map.data.setStyle({ strokeColor: "#0f766e", strokeWeight: 2.5, fillColor: "#0f766e", fillOpacity: 0.14, clickable: false });
          }
          const marker = new gmaps.Marker({ position: coords, map, draggable: true });
          const geocoder = new gmaps.Geocoder();
          marker.addListener("dragend", (ev) => {
            applySelection(ev.latLng.lat(), ev.latLng.lng(), null);
          });
          map.addListener("click", (ev) => {
            applySelection(ev.latLng.lat(), ev.latLng.lng(), null);
          });
          googleRef.current = { map, marker, geocoder };
        })
        .catch(() => {
          initLeaflet();
        });
    } else {
      initLeaflet();
    }

    return () => {
      disposed = true;
      if (leafletRef.current.map) {
        leafletRef.current.map.remove();
        leafletRef.current = { map: null, marker: null, satLayer: null, lblLayer: null, streetLayer: null, refGroup: null };
      }
      googleRef.current = { map: null, marker: null, geocoder: null };
    };
  }, [phase]);

  // 2b. Render other active published boundaries from GET /api/location/boundaries (never overriding pinned token zone)
  useEffect(() => {
    if (phase !== "ready") return;
    const feats = publishedBoundaries?.features || [];
    const pinnedZoneId = config?.zone?.id;
    const otherFeats = feats.filter((f) => f?.geometry && f?.properties?.zone_id !== pinnedZoneId);

    if (provider === "leaflet" && leafletRef.current.map && leafletRef.current.refGroup) {
      const { map, refGroup } = leafletRef.current;
      refGroup.clearLayers();
      if (otherFeats.length) {
        const refLayer = L.geoJSON(
          { type: "FeatureCollection", features: otherFeats },
          {
            interactive: false,
            style: pinnedZoneId
              ? { color: "#4a5a6a", weight: 1.5, dashArray: "5 4", fillColor: "#8496a6", fillOpacity: 0.04 }
              : { color: "#0f766e", weight: 2.5, fillColor: "#14b8a6", fillOpacity: 0.1 },
          }
        ).addTo(refGroup);
        if (!pinnedZoneId) {
          const b = refLayer.getBounds();
          if (b.isValid()) map.fitBounds(b, { padding: [24, 24], maxZoom: 14 });
        }
      }
    } else if (provider === "google" && googleRef.current.map && otherFeats.length && !pinnedZoneId) {
      googleRef.current.map.data.addGeoJson({ type: "FeatureCollection", features: otherFeats });
    }
  }, [phase, provider, publishedBoundaries, config?.zone?.id]);

  // 3. Switch between Road Map and Satellite/Hybrid
  useEffect(() => {
    if (provider === "google" && googleRef.current.map) {
      googleRef.current.map.setMapTypeId(mapMode === "hybrid" ? "hybrid" : "roadmap");
      return;
    }
    const { map, satLayer, lblLayer, streetLayer } = leafletRef.current;
    if (!map || !satLayer || !streetLayer) return;
    if (mapMode === "hybrid") {
      if (map.hasLayer(streetLayer)) map.removeLayer(streetLayer);
      if (!map.hasLayer(satLayer)) satLayer.addTo(map);
      if (lblLayer && !map.hasLayer(lblLayer)) lblLayer.addTo(map);
    } else {
      if (map.hasLayer(satLayer)) map.removeLayer(satLayer);
      if (lblLayer && map.hasLayer(lblLayer)) map.removeLayer(lblLayer);
      if (!map.hasLayer(streetLayer)) streetLayer.addTo(map);
    }
  }, [mapMode, provider]);

  const handleUseGps = () => {
    setErrorMsg("");
    setStatusMsg("");
    if (!navigator.geolocation) {
      setErrorMsg("GPS is not supported on this browser. Please tap or drag the pin on the map.");
      return;
    }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLocating(false);
        const { latitude, longitude, accuracy: acc } = pos.coords;
        if (applySelection(latitude, longitude, acc, 17)) {
          setStatusMsg("GPS location found. You can drag the pin to your exact gate or doorstep.");
        }
      },
      (err) => {
        setLocating(false);
        setErrorMsg(geolocationErrorMessage(err));
      },
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 }
    );
  };

  const handleConfirm = async () => {
    if (submitting || submittedRef.current) return;
    setErrorMsg("");
    setStatusMsg("");

    const check = validateZoneSelection(
      coords.lat,
      coords.lng,
      config?.zone,
      config?.bounds,
      config?.polygon_mode || "enforce"
    );
    if (!check.ok) {
      setErrorMsg(check.message);
      return;
    }

    setSubmitting(true);
    try {
      const res = await fetch(`${API_BASE}/location/${encodeURIComponent(token)}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          lat: coords.lat,
          lng: coords.lng,
          location_address: address,
          accuracy,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        if (res.status === 409 || res.status === 410 || res.status === 404) {
          setTokenError(mapTokenErrorStatus(res.status, data.detail));
          setPhase("invalid");
          return;
        }
        setErrorMsg(data.detail || "Could not save location. Please try again.");
        return;
      }
      submittedRef.current = true;
      const waLink = data.whatsapp_url || "https://wa.me/";
      setWhatsappUrl(waLink);
      setPhase("submitted");
      setTimeout(() => {
        try {
          const a = document.createElement("a");
          a.href = waLink;
          a.rel = "noreferrer";
          document.body.appendChild(a);
          a.click();
          a.remove();
        } catch {
          // Browser blocked auto-switch or WhatsApp unavailable; fallback button remains visible.
        }
      }, 650);
    } catch {
      setErrorMsg("Network error while saving your location. Please try again.");
    } finally {
      setSubmitting(false);
    }
  };

  const selectionCheck = validateZoneSelection(
    coords.lat,
    coords.lng,
    config?.zone,
    config?.bounds,
    config?.polygon_mode || "enforce"
  );
  const accText = formatAccuracy(accuracy);

  return (
    <div className="loc-page">
      <header className="loc-header">
        <div>
          <h1>PRIDE · House Location</h1>
          <p>
            {config?.zone
              ? `Area: ${config.zone.name} (Provisional service boundary)`
              : "Select your exact house location in Bengaluru for waste pickup"}
          </p>
        </div>
      </header>

      {phase === "loading" && (
        <main className="loc-state-card">
          <div className="card">
            <div className="card-body stack">
              <h2>Checking your location link…</h2>
              <p className="muted">Please wait a moment.</p>
            </div>
          </div>
        </main>
      )}

      {phase === "invalid" && (
        <main className="loc-state-card">
          <div className="card">
            <div className="card-body stack">
              <h2>{tokenError?.title || "Location link unavailable"}</h2>
              <p>{tokenError?.message}</p>
              <p className="muted">
                You can return to WhatsApp and reply <strong>NEW LINK</strong> to receive a fresh location link.
              </p>
            </div>
          </div>
        </main>
      )}

      {phase === "submitted" && (
        <main className="loc-state-card">
          <div className="card">
            <div className="card-body stack">
              <div className="loc-ok-badge">Location Confirmed</div>
              <h2>Your house location is saved</h2>
              <p>
                Coordinates: <span className="mono">{coords.lat.toFixed(6)}, {coords.lng.toFixed(6)}</span>
              </p>
              {address ? <p className="muted">{address}</p> : null}
              <p>
                Please return to <strong>WhatsApp</strong> now and type your complete house address with a nearby landmark.
              </p>
              <a className="btn loc-confirm-btn" href={whatsappUrl} rel="noreferrer">
                Return to WhatsApp
              </a>
            </div>
          </div>
        </main>
      )}

      {phase === "ready" && (
        <main className="loc-main">
          <div className="loc-map-wrap">
            <div ref={mapHostRef} className="loc-map" aria-label="Bengaluru house location map" />
            <div className="loc-map-toggle seg" role="group" aria-label="Map view">
              <button type="button" className={mapMode === "street" ? "on" : ""} onClick={() => setMapMode("street")}>
                Map
              </button>
              <button type="button" className={mapMode === "hybrid" ? "on" : ""} onClick={() => setMapMode("hybrid")}>
                Satellite
              </button>
            </div>
          </div>

          <section className="loc-panel">
            <div className="loc-actions-top">
              <button type="button" className="btn ghost loc-gps-btn" onClick={handleUseGps} disabled={locating || submitting}>
                {locating ? "Finding GPS location…" : "Use My Current Location"}
              </button>
            </div>

            <div className="loc-coords">
              <div>
                <span className="loc-label">Selected coordinates</span>
                <div className="mono">{coords.lat.toFixed(6)}, {coords.lng.toFixed(6)}</div>
              </div>
              {accText && (
                <div>
                  <span className="loc-label">GPS accuracy</span>
                  <div className="mono">{accText}</div>
                </div>
              )}
            </div>

            {address ? (
              <div className="loc-addr-preview">
                <span className="loc-label">Nearby area</span>
                <div>{address}</div>
              </div>
            ) : (
              <p className="loc-hint">Tap inside the highlighted area or drag the pin to your exact gate.</p>
            )}

            {statusMsg && <div className="loc-banner ok">{statusMsg}</div>}
            {errorMsg && <div className="loc-banner err">{errorMsg}</div>}
            {!config?.zone && boundariesState === "loading" && (
              <p className="loc-hint">Loading published service boundaries…</p>
            )}
            {!config?.zone && boundariesState === "empty" && (
              <p className="loc-hint">No active service area boundaries are currently published.</p>
            )}
            {boundariesState === "error" && !config?.zone && (
              <div className="loc-banner err">Could not load published service boundaries.</div>
            )}

            <button
              type="button"
              className="btn loc-confirm-btn"
              onClick={handleConfirm}
              disabled={submitting || !selectionCheck.ok}
            >
              {submitting ? "Saving location…" : "Confirm Location"}
            </button>
          </section>
        </main>
      )}
    </div>
  );
}

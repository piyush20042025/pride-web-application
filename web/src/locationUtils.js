/** Pure helpers for the public Household GPS Location Picker. */

export function apiBaseUrl(viteApi, baseUrl = "/") {
  if (viteApi) return String(viteApi).replace(/\/$/, "");
  const cleanBase = String(baseUrl || "/");
  return `${cleanBase.endsWith("/") ? cleanBase : `${cleanBase}/`}api`;
}

export function isWithinBounds(lat, lng, bounds) {
  if (!Number.isFinite(lat) || !Number.isFinite(lng)) return false;
  if (lat === 0 && lng === 0) return false;
  if (!bounds || !bounds.enabled) return lat >= -90 && lat <= 90 && lng >= -180 && lng <= 180;
  return lat >= bounds.lat_min && lat <= bounds.lat_max && lng >= bounds.lng_min && lng <= bounds.lng_max;
}

function pointOnSegment(px, py, x1, y1, x2, y2, eps = 1e-11) {
  if (
    px >= Math.min(x1, x2) - eps &&
    px <= Math.max(x1, x2) + eps &&
    py >= Math.min(y1, y2) - eps &&
    py <= Math.max(y1, y2) + eps
  ) {
    const dx = x2 - x1;
    const dy = y2 - y1;
    if (Math.abs(dx) <= eps && Math.abs(dy) <= eps) {
      return Math.abs(px - x1) <= eps && Math.abs(py - y1) <= eps;
    }
    const cross = Math.abs((px - x1) * dy - (py - y1) * dx);
    return cross / Math.hypot(dx, dy) <= eps;
  }
  return false;
}

function pointInRing(lng, lat, ring, onEdgeInside = true) {
  if (!Array.isArray(ring) || ring.length < 3) return false;
  const n = ring.length;
  for (let i = 0; i < n; i++) {
    const [x1, y1] = ring[i];
    const [x2, y2] = ring[(i + 1) % n];
    if (pointOnSegment(lng, lat, x1, y1, x2, y2)) return onEdgeInside;
  }
  let inside = false;
  for (let i = 0, j = n - 1; i < n; j = i++) {
    const [xi, yi] = ring[i];
    const [xj, yj] = ring[j];
    const intersect = (yi > lat) !== (yj > lat) && lng < ((xj - xi) * (lat - yi)) / ((yj - yi) || 1e-15) + xi;
    if (intersect) inside = !inside;
  }
  return inside;
}

function pointInPolygonCoords(lng, lat, polyCoords) {
  if (!Array.isArray(polyCoords) || polyCoords.length === 0) return false;
  if (!pointInRing(lng, lat, polyCoords[0], true)) return false;
  for (let i = 1; i < polyCoords.length; i++) {
    if (pointInRing(lng, lat, polyCoords[i], false)) return false;
  }
  return true;
}

export function pointInGeometry(lng, lat, geometry) {
  if (!geometry || !Number.isFinite(lng) || !Number.isFinite(lat)) return false;
  if (geometry.type === "Polygon") return pointInPolygonCoords(lng, lat, geometry.coordinates);
  if (geometry.type === "MultiPolygon") {
    return (geometry.coordinates || []).some((poly) => pointInPolygonCoords(lng, lat, poly));
  }
  return false;
}

export function validateZoneSelection(lat, lng, zone, bounds, polygonMode = "enforce") {
  if (!isWithinBounds(lat, lng, bounds)) {
    return {
      ok: false,
      warning: "",
      message: "Selected location is outside the Bengaluru service area. Please move the pin inside Bengaluru.",
    };
  }
  if (zone?.feature?.geometry && (polygonMode === "enforce" || polygonMode === "warn")) {
    const inside = pointInGeometry(lng, lat, zone.feature.geometry);
    if (!inside) {
      if (polygonMode === "enforce") {
        return {
          ok: false,
          warning: "",
          message: `Selected location is outside the ${zone.name} service area boundary. Please place the pin inside the highlighted area.`,
        };
      }
      return {
        ok: true,
        warning: `Note: Selected pin is outside the provisional ${zone.name} boundary.`,
        message: "",
      };
    }
  }
  return { ok: true, warning: "", message: "" };
}

export function formatAccuracy(accuracy) {
  if (accuracy == null || !Number.isFinite(Number(accuracy)) || Number(accuracy) < 0) return "";
  return `±${Math.round(Number(accuracy))} m`;
}

export function geolocationErrorMessage(err) {
  if (!err) return "Could not get your GPS location. Please move the pin on the map manually.";
  if (err.code === 1) {
    return "Location permission was denied. Please allow location access in your browser settings, or drag the pin on the map to your house.";
  }
  if (err.code === 2) {
    return "GPS signal is currently unavailable. Please move the pin on the map to your house.";
  }
  if (err.code === 3) {
    return "GPS lookup timed out. Please try again or move the pin on the map manually.";
  }
  return "Could not get your GPS location. Please move the pin on the map manually.";
}

export function mapTokenErrorStatus(status, detail) {
  if (status === 404) {
    return {
      kind: "invalid",
      title: "Invalid location link",
      message: detail || "This location link is invalid. Please request a new link in WhatsApp.",
    };
  }
  if (status === 410 || status === 409) {
    const used = /already been used/i.test(detail || "") || status === 409;
    return {
      kind: used ? "used" : "expired",
      title: used ? "Location link already used" : "Location link expired",
      message:
        detail ||
        (used
          ? "This location link has already been used. Return to WhatsApp, or reply NEW LINK if you need to update your location."
          : "This location link has expired. Please reply NEW LINK in WhatsApp to get a fresh link."),
    };
  }
  return {
    kind: "error",
    title: "Unable to open location picker",
    message: detail || "Something went wrong while checking your link. Please try again.",
  };
}

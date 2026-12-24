"""WGS84 (EPSG:4326) GeoJSON validation, self-intersection check, overlap detection, and outer-boundary dissolve."""

import math


class GeoValidationError(ValueError):
    """Raised when uploaded/imported GeoJSON fails structural or geometric validation."""


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def _ring_signed_area(ring: list) -> float:
    area = 0.0
    for i in range(len(ring) - 1):
        x1, y1 = ring[i][0], ring[i][1]
        x2, y2 = ring[i + 1][0], ring[i + 1][1]
        area += x1 * y2 - x2 * y1
    return area / 2.0


def _ccw(a, b, c) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _on_segment(p, a, b, eps: float = 1e-11) -> bool:
    return (
        min(a[0], b[0]) - eps <= p[0] <= max(a[0], b[0]) + eps
        and min(a[1], b[1]) - eps <= p[1] <= max(a[1], b[1]) + eps
        and abs(_ccw(a, b, p)) <= eps * max(1.0, math.hypot(b[0] - a[0], b[1] - a[1]))
    )


def _segments_intersect_proper(a1, a2, b1, b2, eps: float = 1e-12) -> bool:
    """Return True if segments (a1,a2) and (b1,b2) cross properly (or overlap collinearly)."""
    if max(a1[0], a2[0]) < min(b1[0], b2[0]) - eps or max(b1[0], b2[0]) < min(a1[0], a2[0]) - eps:
        return False
    if max(a1[1], a2[1]) < min(b1[1], b2[1]) - eps or max(b1[1], b2[1]) < min(a1[1], a2[1]) - eps:
        return False
    d1 = _ccw(b1, b2, a1)
    d2 = _ccw(b1, b2, a2)
    d3 = _ccw(a1, a2, b1)
    d4 = _ccw(a1, a2, b2)
    return ((d1 > eps and d2 < -eps) or (d1 < -eps and d2 > eps)) and (
        (d3 > eps and d4 < -eps) or (d3 < -eps and d4 > eps)
    )


def _segments_touch_or_cross(a1, a2, b1, b2, eps: float = 1e-12) -> bool:
    if _segments_intersect_proper(a1, a2, b1, b2, eps):
        return True
    return (
        _on_segment(a1, b1, b2, eps)
        or _on_segment(a2, b1, b2, eps)
        or _on_segment(b1, a1, a2, eps)
        or _on_segment(b2, a1, a2, eps)
    )


def _validate_ring(ring: list, label: str = "ring") -> None:
    if not isinstance(ring, list) or len(ring) < 4:
        raise GeoValidationError(f"Invalid {label}: must have at least 4 coordinate pairs.")
    for idx, pt in enumerate(ring):
        if not isinstance(pt, (list, tuple)) or len(pt) < 2:
            raise GeoValidationError(f"Invalid coordinate at {label}[{idx}].")
        lng, lat = pt[0], pt[1]
        if not (_is_num(lng) and _is_num(lat)):
            raise GeoValidationError(f"Non-numeric or non-finite coordinate at {label}[{idx}].")
        if not (-180.0 <= float(lng) <= 180.0 and -90.0 <= float(lat) <= 90.0):
            raise GeoValidationError(f"Out-of-range WGS84 coordinate at {label}[{idx}].")
    if ring[0][0] != ring[-1][0] or ring[0][1] != ring[-1][1]:
        raise GeoValidationError(f"Invalid {label}: ring is not closed (first and last coordinates must match).")
    if abs(_ring_signed_area(ring)) < 1e-12:
        raise GeoValidationError(f"Invalid {label}: polygon ring has zero area.")

    # Self-intersection check among non-adjacent edges
    segs = [(ring[i], ring[i + 1]) for i in range(len(ring) - 1)]
    m = len(segs)
    for i in range(m):
        a1, a2 = segs[i]
        for j in range(i + 2, m):
            if i == 0 and j == m - 1:
                continue  # adjacent across closing vertex
            b1, b2 = segs[j]
            if _segments_touch_or_cross(a1, a2, b1, b2):
                raise GeoValidationError(f"Invalid {label}: self-intersection detected between edges {i} and {j}.")


def point_in_ring(lng: float, lat: float, ring: list, *, on_edge_inside: bool = True) -> bool:
    n = len(ring)
    for i in range(n - 1):
        if _on_segment((lng, lat), ring[i], ring[i + 1]):
            return on_edge_inside
    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if ((yi > lat) != (yj > lat)) and (lng < (xj - xi) * (lat - yi) / ((yj - yi) or 1e-15) + xi):
            inside = not inside
        j = i
    return inside


def validate_geometry(geometry: dict | None) -> dict:
    """Validate a GeoJSON Polygon or MultiPolygon without modifying any coordinates."""
    if not isinstance(geometry, dict):
        raise GeoValidationError("GeoJSON geometry must be an object.")
    gtype = geometry.get("type")
    coords = geometry.get("coordinates")
    if gtype not in ("Polygon", "MultiPolygon"):
        raise GeoValidationError("Only Polygon and MultiPolygon GeoJSON geometries are supported.")
    if not isinstance(coords, list) or not coords:
        raise GeoValidationError("Geometry coordinates cannot be empty.")

    polys = [coords] if gtype == "Polygon" else coords
    for p_idx, poly in enumerate(polys):
        if not isinstance(poly, list) or not poly:
            raise GeoValidationError(f"Polygon {p_idx} is empty.")
        _validate_ring(poly[0], f"polygon[{p_idx}].outer")
        for h_idx, hole in enumerate(poly[1:], start=1):
            _validate_ring(hole, f"polygon[{p_idx}].hole[{h_idx}]")
            # Ensure hole sample point lies inside outer ring
            if not point_in_ring(hole[0][0], hole[0][1], poly[0], on_edge_inside=True):
                raise GeoValidationError(f"Hole {h_idx} in polygon {p_idx} lies outside the outer ring.")
    return geometry


def extract_geometry_from_geojson(payload: dict, *, max_features: int = 50) -> dict:
    """Extract and validate a single Polygon or MultiPolygon from GeoJSON (Geometry, Feature, or FeatureCollection).

    Preserves exact original coordinates without rounding or simplification.
    """
    if not isinstance(payload, dict):
        raise GeoValidationError("GeoJSON payload must be a JSON object.")
    gtype = payload.get("type")
    if gtype in ("Polygon", "MultiPolygon"):
        return validate_geometry(payload)
    if gtype == "Feature":
        return validate_geometry(payload.get("geometry"))
    if gtype == "FeatureCollection":
        feats = payload.get("features")
        if not isinstance(feats, list) or not feats:
            raise GeoValidationError("FeatureCollection contains no features.")
        if len(feats) > max_features:
            raise GeoValidationError(f"FeatureCollection exceeds limit of {max_features} features.")
        polys = []
        for idx, feat in enumerate(feats):
            if not isinstance(feat, dict) or feat.get("type") != "Feature":
                raise GeoValidationError(f"Invalid feature at index {idx}.")
            geom = validate_geometry(feat.get("geometry"))
            if geom["type"] == "Polygon":
                polys.append(geom["coordinates"])
            else:
                polys.extend(geom["coordinates"])
        if len(polys) == 1:
            return {"type": "Polygon", "coordinates": polys[0]}
        return {"type": "MultiPolygon", "coordinates": polys}
    raise GeoValidationError("Unsupported GeoJSON type. Expected Polygon, MultiPolygon, Feature, or FeatureCollection.")


def dissolve_multipolygon(geometry: dict) -> dict:
    """Dissolve adjacent polygons via topological edge cancellation to produce outer boundary only."""
    polys = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
    edges = {}
    holes = []
    for poly in polys:
        if not poly:
            continue
        outer = list(poly[0])
        if _ring_signed_area(outer) < 0:
            outer.reverse()
        for i in range(len(outer) - 1):
            a = (round(outer[i][0], 7), round(outer[i][1], 7))
            b = (round(outer[i + 1][0], 7), round(outer[i + 1][1], 7))
            if a == b:
                continue
            if (b, a) in edges:
                del edges[(b, a)]
            else:
                edges[(a, b)] = True
        for hole in poly[1:]:
            holes.append(hole)

    adj = {}
    for a, b in edges:
        adj.setdefault(a, []).append(b)

    outer_rings = []
    while adj:
        start = next(iter(adj))
        cur = start
        ring = [list(start)]
        while True:
            nxts = adj.get(cur)
            if not nxts:
                break
            nxt = nxts.pop()
            if not nxts:
                del adj[cur]
            ring.append(list(nxt))
            cur = nxt
            if cur == start:
                break
        if len(ring) >= 4 and ring[0] == ring[-1]:
            outer_rings.append(ring)

    if not outer_rings:
        return geometry
    if len(outer_rings) == 1 and not holes:
        return {"type": "Polygon", "coordinates": [outer_rings[0]]}
    return {"type": "MultiPolygon", "coordinates": [[r] for r in outer_rings]}


def geometry_bbox(geometry: dict) -> tuple[float, float, float, float]:
    polys = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
    min_lng, min_lat, max_lng, max_lat = 180.0, 90.0, -180.0, -90.0
    for poly in polys:
        for ring in poly:
            for lng, lat in ring:
                min_lng = min(min_lng, lng)
                max_lng = max(max_lng, lng)
                min_lat = min(min_lat, lat)
                max_lat = max(max_lat, lat)
    return min_lng, min_lat, max_lng, max_lat


def geometry_centroid(geometry: dict) -> tuple[float, float]:
    min_lng, min_lat, max_lng, max_lat = geometry_bbox(geometry)
    return round((min_lat + max_lat) / 2.0, 6), round((min_lng + max_lng) / 2.0, 6)


def point_strictly_in_geometry(lng: float, lat: float, geometry: dict) -> bool:
    polys = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
    for poly in polys:
        if point_in_ring(lng, lat, poly[0], on_edge_inside=False):
            if not any(point_in_ring(lng, lat, h, on_edge_inside=True) for h in poly[1:]):
                return True
    return False


def _polygon_interior_points(poly: list, max_pts: int = 8) -> list[tuple[float, float]]:
    """Find guaranteed strictly-interior points of a polygon (even concave/holed) via scanline slabs."""
    ys = sorted({float(pt[1]) for ring in poly for pt in ring})
    pts: list[tuple[float, float]] = []
    if len(ys) < 2:
        return pts
    # Sample evenly across y-slabs between distinct vertex y-coordinates
    step = max(1, (len(ys) - 1) // max_pts)
    for k in range(0, len(ys) - 1, step):
        y_scan = (ys[k] + ys[k + 1]) / 2.0
        if abs(ys[k + 1] - ys[k]) <= 1e-13:
            continue
        xs: list[float] = []
        for ring in poly:
            for i in range(len(ring) - 1):
                x1, y1 = float(ring[i][0]), float(ring[i][1])
                x2, y2 = float(ring[i + 1][0]), float(ring[i + 1][1])
                if (y1 > y_scan) != (y2 > y_scan):
                    xs.append(x1 + (y_scan - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for j in range(0, len(xs) - 1, 2):
            if xs[j + 1] - xs[j] > 1e-12:
                pts.append(((xs[j] + xs[j + 1]) / 2.0, y_scan))
                if len(pts) >= max_pts:
                    return pts
    return pts


def geometries_overlap(geom_a: dict, geom_b: dict) -> tuple[bool, dict | None]:
    """Detect interior overlap (not mere shared-border touching) between two GeoJSON geometries."""
    ax1, ay1, ax2, ay2 = geometry_bbox(geom_a)
    bx1, by1, bx2, by2 = geometry_bbox(geom_b)
    if ax2 < bx1 or bx2 < ax1 or ay2 < by1 or by2 < ay1:
        return False, None

    polys_a = [geom_a["coordinates"]] if geom_a["type"] == "Polygon" else geom_a["coordinates"]
    polys_b = [geom_b["coordinates"]] if geom_b["type"] == "Polygon" else geom_b["coordinates"]

    # 1. Guaranteed scanline interior sample points + vertices (handles concave, identical, and holed polygons)
    for poly in polys_a:
        for cx, cy in _polygon_interior_points(poly):
            if point_strictly_in_geometry(cx, cy, geom_a) and point_strictly_in_geometry(cx, cy, geom_b):
                return True, {"reason": "interior_overlap", "sample_point": {"lat": round(cy, 6), "lng": round(cx, 6)}}
        for pt in poly[0][:-1]:
            if point_strictly_in_geometry(pt[0], pt[1], geom_b):
                return True, {"reason": "vertex_inside", "sample_point": {"lat": pt[1], "lng": pt[0]}}
    for poly in polys_b:
        for cx, cy in _polygon_interior_points(poly):
            if point_strictly_in_geometry(cx, cy, geom_b) and point_strictly_in_geometry(cx, cy, geom_a):
                return True, {"reason": "interior_overlap", "sample_point": {"lat": round(cy, 6), "lng": round(cx, 6)}}
        for pt in poly[0][:-1]:
            if point_strictly_in_geometry(pt[0], pt[1], geom_a):
                return True, {"reason": "vertex_inside", "sample_point": {"lat": pt[1], "lng": pt[0]}}

    # 2. Any edge across any ring (outer or hole) properly crosses an edge of the other geometry
    rings_a = [r for pa in polys_a for r in pa]
    rings_b = [r for pb in polys_b for r in pb]
    for ra in rings_a:
        for i in range(len(ra) - 1):
            for rb in rings_b:
                for j in range(len(rb) - 1):
                    if _segments_intersect_proper(ra[i], ra[i + 1], rb[j], rb[j + 1]):
                        mid_lng = round((ra[i][0] + ra[i + 1][0]) / 2.0, 6)
                        mid_lat = round((ra[i][1] + ra[i + 1][1]) / 2.0, 6)
                        return True, {"reason": "edge_crossing", "sample_point": {"lat": mid_lat, "lng": mid_lng}}

    return False, None

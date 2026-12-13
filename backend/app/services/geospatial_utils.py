"""Pure-Python geospatial math: point-in-polygon, geodesic boundary distance, Douglas-Peucker, and OSM stitching."""

from __future__ import annotations

import math
from typing import Any

EARTH_RADIUS_KM = 6371.0088


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in kilometers between two WGS84 coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlmb / 2.0) ** 2
    return 2.0 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


def _point_in_ring(lon: float, lat: float, ring: list[list[float]]) -> bool:
    """Ray-casting point-in-ring test (ring coordinates are [lon, lat])."""
    inside = False
    n = len(ring)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if ((yi > lat) != (yj > lat)) and (
            lon < (xj - xi) * (lat - yi) / ((yj - yi) if (yj - yi) != 0 else 1e-15) + xi
        ):
            inside = not inside
        j = i
    return inside


def point_in_polygon_coords(lon: float, lat: float, polygon_rings: list[list[list[float]]]) -> bool:
    """Test point inside GeoJSON Polygon (outer ring minus interior holes)."""
    if not polygon_rings or not _point_in_ring(lon, lat, polygon_rings[0]):
        return False
    for hole in polygon_rings[1:]:
        if _point_in_ring(lon, lat, hole):
            return False
    return True


def point_in_geometry(lon: float, lat: float, geometry: dict[str, Any] | None) -> bool:
    """Test whether (lon, lat) lies inside a GeoJSON Polygon or MultiPolygon."""
    if not geometry:
        return False
    gtype = geometry.get("type")
    coords = geometry.get("coordinates") or []
    if gtype == "Polygon":
        return point_in_polygon_coords(lon, lat, coords)
    if gtype == "MultiPolygon":
        return any(point_in_polygon_coords(lon, lat, poly) for poly in coords)
    return False


def _point_to_segment_km(
    lat: float, lon: float, lat1: float, lon1: float, lat2: float, lon2: float
) -> float:
    """Approximate minimum geodesic distance in km from point to segment using local equirectangular projection."""
    cos_lat = math.cos(math.radians(lat))
    kx = 111.320 * cos_lat
    ky = 110.574

    px, py = lon * kx, lat * ky
    ax, ay = lon1 * kx, lat1 * ky
    bx, by = lon2 * kx, lat2 * ky

    dx, dy = bx - ax, by - ay
    seg_len_sq = dx * dx + dy * dy
    if seg_len_sq < 1e-12:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / seg_len_sq))
    proj_x = ax + t * dx
    proj_y = ay + t * dy
    return math.hypot(px - proj_x, py - proj_y)


def geometry_bbox(geometry: dict[str, Any]) -> tuple[float, float, float, float]:
    """Return (min_lon, min_lat, max_lon, max_lat) for Polygon or MultiPolygon."""
    gtype = geometry.get("type")
    coords = geometry.get("coordinates") or []
    rings: list[list[list[float]]] = []
    if gtype == "Polygon":
        rings = coords
    elif gtype == "MultiPolygon":
        for poly in coords:
            rings.extend(poly)
    xs = [pt[0] for ring in rings for pt in ring]
    ys = [pt[1] for ring in rings for pt in ring]
    if not xs or not ys:
        return (0.0, 0.0, 0.0, 0.0)
    return (min(xs), min(ys), max(xs), max(ys))


def distance_to_geometry_km(
    lon: float,
    lat: float,
    geometry: dict[str, Any],
    bbox: tuple[float, float, float, float] | None = None,
) -> float:
    """Return 0.0 if (lon, lat) is inside geometry, else min distance in km to its boundary."""
    if point_in_geometry(lon, lat, geometry):
        return 0.0

    gtype = geometry.get("type")
    coords = geometry.get("coordinates") or []
    rings: list[list[list[float]]] = []
    if gtype == "Polygon":
        rings = coords
    elif gtype == "MultiPolygon":
        for poly in coords:
            rings.extend(poly)

    min_dist = float("inf")
    for ring in rings:
        for i in range(len(ring) - 1):
            d = _point_to_segment_km(
                lat, lon, ring[i][1], ring[i][0], ring[i + 1][1], ring[i + 1][0]
            )
            if d < min_dist:
                min_dist = d
    return round(min_dist, 3) if min_dist < float("inf") else float("inf")


def _perp_dist(pt: list[float], start: list[float], end: list[float]) -> float:
    x, y = pt[0], pt[1]
    x1, y1 = start[0], start[1]
    x2, y2 = end[0], end[1]
    dx, dy = x2 - x1, y2 - y1
    if dx == 0 and dy == 0:
        return math.hypot(x - x1, y - y1)
    return abs(dy * x - dx * y + x2 * y1 - y2 * x1) / math.hypot(dx, dy)


def _douglas_peucker(pts: list[list[float]], tol: float) -> list[list[float]]:
    if len(pts) <= 3:
        return pts
    max_d = -1.0
    idx = 0
    for i in range(1, len(pts) - 1):
        d = _perp_dist(pts[i], pts[0], pts[-1])
        if d > max_d:
            max_d = d
            idx = i
    if max_d > tol:
        left = _douglas_peucker(pts[: idx + 1], tol)
        right = _douglas_peucker(pts[idx:], tol)
        return left[:-1] + right
    return [pts[0], pts[-1]]


def simplify_ring(ring: list[list[float]], tol: float = 0.002) -> list[list[float]]:
    if len(ring) <= 6:
        return [[round(p[0], 5), round(p[1], 5)] for p in ring]
    simplified = _douglas_peucker(ring, tol)
    if len(simplified) < 4:
        return [[round(p[0], 5), round(p[1], 5)] for p in ring]
    if simplified[0] != simplified[-1]:
        simplified.append(simplified[0])
    return [[round(p[0], 5), round(p[1], 5)] for p in simplified]


def simplify_geometry(geometry: dict[str, Any], tol: float = 0.002) -> dict[str, Any]:
    gtype = geometry.get("type")
    coords = geometry.get("coordinates") or []
    if gtype == "Polygon":
        return {
            "type": "Polygon",
            "coordinates": [simplify_ring(r, tol) for r in coords],
        }
    if gtype == "MultiPolygon":
        return {
            "type": "MultiPolygon",
            "coordinates": [[simplify_ring(r, tol) for r in poly] for poly in coords],
        }
    return geometry


def stitch_overpass_relation_to_geojson(relation: dict[str, Any]) -> dict[str, Any] | None:
    """Assemble closed outer polygon rings from an Overpass relation with `out geom`."""
    segments: list[list[list[float]]] = []
    for member in relation.get("members", []):
        if member.get("type") == "way" and member.get("role", "outer") in {"outer", ""}:
            geom = member.get("geometry") or []
            if len(geom) >= 2:
                segments.append([[round(pt["lon"], 5), round(pt["lat"], 5)] for pt in geom])

    if not segments:
        return None

    def _pt_key(pt: list[float]) -> tuple[float, float]:
        return (round(pt[0], 5), round(pt[1], 5))

    rings: list[list[list[float]]] = []
    unused = list(segments)

    while unused:
        current = list(unused.pop(0))
        changed = True
        while changed and _pt_key(current[0]) != _pt_key(current[-1]):
            changed = False
            start_k = _pt_key(current[0])
            end_k = _pt_key(current[-1])
            for i, seg in enumerate(unused):
                s0, s1 = _pt_key(seg[0]), _pt_key(seg[-1])
                if s0 == end_k:
                    current.extend(seg[1:])
                    unused.pop(i)
                    changed = True
                    break
                if s1 == end_k:
                    current.extend(list(reversed(seg))[1:])
                    unused.pop(i)
                    changed = True
                    break
                if s1 == start_k:
                    current = seg[:-1] + current
                    unused.pop(i)
                    changed = True
                    break
                if s0 == start_k:
                    current = list(reversed(seg))[:-1] + current
                    unused.pop(i)
                    changed = True
                    break

        if len(current) >= 4:
            if _pt_key(current[0]) != _pt_key(current[-1]):
                current.append(current[0])
            rings.append(simplify_ring(current, tol=0.0015))

    if not rings:
        return None
    if len(rings) == 1:
        return {"type": "Polygon", "coordinates": [rings[0]]}
    return {"type": "MultiPolygon", "coordinates": [[r] for r in rings]}

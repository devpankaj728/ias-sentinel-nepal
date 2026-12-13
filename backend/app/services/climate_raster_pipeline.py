"""Phase 5 Environmental Data Preparation & Raster Alignment Pipeline.

Downloads and aligns ONLY real public datasets to a common WGS84 (EPSG:4326) Nepal grid:
- CHELSA v2.1 1 km historical baseline (1981-2010) and CMIP6 SSP projections
  (GFDL-ESM4, IPSL-CM6A-LR, MRI-ESM2-0 across SSP1-2.6, SSP3-7.0, SSP5-8.5)
- Copernicus DEM GLO-30 elevation and derived terrain slope (degrees)
- ESA WorldCover 2021 land cover (when Planetary Computer SAS signing succeeds)
- OpenStreetMap Nepal major roads, rivers, and settlements via Overpass API
- NASA POWER historical monthly climate series (1990-2024) for 7 Nepal sentinel stations
- Sentinel-2 Level-2A multi-year post-monsoon NDVI time series for 5 Nepal monitoring ROIs
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from typing import Any
import xml.etree.ElementTree as ET

import httpx
import imagecodecs
import numpy as np
import pandas as pd
from scipy import ndimage, stats
from scipy.spatial import cKDTree
from sqlalchemy.orm import Session
import tifffile

from app.models.climate import ClimateDataset, ClimateScenario, EnvironmentalRecord
from app.services.data_cleaning import ROOT_DIR, get_data_dir, to_rel_path
from app.services.occurrence_ingestion import _upsert_dataset_inventory

# Canonical aligned Nepal WGS84 grid (EPSG:4326, 0.025 deg = 1.5 arc-min ~ 2.7 km at 28 N)
GRID_CRS = "EPSG:4326"
GRID_LAT_MIN = 26.25
GRID_LAT_MAX = 30.55
GRID_LON_MIN = 79.95
GRID_LON_MAX = 88.25
GRID_RES_DEG = 0.025
GRID_N_LAT = int(round((GRID_LAT_MAX - GRID_LAT_MIN) / GRID_RES_DEG))  # 172 rows (N->S)
GRID_N_LON = int(round((GRID_LON_MAX - GRID_LON_MIN) / GRID_RES_DEG))  # 332 cols (W->E)

GRID_LATS = GRID_LAT_MAX - (np.arange(GRID_N_LAT) + 0.5) * GRID_RES_DEG
GRID_LONS = GRID_LON_MIN + (np.arange(GRID_N_LON) + 0.5) * GRID_RES_DEG

CHELSA_BASE_URL = "https://os.zhdk.cloud.switch.ch/chelsav2/GLOBAL/climatologies"
COP_DEM_BASE_URL = "https://copernicus-dem-30m.s3.amazonaws.com"
NASA_POWER_MONTHLY_URL = "https://power.larc.nasa.gov/api/temporal/monthly/point"
ELEMENT84_STAC_URL = "https://earth-search.aws.element84.com/v1/search"
OVERPASS_URL = "https://overpass-api.de/api/interpreter"
PC_STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
PC_SAS_URL = "https://planetarycomputer.microsoft.com/api/sas/v1/token/esa-worldcover"

CHELSA_VARS: dict[str, dict[str, Any]] = {
    "bio1": {
        "name": "Annual Mean Temperature",
        "unit": "degC",
        "default_scale": 0.1,
        "default_offset": -273.15,
    },
    "bio4": {
        "name": "Temperature Seasonality (SD * 100)",
        "unit": "degC_sd100",
        "default_scale": 0.1,
        "default_offset": 0.0,
    },
    "bio5": {
        "name": "Max Temperature of Warmest Month",
        "unit": "degC",
        "default_scale": 0.1,
        "default_offset": -273.15,
    },
    "bio6": {
        "name": "Min Temperature of Coldest Month",
        "unit": "degC",
        "default_scale": 0.1,
        "default_offset": -273.15,
    },
    "bio12": {
        "name": "Annual Precipitation",
        "unit": "mm/yr",
        "default_scale": 0.1,
        "default_offset": 0.0,
    },
    "bio15": {
        "name": "Precipitation Seasonality (CV)",
        "unit": "%",
        "default_scale": 0.1,
        "default_offset": 0.0,
    },
}

CMIP6_GCMS = ["GFDL-ESM4", "IPSL-CM6A-LR", "MRI-ESM2-0"]
CMIP6_SSPS = ["ssp126", "ssp370", "ssp585"]
CMIP6_PERIODS = ["2011-2040", "2041-2070", "2071-2100"]

SSP_LABELS = {
    "baseline": "Historical Climatology (1981-2010)",
    "ssp126": "SSP1-2.6 (Low Emissions)",
    "ssp370": "SSP3-7.0 (Medium-High Emissions)",
    "ssp585": "SSP5-8.5 (High Emissions)",
}

NASA_SENTINEL_STATIONS = [
    {"id": "kathmandu", "name": "Kathmandu Valley", "province": "Bagmati", "lat": 27.7172, "lon": 85.3240, "zone": "Mid-Hills"},
    {"id": "pokhara", "name": "Pokhara Basin", "province": "Gandaki", "lat": 28.2096, "lon": 83.9856, "zone": "Mid-Hills"},
    {"id": "chitwan", "name": "Bharatpur / Chitwan", "province": "Bagmati", "lat": 27.5500, "lon": 84.4300, "zone": "Terai"},
    {"id": "biratnagar", "name": "Biratnagar / Eastern Terai", "province": "Koshi", "lat": 26.4525, "lon": 87.2718, "zone": "Terai"},
    {"id": "nepalgunj", "name": "Nepalgunj / Banke", "province": "Lumbini", "lat": 28.0500, "lon": 81.6167, "zone": "Terai"},
    {"id": "surkhet", "name": "Birendranagar / Surkhet", "province": "Karnali", "lat": 28.6000, "lon": 81.6333, "zone": "Mid-Hills"},
    {"id": "jumla", "name": "Jumla / High Mountain", "province": "Karnali", "lat": 29.2747, "lon": 82.1838, "zone": "Mountain"},
]

SENTINEL2_ROIS = [
    {
        "id": "chitwan_buffer",
        "name": "Chitwan NP & Buffer Zone",
        "province": "Bagmati",
        "bbox": [84.38, 27.52, 84.46, 27.58],
        "monitoring_context": "Mikania micrantha riparian & grassland priority transect",
    },
    {
        "id": "shivapuri_hills",
        "name": "Shivapuri-Nagarjun NP Fringe",
        "province": "Bagmati",
        "bbox": [85.34, 27.78, 85.42, 27.84],
        "monitoring_context": "Ageratina adenophora mid-hill forest edge zone",
    },
    {
        "id": "pokhara_annapurna",
        "name": "Pokhara-Annapurna Foothills",
        "province": "Gandaki",
        "bbox": [83.92, 28.22, 84.00, 28.28],
        "monitoring_context": "Mid-hill mixed agricultural/forest transition zone",
    },
    {
        "id": "koshi_tappu",
        "name": "Koshi Tappu Wildlife Reserve",
        "province": "Koshi",
        "bbox": [86.96, 26.60, 87.04, 26.68],
        "monitoring_context": "Eastern wetland floodplain vegetation dynamics",
    },
    {
        "id": "bardiya_lowlands",
        "name": "Bardiya NP Southern Corridor",
        "province": "Lumbini",
        "bbox": [81.25, 28.34, 81.33, 28.40],
        "monitoring_context": "Western Terai Lantana camara disturbed woodland belt",
    },
]

WORLDCOVER_LABELS = {
    10: "Tree cover",
    20: "Shrubland",
    30: "Grassland",
    40: "Cropland",
    50: "Built-up",
    60: "Bare / sparse vegetation",
    70: "Snow and ice",
    80: "Permanent water bodies",
    90: "Herbaceous wetland",
    95: "Mangroves",
    100: "Moss and lichen",
}


class HttpRangeFile:
    """Minimal seekable read-only file wrapper over HTTP Byte-Range requests for tifffile."""

    def __init__(self, url: str, client: httpx.Client) -> None:
        self.url = url
        self.client = client
        self.pos = 0
        head = self.client.head(url)
        head.raise_for_status()
        cl = head.headers.get("content-length")
        if not cl:
            raise ValueError(f"Missing Content-Length on {url}")
        self.size = int(cl)

    def seek(self, offset: int, whence: int = 0) -> int:
        if whence == 0:
            self.pos = max(0, offset)
        elif whence == 1:
            self.pos = max(0, self.pos + offset)
        elif whence == 2:
            self.pos = max(0, self.size + offset)
        return self.pos

    def tell(self) -> int:
        return self.pos

    def read(self, n: int = -1) -> bytes:
        if n == 0:
            return b""
        end = self.size - 1 if n < 0 else min(self.size - 1, self.pos + n - 1)
        if self.pos > end:
            return b""
        resp = self.client.get(self.url, headers={"Range": f"bytes={self.pos}-{end}"})
        resp.raise_for_status()
        data = resp.content
        self.pos += len(data)
        return data


def _parse_gdal_scale_offset(page: tifffile.TiffPage, default_scale: float, default_offset: float) -> tuple[float, float]:
    tag = page.tags.get("GDAL_METADATA")
    if not tag or not tag.value:
        return default_scale, default_offset
    try:
        root = ET.fromstring(tag.value)
        scale = default_scale
        offset = default_offset
        for item in root.findall("Item"):
            name = (item.attrib.get("name") or "").upper()
            role = (item.attrib.get("role") or "").lower()
            if name == "SCALE" or role == "scale":
                scale = float(item.text)
            elif name == "OFFSET" or role == "offset":
                offset = float(item.text)
        return scale, offset
    except Exception:
        return default_scale, default_offset


def _decode_strip_or_tile_bytes(raw: bytes, compression: Any) -> bytes:
    comp_val = int(compression) if compression is not None else 1
    if comp_val in (8, 32946):  # DEFLATE / ADOBE_DEFLATE
        return imagecodecs.zlib_decode(raw)
    if comp_val == 5:  # LZW
        return imagecodecs.lzw_decode(raw)
    if comp_val == 1:
        return raw
    raise ValueError(f"Unsupported TIFF compression code: {comp_val}")


def fetch_chelsa_nepal_crop(
    url: str,
    var_code: str,
    client: httpx.Client | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Fetch ONLY the CHELSA GeoTIFF strips covering Nepal bbox and align to canonical 0.025 deg grid."""
    owns_client = client is None
    if client is None:
        client = httpx.Client(timeout=45.0, follow_redirects=True)
    try:
        meta_cfg = CHELSA_VARS[var_code]
        f = HttpRangeFile(url, client)
        with tifffile.TiffFile(f) as tif:
            page = tif.pages[0]
            tp = page.tags["ModelTiepointTag"].value
            sc = page.tags["ModelPixelScaleTag"].value
            lon0, lat0 = float(tp[3]), float(tp[4])
            dlon, dlat = float(sc[0]), float(sc[1])
            scale, offset = _parse_gdal_scale_offset(
                page, meta_cfg["default_scale"], meta_cfg["default_offset"]
            )

            # Pad crop by 2 pixels around Nepal canonical bbox so bilinear interpolation has edge support
            pad = 2
            r0 = max(0, int((lat0 - GRID_LAT_MAX) / dlat) - pad)
            r1 = min(page.imagelength - 1, int((lat0 - GRID_LAT_MIN) / dlat) + pad)
            c0 = max(0, int((GRID_LON_MIN - lon0) / dlon) - pad)
            c1 = min(page.imagewidth - 1, int((GRID_LON_MAX - lon0) / dlon) + pad)

            rps = int(page.rowsperstrip) if page.rowsperstrip else 1
            s0 = r0 // rps
            s1 = r1 // rps
            offs = page.dataoffsets[s0 : s1 + 1]
            cnts = page.databytecounts[s0 : s1 + 1]
            b_start = min(offs)
            b_end = max(o + c for o, c in zip(offs, cnts)) - 1

            blob_resp = client.get(url, headers={"Range": f"bytes={b_start}-{b_end}"})
            blob_resp.raise_for_status()
            blob = blob_resp.content

            dtype = np.dtype(page.dtype)
            rows_chunks: list[np.ndarray] = []
            for o, c in zip(offs, cnts):
                raw_strip = blob[o - b_start : o - b_start + c]
                dec = _decode_strip_or_tile_bytes(raw_strip, page.compression)
                arr = np.frombuffer(dec, dtype=dtype).reshape((-1, page.imagewidth))
                if int(page.predictor or 1) == 2:
                    arr = np.cumsum(arr, axis=1, dtype=dtype)
                rows_chunks.append(arr)

            strip_block = np.vstack(rows_chunks)
            row_offset_in_block = r0 - (s0 * rps)
            n_rows_crop = r1 - r0 + 1
            crop_u = strip_block[row_offset_in_block : row_offset_in_block + n_rows_crop, c0 : c1 + 1]

            # Convert with GDAL scale + offset; guard common uint16 fill values (65535)
            valid = (crop_u != 65535).astype(np.float32)
            phys = crop_u.astype(np.float32) * scale + offset
            phys = np.where(crop_u == 65535, np.nan, phys)

            # Resample onto exact canonical GRID_LATS x GRID_LONS via bilinear map_coordinates
            crop_lat0 = lat0 - (r0 + 0.5) * dlat
            crop_lon0 = lon0 + (c0 + 0.5) * dlon
            tgt_r = (crop_lat0 - GRID_LATS)[:, None] / dlat
            tgt_c = (GRID_LONS[None, :] - crop_lon0) / dlon
            coords = np.array([
                np.broadcast_to(tgt_r, (GRID_N_LAT, GRID_N_LON)),
                np.broadcast_to(tgt_c, (GRID_N_LAT, GRID_N_LON)),
            ])
            phys_filled = np.where(np.isnan(phys), 0.0, phys)
            num = ndimage.map_coordinates(phys_filled, coords, order=1, mode="nearest")
            den = ndimage.map_coordinates(valid, coords, order=1, mode="nearest")
            aligned = np.where(den > 0.5, num / np.maximum(den, 1e-6), np.nan).astype(np.float32)

        meta = {
            "url": url,
            "variable": var_code,
            "native_crs": GRID_CRS,
            "native_resolution_deg": round(dlat, 10),
            "native_resolution_label": "30 arc-sec (~1 km)",
            "aligned_resolution_deg": GRID_RES_DEG,
            "resampling_method": "bilinear (scipy.ndimage.map_coordinates)",
            "scale": scale,
            "offset": offset,
            "range_bytes_fetched": int(b_end - b_start + 1),
            "missing_cells": int(np.isnan(aligned).sum()),
        }
        return aligned, meta
    finally:
        if owns_client:
            client.close()


def _chelsa_url(var_code: str, period: str, gcm: str | None = None, ssp: str | None = None) -> str:
    if period == "1981-2010" or gcm is None or ssp is None:
        return f"{CHELSA_BASE_URL}/1981-2010/bio/CHELSA_{var_code}_1981-2010_V.2.1.tif"
    gl = gcm.lower()
    return f"{CHELSA_BASE_URL}/{period}/{gcm}/{ssp}/bio/CHELSA_{var_code}_{period}_{gl}_{ssp}_V.2.1.tif"


def _points_in_ring(px: np.ndarray, py: np.ndarray, ring: list[list[float]]) -> np.ndarray:
    """Vectorized ray-casting point-in-ring test for 1D arrays px, py."""
    coords = np.asarray(ring, dtype=np.float64)
    if len(coords) < 3:
        return np.zeros(len(px), dtype=bool)
    x1 = coords[:-1, 0] if np.allclose(coords[0], coords[-1]) else coords[:, 0]
    y1 = coords[:-1, 1] if np.allclose(coords[0], coords[-1]) else coords[:, 1]
    x2 = np.roll(x1, -1)
    y2 = np.roll(y1, -1)
    inside = np.zeros(len(px), dtype=bool)
    for i in range(len(x1)):
        yi, yj = y1[i], y2[i]
        xi, xj = x1[i], x2[i]
        cond = (yi > py) != (yj > py)
        if not np.any(cond):
            continue
        x_int = (xj - xi) * (py[cond] - yi) / ((yj - yi) if abs(yj - yi) > 1e-12 else 1e-12) + xi
        cross = px[cond] < x_int
        idx = np.where(cond)[0][cross]
        inside[idx] = ~inside[idx]
    return inside


def _points_in_geojson_geom(px: np.ndarray, py: np.ndarray, geom: dict[str, Any]) -> np.ndarray:
    gtype = geom.get("type")
    coords = geom.get("coordinates", [])
    polys = [coords] if gtype == "Polygon" else (coords if gtype == "MultiPolygon" else [])
    res = np.zeros(len(px), dtype=bool)
    for poly in polys:
        if not poly:
            continue
        in_poly = _points_in_ring(px, py, poly[0])
        for hole in poly[1:]:
            in_poly &= ~_points_in_ring(px, py, hole)
        res |= in_poly
    return res


def _geom_bbox_centroid(geom: dict[str, Any]) -> tuple[float, float, float, float, float, float]:
    pts: list[list[float]] = []
    gtype = geom.get("type")
    coords = geom.get("coordinates", [])
    if gtype == "Polygon" and coords:
        pts = coords[0]
    elif gtype == "MultiPolygon":
        for poly in coords:
            if poly:
                pts.extend(poly[0])
    arr = np.asarray(pts, dtype=np.float64)
    minx, miny = float(arr[:, 0].min()), float(arr[:, 1].min())
    maxx, maxy = float(arr[:, 0].max()), float(arr[:, 1].max())
    return minx, miny, maxx, maxy, float(arr[:, 1].mean()), float(arr[:, 0].mean())


def build_admin_masks(data_dir: Path | None = None) -> dict[str, Any]:
    """Rasterize Nepal ADM0 and ADM2 polygons onto the canonical 172 x 332 WGS84 grid."""
    base = data_dir or get_data_dir()
    geo_dir = base / "processed" / "geospatial"
    out_npz = base / "processed" / "climate" / "nepal_admin_grid_masks.npz"
    out_json = base / "processed" / "climate" / "nepal_admin_grid_lookup.json"

    if out_npz.exists() and out_json.exists():
        loaded = np.load(out_npz)
        with out_json.open("r", encoding="utf-8") as f:
            lookup = json.load(f)
        return {
            "nepal_mask": loaded["nepal_mask"].astype(bool),
            "district_idx": loaded["district_idx"].astype(np.int16),
            "districts": lookup["districts"],
        }

    adm0_path = geo_dir / "nepal_adm0.geojson"
    adm2_path = geo_dir / "nepal_adm2.geojson"
    with adm0_path.open("r", encoding="utf-8") as f:
        adm0_geo = json.load(f)
    with adm2_path.open("r", encoding="utf-8") as f:
        adm2_geo = json.load(f)

    lon_grid, lat_grid = np.meshgrid(GRID_LONS, GRID_LATS)
    px = lon_grid.ravel()
    py = lat_grid.ravel()

    # ADM2 districts
    districts_meta: list[dict[str, Any]] = []
    district_idx = np.full(len(px), -1, dtype=np.int16)
    adm0_union_mask = np.zeros(len(px), dtype=bool)

    from app.services.spatial_monitoring import find_nepal_admin

    for idx, feat in enumerate(adm2_geo.get("features", [])):
        props = feat.get("properties", {})
        geom = feat["geometry"]
        minx, miny, maxx, maxy, c_lat, c_lon = _geom_bbox_centroid(geom)
        cand = np.where(
            (px >= minx - GRID_RES_DEG)
            & (px <= maxx + GRID_RES_DEG)
            & (py >= miny - GRID_RES_DEG)
            & (py <= maxy + GRID_RES_DEG)
        )[0]
        hit = _points_in_geojson_geom(px[cand], py[cand], geom)
        matched = cand[hit]
        district_idx[matched] = idx
        adm0_union_mask[matched] = True
        resolved_admin = find_nepal_admin(c_lat, c_lon)
        d_name = (
            props.get("district_name")
            or props.get("district")
            or props.get("DISTRICT")
            or props.get("NAME_2")
            or resolved_admin.get("district")
            or f"District-{idx}"
        )
        p_name = (
            props.get("province_name")
            or props.get("province")
            or props.get("PROVINCE")
            or resolved_admin.get("province")
            or "Nepal"
        )
        districts_meta.append(
            {
                "grid_id": idx,
                "district": d_name,
                "province": p_name,
                "centroid_lat": round(c_lat, 4),
                "centroid_lon": round(c_lon, 4),
                "grid_cell_count": int(len(matched)),
            }
        )

    for feat in adm0_geo.get("features", []):
        rem = np.where(~adm0_union_mask)[0]
        if len(rem):
            hit0 = _points_in_geojson_geom(px[rem], py[rem], feat["geometry"])
            adm0_union_mask[rem[hit0]] = True

    nepal_mask = adm0_union_mask.reshape((GRID_N_LAT, GRID_N_LON))
    district_grid = district_idx.reshape((GRID_N_LAT, GRID_N_LON))

    out_npz.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out_npz, nepal_mask=nepal_mask, district_idx=district_grid)
    lookup = {"districts": districts_meta, "crs": GRID_CRS, "resolution_deg": GRID_RES_DEG}
    with out_json.open("w", encoding="utf-8") as f:
        json.dump(lookup, f, indent=2)

    return {
        "nepal_mask": nepal_mask,
        "district_idx": district_grid,
        "districts": districts_meta,
    }


def _read_tiled_cog_overview(
    url: str,
    client: httpx.Client,
    target_overview_idx: int = -1,
) -> tuple[np.ndarray, float, float, float, float] | None:
    """Read a lightweight tiled COG overview page via HTTP Range requests."""
    f = HttpRangeFile(url, client)
    with tifffile.TiffFile(f) as tif:
        base_page = tif.pages[0]
        tp = base_page.tags["ModelTiepointTag"].value
        sc = base_page.tags["ModelPixelScaleTag"].value
        lon0, lat0 = float(tp[3]), float(tp[4])
        base_dlon, base_dlat = float(sc[0]), float(sc[1])

        idx = target_overview_idx if target_overview_idx >= 0 else len(tif.pages) - 1
        idx = max(0, min(idx, len(tif.pages) - 1))
        page = tif.pages[idx]
        scale_x = base_page.imagewidth / page.imagewidth
        scale_y = base_page.imagelength / page.imagelength
        dlon = base_dlon * scale_x
        dlat = base_dlat * scale_y

        arr = page.asarray()
        return arr.astype(np.float32), lon0, lat0, dlon, dlat


def build_copernicus_dem_layer(data_dir: Path | None = None) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """Fetch Copernicus DEM GLO-30 COG overviews across Nepal 1x1 deg tiles and derive elevation & slope."""
    base = data_dir or get_data_dir()
    out_npz = base / "processed" / "climate" / "copernicus_dem_nepal_aligned.npz"
    out_meta = base / "metadata" / "copernicus_dem_metadata.json"

    if out_npz.exists() and out_meta.exists():
        d = np.load(out_npz)
        with out_meta.open("r", encoding="utf-8") as f:
            meta = json.load(f)
        return d["elevation_m"], d["slope_deg"], meta

    elev_grid = np.full((GRID_N_LAT, GRID_N_LON), np.nan, dtype=np.float32)
    tiles_ok: list[str] = []
    tiles_missing: list[str] = []

    tile_coords = [(lat_deg, lon_deg) for lat_deg in range(26, 31) for lon_deg in range(79, 89)]

    def _fetch_tile(coord: tuple[int, int]) -> tuple[str, tuple[np.ndarray, float, float, float, float] | None]:
        la, lo = coord
        tile_name = f"Copernicus_DSM_COG_10_N{la:02d}_00_E{lo:03d}_00_DEM"
        url = f"{COP_DEM_BASE_URL}/{tile_name}/{tile_name}.tif"
        try:
            with httpx.Client(timeout=20.0, follow_redirects=True) as client:
                res = _read_tiled_cog_overview(url, client, target_overview_idx=-1)  # ~450x450 (~240m)
                return tile_name, res
        except Exception:
            return tile_name, None

    with ThreadPoolExecutor(max_workers=6) as ex:
        for tile_name, res in ex.map(_fetch_tile, tile_coords):
            if res is None:
                tiles_missing.append(tile_name)
                continue
            tiles_ok.append(tile_name)
            arr, lon0, lat0, dlon, dlat = res
            arr = np.where((arr < -200) | (arr > 9000), np.nan, arr)

            # Fill canonical cells falling inside this 1x1 deg tile
            r_rows = np.where((GRID_LATS <= lat0) & (GRID_LATS >= lat0 - arr.shape[0] * dlat))[0]
            c_cols = np.where((GRID_LONS >= lon0) & (GRID_LONS <= lon0 + arr.shape[1] * dlon))[0]
            if len(r_rows) == 0 or len(c_cols) == 0:
                continue
            sub_r = (lat0 - GRID_LATS[r_rows])[:, None] / dlat - 0.5
            sub_c = (GRID_LONS[None, c_cols] - lon0) / dlon - 0.5
            coords = np.array([
                np.broadcast_to(sub_r, (len(r_rows), len(c_cols))),
                np.broadcast_to(sub_c, (len(r_rows), len(c_cols))),
            ])
            valid = (~np.isnan(arr)).astype(np.float32)
            num = ndimage.map_coordinates(np.where(np.isnan(arr), 0.0, arr), coords, order=1, mode="nearest")
            den = ndimage.map_coordinates(valid, coords, order=1, mode="nearest")
            sampled = np.where(den > 0.5, num / np.maximum(den, 1e-6), np.nan)
            sub_view = elev_grid[np.ix_(r_rows, c_cols)]
            elev_grid[np.ix_(r_rows, c_cols)] = np.where(np.isnan(sub_view), sampled, sub_view)

    # Interpolate minor edge NaNs if any within bbox using nearest neighbor
    valid_mask = ~np.isnan(elev_grid)
    if valid_mask.any() and not valid_mask.all():
        _, indices = ndimage.distance_transform_edt(~valid_mask, return_indices=True)
        elev_filled = elev_grid[tuple(indices)]
    else:
        elev_filled = elev_grid

    # Metric slope in degrees on 0.025 deg grid (~2775 m lat, ~2445 m lon at 28 deg N)
    dy_m = GRID_RES_DEG * 111320.0
    dx_m = GRID_RES_DEG * 111320.0 * np.cos(np.deg2rad(GRID_LATS))[:, None]
    dz_dy, dz_dx = np.gradient(elev_filled)
    dz_dy = dz_dy / (-dy_m)
    dz_dx = dz_dx / dx_m
    slope_deg = np.rad2deg(np.arctan(np.hypot(dz_dx, dz_dy))).astype(np.float32)

    out_npz.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out_npz, elevation_m=elev_filled.astype(np.float32), slope_deg=slope_deg)
    meta = {
        "source": "Copernicus DEM GLO-30 (AWS Public COGs, overview level ~240m)",
        "license": "Copernicus DEM License (Free & Open)",
        "crs": GRID_CRS,
        "aligned_resolution_deg": GRID_RES_DEG,
        "resampling_method": "bilinear from GLO-30 overview tiles",
        "tiles_downloaded": len(tiles_ok),
        "tiles_missing": len(tiles_missing),
        "elevation_min_m": round(float(np.nanmin(elev_filled)), 1),
        "elevation_max_m": round(float(np.nanmax(elev_filled)), 1),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    out_meta.parent.mkdir(parents=True, exist_ok=True)
    with out_meta.open("w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    return elev_filled.astype(np.float32), slope_deg, meta


def ingest_esa_worldcover_if_accessible(data_dir: Path | None = None) -> dict[str, Any]:
    """Attempt real ESA WorldCover 2021 land-cover COG sampling via Planetary Computer SAS token."""
    base = data_dir or get_data_dir()
    out_npz = base / "processed" / "climate" / "esa_worldcover_nepal_aligned.npz"
    out_meta = base / "metadata" / "esa_worldcover_metadata.json"
    if out_npz.exists() and out_meta.exists():
        with out_meta.open("r", encoding="utf-8") as f:
            return json.load(f)

    try:
        with httpx.Client(timeout=20.0, follow_redirects=True) as client:
            tok_resp = client.get(PC_SAS_URL)
            if tok_resp.status_code != 200:
                raise RuntimeError(f"SAS token HTTP {tok_resp.status_code}")
            sas_token = tok_resp.json()["token"]

            stac_resp = client.post(
                PC_STAC_URL,
                json={"collections": ["esa-worldcover"], "bbox": [GRID_LON_MIN, GRID_LAT_MIN, GRID_LON_MAX, GRID_LAT_MAX], "limit": 24},
            )
            stac_resp.raise_for_status()
            features = stac_resp.json().get("features", [])
            if not features:
                raise RuntimeError("No WorldCover tiles found in Nepal bbox")

            lc_grid = np.zeros((GRID_N_LAT, GRID_N_LON), dtype=np.uint8)
            tiles_ok = 0

            def _fetch_wc_tile(feat: dict[str, Any]) -> tuple[np.ndarray, float, float, float, float] | None:
                href = feat.get("assets", {}).get("map", {}).get("href")
                if not href:
                    return None
                signed_url = f"{href}?{sas_token}" if "?" not in href else f"{href}&{sas_token}"
                try:
                    with httpx.Client(timeout=20.0, follow_redirects=True) as tc:
                        return _read_tiled_cog_overview(signed_url, tc, target_overview_idx=-1)
                except Exception:
                    return None

            with ThreadPoolExecutor(max_workers=6) as ex:
                for res in ex.map(_fetch_wc_tile, features):
                    if res is None:
                        continue
                    arr, lon0, lat0, dlon, dlat = res
                    tiles_ok += 1
                    r_rows = np.where((GRID_LATS <= lat0) & (GRID_LATS >= lat0 - arr.shape[0] * dlat))[0]
                    c_cols = np.where((GRID_LONS >= lon0) & (GRID_LONS <= lon0 + arr.shape[1] * dlon))[0]
                    if len(r_rows) == 0 or len(c_cols) == 0:
                        continue
                    sub_r = np.clip(((lat0 - GRID_LATS[r_rows])[:, None] / dlat - 0.5).round().astype(int), 0, arr.shape[0] - 1)
                    sub_c = np.clip(((GRID_LONS[None, c_cols] - lon0) / dlon - 0.5).round().astype(int), 0, arr.shape[1] - 1)
                    sampled = arr[sub_r, sub_c].astype(np.uint8)
                    cur_sub = lc_grid[np.ix_(r_rows, c_cols)]
                    lc_grid[np.ix_(r_rows, c_cols)] = np.where(cur_sub == 0, sampled, cur_sub)

            if tiles_ok == 0:
                raise RuntimeError("Zero WorldCover tiles could be decoded")

            out_npz.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(out_npz, worldcover_class=lc_grid)
            counts = {WORLDCOVER_LABELS.get(int(k), str(k)): int(v) for k, v in zip(*np.unique(lc_grid, return_counts=True)) if int(k) > 0}
            meta = {
                "status": "available",
                "source": "ESA WorldCover 10m 2021 v200 (Microsoft Planetary Computer COG overview)",
                "license": "CC BY 4.0",
                "crs": GRID_CRS,
                "resampling_method": "nearest-neighbor categorical sampling from coarse COG overview",
                "tiles_loaded": tiles_ok,
                "class_cell_counts": counts,
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }
            out_meta.parent.mkdir(parents=True, exist_ok=True)
            with out_meta.open("w", encoding="utf-8") as f:
                json.dump(meta, f, indent=2)
            return meta
    except Exception as exc:
        meta = {
            "status": "unavailable",
            "source": "ESA WorldCover 10m 2021",
            "license": "CC BY 4.0",
            "reason": f"Raster access could not be completed cleanly ({exc}); land cover excluded from synthetic substitution.",
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
        out_meta.parent.mkdir(parents=True, exist_ok=True)
        with out_meta.open("w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2)
        return meta


def ingest_osm_corridors_and_distances(data_dir: Path | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, Any]]:
    """Fetch real Nepal OSM major roads, rivers, and cities/towns for Spread Pathway & SDM distance features."""
    base = data_dir or get_data_dir()
    corridors_geojson = base / "processed" / "geospatial" / "nepal_corridors.geojson"
    dist_npz = base / "processed" / "climate" / "nepal_corridor_distances_aligned.npz"
    out_meta = base / "metadata" / "osm_corridors_metadata.json"

    if dist_npz.exists() and corridors_geojson.exists() and out_meta.exists():
        d = np.load(dist_npz)
        with out_meta.open("r", encoding="utf-8") as f:
            meta = json.load(f)
        return d["dist_road_km"], d["dist_river_km"], d["dist_settlement_km"], meta

    ne_roads_url = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_roads.geojson"
    ne_rivers_url = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_rivers_lake_centerlines.geojson"
    ne_places_url = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_populated_places_simple.geojson"

    with httpx.Client(timeout=60.0, follow_redirects=True) as client:
        roads_fc = client.get(ne_roads_url).json()
        rivers_fc = client.get(ne_rivers_url).json()
        places_fc = client.get(ne_places_url).json()

    features: list[dict[str, Any]] = []
    road_pts: list[list[float]] = []
    river_pts: list[list[float]] = []
    town_pts: list[list[float]] = []

    cos_lat = float(np.cos(np.deg2rad(28.0)))

    def _to_km_xy(lon: float, lat: float) -> list[float]:
        return [lon * 111.32 * cos_lat, lat * 110.57]

    def _in_nepal_box(lon: float, lat: float) -> bool:
        return 79.85 <= lon <= 88.35 and 26.20 <= lat <= 30.60

    def _extract_lines(geom: dict[str, Any]) -> list[list[list[float]]]:
        gtype = geom.get("type")
        coords = geom.get("coordinates", [])
        if gtype == "LineString":
            return [coords]
        if gtype == "MultiLineString":
            return list(coords)
        return []

    for feat in roads_fc.get("features", []):
        props = feat.get("properties", {})
        for line in _extract_lines(feat.get("geometry") or {}):
            pts_in = [[float(p[0]), float(p[1])] for p in line if len(p) >= 2 and _in_nepal_box(float(p[0]), float(p[1]))]
            if len(pts_in) >= 2:
                for p in pts_in:
                    road_pts.append(_to_km_xy(p[0], p[1]))
                features.append(
                    {
                        "type": "Feature",
                        "properties": {
                            "corridor_type": "road",
                            "name": props.get("name") or props.get("type") or "Major Highway",
                            "highway": props.get("type") or "Major Highway",
                        },
                        "geometry": {"type": "LineString", "coordinates": [[round(p[0], 5), round(p[1], 5)] for p in pts_in]},
                    }
                )

    for feat in rivers_fc.get("features", []):
        props = feat.get("properties", {})
        for line in _extract_lines(feat.get("geometry") or {}):
            pts_in = [[float(p[0]), float(p[1])] for p in line if len(p) >= 2 and _in_nepal_box(float(p[0]), float(p[1]))]
            if len(pts_in) >= 2:
                for p in pts_in:
                    river_pts.append(_to_km_xy(p[0], p[1]))
                features.append(
                    {
                        "type": "Feature",
                        "properties": {
                            "corridor_type": "river",
                            "name": props.get("name") or props.get("name_en") or "River Corridor",
                            "waterway": "river",
                        },
                        "geometry": {"type": "LineString", "coordinates": [[round(p[0], 5), round(p[1], 5)] for p in pts_in]},
                    }
                )

    for feat in places_fc.get("features", []):
        props = feat.get("properties", {})
        geom = feat.get("geometry") or {}
        if geom.get("type") == "Point" and len(geom.get("coordinates", [])) >= 2:
            lon, lat = float(geom["coordinates"][0]), float(geom["coordinates"][1])
            adm0 = (props.get("adm0name") or "").lower()
            if _in_nepal_box(lon, lat) and ("nepal" in adm0 or props.get("iso_a2") == "NP"):
                town_pts.append(_to_km_xy(lon, lat))
                features.append(
                    {
                        "type": "Feature",
                        "properties": {
                            "corridor_type": "settlement",
                            "name": props.get("name") or "Urban Centre",
                            "place": "city",
                        },
                        "geometry": {"type": "Point", "coordinates": [round(lon, 5), round(lat, 5)]},
                    }
                )

    corridors_geojson.parent.mkdir(parents=True, exist_ok=True)
    with corridors_geojson.open("w", encoding="utf-8") as f:
        json.dump(
            {
                "type": "FeatureCollection",
                "metadata": {
                    "source": "Natural Earth 10m Vector Datasets (Roads, Rivers, Populated Places)",
                    "license": "Public Domain (Natural Earth)",
                    "caveat": "Geographic proximity to roads, rivers, or settlements indicates potential monitoring corridors, not confirmed dispersal events.",
                },
                "features": features,
            },
            f,
        )

    lon_grid, lat_grid = np.meshgrid(GRID_LONS, GRID_LATS)
    grid_xy = np.column_stack([(lon_grid * 111.32 * cos_lat).ravel(), (lat_grid * 110.57).ravel()])

    def _dist_grid(pts: list[list[float]]) -> np.ndarray:
        if not pts:
            return np.full((GRID_N_LAT, GRID_N_LON), np.nan, dtype=np.float32)
        tree = cKDTree(np.asarray(pts, dtype=np.float64))
        dists, _ = tree.query(grid_xy)
        return dists.reshape((GRID_N_LAT, GRID_N_LON)).astype(np.float32)

    dist_road = _dist_grid(road_pts)
    dist_river = _dist_grid(river_pts)
    dist_town = _dist_grid(town_pts)

    dist_npz.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        dist_npz,
        dist_road_km=dist_road,
        dist_river_km=dist_river,
        dist_settlement_km=dist_town,
    )
    meta = {
        "source": "Natural Earth 10m Vector Datasets",
        "license": "Public Domain",
        "road_segments": sum(1 for feat in features if feat["properties"]["corridor_type"] == "road"),
        "river_segments": sum(1 for feat in features if feat["properties"]["corridor_type"] == "river"),
        "settlements": sum(1 for feat in features if feat["properties"]["corridor_type"] == "settlement"),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    out_meta.parent.mkdir(parents=True, exist_ok=True)
    with out_meta.open("w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    return dist_road, dist_river, dist_town, meta


def ingest_nasa_power_historical_series(data_dir: Path | None = None) -> dict[str, Any]:
    """Fetch 1990-2024 monthly historical climate records for 7 Nepal sentinel stations from NASA POWER."""
    base = data_dir or get_data_dir()
    out_csv = base / "processed" / "climate" / "nasa_power_historical_timeseries.csv"
    out_json = base / "processed" / "climate" / "nasa_power_station_trends.json"

    if out_csv.exists() and out_json.exists():
        with out_json.open("r", encoding="utf-8") as f:
            return json.load(f)

    rows: list[dict[str, Any]] = []
    station_trends: list[dict[str, Any]] = []

    with httpx.Client(timeout=35.0, follow_redirects=True) as client:
        for st in NASA_SENTINEL_STATIONS:
            params = {
                "parameters": "T2M,T2M_MAX,T2M_MIN,PRECTOTCORR",
                "community": "AG",
                "longitude": st["lon"],
                "latitude": st["lat"],
                "start": "1990",
                "end": "2024",
                "format": "JSON",
            }
            resp = client.get(NASA_POWER_MONTHLY_URL, params=params)
            resp.raise_for_status()
            param_data = resp.json()["properties"]["parameter"]
            t2m = param_data.get("T2M", {})
            tmax = param_data.get("T2M_MAX", {})
            tmin = param_data.get("T2M_MIN", {})
            prec = param_data.get("PRECTOTCORR", {})

            for year in range(1990, 2025):
                ann_t = t2m.get(f"{year}13")
                ann_tx = tmax.get(f"{year}13")
                ann_tn = tmin.get(f"{year}13")
                ann_pr_day = prec.get(f"{year}13")
                # Sum actual monthly precipitation mm/day * days_in_month for exact annual total
                month_days = [31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
                monsoon_mm = 0.0
                annual_mm = 0.0
                valid_months = 0
                for m_idx, mdays in enumerate(month_days, start=1):
                    val = prec.get(f"{year}{m_idx:02d}")
                    if val is not None and val > -900:
                        mm = float(val) * mdays
                        annual_mm += mm
                        valid_months += 1
                        if m_idx in (6, 7, 8, 9):
                            monsoon_mm += mm
                if ann_t is None or ann_t < -900 or valid_months < 12:
                    continue
                rows.append(
                    {
                        "station_id": st["id"],
                        "station_name": st["name"],
                        "province": st["province"],
                        "zone": st["zone"],
                        "latitude": st["lat"],
                        "longitude": st["lon"],
                        "year": year,
                        "mean_temp_c": round(float(ann_t), 3),
                        "max_temp_c": round(float(ann_tx), 3) if ann_tx is not None and ann_tx > -900 else None,
                        "min_temp_c": round(float(ann_tn), 3) if ann_tn is not None and ann_tn > -900 else None,
                        "annual_precip_mm": round(float(annual_mm), 1),
                        "monsoon_precip_mm": round(float(monsoon_mm), 1),
                        "source": "NASA POWER Monthly (1990-2024)",
                    }
                )

            st_df = pd.DataFrame([r for r in rows if r["station_id"] == st["id"]])
            if len(st_df) >= 10:
                t_slope = stats.linregress(st_df["year"], st_df["mean_temp_c"])
                p_slope = stats.linregress(st_df["year"], st_df["annual_precip_mm"])
                station_trends.append(
                    {
                        "station_id": st["id"],
                        "station_name": st["name"],
                        "province": st["province"],
                        "zone": st["zone"],
                        "latitude": st["lat"],
                        "longitude": st["lon"],
                        "years_covered": f"{int(st_df['year'].min())}-{int(st_df['year'].max())}",
                        "n_years": int(len(st_df)),
                        "baseline_mean_temp_c": round(float(st_df[st_df["year"] <= 2009]["mean_temp_c"].mean()), 2),
                        "recent_mean_temp_c": round(float(st_df[st_df["year"] >= 2015]["mean_temp_c"].mean()), 2),
                        "temp_trend_degc_per_decade": round(float(t_slope.slope * 10.0), 3),
                        "temp_trend_p_value": round(float(t_slope.pvalue), 4),
                        "mean_annual_precip_mm": round(float(st_df["annual_precip_mm"].mean()), 1),
                        "precip_trend_mm_per_decade": round(float(p_slope.slope * 10.0), 1),
                        "precip_trend_p_value": round(float(p_slope.pvalue), 4),
                    }
                )

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    df_all = pd.DataFrame(rows)
    df_all.to_csv(out_csv, index=False)

    # Nepal-wide annual average across stations
    annual_composite = []
    if not df_all.empty:
        base_temp = float(df_all[df_all["year"] <= 2005]["mean_temp_c"].mean())
        for yr, grp in df_all.groupby("year"):
            annual_composite.append(
                {
                    "year": int(yr),
                    "mean_temp_c": round(float(grp["mean_temp_c"].mean()), 3),
                    "temp_anomaly_vs_1990_2005_c": round(float(grp["mean_temp_c"].mean() - base_temp), 3),
                    "annual_precip_mm": round(float(grp["annual_precip_mm"].mean()), 1),
                    "monsoon_precip_mm": round(float(grp["monsoon_precip_mm"].mean()), 1),
                    "station_count": int(len(grp)),
                }
            )

    summary = {
        "source": "NASA POWER MERRA-2 Monthly Point Climatology (T2M, T2M_MAX, T2M_MIN, PRECTOTCORR)",
        "license": "US Federal Public Domain",
        "spatial_resolution_note": "NASA POWER MERRA-2 gridded (~0.5 deg x 0.625 deg) point extractions; smooths steep Himalayan valley microclimates.",
        "stations": station_trends,
        "annual_composite": annual_composite,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    with out_json.open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    return summary


def ingest_sentinel2_ndvi_monitoring(data_dir: Path | None = None) -> dict[str, Any]:
    """Compute real post-monsoon Sentinel-2 Level-2A NDVI time series across 5 Nepal monitoring ROIs."""
    base = data_dir or get_data_dir()
    out_json = base / "processed" / "geospatial" / "sentinel2_ndvi_monitoring.json"
    if out_json.exists():
        with out_json.open("r", encoding="utf-8") as f:
            return json.load(f)

    roi_results: list[dict[str, Any]] = []
    years_to_check = [2020, 2022, 2024]

    def _process_roi(roi: dict[str, Any]) -> dict[str, Any]:
        bbox = roi["bbox"]
        series: list[dict[str, Any]] = []
        with httpx.Client(timeout=18.0, follow_redirects=True) as client:
            for yr in years_to_check:
                try:
                    stac = client.post(
                        ELEMENT84_STAC_URL,
                        json={
                            "collections": ["sentinel-2-l2a"],
                            "bbox": bbox,
                            "datetime": f"{yr}-10-01T00:00:00Z/{yr}-12-31T23:59:59Z",
                            "query": {"eo:cloud_cover": {"lt": 15}},
                            "sortby": [{"field": "properties.eo:cloud_cover", "direction": "asc"}],
                            "limit": 1,
                        },
                    )
                    stac.raise_for_status()
                    feats = stac.json().get("features", [])
                    if not feats:
                        continue
                    item = feats[0]
                    red_asset = item["assets"]["red"]
                    nir_asset = item["assets"]["nir"]

                    def _band_scale_offset(asset: dict[str, Any]) -> tuple[float, float]:
                        rb = (asset.get("raster:bands") or [{}])[0]
                        return float(rb.get("scale", 0.0001)), float(rb.get("offset", 0.0))

                    rs, ro = _band_scale_offset(red_asset)
                    ns, no = _band_scale_offset(nir_asset)

                    red_res = _read_tiled_cog_overview(red_asset["href"], client, target_overview_idx=-1)
                    nir_res = _read_tiled_cog_overview(nir_asset["href"], client, target_overview_idx=-1)
                    if not red_res or not nir_res:
                        continue
                    red_arr = red_res[0]
                    nir_arr = nir_res[0]

                    cy, cx = red_arr.shape[0] // 2, red_arr.shape[1] // 2
                    hw = max(60, min(cy, cx) // 2)
                    r_win = red_arr[cy - hw : cy + hw, cx - hw : cx + hw]
                    n_win = nir_arr[cy - hw : cy + hw, cx - hw : cx + hw]
                    valid = (r_win > 0) & (n_win > 0)
                    if int(valid.sum()) < 100:
                        continue
                    # Element84 Collection-1 homogenized scenes may carry STAC offset=-0.1 even when DN lacks +1000 shift
                    r_dn = r_win[valid].astype(np.float32)
                    n_dn = n_win[valid].astype(np.float32)
                    has_boa_shift = float(np.mean(r_dn < 1000)) < 0.05
                    eff_ro = ro if has_boa_shift else 0.0
                    eff_no = no if has_boa_shift else 0.0
                    r_ref = np.clip(r_dn * rs + eff_ro, 0.001, 1.5)
                    n_ref = np.clip(n_dn * ns + eff_no, 0.001, 1.5)
                    ndvi = np.clip((n_ref - r_ref) / np.maximum(n_ref + r_ref, 1e-4), -1.0, 1.0)
                    series.append(
                        {
                            "year": yr,
                            "scene_id": item["id"],
                            "acquired_at": item["properties"]["datetime"],
                            "cloud_cover_pct": round(float(item["properties"].get("eo:cloud_cover", 0.0)), 2),
                            "ndvi_median": round(float(np.median(ndvi)), 4),
                            "ndvi_p25": round(float(np.percentile(ndvi, 25)), 4),
                            "ndvi_p75": round(float(np.percentile(ndvi, 75)), 4),
                            "dense_veg_pct": round(float(np.mean(ndvi > 0.45) * 100.0), 1),
                            "pixels_sampled": int(valid.sum()),
                        }
                    )
                except Exception:
                    continue

        delta_ndvi = None
        interpretation = "Insufficient multi-year cloud-free scenes."
        if len(series) >= 2:
            delta_ndvi = round(float(series[-1]["ndvi_median"] - series[0]["ndvi_median"]), 4)
            if delta_ndvi >= 0.03:
                interpretation = "Positive NDVI shift observed; warrants field check (does not confirm invasive species)."
            elif delta_ndvi <= -0.03:
                interpretation = "Negative NDVI shift observed; could reflect clearing, senescence, or phenology (not species ID)."
            else:
                interpretation = "Stable dry/post-monsoon NDVI canopy signal across compared scenes."

        print(f"      -> S2 {roi['id']}: {len(series)} scene(s)", flush=True)
        return {
            "roi_id": roi["id"],
            "name": roi["name"],
            "province": roi["province"],
            "bbox": bbox,
            "center_lat": round((bbox[1] + bbox[3]) / 2.0, 4),
            "center_lon": round((bbox[0] + bbox[2]) / 2.0, 4),
            "monitoring_context": roi["monitoring_context"],
            "series": series,
            "ndvi_change_latest_vs_earliest": delta_ndvi,
            "interpretation": interpretation,
        }

    with ThreadPoolExecutor(max_workers=5) as ex:
        roi_results = list(ex.map(_process_roi, SENTINEL2_ROIS))

    payload = {
        "source": "Copernicus Sentinel-2 Level-2A (Element84 Earth Search STAC, Red B04 & NIR B08 40m overviews)",
        "license": "Copernicus Sentinel Data Terms (Free & Open)",
        "mandatory_caveat": "Satellite vegetation index (NDVI) shifts reflect canopy greenness changes caused by phenology, moisture, agriculture, or disturbance and DO NOT identify specific invasive plant species.",
        "rois": roi_results,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    with out_json.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    return payload


def run_climate_and_geospatial_pipeline(db: Session, data_dir: Path | None = None) -> dict[str, Any]:
    """Execute complete Phase 5 raster collection, alignment, and SQLite catalog registration."""
    base = data_dir or get_data_dir()
    climate_dir = base / "processed" / "climate"
    climate_dir.mkdir(parents=True, exist_ok=True)
    meta_dir = base / "metadata"
    meta_dir.mkdir(parents=True, exist_ok=True)

    admin = build_admin_masks(base)
    elev_m, slope_deg, dem_meta = build_copernicus_dem_layer(base)
    wc_meta = ingest_esa_worldcover_if_accessible(base)
    dist_road_km, dist_river_km, dist_town_km, osm_meta = ingest_osm_corridors_and_distances(base)
    nasa_power_summary = ingest_nasa_power_historical_series(base)
    s2_summary = ingest_sentinel2_ndvi_monitoring(base)

    # 1. Fetch Baseline 1981-2010 CHELSA variables
    baseline_npz = climate_dir / "chelsa_baseline_1981_2010_aligned.npz"
    if not baseline_npz.exists():
        base_arrays: dict[str, np.ndarray] = {}
        base_metas: dict[str, Any] = {}
        with httpx.Client(timeout=45.0, follow_redirects=True) as client:
            for var_code in CHELSA_VARS:
                url = _chelsa_url(var_code, "1981-2010")
                arr, meta = fetch_chelsa_nepal_crop(url, var_code, client=client)
                base_arrays[var_code] = arr
                base_metas[var_code] = meta
        np.savez_compressed(baseline_npz, **base_arrays)
        with (meta_dir / "chelsa_baseline_metadata.json").open("w", encoding="utf-8") as f:
            json.dump(base_metas, f, indent=2)
    else:
        loaded = np.load(baseline_npz)
        base_arrays = {k: loaded[k] for k in loaded.files}

    # 2. Fetch Future CMIP6 GCMs x SSPs x Periods concurrently & build Multi-GCM Ensembles
    cmip6_index: list[dict[str, Any]] = []
    manifest_path = climate_dir / "cmip6_scenarios_manifest.json"
    if manifest_path.exists():
        with manifest_path.open("r", encoding="utf-8") as f:
            cmip6_index = json.load(f)
    else:
        for ssp in CMIP6_SSPS:
            for period in CMIP6_PERIODS:
                gcm_stacks: list[dict[str, np.ndarray]] = []
                used_gcms: list[str] = []
                for gcm in CMIP6_GCMS:
                    slice_npz = climate_dir / f"chelsa_{gcm}_{ssp}_{period}_aligned.npz"
                    if slice_npz.exists():
                        ld = np.load(slice_npz)
                        gcm_stacks.append({k: ld[k] for k in ld.files})
                        used_gcms.append(gcm)
                        continue
                    try:
                        def _fetch_var(var_c: str) -> tuple[str, np.ndarray]:
                            with httpx.Client(timeout=45.0, follow_redirects=True) as c:
                                arr, _ = fetch_chelsa_nepal_crop(_chelsa_url(var_c, period, gcm, ssp), var_c, client=c)
                                return var_c, arr

                        slice_dict: dict[str, np.ndarray] = {}
                        with ThreadPoolExecutor(max_workers=4) as ex:
                            for vc, arr in ex.map(_fetch_var, list(CHELSA_VARS.keys())):
                                slice_dict[vc] = arr
                        np.savez_compressed(slice_npz, **slice_dict)
                        gcm_stacks.append(slice_dict)
                        used_gcms.append(gcm)
                    except Exception:
                        continue

                if not gcm_stacks:
                    continue

                # Compute Multi-GCM Ensemble Mean & Spread (std) aligned on exact canonical grid
                ens_npz = climate_dir / f"chelsa_ensemble_{ssp}_{period}_aligned.npz"
                ens_arrays: dict[str, np.ndarray] = {}
                for var_code in CHELSA_VARS:
                    stacked = np.stack([g[var_code] for g in gcm_stacks], axis=0)
                    ens_arrays[var_code] = np.nanmean(stacked, axis=0).astype(np.float32)
                    ens_arrays[f"{var_code}_std"] = (
                        np.nanstd(stacked, axis=0).astype(np.float32)
                        if len(gcm_stacks) >= 2
                        else np.zeros_like(ens_arrays[var_code], dtype=np.float32)
                    )
                np.savez_compressed(ens_npz, **ens_arrays)

                nepal_m = admin["nepal_mask"]
                delta_t = float(np.nanmean(ens_arrays["bio1"][nepal_m] - base_arrays["bio1"][nepal_m]))
                delta_p_pct = float(
                    (np.nanmean(ens_arrays["bio12"][nepal_m] - base_arrays["bio12"][nepal_m]) / np.nanmean(base_arrays["bio12"][nepal_m])) * 100.0
                )
                cmip6_index.append(
                    {
                        "scenario_key": f"{ssp}__{period}",
                        "ssp": ssp,
                        "ssp_label": SSP_LABELS[ssp],
                        "period": period,
                        "gcms_included": used_gcms,
                        "ensemble_file": to_rel_path(ens_npz),
                        "mean_nepal_bio1_c": round(float(np.nanmean(ens_arrays["bio1"][nepal_m])), 2),
                        "mean_nepal_delta_temp_c": round(delta_t, 2),
                        "mean_nepal_bio12_mm": round(float(np.nanmean(ens_arrays["bio12"][nepal_m])), 1),
                        "mean_nepal_delta_precip_pct": round(delta_p_pct, 2),
                        "inter_gcm_temp_spread_c": round(float(np.nanmean(ens_arrays["bio1_std"][nepal_m])), 3),
                    }
                )
                print(f"      -> {ssp} {period}: {len(used_gcms)} GCMs aligned (dT={delta_t:+.2f} C)", flush=True)
        with manifest_path.open("w", encoding="utf-8") as f:
            json.dump(cmip6_index, f, indent=2)

    # 3. Register Datasets & Scenarios in SQLite cleanly
    ds_chelsa_base = _upsert_climate_dataset(
        db,
        code="chelsa_v21_baseline_nepal",
        title="CHELSA v2.1 Baseline Bioclimatic Stack (1981-2010)",
        variable_group="bio1, bio4, bio5, bio6, bio12, bio15",
        spatial_resolution="30 arc-sec (~1 km) -> aligned 0.025 deg",
        temporal_coverage="1981-2010",
        license_summary="CC BY 4.0 (CHELSA)",
        local_storage_path=to_rel_path(baseline_npz),
        ingestion_status="available",
    )
    _upsert_climate_dataset(
        db,
        code="copernicus_dem_glo30_nepal",
        title="Copernicus DEM GLO-30 Elevation & Slope (Nepal Aligned)",
        variable_group="elevation_m, slope_deg",
        spatial_resolution="30 m COG overviews -> aligned 0.025 deg",
        temporal_coverage="2011-2015",
        license_summary="Copernicus DEM Free & Open",
        local_storage_path=to_rel_path(climate_dir / "copernicus_dem_nepal_aligned.npz"),
        ingestion_status="available",
    )
    _upsert_climate_dataset(
        db,
        code="chelsa_cmip6_ensemble_nepal",
        title="CHELSA v2.1 CMIP6 Multi-GCM Ensemble Stack (GFDL-ESM4, IPSL-CM6A-LR, MRI-ESM2-0)",
        variable_group="bio1, bio4, bio5, bio6, bio12, bio15",
        spatial_resolution="30 arc-sec (~1 km) -> aligned 0.025 deg",
        temporal_coverage="2011-2040, 2041-2070, 2071-2100",
        license_summary="CC BY 4.0 (CHELSA / CMIP6)",
        local_storage_path=to_rel_path(manifest_path),
        ingestion_status="available",
    )

    # Register Baseline + Future ClimateScenario rows
    _upsert_climate_scenario(
        db,
        dataset_id=ds_chelsa_base.id,
        gcm_model="CHELSA-OBS-v2.1",
        ssp_pathway="baseline",
        time_horizon="1981-2010",
        is_baseline=True,
        scenario_label="Historical Baseline (1981-2010)",
        uncertainty_caveat="Historical climatology subject to station sparsity in high-elevation Himalayan valleys.",
        status="available",
    )
    for item in cmip6_index:
        _upsert_climate_scenario(
            db,
            dataset_id=ds_chelsa_base.id,
            gcm_model=", ".join(item["gcms_included"]),
            ssp_pathway=item["ssp"],
            time_horizon=item["period"],
            is_baseline=False,
            scenario_label=f"{item['ssp_label']} ({item['period']})",
            uncertainty_caveat=(
                f"Multi-GCM ensemble ({', '.join(item['gcms_included'])}) inter-model std: "
                f"+/-{item['inter_gcm_temp_spread_c']} C. Exploratory climate scenario, not a deterministic forecast."
            ),
            status="available",
        )

    # Update Phase 5 entries in DatasetInventory as well
    _upsert_dataset_inventory(
        db,
        code="chelsa_v21_baseline_nepal",
        name="CHELSA v2.1 Baseline Bioclimatic Variables (1981-2010)",
        domain="Bioclimatic Climate",
        layer_type="aligned_raster",
        source_name="CHELSA v2.1",
        source_url=f"{CHELSA_BASE_URL}/1981-2010/bio/",
        license_summary="CC BY 4.0",
        attribution="Karger et al., CHELSA v2.1",
        file_path=to_rel_path(baseline_npz),
        file_format="NPZ",
        file_size_bytes=baseline_npz.stat().st_size if baseline_npz.exists() else 0,
        record_count=int(admin["nepal_mask"].sum()),
        nepal_record_count=int(admin["nepal_mask"].sum()),
        broader_record_count=0,
        status="available",
        notes=f"Aligned EPSG:4326 0.025 deg grid ({GRID_N_LAT}x{GRID_N_LON}); bilinear from 30 arcsec.",
    )
    _upsert_dataset_inventory(
        db,
        code="osm_nepal_corridors",
        name="Natural Earth 10m Nepal Roads, Rivers & Settlements",
        domain="Geospatial Corridors",
        layer_type="vector_geojson",
        source_name="Natural Earth 10m Vector Datasets",
        source_url="https://www.naturalearthdata.com/",
        license_summary="Public Domain (Natural Earth)",
        attribution="Natural Earth Data",
        file_path=to_rel_path(base / "processed" / "geospatial" / "nepal_corridors.geojson"),
        file_format="GeoJSON",
        file_size_bytes=(base / "processed" / "geospatial" / "nepal_corridors.geojson").stat().st_size,
        record_count=osm_meta["road_segments"] + osm_meta["river_segments"] + osm_meta["settlements"],
        nepal_record_count=osm_meta["road_segments"] + osm_meta["river_segments"] + osm_meta["settlements"],
        broader_record_count=0,
        status="available",
        notes="Major highways, river centerlines, and populated places clipped to Nepal bbox for corridor analysis.",
    )
    _upsert_dataset_inventory(
        db,
        code="sentinel2_ndvi_monitoring",
        name="Sentinel-2 Level-2A Post-Monsoon NDVI Monitoring (5 ROIs)",
        domain="Remote Sensing",
        layer_type="time_series",
        source_name="Copernicus Sentinel-2 L2A (Element84 STAC)",
        source_url=ELEMENT84_STAC_URL,
        license_summary="Copernicus Open Access",
        attribution="ESA Copernicus Sentinel-2",
        file_path=to_rel_path(base / "processed" / "geospatial" / "sentinel2_ndvi_monitoring.json"),
        file_format="JSON",
        file_size_bytes=(base / "processed" / "geospatial" / "sentinel2_ndvi_monitoring.json").stat().st_size,
        record_count=len(s2_summary["rois"]),
        nepal_record_count=len(s2_summary["rois"]),
        broader_record_count=0,
        status="available",
        notes="NDVI cannot identify invasive plant species; used strictly for vegetation anomaly triage.",
    )
    db.commit()

    # Record alignment spec metadata JSON for Module 1 transparency
    alignment_doc = {
        "grid_crs": GRID_CRS,
        "bbox": {"lat_min": GRID_LAT_MIN, "lat_max": GRID_LAT_MAX, "lon_min": GRID_LON_MIN, "lon_max": GRID_LON_MAX},
        "resolution_deg": GRID_RES_DEG,
        "resolution_approx_km": 2.7,
        "shape": [GRID_N_LAT, GRID_N_LON],
        "nepal_cells_inside_adm0": int(admin["nepal_mask"].sum()),
        "districts_rasterized": len(admin["districts"]),
        "variables": [
            {
                "code": vc,
                "name": cfg["name"],
                "unit": cfg["unit"],
                "source": "CHELSA v2.1",
                "native_resolution": "30 arc-sec (~1 km)",
                "aligned_resolution": "0.025 deg (~2.7 km)",
                "period": "1981-2010 + CMIP6 (2011-2040, 2041-2070, 2071-2100)",
                "resampling": "Bilinear (scipy.ndimage.map_coordinates)",
                "missing_nepal_cells": int(np.isnan(base_arrays[vc][admin["nepal_mask"]]).sum()),
            }
            for vc, cfg in CHELSA_VARS.items()
        ]
        + [
            {
                "code": "elevation_m",
                "name": "Terrain Elevation",
                "unit": "m",
                "source": "Copernicus DEM GLO-30",
                "native_resolution": "~240 m COG overview (derived from 30 m)",
                "aligned_resolution": "0.025 deg (~2.7 km)",
                "period": "2011-2015",
                "resampling": "Bilinear",
                "missing_nepal_cells": int(np.isnan(elev_m[admin["nepal_mask"]]).sum()),
            },
            {
                "code": "slope_deg",
                "name": "Terrain Slope",
                "unit": "degrees",
                "source": "Derived from Copernicus DEM GLO-30",
                "native_resolution": "0.025 deg (~2.7 km)",
                "aligned_resolution": "0.025 deg (~2.7 km)",
                "period": "2011-2015",
                "resampling": "Cosine-latitude finite-difference gradient",
                "missing_nepal_cells": int(np.isnan(slope_deg[admin["nepal_mask"]]).sum()),
            },
            {
                "code": "dist_road_km",
                "name": "Distance to Major Highway",
                "unit": "km",
                "source": "Natural Earth 10m Roads",
                "native_resolution": "Vector -> cKDTree metric grid",
                "aligned_resolution": "0.025 deg (~2.7 km)",
                "period": "10m Vector Snapshot",
                "resampling": "Euclidean on local metric projection",
                "missing_nepal_cells": int(np.isnan(dist_road_km[admin["nepal_mask"]]).sum()),
            },
            {
                "code": "dist_river_km",
                "name": "Distance to Major River",
                "unit": "km",
                "source": "Natural Earth 10m Rivers",
                "native_resolution": "Vector -> cKDTree metric grid",
                "aligned_resolution": "0.025 deg (~2.7 km)",
                "period": "10m Vector Snapshot",
                "resampling": "Euclidean on local metric projection",
                "missing_nepal_cells": int(np.isnan(dist_river_km[admin["nepal_mask"]]).sum()),
            },
        ],
        "worldcover_status": wc_meta,
        "dem_metadata": dem_meta,
        "osm_metadata": osm_meta,
        "cmip6_scenarios_count": len(cmip6_index),
        "nasa_power_stations": len(nasa_power_summary.get("stations", [])),
        "sentinel2_rois": len(s2_summary.get("rois", [])),
    }
    with (meta_dir / "phase5_environmental_alignment.json").open("w", encoding="utf-8") as f:
        json.dump(alignment_doc, f, indent=2)

    return alignment_doc


def _upsert_climate_dataset(db: Session, **kwargs: Any) -> ClimateDataset:
    existing = db.query(ClimateDataset).filter(ClimateDataset.code == kwargs["code"]).first()
    if existing:
        for k, v in kwargs.items():
            setattr(existing, k, v)
        db.flush()
        return existing
    obj = ClimateDataset(**kwargs)
    db.add(obj)
    db.flush()
    return obj


def _upsert_climate_scenario(
    db: Session,
    *,
    dataset_id: int | None,
    gcm_model: str,
    ssp_pathway: str,
    time_horizon: str,
    is_baseline: bool,
    scenario_label: str,
    uncertainty_caveat: str,
    status: str,
) -> ClimateScenario:
    existing = (
        db.query(ClimateScenario)
        .filter(
            ClimateScenario.ssp_pathway == ssp_pathway,
            ClimateScenario.time_horizon == time_horizon,
        )
        .first()
    )
    if existing:
        existing.dataset_id = dataset_id
        existing.gcm_model = gcm_model
        existing.is_baseline = is_baseline
        existing.scenario_label = scenario_label
        existing.uncertainty_caveat = uncertainty_caveat
        existing.status = status
        db.flush()
        return existing
    obj = ClimateScenario(
        dataset_id=dataset_id,
        gcm_model=gcm_model,
        ssp_pathway=ssp_pathway,
        time_horizon=time_horizon,
        is_baseline=is_baseline,
        scenario_label=scenario_label,
        uncertainty_caveat=uncertainty_caveat,
        status=status,
    )
    db.add(obj)
    db.flush()
    return obj

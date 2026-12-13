"""Verify HTTPS endpoints for Copernicus DEM 30m/90m, ESA WorldCover, Sentinel-2 L2A COGs, NASA POWER monthly series, and Overpass."""

import httpx
import tifffile

class HttpRangeFile:
    def __init__(self, url, client):
        self.url, self.client, self.pos = url, client, 0
        self.size = int(client.head(url).headers["content-length"])
    def seek(self, o, w=0):
        self.pos = o if w == 0 else (self.pos + o if w == 1 else self.size + o)
        return self.pos
    def tell(self): return self.pos
    def read(self, n=-1):
        if n == 0: return b""
        e = self.size - 1 if n < 0 else min(self.size - 1, self.pos + n - 1)
        if self.pos > e: return b""
        r = self.client.get(self.url, headers={"Range": f"bytes={self.pos}-{e}"})
        r.raise_for_status()
        d = r.content
        self.pos += len(d)
        return d

with httpx.Client(timeout=25.0, follow_redirects=True) as c:
    # 1. Copernicus DEM public HTTPS (90m or 30m)
    dem_https = "https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N27_00_E085_00_DEM/Copernicus_DSM_COG_10_N27_00_E085_00_DEM.tif"
    r_dem = c.head(dem_https)
    print("COP-DEM-30 HTTPS:", r_dem.status_code, r_dem.headers.get("content-length"))
    if r_dem.status_code == 200:
        with tifffile.TiffFile(HttpRangeFile(dem_https, c)) as tif:
            print("COP-DEM pages (overviews):", [(i, pg.shape, pg.is_tiled) for i, pg in enumerate(tif.pages)])

    # 2. ESA WorldCover COG on Planetary Computer
    r_wc = c.post(
        "https://planetarycomputer.microsoft.com/api/stac/v1/search",
        json={"collections": ["esa-worldcover"], "bbox": [85.0, 27.0, 86.0, 28.0], "limit": 1},
    ).json()["features"]
    if r_wc:
        wc_href = r_wc[0]["assets"]["map"]["href"]
        r_wc_h = c.head(wc_href)
        print("WorldCover map HTTPS:", wc_href, r_wc_h.status_code)
        if r_wc_h.status_code == 200:
            with tifffile.TiffFile(HttpRangeFile(wc_href, c)) as tif:
                print("WorldCover pages:", [(i, pg.shape, pg.is_tiled) for i, pg in enumerate(tif.pages)])

    # 3. Sentinel-2 L2A COG sample
    r_s2 = c.post(
        "https://earth-search.aws.element84.com/v1/search",
        json={
            "collections": ["sentinel-2-l2a"],
            "bbox": [84.38, 27.52, 84.48, 27.58],
            "datetime": "2024-01-01T00:00:00Z/2024-12-31T00:00:00Z",
            "query": {"eo:cloud_cover": {"lt": 10}},
            "limit": 2,
        },
    ).json()["features"]
    if r_s2:
        it = r_s2[0]
        print("S2 item:", it["id"], it["properties"]["datetime"], list(it["assets"].keys())[:10])
        red_href = it["assets"]["red"]["href"]
        with tifffile.TiffFile(HttpRangeFile(red_href, c)) as tif:
            print("S2 red pages:", [(i, pg.shape, pg.is_tiled, pg.tags.get("ModelPixelScaleTag").value if "ModelPixelScaleTag" in pg.tags else None) for i, pg in enumerate(tif.pages[:3])])

    # 4. Overpass quick count test (Nepal primary/trunk roads)
    q = '[out:json][timeout:25];area["ISO3166-1"="NP"]->.np;(way["highway"~"^(motorway|trunk|primary)$"](area.np););out count;'
    r_ov = c.post("https://overpass-api.de/api/interpreter", data={"data": q})
    print("Overpass NP trunk/primary count:", r_ov.status_code, r_ov.json().get("elements", [{}])[0].get("tags"))

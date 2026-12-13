"""Prepare deduplicated, preprocessed plant image dataset for Tier 2 invasive screening."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import sys
from typing import Any

import httpx
import numpy as np
import pandas as pd
from PIL import Image, ImageOps

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.http_utils import create_http_client  # noqa: E402

RAW_IMG_DIR = ROOT_DIR / "data" / "raw" / "plant_images"
PROC_IMG_DIR = ROOT_DIR / "data" / "processed" / "images" / "dataset"
MANIFEST_PATH = ROOT_DIR / "data" / "processed" / "images" / "splits_manifest.csv"
AUDIT_PATH = ROOT_DIR / "data" / "processed" / "images" / "dataset_audit.json"

TARGET_SPECIES_FILES = [
    ("ageratina-adenophora", "Ageratina adenophora"),
    ("mikania-micrantha", "Mikania micrantha"),
    ("lantana-camara", "Lantana camara"),
]

# Non-target co-occurring / Nepal botanical species for negative contrast
NON_TARGET_SPECIES = [
    ("Rhododendron arboreum", 16),
    ("Bidens pilosa", 16),
    ("Ageratum conyzoides", 16),
    ("Artemisia vulgaris", 16),
    ("Ficus religiosa", 16),
]

ALLOWED_LICENSES = {"cc0", "cc-by", "cc-by-sa", "cc-by-nc", "cc-by-nc-sa"}


def compute_dhash(image: Image.Image, hash_size: int = 8) -> str:
    """Compute 64-bit perceptual difference hash for near-duplicate image detection."""
    gray = image.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = list(gray.get_flattened_data() if hasattr(gray, "get_flattened_data") else gray.getdata())
    bits = []
    for row in range(hash_size):
        offset = row * (hash_size + 1)
        for col in range(hash_size):
            bits.append("1" if pixels[offset + col] > pixels[offset + col + 1] else "0")
    return hex(int("".join(bits), 2))[2:].zfill(16)


def extract_target_image_candidates(slug: str, scientific_name: str, limit: int = 90) -> list[dict[str, Any]]:
    """Extract verified Research-Grade CC-licensed image candidates from Phase 2 raw JSONs."""
    candidates: list[dict[str, Any]] = []
    seen_obs: set[str] = set()

    inat_path = ROOT_DIR / "data" / "raw" / "inaturalist" / f"{slug}_inaturalist_raw.json"
    if inat_path.exists():
        data = json.loads(inat_path.read_text(encoding="utf-8"))
        for obs in data.get("nepal_results", []) + data.get("broader_results", []):
            if obs.get("quality_grade") != "research":
                continue
            photos = obs.get("photos") or []
            if not photos:
                continue
            photo = photos[0]
            lic = (photo.get("license_code") or obs.get("license_code") or "").lower()
            if lic and lic not in ALLOWED_LICENSES:
                continue
            url = photo.get("url")
            if not url:
                continue
            # Use medium-resolution (~500px) image for efficient download & clean 384/512px inference
            url_med = url.replace("/square.", "/medium.")
            obs_key = f"inat_{obs.get('id')}"
            if obs_key in seen_obs:
                continue
            seen_obs.add(obs_key)
            candidates.append(
                {
                    "class_label": slug,
                    "scientific_name": scientific_name,
                    "source": "inaturalist",
                    "external_id": obs_key,
                    "image_url": url_med,
                    "license": lic or "cc-unspecified",
                    "attribution": (obs.get("user") or {}).get("login") or "iNaturalist observer",
                }
            )
            if len(candidates) >= limit:
                return candidates

    gbif_path = ROOT_DIR / "data" / "raw" / "gbif" / f"{slug}_gbif_raw.json"
    if gbif_path.exists() and len(candidates) < limit:
        data = json.loads(gbif_path.read_text(encoding="utf-8"))
        for occ in data.get("nepal_results", []) + data.get("broader_results", []):
            media = occ.get("media") or []
            if not media:
                continue
            m = media[0]
            url = m.get("identifier")
            if not url or not str(url).startswith("http"):
                continue
            obs_key = f"gbif_{occ.get('key')}"
            if obs_key in seen_obs:
                continue
            seen_obs.add(obs_key)
            candidates.append(
                {
                    "class_label": slug,
                    "scientific_name": scientific_name,
                    "source": "gbif",
                    "external_id": obs_key,
                    "image_url": url,
                    "license": m.get("license") or occ.get("license") or "gbif-media",
                    "attribution": m.get("rightsHolder") or occ.get("rightsHolder") or "GBIF contributor",
                }
            )
            if len(candidates) >= limit:
                break

    return candidates


def fetch_non_target_candidates(client: httpx.Client) -> list[dict[str, Any]]:
    """Fetch Research-Grade CC-licensed non-target flora photos from iNaturalist API."""
    candidates: list[dict[str, Any]] = []
    for sci_name, per_sp_limit in NON_TARGET_SPECIES:
        try:
            resp = client.get(
                "https://api.inaturalist.org/v1/observations",
                params={
                    "taxon_name": sci_name,
                    "quality_grade": "research",
                    "photos": "true",
                    "per_page": per_sp_limit * 2,
                    "page": 1,
                },
            )
            resp.raise_for_status()
            results = resp.json().get("results", [])
        except Exception as exc:
            print(f"Warning: failed fetching non-target {sci_name}: {exc}", flush=True)
            continue

        added = 0
        for obs in results:
            photos = obs.get("photos") or []
            if not photos:
                continue
            photo = photos[0]
            lic = (photo.get("license_code") or obs.get("license_code") or "").lower()
            if not lic or lic not in ALLOWED_LICENSES:
                continue
            url = photo.get("url")
            if not url:
                continue
            candidates.append(
                {
                    "class_label": "non_target_flora",
                    "scientific_name": sci_name,
                    "source": "inaturalist",
                    "external_id": f"inat_{obs.get('id')}",
                    "image_url": url.replace("/square.", "/medium."),
                    "license": lic,
                    "attribution": (obs.get("user") or {}).get("login") or "iNaturalist observer",
                }
            )
            added += 1
            if added >= per_sp_limit:
                break
    return candidates


def prepare_dataset(max_per_class: int = 80) -> dict[str, Any]:
    """Download, preprocess, deduplicate, and split real plant images."""
    RAW_IMG_DIR.mkdir(parents=True, exist_ok=True)
    PROC_IMG_DIR.mkdir(parents=True, exist_ok=True)

    all_candidates: list[dict[str, Any]] = []
    for slug, sci in TARGET_SPECIES_FILES:
        all_candidates.extend(extract_target_image_candidates(slug, sci, limit=max_per_class))

    with create_http_client(timeout=25.0) as client:
        all_candidates.extend(fetch_non_target_candidates(client))

        seen_sha256: set[str] = set()
        seen_dhash: set[str] = set()
        exact_duplicates_skipped = 0
        perceptual_duplicates_skipped = 0
        corrupt_or_failed = 0
        records: list[dict[str, Any]] = []

        for idx, cand in enumerate(all_candidates):
            cls = cand["class_label"]
            raw_cls_dir = RAW_IMG_DIR / cls
            proc_cls_dir = PROC_IMG_DIR / cls
            raw_cls_dir.mkdir(parents=True, exist_ok=True)
            proc_cls_dir.mkdir(parents=True, exist_ok=True)

            raw_file = raw_cls_dir / f"{cand['external_id']}.jpg"
            proc_file = proc_cls_dir / f"{cand['external_id']}.jpg"

            try:
                if raw_file.exists() and raw_file.stat().st_size > 1000:
                    img_bytes = raw_file.read_bytes()
                else:
                    r = client.get(cand["image_url"])
                    r.raise_for_status()
                    img_bytes = r.content
                    raw_file.write_bytes(img_bytes)

                sha = hashlib.sha256(img_bytes).hexdigest()
                if sha in seen_sha256:
                    exact_duplicates_skipped += 1
                    continue

                with Image.open(io.BytesIO(img_bytes)) as img:
                    img_rgb = ImageOps.exif_transpose(img).convert("RGB")
                    dhash = compute_dhash(img_rgb)
                    if dhash in seen_dhash:
                        perceptual_duplicates_skipped += 1
                        continue

                    # Preprocess: resize keeping aspect ratio max 512px for clean storage & fast loading
                    img_rgb.thumbnail((512, 512), Image.Resampling.LANCZOS)
                    img_rgb.save(proc_file, format="JPEG", quality=92)
                    width, height = img_rgb.size

                seen_sha256.add(sha)
                seen_dhash.add(dhash)
                records.append(
                    {
                        "image_id": cand["external_id"],
                        "class_label": cls,
                        "scientific_name": cand["scientific_name"],
                        "source": cand["source"],
                        "license": cand["license"],
                        "attribution": cand["attribution"],
                        "sha256": sha,
                        "dhash": dhash,
                        "width": width,
                        "height": height,
                        "raw_path": raw_file.relative_to(ROOT_DIR).as_posix(),
                        "processed_path": proc_file.relative_to(ROOT_DIR).as_posix(),
                    }
                )
            except Exception:
                corrupt_or_failed += 1
                if raw_file.exists() and raw_file.stat().st_size == 0:
                    raw_file.unlink(missing_ok=True)

            if (idx + 1) % 50 == 0:
                print(
                    f"Processed {idx + 1}/{len(all_candidates)} candidates -> {len(records)} unique valid images",
                    flush=True,
                )

    df = pd.DataFrame(records)
    if df.empty:
        raise RuntimeError("No valid plant images were downloaded for dataset preparation.")

    # Stratified 70% train / 15% val / 15% test split (deterministic seed 42)
    rng = np.random.default_rng(42)
    train_parts, val_parts, test_parts = [], [], []
    for _cls, grp in df.groupby("class_label", sort=True):
        indices = grp.index.to_numpy().copy()
        rng.shuffle(indices)
        n = len(indices)
        n_train = max(1, int(round(0.70 * n)))
        n_val = max(1, int(round(0.15 * n))) if n >= 3 else 0
        if n_train + n_val >= n:
            n_train = max(1, n - 2)
            n_val = 1 if n >= 3 else 0
        train_parts.append(df.loc[indices[:n_train]])
        val_parts.append(df.loc[indices[n_train : n_train + n_val]])
        test_parts.append(df.loc[indices[n_train + n_val :]])

    train_df = pd.concat(train_parts, ignore_index=True).assign(split="train")
    val_df = pd.concat(val_parts, ignore_index=True).assign(split="val")
    test_df = pd.concat(test_parts, ignore_index=True).assign(split="test")
    df_split = pd.concat([train_df, val_df, test_df], ignore_index=True)

    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    df_split.to_csv(MANIFEST_PATH, index=False)

    class_split_counts = (
        df_split.groupby(["class_label", "split"]).size().unstack(fill_value=0).to_dict(orient="index")
    )
    audit = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_candidates_inspected": len(all_candidates),
        "unique_valid_images": int(len(df_split)),
        "exact_sha256_duplicates_removed": exact_duplicates_skipped,
        "perceptual_dhash_duplicates_removed": perceptual_duplicates_skipped,
        "failed_or_corrupt_downloads": corrupt_or_failed,
        "split_totals": {
            "train": int(len(train_df)),
            "val": int(len(val_df)),
            "test": int(len(test_df)),
        },
        "class_split_counts": class_split_counts,
        "manifest_path": MANIFEST_PATH.relative_to(ROOT_DIR).as_posix(),
    }
    AUDIT_PATH.write_text(json.dumps(audit, indent=2), encoding="utf-8")
    return audit


if __name__ == "__main__":
    summary = prepare_dataset(max_per_class=80)
    print(json.dumps(summary, indent=2))

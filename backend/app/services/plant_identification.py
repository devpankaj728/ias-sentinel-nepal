"""Two-tier AI plant identification and target invasive species screening service."""

from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache
import hashlib
import io
import json
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageOps
from sqlalchemy.orm import Session

from app.models.ai_models import IdentificationResult, ModelVersion, UploadedImage
from app.models.citizen import VerificationRecord
from app.models.species import Species
from app.services.data_cleaning import get_data_dir, normalize_species_name, to_rel_path

ROOT_DIR = Path(__file__).resolve().parents[3]
ARTIFACT_DIR = ROOT_DIR / "ml" / "artifacts" / "v1_mobilenetv4_plantclef"
SCREENER_PATH = ARTIFACT_DIR / "screener_head.pt"
EVAL_REPORT_PATH = ARTIFACT_DIR / "evaluation_report.json"
LABELS_PATH = ARTIFACT_DIR / "plantnet_labels.json"
PLANTNET_TIMM_ID = "hf-hub:PlantNet/mobilenetv4-hybrid-m-plantclef2024"

TARGET_SLUGS = {
    "ageratina-adenophora": "Ageratina adenophora",
    "mikania-micrantha": "Mikania micrantha",
    "lantana-camara": "Lantana camara",
}

COMMON_NAME_FALLBACKS = {
    "ageratina adenophora": "Banmara (Crofton weed)",
    "mikania micrantha": "Mikania (Mile-a-minute weed)",
    "lantana camara": "Lantana (Common lantana)",
    "bidens pilosa": "Black-jack / Beggar-ticks",
    "ageratum conyzoides": "Billygoat weed",
    "artemisia vulgaris": "Mugwort (Titepati)",
    "rhododendron arboreum": "Tree rhododendron (Laliguras)",
    "ficus religiosa": "Sacred fig (Peepal)",
    "lactuca virosa": "Wild lettuce",
    "taraxacum officinale": "Common dandelion",
    "trifolium repens": "White clover",
    "bellis perennis": "Common daisy",
}


def _compute_dhash(image: Image.Image, hash_size: int = 8) -> str:
    gray = image.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = list(gray.get_flattened_data() if hasattr(gray, "get_flattened_data") else gray.getdata())
    bits = []
    for row in range(hash_size):
        offset = row * (hash_size + 1)
        for col in range(hash_size):
            bits.append("1" if pixels[offset + col] > pixels[offset + col + 1] else "0")
    return hex(int("".join(bits), 2))[2:].zfill(16)


@lru_cache(maxsize=1)
def _load_model_bundle() -> dict[str, Any]:
    """Lazily load pretrained PlantNet MobileNetV4 backbone and Tier 2 transfer screener."""
    if not SCREENER_PATH.exists() or not LABELS_PATH.exists():
        raise RuntimeError(
            "AI identification artifacts are not available yet. Run ml/prepare_image_dataset.py and ml/train_and_evaluate.py."
        )

    import timm
    import torch
    import torch.nn as nn

    model = timm.create_model(PLANTNET_TIMM_ID, pretrained=True)
    model.eval()
    data_config = timm.data.resolve_model_data_config(model)
    transform = timm.data.create_transform(**data_config, is_training=False)

    labels_list = json.loads(LABELS_PATH.read_text(encoding="utf-8"))
    ckpt = torch.load(SCREENER_PATH, map_location="cpu", weights_only=False)
    head = nn.Linear(ckpt["in_features"], ckpt["num_classes"])
    head.load_state_dict(ckpt["state_dict"])
    head.eval()
    ckpt["head"] = head

    eval_report = (
        json.loads(EVAL_REPORT_PATH.read_text(encoding="utf-8"))
        if EVAL_REPORT_PATH.exists()
        else None
    )
    return {
        "torch": torch,
        "model": model,
        "transform": transform,
        "labels": labels_list,
        "screener": ckpt,
        "eval_report": eval_report,
    }


def is_model_ready() -> bool:
    return SCREENER_PATH.exists() and LABELS_PATH.exists()


def get_evaluation_report() -> dict[str, Any] | None:
    if EVAL_REPORT_PATH.exists():
        return json.loads(EVAL_REPORT_PATH.read_text(encoding="utf-8"))
    return None


def _resolve_common_name(scientific_name: str, species_by_binomial: dict[str, Species]) -> str:
    norm = normalize_species_name(scientific_name)
    if norm in species_by_binomial:
        return species_by_binomial[norm].common_name
    return COMMON_NAME_FALLBACKS.get(norm, "Common name unavailable")


def identify_plant_image(
    db: Session,
    *,
    filename: str,
    mime_type: str,
    file_bytes: bytes,
    latitude: float | None = None,
    longitude: float | None = None,
) -> dict[str, Any]:
    """Run two-tier botanical recognition and target invasive screening on an uploaded image."""
    if not is_model_ready():
        raise RuntimeError(
            "AI model artifacts are unavailable. Complete model training and evaluation first."
        )

    # Validate & preprocess image
    try:
        with Image.open(io.BytesIO(file_bytes)) as img:
            img_rgb = ImageOps.exif_transpose(img).convert("RGB")
            img_rgb.load()
    except Exception as exc:
        raise ValueError(f"Uploaded file is not a valid readable image: {exc}") from exc

    sha256_hash = hashlib.sha256(file_bytes).hexdigest()
    dhash = _compute_dhash(img_rgb)

    existing_dup = (
        db.query(UploadedImage)
        .filter(UploadedImage.sha256_hash == sha256_hash)
        .order_by(UploadedImage.id.asc())
        .first()
    )

    upload_dir = get_data_dir() / "uploads" / "identifications"
    upload_dir.mkdir(parents=True, exist_ok=True)
    ts_tag = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    safe_name = f"{ts_tag}_{sha256_hash[:12]}.jpg"
    dest_path = upload_dir / safe_name

    # Save clean RGB JPEG copy
    preview_img = img_rgb.copy()
    preview_img.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
    preview_img.save(dest_path, format="JPEG", quality=92)

    uploaded_row = UploadedImage(
        filename=filename,
        storage_path=to_rel_path(dest_path),
        mime_type=mime_type or "image/jpeg",
        file_size_bytes=len(file_bytes),
        sha256_hash=sha256_hash,
        captured_latitude=latitude,
        captured_longitude=longitude,
        uploaded_by_session=f"dhash:{dhash}",
    )
    db.add(uploaded_row)
    db.commit()
    db.refresh(uploaded_row)

    # Run model inference
    bundle = _load_model_bundle()
    torch = bundle["torch"]
    model = bundle["model"]
    transform = bundle["transform"]
    labels_list: list[dict[str, Any]] = bundle["labels"]
    screener_bundle = bundle["screener"]

    tensor = transform(img_rgb).unsqueeze(0)
    with torch.no_grad():
        feats = model.forward_features(tensor)
        pooled = model.forward_head(feats, pre_logits=True)
        logits = model.forward_head(feats, pre_logits=False)
        tier1_probs = torch.softmax(logits, dim=-1)[0].cpu().numpy()
        vec = pooled[0].cpu().numpy()
        vec = vec / (np.linalg.norm(vec) + 1e-12)

    all_species = db.query(Species).all()
    species_by_binomial = {normalize_species_name(sp.scientific_name): sp for sp in all_species}
    species_by_slug = {sp.slug: sp for sp in all_species}

    # Tier 1: Top-5 matches from 7,806-species PlantCLEF2024 model
    top5_indices = np.argsort(tier1_probs)[::-1][:5]
    tier1_matches = []
    for idx in top5_indices:
        meta = labels_list[int(idx)]
        sci_full = str(meta.get("species") or "")
        tokens = sci_full.split()
        if len(tokens) >= 3 and tokens[1] in {"×", "x"}:
            sci_binomial = " ".join(tokens[:3])
        else:
            sci_binomial = " ".join(tokens[:2]) if tokens else "Unknown"
        tier1_matches.append(
            {
                "species_id": meta.get("species_id"),
                "scientific_name": sci_binomial,
                "full_scientific_name": sci_full,
                "common_name": _resolve_common_name(sci_binomial, species_by_binomial),
                "genus": meta.get("genus") or "Unknown",
                "family": meta.get("family") or "Unknown",
                "confidence": round(float(tier1_probs[int(idx)]), 4),
            }
        )

    top1 = tier1_matches[0]
    tier1_needs_expert = top1["confidence"] < 0.25

    # Tier 2: Invasive Screening Transfer Head + Cosine OOD check
    head = screener_bundle["head"]
    scaler_mean = screener_bundle["scaler_mean"]
    scaler_std = screener_bundle["scaler_std"]
    class_order: list[str] = screener_bundle["class_order"]
    centroids: dict[str, list[float]] = screener_bundle["centroids"]
    ood_threshold = float(screener_bundle.get("ood_cosine_threshold", 0.35))

    vec_norm = torch.tensor((vec - scaler_mean) / scaler_std, dtype=torch.float32).unsqueeze(0)
    with torch.no_grad():
        tier2_probs_arr = torch.softmax(head(vec_norm), dim=-1)[0].cpu().numpy()
    prob_map = {str(cls): float(p) for cls, p in zip(class_order, tier2_probs_arr)}

    centroid_mat = np.array([centroids[c] for c in class_order])
    cos_sims = vec @ centroid_mat.T
    max_cosine_sim = float(np.max(cos_sims))

    target_probs = {slug: prob_map.get(slug, 0.0) for slug in TARGET_SLUGS}
    non_target_prob = prob_map.get("non_target_flora", 0.0)

    best_target_slug = max(target_probs, key=lambda k: target_probs[k])
    best_target_prob = target_probs[best_target_slug]
    sorted_all_probs = sorted(prob_map.values(), reverse=True)
    margin = sorted_all_probs[0] - (sorted_all_probs[1] if len(sorted_all_probs) > 1 else 0.0)

    top1_binomial_norm = normalize_species_name(top1["scientific_name"])
    matched_species_obj: Species | None = None

    if max_cosine_sim < (ood_threshold * 0.85) and top1["confidence"] < 0.25:
        screening_outcome = "Unknown or unsupported plant"
        uncertainty_notes = (
            f"Image embedding similarity ({max_cosine_sim:.3f}) falls outside the model's botanical "
            "feature distribution and Tier 1 confidence is low. A model's failure to recognize a plant "
            "never means the plant is non-invasive; human expert verification is required."
        )
    elif best_target_prob >= 0.80 and margin >= 0.20:
        screening_outcome = "High-confidence model match"
        matched_species_obj = species_by_slug.get(best_target_slug)
        uncertainty_notes = (
            f"Strong transfer-learning match for {TARGET_SLUGS[best_target_slug]} "
            f"(p={best_target_prob:.2%}, margin={margin:.2%}). Model predictions still require "
            "human verification before treating as confirmed occurrence."
        )
    elif best_target_prob >= 0.50 or (
        top1_binomial_norm == "ageratina adenophora" and top1["confidence"] >= 0.35
    ):
        screening_outcome = "Possible invasive match"
        matched_species_obj = species_by_slug.get(best_target_slug)
        uncertainty_notes = (
            f"Moderate evidence for {TARGET_SLUGS[best_target_slug]} "
            f"(Tier 2 p={best_target_prob:.2%}; Tier 1 top={top1['scientific_name']} {top1['confidence']:.2%}). "
            "Review diagnostic leaf, stem, and inflorescence traits before confirming."
        )
    elif non_target_prob >= 0.60 or (
        top1["confidence"] >= 0.50
        and top1_binomial_norm not in {normalize_species_name(v) for v in TARGET_SLUGS.values()}
        and best_target_prob < 0.25
    ):
        screening_outcome = "No target invasive match detected"
        uncertainty_notes = (
            f"Image aligns more closely with non-target flora (non-target p={non_target_prob:.2%}; "
            f"Tier 1 top={top1['scientific_name']} {top1['confidence']:.2%}). Note: absence of a match "
            "to Banmara, Mikania, or Lantana does not prove the specimen is non-invasive."
        )
    elif max(prob_map.values()) >= 0.30 or top1["confidence"] >= 0.20:
        screening_outcome = "Uncertain identification"
        if best_target_prob > non_target_prob:
            matched_species_obj = species_by_slug.get(best_target_slug)
        uncertainty_notes = (
            f"Ambiguous classification across botanical classes (top target {TARGET_SLUGS[best_target_slug]} "
            f"p={best_target_prob:.2%}, non-target p={non_target_prob:.2%}, margin={margin:.2%}). "
            "Flagged for expert botanical review."
        )
    else:
        screening_outcome = "Unknown or unsupported plant"
        uncertainty_notes = (
            "Model could not reliably match this image to supported botanical taxa or target invasive species. "
            "Failure to recognize a plant never means it is non-invasive."
        )

    active_mv = db.query(ModelVersion).filter(ModelVersion.is_active.is_(True)).first()

    # If Tier 1 top match is low confidence, report Unknown / Needs Expert Verification in general summary
    general_sci = (
        "Unknown / Needs Expert Verification"
        if tier1_needs_expert
        else top1["scientific_name"]
    )
    general_common = (
        "Unknown / Needs Expert Verification"
        if tier1_needs_expert
        else top1["common_name"]
    )

    id_row = IdentificationResult(
        uploaded_image_id=uploaded_row.id,
        model_version_id=active_mv.id if active_mv else None,
        general_common_name=general_common,
        general_scientific_name=general_sci,
        general_family=None if tier1_needs_expert else top1["family"],
        general_confidence=top1["confidence"],
        alternative_matches_json=json.dumps(tier1_matches),
        matched_species_id=matched_species_obj.id if matched_species_obj else None,
        screening_outcome=screening_outcome,
        uncertainty_notes=uncertainty_notes,
    )
    db.add(id_row)
    db.commit()
    db.refresh(id_row)

    return serialize_identification_record(
        db=db,
        id_row=id_row,
        uploaded_row=uploaded_row,
        matched_species=matched_species_obj,
        model_version=active_mv,
        tier2_probabilities={k: round(v, 4) for k, v in prob_map.items()},
        max_cosine_similarity=round(max_cosine_sim, 4),
        duplicate_of_image_id=existing_dup.id if existing_dup else None,
    )


def serialize_identification_record(
    *,
    db: Session,
    id_row: IdentificationResult,
    uploaded_row: UploadedImage | None = None,
    matched_species: Species | None = None,
    model_version: ModelVersion | None = None,
    tier2_probabilities: dict[str, float] | None = None,
    max_cosine_similarity: float | None = None,
    duplicate_of_image_id: int | None = None,
) -> dict[str, Any]:
    if uploaded_row is None:
        uploaded_row = db.query(UploadedImage).filter(UploadedImage.id == id_row.uploaded_image_id).first()
    if matched_species is None and id_row.matched_species_id:
        matched_species = db.query(Species).filter(Species.id == id_row.matched_species_id).first()
    if model_version is None and id_row.model_version_id:
        model_version = db.query(ModelVersion).filter(ModelVersion.id == id_row.model_version_id).first()

    # Check latest human verification record if any (note: citizen_report_id/observation_id or notes tag)
    verifications = (
        db.query(VerificationRecord)
        .filter(VerificationRecord.evidence_notes.contains(f"identification_id:{id_row.id}"))
        .order_by(VerificationRecord.id.desc())
        .all()
    )
    latest_ver = verifications[0] if verifications else None

    alt_matches = (
        json.loads(id_row.alternative_matches_json)
        if id_row.alternative_matches_json
        else []
    )

    return {
        "id": id_row.id,
        "uploaded_image_id": id_row.uploaded_image_id,
        "filename": uploaded_row.filename if uploaded_row else None,
        "image_url": f"/api/identifications/{id_row.id}/image",
        "sha256_hash": uploaded_row.sha256_hash if uploaded_row else None,
        "duplicate_of_image_id": duplicate_of_image_id,
        "latitude": uploaded_row.captured_latitude if uploaded_row else None,
        "longitude": uploaded_row.captured_longitude if uploaded_row else None,
        "model_version": (
            {
                "id": model_version.id,
                "name": model_version.name,
                "version_tag": model_version.version_tag,
                "supported_taxa_count": model_version.supported_taxa_count,
                "evaluation_status": model_version.evaluation_status,
            }
            if model_version
            else None
        ),
        "general_recognition": {
            "common_name": id_row.general_common_name,
            "scientific_name": id_row.general_scientific_name,
            "family": id_row.general_family,
            "confidence": id_row.general_confidence,
            "needs_expert_verification": (id_row.general_confidence or 0.0) < 0.25,
            "alternative_matches": alt_matches,
            "scope_disclaimer": (
                "General recognition uses PlantCLEF2024 MobileNetV4-Hybrid-M (7,806 SW European flora species) "
                "and does not claim universal identification of all plant species."
            ),
        },
        "invasive_screening": {
            "status": id_row.screening_outcome,
            "uncertainty_notes": id_row.uncertainty_notes,
            "tier2_probabilities": tier2_probabilities,
            "max_cosine_similarity": max_cosine_similarity,
            "matched_species": (
                {
                    "id": matched_species.id,
                    "slug": matched_species.slug,
                    "common_name": matched_species.common_name,
                    "nepali_name": matched_species.nepali_name,
                    "scientific_name": matched_species.scientific_name,
                    "family": matched_species.family,
                    "native_region": matched_species.native_region,
                    "ecology_summary": matched_species.ecology_summary,
                }
                if matched_species
                else None
            ),
            "safeguard_notice": "A model's failure to recognize a plant never proves that the plant is non-invasive.",
        },
        "human_verification": (
            {
                "decision": latest_ver.decision,
                "reviewer_name": latest_ver.reviewer_name,
                "reviewer_role": latest_ver.reviewer_role,
                "evidence_notes": latest_ver.evidence_notes,
                "verified_at": latest_ver.verified_at,
            }
            if latest_ver
            else {"decision": "unverified_pending_review"}
        ),
        "created_at": id_row.created_at,
    }

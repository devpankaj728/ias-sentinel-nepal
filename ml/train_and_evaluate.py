"""Transfer-learning training and honest held-out test evaluation for Tier 2 IAS screening."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any

import numpy as np
import pandas as pd
from PIL import Image
import timm
import torch
import torch.nn as nn
from huggingface_hub import hf_hub_download

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.migrations import ensure_schema_upgrades  # noqa: E402
from app.db.session import Base, SessionLocal, engine  # noqa: E402
import app.models  # noqa: F401, E402
from app.models.ai_models import ModelVersion  # noqa: E402

PLANTNET_HF_REPO = "PlantNet/mobilenetv4-hybrid-m-plantclef2024"
PLANTNET_TIMM_ID = f"hf-hub:{PLANTNET_HF_REPO}"
MANIFEST_PATH = ROOT_DIR / "data" / "processed" / "images" / "splits_manifest.csv"
ARTIFACT_DIR = ROOT_DIR / "ml" / "artifacts" / "v1_mobilenetv4_plantclef"
CLASS_ORDER = [
    "ageratina-adenophora",
    "mikania-micrantha",
    "lantana-camara",
    "non_target_flora",
]


def load_backbone_and_transform():
    """Load pretrained PlantNet MobileNetV4-Hybrid-M backbone and inference transform."""
    model = timm.create_model(PLANTNET_TIMM_ID, pretrained=True)
    model.eval()
    data_config = timm.data.resolve_model_data_config(model)
    transform = timm.data.create_transform(**data_config, is_training=False)
    labels_path = hf_hub_download(repo_id=PLANTNET_HF_REPO, filename="labels.json")
    labels_list = json.loads(Path(labels_path).read_text(encoding="utf-8"))
    return model, transform, labels_list


def extract_embeddings(
    model: torch.nn.Module,
    transform: Any,
    image_paths: list[Path],
    batch_size: int = 16,
) -> np.ndarray:
    """Extract L2-normalized penultimate botanical feature embeddings."""
    all_vecs: list[np.ndarray] = []
    with torch.no_grad():
        for i in range(0, len(image_paths), batch_size):
            batch_paths = image_paths[i : i + batch_size]
            tensors = []
            for p in batch_paths:
                with Image.open(p) as img:
                    tensors.append(transform(img.convert("RGB")))
            batch_tensor = torch.stack(tensors, dim=0)
            feats = model.forward_features(batch_tensor)
            pooled = model.forward_head(feats, pre_logits=True)
            vecs = pooled.cpu().numpy()
            norms = np.linalg.norm(vecs, axis=1, keepdims=True) + 1e-12
            all_vecs.append(vecs / norms)
    return np.vstack(all_vecs)


def compute_classification_metrics(
    y_true: np.ndarray, y_pred: np.ndarray, num_classes: int
) -> dict[str, Any]:
    """Compute confusion matrix, overall accuracy, macro-F1, and per-class precision/recall/F1."""
    cm = np.zeros((num_classes, num_classes), dtype=int)
    for t, p in zip(y_true, y_pred):
        cm[int(t), int(p)] += 1

    accuracy = float(np.trace(cm) / max(1, cm.sum()))
    per_species = []
    f1s = []
    for idx, cls_name in enumerate(CLASS_ORDER):
        tp = int(cm[idx, idx])
        fp = int(cm[:, idx].sum() - tp)
        fn = int(cm[idx, :].sum() - tp)
        support = int(cm[idx, :].sum())
        precision = float(tp / (tp + fp)) if (tp + fp) > 0 else 0.0
        recall = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
        f1s.append(f1)
        per_species.append(
            {
                "class_label": cls_name,
                "precision": round(precision, 4),
                "recall": round(recall, 4),
                "f1_score": round(f1, 4),
                "support": support,
            }
        )

    macro_f1 = float(np.mean(f1s)) if f1s else 0.0
    return {
        "accuracy": round(accuracy, 4),
        "macro_f1": round(macro_f1, 4),
        "per_species": per_species,
        "confusion_matrix_labels": CLASS_ORDER,
        "confusion_matrix": cm.tolist(),
    }


def fit_linear_head(
    X_train: np.ndarray,
    y_train: np.ndarray,
    weight_decay: float,
) -> tuple[nn.Linear, np.ndarray, np.ndarray]:
    """Train a standardized PyTorch multinomial logistic regression head with class weighting."""
    torch.manual_seed(42)
    mean = X_train.mean(axis=0)
    std = X_train.std(axis=0) + 1e-6
    X_norm = torch.tensor((X_train - mean) / std, dtype=torch.float32)
    y_tensor = torch.tensor(y_train, dtype=torch.long)

    counts = np.bincount(y_train, minlength=len(CLASS_ORDER)).astype(np.float32)
    class_weights = torch.tensor(len(y_train) / (len(CLASS_ORDER) * np.maximum(counts, 1.0)), dtype=torch.float32)

    head = nn.Linear(X_train.shape[1], len(CLASS_ORDER))
    criterion = nn.CrossEntropyLoss(weight=class_weights)
    optimizer = torch.optim.AdamW(head.parameters(), lr=0.05, weight_decay=weight_decay)

    head.train()
    for _epoch in range(250):
        optimizer.zero_grad()
        logits = head(X_norm)
        loss = criterion(logits, y_tensor)
        loss.backward()
        optimizer.step()

    head.eval()
    return head, mean, std


def predict_head(head: nn.Linear, mean: np.ndarray, std: np.ndarray, X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    X_norm = torch.tensor((X - mean) / std, dtype=torch.float32)
    with torch.no_grad():
        logits = head(X_norm)
        probs = torch.softmax(logits, dim=-1).cpu().numpy()
    preds = np.argmax(probs, axis=1)
    return preds, probs


def register_model_version(eval_report: dict[str, Any]) -> None:
    """Record trained model version and real test metrics in SQLite model_versions."""
    Base.metadata.create_all(bind=engine)
    ensure_schema_upgrades(engine)
    db = SessionLocal()
    try:
        db.query(ModelVersion).update({ModelVersion.is_active: False})
        existing = (
            db.query(ModelVersion)
            .filter(ModelVersion.version_tag == "v1.0.0")
            .first()
        )
        notes = (
            f"Held-out test accuracy={eval_report['test_metrics']['accuracy']:.4f}, "
            f"macro_f1={eval_report['test_metrics']['macro_f1']:.4f} "
            f"(n_test={eval_report['split_sizes']['test']}, "
            f"n_train={eval_report['split_sizes']['train']}). "
            f"Tier 1 covers {eval_report['tier1_supported_species_count']} SW European flora species; "
            "Tier 2 screens 3 target Nepal IAS + non-target flora."
        )
        if existing:
            existing.evaluation_status = "evaluated"
            existing.accuracy_notes = notes
            existing.weights_path = eval_report["screener_artifact_path"]
            existing.is_active = True
        else:
            db.add(
                ModelVersion(
                    name="PlantNet MobileNetV4-Hybrid-M + IAS Transfer Screener",
                    model_type="two_tier_botanical_and_ias_screener",
                    version_tag="v1.0.0",
                    framework="PyTorch + timm",
                    backbone_or_algorithm=PLANTNET_HF_REPO,
                    supported_taxa_count=eval_report["tier1_supported_species_count"],
                    training_dataset="GBIF & iNaturalist CC-licensed Research-Grade Images + PlantCLEF2024 Backbone",
                    evaluation_status="evaluated",
                    accuracy_notes=notes,
                    weights_path=eval_report["screener_artifact_path"],
                    is_active=True,
                )
            )
        db.commit()
    finally:
        db.close()


def train_and_evaluate() -> dict[str, Any]:
    if not MANIFEST_PATH.exists():
        raise FileNotFoundError(
            f"Dataset manifest not found at {MANIFEST_PATH}. Run ml/prepare_image_dataset.py first."
        )

    df = pd.read_csv(MANIFEST_PATH)
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    class_to_idx = {c: i for i, c in enumerate(CLASS_ORDER)}

    print("Loading pretrained PlantNet MobileNetV4-Hybrid-M backbone...", flush=True)
    model, transform, labels_list = load_backbone_and_transform()
    (ARTIFACT_DIR / "plantnet_labels.json").write_text(
        json.dumps(labels_list, indent=2), encoding="utf-8"
    )

    train_df = df[df["split"] == "train"].reset_index(drop=True)
    val_df = df[df["split"] == "val"].reset_index(drop=True)
    test_df = df[df["split"] == "test"].reset_index(drop=True)

    print(
        f"Extracting embeddings (train={len(train_df)}, val={len(val_df)}, test={len(test_df)})...",
        flush=True,
    )
    X_train = extract_embeddings(model, transform, [ROOT_DIR / p for p in train_df["processed_path"]])
    X_val = extract_embeddings(model, transform, [ROOT_DIR / p for p in val_df["processed_path"]])
    X_test = extract_embeddings(model, transform, [ROOT_DIR / p for p in test_df["processed_path"]])

    y_train = np.array([class_to_idx[c] for c in train_df["class_label"]], dtype=int)
    y_val = np.array([class_to_idx[c] for c in val_df["class_label"]], dtype=int)
    y_test = np.array([class_to_idx[c] for c in test_df["class_label"]], dtype=int)

    # Tune weight decay on validation macro-F1
    best_wd = 1e-2
    best_val_f1 = -1.0
    best_model_tuple = None
    val_tuning_results = []

    for wd in [1e-4, 1e-3, 1e-2, 5e-2, 1e-1]:
        head, mean, std = fit_linear_head(X_train, y_train, weight_decay=wd)
        val_pred, _ = predict_head(head, mean, std, X_val)
        val_metrics = compute_classification_metrics(y_val, val_pred, len(CLASS_ORDER))
        val_tuning_results.append(
            {
                "weight_decay": wd,
                "val_accuracy": val_metrics["accuracy"],
                "val_macro_f1": val_metrics["macro_f1"],
            }
        )
        if val_metrics["macro_f1"] > best_val_f1:
            best_val_f1 = val_metrics["macro_f1"]
            best_wd = wd
            best_model_tuple = (head, mean, std)

    assert best_model_tuple is not None
    best_head, best_mean, best_std = best_model_tuple

    # Compute per-class normalized centroids on train embeddings for OOD cosine distance check
    centroids: dict[str, list[float]] = {}
    for idx, cls in enumerate(CLASS_ORDER):
        cls_vecs = X_train[y_train == idx]
        mean_vec = cls_vecs.mean(axis=0)
        mean_vec = mean_vec / (np.linalg.norm(mean_vec) + 1e-12)
        centroids[cls] = mean_vec.tolist()

    centroid_mat = np.array([centroids[c] for c in CLASS_ORDER])
    train_sims = (X_train @ centroid_mat.T).max(axis=1)
    ood_cosine_threshold = float(np.percentile(train_sims, 2))

    # Final held-out test evaluation
    y_test_pred, _ = predict_head(best_head, best_mean, best_std, X_test)
    test_metrics = compute_classification_metrics(y_test, y_test_pred, len(CLASS_ORDER))

    screener_path = ARTIFACT_DIR / "screener_head.pt"
    torch.save(
        {
            "state_dict": best_head.state_dict(),
            "in_features": int(X_train.shape[1]),
            "num_classes": len(CLASS_ORDER),
            "scaler_mean": best_mean.astype(np.float32),
            "scaler_std": best_std.astype(np.float32),
            "class_order": CLASS_ORDER,
            "centroids": centroids,
            "ood_cosine_threshold": ood_cosine_threshold,
            "backbone_repo": PLANTNET_HF_REPO,
            "trained_at": datetime.now(timezone.utc).isoformat(),
        },
        screener_path,
    )

    eval_report = {
        "model_version": "v1.0.0",
        "backbone_model": PLANTNET_HF_REPO,
        "backbone_license": "Apache-2.0",
        "tier1_supported_species_count": len(labels_list),
        "tier1_scope_note": (
            f"Pretrained PlantCLEF2024 MobileNetV4-Hybrid-M recognizes {len(labels_list)} species "
            "primarily from southwestern European flora (includes Ageratina adenophora; excludes "
            "Mikania micrantha and Lantana camara, which are handled by the Tier 2 transfer screener)."
        ),
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "best_weight_decay": best_wd,
        "validation_tuning": val_tuning_results,
        "split_sizes": {
            "train": int(len(train_df)),
            "val": int(len(val_df)),
            "test": int(len(test_df)),
        },
        "test_metrics": test_metrics,
        "ood_cosine_threshold": round(ood_cosine_threshold, 4),
        "screener_artifact_path": screener_path.relative_to(ROOT_DIR).as_posix(),
        "limitations": [
            "Tier 1 general classifier covers 7,806 PlantCLEF2024 species and cannot identify all global or Nepali flora.",
            "Tier 2 screener is evaluated on a finite held-out test split of CC-licensed GBIF/iNaturalist photos; field lighting, occlusion, or non-flowering juvenile specimens can reduce confidence.",
            "An 'Unknown or unsupported plant' or 'No target invasive match detected' output never constitutes proof that a plant is non-invasive.",
        ],
    }

    eval_path = ARTIFACT_DIR / "evaluation_report.json"
    eval_path.write_text(json.dumps(eval_report, indent=2), encoding="utf-8")
    register_model_version(eval_report)
    return eval_report


if __name__ == "__main__":
    res = train_and_evaluate()
    print(json.dumps(res, indent=2))

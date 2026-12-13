"""Smoke-test real Phase 3 two-tier AI plant identification on held-out test images."""

import io
import os
from pathlib import Path
import shutil
import sys

import pandas as pd
from PIL import Image

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
TMP_DIR = BACKEND_DIR / "tests" / "smoke_tmp"
TMP_DB = TMP_DIR / "smoke.db"

TMP_DIR.mkdir(parents=True, exist_ok=True)
os.environ["IAS_DATABASE_URL"] = f"sqlite:///{TMP_DB.as_posix()}"
os.environ["IAS_DATA_DIR"] = TMP_DIR.as_posix()

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.migrations import ensure_schema_upgrades  # noqa: E402
from app.db.seed import seed_reference_data  # noqa: E402
from app.db.session import Base, SessionLocal, engine  # noqa: E402
import app.models  # noqa: F401, E402
from app.services.plant_identification import identify_plant_image  # noqa: E402


def main() -> None:
    Base.metadata.create_all(bind=engine)
    ensure_schema_upgrades(engine)
    db = SessionLocal()
    try:
        seed_reference_data(db)
        manifest = pd.read_csv(ROOT_DIR / "data" / "processed" / "images" / "splits_manifest.csv")
        test_df = manifest[manifest["split"] == "test"]

        for _, row in test_df.groupby("class_label", as_index=False).first().iterrows():
            img_bytes = (ROOT_DIR / row["processed_path"]).read_bytes()
            res = identify_plant_image(
                db,
                filename=f"{row['image_id']}.jpg",
                mime_type="image/jpeg",
                file_bytes=img_bytes,
            )
            matched = (res["invasive_screening"]["matched_species"] or {}).get("scientific_name")
            print(
                f"[REAL TEST IMAGE: {row['class_label']}] "
                f"Tier1={res['general_recognition']['scientific_name']} ({res['general_recognition']['confidence']}) | "
                f"Tier2={res['invasive_screening']['status']} | Matched={matched} | "
                f"Cos={res['invasive_screening']['max_cosine_similarity']}"
            )

        buf = io.BytesIO()
        Image.new("RGB", (256, 256), color=(120, 120, 120)).save(buf, format="JPEG")
        unk = identify_plant_image(
            db,
            filename="blank_gray.jpg",
            mime_type="image/jpeg",
            file_bytes=buf.getvalue(),
        )
        print(
            f"[BLANK NON-PLANT] Tier1={unk['general_recognition']['scientific_name']} ({unk['general_recognition']['confidence']}) | "
            f"Tier2={unk['invasive_screening']['status']} | Cos={unk['invasive_screening']['max_cosine_similarity']}"
        )
    finally:
        db.close()
        engine.dispose()
        shutil.rmtree(TMP_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()

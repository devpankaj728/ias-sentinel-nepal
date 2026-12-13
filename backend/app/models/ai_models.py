"""ORM models for uploaded plant images, AI model versions, and screening results."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class ModelVersion(Base):
    """Tracks registered AI plant identification or suitability model versions."""

    __tablename__ = "model_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    model_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    version_tag: Mapped[str] = mapped_column(String(64), nullable=False)
    framework: Mapped[str] = mapped_column(String(80), nullable=False)
    backbone_or_algorithm: Mapped[str | None] = mapped_column(String(160), nullable=True)
    supported_taxa_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    training_dataset: Mapped[str | None] = mapped_column(String(200), nullable=True)
    evaluation_status: Mapped[str] = mapped_column(
        String(64), default="not_evaluated", nullable=False
    )
    accuracy_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    weights_path: Mapped[str | None] = mapped_column(String(300), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class UploadedImage(Base):
    """Stores metadata for user-uploaded plant images submitted for identification."""

    __tablename__ = "uploaded_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(400), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    captured_latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    captured_longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    uploaded_by_session: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    identification_results = relationship(
        "IdentificationResult", back_populates="uploaded_image", cascade="all, delete-orphan"
    )


class IdentificationResult(Base):
    """Two-tier AI plant identification and target invasive screening output."""

    __tablename__ = "identification_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    uploaded_image_id: Mapped[int] = mapped_column(
        ForeignKey("uploaded_images.id"), nullable=False, index=True
    )
    model_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("model_versions.id"), nullable=True, index=True
    )
    general_common_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    general_scientific_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    general_family: Mapped[str | None] = mapped_column(String(120), nullable=True)
    general_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    alternative_matches_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    matched_species_id: Mapped[int | None] = mapped_column(
        ForeignKey("species.id"), nullable=True, index=True
    )
    screening_outcome: Mapped[str] = mapped_column(
        String(80), default="unknown_or_unsupported_plant", nullable=False, index=True
    )
    uncertainty_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    uploaded_image = relationship("UploadedImage", back_populates="identification_results")

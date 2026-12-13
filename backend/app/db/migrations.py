"""Safe idempotent SQLite column migrations preserving existing Phase 1 data."""

from sqlalchemy import Engine, inspect, text


OBSERVATION_PHASE2_COLUMNS = {
    "country_code": "VARCHAR(16)",
    "is_nepal": "BOOLEAN NOT NULL DEFAULT 0",
    "license": "VARCHAR(160)",
    "attribution": "TEXT",
    "dataset_name": "VARCHAR(200)",
}


def ensure_schema_upgrades(engine: Engine) -> None:
    """Add any newly introduced columns to existing SQLite tables without dropping data."""
    inspector = inspect(engine)
    if "observations" in inspector.get_table_names():
        existing_cols = {col["name"] for col in inspector.get_columns("observations")}
        with engine.begin() as conn:
            for col_name, col_ddl in OBSERVATION_PHASE2_COLUMNS.items():
                if col_name not in existing_cols:
                    conn.execute(
                        text(f"ALTER TABLE observations ADD COLUMN {col_name} {col_ddl}")
                    )

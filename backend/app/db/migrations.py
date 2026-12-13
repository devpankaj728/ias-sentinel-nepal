"""Safe idempotent SQLite column migrations preserving existing data across phases."""

from sqlalchemy import Engine, inspect, text


TABLE_COLUMN_UPGRADES = {
    "observations": {
        "country_code": "VARCHAR(16)",
        "is_nepal": "BOOLEAN NOT NULL DEFAULT 0",
        "license": "VARCHAR(160)",
        "attribution": "TEXT",
        "dataset_name": "VARCHAR(200)",
    },
    "citizen_reports": {
        "report_ref": "VARCHAR(64)",
        "reported_species_name": "VARCHAR(200)",
        "province_name": "VARCHAR(100)",
        "district_name": "VARCHAR(100)",
        "photo_path": "VARCHAR(400)",
        "photo_sha256": "VARCHAR(64)",
        "allow_photo_public": "BOOLEAN NOT NULL DEFAULT 1",
    },
    "verification_records": {
        "corrected_species_id": "INTEGER",
    },
}


def ensure_schema_upgrades(engine: Engine) -> None:
    """Add any newly introduced columns to existing SQLite tables without dropping data."""
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    for table_name, columns_map in TABLE_COLUMN_UPGRADES.items():
        if table_name not in existing_tables:
            continue
        existing_cols = {col["name"] for col in inspector.get_columns(table_name)}
        with engine.begin() as conn:
            for col_name, col_ddl in columns_map.items():
                if col_name not in existing_cols:
                    conn.execute(
                        text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_ddl}")
                    )

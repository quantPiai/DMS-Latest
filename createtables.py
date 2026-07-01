"""
Database table creation + mapping-engine column migration.
Run once (or on every deploy – all operations are idempotent).
"""

from config.database import init_db, migrate_add_mapping_columns

print("─── Step 1: Create base tables ────────────────────────────────")
init_db()

print("\n─── Step 2: Add mapping-engine columns (idempotent) ───────────")
migrate_add_mapping_columns()

print("\nAll done – database schema is up to date.")

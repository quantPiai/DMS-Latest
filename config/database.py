"""
Database initialization and connection management
"""

from sqlalchemy import create_engine, Column, Integer, String, DateTime, Float, Text, Numeric
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from pgvector.sqlalchemy import Vector
from datetime import datetime
from config.settings import get_settings

settings = get_settings()

# Create database engine
engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    echo=settings.DEBUG
)

# Session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Declarative base
Base = declarative_base()


class Invoice(Base):
    """Invoice model for PostgreSQL with vector support"""
    __tablename__ = "invoices"

    id = Column(Integer, primary_key=True, index=True)
    file_name = Column(String(255), index=True)
    invoice_number = Column(String(100), unique=True, index=True)
    invoice_date = Column(DateTime, index=True)
    vendor_name = Column(String(255), index=True)
    vendor_address = Column(Text)
    vendor_email = Column(String(255))
    vendor_phone = Column(String(20))
    total_amount = Column(Float, index=True)
    currency = Column(String(10), default="USD")
    line_items = Column(JSONB)           # JSON array of line items
    extracted_text = Column(Text)        # Raw OCR text
    invoice_metadata = Column(JSONB)     # Additional metadata

    # ── Mapping-Engine enriched columns ──────────────────────────────────────
    # Helper 1 – format_filename_quantpi()
    quantpi_filename = Column(String(300), nullable=True)

    # Helper 2 – convert_usd_to_inr()
    total_amount_inr = Column(Numeric(18, 2), nullable=True)

    # Helper 3 – build_full_name()
    vendor_contact_name = Column(String(255), nullable=True)

    # Helper 4 – classify_invoice_amount()
    amount_category = Column(String(20), nullable=True)      # Low / Medium / High

    # Helper 5 – compute_tax_rate()
    effective_tax_rate_pct = Column(Numeric(8, 4), nullable=True)

    # Rule 1  – invoice_number / date concat  (INV-2024-000123/2024-06-01)
    invoice_ref = Column(String(100), nullable=True)

    # Rule 5  – total tax (CGST + SGST + TGST)
    total_tax = Column(Numeric(18, 2), nullable=True)

    # Rule 6  – grand total after discount
    grand_total = Column(Numeric(18, 2), nullable=True)

    # Formula – net amount (subtotal + tax − discount)
    net_amount = Column(Numeric(18, 2), nullable=True)

    # DATE_DIFF – calendar days between invoice date and due date
    payment_days = Column(Integer, nullable=True)

    # Rule 4  – cleaned GSTIN
    vendor_gstin = Column(String(15), nullable=True)

    # Rule 7  – payment terms (passthrough)
    payment_terms = Column(String(50), nullable=True)

    # Mapping-engine lineage report stored as JSONB for auditing
    mapping_lineage = Column(JSONB, nullable=True)
    # ─────────────────────────────────────────────────────────────────────────

    # Vector embeddings for similarity search
    text_embedding = Column(Vector(768))

    # Full-text search index
    search_vector = Column(TSVECTOR)

    # Audit fields
    uploaded_at = Column(DateTime, default=datetime.utcnow, index=True)
    processed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


def get_db():
    """Dependency for getting database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()




def init_db():
    try:
        print("Creating tables...")
        Base.metadata.create_all(bind=engine)
        print("Database initialized successfully!")
    except Exception as e:
        print("ERROR:", e)
        raise

def create_vector_extension():
    """Create pgvector extension for vector similarity search"""
    from sqlalchemy import text
    with engine.begin() as connection:
        try:
            connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            print("pgvector extension created/verified")
        except Exception as e:
            print(f"Note: {e}")


# New mapping-engine columns to add if they don't already exist
_MAPPING_COLUMNS = [
    ("quantpi_filename",       "VARCHAR(300)"),
    ("total_amount_inr",       "NUMERIC(18,2)"),
    ("vendor_contact_name",    "VARCHAR(255)"),
    ("amount_category",        "VARCHAR(20)"),
    ("effective_tax_rate_pct", "NUMERIC(8,4)"),
    ("invoice_ref",            "VARCHAR(100)"),
    ("total_tax",              "NUMERIC(18,2)"),
    ("grand_total",            "NUMERIC(18,2)"),
    ("net_amount",             "NUMERIC(18,2)"),
    ("payment_days",           "INTEGER"),
    ("vendor_gstin",           "VARCHAR(15)"),
    ("payment_terms",          "VARCHAR(50)"),
    ("mapping_lineage",        "JSONB"),
]


def migrate_add_mapping_columns():
    """
    Idempotent ALTER TABLE migration – adds each mapping-engine column to the
    invoices table if it does not already exist.  Safe to call on every startup.
    """
    from sqlalchemy import text, inspect

    inspector = inspect(engine)
    existing = {col["name"] for col in inspector.get_columns("invoices")}

    with engine.begin() as conn:
        for col_name, col_type in _MAPPING_COLUMNS:
            if col_name not in existing:
                conn.execute(
                    text(f"ALTER TABLE invoices ADD COLUMN {col_name} {col_type}")
                )
                print(f"  ✔ Added column: invoices.{col_name}  ({col_type})")
            else:
                print(f"  · Column already exists: invoices.{col_name}")

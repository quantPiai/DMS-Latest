"""
Database initialization and connection management
"""

from sqlalchemy import create_engine, Column, Integer, String, DateTime, Float, Text, LargeBinary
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
    line_items = Column(JSONB)  # JSON array of line items
    extracted_text = Column(Text)  # Raw extracted text from OCR
    invoice_metadata = Column(JSONB)  # Additional metadata
    
    # Vector embeddings for similarity search
    text_embedding = Column(Vector(768))  
    
    # Search index for full-text search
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
    """Initialize database - create tables"""
    Base.metadata.create_all(bind=engine)
    print("Database initialized successfully!")


def create_vector_extension():
    """Create pgvector extension for vector similarity search"""
    from sqlalchemy import text
    with engine.begin() as connection:
        try:
            connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            print("pgvector extension created/verified")
        except Exception as e:
            print(f"Note: {e}")

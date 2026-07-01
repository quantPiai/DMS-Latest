"""
Main FastAPI application for Invoice DMS
"""

import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, UploadFile, File, Depends
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from datetime import datetime
from typing import List, Optional

from config.settings import get_settings
from config.database import get_db, init_db, create_vector_extension, migrate_add_mapping_columns, Invoice
from core.document_processor import DocumentProcessor
from core.rag_pipeline import InvoiceRAG
from core.mapping_engine import map_invoice_with_lineage
from backend.schemas import (
    InvoiceResponse,
    InvoiceCreate,
    SearchQuery,
    SearchResult,
    QuestionResponse,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

settings = get_settings()

# Initialize components
doc_processor = DocumentProcessor()
rag_pipeline = InvoiceRAG()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    # Startup
    logger.info("Starting Invoice DMS Application")
    try:
        create_vector_extension()
        init_db()
        migrate_add_mapping_columns()
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.warning(f"Database initialization note: {e}")
    
    # Create uploads directory if it doesn't exist
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    
    yield
    
    # Shutdown
    logger.info("Shutting down Invoice DMS Application")


# Create FastAPI app
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files
app.mount("/static", StaticFiles(directory="frontend/static"), name="static")


# Health check endpoint
@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENV
    }


# Upload invoice endpoint
@app.post("/api/invoices/upload")
async def upload_invoice(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    4-step pipeline:
      Step 1 — OCR  : PDF → raw text  (Tesseract)
      Step 2 — AI   : text → standard nested ExtractionSchema  (Mistral LLM)
      Step 3 — MAP  : ExtractionSchema → flat DB record  (MappingEngine)
      Step 4 — STORE: flat record → PostgreSQL invoices table
    """
    try:
        if not file.filename.endswith('.pdf'):
            raise HTTPException(status_code=400, detail="Only PDF files are allowed")

        file_path = os.path.join(settings.UPLOAD_DIR, file.filename)
        with open(file_path, 'wb') as f:
            f.write(await file.read())

        logger.info(f"Processing invoice: {file.filename}")

        # ── Step 1 + 2: OCR → LLM → standard ExtractionSchema ────────────
        # invoice_data is a nested dict conforming to ExtractionSchema
        invoice_data = doc_processor.process_invoice(file_path)

        # Convenience accessors into the nested schema
        inv     = invoice_data.get("invoice",  {})
        vendor  = invoice_data.get("vendor",   {})
        amounts = invoice_data.get("amounts",  {})
        v_contact = vendor.get("contact", {})

        # ── Step 3: Mapping Engine ─────────────────────────────────────────
        # Engine reads dot-path source_fields directly against invoice_data
        mapping_result = map_invoice_with_lineage(invoice_data, db_session=db)
        mapped = mapping_result.target_record
        logger.info(
            "Mapping engine: status=%s errors=%d warnings=%d duration=%.1fms",
            mapping_result.status.value,
            mapping_result.error_count,
            mapping_result.warning_count,
            mapping_result.duration_ms,
        )

        # ── Step 3b: Vector embedding ──────────────────────────────────────
        # Build a flat summary for the embedding model
        embedding_input = {
            "invoice_number": inv.get("number"),
            "invoice_date":   inv.get("date"),
            "vendor_name":    vendor.get("name"),
            "total_amount":   amounts.get("total"),
            "currency":       inv.get("currency"),
            "extracted_text": invoice_data.get("extracted_text", ""),
        }
        embedding = rag_pipeline.generate_invoice_embedding(embedding_input)

        # ── Step 4: Persist ────────────────────────────────────────────────
        invoice_number = mapped.get("invoice_number") or inv.get("number") or f"INV-{datetime.utcnow().timestamp()}"

        existing = db.query(Invoice).filter(
            Invoice.invoice_number == invoice_number
        ).first()

        # Parse invoice_date safely
        raw_date = mapped.get("invoice_date") or inv.get("date")
        try:
            invoice_date = datetime.fromisoformat(raw_date) if raw_date else datetime.utcnow()
        except ValueError:
            invoice_date = datetime.utcnow()

        if existing:
            existing.vendor_name    = mapped.get("vendor_name")    or vendor.get("name")
            existing.vendor_address = mapped.get("vendor_address")
            existing.vendor_email   = v_contact.get("email")
            existing.vendor_phone   = v_contact.get("phone")
            existing.total_amount   = amounts.get("total")
            existing.currency       = mapped.get("currency", "USD")
            existing.line_items     = invoice_data.get("line_items", [])
            existing.extracted_text = invoice_data.get("extracted_text")
            existing.processed_at   = datetime.utcnow()
            # Mapping columns
            existing.quantpi_filename       = mapped.get("quantpi_filename")
            existing.total_amount_inr       = mapped.get("total_amount_inr")
            existing.vendor_contact_name    = mapped.get("vendor_contact_name")
            existing.amount_category        = mapped.get("amount_category")
            existing.effective_tax_rate_pct = mapped.get("effective_tax_rate_pct")
            existing.invoice_ref            = mapped.get("invoice_ref")
            existing.total_tax              = mapped.get("total_tax")
            existing.grand_total            = mapped.get("grand_total")
            existing.net_amount             = mapped.get("net_amount")
            existing.payment_days           = mapped.get("payment_days")
            existing.vendor_gstin           = mapped.get("vendor_gstin")
            existing.payment_terms          = mapped.get("payment_terms")
            existing.mapping_lineage        = mapping_result.to_dict()

            db.commit()
            db.refresh(existing)

            return {
                "id":             existing.id,
                "message":        "Invoice updated successfully",
                "invoice_number": existing.invoice_number,
                "vendor_name":    existing.vendor_name,
                "total_amount":   existing.total_amount,
                "amount_category":        existing.amount_category,
                "total_amount_inr":       float(existing.total_amount_inr or 0),
                "effective_tax_rate_pct": float(existing.effective_tax_rate_pct or 0),
                "grand_total":            float(existing.grand_total or 0),
                "payment_days":           existing.payment_days,
                "quantpi_filename":       existing.quantpi_filename,
                "mapping_status":         mapping_result.status.value,
            }

        invoice = Invoice(
            file_name      = invoice_data.get("file_name"),
            invoice_number = invoice_number,
            invoice_date   = invoice_date,
            vendor_name    = mapped.get("vendor_name")    or vendor.get("name"),
            vendor_address = mapped.get("vendor_address"),
            vendor_email   = v_contact.get("email"),
            vendor_phone   = v_contact.get("phone"),
            total_amount   = amounts.get("total"),
            currency       = mapped.get("currency", "USD"),
            line_items     = invoice_data.get("line_items", []),
            extracted_text = invoice_data.get("extracted_text"),
            invoice_metadata = invoice_data,
            text_embedding = embedding,
            processed_at   = datetime.utcnow(),
            # Mapping-engine enriched columns
            quantpi_filename       = mapped.get("quantpi_filename"),
            total_amount_inr       = mapped.get("total_amount_inr"),
            vendor_contact_name    = mapped.get("vendor_contact_name"),
            amount_category        = mapped.get("amount_category"),
            effective_tax_rate_pct = mapped.get("effective_tax_rate_pct"),
            invoice_ref            = mapped.get("invoice_ref"),
            total_tax              = mapped.get("total_tax"),
            grand_total            = mapped.get("grand_total"),
            net_amount             = mapped.get("net_amount"),
            payment_days           = mapped.get("payment_days"),
            vendor_gstin           = mapped.get("vendor_gstin"),
            payment_terms          = mapped.get("payment_terms"),
            mapping_lineage        = mapping_result.to_dict(),
        )

        db.add(invoice)
        db.commit()
        db.refresh(invoice)

        logger.info(f"Invoice saved: id={invoice.id} number={invoice.invoice_number}")

        return {
            "id":             invoice.id,
            "message":        "Invoice processed and saved successfully",
            "invoice_number": invoice.invoice_number,
            "vendor_name":    invoice.vendor_name,
            "total_amount":   invoice.total_amount,
            "amount_category":        invoice.amount_category,
            "total_amount_inr":       float(invoice.total_amount_inr or 0),
            "effective_tax_rate_pct": float(invoice.effective_tax_rate_pct or 0),
            "grand_total":            float(invoice.grand_total or 0),
            "payment_days":           invoice.payment_days,
            "quantpi_filename":       invoice.quantpi_filename,
            "mapping_status":         mapping_result.status.value,
        }

    except Exception as e:
        logger.error(f"Error uploading invoice: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Get all invoices endpoint
@app.get("/api/invoices")
async def get_invoices(
    skip: int = 0,
    limit: int = 20,
    db: Session = Depends(get_db)
) -> List[InvoiceResponse]:
    """Get all invoices with pagination"""
    try:
        invoices = db.query(Invoice).offset(skip).limit(limit).all()
        return invoices
    except Exception as e:
        logger.error(f"Error fetching invoices: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Get single invoice endpoint
@app.get("/api/invoices/{invoice_id}")
async def get_invoice(
    invoice_id: int,
    db: Session = Depends(get_db)
) -> InvoiceResponse:
    """Get specific invoice"""
    try:
        invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
        if not invoice:
            raise HTTPException(status_code=404, detail="Invoice not found")
        return invoice
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching invoice: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Search invoices endpoint (Semantic RAG search)
@app.post("/api/invoices/search")
async def search_invoices(
    query: SearchQuery,
    db: Session = Depends(get_db)
) -> List[SearchResult]:
    """Search invoices using semantic search with RAG"""
    try:
        logger.info(f"Searching invoices: {query.query}")
        
        # Perform semantic search
        results = rag_pipeline.search_similar_invoices(
            query=query.query,
            db_session=db,
            top_k=query.top_k or settings.TOP_K_RESULTS,
            threshold=query.threshold or settings.SIMILARITY_THRESHOLD
        )
        
        return results
    
    except Exception as e:
        logger.error(f"Error searching invoices: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Ask question endpoint
@app.post("/api/invoices/ask")
async def ask_about_invoices(
    query: SearchQuery,
    db: Session = Depends(get_db)
) -> QuestionResponse:
    """Ask question about invoices using RAG"""
    try:
        logger.info(f"Question: {query.query}")
        
        # Search for relevant invoices
        results = rag_pipeline.search_similar_invoices(
            query=query.query,
            db_session=db,
            top_k=3,
        )
        
        # Generate answer using LLM
        answer = rag_pipeline.answer_question_about_invoices(
            question=query.query,
            context=results
        )
        
        return {
            "question": query.query,
            "answer": answer,
            "sources": len(results),
            "retrieved_documents": results[:3]
        }
    
    except Exception as e:
        logger.error(f"Error answering question: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=settings.API_RELOAD,
        log_level=settings.LOG_LEVEL.lower()
    )

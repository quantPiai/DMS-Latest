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
from config.database import get_db, init_db, create_vector_extension, Invoice
from core.document_processor import DocumentProcessor
from core.rag_pipeline import InvoiceRAG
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

# Initialize plugins
from plugins.plugin_manager.manager import PluginManager

plugin_manager = PluginManager()

# Initialize processors
doc_processor = DocumentProcessor()
rag_pipeline = InvoiceRAG()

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
    """Upload and process invoice PDF"""
    try:
        if not file.filename.endswith('.pdf'):
            raise HTTPException(
                status_code=400,
                detail="Only PDF files are allowed"
            )
        
        # Save file temporarily
        file_path = os.path.join(settings.UPLOAD_DIR, file.filename)
        with open(file_path, 'wb') as f:
            content = await file.read()
            f.write(content)
        
        logger.info(f"Processing invoice: {file.filename}")
        # Antivirus Scan
        from plugins.plugin_manager.manager import PluginManager

        plugin_manager = PluginManager()

        antivirus = plugin_manager.get_antivirus()

        scan_result = antivirus.scan_file(file_path)

        if not scan_result["safe"]:
            raise HTTPException(
                status_code=400,
                detail=f"Threat detected: {scan_result['threat']}"
            )
        # Process invoice
        invoice_data = doc_processor.process_invoice(file_path)
        
        # Generate embedding
        embedding = rag_pipeline.generate_invoice_embedding(invoice_data)
        # Check if invoice already exists
        existing_invoice = db.query(Invoice).filter(
            Invoice.invoice_number == invoice_data.get("invoice_number")
        ).first()

        if existing_invoice:

            existing_invoice.vendor_name = invoice_data.get("vendor_name")
            existing_invoice.vendor_address = invoice_data.get("vendor_address")
            existing_invoice.vendor_email = invoice_data.get("vendor_email")
            existing_invoice.vendor_phone = invoice_data.get("vendor_phone")
            existing_invoice.total_amount = invoice_data.get("total_amount")
            existing_invoice.currency = invoice_data.get("currency")
            existing_invoice.line_items = invoice_data.get("line_items")
            existing_invoice.extracted_text = invoice_data.get("extracted_text")
            existing_invoice.processed_at = datetime.utcnow()

            db.commit()
            db.refresh(existing_invoice)

            return {
                "id": existing_invoice.id,
                "message": "Existing invoice updated successfully",
                "invoice_number": existing_invoice.invoice_number,
                "vendor_name": existing_invoice.vendor_name,
                "total_amount": existing_invoice.total_amount,
            }
        
        # Save to database
        invoice = Invoice(
            file_name=invoice_data.get("file_name"),
            invoice_number=invoice_data.get("invoice_number", f"INV-{datetime.utcnow().timestamp()}"),
            invoice_date=datetime.fromisoformat(invoice_data["invoice_date"]) if invoice_data.get("invoice_date") else datetime.utcnow(),
            vendor_name=invoice_data.get("vendor_name"),
            vendor_address=invoice_data.get("vendor_address"),
            vendor_email=invoice_data.get("vendor_email"),
            vendor_phone=invoice_data.get("vendor_phone"),
            total_amount=invoice_data.get("total_amount"),
            currency=invoice_data.get("currency", "USD"),
            line_items=invoice_data.get("line_items", []),
            extracted_text=invoice_data.get("extracted_text"),
            metadata=invoice_data,
            text_embedding=embedding,
            processed_at=datetime.utcnow()
        )
        
        db.add(invoice)
        db.commit()
        db.refresh(invoice)
        
        logger.info(f"Invoice saved successfully: {invoice.id}")
        
        return {
            "id": invoice.id,
            "message": "Invoice processed and saved successfully",
            "invoice_number": invoice.invoice_number,
            "vendor_name": invoice.vendor_name,
            "total_amount": invoice.total_amount,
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

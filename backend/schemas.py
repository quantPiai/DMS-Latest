"""
Pydantic schemas for request/response validation
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime


class LineItem(BaseModel):
    """Line item in invoice"""
    description: str
    quantity: float
    unit_price: float
    amount: float


class InvoiceCreate(BaseModel):
    """Schema for creating invoice"""
    invoice_number: str
    invoice_date: datetime
    vendor_name: str
    vendor_address: Optional[str] = None
    vendor_email: Optional[str] = None
    vendor_phone: Optional[str] = None
    total_amount: float
    currency: str = "USD"
    line_items: List[LineItem] = []
    extracted_text: str
    file_name: str


class InvoiceResponse(BaseModel):
    """Schema for invoice response"""
    id: int
    file_name: str
    invoice_number: str
    invoice_date: datetime
    vendor_name: str
    vendor_address: Optional[str] = None
    vendor_email: Optional[str] = None
    vendor_phone: Optional[str] = None
    total_amount: float
    currency: str
    line_items: List[Dict[str, Any]]
    extracted_text: str
    uploaded_at: datetime
    processed_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class SearchQuery(BaseModel):
    """Schema for search query"""
    query: str = Field(..., description="Search query")
    top_k: Optional[int] = Field(5, description="Number of results to return")
    threshold: Optional[float] = Field(0.5, description="Similarity threshold")


class SearchResult(BaseModel):
    """Schema for search result"""
    id: int
    invoice_number: str
    vendor_name: str
    invoice_date: datetime
    total_amount: float
    currency: str
    similarity: Optional[float] = None
    extracted_text: Optional[str] = None


class QuestionResponse(BaseModel):
    """Schema for question response"""
    question: str
    answer: str
    sources: int
    retrieved_documents: List[SearchResult]

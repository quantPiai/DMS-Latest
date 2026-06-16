"""
Document processing pipeline using Tesseract OCR and LangChain
"""

import os
import logging
from pydoc import text
from typing import Dict, List, Any, Optional
from urllib import response

from click import prompt
from pdf2image import convert_from_path
import pytesseract
from PIL import Image
import json
from datetime import datetime
import re
import requests
import json

logger = logging.getLogger(__name__)


class DocumentProcessor:
    """Process PDF invoices using Tesseract OCR"""
    
    def __init__(self, tesseract_path: Optional[str] = None):
        """Initialize document processor"""
      
        pytesseract.pytesseract.tesseract_cmd = (
            tesseract_path
            or r"C:\Program Files\Tesseract-OCR\tesseract.exe"
        )

        print("TESSERACT =", pytesseract.pytesseract.tesseract_cmd)
    
    def extract_text_from_pdf(self, pdf_path: str) -> str:
        """Extract text from PDF using Tesseract OCR"""
        try:
            logger.info(f"Processing PDF: {pdf_path}")
            
            # Convert PDF to images
            images = convert_from_path(pdf_path, dpi=300,poppler_path=r"C:\Users\chhim\Downloads\poppler-windows-26.02.0-0\poppler-26.02.0\Library\bin"
)
            extracted_text = ""
            
            # Extract text from each page
            for page_num, image in enumerate(images, 1):
                logger.info(f"Processing page {page_num}")
                page_text = pytesseract.image_to_string(image, lang='eng')
                extracted_text += "\n" + page_text
            
            logger.info(f"Successfully extracted text from {len(images)} pages")
            return extracted_text.strip()
        
        except Exception as e:
            logger.error(f"Error extracting text from PDF: {e}")
            raise

    def extract_invoice_with_llm(self, text: str):

        prompt = f"""
    Extract invoice information from the text below.

    Return ONLY valid JSON.

    {{
        "vendor_name": "",
        "invoice_number": "",
        "total_amount": 0
    }}

    Invoice Text:
    {text}
    """

        response = requests.post(
            "http://localhost:11434/api/generate",
            json={
                "model": "mistral",
                "prompt": prompt,
                "stream": False
            },
            timeout=120
        )

        raw_output = response.json()["response"]

        print("\n===== MISTRAL RAW OUTPUT =====")
        print(raw_output)
        print("=============================\n")

        return raw_output
    def parse_invoice_data(self, extracted_text: str) -> Dict[str, Any]:
        """Parse extracted text to structured invoice data"""
        try:
            raw_output = self.extract_invoice_with_llm(extracted_text)

            json_match = re.search(
                r'\{.*\}',
                raw_output,
                re.DOTALL
            )

            if not json_match:
                raise Exception("No JSON found from Mistral")

            llm_data = json.loads(
                json_match.group()
            )
            print("LLM RESULT =", llm_data)

            invoice_number = llm_data.get("invoice_number")
            vendor_name = llm_data.get("vendor_name")

            total_amount = float(
                str(llm_data.get("total_amount"))
                .replace("$", "")
                .replace(",", "")
            )
    
        except Exception as e:
            print("LLM Extraction Failed:", e)

            invoice_number = self._extract_invoice_number(extracted_text)
            vendor_name = self._extract_vendor_name(extracted_text)
            total_amount = self._extract_total_amount(extracted_text)

        invoice_data = {
            "invoice_number": invoice_number,
            "invoice_date": self._extract_invoice_date(extracted_text),
            "vendor_name": vendor_name,
            "vendor_address": self._extract_vendor_address(extracted_text),
            "vendor_email": self._extract_vendor_email(extracted_text),
            "vendor_phone": self._extract_vendor_phone(extracted_text),
            "total_amount": total_amount,
            "currency": self._extract_currency(extracted_text),
            "line_items": self._extract_line_items(extracted_text),
        }
        return invoice_data
    
    def _extract_invoice_number(self, text: str) -> str:
        patterns = [
            r'Invoice\s*Number\s*:?\s*([A-Z0-9\-]+)',
            r'Invoice\s*:?\s*([A-Z0-9\-]+)',
            r'Ref\s*:?\s*([A-Z0-9\-]+)',
            r'RO\s*#\s*:?\s*([A-Z0-9\-]+)',
        ]

        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                value = match.group(1).strip()

            # Must contain at least one digit
                if any(ch.isdigit() for ch in value):
                    return value

    # Search for invoice-like IDs anywhere in text
        matches = re.findall(r'\b[A-Z0-9]+(?:-[A-Z0-9]+)+\b', text)

        for value in matches:
            if any(ch.isdigit() for ch in value):
                return value

    # Fallback unique ID
        return f"INV-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    
    def _extract_invoice_date(self, text: str) -> Optional[str]:
        """Extract invoice date"""
        patterns = [
            r'(?:Date|Invoice Date)[\s\.]*:?\s*(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})',
            r'(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})',
        ]
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                return match.group(1).strip()
        return None
    
    def _extract_vendor_name(self, text: str) -> str:
        lines = [line.strip() for line in text.splitlines() if line.strip()]

        skip_words = [
            "invoice",
            "bill to",
            "billed to",
            "from",
            "project",
            "description",
            "hours",
            "rate",
            "amount",
            "date",
            "due",
            "subtotal",
            "total",
            "balance",
            "currency",
            "email",
            "phone",
            "address",
            "tax",
            "quantity",
            "unit price",
            "line item",
            "description",
            "event date",
            "invoice date",
            "payment due",
            "client",
            "event details",
            "contact",
            "subtotal",
            "tax",
            "service charge"

        ]

        for line in lines[:20]:

            lower_line = line.lower()

            if len(line) < 3:
                continue

            if any(word in lower_line for word in skip_words):
                continue

            if "@" in line:
                continue

        # skip address-like lines
            if any(ch.isdigit() for ch in line):
                continue

        # prefer ALL CAPS names/company names
            if line.isupper():
                return line

    # fallback
        for line in lines[:20]:

            lower_line = line.lower()

            if any(word in lower_line for word in skip_words):
                continue

            if "@" in line:
                continue

            if any(ch.isdigit() for ch in line):
                continue

            return line

    

        return "UNKNOWN"
    
    def _extract_vendor_address(self, text: str) -> str:
        """Extract vendor address"""
        pattern = r'(?:Address|Location)[\s\.]*:?\s*([^\n]*(?:\n[^\n]*)?)'
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).strip()
        return ""
    
    def _extract_vendor_email(self, text: str) -> Optional[str]:
        """Extract vendor email"""
        pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
        match = re.search(pattern, text)
        if match:
            return match.group(0)
        return None
    
    def _extract_vendor_phone(self, text: str) -> Optional[str]:
        """Extract vendor phone"""
        pattern = r'(?:Phone|Tel|Contact)[\s\.]*:?\s*([\+\d\-\(\)\s]{10,})'
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).strip()
        return None
    
    def _extract_total_amount(self, text: str) -> Optional[float]:
        print("\n===== AMOUNT DEBUG =====")
        print(text)
        print("=======================\n")
        patterns = [
            r'GRAND\s+TOTAL[:\s]*\$?\s*([\d,]+\.\d{2})',
            r'TOTAL\s+DUE[:\s]*\$?\s*([\d,]+\.\d{2})',
            r'TOTAL[:\s]*\$?\s*([\d,]+\.\d{2})',
            r'AMOUNT\s+DUE[:\s]*\$?\s*([\d,]+\.\d{2})',
            r'BALANCE[:\s]*\$?\s*([\d,]+\.\d{2})',
            r'BALANCE\s+DUE[:\s]*\$?\s*([\d,]+\.\d{2})',
            r'SUBTOTAL[:\s]*\$?\s*([\d,]+\.\d{2})'
        ]

        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)

            if match:
                try:
                    return float(
                        match.group(1)
                        .replace(",", "")
                    )
                except ValueError:
                    pass
        return None
    def _extract_currency(self, text: str) -> str:
        """Extract currency code"""
        patterns = [
            r'(?:Currency|Currency Code)[\s\.]*:?\s*([A-Z]{3})',
            r'(USD|EUR|GBP|INR|AUD)',
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).upper()
        return "USD"
    
    def _extract_line_items(self, text: str) -> List[Dict[str, Any]]:
        """Extract line items from invoice"""
        line_items = []
        # Look for patterns like: description, quantity, unit price, amount
        patterns = [
            r'([^0-9\n]+?)\s+(\d+(?:\.\d+)?)\s+(?:\$\s*)?(\d+(?:\.\d+)?)\s+(?:\$\s*)?(\d+(?:\.\d+)?)',
        ]
        
        for pattern in patterns:
            matches = re.finditer(pattern, text)
            for match in matches:
                try:
                    line_items.append({
                        "description": match.group(1).strip(),
                        "quantity": float(match.group(2)),
                        "unit_price": float(match.group(3)),
                        "amount": float(match.group(4)),
                    })
                except (ValueError, IndexError):
                    continue
        
        return line_items if line_items else []
    
    def process_invoice(self, pdf_path: str) -> Dict[str, Any]:
        """Complete invoice processing pipeline"""
        try:
            # Extract text
            extracted_text = self.extract_text_from_pdf(pdf_path)
            print("\n========== OCR TEXT ==========")
            print(extracted_text)
            print("==============================\n")
            
            # Parse to structured data
            invoice_data = self.parse_invoice_data(extracted_text)
            invoice_data["extracted_text"] = extracted_text
            invoice_data["file_name"] = os.path.basename(pdf_path)
            invoice_data["processed_at"] = datetime.utcnow().isoformat()
            
            logger.info(f"Invoice processing completed: {invoice_data.get('invoice_number')}")
            return invoice_data
        
        except Exception as e:
            logger.error(f"Error processing invoice: {e}")
            raise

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
            images = convert_from_path(pdf_path, dpi=300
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
        from core.extraction_schema import EXTRACTION_PROMPT_TEMPLATE
        prompt = EXTRACTION_PROMPT_TEMPLATE.format(text=text)

        response = requests.post(
            "http://localhost:11434/api/generate",
            json={
                "model": "mistral",
                "prompt": prompt,
                "stream": False
            },
            timeout=10000
        )

        raw_output = response.json()["response"]

        print("\n===== MISTRAL RAW OUTPUT =====")
        print(raw_output)
        print("=============================\n")

        return raw_output
    def parse_invoice_data(self, extracted_text: str) -> Dict[str, Any]:
        """
        Step 2 — AI Extraction.
        Calls the LLM with the standard extraction prompt and returns a
        normalised nested dict conforming to InvoiceExtractionSchema.
        Falls back to regex extraction if the LLM fails.
        """
        from core.extraction_schema import normalise_extraction

        llm_json: Dict[str, Any] = {}

        try:
            raw_output = self.extract_invoice_with_llm(extracted_text)

            json_match = re.search(r'\{.*\}', raw_output, re.DOTALL)
            if not json_match:
                raise ValueError("No JSON block found in LLM output")

            llm_json = json.loads(json_match.group())
            print("LLM EXTRACTION =", json.dumps(llm_json, indent=2))

        except Exception as e:
            print(f"LLM Extraction Failed ({e}) — falling back to regex")

            # Build a schema-shaped dict from regex extractors so
            # normalise_extraction can fill the same standard structure.
            llm_json = {
                "invoice": {
                    "number":   self._extract_invoice_number(extracted_text),
                    "date":     self._extract_invoice_date(extracted_text),
                    "due_date": self._extract_due_date(extracted_text),
                    "currency": self._extract_currency(extracted_text),
                },
                "vendor": {
                    "name":  self._extract_vendor_name(extracted_text),
                    "gstin": None,
                    "address": {
                        "street":      self._extract_vendor_address(extracted_text),
                        "suite":       None,
                        "city":        None,
                        "state":       None,
                        "postal_code": None,
                        "country":     None,
                    },
                    "contact": {
                        "email": self._extract_vendor_email(extracted_text),
                        "phone": self._extract_vendor_phone(extracted_text),
                    },
                },
                "customer": {},
                "amounts": {
                    "subtotal": self._extract_subtotal(extracted_text)   or 0,
                    "tax":      self._extract_tax_amount(extracted_text) or 0,
                    "discount": self._extract_discount(extracted_text)   or 0,
                    "total":    self._extract_total_amount(extracted_text) or 0,
                    "tax_rate": None,
                },
                "payment": {
                    "terms": self._extract_payment_terms(extracted_text),
                },
                "line_items": self._extract_line_items(extracted_text),
            }

        return normalise_extraction(llm_json)
    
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
    
    def _extract_due_date(self, text: str) -> Optional[str]:
        """Extract payment due date — distinct from invoice date."""
        patterns = [
            r'(?:Due\s*Date|Payment\s*Due|Due\s*By|Due)[\s:\.]*([A-Za-z]+\s+\d{1,2},?\s+\d{4})',
            r'(?:Due\s*Date|Payment\s*Due|Due\s*By|Due)[\s:\.]*(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})',
            r'Due[:\s]+([A-Za-z]+\s+\d{1,2},?\s+\d{4})',
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                raw = match.group(1).strip()
                return self._normalise_date(raw)
        return None

    def _extract_invoice_date(self, text: str) -> Optional[str]:
        """Extract invoice / issue date."""
        patterns = [
            r'(?:Invoice\s*Date|Date\s*Issued|Issue\s*Date|Date)[\s:\.]*([A-Za-z]+\s+\d{1,2},?\s+\d{4})',
            r'(?:Invoice\s*Date|Date\s*Issued|Issue\s*Date|Date)[\s:\.]*(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})',
            r'(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})',
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                raw = match.group(1).strip()
                return self._normalise_date(raw)
        return None

    @staticmethod
    def _normalise_date(raw: str) -> Optional[str]:
        """Convert a variety of date strings → ISO-8601 YYYY-MM-DD."""
        import calendar
        month_map = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}
        month_map.update({m.lower(): i for i, m in enumerate(calendar.month_abbr) if m})

        # "March 03, 2026" or "March 3 2026"
        m = re.match(
            r'([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})', raw
        )
        if m:
            mon = month_map.get(m.group(1).lower())
            if mon:
                return f"{m.group(3)}-{mon:02d}-{int(m.group(2)):02d}"

        # numeric formats
        for fmt in ("%m/%d/%Y", "%d/%m/%Y", "%m-%d-%Y", "%d-%m-%Y",
                    "%m/%d/%y", "%d/%m/%y"):
            try:
                return datetime.strptime(raw, fmt).strftime("%Y-%m-%d")
            except ValueError:
                pass
        return raw  # return as-is if nothing matched

    def _extract_subtotal(self, text: str) -> Optional[float]:
        """Extract subtotal (before tax/discount)."""
        patterns = [
            r'Sub[-\s]?Total[\s:]*\$?\s*([\d,]+\.\d{2})',
            r'Subtotal[\s:]*\$?\s*([\d,]+\.\d{2})',
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                try:
                    return float(match.group(1).replace(",", ""))
                except ValueError:
                    pass
        return None

    def _extract_tax_amount(self, text: str) -> Optional[float]:
        """Extract tax / GST / VAT amount as a float."""
        patterns = [
            r'Tax\s*\([\d.]+%\)[\s:]*\$?\s*([\d,]+\.\d{2})',
            r'GST[\s:]*\$?\s*([\d,]+\.\d{2})',
            r'VAT[\s:]*\$?\s*([\d,]+\.\d{2})',
            r'Tax[\s:]*\$?\s*([\d,]+\.\d{2})',
            r'HST[\s:]*\$?\s*([\d,]+\.\d{2})',
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                try:
                    return float(match.group(1).replace(",", ""))
                except ValueError:
                    pass
        return None

    def _extract_discount(self, text: str) -> Optional[float]:
        """Extract discount amount as a positive float."""
        patterns = [
            r'Discount\s*\([\d.]+%\)[\s:]*-?\$?\s*([\d,]+\.\d{2})',
            r'Discount[\s:]*-?\$?\s*([\d,]+\.\d{2})',
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                try:
                    return abs(float(match.group(1).replace(",", "")))
                except ValueError:
                    pass
        return None

    def _extract_payment_terms(self, text: str) -> Optional[str]:
        """Extract payment terms e.g. 'Net 30', 'Due on receipt'."""
        patterns = [
            r'(?:Payment\s*Terms?|Terms?)[\s:]*([^\n]{3,40})',
            r'\b(Net\s*\d+)\b',
            r'\b(Due\s+on\s+[Rr]eceipt)\b',
            r'\b(Immediate(?:ly)?)\b',
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                val = match.group(1).strip().rstrip(".")
                # Ignore lines that are just filler
                if len(val) <= 40 and not any(
                    w in val.lower()
                    for w in ("wire", "bank", "routing", "ach", "account")
                ):
                    return val
        return None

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
        """
        Complete invoice processing pipeline.
        Returns a standard nested ExtractionSchema dict.
        """
        try:
            extracted_text = self.extract_text_from_pdf(pdf_path)
            print("\n========== OCR TEXT ==========")
            print(extracted_text)
            print("==============================\n")

            file_name = os.path.basename(pdf_path)

            # parse_invoice_data returns the normalised nested schema dict
            from core.extraction_schema import normalise_extraction
            invoice_data = self.parse_invoice_data(extracted_text)

            # Attach extraction metadata — stored separately, not mixed into schema
            invoice_data["file_name"]      = file_name
            invoice_data["extracted_text"] = extracted_text
            invoice_data["processed_at"]   = datetime.utcnow().isoformat()

            logger.info(f"Invoice processing completed: {invoice_data['invoice']['number']}")
            return invoice_data

        except Exception as e:
            logger.error(f"Error processing invoice: {e}")
            raise

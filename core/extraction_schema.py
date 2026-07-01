"""
core/extraction_schema.py
=========================
Standard Extraction Schema for Invoice AI DMS
----------------------------------------------
This is the FIXED contract between the LLM extractor and the Mapping Engine.

Architecture
------------
  OCR Text
     │
     ▼  (Step 1)
  DocumentProcessor.extract_text_from_pdf()
     │
     ▼  (Step 2)
  DocumentProcessor.extract_invoice_with_llm()
     │   → LLM always returns THIS schema structure (InvoiceExtractionSchema)
     │   → No mapping happens here. Pure extraction only.
     ▼
  ExtractionSchema dict  (nested JSON)
     │
     ▼  (Step 3)
  MappingEngine.execute()
     │   → Reads declarative MappingRules (source dot-paths → target columns)
     │   → Applies DSL / REGISTERED / HANDLER / FORMULA / DATE_DIFF transforms
     ▼
  Target Record dict  (flat, DB-ready)
     │
     ▼  (Step 4)
  Invoice row inserted into PostgreSQL

Key design principle
--------------------
The mapping JSON depends on THIS schema, NOT on raw OCR text.
Any invoice layout (tech, construction, medical, catering…) gets mapped
to the same target columns — only the extraction prompt changes.

Standard Schema (as returned by the LLM):

{
  "invoice": {
    "number":   string,
    "date":     "YYYY-MM-DD",
    "due_date": "YYYY-MM-DD",
    "currency": string
  },
  "vendor": {
    "name": string,
    "gstin": string | null,
    "address": {
      "street":      string,
      "suite":       string | null,
      "city":        string,
      "state":       string,
      "postal_code": string,
      "country":     string
    },
    "contact": {
      "email": string | null,
      "phone": string | null
    }
  },
  "customer": {
    "company":     string | null,
    "contact":     string | null,
    "designation": string | null,
    "address": {
      "street":      string | null,
      "floor":       string | null,
      "city":        string | null,
      "state":       string | null,
      "postal_code": string | null
    },
    "email": string | null
  },
  "amounts": {
    "subtotal": float,
    "tax":      float,
    "discount": float,
    "total":    float,
    "tax_rate": float | null
  },
  "payment": {
    "terms":   string | null,
    "bank":    string | null,
    "routing": string | null,
    "account": string | null
  },
  "line_items": [
    {
      "description": string,
      "qty":         float,
      "rate":        float,
      "amount":      float
    }
  ]
}
"""

from typing import Any, Dict, List, Optional


# ─────────────────────────────────────────────────────────────────────────────
# LLM Prompt Template
# ─────────────────────────────────────────────────────────────────────────────

EXTRACTION_PROMPT_TEMPLATE = """
You are an invoice data extraction engine.
Extract ALL fields from the invoice text below and return ONLY valid JSON.
Use null for any field that cannot be found.
All dates must be formatted as YYYY-MM-DD.
All amounts must be plain numbers (no currency symbols or commas).

Return this exact JSON structure:

{{
  "invoice": {{
    "number":   "",
    "date":     "",
    "due_date": "",
    "currency": "USD"
  }},
  "vendor": {{
    "name": "",
    "gstin": null,
    "address": {{
      "street":      "",
      "suite":       null,
      "city":        "",
      "state":       "",
      "postal_code": "",
      "country":     ""
    }},
    "contact": {{
      "email": null,
      "phone": null
    }}
  }},
  "customer": {{
    "company":     null,
    "contact":     null,
    "designation": null,
    "address": {{
      "street":      null,
      "floor":       null,
      "city":        null,
      "state":       null,
      "postal_code": null
    }},
    "email": null
  }},
  "amounts": {{
    "subtotal": 0,
    "tax":      0,
    "discount": 0,
    "total":    0,
    "tax_rate": null
  }},
  "payment": {{
    "terms":   null,
    "bank":    null,
    "routing": null,
    "account": null
  }},
  "line_items": []
}}

Invoice Text:
{text}
"""


# ─────────────────────────────────────────────────────────────────────────────
# Schema Validator & Normaliser
# ─────────────────────────────────────────────────────────────────────────────

def _safe_float(value: Any, default: float = 0.0) -> float:
    """Coerce a value to float safely."""
    if value is None:
        return default
    try:
        return float(str(value).replace(",", "").replace("$", "").strip())
    except (ValueError, TypeError):
        return default


def _safe_str(value: Any) -> Optional[str]:
    """Return stripped string or None."""
    if value is None:
        return None
    s = str(value).strip()
    return s if s else None


def normalise_extraction(raw: Dict[str, Any], file_name: str = "") -> Dict[str, Any]:
    """
    Validate and normalise a raw LLM extraction dict against the standard schema.

    - Fills in missing keys with safe defaults
    - Coerces amounts to float
    - Strips whitespace from strings
    - Adds file_name for the mapping engine

    Returns a fully-populated standard extraction dict.
    """
    invoice  = raw.get("invoice")  or {}
    vendor   = raw.get("vendor")   or {}
    v_addr   = vendor.get("address")  or {}
    v_contact= vendor.get("contact")  or {}
    customer = raw.get("customer") or {}
    c_addr   = customer.get("address") or {}
    amounts  = raw.get("amounts")  or {}
    payment  = raw.get("payment")  or {}
    items    = raw.get("line_items") or []

    return {
        "invoice": {
            "number":   _safe_str(invoice.get("number"))   or _safe_str(invoice.get("invoice_number")),
            "date":     _safe_str(invoice.get("date"))     or _safe_str(invoice.get("invoice_date")),
            "due_date": _safe_str(invoice.get("due_date")),
            "currency": (_safe_str(invoice.get("currency")) or "USD").upper(),
        },
        "vendor": {
            "name":  _safe_str(vendor.get("name"))  or _safe_str(vendor.get("vendor_name")),
            "gstin": _safe_str(vendor.get("gstin")),
            "address": {
                "street":      _safe_str(v_addr.get("street")),
                "suite":       _safe_str(v_addr.get("suite")),
                "city":        _safe_str(v_addr.get("city")),
                "state":       _safe_str(v_addr.get("state")),
                "postal_code": _safe_str(v_addr.get("postal_code")) or _safe_str(v_addr.get("zipcode")),
                "country":     _safe_str(v_addr.get("country")),
            },
            "contact": {
                "email": _safe_str(v_contact.get("email")),
                "phone": _safe_str(v_contact.get("phone")),
            },
        },
        "customer": {
            "company":     _safe_str(customer.get("company")),
            "contact":     _safe_str(customer.get("contact")),
            "designation": _safe_str(customer.get("designation")),
            "address": {
                "street":      _safe_str(c_addr.get("street")),
                "floor":       _safe_str(c_addr.get("floor")),
                "city":        _safe_str(c_addr.get("city")),
                "state":       _safe_str(c_addr.get("state")),
                "postal_code": _safe_str(c_addr.get("postal_code")),
            },
            "email": _safe_str(customer.get("email")),
        },
        "amounts": {
            "subtotal": _safe_float(amounts.get("subtotal")),
            "tax":      _safe_float(amounts.get("tax")),
            "discount": _safe_float(amounts.get("discount")),
            "total":    _safe_float(amounts.get("total")),
            "tax_rate": amounts.get("tax_rate"),   # keep None if absent
        },
        "payment": {
            "terms":   _safe_str(payment.get("terms")),
            "bank":    _safe_str(payment.get("bank")),
            "routing": _safe_str(payment.get("routing")),
            "account": _safe_str(payment.get("account")),
        },
        "line_items": [
            {
                "description": _safe_str(li.get("description")) or "",
                "qty":         _safe_float(li.get("qty") or li.get("quantity"), 1.0),
                "rate":        _safe_float(li.get("rate") or li.get("unit_price")),
                "amount":      _safe_float(li.get("amount")),
            }
            for li in (items if isinstance(items, list) else [])
        ],
        # Metadata – consumed by the mapping engine but not part of LLM output
        "file_name": file_name,
    }

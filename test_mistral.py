import requests

ocr_text = """
ECHO CHAMBER PRODUCTIONS

Invoice: EC-2026-0302-77

Balance Due: $15,910.35
"""

prompt = f"""
Extract invoice data and return ONLY JSON.

Fields:
- vendor_name
- invoice_number
- total_amount

Invoice Text:
{ocr_text}
"""

response = requests.post(
    "http://localhost:11434/api/generate",
    json={
        "model": "mistral",
        "prompt": prompt,
        "stream": False
    }
)

print(response.json()["response"])
# API Documentation - Invoice DMS

## Overview

The Invoice DMS API is a RESTful API built with FastAPI for managing and searching invoices using AI/ML capabilities.

## Base URL

```
http://localhost:8000/api
```

## Authentication

Currently, no authentication is required. In production, implement JWT tokens or API keys.

## Response Format

All responses are in JSON format.

### Success Response (200 OK)
```json
{
  "id": 1,
  "message": "Success message",
  "data": {}
}
```

### Error Response (4xx, 5xx)
```json
{
  "detail": "Error description"
}
```

---

## Endpoints

### 1. Health Check

**Endpoint**: `GET /health`

**Description**: Check if the API is running

**Response**:
```json
{
  "status": "healthy",
  "app": "Invoice DMS",
  "version": "1.0.0",
  "environment": "development"
}
```

---

### 2. Upload Invoice

**Endpoint**: `POST /invoices/upload`

**Description**: Upload a PDF invoice for processing

**Content-Type**: `multipart/form-data`

**Parameters**:
- `file` (required, file): PDF invoice file

**Example**:
```bash
curl -X POST "http://localhost:8000/api/invoices/upload" \
  -H "accept: application/json" \
  -F "file=@invoice.pdf"
```

**Response** (200 OK):
```json
{
  "id": 1,
  "message": "Invoice processed and saved successfully",
  "invoice_number": "INV-001",
  "vendor_name": "Acme Corp",
  "total_amount": 5000.00
}
```

**Errors**:
- 400: Only PDF files are allowed
- 500: Processing error

---

### 3. Get All Invoices

**Endpoint**: `GET /invoices`

**Description**: Retrieve all invoices with pagination

**Query Parameters**:
- `skip` (optional, int): Number of records to skip (default: 0)
- `limit` (optional, int): Number of records to return (default: 20)

**Example**:
```bash
curl "http://localhost:8000/api/invoices?skip=0&limit=10"
```

**Response** (200 OK):
```json
[
  {
    "id": 1,
    "file_name": "invoice_001.pdf",
    "invoice_number": "INV-001",
    "invoice_date": "2024-01-15T10:30:00",
    "vendor_name": "Acme Corp",
    "vendor_address": "123 Main St",
    "vendor_email": "contact@acme.com",
    "vendor_phone": "555-1234",
    "total_amount": 5000.00,
    "currency": "USD",
    "line_items": [
      {
        "description": "Product A",
        "quantity": 2,
        "unit_price": 2500,
        "amount": 5000
      }
    ],
    "extracted_text": "...",
    "uploaded_at": "2024-01-15T10:30:00",
    "processed_at": "2024-01-15T10:31:00"
  }
]
```

---

### 4. Get Single Invoice

**Endpoint**: `GET /invoices/{invoice_id}`

**Description**: Retrieve a specific invoice by ID

**Path Parameters**:
- `invoice_id` (required, int): Invoice ID

**Example**:
```bash
curl "http://localhost:8000/api/invoices/1"
```

**Response** (200 OK):
```json
{
  "id": 1,
  "file_name": "invoice_001.pdf",
  "invoice_number": "INV-001",
  ...
}
```

**Errors**:
- 404: Invoice not found
- 500: Server error

---

### 5. Semantic Search (RAG)

**Endpoint**: `POST /invoices/search`

**Description**: Search invoices using semantic search with RAG

**Content-Type**: `application/json`

**Request Body**:
```json
{
  "query": "invoices from Acme Corp over $5000",
  "top_k": 5,
  "threshold": 0.5
}
```

**Parameters**:
- `query` (required, string): Search query in natural language
- `top_k` (optional, int): Number of results to return (default: 5)
- `threshold` (optional, float): Similarity threshold 0-1 (default: 0.5)

**Example**:
```bash
curl -X POST "http://localhost:8000/api/invoices/search" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "invoices from Acme Corp",
    "top_k": 5,
    "threshold": 0.5
  }'
```

**Response** (200 OK):
```json
[
  {
    "id": 1,
    "invoice_number": "INV-001",
    "vendor_name": "Acme Corp",
    "invoice_date": "2024-01-15T10:30:00",
    "total_amount": 5000.00,
    "currency": "USD",
    "similarity": 0.95,
    "extracted_text": "..."
  },
  {
    "id": 2,
    "invoice_number": "INV-002",
    "vendor_name": "Acme Corp",
    "invoice_date": "2024-01-20T11:00:00",
    "total_amount": 3000.00,
    "currency": "USD",
    "similarity": 0.87,
    "extracted_text": "..."
  }
]
```

**Search Query Examples**:
- `"invoices from Acme Corporation"`
- `"high value invoices over $10000"`
- `"invoices from January 2024"`
- `"vendor contact information"`

---

### 6. Ask Question (RAG with LLM)

**Endpoint**: `POST /invoices/ask`

**Description**: Ask a question about invoices using RAG with LLM

**Content-Type**: `application/json`

**Request Body**:
```json
{
  "query": "What is the total amount of invoices from vendor ABC?",
  "top_k": 3
}
```

**Parameters**:
- `query` (required, string): Question about invoices
- `top_k` (optional, int): Number of context documents (default: 3)

**Example**:
```bash
curl -X POST "http://localhost:8000/api/invoices/ask" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What is the total amount of invoices from ABC Corp?",
    "top_k": 3
  }'
```

**Response** (200 OK):
```json
{
  "question": "What is the total amount of invoices from ABC Corp?",
  "answer": "Based on the retrieved invoices, ABC Corp has submitted 3 invoices totaling $15,000.00 USD. The invoices are: INV-001 ($5000), INV-003 ($7000), and INV-005 ($3000).",
  "sources": 3,
  "retrieved_documents": [
    {
      "id": 1,
      "invoice_number": "INV-001",
      "vendor_name": "ABC Corp",
      "invoice_date": "2024-01-15T10:30:00",
      "total_amount": 5000.00,
      "currency": "USD"
    },
    {
      "id": 3,
      "invoice_number": "INV-003",
      "vendor_name": "ABC Corp",
      "invoice_date": "2024-01-20T11:00:00",
      "total_amount": 7000.00,
      "currency": "USD"
    },
    {
      "id": 5,
      "invoice_number": "INV-005",
      "vendor_name": "ABC Corp",
      "invoice_date": "2024-02-01T09:30:00",
      "total_amount": 3000.00,
      "currency": "USD"
    }
  ]
}
```

**Question Examples**:
- `"What is the total amount of all invoices?"`
- `"Which vendor has the highest invoice amount?"`
- `"List all invoices from January 2024"`
- `"What is the average invoice amount?"`
- `"Show invoices with amount greater than $5000"`

---

## Data Models

### Invoice Model

```json
{
  "id": "integer",
  "file_name": "string",
  "invoice_number": "string (unique)",
  "invoice_date": "timestamp",
  "vendor_name": "string",
  "vendor_address": "string",
  "vendor_email": "string",
  "vendor_phone": "string",
  "total_amount": "float",
  "currency": "string (USD, EUR, GBP, etc.)",
  "line_items": [
    {
      "description": "string",
      "quantity": "float",
      "unit_price": "float",
      "amount": "float"
    }
  ],
  "extracted_text": "string",
  "metadata": "object",
  "uploaded_at": "timestamp",
  "processed_at": "timestamp"
}
```

### Search Query Model

```json
{
  "query": "string (required)",
  "top_k": "integer (optional, default: 5)",
  "threshold": "float (optional, default: 0.5, range: 0-1)"
}
```

---

## Error Codes

| Code | Description |
|------|-------------|
| 200 | Success |
| 400 | Bad Request (invalid input) |
| 404 | Not Found |
| 422 | Validation Error |
| 500 | Internal Server Error |

---

## Rate Limiting

Currently not implemented. Will be added in production.

---

## Pagination

Use `skip` and `limit` parameters:

```bash
# Get records 0-20
GET /invoices?skip=0&limit=20

# Get records 20-40
GET /invoices?skip=20&limit=20

# Get records 40-60
GET /invoices?skip=40&limit=20
```

---

## Search Performance

- Semantic search uses vector similarity with pgvector
- Results are scored by cosine similarity (0-1)
- Adjustable threshold filters results
- IVFFlat indexing provides fast approximate search

---

## Best Practices

1. **Upload PDFs**: 
   - Use clear, high-quality invoices
   - Ensure text is readable
   - Single invoice per PDF

2. **Searching**:
   - Use natural language queries
   - Adjust threshold for more/fewer results
   - Use specific vendor names or amounts

3. **Questions**:
   - Ask specific questions about invoice data
   - Include relevant context in questions
   - Check retrieved documents for accuracy

---

## Testing

### Using cURL

```bash
# Health check
curl http://localhost:8000/api/health

# Get all invoices
curl http://localhost:8000/api/invoices

# Search
curl -X POST http://localhost:8000/api/invoices/search \
  -H "Content-Type: application/json" \
  -d '{"query": "Acme Corp"}'
```

### Using Python Requests

```python
import requests

# Search
response = requests.post(
    'http://localhost:8000/api/invoices/search',
    json={
        'query': 'invoices from Acme',
        'top_k': 5,
        'threshold': 0.5
    }
)
print(response.json())

# Ask question
response = requests.post(
    'http://localhost:8000/api/invoices/ask',
    json={
        'query': 'What is total amount?',
        'top_k': 3
    }
)
print(response.json())
```

---

## Interactive Documentation

Access the interactive API documentation:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

These provide interactive endpoints to test the API directly.

---

**Last Updated**: January 2024
**Version**: 1.0.0

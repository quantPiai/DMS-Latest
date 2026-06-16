# Invoice DMS - AI-Powered Document Management System

A sophisticated **Retrieval-Augmented Generation (RAG)** system for intelligent invoice processing and management using **LangChain**, **PostgreSQL Vector DB**, **Tesseract OCR**, and **Ollama (Mistral)**.

## 🎯 Project Overview

Invoice DMS is an enterprise-grade document management system that:

- **📄 Uploads**: Accept multiple PDF invoices through a web interface
- **🔍 OCR Processing**: Extract text using Tesseract OCR with high accuracy
- **🧠 AI Extraction**: Parse extracted text to structured JSON fields (invoice number, vendor, amount, line items, etc.)
- **🗄️ Vector DB Storage**: Store invoices with embeddings in PostgreSQL vector database for semantic search
- **🔎 Semantic Search**: Search invoices using natural language queries with RAG
- **💬 Question Answering**: Ask questions about invoices using context-aware LLM responses
- **🌍 Open Source LLM**: Uses Ollama with Mistral model for local, privacy-preserving AI

## 📁 Project Structure

```
DMS/
├── app.py                      # Main FastAPI app with routes
├── requirements.txt            # Python dependencies
├── .env.dev                    # Development environment variables
├── .env.prod                   # Production environment variables
│
├── backend/                    # Backend FastAPI services
│   ├── main.py                # API endpoints
│   ├── schemas.py             # Pydantic models
│   └── __init__.py
│
├── core/                       # Core business logic
│   ├── document_processor.py   # Tesseract OCR & invoice parsing
│   ├── rag_pipeline.py         # LangChain RAG & embeddings
│   └── __init__.py
│
├── config/                     # Configuration
│   ├── settings.py            # Application settings
│   ├── database.py            # SQLAlchemy models & DB setup
│   ├── init.sql               # PostgreSQL initialization
│   └── __init__.py
│
├── frontend/                   # Web interface
│   ├── templates/
│   │   ├── upload.html        # Upload invoices page
│   │   └── search.html        # Search/RAG page
│   └── static/
│       ├── styles.css         # Styling
│       ├── upload.js          # Upload page logic
│       └── search.js          # Search page logic
│
├── docker/                     # Docker configuration
│   ├── docker-compose.dev.yml # Development compose
│   ├── docker-compose.prod.yml# Production compose
│   ├── Dockerfile.dev
│   └── Dockerfile.prod
│
├── uploads/                    # PDF upload directory
├── logs/                       # Application logs
└── README.md                   # This file
```

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- Docker & Docker Compose
- Tesseract OCR
- PostgreSQL 15+
- Ollama (for local Mistral model)

### 1. Development Environment Setup

#### Option A: Docker (Recommended)

```bash
# Navigate to project
cd d:\Satish_Personal\Projects\DMS

# Start development environment
docker-compose -f docker/docker-compose.dev.yml up -d

# Initialize database and download Mistral model
docker exec dms-app-dev python -c "from config.database import init_db, create_vector_extension; create_vector_extension(); init_db()"
docker exec dms-ollama-dev ollama pull mistral

# Access application
# - Upload: http://localhost:8000/upload
# - Search: http://localhost:8000/search
# - API Docs: http://localhost:8000/docs
```

#### Option B: Local Development

```bash
# 1. Create virtual environment
python -m venv venv
venv\Scripts\activate

# 2. Install Tesseract OCR (Windows)
# Download from: https://github.com/UB-Mannheim/tesseract/wiki
# Install to: C:\Program Files\Tesseract-OCR

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set environment
copy .env.dev .env

# 5. Start PostgreSQL (docker or local)
docker run -d \
  --name postgres-dms \
  -e POSTGRES_USER=dms_user \
  -e POSTGRES_PASSWORD=dms_dev_password \
  -e POSTGRES_DB=dms_dev \
  -p 5432:5432 \
  postgres:15-alpine

# 6. Start Ollama and pull Mistral
ollama serve  # In another terminal
ollama pull mistral

# 7. Initialize database
python -c "from config.database import init_db, create_vector_extension; create_vector_extension(); init_db()"

# 8. Run application
python -m uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

### 2. Windows Setup (Powershell)

```powershell
# Copy and save this as setup.ps1
cd "D:\Satish_Personal\Projects\DMS"

# Create virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Set environment
Copy-Item .env.dev -Destination .env

# Start services using Docker
docker-compose -f docker/docker-compose.dev.yml up -d

# Wait for services to be ready
Start-Sleep -Seconds 10

# Initialize database
python -c "from config.database import init_db, create_vector_extension; create_vector_extension(); init_db()"

# Download Mistral model
docker exec dms-ollama-dev ollama pull mistral

# Run app
python -m uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

Save as `setup_dev.ps1` and run:
```powershell
.\setup_dev.ps1
```

## 📝 API Endpoints

### Health Check
```bash
GET /api/health
```

### Upload Invoice
```bash
POST /api/invoices/upload
Content-Type: multipart/form-data

# Uploads PDF, extracts with OCR, processes with LLM, stores with embeddings
```

### Get All Invoices
```bash
GET /api/invoices?skip=0&limit=20
```

### Get Single Invoice
```bash
GET /api/invoices/{invoice_id}
```

### Semantic Search (RAG)
```bash
POST /api/invoices/search
Content-Type: application/json

{
  "query": "invoices from Acme Corp over $5000",
  "top_k": 5,
  "threshold": 0.5
}
```

### Ask Question (RAG with LLM)
```bash
POST /api/invoices/ask
Content-Type: application/json

{
  "query": "What is the total amount of invoices from vendor ABC?",
  "top_k": 3
}
```

## 🌐 Web Pages

### Upload Invoices (`/upload`)
- Drag & drop PDF invoices
- Automatic OCR processing
- Real-time status updates
- View recently uploaded invoices

### Search Invoices (`/search`)
- **Semantic Search Tab**: Find invoices using natural language
  - Adjustable similarity threshold
  - Top K results filter
  
- **Ask Question Tab**: Ask questions using RAG
  - Context-aware LLM responses
  - Source document retrieval
  - Similarity scoring

## 🔧 Configuration

### Development (`.env.dev`)
```env
ENV=development
DEBUG=true
DB_HOST=localhost
DB_PORT=5432
DB_USER=dms_user
DB_PASSWORD=dms_dev_password
DB_NAME=dms_dev
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=mistral
```

### Production (`.env.prod`)
```env
ENV=production
DEBUG=false
DB_HOST=${DB_HOST}  # Set via environment
DB_PORT=5432
DB_USER=${DB_USER}
DB_PASSWORD=${DB_PASSWORD}
DB_NAME=dms_prod
OLLAMA_BASE_URL=http://ollama-service:11434
```

## 📊 Database Schema

### Invoices Table
```sql
- id (PRIMARY KEY)
- file_name (VARCHAR)
- invoice_number (UNIQUE, indexed)
- invoice_date (TIMESTAMP, indexed)
- vendor_name (VARCHAR, indexed)
- vendor_address (TEXT)
- vendor_email (VARCHAR)
- vendor_phone (VARCHAR)
- total_amount (FLOAT, indexed)
- currency (VARCHAR)
- line_items (JSONB)
- extracted_text (TEXT)
- metadata (JSONB)
- text_embedding (vector(384)) - Mistral embeddings
- uploaded_at (TIMESTAMP, indexed)
- processed_at (TIMESTAMP)
- created_at (TIMESTAMP)
- updated_at (TIMESTAMP)
```

## 🧠 AI/ML Pipeline

### Document Processing
```
PDF Upload
  → Tesseract OCR (300 DPI)
  → Text Extraction
  → Regex-based Field Parsing
  → JSON Structuring
  → PostgreSQL Storage
```

### RAG (Retrieval-Augmented Generation)
```
User Query
  → Generate Embedding (Ollama Mistral)
  → Vector Similarity Search (pgvector)
  → Retrieve Top K Documents
  → Send to LLM with Context
  → Generate Response
```

### Embedding Storage
- **Embedding Model**: Mistral (384 dimensions)
- **Vector DB**: PostgreSQL with pgvector extension
- **Similarity Metric**: Cosine similarity
- **Search Type**: IVFFlat indexing for fast approximate search

## 🐳 Docker Deployment

### Development
```bash
docker-compose -f docker/docker-compose.dev.yml up -d
```

### Production
```bash
# Set environment variables
export DB_USER=your_user
export DB_PASSWORD=your_password

docker-compose -f docker/docker-compose.prod.yml up -d
```

## 📈 Performance Optimization

1. **Vector Indexing**: IVFFlat index on embeddings for fast search
2. **Database Indexes**: Multiple indexes for common queries
3. **Connection Pooling**: SQLAlchemy connection pool management
4. **Caching**: Results caching for frequent queries
5. **Batch Processing**: Process multiple invoices efficiently

## 🔒 Security Features

- Non-root Docker user (production)
- Environment variable secrets management
- SQL injection protection (SQLAlchemy ORM)
- CORS configuration for frontend
- Input validation (Pydantic models)
- Secure file upload handling

## 📝 Logging

Application logs are stored in `logs/` directory:
- Development: Detailed DEBUG level logs
- Production: INFO level logs only
- Structured logging with timestamps

## 🆘 Troubleshooting

### Tesseract OCR Not Found
```bash
# Windows
# Download from: https://github.com/UB-Mannheim/tesseract/wiki
# After installation, set path in code or environment

# Linux
sudo apt-get install tesseract-ocr

# macOS
brew install tesseract
```

### PostgreSQL Connection Error
```bash
# Check if PostgreSQL is running
docker ps | grep postgres

# Restart if needed
docker restart dms-postgres-dev
```

### Ollama Model Not Loaded
```bash
# Check Ollama service
docker logs dms-ollama-dev

# Pull model
docker exec dms-ollama-dev ollama pull mistral
```

### Port Already in Use
```bash
# Kill process on port 8000
# Windows
netstat -ano | findstr :8000
taskkill /PID <PID> /F

# Linux/macOS
lsof -i :8000
kill -9 <PID>
```

## 📚 Additional Resources

- **LangChain**: https://langchain.com
- **FastAPI**: https://fastapi.tiangolo.com
- **Ollama**: https://ollama.ai
- **PostgreSQL pgvector**: https://github.com/pgvector/pgvector
- **Tesseract OCR**: https://github.com/tesseract-ocr/tesseract

## 📄 License

This project is provided as-is for educational and commercial use.

## 🤝 Support

For issues or questions:
1. Check the troubleshooting section
2. Review logs in `logs/` directory
3. Check API documentation at `http://localhost:8000/docs`

---

**Built with ❤️ using LangChain, RAG, and Open Source AI**

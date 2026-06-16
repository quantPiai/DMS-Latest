# Invoice DMS - Quick Reference

## 🚀 Start Application (30 seconds)

### Docker (Recommended)
```powershell
cd D:\Satish_Personal\Projects\DMS
docker-compose -f docker/docker-compose.dev.yml up -d
docker exec dms-app-dev python -c "from config.database import init_db, create_vector_extension; create_vector_extension(); init_db()"
docker exec dms-ollama-dev ollama pull mistral
```

Then: `http://localhost:8000/upload`

### Local
```powershell
cd D:\Satish_Personal\Projects\DMS
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
docker-compose -f docker/docker-compose.dev.yml up -d
python -m uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

---

## 📍 URLs

| Page | URL |
|------|-----|
| Upload Invoices | http://localhost:8000/upload |
| Search Invoices | http://localhost:8000/search |
| API Docs | http://localhost:8000/docs |
| ReDoc | http://localhost:8000/redoc |

---

## 🛑 Stop Services

```powershell
docker-compose -f docker/docker-compose.dev.yml down
```

---

## 📋 Project Files

```
📦 DMS
├── 📝 app.py                      (Main app)
├── 📄 requirements.txt            (Dependencies)
├── 🔧 .env.dev                    (Config)
│
├── 📂 backend/                    (API)
│   ├── main.py                   (Endpoints)
│   └── schemas.py                (Models)
│
├── 📂 core/                       (Logic)
│   ├── document_processor.py      (OCR)
│   └── rag_pipeline.py            (RAG)
│
├── 📂 config/                     (Setup)
│   ├── settings.py
│   ├── database.py
│   └── init.sql
│
├── 📂 frontend/                   (UI)
│   ├── templates/                (HTML)
│   └── static/                   (CSS/JS)
│
├── 🐳 docker/                     (Docker)
│
└── 📚 Docs                        (Guides)
```

---

## 📡 API Endpoints

```bash
# Health
GET /api/health

# Upload invoice
POST /api/invoices/upload

# Get invoices
GET /api/invoices

# Search
POST /api/invoices/search
{
  "query": "Acme Corp",
  "top_k": 5,
  "threshold": 0.5
}

# Ask question
POST /api/invoices/ask
{
  "query": "What is total?"
}
```

---

## 🔍 Search Examples

### Semantic Search
- `"invoices from Acme Corporation"`
- `"high value invoices over $10000"`
- `"January 2024 invoices"`
- `"vendor contact information"`

### Questions
- `"What is the total amount of all invoices?"`
- `"Which vendor has the highest invoice?"`
- `"Show invoices from last month"`

---

## 🐛 Debug Commands

```powershell
# Check services
docker ps

# View logs
docker logs dms-app-dev

# Connect to DB
docker exec -it dms-postgres-dev psql -U dms_user -d dms_dev

# Check Ollama
docker exec dms-ollama-dev ollama list
```

---

## 🚨 Common Issues

| Problem | Solution |
|---------|----------|
| Port 8000 in use | `netstat -ano \| findstr :8000` then `taskkill /PID <PID> /F` |
| DB won't connect | `docker restart dms-postgres-dev` |
| No model | `docker exec dms-ollama-dev ollama pull mistral` |
| Venv issues | Delete `venv` folder and recreate |

---

## 📚 Documentation

- **Full README**: `README.md`
- **API Docs**: `API_DOCUMENTATION.md`
- **Dev Guide**: `DEVELOPMENT_GUIDE.md`
- **Setup**: `SETUP_WINDOWS.md`
- **Project Summary**: `PROJECT_SUMMARY.md`

---

## 🔑 Key Technologies

- **Backend**: FastAPI
- **LLM**: Ollama + Mistral
- **RAG**: LangChain
- **OCR**: Tesseract
- **DB**: PostgreSQL + pgvector
- **Frontend**: HTML/CSS/JavaScript
- **Deployment**: Docker

---

## ⚡ Quick Tips

1. **Reload code automatically**: App has `--reload` enabled
2. **Check API**: Visit http://localhost:8000/docs
3. **Test upload**: Use "Upload" tab
4. **Search invoices**: Use "Search" tab with natural language
5. **Ask questions**: Use "Ask Question" tab

---

## 📊 System Requirements

- Python 3.11+
- Docker & Docker Compose
- 4GB RAM minimum
- 10GB disk space

---

## 🔄 Update Dependencies

```powershell
pip install -r requirements.txt --upgrade
pip freeze > requirements.txt
```

---

**Ready to start? Go to http://localhost:8000/upload 🚀**

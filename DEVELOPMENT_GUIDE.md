# Development Guidelines - Invoice DMS

## Code Organization

### Backend Structure (`backend/`)
- **main.py**: FastAPI app with all endpoints
- **schemas.py**: Pydantic models for validation
- Add new routes in main.py or create modules with routers

### Core Logic (`core/`)
- **document_processor.py**: OCR and invoice parsing
- **rag_pipeline.py**: LangChain RAG and embeddings

### Configuration (`config/`)
- **settings.py**: Application settings (Dev/Prod aware)
- **database.py**: SQLAlchemy ORM models
- **init.sql**: Database schema

### Frontend (`frontend/`)
- **templates/**: HTML pages
- **static/**: CSS and JavaScript

## Development Workflow

### 1. Adding a New API Endpoint

```python
# In backend/main.py

@app.post("/api/new-feature")
async def new_feature(
    input_data: YourSchema,
    db: Session = Depends(get_db)
):
    """Your endpoint description"""
    try:
        # Implementation
        return {"result": "success"}
    except Exception as e:
        logger.error(f"Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
```

### 2. Adding a Database Model

```python
# In config/database.py

class NewModel(Base):
    __tablename__ = "new_table"
    
    id = Column(Integer, primary_key=True)
    name = Column(String(255), index=True)
    # Add indexes for frequently queried columns

# Run: python -c "from config.database import init_db; init_db()"
```

### 3. Adding Frontend Functionality

```javascript
// In frontend/static/new-page.js

async function newFunction() {
    try {
        const response = await fetch('/api/new-endpoint', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        });
        
        if (!response.ok) throw new Error('Failed');
        return await response.json();
    } catch (error) {
        showStatus(`Error: ${error.message}`, 'error');
    }
}
```

### 4. Adding Environment Variables

```python
# In config/settings.py

class Settings(BaseSettings):
    NEW_SETTING: str = "default_value"
    
# Access in code:
from config.settings import get_settings
settings = get_settings()
print(settings.NEW_SETTING)
```

## Testing

### Manual API Testing

```bash
# Using curl
curl -X POST http://localhost:8000/api/invoices/search \
  -H "Content-Type: application/json" \
  -d '{"query": "test"}'

# Using Python
python -c "
import requests
response = requests.get('http://localhost:8000/api/health')
print(response.json())
"
```

### Database Testing

```bash
# Connect to PostgreSQL
docker exec -it dms-postgres-dev psql -U dms_user -d dms_dev

# SQL queries
SELECT * FROM invoices;
SELECT COUNT(*) FROM invoices;
```

## Debugging

### Enable Debug Mode

```python
# In app or individual functions
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Check Logs

```bash
# Application logs
tail -f logs/*.log

# Docker logs
docker logs dms-app-dev
docker logs dms-postgres-dev
docker logs dms-ollama-dev
```

### Database Inspection

```python
from config.database import SessionLocal
db = SessionLocal()
invoices = db.query(Invoice).all()
print(invoices)
```

## Performance Tips

1. **Use Database Indexes**: Add indexes to frequently filtered columns
2. **Batch Operations**: Process multiple invoices together
3. **Vector Indexing**: IVFFlat for fast similarity search
4. **Connection Pooling**: SQLAlchemy manages automatically
5. **Caching**: Consider implementing Redis for frequently accessed data

## Security Best Practices

1. **Never commit .env files**
2. **Use environment variables for secrets**
3. **Validate all inputs** (Pydantic does this)
4. **Use parameterized queries** (SQLAlchemy ORM prevents SQL injection)
5. **HTTPS in production** (set up reverse proxy/load balancer)

## Common Tasks

### Reset Database

```bash
# Remove volume
docker-compose -f docker/docker-compose.dev.yml down -v

# Restart
docker-compose -f docker/docker-compose.dev.yml up -d

# Reinitialize
docker exec dms-app-dev python -c "from config.database import init_db; init_db()"
```

### Update Dependencies

```bash
# Add new package
pip install new-package
pip freeze > requirements.txt

# Or edit requirements.txt and reinstall
pip install -r requirements.txt
```

### Deploy Changes

```bash
# Rebuild Docker image
docker-compose -f docker/docker-compose.dev.yml build --no-cache

# Restart services
docker-compose -f docker/docker-compose.dev.yml up -d
```

## Code Style

- **Python**: Follow PEP 8
- **Functions**: Add docstrings
- **Logging**: Use logger, not print()
- **Error Handling**: Always use try/except with logging
- **Database**: Use ORM, avoid raw SQL

## Documentation

- Update README.md for major changes
- Add docstrings to functions
- Document complex logic with comments
- Keep API_DOCUMENTATION.md current

## Git Workflow

```bash
# Create feature branch
git checkout -b feature/new-feature

# Make changes and commit
git add .
git commit -m "Add new feature"

# Push and create PR
git push origin feature/new-feature
```

## Useful Commands

```bash
# Run linter (if installed)
flake8 .

# Format code
black .

# Type checking
mypy .

# Run tests
pytest

# View API docs
# Open browser to: http://localhost:8000/docs

# Monitor Docker
docker stats
```

## Troubleshooting Development Issues

### Import Errors
```bash
# Ensure virtual environment is activated
source venv/bin/activate  # Linux/macOS
.\venv\Scripts\Activate.ps1  # Windows
```

### Database Connection Error
```bash
# Check PostgreSQL is running
docker ps | grep postgres

# Check logs
docker logs dms-postgres-dev
```

### Changes Not Reflecting
```bash
# Restart application (with --reload it should auto-restart)
# Or manually:
# 1. Stop app (Ctrl+C)
# 2. Run again: python -m uvicorn app:app --reload
```

## Next Steps

1. Add user authentication
2. Implement caching (Redis)
3. Add API rate limiting
4. Enhance OCR accuracy with preprocessing
5. Add batch processing for large uploads
6. Implement webhooks for notifications
7. Add multi-language support

---

**Happy Coding! 🚀**

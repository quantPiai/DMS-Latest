"""
Main application file with frontend routes
"""

from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path
import os

# Import backend app
from backend.main import app as backend_app

# Create combined app
app = FastAPI(title="Invoice DMS")

# Include backend routes
app.include_router(backend_app.router, prefix="")

# Mount static files
static_dir = Path(__file__).parent / "frontend" / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=static_dir), name="static")


# Frontend routes
@app.get("/", response_class=HTMLResponse)
async def root():
    """Redirect to upload page"""
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <meta http-equiv="refresh" content="0; url=/upload" />
    </head>
    <body>
        <p>Redirecting to <a href="/upload">Upload Page</a>...</p>
    </body>
    </html>
    """


@app.get("/upload", response_class=HTMLResponse)
async def upload_page():
    """Serve upload page"""
    template_path = Path(__file__).parent / "frontend" / "templates" / "upload.html"
    if template_path.exists():
        return FileResponse(template_path)
    return HTMLResponse("<h1>Upload Page Not Found</h1>")


@app.get("/search", response_class=HTMLResponse)
async def search_page():
    """Serve search page"""
    template_path = Path(__file__).parent / "frontend" / "templates" / "search.html"
    if template_path.exists():
        return FileResponse(template_path)
    return HTMLResponse("<h1>Search Page Not Found</h1>")


if __name__ == "__main__":
    import uvicorn
    from config.settings import get_settings
    
    settings = get_settings()
    
    uvicorn.run(
        app,
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=settings.API_RELOAD
    )

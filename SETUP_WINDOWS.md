# Invoice DMS - Quick Start Scripts

## Windows PowerShell Scripts

### 1. Development Setup Script

Save as `setup_dev.ps1`:

```powershell
# Development Setup for Invoice DMS

Write-Host "================================" -ForegroundColor Cyan
Write-Host "Invoice DMS - Development Setup" -ForegroundColor Cyan
Write-Host "================================" -ForegroundColor Cyan

# Navigate to project
$projectPath = "D:\Satish_Personal\Projects\DMS"
cd $projectPath
Write-Host "Working directory: $(Get-Location)" -ForegroundColor Green

# Create virtual environment if not exists
if (-not (Test-Path "venv")) {
    Write-Host "`nCreating Python virtual environment..." -ForegroundColor Yellow
    python -m venv venv
}

# Activate virtual environment
Write-Host "Activating virtual environment..." -ForegroundColor Yellow
.\venv\Scripts\Activate.ps1

# Install dependencies
Write-Host "`nInstalling Python dependencies..." -ForegroundColor Yellow
pip install -r requirements.txt

# Copy environment file
Write-Host "`nSetting up environment..." -ForegroundColor Yellow
if (-not (Test-Path ".env")) {
    Copy-Item .env.dev -Destination .env
    Write-Host ".env file created from .env.dev" -ForegroundColor Green
}

# Create required directories
Write-Host "`nCreating directories..." -ForegroundColor Yellow
New-Item -ItemType Directory -Path "uploads" -Force | Out-Null
New-Item -ItemType Directory -Path "logs" -Force | Out-Null

# Start Docker services
Write-Host "`nStarting Docker services..." -ForegroundColor Yellow
docker-compose -f docker/docker-compose.dev.yml up -d

# Wait for services
Write-Host "`nWaiting for services to be ready (15 seconds)..." -ForegroundColor Yellow
Start-Sleep -Seconds 15

# Check service health
Write-Host "`nChecking PostgreSQL health..." -ForegroundColor Yellow
docker ps --filter "name=dms-postgres-dev" --format "table {{.Names}}\t{{.Status}}"

# Initialize database
Write-Host "`nInitializing database..." -ForegroundColor Yellow
python -c "from config.database import init_db, create_vector_extension; create_vector_extension(); init_db()"

# Pull Mistral model
Write-Host "`nPulling Mistral model (this may take a few minutes)..." -ForegroundColor Yellow
docker exec dms-ollama-dev ollama pull mistral

Write-Host "`n================================" -ForegroundColor Green
Write-Host "Setup Complete!" -ForegroundColor Green
Write-Host "================================" -ForegroundColor Green
Write-Host "`nTo start the application, run:" -ForegroundColor Cyan
Write-Host "python -m uvicorn app:app --reload --host 0.0.0.0 --port 8000" -ForegroundColor Green
Write-Host "`nApplication URLs:" -ForegroundColor Cyan
Write-Host "- Upload: http://localhost:8000/upload" -ForegroundColor Green
Write-Host "- Search: http://localhost:8000/search" -ForegroundColor Green
Write-Host "- API Docs: http://localhost:8000/docs" -ForegroundColor Green
Write-Host "- ReDoc: http://localhost:8000/redoc" -ForegroundColor Green
```

### 2. Production Deployment Script

Save as `deploy_prod.ps1`:

```powershell
# Production Deployment for Invoice DMS

Write-Host "===================================" -ForegroundColor Cyan
Write-Host "Invoice DMS - Production Deployment" -ForegroundColor Cyan
Write-Host "===================================" -ForegroundColor Cyan

$projectPath = "D:\Satish_Personal\Projects\DMS"
cd $projectPath

# Check if .env.prod exists
if (-not (Test-Path ".env.prod")) {
    Write-Host "ERROR: .env.prod file not found!" -ForegroundColor Red
    exit 1
}

# Load environment variables
Write-Host "`nLoading production environment..." -ForegroundColor Yellow
$envContent = Get-Content .env.prod
foreach ($line in $envContent) {
    if ($line -and -not $line.StartsWith("#")) {
        $parts = $line -split "=", 2
        if ($parts.Count -eq 2) {
            [Environment]::SetEnvironmentVariable($parts[0].Trim(), $parts[1].Trim())
        }
    }
}

# Build and deploy
Write-Host "`nBuilding Docker images..." -ForegroundColor Yellow
docker-compose -f docker/docker-compose.prod.yml build

Write-Host "`nStarting production services..." -ForegroundColor Yellow
docker-compose -f docker/docker-compose.prod.yml up -d

Write-Host "`nWaiting for services..." -ForegroundColor Yellow
Start-Sleep -Seconds 20

# Initialize database
Write-Host "`nInitializing production database..." -ForegroundColor Yellow
docker exec dms-app-prod python -c "from config.database import init_db, create_vector_extension; create_vector_extension(); init_db()"

# Check service status
Write-Host "`nService Status:" -ForegroundColor Yellow
docker-compose -f docker/docker-compose.prod.yml ps

Write-Host "`n===================================" -ForegroundColor Green
Write-Host "Production Deployment Complete!" -ForegroundColor Green
Write-Host "===================================" -ForegroundColor Green
Write-Host "`nApplication is running at: http://localhost:8000" -ForegroundColor Green
```

### 3. Cleanup Script

Save as `cleanup.ps1`:

```powershell
# Cleanup Script for Invoice DMS

Write-Host "Cleaning up Invoice DMS..." -ForegroundColor Yellow

# Stop and remove containers
docker-compose -f docker/docker-compose.dev.yml down -v 2>$null
docker-compose -f docker/docker-compose.prod.yml down -v 2>$null

# Remove virtual environment
Remove-Item -Path "venv" -Recurse -Force -ErrorAction SilentlyContinue

Write-Host "Cleanup complete!" -ForegroundColor Green
```

## Usage

Run the setup script:

```powershell
.\setup_dev.ps1
```

Then start the application:

```powershell
.\venv\Scripts\Activate.ps1
python -m uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

## Manual Commands

If you prefer manual setup:

```powershell
# 1. Activate virtual environment
.\venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start Docker services
docker-compose -f docker/docker-compose.dev.yml up -d

# 4. Initialize database
python -c "from config.database import init_db, create_vector_extension; create_vector_extension(); init_db()"

# 5. Pull Mistral model
docker exec dms-ollama-dev ollama pull mistral

# 6. Run application
python -m uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

## Verify Installation

Test the API:

```powershell
# In another PowerShell window:
Invoke-WebRequest -Uri "http://localhost:8000/api/health"
```

Should return:
```json
{
  "status": "healthy",
  "app": "Invoice DMS",
  "version": "1.0.0",
  "environment": "development"
}
```

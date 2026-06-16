#!/bin/bash
# Development Setup Script for Invoice DMS (Linux/macOS)

set -e

echo "================================"
echo "Invoice DMS - Development Setup"
echo "================================"

PROJECT_PATH="$(pwd)"
echo "Working directory: $PROJECT_PATH"

# Check Python version
echo ""
echo "Checking Python version..."
python3 --version

# Create virtual environment
if [ ! -d "venv" ]; then
    echo "Creating Python virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo ""
echo "Installing Python dependencies..."
pip install -r requirements.txt

# Setup environment
echo ""
echo "Setting up environment..."
if [ ! -f ".env" ]; then
    cp .env.dev .env
    echo ".env file created from .env.dev"
fi

# Create required directories
echo "Creating directories..."
mkdir -p uploads logs

# Check Docker
if ! command -v docker &> /dev/null; then
    echo ""
    echo "ERROR: Docker is not installed"
    exit 1
fi

# Start Docker services
echo ""
echo "Starting Docker services..."
docker-compose -f docker/docker-compose.dev.yml up -d

# Wait for services
echo ""
echo "Waiting for services to be ready (15 seconds)..."
sleep 15

# Check service health
echo ""
echo "Checking PostgreSQL health..."
docker ps --filter "name=dms-postgres-dev" --format "table {{.Names}}\t{{.Status}}"

# Initialize database
echo ""
echo "Initializing database..."
python -c "from config.database import init_db, create_vector_extension; create_vector_extension(); init_db()"

# Pull Mistral model
echo ""
echo "Pulling Mistral model (this may take a few minutes)..."
docker exec dms-ollama-dev ollama pull mistral

echo ""
echo "================================"
echo "Setup Complete!"
echo "================================"
echo ""
echo "To start the application, run:"
echo "python -m uvicorn app:app --reload --host 0.0.0.0 --port 8000"
echo ""
echo "Application URLs:"
echo "- Upload: http://localhost:8000/upload"
echo "- Search: http://localhost:8000/search"
echo "- API Docs: http://localhost:8000/docs"
echo "- ReDoc: http://localhost:8000/redoc"

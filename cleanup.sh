#!/bin/bash
# Cleanup Script for Invoice DMS (Linux/macOS)

echo "Cleaning up Invoice DMS..."

# Stop and remove containers
docker-compose -f docker/docker-compose.dev.yml down -v 2>/dev/null || true
docker-compose -f docker/docker-compose.prod.yml down -v 2>/dev/null || true

# Remove virtual environment
rm -rf venv

# Clear cache
find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
find . -type f -name "*.pyc" -delete 2>/dev/null || true

echo "Cleanup complete!"

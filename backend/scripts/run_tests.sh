#!/bin/bash
# Script to run tests

set -e

echo "=== Running Tests ==="

# Set test database URL
export DATABASE_URL="postgresql+asyncpg://chatbot:chatbot@postgres:5432/chatbot_test"

# Create test database if it doesn't exist
echo "Creating test database..."
PGPASSWORD=chatbot psql -h postgres -U chatbot -d postgres -c "DROP DATABASE IF EXISTS chatbot_test;" 2>/dev/null || true
PGPASSWORD=chatbot psql -h postgres -U chatbot -d postgres -c "CREATE DATABASE chatbot_test;" 2>/dev/null || true

echo ""
echo "Running pytest..."
pytest tests/ -v --tb=short

echo ""
echo "=== Tests Complete ==="

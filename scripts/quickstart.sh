#!/usr/bin/env bash
set -e
echo "→ Starting platform with Docker..."
cp .env.example .env 2>/dev/null || true
docker-compose up --build -d
echo ""
echo "Waiting for services to be ready (30s)..."
sleep 30

echo "→ Seeding database..."
curl -s -X POST "http://localhost:8001/api/seed?n_customers=1000&n_transactions=10000" | python3 -m json.tool

echo "→ Running ML pipeline..."
curl -s -X POST "http://localhost:8001/api/pipeline/run" | python3 -m json.tool

echo ""
echo "========================================="
echo "Platform is LIVE!"
echo "  Dashboard: http://localhost:8502"
echo "  API Docs:  http://localhost:8001/docs"
echo "  API Base:  http://localhost:8001"
echo "========================================="

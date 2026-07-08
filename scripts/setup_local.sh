#!/usr/bin/env bash
set -e
echo "========================================="
echo "  Customer Intelligence Platform Setup"
echo "========================================="

# Check dependencies
command -v python3 &>/dev/null || { echo "Python3 required"; exit 1; }
command -v pip &>/dev/null || { echo "pip required"; exit 1; }

# Copy env
if [ ! -f .env ]; then
  cp .env.example .env
  echo "✓ Created .env from .env.example"
fi

# Backend setup
echo ""
echo "→ Setting up backend..."
cd backend
python3 -m venv venv 2>/dev/null || true
source venv/bin/activate
pip install -r requirements.txt -q
mkdir -p ml_models
echo "✓ Backend dependencies installed"

# Frontend setup
echo ""
echo "→ Setting up frontend..."
cd ../frontend
pip install -r requirements.txt -q
echo "✓ Frontend dependencies installed"

cd ..
echo ""
echo "========================================="
echo "Setup complete!"
echo ""
echo "To start (requires PostgreSQL running):"
echo "  Backend:  cd backend && uvicorn main:app --reload"
echo "  Frontend: cd frontend && streamlit run app.py"
echo ""
echo "Or with Docker:"
echo "  docker-compose up --build"
echo "========================================="

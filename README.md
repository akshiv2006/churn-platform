# Customer Intelligence & Churn Analytics Platform

A production-ready platform for customer segmentation, churn prediction, and lifetime value analysis.

---

## Architecture

```
churn-platform/
├── backend/                  # FastAPI + ML
│   ├── main.py               # API entrypoint (all endpoints)
│   ├── config.py             # Pydantic settings
│   ├── database.py           # SQLAlchemy engine & session
│   ├── models/models.py      # ORM models
│   ├── schemas/schemas.py    # Pydantic response schemas
│   ├── services/
│   │   └── data_pipeline.py  # Data generation, cleaning, RFM
│   ├── ml/
│   │   └── ml_pipeline.py    # Segmentation, churn models, SHAP
│   ├── ml_models/            # Saved model artifacts (auto-created)
│   └── requirements.txt
├── frontend/                 # Streamlit dashboard
│   ├── app.py                # 6-page dashboard
│   ├── api_client.py         # API wrapper
│   └── requirements.txt
├── docker/
│   └── init.sql              # PostgreSQL schema
├── scripts/
│   ├── setup_local.sh        # Local dev setup
│   └── quickstart.sh         # Docker quickstart
├── docker-compose.yml
└── .env.example
```

---

## Step-by-Step Setup Guide

### Option A — Docker (Recommended)

**Step 1: Prerequisites**
```bash
# Install Docker Desktop (https://www.docker.com/products/docker-desktop/)
docker --version   # should be 20+
docker-compose --version
```

**Step 2: Clone and configure**
```bash
cd churn-platform
cp .env.example .env
# Edit .env if you want custom passwords
```

**Step 3: Build and start all services**
```bash
docker-compose up --build
# First run takes ~3-5 minutes to install Python packages
# You'll see logs from postgres, backend, and frontend
```

**Step 4: Seed the database**
```bash
# In a new terminal:
curl -X POST "http://localhost:8000/api/seed?n_customers=1000&n_transactions=10000"
# Response: {"status":"success","message":"Database seeded","details":{"customers":1000,"transactions":10000}}
```

**Step 5: Run the ML pipeline**
```bash
curl -X POST "http://localhost:8000/api/pipeline/run"
# This runs in the background — takes 60-120 seconds
# Check status:
curl "http://localhost:8000/api/pipeline/status"
```

**Step 6: Open the dashboard**
```
Dashboard:  http://localhost:8501
API Docs:   http://localhost:8000/docs
```

---

### Option B — Local Development

**Step 1: Prerequisites**
```bash
python --version   # 3.10+
pip --version
# Install PostgreSQL 14+ and create a database
psql -U postgres -c "CREATE DATABASE churndb;"
psql -U postgres -c "CREATE USER churnuser WITH PASSWORD 'churnpass';"
psql -U postgres -c "GRANT ALL PRIVILEGES ON DATABASE churndb TO churnuser;"
psql -U churnuser -d churndb -f docker/init.sql
```

**Step 2: Configure environment**
```bash
cp .env.example .env
# Update DATABASE_URL in .env to match your local PostgreSQL
```

**Step 3: Install backend dependencies**
```bash
cd backend
python -m venv venv
source venv/bin/activate         # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

**Step 4: Start the backend API**
```bash
# From backend/ folder with venv activated:
uvicorn main:app --reload --port 8000
# Visit http://localhost:8000/docs for Swagger UI
```

**Step 5: Install and start frontend**
```bash
# New terminal
cd frontend
pip install -r requirements.txt
streamlit run app.py
# Visit http://localhost:8501
```

**Step 6: Seed and run pipeline**
```bash
# Via API (while backend is running):
curl -X POST "http://localhost:8000/api/seed"
curl -X POST "http://localhost:8000/api/pipeline/run"

# Or via Streamlit sidebar buttons: "🌱 Seed Data" then "🚀 Run ML"
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/seed` | Seed database with synthetic data |
| POST | `/api/pipeline/run` | Run full ML pipeline (async) |
| GET | `/api/pipeline/status` | Check pipeline status |
| GET | `/api/dashboard/kpi` | Executive KPI summary |
| GET | `/api/analytics/revenue` | Monthly revenue trends |
| GET | `/api/analytics/revenue/by-category` | Revenue by product category |
| GET | `/api/analytics/churn/trends` | Churn over time |
| GET | `/api/analytics/churn/distribution` | Churn probability buckets |
| GET | `/api/analytics/segments` | Segment distribution + CLV |
| GET | `/api/analytics/segments/rfm` | RFM averages per segment |
| GET | `/api/analytics/clv/distribution` | CLV buckets |
| GET | `/api/analytics/clv/top` | Top N customers by CLV |
| GET | `/api/analytics/feature-importance` | SHAP feature importance |
| GET | `/api/customers` | List customers (paginated, filterable) |
| GET | `/api/customers/{id}` | Customer profile |
| GET | `/api/customers/{id}/churn` | Churn prediction + SHAP |
| GET | `/api/customers/{id}/segment` | Segment + CLV info |
| GET | `/api/customers/{id}/transactions` | Transaction history |

---

## ML Pipeline Details

### 1. Data Generation & Cleaning
- 1000 synthetic customers + 10,000 transactions (Faker)
- Missing value imputation (median fill)
- Outlier clipping
- Duplicate removal

### 2. Feature Engineering
| Feature | Description |
|---------|-------------|
| `recency_days` | Days since last transaction |
| `frequency` | Total transaction count |
| `monetary_value` | Total spend |
| `avg_order_value` | Average transaction size |
| `tenure_months` | Months since signup |
| `spend_per_month` | Monthly average spend |
| `complaint_rate` | Complaints per month |
| `subscription_encoded` | Label-encoded subscription tier |

### 3. Segmentation
- **RFM Scoring**: 1–5 quantile bins for R, F, M
- **K-Means Clustering**: 4 clusters, standardized features
- **Segment Assignment**: Based on monetary value ranking
  - Premium Customers (highest spend)
  - Frequent Buyers
  - New Customers
  - At-Risk Customers (lowest engagement)

### 4. Churn Models
| Model | Notes |
|-------|-------|
| Logistic Regression | Baseline, standardized features |
| Random Forest | 100 trees, no scaling needed |
| XGBoost | Gradient boosted, best for imbalanced |

Best model selected by ROC AUC. Saved to `backend/ml_models/`.

### 5. Explainability
- SHAP TreeExplainer / KernelExplainer
- Per-customer top risk factors stored in DB
- Global feature importance from mean |SHAP|

### 6. Customer Lifetime Value
```
CLV = spend_per_month × frequency × 0.2 + monetary_value × 0.15
```

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql://churnuser:churnpass@localhost:5432/churndb` | PostgreSQL connection |
| `SECRET_KEY` | `dev-secret-key` | API secret (change in prod) |
| `ENV` | `development` | Environment name |
| `ML_MODELS_DIR` | `./ml_models` | Where to save trained models |
| `API_BASE_URL` | `http://localhost:8000` | Frontend → API URL |

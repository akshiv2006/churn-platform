from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import func, text
from typing import List, Optional
import logging
import os

from database import engine, get_db, Base
from models.models import Customer, Transaction, ChurnPrediction, CustomerSegment
from schemas.schemas import (
    CustomerOut, TransactionOut, ChurnPredictionOut, CustomerSegmentOut,
    DashboardKPI, RevenueData, ChurnTrend, SegmentDistribution,
    FeatureImportance, ModelMetrics, PipelineStatus
)
from services.data_pipeline import seed_database
from ml.ml_pipeline import run_full_pipeline

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Customer Intelligence & Churn Analytics API",
    version="1.0.0",
    description="Production-ready churn analytics platform"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

pipeline_status = {"running": False, "last_run": None, "result": None}


# ── Health ─────────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok", "version": "1.0.0"}


# ── Data Seeding ───────────────────────────────────────────────────────────────

@app.post("/api/seed", response_model=PipelineStatus)
def seed_data(n_customers: int = 1000, n_transactions: int = 10000, db: Session = Depends(get_db)):
    try:
        result = seed_database(db, n_customers, n_transactions)
        return PipelineStatus(status="success", message="Database seeded", details=result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── ML Pipeline ────────────────────────────────────────────────────────────────

@app.post("/api/pipeline/run", response_model=PipelineStatus)
def trigger_pipeline(background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    if pipeline_status["running"]:
        return PipelineStatus(status="running", message="Pipeline already running")

    def run():
        pipeline_status["running"] = True
        try:
            result = run_full_pipeline(db)
            pipeline_status["result"] = result
            pipeline_status["last_run"] = "success"
        except Exception as e:
            logger.error(f"Pipeline error: {e}")
            pipeline_status["last_run"] = f"error: {e}"
        finally:
            pipeline_status["running"] = False

    background_tasks.add_task(run)
    return PipelineStatus(status="started", message="ML pipeline started in background")


@app.get("/api/pipeline/status", response_model=PipelineStatus)
def get_pipeline_status():
    return PipelineStatus(
        status="running" if pipeline_status["running"] else (pipeline_status["last_run"] or "idle"),
        message="Pipeline status",
        details=pipeline_status.get("result")
    )


# ── Dashboard KPIs ─────────────────────────────────────────────────────────────

@app.get("/api/dashboard/kpi", response_model=DashboardKPI)
def get_kpis(db: Session = Depends(get_db)):
    total = db.query(Customer).count()
    active = db.query(Customer).filter(Customer.is_active == True).count()

    churn_count = db.query(ChurnPrediction).filter(ChurnPrediction.churn_label == True).count()
    total_pred = db.query(ChurnPrediction).count()
    churn_rate = (churn_count / total_pred * 100) if total_pred > 0 else 0

    clv_result = db.query(func.avg(CustomerSegment.clv)).scalar()
    avg_clv = float(clv_result or 0)

    total_rev = db.query(func.sum(Customer.total_spend)).scalar() or 0
    monthly_rev = db.query(func.sum(Customer.monthly_spend)).scalar() or 0

    at_risk = db.query(CustomerSegment).filter(CustomerSegment.segment_name == "At-Risk Customers").count()
    premium = db.query(CustomerSegment).filter(CustomerSegment.segment_name == "Premium Customers").count()

    return DashboardKPI(
        total_customers=total,
        active_customers=active,
        churn_rate=round(churn_rate, 2),
        avg_clv=round(avg_clv, 2),
        total_revenue=round(float(total_rev), 2),
        monthly_revenue=round(float(monthly_rev), 2),
        at_risk_customers=at_risk,
        premium_customers=premium,
    )


# ── Revenue Analytics ──────────────────────────────────────────────────────────

@app.get("/api/analytics/revenue", response_model=List[RevenueData])
def get_revenue_trends(months: int = 12, db: Session = Depends(get_db)):
    query = text("""
        SELECT TO_CHAR(transaction_date, 'YYYY-MM') AS month,
               SUM(amount) AS revenue,
               COUNT(*) AS transactions
        FROM transactions
        WHERE is_refund = false
          AND transaction_date >= NOW() - INTERVAL ':months months'
        GROUP BY month ORDER BY month
    """)
    # Use raw query with proper parameterization
    result = db.execute(
        text("""
        SELECT TO_CHAR(transaction_date, 'YYYY-MM') AS month,
               ROUND(SUM(amount)::numeric, 2) AS revenue,
               COUNT(*) AS transactions
        FROM transactions
        WHERE is_refund = false
          AND transaction_date >= CURRENT_DATE - INTERVAL '12 months'
        GROUP BY month ORDER BY month
        """)
    ).fetchall()

    return [RevenueData(month=r[0], revenue=float(r[1]), transactions=int(r[2])) for r in result]


@app.get("/api/analytics/revenue/by-category")
def get_revenue_by_category(db: Session = Depends(get_db)):
    result = db.execute(text("""
        SELECT category,
               ROUND(SUM(amount)::numeric, 2) AS revenue,
               COUNT(*) AS transactions
        FROM transactions WHERE is_refund = false
        GROUP BY category ORDER BY revenue DESC
    """)).fetchall()
    return [{"category": r[0], "revenue": float(r[1]), "transactions": int(r[2])} for r in result]


# ── Churn Analytics ────────────────────────────────────────────────────────────

@app.get("/api/analytics/churn/trends", response_model=List[ChurnTrend])
def get_churn_trends(db: Session = Depends(get_db)):
    result = db.execute(text("""
        SELECT TO_CHAR(prediction_date, 'YYYY-MM') AS month,
               COUNT(*) FILTER (WHERE churn_label = true) AS churn_count,
               ROUND(100.0 * COUNT(*) FILTER (WHERE churn_label = true) / NULLIF(COUNT(*),0), 2) AS churn_rate
        FROM churn_predictions
        GROUP BY month ORDER BY month
    """)).fetchall()
    return [ChurnTrend(month=r[0], churn_count=int(r[1]), churn_rate=float(r[2])) for r in result]


@app.get("/api/analytics/churn/distribution")
def get_churn_prob_distribution(db: Session = Depends(get_db)):
    result = db.execute(text("""
        SELECT
            CASE
                WHEN churn_probability < 0.2 THEN '0-20%'
                WHEN churn_probability < 0.4 THEN '20-40%'
                WHEN churn_probability < 0.6 THEN '40-60%'
                WHEN churn_probability < 0.8 THEN '60-80%'
                ELSE '80-100%'
            END AS bucket,
            COUNT(*) AS count
        FROM churn_predictions
        GROUP BY bucket ORDER BY bucket
    """)).fetchall()
    return [{"bucket": r[0], "count": int(r[1])} for r in result]


@app.get("/api/customers/{customer_id}/churn", response_model=ChurnPredictionOut)
def get_customer_churn(customer_id: str, db: Session = Depends(get_db)):
    pred = db.query(ChurnPrediction).filter(
        ChurnPrediction.customer_id == customer_id
    ).order_by(ChurnPrediction.prediction_date.desc()).first()
    if not pred:
        raise HTTPException(status_code=404, detail="No prediction found")
    return pred


# ── Segmentation ───────────────────────────────────────────────────────────────

@app.get("/api/analytics/segments", response_model=List[SegmentDistribution])
def get_segment_distribution(db: Session = Depends(get_db)):
    total = db.query(CustomerSegment).count()
    result = db.execute(text("""
        SELECT segment_name, COUNT(*) AS cnt, AVG(clv) AS avg_clv
        FROM customer_segments
        GROUP BY segment_name ORDER BY cnt DESC
    """)).fetchall()
    return [
        SegmentDistribution(
            segment=r[0],
            count=int(r[1]),
            percentage=round(int(r[1]) / total * 100, 2) if total > 0 else 0,
            avg_clv=round(float(r[2] or 0), 2)
        )
        for r in result
    ]


@app.get("/api/analytics/segments/rfm")
def get_rfm_data(db: Session = Depends(get_db)):
    result = db.execute(text("""
        SELECT cs.segment_name,
               AVG(rf.recency_days) AS avg_recency,
               AVG(rf.frequency) AS avg_frequency,
               AVG(rf.monetary_value) AS avg_monetary
        FROM customer_segments cs
        JOIN rfm_features rf ON cs.customer_id = rf.customer_id
        GROUP BY cs.segment_name
    """)).fetchall()
    return [
        {"segment": r[0], "avg_recency": round(float(r[1] or 0), 1),
         "avg_frequency": round(float(r[2] or 0), 1), "avg_monetary": round(float(r[3] or 0), 2)}
        for r in result
    ]


# ── CLV ────────────────────────────────────────────────────────────────────────

@app.get("/api/analytics/clv/distribution")
def get_clv_distribution(db: Session = Depends(get_db)):
    result = db.execute(text("""
        SELECT
            CASE
                WHEN clv < 100 THEN '<$100'
                WHEN clv < 500 THEN '$100-500'
                WHEN clv < 1000 THEN '$500-1K'
                WHEN clv < 5000 THEN '$1K-5K'
                ELSE '>$5K'
            END AS bucket,
            COUNT(*) AS count
        FROM customer_segments
        GROUP BY bucket ORDER BY MIN(clv)
    """)).fetchall()
    return [{"bucket": r[0], "count": int(r[1])} for r in result]


@app.get("/api/analytics/clv/top")
def get_top_clv_customers(limit: int = 20, db: Session = Depends(get_db)):
    result = db.execute(text(f"""
        SELECT c.customer_id, c.name, c.email, cs.segment_name,
               cs.clv, cs.clv_rank, cp.churn_probability
        FROM customers c
        JOIN customer_segments cs ON c.customer_id = cs.customer_id
        LEFT JOIN churn_predictions cp ON c.customer_id = cp.customer_id
        ORDER BY cs.clv DESC LIMIT {limit}
    """)).fetchall()
    return [
        {"customer_id": r[0], "name": r[1], "email": r[2], "segment": r[3],
         "clv": round(float(r[4] or 0), 2), "rank": r[5],
         "churn_probability": round(float(r[6] or 0), 3) if r[6] else None}
        for r in result
    ]


# ── Feature Importance ─────────────────────────────────────────────────────────

@app.get("/api/analytics/feature-importance", response_model=List[FeatureImportance])
def get_feature_importance(db: Session = Depends(get_db)):
    # Pull SHAP from stored predictions
    pred = db.query(ChurnPrediction).filter(ChurnPrediction.top_risk_factors != None).first()
    if not pred or not pred.top_risk_factors:
        return []
    importance = pred.top_risk_factors
    total = sum(abs(v) for v in importance.values()) or 1
    return [
        FeatureImportance(
            feature=k.replace("_", " ").title(),
            importance=round(abs(v) / total * 100, 2),
            direction="increases" if v > 0 else "decreases"
        )
        for k, v in sorted(importance.items(), key=lambda x: abs(x[1]), reverse=True)
    ]


# ── Customers ──────────────────────────────────────────────────────────────────

@app.get("/api/customers", response_model=List[CustomerOut])
def list_customers(skip: int = 0, limit: int = 50, segment: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(Customer)
    if segment:
        cids = [s.customer_id for s in db.query(CustomerSegment).filter(CustomerSegment.segment_name == segment).all()]
        q = q.filter(Customer.customer_id.in_(cids))
    return q.offset(skip).limit(limit).all()


@app.get("/api/customers/{customer_id}", response_model=CustomerOut)
def get_customer(customer_id: str, db: Session = Depends(get_db)):
    c = db.query(Customer).filter(Customer.customer_id == customer_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Customer not found")
    return c


@app.get("/api/customers/{customer_id}/transactions", response_model=List[TransactionOut])
def get_customer_transactions(customer_id: str, db: Session = Depends(get_db)):
    return db.query(Transaction).filter(Transaction.customer_id == customer_id).order_by(Transaction.transaction_date.desc()).limit(50).all()


@app.get("/api/customers/{customer_id}/segment", response_model=CustomerSegmentOut)
def get_customer_segment(customer_id: str, db: Session = Depends(get_db)):
    seg = db.query(CustomerSegment).filter(CustomerSegment.customer_id == customer_id).first()
    if not seg:
        raise HTTPException(status_code=404, detail="Segment not found")
    return seg

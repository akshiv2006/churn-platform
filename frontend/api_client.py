import requests
import os
import streamlit as st

API_BASE = os.environ.get("API_BASE_URL", "http://localhost:8001")

def _get(endpoint, params=None):
    try:
        r = requests.get(f"{API_BASE}{endpoint}", params=params, timeout=15)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.error(f"API error [{endpoint}]: {e}")
        return None

def _post(endpoint, params=None):
    try:
        r = requests.post(f"{API_BASE}{endpoint}", params=params, timeout=120)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.error(f"API error [{endpoint}]: {e}")
        return None

def get_kpis(): return _get("/api/dashboard/kpi")
def get_revenue_trends(): return _get("/api/analytics/revenue")
def get_revenue_by_category(): return _get("/api/analytics/revenue/by-category")
def get_churn_trends(): return _get("/api/analytics/churn/trends")
def get_churn_distribution(): return _get("/api/analytics/churn/distribution")
def get_segments(): return _get("/api/analytics/segments")
def get_rfm_data(): return _get("/api/analytics/segments/rfm")
def get_clv_distribution(): return _get("/api/analytics/clv/distribution")
def get_top_clv_customers(limit=20): return _get("/api/analytics/clv/top", {"limit": limit})
def get_feature_importance(): return _get("/api/analytics/feature-importance")
def get_customers(skip=0, limit=50, segment=None):
    p = {"skip": skip, "limit": limit}
    if segment: p["segment"] = segment
    return _get("/api/customers", p)
def get_customer(cid): return _get(f"/api/customers/{cid}")
def get_customer_churn(cid): return _get(f"/api/customers/{cid}/churn")
def get_customer_segment(cid): return _get(f"/api/customers/{cid}/segment")
def get_customer_transactions(cid): return _get(f"/api/customers/{cid}/transactions")
def seed_data(n_customers=1000, n_transactions=10000):
    return _post("/api/seed", {"n_customers": n_customers, "n_transactions": n_transactions})
def run_pipeline(): return _post("/api/pipeline/run")
def get_pipeline_status(): return _get("/api/pipeline/status")
def health(): return _get("/health")

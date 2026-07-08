from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import date, datetime

class CustomerBase(BaseModel):
    customer_id: str
    name: Optional[str] = None
    email: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    location: Optional[str] = None
    signup_date: Optional[date] = None
    tenure_months: Optional[int] = None
    subscription_type: Optional[str] = None
    monthly_spend: Optional[float] = None
    total_spend: Optional[float] = None
    complaint_count: Optional[int] = 0
    last_activity_date: Optional[date] = None
    is_active: Optional[bool] = True

class CustomerOut(CustomerBase):
    id: int
    created_at: Optional[datetime] = None
    class Config:
        from_attributes = True

class TransactionOut(BaseModel):
    id: int
    transaction_id: str
    customer_id: str
    transaction_date: date
    amount: float
    category: Optional[str] = None
    product: Optional[str] = None
    quantity: Optional[int] = 1
    is_refund: Optional[bool] = False
    class Config:
        from_attributes = True

class ChurnPredictionOut(BaseModel):
    id: int
    customer_id: str
    prediction_date: Optional[datetime] = None
    churn_probability: float
    churn_label: bool
    model_name: Optional[str] = None
    top_risk_factors: Optional[Dict[str, Any]] = None
    class Config:
        from_attributes = True

class CustomerSegmentOut(BaseModel):
    id: int
    customer_id: str
    segment_name: str
    rfm_score: Optional[float] = None
    recency_score: Optional[int] = None
    frequency_score: Optional[int] = None
    monetary_score: Optional[int] = None
    clv: Optional[float] = None
    clv_rank: Optional[int] = None
    class Config:
        from_attributes = True

class DashboardKPI(BaseModel):
    total_customers: int
    active_customers: int
    churn_rate: float
    avg_clv: float
    total_revenue: float
    monthly_revenue: float
    at_risk_customers: int
    premium_customers: int

class RevenueData(BaseModel):
    month: str
    revenue: float
    transactions: int

class ChurnTrend(BaseModel):
    month: str
    churn_count: int
    churn_rate: float

class SegmentDistribution(BaseModel):
    segment: str
    count: int
    percentage: float
    avg_clv: float

class FeatureImportance(BaseModel):
    feature: str
    importance: float
    direction: str

class ModelMetrics(BaseModel):
    model_name: str
    accuracy: float
    precision: float
    recall: float
    f1_score: float
    roc_auc: float
    is_best: bool

class PipelineStatus(BaseModel):
    status: str
    message: str
    details: Optional[Dict[str, Any]] = None

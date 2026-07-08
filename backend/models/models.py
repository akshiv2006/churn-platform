from sqlalchemy import Column, Integer, String, Float, Boolean, Date, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base

class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(255))
    email = Column(String(255))
    age = Column(Integer)
    gender = Column(String(20))
    location = Column(String(255))
    signup_date = Column(Date)
    tenure_months = Column(Integer)
    subscription_type = Column(String(50))
    monthly_spend = Column(Float)
    total_spend = Column(Float)
    complaint_count = Column(Integer, default=0)
    last_activity_date = Column(Date)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    transactions = relationship("Transaction", back_populates="customer")
    churn_predictions = relationship("ChurnPrediction", back_populates="customer")
    segments = relationship("CustomerSegment", back_populates="customer")


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)
    transaction_id = Column(String(50), unique=True, nullable=False, index=True)
    customer_id = Column(String(50), ForeignKey("customers.customer_id"), nullable=False)
    transaction_date = Column(Date, nullable=False)
    amount = Column(Float, nullable=False)
    category = Column(String(100))
    product = Column(String(255))
    quantity = Column(Integer, default=1)
    is_refund = Column(Boolean, default=False)
    created_at = Column(DateTime, server_default=func.now())

    customer = relationship("Customer", back_populates="transactions")


class ChurnPrediction(Base):
    __tablename__ = "churn_predictions"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(String(50), ForeignKey("customers.customer_id"))
    prediction_date = Column(DateTime, server_default=func.now())
    churn_probability = Column(Float, nullable=False)
    churn_label = Column(Boolean, nullable=False)
    model_name = Column(String(100))
    model_version = Column(String(50))
    shap_values = Column(JSON)
    top_risk_factors = Column(JSON)
    created_at = Column(DateTime, server_default=func.now())

    customer = relationship("Customer", back_populates="churn_predictions")


class CustomerSegment(Base):
    __tablename__ = "customer_segments"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(String(50), ForeignKey("customers.customer_id"))
    segment_name = Column(String(100), nullable=False)
    rfm_score = Column(Float)
    recency_score = Column(Integer)
    frequency_score = Column(Integer)
    monetary_score = Column(Integer)
    cluster_id = Column(Integer)
    clv = Column(Float)
    clv_rank = Column(Integer)
    segmented_at = Column(DateTime, server_default=func.now())

    customer = relationship("Customer", back_populates="segments")


class RFMFeature(Base):
    __tablename__ = "rfm_features"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(String(50), ForeignKey("customers.customer_id"))
    recency_days = Column(Integer)
    frequency = Column(Integer)
    monetary_value = Column(Float)
    avg_order_value = Column(Float)
    calculated_at = Column(DateTime, server_default=func.now())

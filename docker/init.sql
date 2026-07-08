-- Customer Intelligence Platform Schema

CREATE TABLE IF NOT EXISTS customers (
    id SERIAL PRIMARY KEY,
    customer_id VARCHAR(50) UNIQUE NOT NULL,
    name VARCHAR(255),
    email VARCHAR(255),
    age INTEGER,
    gender VARCHAR(20),
    location VARCHAR(255),
    signup_date DATE,
    tenure_months INTEGER,
    subscription_type VARCHAR(50),
    monthly_spend FLOAT,
    total_spend FLOAT,
    complaint_count INTEGER DEFAULT 0,
    last_activity_date DATE,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS transactions (
    id SERIAL PRIMARY KEY,
    transaction_id VARCHAR(50) UNIQUE NOT NULL,
    customer_id VARCHAR(50) REFERENCES customers(customer_id),
    transaction_date DATE NOT NULL,
    amount FLOAT NOT NULL,
    category VARCHAR(100),
    product VARCHAR(255),
    quantity INTEGER DEFAULT 1,
    is_refund BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS churn_predictions (
    id SERIAL PRIMARY KEY,
    customer_id VARCHAR(50) REFERENCES customers(customer_id),
    prediction_date TIMESTAMP DEFAULT NOW(),
    churn_probability FLOAT NOT NULL,
    churn_label BOOLEAN NOT NULL,
    model_name VARCHAR(100),
    model_version VARCHAR(50),
    shap_values JSONB,
    top_risk_factors JSONB,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS customer_segments (
    id SERIAL PRIMARY KEY,
    customer_id VARCHAR(50) REFERENCES customers(customer_id),
    segment_name VARCHAR(100) NOT NULL,
    rfm_score FLOAT,
    recency_score INTEGER,
    frequency_score INTEGER,
    monetary_score INTEGER,
    cluster_id INTEGER,
    clv FLOAT,
    clv_rank INTEGER,
    segmented_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS rfm_features (
    id SERIAL PRIMARY KEY,
    customer_id VARCHAR(50) REFERENCES customers(customer_id),
    recency_days INTEGER,
    frequency INTEGER,
    monetary_value FLOAT,
    avg_order_value FLOAT,
    calculated_at TIMESTAMP DEFAULT NOW()
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_transactions_customer ON transactions(customer_id);
CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(transaction_date);
CREATE INDEX IF NOT EXISTS idx_churn_customer ON churn_predictions(customer_id);
CREATE INDEX IF NOT EXISTS idx_segments_customer ON customer_segments(customer_id);

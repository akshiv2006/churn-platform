import pandas as pd
import numpy as np
from faker import Faker
from datetime import date, timedelta
import random
import os
from sqlalchemy.orm import Session
from models.models import Customer, Transaction
import logging

logger = logging.getLogger(__name__)
fake = Faker()
Faker.seed(42)
random.seed(42)
np.random.seed(42)

SUBSCRIPTION_TYPES = ["Basic", "Standard", "Premium", "Enterprise"]
CATEGORIES = ["Electronics", "Clothing", "Food", "Software", "Services", "Home", "Sports"]
PRODUCTS = {
    "Electronics": ["Laptop", "Phone", "Tablet", "Headphones", "Camera"],
    "Clothing":    ["Shirt", "Pants", "Shoes", "Jacket", "Accessories"],
    "Food":        ["Groceries", "Meal Kit", "Beverages", "Snacks"],
    "Software":    ["Subscription", "License", "Plugin", "Course"],
    "Services":    ["Consulting", "Support", "Maintenance", "Training"],
    "Home":        ["Furniture", "Appliance", "Decor", "Tools"],
    "Sports":      ["Equipment", "Apparel", "Supplements", "Gear"],
}


def generate_synthetic_data(n_customers: int = 1000, n_transactions: int = 10000):
    customers, today = [], date.today()
    for i in range(n_customers):
        signup_date = today - timedelta(days=random.randint(30, 1825))
        tenure      = (today - signup_date).days // 30
        sub_type    = random.choices(SUBSCRIPTION_TYPES, weights=[0.4, 0.3, 0.2, 0.1])[0]
        monthly     = {"Basic": random.uniform(10, 30), "Standard": random.uniform(30, 80),
                       "Premium": random.uniform(80, 200), "Enterprise": random.uniform(200, 500)}[sub_type]
        is_active   = random.random() > 0.25
        last_act    = today - timedelta(days=random.randint(0 if is_active else 30,
                                                            10 if is_active else 365))
        customers.append({
            "customer_id":       f"CUST{i+1:05d}",
            "name":              fake.name(),
            "email":             fake.email(),
            "age":               random.randint(18, 75),
            "gender":            random.choice(["Male", "Female", "Other"]),
            "location":          fake.city(),
            "signup_date":       signup_date,
            "tenure_months":     tenure,
            "subscription_type": sub_type,
            "monthly_spend":     round(monthly, 2),
            "total_spend":       round(monthly * tenure * random.uniform(0.6, 1.4), 2),
            "complaint_count":   random.choices([0,1,2,3,4,5], weights=[0.5,0.25,0.12,0.07,0.04,0.02])[0],
            "last_activity_date": last_act,
            "is_active":         is_active,
        })

    customers_df = pd.DataFrame(customers)
    active_cids   = customers_df[customers_df["is_active"]]["customer_id"].tolist()
    inactive_cids = customers_df[~customers_df["is_active"]]["customer_id"].tolist()
    all_cids      = customers_df["customer_id"].tolist()

    transactions = []
    for i in range(n_transactions):
        if random.random() < 0.8 and active_cids:
            cid = random.choice(active_cids)
        elif inactive_cids:
            cid = random.choice(inactive_cids)
        else:
            cid = random.choice(all_cids)

        signup = customers_df.loc[customers_df["customer_id"] == cid, "signup_date"].values[0]
        if hasattr(signup, 'item'):
            signup = signup.item()
        if isinstance(signup, np.datetime64):
            import datetime
            signup = pd.Timestamp(signup).date()

        t_date   = fake.date_between(start_date=signup, end_date=today)
        category = random.choice(CATEGORIES)
        product  = random.choice(PRODUCTS[category])
        transactions.append({
            "transaction_id":   f"TXN{i+1:07d}",
            "customer_id":      cid,
            "transaction_date": t_date,
            "amount":           round(random.uniform(5, 500), 2),
            "category":         category,
            "product":          product,
            "quantity":         random.randint(1, 5),
            "is_refund":        random.random() < 0.05,
        })

    return customers_df, pd.DataFrame(transactions)


def clean_customers(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["age"]            = df["age"].fillna(df["age"].median())
    df["monthly_spend"]  = df["monthly_spend"].fillna(df["monthly_spend"].median())
    df["total_spend"]    = df["total_spend"].fillna(df["monthly_spend"] * df["tenure_months"])
    df["complaint_count"]= df["complaint_count"].fillna(0)
    df["tenure_months"]  = df["tenure_months"].clip(lower=0)
    df["monthly_spend"]  = df["monthly_spend"].clip(lower=0)
    df["total_spend"]    = df["total_spend"].clip(lower=0)
    df["complaint_count"]= df["complaint_count"].clip(lower=0)
    return df.drop_duplicates(subset=["customer_id"])


def clean_transactions(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df = df[df["amount"] > 0]
    df["amount"]   = df["amount"].fillna(df["amount"].median())
    df["quantity"] = df["quantity"].fillna(1)
    return df.drop_duplicates(subset=["transaction_id"])


def create_rfm_features(customers_df: pd.DataFrame, transactions_df: pd.DataFrame) -> pd.DataFrame:
    today = pd.Timestamp(date.today())

    last_tx = (transactions_df
               .groupby("customer_id")["transaction_date"]
               .max()
               .reset_index()
               .rename(columns={"transaction_date": "last_tx_date"}))
    last_tx["last_tx_date"] = pd.to_datetime(last_tx["last_tx_date"])
    last_tx["recency_days"] = (today - last_tx["last_tx_date"]).dt.days

    freq = (transactions_df[~transactions_df["is_refund"]]
            .groupby("customer_id")["transaction_id"]
            .count()
            .reset_index()
            .rename(columns={"transaction_id": "frequency"}))

    monetary = (transactions_df[~transactions_df["is_refund"]]
                .groupby("customer_id")["amount"]
                .sum()
                .reset_index()
                .rename(columns={"amount": "monetary_value"}))

    avg_order = (transactions_df[~transactions_df["is_refund"]]
                 .groupby("customer_id")["amount"]
                 .mean()
                 .reset_index()
                 .rename(columns={"amount": "avg_order_value"}))

    rfm = (customers_df[["customer_id"]]
           .merge(last_tx[["customer_id","recency_days"]], on="customer_id", how="left")
           .merge(freq,      on="customer_id", how="left")
           .merge(monetary,  on="customer_id", how="left")
           .merge(avg_order, on="customer_id", how="left"))

    rfm["recency_days"]   = rfm["recency_days"].fillna(365)
    rfm["frequency"]      = rfm["frequency"].fillna(0)
    rfm["monetary_value"] = rfm["monetary_value"].fillna(0)
    rfm["avg_order_value"]= rfm["avg_order_value"].fillna(0)
    return rfm


def seed_database(db: Session, n_customers: int = 1000, n_transactions: int = 10000):
    existing = db.query(Customer).count()
    if existing > 0:
        logger.info(f"DB already has {existing} customers. Skipping seed.")
        return {"customers": existing, "transactions": db.query(Transaction).count()}

    logger.info("Generating synthetic data...")
    customers_df, transactions_df = generate_synthetic_data(n_customers, n_transactions)
    customers_df    = clean_customers(customers_df)
    transactions_df = clean_transactions(transactions_df)

    logger.info("Inserting customers...")
    for start in range(0, len(customers_df), 100):
        db.bulk_insert_mappings(Customer, customers_df.iloc[start:start+100].to_dict("records"))
        db.commit()

    logger.info("Inserting transactions...")
    for start in range(0, len(transactions_df), 500):
        db.bulk_insert_mappings(Transaction, transactions_df.iloc[start:start+500].to_dict("records"))
        db.commit()

    return {"customers": len(customers_df), "transactions": len(transactions_df)}

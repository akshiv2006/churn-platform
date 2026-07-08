import pandas as pd
import numpy as np
import joblib
import os
import logging
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score
from xgboost import XGBClassifier
import shap
from sqlalchemy.orm import Session
from sqlalchemy import text
from models.models import Customer, Transaction, ChurnPrediction, CustomerSegment, RFMFeature
from services.data_pipeline import create_rfm_features

logger = logging.getLogger(__name__)

MODELS_DIR = os.environ.get("ML_MODELS_DIR", "./ml_models")
os.makedirs(MODELS_DIR, exist_ok=True)

FEATURE_COLS = [
    "recency_days", "frequency", "monetary_value", "avg_order_value",
    "tenure_months", "monthly_spend", "total_spend", "complaint_count",
    "spend_per_month", "complaint_rate", "subscription_encoded", "gender_encoded", "age",
]


def load_data_from_db(db: Session):
    customers    = pd.read_sql(db.query(Customer).statement,    db.get_bind())
    transactions = pd.read_sql(db.query(Transaction).statement, db.get_bind())
    return customers, transactions


def build_feature_matrix(customers: pd.DataFrame, transactions: pd.DataFrame, rfm: pd.DataFrame) -> pd.DataFrame:
    features = customers.merge(rfm, on="customer_id", how="left")
    features["recency_days"]    = features["recency_days"].fillna(365)
    features["frequency"]       = features["frequency"].fillna(0)
    features["monetary_value"]  = features["monetary_value"].fillna(0)
    features["avg_order_value"] = features["avg_order_value"].fillna(0)

    features["spend_per_month"] = features["total_spend"] / (features["tenure_months"] + 1)
    features["complaint_rate"]  = features["complaint_count"] / (features["tenure_months"] + 1)
    features["churned"]         = (~features["is_active"]).astype(int)

    le = LabelEncoder()
    features["subscription_encoded"] = le.fit_transform(features["subscription_type"].fillna("Basic"))
    features["gender_encoded"]       = le.fit_transform(features["gender"].fillna("Other"))
    return features


def run_segmentation(db: Session, features: pd.DataFrame) -> pd.DataFrame:
    rfm_cols = features[["customer_id", "recency_days", "frequency", "monetary_value"]].copy()

    rfm_cols["R"] = pd.qcut(rfm_cols["recency_days"].rank(method="first"), 5, labels=[5,4,3,2,1]).astype(int)
    rfm_cols["F"] = pd.qcut(rfm_cols["frequency"].rank(method="first"),    5, labels=[1,2,3,4,5]).astype(int)
    rfm_cols["M"] = pd.qcut(rfm_cols["monetary_value"].rank(method="first"),5,labels=[1,2,3,4,5]).astype(int)
    rfm_cols["rfm_score"] = (rfm_cols["R"] + rfm_cols["F"] + rfm_cols["M"]) / 3.0

    scaler  = StandardScaler()
    X_clust = scaler.fit_transform(rfm_cols[["recency_days","frequency","monetary_value"]])
    kmeans  = KMeans(n_clusters=4, random_state=42, n_init=10)
    rfm_cols["cluster_id"] = kmeans.fit_predict(X_clust)

    cluster_means = rfm_cols.groupby("cluster_id")["monetary_value"].mean().sort_values(ascending=False)
    seg_map = {cid: name for cid, name in zip(
        cluster_means.index,
        ["Premium Customers", "Frequent Buyers", "New Customers", "At-Risk Customers"]
    )}
    rfm_cols["segment_name"] = rfm_cols["cluster_id"].map(seg_map)

    features = features.merge(
        rfm_cols[["customer_id","R","F","M","rfm_score","cluster_id","segment_name"]],
        on="customer_id"
    )
    features["clv"] = (
        features["spend_per_month"] * features["frequency"] * 0.2
        + features["monetary_value"] * 0.15
    ).clip(lower=0)
    features["clv_rank"] = features["clv"].rank(ascending=False).astype(int)

    # Persist segments
    db.execute(text("DELETE FROM customer_segments"))
    db.commit()
    seg_records = [
        {
            "customer_id":    row["customer_id"],
            "segment_name":   row["segment_name"],
            "rfm_score":      float(row["rfm_score"]),
            "recency_score":  int(row["R"]),
            "frequency_score":int(row["F"]),
            "monetary_score": int(row["M"]),
            "cluster_id":     int(row["cluster_id"]),
            "clv":            float(row["clv"]),
            "clv_rank":       int(row["clv_rank"]),
        }
        for _, row in features.iterrows()
    ]
    db.bulk_insert_mappings(CustomerSegment, seg_records)
    db.commit()

    # Persist RFM features
    db.execute(text("DELETE FROM rfm_features"))
    db.commit()
    avg_order_map = rfm_cols.set_index("customer_id").get("avg_order_value", pd.Series(dtype=float))
    rfm_records = [
        {
            "customer_id":     row["customer_id"],
            "recency_days":    int(row["recency_days"]),
            "frequency":       int(row["frequency"]),
            "monetary_value":  float(row["monetary_value"]),
            "avg_order_value": float(features.loc[features["customer_id"] == row["customer_id"], "avg_order_value"].values[0])
                               if row["customer_id"] in features["customer_id"].values else 0.0,
        }
        for _, row in rfm_cols.iterrows()
    ]
    db.bulk_insert_mappings(RFMFeature, rfm_records)
    db.commit()

    joblib.dump(kmeans,  os.path.join(MODELS_DIR, "kmeans.pkl"))
    joblib.dump(scaler,  os.path.join(MODELS_DIR, "segmentation_scaler.pkl"))
    logger.info(f"Segmentation done: {rfm_cols['segment_name'].value_counts().to_dict()}")
    return features


def run_churn_prediction(db: Session, features: pd.DataFrame) -> dict:
    df = features[FEATURE_COLS + ["customer_id","churned"]].dropna()
    X  = df[FEATURE_COLS].values
    y  = df["churned"].values

    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    scaler   = StandardScaler()
    X_tr_s   = scaler.fit_transform(X_tr)
    X_te_s   = scaler.transform(X_te)

    models = {
        "Logistic Regression": LogisticRegression(max_iter=1000, random_state=42),
        "Random Forest":       RandomForestClassifier(n_estimators=100, random_state=42, n_jobs=-1),
        "XGBoost":             XGBClassifier(n_estimators=100, random_state=42,
                                             eval_metric="logloss", verbosity=0),
    }

    results, trained = {}, {}
    for name, model in models.items():
        Xtr = X_tr_s if name == "Logistic Regression" else X_tr
        Xte = X_te_s if name == "Logistic Regression" else X_te
        model.fit(Xtr, y_tr)
        y_pred = model.predict(Xte)
        y_prob = model.predict_proba(Xte)[:, 1]
        results[name] = {
            "accuracy":  round(accuracy_score(y_te, y_pred), 4),
            "precision": round(precision_score(y_te, y_pred, zero_division=0), 4),
            "recall":    round(recall_score(y_te, y_pred, zero_division=0), 4),
            "f1_score":  round(f1_score(y_te, y_pred, zero_division=0), 4),
            "roc_auc":   round(roc_auc_score(y_te, y_prob), 4),
        }
        trained[name] = model
        logger.info(f"{name}: {results[name]}")

    best_name  = max(results, key=lambda k: results[k]["roc_auc"])
    best_model = trained[best_name]
    logger.info(f"Best model: {best_name} (AUC={results[best_name]['roc_auc']})")

    # SHAP
    X_base = X_tr_s if best_name == "Logistic Regression" else X_tr
    X_full = scaler.transform(X) if best_name == "Logistic Regression" else X
    explainer  = shap.Explainer(best_model, X_base, feature_names=FEATURE_COLS)
    shap_limit = min(200, len(X_full))
    shap_vals  = explainer(X_full[:shap_limit])
    global_fi  = dict(zip(FEATURE_COLS, np.abs(shap_vals.values).mean(axis=0).tolist()))

    # Predict all
    probs  = best_model.predict_proba(X_full)[:, 1]
    labels = (probs > 0.5).astype(int)

    db.execute(text("DELETE FROM churn_predictions"))
    db.commit()

    top_factors = dict(sorted(global_fi.items(), key=lambda x: abs(x[1]), reverse=True)[:5])
    pred_records = []
    for i, (_, row) in enumerate(df.iterrows()):
        shap_row = None
        if i < shap_limit:
            shap_row = {f: float(shap_vals.values[i][j]) for j, f in enumerate(FEATURE_COLS)}
        pred_records.append({
            "customer_id":      row["customer_id"],
            "churn_probability":float(probs[i]),
            "churn_label":      bool(labels[i]),
            "model_name":       best_name,
            "model_version":    "1.0.0",
            "shap_values":      shap_row,
            "top_risk_factors": top_factors,
        })

    db.bulk_insert_mappings(ChurnPrediction, pred_records)
    db.commit()

    joblib.dump(best_model, os.path.join(MODELS_DIR, "best_churn_model.pkl"))
    joblib.dump(scaler,     os.path.join(MODELS_DIR, "churn_scaler.pkl"))
    joblib.dump({"feature_cols": FEATURE_COLS}, os.path.join(MODELS_DIR, "feature_config.pkl"))

    return {
        "model_results":      results,
        "best_model":         best_name,
        "feature_importance": global_fi,
        "predictions_saved":  len(pred_records),
    }


def run_full_pipeline(db: Session) -> dict:
    logger.info("=== ML Pipeline START ===")
    customers, transactions = load_data_from_db(db)
    logger.info(f"Loaded {len(customers)} customers, {len(transactions)} transactions")

    rfm      = create_rfm_features(customers, transactions)
    features = build_feature_matrix(customers, transactions, rfm)
    logger.info(f"Feature matrix: {features.shape}, churn_rate={features['churned'].mean():.2%}")

    seg_features  = run_segmentation(db, features)
    churn_results = run_churn_prediction(db, seg_features)

    logger.info("=== ML Pipeline DONE ===")
    return {
        "customers_processed":    len(customers),
        "transactions_processed": len(transactions),
        "churn_results":          churn_results,
    }

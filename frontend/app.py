import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import time
import api_client as api

st.set_page_config(
    page_title="Customer Intelligence Platform",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Styling ─────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .main { background: #0f1117; }
    .block-container { padding-top: 1.5rem; }
    .metric-card {
        background: linear-gradient(135deg, #1a1d2e 0%, #232640 100%);
        border: 1px solid #2d3154;
        border-radius: 12px;
        padding: 1.2rem 1.5rem;
        margin-bottom: 0.5rem;
    }
    .metric-value { font-size: 2rem; font-weight: 700; color: #7c83ff; }
    .metric-label { font-size: 0.85rem; color: #8b8fa8; text-transform: uppercase; letter-spacing: 0.05em; }
    .segment-badge {
        display: inline-block;
        padding: 0.25rem 0.75rem;
        border-radius: 20px;
        font-size: 0.8rem;
        font-weight: 600;
    }
    .stButton > button {
        background: linear-gradient(135deg, #5b63ff, #8b5cf6);
        color: white; border: none; border-radius: 8px;
        padding: 0.5rem 1.5rem; font-weight: 600;
    }
    .risk-high { color: #ef4444; font-weight: 700; }
    .risk-low { color: #22c55e; font-weight: 700; }
    [data-testid="stSidebar"] {
        background: #0d0f1a;
        border-right: 1px solid #1e2030;
    }
</style>
""", unsafe_allow_html=True)

COLORS = {
    "Premium Customers": "#7c83ff",
    "Frequent Buyers": "#22d3ee",
    "New Customers": "#a3e635",
    "At-Risk Customers": "#f87171",
}
PLOTLY_TEMPLATE = "plotly_dark"
BG = "#0f1117"
CARD_BG = "#1a1d2e"

# ── Sidebar ──────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🧠 Customer Intelligence")
    st.markdown("---")
    page = st.radio("Navigation", [
        "📊 Executive KPIs",
        "💰 Revenue Analytics",
        "⚠️ Churn Analytics",
        "🎯 Customer Segments",
        "💎 Customer Lifetime Value",
        "🔍 Customer Explorer",
    ], label_visibility="collapsed")

    st.markdown("---")
    st.markdown("### ⚙️ Data & Pipeline")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("🌱 Seed Data"):
            with st.spinner("Seeding..."):
                r = api.seed_data()
                if r: st.success(f"✓ {r.get('details', {}).get('customers', 0)} customers")
    with col2:
        if st.button("🚀 Run ML"):
            with st.spinner("Running..."):
                api.run_pipeline()
                st.info("Pipeline started!")

    status = api.get_pipeline_status()
    if status:
        s = status.get("status", "idle")
        color = "#22c55e" if s == "success" else "#f87171" if "error" in s else "#facc15"
        st.markdown(f"Pipeline: <span style='color:{color}'>{s}</span>", unsafe_allow_html=True)

    st.markdown("---")
    h = api.health()
    if h:
        st.markdown("🟢 API Connected", unsafe_allow_html=True)
    else:
        st.markdown("🔴 API Offline")


# ── Helpers ──────────────────────────────────────────────────────────────────────
def metric_card(label, value, delta=None, prefix="", suffix=""):
    delta_html = f"<div style='color:#22c55e;font-size:0.8rem'>{delta}</div>" if delta else ""
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-label">{label}</div>
        <div class="metric-value">{prefix}{value}{suffix}</div>
        {delta_html}
    </div>
    """, unsafe_allow_html=True)


def no_data():
    st.info("No data available. Please seed the database and run the ML pipeline first.")


# ══════════════════════════════════════════════════════════════════════
# PAGE: Executive KPIs
# ══════════════════════════════════════════════════════════════════════
if page == "📊 Executive KPIs":
    st.title("📊 Executive Dashboard")
    kpi = api.get_kpis()
    if not kpi:
        no_data()
        st.stop()

    c1, c2, c3, c4 = st.columns(4)
    with c1: metric_card("Total Customers", f"{kpi['total_customers']:,}")
    with c2: metric_card("Active Customers", f"{kpi['active_customers']:,}")
    with c3: metric_card("Churn Rate", f"{kpi['churn_rate']:.1f}", suffix="%")
    with c4: metric_card("At-Risk Customers", f"{kpi['at_risk_customers']:,}")

    c1, c2, c3, c4 = st.columns(4)
    with c1: metric_card("Total Revenue", f"${kpi['total_revenue']:,.0f}")
    with c2: metric_card("Monthly Revenue", f"${kpi['monthly_revenue']:,.0f}")
    with c3: metric_card("Avg CLV", f"${kpi['avg_clv']:,.2f}")
    with c4: metric_card("Premium Customers", f"{kpi['premium_customers']:,}")

    st.markdown("---")
    col1, col2 = st.columns(2)

    with col1:
        segs = api.get_segments()
        if segs:
            df_seg = pd.DataFrame(segs)
            fig = px.pie(df_seg, names="segment", values="count",
                         color="segment", color_discrete_map=COLORS,
                         title="Customer Segment Distribution",
                         template=PLOTLY_TEMPLATE, hole=0.45)
            fig.update_layout(paper_bgcolor=CARD_BG, plot_bgcolor=CARD_BG)
            st.plotly_chart(fig, use_container_width=True)

    with col2:
        rev = api.get_revenue_trends()
        if rev:
            df_rev = pd.DataFrame(rev)
            fig = px.area(df_rev, x="month", y="revenue", title="Revenue Trend (12 Months)",
                          template=PLOTLY_TEMPLATE, color_discrete_sequence=["#7c83ff"])
            fig.update_layout(paper_bgcolor=CARD_BG, plot_bgcolor=CARD_BG)
            st.plotly_chart(fig, use_container_width=True)


# ══════════════════════════════════════════════════════════════════════
# PAGE: Revenue Analytics
# ══════════════════════════════════════════════════════════════════════
elif page == "💰 Revenue Analytics":
    st.title("💰 Revenue Analytics")

    rev = api.get_revenue_trends()
    if not rev:
        no_data()
        st.stop()

    df_rev = pd.DataFrame(rev)
    total = df_rev["revenue"].sum()
    avg = df_rev["revenue"].mean()
    best_m = df_rev.loc[df_rev["revenue"].idxmax(), "month"]

    c1, c2, c3 = st.columns(3)
    with c1: metric_card("12-Month Revenue", f"${total:,.0f}")
    with c2: metric_card("Avg Monthly Revenue", f"${avg:,.0f}")
    with c3: metric_card("Best Month", best_m)

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Bar(x=df_rev["month"], y=df_rev["revenue"], name="Revenue",
                         marker_color="#7c83ff", opacity=0.85), secondary_y=False)
    fig.add_trace(go.Scatter(x=df_rev["month"], y=df_rev["transactions"], name="Transactions",
                             line=dict(color="#22d3ee", width=2), mode="lines+markers"), secondary_y=True)
    fig.update_layout(title="Monthly Revenue & Transaction Volume", template=PLOTLY_TEMPLATE,
                      paper_bgcolor=CARD_BG, plot_bgcolor=CARD_BG, height=380)
    st.plotly_chart(fig, use_container_width=True)

    cat = api.get_revenue_by_category()
    if cat:
        df_cat = pd.DataFrame(cat)
        col1, col2 = st.columns(2)
        with col1:
            fig = px.bar(df_cat, x="revenue", y="category", orientation="h",
                         title="Revenue by Category", template=PLOTLY_TEMPLATE,
                         color="revenue", color_continuous_scale="Viridis")
            fig.update_layout(paper_bgcolor=CARD_BG, plot_bgcolor=CARD_BG)
            st.plotly_chart(fig, use_container_width=True)
        with col2:
            fig = px.pie(df_cat, names="category", values="revenue",
                         title="Revenue Share by Category", template=PLOTLY_TEMPLATE,
                         color_discrete_sequence=px.colors.sequential.Plasma_r, hole=0.35)
            fig.update_layout(paper_bgcolor=CARD_BG, plot_bgcolor=CARD_BG)
            st.plotly_chart(fig, use_container_width=True)


# ══════════════════════════════════════════════════════════════════════
# PAGE: Churn Analytics
# ══════════════════════════════════════════════════════════════════════
elif page == "⚠️ Churn Analytics":
    st.title("⚠️ Churn Analytics")

    col1, col2 = st.columns(2)
    with col1:
        dist = api.get_churn_distribution()
        if dist:
            df_d = pd.DataFrame(dist)
            fig = px.bar(df_d, x="bucket", y="count", title="Churn Probability Distribution",
                         template=PLOTLY_TEMPLATE, color="count",
                         color_continuous_scale=["#22c55e", "#facc15", "#ef4444"])
            fig.update_layout(paper_bgcolor=CARD_BG, plot_bgcolor=CARD_BG)
            st.plotly_chart(fig, use_container_width=True)

    with col2:
        fi = api.get_feature_importance()
        if fi:
            df_fi = pd.DataFrame(fi)
            fig = px.bar(df_fi.head(8), x="importance", y="feature", orientation="h",
                         title="Top Churn Risk Factors (SHAP)", template=PLOTLY_TEMPLATE,
                         color="importance", color_continuous_scale="RdYlGn_r")
            fig.update_layout(paper_bgcolor=CARD_BG, plot_bgcolor=CARD_BG)
            st.plotly_chart(fig, use_container_width=True)

    trends = api.get_churn_trends()
    if trends:
        df_t = pd.DataFrame(trends)
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_trace(go.Bar(x=df_t["month"], y=df_t["churn_count"], name="Churned",
                             marker_color="#ef4444", opacity=0.8), secondary_y=False)
        fig.add_trace(go.Scatter(x=df_t["month"], y=df_t["churn_rate"], name="Churn Rate %",
                                 line=dict(color="#facc15", width=2)), secondary_y=True)
        fig.update_layout(title="Churn Count & Rate Over Time", template=PLOTLY_TEMPLATE,
                          paper_bgcolor=CARD_BG, plot_bgcolor=CARD_BG)
        st.plotly_chart(fig, use_container_width=True)


# ══════════════════════════════════════════════════════════════════════
# PAGE: Customer Segments
# ══════════════════════════════════════════════════════════════════════
elif page == "🎯 Customer Segments":
    st.title("🎯 Customer Segmentation")
    segs = api.get_segments()
    if not segs:
        no_data()
        st.stop()

    df_seg = pd.DataFrame(segs)

    cols = st.columns(len(df_seg))
    for i, (_, row) in enumerate(df_seg.iterrows()):
        with cols[i]:
            color = COLORS.get(row["segment"], "#7c83ff")
            st.markdown(f"""
            <div class="metric-card" style="border-color:{color}">
                <div class="metric-label" style="color:{color}">{row['segment']}</div>
                <div class="metric-value" style="color:{color}">{row['count']:,}</div>
                <div style="color:#8b8fa8;font-size:0.8rem">{row['percentage']}% of customers</div>
                <div style="color:#8b8fa8;font-size:0.8rem">Avg CLV: ${row['avg_clv']:,.0f}</div>
            </div>
            """, unsafe_allow_html=True)

    col1, col2 = st.columns(2)
    with col1:
        fig = px.bar(df_seg, x="segment", y="count", color="segment",
                     color_discrete_map=COLORS, title="Customers per Segment",
                     template=PLOTLY_TEMPLATE)
        fig.update_layout(paper_bgcolor=CARD_BG, plot_bgcolor=CARD_BG, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        fig = px.bar(df_seg, x="segment", y="avg_clv", color="segment",
                     color_discrete_map=COLORS, title="Average CLV per Segment",
                     template=PLOTLY_TEMPLATE)
        fig.update_layout(paper_bgcolor=CARD_BG, plot_bgcolor=CARD_BG, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)

    rfm = api.get_rfm_data()
    if rfm:
        df_rfm = pd.DataFrame(rfm)
        fig = go.Figure()
        for _, row in df_rfm.iterrows():
            color = COLORS.get(row["segment"], "#7c83ff")
            fig.add_trace(go.Scatter3d(
                x=[row["avg_recency"]], y=[row["avg_frequency"]], z=[row["avg_monetary"]],
                mode="markers+text", text=[row["segment"]],
                marker=dict(size=12, color=color),
                name=row["segment"]
            ))
        fig.update_layout(title="RFM Cluster Visualization (3D)",
                          scene=dict(xaxis_title="Avg Recency (days)",
                                     yaxis_title="Avg Frequency", zaxis_title="Avg Monetary"),
                          template=PLOTLY_TEMPLATE, paper_bgcolor=CARD_BG, height=500)
        st.plotly_chart(fig, use_container_width=True)


# ══════════════════════════════════════════════════════════════════════
# PAGE: Customer Lifetime Value
# ══════════════════════════════════════════════════════════════════════
elif page == "💎 Customer Lifetime Value":
    st.title("💎 Customer Lifetime Value")

    clv_dist = api.get_clv_distribution()
    top_clv = api.get_top_clv_customers(20)

    if clv_dist:
        df_d = pd.DataFrame(clv_dist)
        col1, col2 = st.columns(2)
        with col1:
            fig = px.bar(df_d, x="bucket", y="count", title="CLV Distribution",
                         template=PLOTLY_TEMPLATE, color="count",
                         color_continuous_scale="Viridis")
            fig.update_layout(paper_bgcolor=CARD_BG, plot_bgcolor=CARD_BG)
            st.plotly_chart(fig, use_container_width=True)
        with col2:
            fig = px.pie(df_d, names="bucket", values="count", title="CLV Bucket Share",
                         template=PLOTLY_TEMPLATE, hole=0.4,
                         color_discrete_sequence=px.colors.sequential.Plasma_r)
            fig.update_layout(paper_bgcolor=CARD_BG, plot_bgcolor=CARD_BG)
            st.plotly_chart(fig, use_container_width=True)

    if top_clv:
        st.markdown("### 🏆 Top 20 Customers by CLV")
        df_top = pd.DataFrame(top_clv)
        df_top["churn_risk"] = df_top["churn_probability"].apply(
            lambda x: f"🔴 {x:.1%}" if x and x > 0.5 else (f"🟡 {x:.1%}" if x and x > 0.3 else f"🟢 {x:.1%}" if x else "N/A")
        )
        st.dataframe(
            df_top[["rank", "customer_id", "name", "segment", "clv", "churn_risk"]].rename(columns={
                "rank": "CLV Rank", "customer_id": "ID", "name": "Name",
                "segment": "Segment", "clv": "CLV ($)", "churn_risk": "Churn Risk"
            }),
            use_container_width=True, hide_index=True
        )

        fig = px.bar(df_top.head(10), x="name", y="clv", color="segment",
                     color_discrete_map=COLORS, title="Top 10 Customers by CLV",
                     template=PLOTLY_TEMPLATE)
        fig.update_layout(paper_bgcolor=CARD_BG, plot_bgcolor=CARD_BG,
                          xaxis_tickangle=-30)
        st.plotly_chart(fig, use_container_width=True)


# ══════════════════════════════════════════════════════════════════════
# PAGE: Customer Explorer
# ══════════════════════════════════════════════════════════════════════
elif page == "🔍 Customer Explorer":
    st.title("🔍 Customer Explorer")

    col1, col2 = st.columns([1, 2])
    with col1:
        cid_input = st.text_input("Enter Customer ID (e.g. CUST00001)", "")
        segment_filter = st.selectbox("Or Browse by Segment", [
            "All", "Premium Customers", "Frequent Buyers", "New Customers", "At-Risk Customers"
        ])

    if cid_input:
        cust = api.get_customer(cid_input)
        if cust:
            seg = api.get_customer_segment(cid_input)
            pred = api.get_customer_churn(cid_input)
            txns = api.get_customer_transactions(cid_input)

            col1, col2, col3 = st.columns(3)
            with col1:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-label">Customer</div>
                    <div style="font-size:1.3rem;font-weight:700;color:#e2e8f0">{cust['name']}</div>
                    <div style="color:#8b8fa8">{cust['email']}</div>
                    <div style="color:#8b8fa8">{cust['location']} | Age {cust['age']}</div>
                    <div style="color:#8b8fa8">Tenure: {cust['tenure_months']} months</div>
                </div>
                """, unsafe_allow_html=True)

            with col2:
                if seg:
                    color = COLORS.get(seg["segment_name"], "#7c83ff")
                    st.markdown(f"""
                    <div class="metric-card" style="border-color:{color}">
                        <div class="metric-label">Segment</div>
                        <div style="font-size:1.3rem;font-weight:700;color:{color}">{seg['segment_name']}</div>
                        <div style="color:#8b8fa8">RFM Score: {seg.get('rfm_score', 'N/A'):.2f}</div>
                        <div style="color:#8b8fa8">CLV: ${seg.get('clv', 0):,.2f}</div>
                        <div style="color:#8b8fa8">CLV Rank: #{seg.get('clv_rank', 'N/A')}</div>
                    </div>
                    """, unsafe_allow_html=True)

            with col3:
                if pred:
                    prob = pred["churn_probability"]
                    risk_color = "#ef4444" if prob > 0.5 else "#facc15" if prob > 0.3 else "#22c55e"
                    st.markdown(f"""
                    <div class="metric-card" style="border-color:{risk_color}">
                        <div class="metric-label">Churn Risk</div>
                        <div style="font-size:2rem;font-weight:700;color:{risk_color}">{prob:.1%}</div>
                        <div style="color:{risk_color}">{'HIGH RISK' if prob>0.5 else 'MEDIUM RISK' if prob>0.3 else 'LOW RISK'}</div>
                        <div style="color:#8b8fa8">Model: {pred.get('model_name', 'N/A')}</div>
                    </div>
                    """, unsafe_allow_html=True)

            if pred and pred.get("top_risk_factors"):
                st.markdown("#### 🔍 Top Churn Risk Factors")
                fi = pred["top_risk_factors"]
                df_fi = pd.DataFrame(list(fi.items()), columns=["Feature", "SHAP Value"])
                df_fi["Feature"] = df_fi["Feature"].str.replace("_", " ").str.title()
                df_fi = df_fi.sort_values("SHAP Value", key=abs, ascending=False)
                fig = px.bar(df_fi, x="SHAP Value", y="Feature", orientation="h",
                             template=PLOTLY_TEMPLATE, color="SHAP Value",
                             color_continuous_scale="RdYlGn_r")
                fig.update_layout(paper_bgcolor=CARD_BG, plot_bgcolor=CARD_BG)
                st.plotly_chart(fig, use_container_width=True)

            if txns:
                st.markdown("#### 📋 Recent Transactions")
                df_tx = pd.DataFrame(txns)[["transaction_date", "category", "product", "amount", "quantity"]]
                st.dataframe(df_tx, use_container_width=True, hide_index=True)

    else:
        seg = None if segment_filter == "All" else segment_filter
        customers = api.get_customers(limit=50, segment=seg)
        if customers:
            df_c = pd.DataFrame(customers)
            cols_show = ["customer_id", "name", "subscription_type", "tenure_months", "monthly_spend", "is_active"]
            st.dataframe(df_c[cols_show], use_container_width=True, hide_index=True)

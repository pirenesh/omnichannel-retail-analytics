import streamlit as st
import pandas as pd
import requests
import plotly.express as px
import os

st.set_page_config(page_title="Customer Analytics", page_icon="👥", layout="wide")

# Check Auth
if "access_token" not in st.session_state or not st.session_state["access_token"]:
    st.error("Unauthorized. Please log in from the main page.")
    st.stop()

# Environment settings
DOCKER = os.getenv("DOCKER", "False").lower() == "true"
API_URL = "http://backend:8000/api" if DOCKER else "http://localhost:8000/api"

def fetch_data(endpoint):
    headers = {"Authorization": f"Bearer {st.session_state['access_token']}"}
    try:
        response = requests.get(f"{API_URL}/{endpoint}", headers=headers, timeout=15)
        if response.status_code == 200:
            return response.json()
        elif response.status_code == 401:
            st.error("Session expired. Please log in again.")
            st.stop()
        elif response.status_code == 403:
            st.error("Access forbidden. You don't have permission.")
            return None
        elif response.status_code == 404:
            st.error("Data not found.")
            return None
        elif response.status_code == 500:
            st.error("Internal server error on backend.")
            return None
        else:
            st.error(f"Failed to fetch data. Status code: {response.status_code}")
            return None
    except requests.exceptions.ConnectionError:
        st.error("Cannot connect to backend server. Is it running?")
        return None
    except requests.exceptions.Timeout:
        st.error("Request to backend timed out.")
        return None
    except Exception as e:
        st.error(f"An unexpected error occurred: {e}")
        return None

st.title("👥 Customer Analytics & Segmentation")

if st.sidebar.button("Retrain Segmentation Models"):
    with st.spinner("Training in background..."):
        try:
            headers = {"Authorization": f"Bearer {st.session_state['access_token']}"}
            res = requests.post(f"{API_URL}/ml/train/segmentation", headers=headers, timeout=10)
            if res.status_code == 200:
                st.sidebar.success(res.json().get("message", "Triggered"))
            else:
                st.sidebar.error(f"Error: {res.status_code}")
        except Exception as e:
            st.sidebar.error(f"Training trigger failed: {e}")

with st.spinner("Loading customer data..."):
    customers = fetch_data("customers?limit=2000")

if customers:
    df = pd.DataFrame(customers)
    
    # KPIs
    st.subheader("Customer KPIs")
    total_customers = len(df)
    active_customers = len(df[df['churn_probability'] < 0.5]) if 'churn_probability' in df.columns else total_customers
    avg_ltv = df['ltv'].mean() if 'ltv' in df.columns else 0.0
    avg_churn = df['churn_probability'].mean() * 100 if 'churn_probability' in df.columns else 0.0
    
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Customers", f"{total_customers:,}")
    col2.metric("Active Customers", f"{active_customers:,}")
    col3.metric("Avg LTV", f"${avg_ltv:,.2f}")
    col4.metric("Avg Churn Probability", f"{avg_churn:.1f}%")
    
    st.markdown("---")
    
    # Demographics
    st.subheader("Demographics Distribution")
    d_col1, d_col2, d_col3 = st.columns(3)
    
    with d_col1:
        if 'gender' in df.columns:
            gender_fig = px.pie(df, names='gender', title="Gender Distribution", hole=0.3)
            st.plotly_chart(gender_fig, use_container_width=True)
            
    with d_col2:
        if 'age' in df.columns:
            age_fig = px.histogram(df, x='age', nbins=20, title="Age Distribution")
            st.plotly_chart(age_fig, use_container_width=True)
            
    with d_col3:
        if 'city' in df.columns:
            city_counts = df['city'].value_counts().head(10).reset_index()
            city_counts.columns = ['City', 'Count']
            city_fig = px.bar(city_counts, x='City', y='Count', title="Top 10 Cities")
            st.plotly_chart(city_fig, use_container_width=True)
            
    st.markdown("---")
    
    # Segmentation & ML Analytics
    st.subheader("Segmentation & ML Analytics")
    if 'segment' in df.columns and not df['segment'].isnull().all():
        seg_col1, seg_col2 = st.columns([1, 1])
        
        with seg_col1:
            segment_counts = df['segment'].value_counts().reset_index()
            segment_counts.columns = ['Segment', 'Count']
            seg_fig = px.pie(segment_counts, names='Segment', values='Count', title="Customer Segmentation", hole=0.4)
            st.plotly_chart(seg_fig, use_container_width=True)
            
        with seg_col2:
            if 'ltv' in df.columns:
                ltv_fig = px.box(df, x='segment', y='ltv', title="LTV by Segment", color="segment")
                st.plotly_chart(ltv_fig, use_container_width=True)
                
    else:
        st.info("Segmentation data not available. Please click 'Retrain Segmentation Models' on the sidebar.")

    st.markdown("---")
    
    # Customer Growth
    if 'join_date' in df.columns:
        st.subheader("Customer Growth")
        df['join_date'] = pd.to_datetime(df['join_date'])
        df['Month'] = df['join_date'].dt.to_period('M').astype(str)
        growth = df.groupby('Month').size().reset_index(name='New Customers')
        growth_fig = px.line(growth, x='Month', y='New Customers', title="New Customers Over Time", markers=True)
        st.plotly_chart(growth_fig, use_container_width=True)
        
    st.markdown("---")
    
    # Data Download
    st.subheader("Customer Data Export")
    csv = df.to_csv(index=False).encode('utf-8')
    st.download_button(
        label="Download Customer Data as CSV",
        data=csv,
        file_name='customer_analytics.csv',
        mime='text/csv',
    )

else:
    st.warning("No customer data found or failed to fetch data.")

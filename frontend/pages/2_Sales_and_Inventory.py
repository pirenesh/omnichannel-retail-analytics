import streamlit as st
import pandas as pd
import requests
import plotly.express as px
import os
import time

st.set_page_config(page_title="Sales & Inventory", page_icon="📦", layout="wide")

if "access_token" not in st.session_state or not st.session_state["access_token"]:
    st.error("Unauthorized. Please log in from the main page.")
    st.stop()

DOCKER = os.getenv("DOCKER", "False").lower() == "true"
API_URL = "http://backend:8000/api" if DOCKER else "http://localhost:8000/api"

@st.cache_data(ttl=300, show_spinner=False)
def fetch_api_data(endpoint, token):
    headers = {"Authorization": f"Bearer {token}"}
    url = f"{API_URL}/{endpoint}"
    
    for attempt in range(3):
        try:
            start_time = time.time()
            response = requests.get(url, headers=headers, timeout=60)
            elapsed = time.time() - start_time
            
            if response.status_code == 200:
                return {"data": response.json(), "elapsed": elapsed}
            elif response.status_code in [401, 403, 404, 500]:
                return {"error": response.status_code}
                
        except requests.exceptions.Timeout:
            if attempt == 2:
                return {"error": "timeout"}
        except requests.exceptions.ConnectionError:
            if attempt == 2:
                return {"error": "connection_error"}
                
        time.sleep(1) # Delay before retry
        
    return {"error": "unknown"}

def get_data_safe(endpoint):
    st.write(f"*(Log) Fetching API: {endpoint}*")
    result = fetch_api_data(endpoint, st.session_state["access_token"])
    
    if "error" in result:
        err = result["error"]
        if err == 401:
            st.error("Session expired (401). Please log in again.")
            st.stop()
        elif err == 403:
            st.error("Access forbidden (403).")
        elif err == 404:
            st.error("Data not found (404).")
        elif err == 500:
            st.error("Internal server error (500).")
        elif err == "timeout":
            st.error("Request timed out after 3 retries.")
        elif err == "connection_error":
            st.error("Connection error. Is the backend running?")
        else:
            st.error("Unknown error occurred while fetching data.")
        return []
        
    elapsed = result.get("elapsed", 0)
    if elapsed > 10:
        st.warning(f"⚠️ Slow API Call: {endpoint} took {elapsed:.2f} seconds.")
        
    return result.get("data", [])

st.title("📦 Sales & Inventory Analytics")

with st.spinner("Loading sales and inventory data..."):
    # Limit to 1000 records to prevent extreme timeouts on huge DBs
    products_data = get_data_safe("products?limit=1000")
    transactions_data = get_data_safe("transactions?limit=1000")

if not products_data and not transactions_data:
    st.warning("No data available.")
else:
    df_prod = pd.DataFrame(products_data) if products_data else pd.DataFrame()
    df_trans = pd.DataFrame(transactions_data) if transactions_data else pd.DataFrame()
    
    # KPIs
    st.subheader("Key Performance Indicators")
    col1, col2, col3, col4 = st.columns(4)
    
    total_revenue = 0
    total_orders = 0
    if not df_trans.empty and 'total_amount' in df_trans.columns:
        total_revenue = df_trans['total_amount'].sum()
        total_orders = len(df_trans)
        
    inventory_value = 0
    low_stock_count = 0
    if not df_prod.empty and 'price' in df_prod.columns and 'stock_quantity' in df_prod.columns:
        inventory_value = (df_prod['price'] * df_prod['stock_quantity']).sum()
        if 'reorder_point' in df_prod.columns:
            low_stock_count = len(df_prod[df_prod['stock_quantity'] <= df_prod['reorder_point']])
            
    col1.metric("Total Revenue", f"${total_revenue:,.2f}")
    col2.metric("Total Orders", f"{total_orders:,}")
    col3.metric("Inventory Value", f"${inventory_value:,.2f}")
    col4.metric("Low Stock Items", f"{low_stock_count:,}")
    
    st.markdown("---")
    
    # Charts
    st.subheader("Sales Trends")
    if not df_trans.empty and 'transaction_date' in df_trans.columns and 'total_amount' in df_trans.columns:
        df_trans['transaction_date'] = pd.to_datetime(df_trans['transaction_date'], errors='coerce')
        df_trans = df_trans.dropna(subset=['transaction_date'])
        
        tab1, tab2 = st.tabs(["Daily Sales", "Monthly Sales"])
        
        with tab1:
            daily_sales = df_trans.groupby(df_trans['transaction_date'].dt.date)['total_amount'].sum().reset_index()
            if not daily_sales.empty:
                fig_daily = px.line(daily_sales, x='transaction_date', y='total_amount', title="Daily Revenue")
                st.plotly_chart(fig_daily, use_container_width=True)
                
        with tab2:
            df_trans['Month'] = df_trans['transaction_date'].dt.to_period('M').astype(str)
            monthly_sales = df_trans.groupby('Month')['total_amount'].sum().reset_index()
            if not monthly_sales.empty:
                fig_monthly = px.bar(monthly_sales, x='Month', y='total_amount', title="Monthly Revenue")
                st.plotly_chart(fig_monthly, use_container_width=True)
    else:
        st.info("Insufficient data for sales trends.")
        
    st.markdown("---")
    
    colA, colB = st.columns(2)
    with colA:
        if not df_prod.empty and 'category' in df_prod.columns and 'stock_quantity' in df_prod.columns:
            cat_inv = df_prod.groupby('category')['stock_quantity'].sum().reset_index()
            if not cat_inv.empty:
                fig_cat = px.bar(cat_inv, x='category', y='stock_quantity', title="Inventory Levels by Category", color="category")
                st.plotly_chart(fig_cat, use_container_width=True)
                
    with colB:
        if not df_trans.empty and 'store' in df_trans.columns and 'total_amount' in df_trans.columns:
            store_sales = df_trans.groupby('store')['total_amount'].sum().reset_index()
            if not store_sales.empty:
                fig_store = px.pie(store_sales, names='store', values='total_amount', title="Revenue by Store", hole=0.3)
                st.plotly_chart(fig_store, use_container_width=True)

    st.markdown("---")
    
    st.subheader("Inventory Alerts & Top Products")
    
    if not df_prod.empty and 'stock_quantity' in df_prod.columns and 'reorder_point' in df_prod.columns:
        low_stock_df = df_prod[df_prod['stock_quantity'] <= df_prod['reorder_point']]
        if not low_stock_df.empty:
            st.error(f"⚠️ {len(low_stock_df)} Products are Low on Stock")
            cols_to_show = [c for c in ['sku', 'name', 'category', 'stock_quantity', 'reorder_point'] if c in df_prod.columns]
            st.dataframe(low_stock_df[cols_to_show], use_container_width=True)
        else:
            st.success("All products have healthy stock levels.")
            
    if not df_prod.empty and 'price' in df_prod.columns and 'stock_quantity' in df_prod.columns:
        st.markdown("#### Top Products by Inventory Value")
        df_prod['total_value'] = df_prod['price'] * df_prod['stock_quantity']
        top_prods = df_prod.sort_values(by='total_value', ascending=False).head(10)
        cols = [c for c in ['sku', 'name', 'category', 'price', 'stock_quantity', 'total_value'] if c in df_prod.columns]
        st.dataframe(top_prods[cols], use_container_width=True)

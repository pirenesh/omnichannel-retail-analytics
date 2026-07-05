import streamlit as st
import pandas as pd
import numpy as np
import requests
import plotly.express as px
import plotly.graph_objects as go
import os
import time
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
from sklearn.linear_model import LinearRegression

st.set_page_config(page_title="Demand Forecasting", page_icon="📈", layout="wide")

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
                
        time.sleep(1)
        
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

@st.cache_data(ttl=3600, show_spinner=False)
def generate_local_forecast(daily_sales_json, forecast_days):
    """
    Cached forecast generation to prevent retraining Prophet/LR every page reload.
    Accepts JSON/dict so it is hashable by Streamlit cache.
    """
    daily_sales = pd.DataFrame(daily_sales_json)
    daily_sales['transaction_date'] = pd.to_datetime(daily_sales['transaction_date'])
    
    model_used = ""
    forecast_df = None
    
    try:
        from prophet import Prophet
        model_used = "Prophet"
        
        p_df = daily_sales.rename(columns={'transaction_date': 'ds', 'total_amount': 'y'})
        m = Prophet(daily_seasonality=True, yearly_seasonality=True)
        m.fit(p_df)
        
        future = m.make_future_dataframe(periods=forecast_days)
        forecast = m.predict(future)
        
        forecast_df = forecast[['ds', 'yhat', 'yhat_lower', 'yhat_upper']].tail(forecast_days).copy()
        forecast_df = forecast_df.rename(columns={'ds': 'Date', 'yhat': 'Forecasted_Revenue'})
        
        train_pred = forecast['yhat'][:len(daily_sales)]
        y_true = daily_sales['total_amount'].values
        y_pred = train_pred.values
        
    except ImportError:
        model_used = "Linear Regression (Fallback)"
        
        daily_sales['day_ord'] = daily_sales['transaction_date'].map(pd.Timestamp.toordinal)
        X = daily_sales[['day_ord']]
        y = daily_sales['total_amount']
        
        lr = LinearRegression()
        lr.fit(X, y)
        
        last_date = daily_sales['transaction_date'].max()
        future_dates = [last_date + pd.Timedelta(days=i) for i in range(1, forecast_days + 1)]
        future_ords = [[d.toordinal()] for d in future_dates]
        
        preds = lr.predict(future_ords)
        train_preds = lr.predict(X)
        rmse = np.sqrt(mean_squared_error(y, train_preds))
        
        forecast_df = pd.DataFrame({
            'Date': pd.to_datetime(future_dates),
            'Forecasted_Revenue': preds,
            'yhat_lower': preds - (rmse * 1.5),
            'yhat_upper': preds + (rmse * 1.5)
        })
        
        y_true = daily_sales['total_amount'].values
        y_pred = train_preds

    # Calculate metrics
    rmse_val = np.sqrt(mean_squared_error(y_true, y_pred))
    mae_val = mean_absolute_error(y_true, y_pred)
    mape_val = np.mean(np.abs((y_true - y_pred) / y_true)) * 100
    r2_val = r2_score(y_true, y_pred)
    
    metrics = {
        "rmse": rmse_val,
        "mae": mae_val,
        "mape": mape_val,
        "r2": r2_val
    }
    
    # Convert dates to string for caching compatibility if needed, but pd.DataFrames are usually fine.
    return model_used, forecast_df, metrics

st.title("📈 Multi-Horizon Demand Forecasting")
st.markdown("Forecast future revenue using fast, locally cached models based on transaction history.")

forecast_days = st.selectbox("Select Forecast Horizon (Days)", [7, 30, 90, 180], index=1)

if st.button("Generate Forecast", type="primary"):
    with st.spinner("Fetching historical data..."):
        # Limit records to avoid 15s timeout
        transactions = get_data_safe("transactions?limit=2000")
        
    if not transactions:
        st.warning("Not enough transaction data to generate forecast.")
        st.stop()
        
    df_trans = pd.DataFrame(transactions)
    
    if 'transaction_date' not in df_trans.columns or 'total_amount' not in df_trans.columns:
        st.error("Transaction data is missing required fields ('transaction_date' or 'total_amount').")
        st.stop()
        
    df_trans['transaction_date'] = pd.to_datetime(df_trans['transaction_date'], errors='coerce')
    df_trans = df_trans.dropna(subset=['transaction_date'])
    
    daily_sales = df_trans.groupby(df_trans['transaction_date'].dt.date)['total_amount'].sum().reset_index()
    daily_sales['transaction_date'] = pd.to_datetime(daily_sales['transaction_date'])
    daily_sales = daily_sales.sort_values('transaction_date')
    
    if len(daily_sales) < 14:
        st.warning("Need at least 14 days of data to generate a meaningful forecast.")
        st.stop()

    with st.spinner("Training models & generating forecast (cached for speed)..."):
        # Convert daily_sales to JSON for caching
        ds_json = daily_sales.to_dict('records')
        # Generate forecast via cached function
        start_ml_time = time.time()
        model_used, forecast_df, metrics = generate_local_forecast(ds_json, forecast_days)
        ml_elapsed = time.time() - start_ml_time
        
        if ml_elapsed > 5:
            st.info(f"Model training took {ml_elapsed:.2f} seconds. It is now cached.")

    st.success(f"Forecast successfully generated using **{model_used}**!")
    
    # Plotly Chart
    fig = go.Figure()
    
    hist_plot = daily_sales.tail(180) # show last 6 months max
    fig.add_trace(go.Scatter(x=hist_plot['transaction_date'], y=hist_plot['total_amount'], 
                             mode='lines+markers', name='Historical Sales', line=dict(color='#1f77b4')))
                             
    fig.add_trace(go.Scatter(x=forecast_df['Date'], y=forecast_df['Forecasted_Revenue'], 
                             mode='lines+markers', name='Forecast', line=dict(color='#ff7f0e')))
                             
    fig.add_trace(go.Scatter(
        x=forecast_df['Date'].tolist() + forecast_df['Date'].tolist()[::-1],
        y=forecast_df['yhat_upper'].tolist() + forecast_df['yhat_lower'].tolist()[::-1],
        fill='toself', fillcolor='rgba(255, 127, 14, 0.2)', line=dict(color='rgba(255,255,255,0)'),
        name='Confidence Interval'
    ))
    
    fig.update_layout(title=f"Revenue Forecast for Next {forecast_days} Days", plot_bgcolor="rgba(0,0,0,0)", hovermode="x unified")
    st.plotly_chart(fig, use_container_width=True)
    
    # Layout metrics and table
    col_m1, col_m2 = st.columns([1, 2])
    
    with col_m1:
        st.subheader("Model Metrics (Training)")
        st.metric("RMSE", f"{metrics['rmse']:,.2f}")
        st.metric("MAE", f"{metrics['mae']:,.2f}")
        st.metric("MAPE", f"{metrics['mape']:.2f}%")
        st.metric("R² Score", f"{metrics['r2']:.4f}")
        
    with col_m2:
        st.subheader("Forecast Table")
        display_df = forecast_df[['Date', 'Forecasted_Revenue', 'yhat_lower', 'yhat_upper']].copy()
        display_df.columns = ['Date', 'Forecast', 'Lower Bound', 'Upper Bound']
        display_df['Date'] = display_df['Date'].dt.date
        st.dataframe(display_df, use_container_width=True)

import streamlit as st
import pandas as pd
import requests
import plotly.express as px
import time

st.set_page_config(
    page_title="Retail Analytics Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Constant
import os

API_URL = os.getenv("API_URL", "http://localhost:8000/api")

# --- Authentication & Session Management ---
if "access_token" not in st.session_state:
    st.session_state["access_token"] = None
if "user_email" not in st.session_state:
    st.session_state["user_email"] = None
if "user_role" not in st.session_state:
    st.session_state["user_role"] = None
if "auth_mode" not in st.session_state:
    st.session_state["auth_mode"] = "Login"

def logout():
    st.session_state["access_token"] = None
    st.session_state["user_email"] = None
    st.session_state["user_role"] = None
    st.rerun()

def get_auth_headers():
    if st.session_state["access_token"]:
        return {"Authorization": f"Bearer {st.session_state['access_token']}"}
    return {}

def fetch_data(endpoint):
    try:
        headers = get_auth_headers()
        response = requests.get(f"{API_URL}/{endpoint}", headers=headers, timeout=10)
        
        if response.status_code == 200:
            return response.json()
        elif response.status_code == 401:
            st.error("Session expired or unauthorized. Please log in again.")
            logout()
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

# --- UI Styling ---
st.markdown("""
    <style>
    .metric-card {
        background-color: #262730;
        border-radius: 10px;
        padding: 20px;
        text-align: center;
        box-shadow: 2px 2px 5px rgba(0,0,0,0.3);
    }
    .metric-value {
        font-size: 28px;
        font-weight: bold;
        color: #4CAF50;
    }
    .stButton > button {
        width: 100%;
    }
    </style>
""", unsafe_allow_html=True)

# --- Authentication Pages ---
if st.session_state["access_token"] is None:
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        st.title("🔐 Retail Analytics System")
        st.markdown("Please log in or register to access the dashboard.")
        
        mode = st.radio("Select Action", ["Login", "Register"], horizontal=True)
        
        if mode == "Login":
            st.subheader("Login")
            with st.form("login_form"):
                email = st.text_input("Email")
                password = st.text_input("Password", type="password")
                submit = st.form_submit_button("Log In")
                
                if submit:
                    if not email or not password:
                        st.error("Please enter both email and password.")
                    else:
                        with st.spinner("Logging in..."):
                            try:
                                res = requests.post(
                                    f"{API_URL}/auth/login",
                                    data={"username": email, "password": password},
                                    timeout=10
                                )
                                if res.status_code == 200:
                                    data = res.json()
                                    st.session_state["access_token"] = data["access_token"]
                                    st.session_state["user_email"] = email
                                    st.success("Login successful!")
                                    time.sleep(0.5)
                                    st.rerun()
                                elif res.status_code == 401:
                                    st.error("Invalid email or password.")
                                else:
                                    st.error(f"Login failed: {res.text}")
                            except requests.exceptions.ConnectionError:
                                st.error("Cannot connect to backend server. Is it running?")
        else:
            st.subheader("Register")
            with st.form("register_form"):
                reg_name = st.text_input("Full Name")
                reg_email = st.text_input("Email")
                reg_password = st.text_input("Password", type="password")
                role = st.selectbox("Role", ["analyst", "manager", "admin"])
                submit_reg = st.form_submit_button("Register")
                
                if submit_reg:
                    if not reg_email or not reg_password:
                        st.error("Email and password are required.")
                    else:
                        with st.spinner("Registering..."):
                            try:
                                payload = {
                                    "email": reg_email,
                                    "password": reg_password,
                                    "full_name": reg_name,
                                    "role": role,
                                    "is_active": True
                                }
                                res = requests.post(f"{API_URL}/auth/register", json=payload, timeout=10)
                                if res.status_code == 200:
                                    st.success("Registration successful! You can now log in.")
                                else:
                                    st.error(f"Registration failed: {res.text}")
                            except requests.exceptions.ConnectionError:
                                st.error("Cannot connect to backend server.")
else:
    # --- Main Dashboard ---
    with st.sidebar:
        st.header("👤 Profile")
        st.write(f"**User:** {st.session_state['user_email']}")
        if st.button("Logout", type="primary"):
            logout()
            
        st.markdown("---")
        st.markdown("Navigation is available via the sidebar links above.")

    st.title("📊 Omnichannel Retail Analytics")
    st.markdown("Welcome to the unified dashboard for business insights and forecasting.")
    
    with st.spinner("Loading data..."):
        transactions = fetch_data("transactions?limit=1000")
        customers = fetch_data("customers?limit=1000")
        
    if transactions is None or customers is None:
        st.stop()
        
    if not transactions:
        st.info("No data available yet. Please generate synthetic data using the backend script.")
    else:
        # KPIs
        df_trans = pd.DataFrame(transactions)
        
        total_revenue = df_trans['total_amount'].sum()
        total_orders = len(df_trans)
        total_customers = len(customers)
        avg_order_value = total_revenue / total_orders if total_orders > 0 else 0
        
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.markdown(f'<div class="metric-card"><h3>Revenue</h3><div class="metric-value">${total_revenue:,.2f}</div></div>', unsafe_allow_html=True)
        with col2:
            st.markdown(f'<div class="metric-card"><h3>Orders</h3><div class="metric-value">{total_orders:,}</div></div>', unsafe_allow_html=True)
        with col3:
            st.markdown(f'<div class="metric-card"><h3>Customers</h3><div class="metric-value">{total_customers:,}</div></div>', unsafe_allow_html=True)
        with col4:
            st.markdown(f'<div class="metric-card"><h3>AOV</h3><div class="metric-value">${avg_order_value:,.2f}</div></div>', unsafe_allow_html=True)

        st.markdown("---")
        
        # Revenue Trend
        df_trans['transaction_date'] = pd.to_datetime(df_trans['transaction_date'])
        df_trans['Date'] = df_trans['transaction_date'].dt.date
        daily_revenue = df_trans.groupby('Date')['total_amount'].sum().reset_index()
        
        fig = px.line(daily_revenue, x='Date', y='total_amount', title="Daily Revenue Trend", markers=True)
        fig.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, use_container_width=True)
        
        st.markdown("---")
        
        # Recent Transactions Table
        st.subheader("Recent Transactions")
        recent_df = df_trans[['transaction_id', 'transaction_date', 'total_amount', 'payment_method', 'status']].head(10)
        st.dataframe(recent_df, use_container_width=True)

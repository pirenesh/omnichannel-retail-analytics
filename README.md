# Omnichannel Retail Customer Behavior Analytics & Multi-Horizon Demand Forecasting System

An enterprise-grade Python system built for analyzing customer behavior, tracking sales and inventory, and generating multi-horizon demand forecasts using advanced Machine Learning models.

## Technology Stack

- **Backend:** FastAPI, Python 3.12, Uvicorn, Pydantic
- **Database:** PostgreSQL 15, SQLAlchemy ORM
- **Cache & Scheduler:** Redis, APScheduler
- **Machine Learning:** Scikit-Learn, XGBoost, Prophet, Statsmodels, Pandas
- **Frontend Dashboard:** Streamlit, Plotly
- **Containerization:** Docker, Docker Compose

## Features

1. **Authentication:** JWT-based Role-Based Access Control (Admin, Manager, Analyst).
2. **Customer Analytics:** RFM Analysis, K-Means Segmentation, LTV & Churn Prediction.
3. **Sales & Inventory:** Real-time KPI tracking, category breakdown, low stock alerts.
4. **Demand Forecasting:** Multi-model forecasting (Prophet, XGBoost, ARIMA) with auto-selection based on RMSE.
5. **Recommendation Engine:** Collaborative filtering for product suggestions.
6. **Automated Reporting:** Generate sales reports in CSV, Excel, and PDF formats.

## Quick Start (Docker)

The easiest way to run the entire stack is using Docker Compose.

1. Clone or navigate to the repository directory.
2. Run Docker Compose:
   ```bash
   docker-compose up --build
   ```
3. The system will automatically:
   - Start PostgreSQL and Redis.
   - Run the data generator script to seed the database with synthetic data.
   - Start the FastAPI backend on `http://localhost:8000`.
   - Start the Streamlit frontend on `http://localhost:8501`.

## Documentation & Endpoints

- **FastAPI Swagger Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **Streamlit Dashboard:** [http://localhost:8501](http://localhost:8501)

### Sample API Endpoints
- `POST /api/auth/login`: Get JWT token.
- `GET /api/customers`: Get customer list.
- `GET /api/ml/forecast?days=30`: Get 30-day demand forecast.
- `GET /api/reports/sales?format=pdf`: Download sales report as PDF.

## Project Structure

```
retail_analytics/
├── backend/
│   ├── main.py
│   ├── database/ (Database config)
│   ├── models/ (SQLAlchemy models)
│   ├── schemas/ (Pydantic schemas)
│   ├── routers/ (API endpoints)
│   ├── utils/ (Auth, Scheduler)
│   └── ml/ (Analytics, Forecasting, Recommendations)
├── frontend/
│   ├── app.py (Main Streamlit dashboard)
│   └── pages/ (Streamlit multi-page setup)
├── datasets/ (Synthetic data generator)
├── models/ (Saved ML joblib models)
├── reports_output/ (Generated reports)
├── Dockerfile.backend
├── Dockerfile.frontend
├── docker-compose.yml
└── requirements.txt
```

## Authors
Generated for the Omnichannel Retail Project.

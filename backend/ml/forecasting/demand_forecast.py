import pandas as pd
import numpy as np
import os
import joblib
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor
from xgboost import XGBRegressor
from prophet import Prophet
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.statespace.sarimax import SARIMAX

from backend.models.transaction import Transaction, TransactionItem
from backend.models.product import Product

MODEL_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "models")
os.makedirs(MODEL_DIR, exist_ok=True)

def mean_absolute_percentage_error(y_true, y_pred):
    y_true, y_pred = np.array(y_true), np.array(y_pred)
    # Avoid division by zero
    mask = y_true != 0
    if not np.any(mask):
        return 0.0
    return np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100

class DemandForecaster:
    def __init__(self, db: Session):
        self.db = db
        
    def fetch_daily_sales(self):
        # Fetch data and aggregate by day
        query = self.db.query(
            Transaction.transaction_date, 
            Transaction.total_amount
        ).statement
        
        df = pd.read_sql(query, self.db.bind)
        if df.empty:
            return df
            
        df['transaction_date'] = pd.to_datetime(df['transaction_date']).dt.date
        daily_sales = df.groupby('transaction_date')['total_amount'].sum().reset_index()
        daily_sales.rename(columns={'transaction_date': 'ds', 'total_amount': 'y'}, inplace=True)
        daily_sales['ds'] = pd.to_datetime(daily_sales['ds'])
        daily_sales = daily_sales.sort_values('ds')
        return daily_sales
        
    def evaluate_model(self, y_true, y_pred):
        return {
            'RMSE': np.sqrt(mean_squared_error(y_true, y_pred)),
            'MAE': mean_absolute_error(y_true, y_pred),
            'MAPE': mean_absolute_percentage_error(y_true, y_pred),
            'R2': r2_score(y_true, y_pred)
        }

    def train_and_select_best_model(self):
        df = self.fetch_daily_sales()
        if len(df) < 30:
            return {"error": "Not enough data to train forecasting models (minimum 30 days required)."}

        # Train/Test Split (80/20)
        train_size = int(len(df) * 0.8)
        train, test = df.iloc[:train_size], df.iloc[train_size:]
        
        results = {}
        models = {}

        # 1. Linear Regression (needs features)
        # Create dummy features: day of week, day of month, month
        def create_features(data):
            d = data.copy()
            d['dayofweek'] = d['ds'].dt.dayofweek
            d['dayofmonth'] = d['ds'].dt.day
            d['month'] = d['ds'].dt.month
            return d
            
        train_f = create_features(train)
        test_f = create_features(test)
        X_train, y_train = train_f[['dayofweek', 'dayofmonth', 'month']], train_f['y']
        X_test, y_test = test_f[['dayofweek', 'dayofmonth', 'month']], test_f['y']

        # Linear Regression
        lr = LinearRegression()
        lr.fit(X_train, y_train)
        lr_pred = lr.predict(X_test)
        results['Linear_Regression'] = self.evaluate_model(y_test, lr_pred)
        models['Linear_Regression'] = lr

        # Random Forest
        rf = RandomForestRegressor(n_estimators=100, random_state=42)
        rf.fit(X_train, y_train)
        rf_pred = rf.predict(X_test)
        results['Random_Forest'] = self.evaluate_model(y_test, rf_pred)
        models['Random_Forest'] = rf

        # XGBoost
        xgb = XGBRegressor(n_estimators=100, random_state=42)
        xgb.fit(X_train, y_train)
        xgb_pred = xgb.predict(X_test)
        results['XGBoost'] = self.evaluate_model(y_test, xgb_pred)
        models['XGBoost'] = xgb

        # Prophet
        try:
            prophet_model = Prophet(daily_seasonality=True)
            prophet_model.fit(train)
            future = prophet_model.make_future_dataframe(periods=len(test))
            forecast = prophet_model.predict(future)
            prophet_pred = forecast.iloc[-len(test):]['yhat'].values
            results['Prophet'] = self.evaluate_model(y_test, prophet_pred)
            models['Prophet'] = prophet_model
        except Exception as e:
            print(f"Prophet training failed: {e}")

        # ARIMA (Simple auto-fit approximation)
        try:
            arima = ARIMA(train['y'].values, order=(5,1,0))
            arima_fit = arima.fit()
            arima_pred = arima_fit.forecast(steps=len(test))
            results['ARIMA'] = self.evaluate_model(y_test, arima_pred)
            models['ARIMA'] = arima_fit
        except Exception as e:
            print(f"ARIMA training failed: {e}")

        # SARIMA
        try:
            sarima = SARIMAX(train['y'].values, order=(1, 1, 1), seasonal_order=(1, 1, 1, 7))
            sarima_fit = sarima.fit(disp=False)
            sarima_pred = sarima_fit.forecast(steps=len(test))
            results['SARIMA'] = self.evaluate_model(y_test, sarima_pred)
            models['SARIMA'] = sarima_fit
        except Exception as e:
            print(f"SARIMA training failed: {e}")

        # Select Best Model based on RMSE
        best_model_name = min(results, key=lambda k: results[k]['RMSE'])
        best_model = models[best_model_name]
        
        # Save best model
        joblib.dump(best_model, os.path.join(MODEL_DIR, "best_forecasting_model.pkl"))
        joblib.dump({"name": best_model_name, "metrics": results[best_model_name]}, os.path.join(MODEL_DIR, "best_model_meta.pkl"))
        
        return {
            "all_results": results,
            "best_model": best_model_name,
            "best_metrics": results[best_model_name]
        }

    def forecast(self, days=30):
        try:
            model_meta = joblib.load(os.path.join(MODEL_DIR, "best_model_meta.pkl"))
            model = joblib.load(os.path.join(MODEL_DIR, "best_forecasting_model.pkl"))
            model_name = model_meta['name']
            
            df = self.fetch_daily_sales()
            last_date = df['ds'].max()
            future_dates = [last_date + timedelta(days=i) for i in range(1, days + 1)]
            
            if model_name in ['Linear_Regression', 'Random_Forest', 'XGBoost']:
                future_df = pd.DataFrame({'ds': pd.to_datetime(future_dates)})
                future_df['dayofweek'] = future_df['ds'].dt.dayofweek
                future_df['dayofmonth'] = future_df['ds'].dt.day
                future_df['month'] = future_df['ds'].dt.month
                
                preds = model.predict(future_df[['dayofweek', 'dayofmonth', 'month']])
                return {"dates": future_dates, "forecast": preds.tolist(), "model": model_name}
                
            elif model_name == 'Prophet':
                future_df = pd.DataFrame({'ds': pd.to_datetime(future_dates)})
                forecast = model.predict(future_df)
                return {"dates": future_dates, "forecast": forecast['yhat'].tolist(), "model": model_name}
                
            elif model_name in ['ARIMA', 'SARIMA']:
                preds = model.forecast(steps=days)
                return {"dates": future_dates, "forecast": preds.tolist(), "model": model_name}
                
        except FileNotFoundError:
            return {"error": "Model not trained yet. Please train the model first."}
        except Exception as e:
            return {"error": str(e)}

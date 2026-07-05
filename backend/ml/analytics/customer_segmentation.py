import pandas as pd
import numpy as np
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sqlalchemy.orm import Session
from datetime import datetime
import joblib
import os

from backend.models.customer import Customer
from backend.models.transaction import Transaction

MODEL_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "models")
os.makedirs(MODEL_DIR, exist_ok=True)

class CustomerAnalytics:
    def __init__(self, db: Session):
        self.db = db
        self.scaler = StandardScaler()
        self.kmeans = KMeans(n_clusters=4, random_state=42, n_init=10)
    
    def fetch_data(self):
        # Fetch transactions joined with customers
        transactions = pd.read_sql(
            self.db.query(Transaction.customer_id, Transaction.transaction_date, Transaction.total_amount).statement,
            self.db.bind
        )
        return transactions

    def calculate_rfm(self, df):
        # Assuming analysis_date is the latest transaction date
        analysis_date = df['transaction_date'].max()
        
        rfm = df.groupby('customer_id').agg({
            'transaction_date': lambda x: (analysis_date - x.max()).days,
            'customer_id': 'count',
            'total_amount': 'sum'
        })
        
        rfm.rename(columns={
            'transaction_date': 'Recency',
            'customer_id': 'Frequency',
            'total_amount': 'Monetary'
        }, inplace=True)
        
        return rfm

    def segment_customers(self):
        df = self.fetch_data()
        if df.empty:
            return "No data to segment"
            
        rfm = self.calculate_rfm(df)
        
        # Scale data
        rfm_scaled = self.scaler.fit_transform(rfm)
        
        # Train KMeans
        rfm['Cluster'] = self.kmeans.fit_predict(rfm_scaled)
        
        # Map clusters to descriptive names (Champions, Loyal, At Risk, Lost) based on means
        # For simplicity, we just assign labels 0-3
        cluster_labels = {0: "Champions", 1: "Loyal", 2: "At Risk", 3: "Lost"}
        rfm['Segment'] = rfm['Cluster'].map(cluster_labels)
        
        # Calculate a simple LTV (average order value * frequency)
        rfm['LTV'] = (rfm['Monetary'] / rfm['Frequency']) * rfm['Frequency']
        
        # Calculate a mock churn probability based on Recency
        max_recency = rfm['Recency'].max()
        rfm['Churn_Probability'] = rfm['Recency'] / max_recency if max_recency > 0 else 0
        
        # Save models
        joblib.dump(self.kmeans, os.path.join(MODEL_DIR, "kmeans_customer_segmentation.pkl"))
        joblib.dump(self.scaler, os.path.join(MODEL_DIR, "rfm_scaler.pkl"))
        
        # Update database
        for index, row in rfm.iterrows():
            customer = self.db.query(Customer).filter(Customer.id == index).first()
            if customer:
                customer.segment = row['Segment']
                customer.ltv = round(row['LTV'], 2)
                customer.churn_probability = round(row['Churn_Probability'], 2)
        
        self.db.commit()
        return "Customer segmentation completed successfully."

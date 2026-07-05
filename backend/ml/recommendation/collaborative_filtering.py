import pandas as pd
import numpy as np
from sqlalchemy.orm import Session
from sklearn.metrics.pairwise import cosine_similarity
import joblib
import os

from backend.models.transaction import Transaction, TransactionItem
from backend.models.product import Product

MODEL_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "models")
os.makedirs(MODEL_DIR, exist_ok=True)

class RecommendationEngine:
    def __init__(self, db: Session):
        self.db = db
        
    def build_user_item_matrix(self):
        # Fetch transactions items joined with transactions for customer ID
        query = self.db.query(
            Transaction.customer_id,
            TransactionItem.product_id,
            TransactionItem.quantity
        ).join(TransactionItem, Transaction.id == TransactionItem.transaction_id).statement
        
        df = pd.read_sql(query, self.db.bind)
        if df.empty:
            return None
            
        # Group by customer and product, sum quantities
        grouped = df.groupby(['customer_id', 'product_id'])['quantity'].sum().reset_index()
        
        # Pivot table to create user-item matrix
        user_item_matrix = grouped.pivot(index='customer_id', columns='product_id', values='quantity').fillna(0)
        return user_item_matrix
        
    def train(self):
        user_item_matrix = self.build_user_item_matrix()
        if user_item_matrix is None or user_item_matrix.empty:
            return "Not enough data to build recommendation engine."
            
        # Calculate item similarity (collaborative filtering based on items)
        # Transpose matrix to item-user matrix to calculate item similarities
        item_user_matrix = user_item_matrix.T
        item_similarity = cosine_similarity(item_user_matrix)
        
        item_similarity_df = pd.DataFrame(
            item_similarity,
            index=user_item_matrix.columns,
            columns=user_item_matrix.columns
        )
        
        joblib.dump(item_similarity_df, os.path.join(MODEL_DIR, "item_similarity_matrix.pkl"))
        joblib.dump(user_item_matrix, os.path.join(MODEL_DIR, "user_item_matrix.pkl"))
        
        return "Recommendation engine trained successfully."
        
    def get_recommendations_for_product(self, product_id, top_n=5):
        try:
            item_similarity_df = joblib.load(os.path.join(MODEL_DIR, "item_similarity_matrix.pkl"))
            
            if product_id not in item_similarity_df.columns:
                return []
                
            similar_scores = item_similarity_df[product_id].sort_values(ascending=False)
            
            # Remove the product itself
            similar_scores = similar_scores.drop(product_id)
            
            # Get top N product IDs
            top_product_ids = similar_scores.head(top_n).index.tolist()
            
            # Fetch product details
            products = self.db.query(Product).filter(Product.id.in_(top_product_ids)).all()
            return products
            
        except FileNotFoundError:
            return []
            
    def get_recommendations_for_user(self, customer_id, top_n=5):
        try:
            user_item_matrix = joblib.load(os.path.join(MODEL_DIR, "user_item_matrix.pkl"))
            item_similarity_df = joblib.load(os.path.join(MODEL_DIR, "item_similarity_matrix.pkl"))
            
            if customer_id not in user_item_matrix.index:
                return []
                
            # Get products user has already bought
            user_history = user_item_matrix.loc[customer_id]
            bought_products = user_history[user_history > 0].index.tolist()
            
            # Calculate scores for all products based on bought products
            scores = {}
            for product_id in item_similarity_df.columns:
                if product_id in bought_products:
                    continue
                    
                # Score = sum of similarities to bought products weighted by purchase quantity
                score = 0
                for bought_id in bought_products:
                    similarity = item_similarity_df.loc[product_id, bought_id]
                    qty = user_history[bought_id]
                    score += similarity * qty
                scores[product_id] = score
                
            # Sort and get top N
            top_product_ids = sorted(scores, key=scores.get, reverse=True)[:top_n]
            
            products = self.db.query(Product).filter(Product.id.in_(top_product_ids)).all()
            return products
            
        except FileNotFoundError:
            return []

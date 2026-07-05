from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean
from sqlalchemy.sql import func
from backend.database.database import Base

class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    first_name = Column(String(100))
    last_name = Column(String(100))
    email = Column(String(255), unique=True, index=True)
    phone = Column(String(50))
    address = Column(String(255))
    city = Column(String(100))
    state = Column(String(100))
    country = Column(String(100))
    zip_code = Column(String(20))
    
    # New Demographics
    gender = Column(String(20))
    age = Column(Integer)
    join_date = Column(DateTime)
    
    # Analytics fields populated by ML models
    segment = Column(String(50), nullable=True) # e.g., 'Champions', 'At Risk'
    ltv = Column(Float, nullable=True) # Lifetime Value
    churn_probability = Column(Float, nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

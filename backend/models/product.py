from sqlalchemy import Column, Integer, String, Float, DateTime, Text
from sqlalchemy.sql import func
from backend.database.database import Base

class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    sku = Column(String(100), unique=True, index=True, nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    category = Column(String(100), index=True)
    sub_category = Column(String(100))
    brand = Column(String(100))
    supplier = Column(String(100))
    
    # Pricing & Inventory
    price = Column(Float, nullable=False)
    cost = Column(Float, nullable=False) # For profit calculation
    stock_quantity = Column(Integer, default=0)
    safety_stock = Column(Integer, default=10)
    reorder_point = Column(Integer, default=20)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

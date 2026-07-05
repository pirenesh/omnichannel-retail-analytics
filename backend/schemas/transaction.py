from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
from backend.schemas.product import ProductResponse

class TransactionItemBase(BaseModel):
    product_id: int
    quantity: int
    unit_price: float
    discount: float = 0.0

class TransactionItemCreate(TransactionItemBase):
    pass

class TransactionItemResponse(TransactionItemBase):
    id: int
    transaction_id: int
    product: Optional[ProductResponse] = None

    class Config:
        from_attributes = True

class TransactionBase(BaseModel):
    transaction_id: str
    customer_id: int
    transaction_date: datetime
    total_amount: float
    total_discount: float = 0.0
    payment_method: Optional[str] = None
    status: str = "completed"

class TransactionCreate(TransactionBase):
    items: List[TransactionItemCreate]

class TransactionResponse(TransactionBase):
    id: int
    created_at: datetime
    items: List[TransactionItemResponse] = []

    class Config:
        from_attributes = True

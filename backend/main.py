from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.database.database import engine, Base
from backend.models import __all__  # Ensures models are imported before create_all

# Import routers
from backend.routers import auth, users, customers, products, transactions, ml, reports

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Omnichannel Retail Customer Behavior Analytics",
    description="API for Retail Analytics and Multi-Horizon Demand Forecasting",
    version="1.0.0"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include Routers
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(customers.router)
app.include_router(products.router)
app.include_router(transactions.router)
app.include_router(ml.router)
app.include_router(reports.router)

@app.get("/")
def read_root():
    return {"message": "Welcome to the Retail Analytics API"}

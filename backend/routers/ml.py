from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from backend.database.database import get_db
from backend.utils.auth import get_current_active_user, require_role
from backend.models.user import RoleEnum, User
from backend.ml.analytics.customer_segmentation import CustomerAnalytics
from backend.ml.forecasting.demand_forecast import DemandForecaster
from backend.ml.recommendation.collaborative_filtering import RecommendationEngine

router = APIRouter(
    prefix="/api/ml",
    tags=["Machine Learning"]
)

@router.post("/train/segmentation")
def train_customer_segmentation(background_tasks: BackgroundTasks, db: Session = Depends(get_db), current_user: User = Depends(require_role([RoleEnum.admin, RoleEnum.analyst]))):
    analytics = CustomerAnalytics(db)
    # Background task to avoid blocking API
    background_tasks.add_task(analytics.segment_customers)
    return {"message": "Customer segmentation training started in the background."}

@router.post("/train/forecasting")
def train_forecasting(background_tasks: BackgroundTasks, db: Session = Depends(get_db), current_user: User = Depends(require_role([RoleEnum.admin, RoleEnum.analyst]))):
    forecaster = DemandForecaster(db)
    background_tasks.add_task(forecaster.train_and_select_best_model)
    return {"message": "Demand forecasting models training started in the background."}
    
@router.post("/train/recommendation")
def train_recommendation(background_tasks: BackgroundTasks, db: Session = Depends(get_db), current_user: User = Depends(require_role([RoleEnum.admin, RoleEnum.analyst]))):
    rec_engine = RecommendationEngine(db)
    background_tasks.add_task(rec_engine.train)
    return {"message": "Recommendation engine training started in the background."}

@router.get("/forecast")
def get_forecast(days: int = 30, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    forecaster = DemandForecaster(db)
    return forecaster.forecast(days=days)

@router.get("/recommendations/product/{product_id}")
def get_product_recommendations(product_id: int, top_n: int = 5, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    rec_engine = RecommendationEngine(db)
    recs = rec_engine.get_recommendations_for_product(product_id, top_n=top_n)
    return recs

@router.get("/recommendations/customer/{customer_id}")
def get_customer_recommendations(customer_id: int, top_n: int = 5, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    rec_engine = RecommendationEngine(db)
    recs = rec_engine.get_recommendations_for_user(customer_id, top_n=top_n)
    return recs

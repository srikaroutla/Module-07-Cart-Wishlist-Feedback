from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from dependencies import Shopper, get_shopper
from feedback_service import record_recommendation_feedback
from schemas import RecommendationFeedbackCreate


router = APIRouter(
    prefix="/api/v1/me",
    tags=["Recommendation Feedback"],
)


@router.post("/recommendation-feedback")
def submit_recommendation_feedback(
    payload: RecommendationFeedbackCreate,
    db: Session = Depends(get_db),
    shopper: Shopper = Depends(get_shopper),
):
    return record_recommendation_feedback(db, shopper, payload)
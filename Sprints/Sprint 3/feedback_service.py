from fastapi import HTTPException
from sqlalchemy.orm import Session

from dependencies import Shopper
from models import Feedback, Product
from schemas import RecommendationFeedbackCreate


def record_recommendation_feedback(
    db: Session,
    shopper: Shopper,
    payload: RecommendationFeedbackCreate,
):
    # The database requires exactly one owner: a user or a guest session.
    if (shopper.user_id is None) == (shopper.session_id is None):
        raise HTTPException(
            status_code=401,
            detail="Shopper identity required",
        )

    try:
        product = db.get(Product, payload.product_id)

        if product is None:
            raise HTTPException(
                status_code=404,
                detail="Product not found",
            )

        feedback_event = Feedback(
            user_id=shopper.user_id,
            session_id=shopper.session_id,
            product_id=payload.product_id,
            feedback=payload.feedback,
            recommendation_request_id=payload.recommendation_request_id,
            impression_id=payload.impression_id,
        )

        db.add(feedback_event)
        db.flush()

        result = {
            "feedback_id": feedback_event.feedback_id,
            "product_id": feedback_event.product_id,
            "feedback": feedback_event.feedback,
            "recommendation_request_id":
                feedback_event.recommendation_request_id,
            "impression_id": feedback_event.impression_id,
        }

        db.commit()
        return result

    except Exception:
        db.rollback()
        raise
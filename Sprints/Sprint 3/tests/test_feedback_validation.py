import pytest
from pydantic import ValidationError

from schemas import RecommendationFeedbackCreate


@pytest.mark.parametrize(
    "action",
    ["like", "dislike", "not_interested", "save_for_later"],
)
def test_supported_feedback(action):
    payload = RecommendationFeedbackCreate(
        product_id=1,
        feedback=action,
    )
    assert payload.feedback == action


def test_unknown_feedback_is_rejected():
    with pytest.raises(ValidationError):
        RecommendationFeedbackCreate(
            product_id=1,
            feedback="excellent",
        )


@pytest.mark.parametrize("product_id", [0, -1, True])
def test_invalid_product_id_is_rejected(product_id):
    with pytest.raises(ValidationError):
        RecommendationFeedbackCreate(
            product_id=product_id,
            feedback="like",
        )


def test_user_id_cannot_be_supplied():
    with pytest.raises(ValidationError):
        RecommendationFeedbackCreate(
            product_id=1,
            feedback="like",
            user_id=99,
        )


def test_empty_impression_is_rejected():
    with pytest.raises(ValidationError):
        RecommendationFeedbackCreate(
            product_id=1,
            feedback="like",
            impression_id="   ",
        )


def test_references_are_optional():
    payload = RecommendationFeedbackCreate(
        product_id=10,
        feedback="like",
    )
    assert payload.impression_id is None
    assert payload.recommendation_request_id is None
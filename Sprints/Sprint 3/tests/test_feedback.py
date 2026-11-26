import pytest
from sqlalchemy import text

from dependencies import Shopper
from schemas import RecommendationFeedbackCreate


FEEDBACK_URL = "/api/v1/me/recommendation-feedback"


@pytest.mark.parametrize(
    "feedback_value",
    ["like", "dislike", "not_interested", "save_for_later"],
)
def test_accepts_allowed_feedback_values(client, test_data, feedback_value):
    response = client.post(
        FEEDBACK_URL,
        json={
            "product_id": test_data["product_id"],
            "feedback": feedback_value,
        },
    )

    assert response.status_code == 200
    assert response.json()["feedback"] == feedback_value


def test_signed_in_feedback_is_saved_to_current_user(client, test_data, db):
    response = client.post(
        FEEDBACK_URL,
        json={
            "product_id": test_data["product_id"],
            "feedback": "like",
        },
    )

    assert response.status_code == 200

    saved_row = db.execute(
        text(
            """
            SELECT user_id, session_id
            FROM public.feedback
            WHERE feedback_id = :feedback_id
            """
        ),
        {"feedback_id": response.json()["feedback_id"]},
    ).one()

    assert saved_row.user_id == test_data["user_id"]
    assert saved_row.session_id is None


def test_guest_feedback_is_saved_to_session(guest_clients, test_data, db):
    guest, _ = guest_clients

    session_response = guest.post("/api/v1/guest-session")
    assert session_response.status_code == 200

    response = guest.post(
        FEEDBACK_URL,
        json={
            "product_id": test_data["product_id"],
            "feedback": "dislike",
        },
    )

    assert response.status_code == 200

    saved_row = db.execute(
        text(
            """
            SELECT user_id, session_id
            FROM public.feedback
            WHERE feedback_id = :feedback_id
            """
        ),
        {"feedback_id": response.json()["feedback_id"]},
    ).one()

    assert saved_row.user_id is None
    assert saved_row.session_id is not None


def test_missing_identity_returns_401_without_saving(
    guest_clients, test_data, db
):
    guest, _ = guest_clients

    response = guest.post(
        FEEDBACK_URL,
        json={
            "product_id": test_data["product_id"],
            "feedback": "like",
        },
    )

    assert response.status_code == 401

    count = db.execute(
        text(
            """
            SELECT COUNT(*)
            FROM public.feedback
            WHERE product_id = :product_id
            """
        ),
        {"product_id": test_data["product_id"]},
    ).scalar_one()

    assert count == 0


def test_invalid_feedback_returns_422_without_saving(
    client, test_data, db
):
    response = client.post(
        FEEDBACK_URL,
        json={
            "product_id": test_data["product_id"],
            "feedback": "excellent",
        },
    )

    assert response.status_code == 422

    count = db.execute(
        text(
            """
            SELECT COUNT(*)
            FROM public.feedback
            WHERE product_id = :product_id
            """
        ),
        {"product_id": test_data["product_id"]},
    ).scalar_one()

    assert count == 0


def test_missing_product_returns_404_without_saving(client, test_data, db):
    missing_product_id = db.execute(
        text(
            "SELECT COALESCE(MAX(product_id), 0) + 1 "
            "FROM public.products"
        )
    ).scalar_one()

    response = client.post(
        FEEDBACK_URL,
        json={
            "product_id": missing_product_id,
            "feedback": "like",
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Product not found"

    count = db.execute(
        text(
            """
            SELECT COUNT(*)
            FROM public.feedback
            WHERE product_id = :product_id
            """
        ),
        {"product_id": missing_product_id},
    ).scalar_one()

    assert count == 0


def test_valid_references_are_preserved(client, test_data, db):
    # Synthetic references are used only in this isolated test.
    request_id = "test-request-101"
    impression_id = "test-impression-501"

    response = client.post(
        FEEDBACK_URL,
        json={
            "product_id": test_data["product_id"],
            "feedback": "like",
            "recommendation_request_id": request_id,
            "impression_id": impression_id,
        },
    )

    assert response.status_code == 200
    assert response.json()["recommendation_request_id"] == request_id
    assert response.json()["impression_id"] == impression_id

    saved_row = db.execute(
        text(
            """
            SELECT recommendation_request_id, impression_id
            FROM public.feedback
            WHERE feedback_id = :feedback_id
            """
        ),
        {"feedback_id": response.json()["feedback_id"]},
    ).one()

    assert saved_row.recommendation_request_id == request_id
    assert saved_row.impression_id == impression_id


def test_database_failure_rolls_back_feedback(db, test_data, monkeypatch):
    from feedback_service import record_recommendation_feedback

    def fail_commit():
        raise RuntimeError("Simulated database failure")

    monkeypatch.setattr(db, "commit", fail_commit)

    with pytest.raises(RuntimeError, match="Simulated database failure"):
        record_recommendation_feedback(
            db,
            Shopper(user_id=test_data["user_id"]),
            RecommendationFeedbackCreate(
                product_id=test_data["product_id"],
                feedback="like",
            ),
        )

    count = db.execute(
        text(
            """
            SELECT COUNT(*)
            FROM public.feedback
            WHERE product_id = :product_id
            """
        ),
        {"product_id": test_data["product_id"]},
    ).scalar_one()

    assert count == 0
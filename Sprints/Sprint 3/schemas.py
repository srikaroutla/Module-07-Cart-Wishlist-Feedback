from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

#This is shares the rules for request models
class RequestSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

#This is adding an item to the cart
class AddCartItem(RequestSchema):
    product_id: int = Field(gt=0, strict=True)
    quantity: int = Field(gt=0)

#This one update the quantity for product
class UpdateCartQuantity(RequestSchema):
    quantity: int = Field(gt=0)

#This one product adds to wishlist
class AddWishlistItem(RequestSchema):
    product_id: int = Field(gt=0, strict=True)

#This submitting the feedback about the product
class RecommendationFeedbackCreate(RequestSchema):
    product_id: int = Field(gt=0, strict=True)
    feedback: Literal[
        "like",
        "dislike",
        "not_interested",
        "save_for_later",
    ]
    recommendation_request_id: str | None = Field(
        default=None,
        max_length=100,
    )
    impression_id: str | None = Field(
        default=None,
        max_length=100,
    )
# this one rejects the blank reference ID's
    @field_validator("recommendation_request_id", "impression_id")
    @classmethod
    def reject_blank_references(cls, value: str | None) -> str | None:
        if value is not None:
            value = value.strip()
            if not value:
                raise ValueError("Reference must not be blank")
        return value
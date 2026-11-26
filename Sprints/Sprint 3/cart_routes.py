from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from cart_service import (
    add_cart_item,
    create_or_get_cart,
    get_cart,
    merge_guest_cart_into_user,
    remove_cart_item,
    update_cart_quantity,
)
from database import get_db
from dependencies import Shopper, get_shopper
from schemas import AddCartItem, UpdateCartQuantity


router = APIRouter(
    prefix="/api/v1/me/cart",
    tags=["Cart"],
)


@router.post("")
def create_cart(
    db: Session = Depends(get_db),
    shopper: Shopper = Depends(get_shopper),
):
    return create_or_get_cart(db, shopper)


@router.get("")
def view_cart(
    db: Session = Depends(get_db),
    shopper: Shopper = Depends(get_shopper),
):
    return get_cart(db, shopper)


@router.post("/items")
def add_item(
    item: AddCartItem,
    db: Session = Depends(get_db),
    shopper: Shopper = Depends(get_shopper),
):
    return add_cart_item(db, shopper, item.product_id, item.quantity)


@router.patch("/items/{product_id}")
def update_item(
    product_id: int,
    item: UpdateCartQuantity,
    db: Session = Depends(get_db),
    shopper: Shopper = Depends(get_shopper),
):
    return update_cart_quantity(db, shopper, product_id, item.quantity)


@router.delete("/items/{product_id}")
def remove_item(
    product_id: int,
    db: Session = Depends(get_db),
    shopper: Shopper = Depends(get_shopper),
):
    return remove_cart_item(db, shopper, product_id)


@router.get("/shopper-check")
def shopper_check(shopper: Shopper = Depends(get_shopper)):
    return {
        "shopper_type": (
            "signed_in" if shopper.user_id is not None else "guest"
        ),
        "session_present": bool(shopper.session_id),
    }
@router.post("/merge-guest")
def merge_guest_cart(
    request: Request,
    db: Session = Depends(get_db),
    shopper: Shopper = Depends(get_shopper),
):
    if shopper.user_id is None:
        raise HTTPException(
            status_code=401,
            detail="Sign in before merging a guest cart",
        )

    session_id = request.session.get("guest_session_id")

    if not session_id:
        return {"message": "No guest session to merge"}

    result = merge_guest_cart_into_user(
        db,
        shopper.user_id,
        session_id,
    )

    request.session.pop("guest_session_id", None)
    return result
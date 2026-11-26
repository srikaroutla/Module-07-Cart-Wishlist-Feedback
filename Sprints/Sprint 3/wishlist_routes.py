from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from dependencies import Shopper, require_wishlist_user
from schemas import AddWishlistItem
from wishlist_service import (
    add_to_wishlist,
    get_wishlist,
    remove_from_wishlist,
)


router = APIRouter(
    prefix="/api/v1/me/wishlist",
    tags=["Wishlist"],
)


@router.get("")
def view_wishlist(
    db: Session = Depends(get_db),
    user_id: int = Depends(require_wishlist_user),
):
    shopper = Shopper(user_id=user_id)
    return get_wishlist(db, shopper)


@router.post("")
def add_wishlist_item(
    item: AddWishlistItem,
    db: Session = Depends(get_db),
    user_id: int = Depends(require_wishlist_user),
):
    shopper = Shopper(user_id=user_id)
    return add_to_wishlist(db, shopper, item.product_id)


@router.delete("/{product_id}")
def remove_wishlist_item(
    product_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(require_wishlist_user),
):
    shopper = Shopper(user_id=user_id)
    return remove_from_wishlist(db, shopper, product_id)
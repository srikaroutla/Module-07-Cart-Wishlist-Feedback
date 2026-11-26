from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from dependencies import Shopper
from models import Wishlist, WishlistItem


def _get_user_wishlist(db: Session, shopper: Shopper) -> Wishlist:
    if shopper.user_id is None:
        raise HTTPException(
            status_code=401,
            detail="Sign in to use your wishlist",
        )

    # Create the user's wishlist if they don't have one yet.
    # The unique constraint on user_id prevents duplicate wishlists.
    db.execute(
        pg_insert(Wishlist.__table__)
        .values(user_id=shopper.user_id)
        .on_conflict_do_nothing(
            index_elements=[Wishlist.__table__.c.user_id]
        )
    )

    wishlist = db.scalars(
        select(Wishlist).where(Wishlist.user_id == shopper.user_id)
    ).first()

    if wishlist is None:
        raise HTTPException(
            status_code=404,
            detail="Wishlist not found",
        )

    return wishlist


def get_wishlist(db: Session, shopper: Shopper):
    if shopper.user_id is None:
        raise HTTPException(
            status_code=401,
            detail="Please sign in to use your wishlist",
        )

    wishlist = db.scalars(
        select(Wishlist).where(Wishlist.user_id == shopper.user_id)
    ).first()

    if wishlist is None:
        return {
            "wishlist_id": None,
            "items": [],
        }

    items = db.scalars(
        select(WishlistItem)
        .where(WishlistItem.wishlist_id == wishlist.wishlist_id)
        .order_by(WishlistItem.wishlist_item_id)
    ).all()

    return {
        "wishlist_id": wishlist.wishlist_id,
        "items": [
            {
                "product_id": item.product_id,
                "added_at": item.added_at,
            }
            for item in items
        ],
    }
def add_to_wishlist(
    db: Session,
    shopper: Shopper,
    product_id: int,
):
    try:
        wishlist = _get_user_wishlist(db, shopper)

        product_exists = db.execute(
            text(
                "SELECT product_id FROM public.products "
                "WHERE product_id = :product_id"
            ),
            {"product_id": product_id},
        ).scalar_one_or_none()

        if product_exists is None:
            raise HTTPException(
                status_code=404,
                detail="Product not found",
            )

        # If this product is already saved, the unique constraint
        # prevents another wishlist_items row from being created.
        item_id = db.execute(
            pg_insert(WishlistItem.__table__)
            .values(
                wishlist_id=wishlist.wishlist_id,
                product_id=product_id,
            )
            .on_conflict_do_nothing(
                index_elements=[
                    WishlistItem.__table__.c.wishlist_id,
                    WishlistItem.__table__.c.product_id,
                ]
            )
            .returning(WishlistItem.__table__.c.wishlist_item_id)
        ).scalar_one_or_none()

        if item_id is not None:
            wishlist.updated_at = datetime.now(timezone.utc)
            message = "Product added to wishlist"
        else:
            message = "Product already in wishlist"

        result = {
            "wishlist_id": wishlist.wishlist_id,
            "product_id": product_id,
            "message": message,
        }

        db.commit()
        return result

    except Exception:
        db.rollback()
        raise


def remove_from_wishlist(
    db: Session,
    shopper: Shopper,
    product_id: int,
):
    try:
        wishlist = _get_user_wishlist(db, shopper)

        item = db.scalars(
            select(WishlistItem).where(
                WishlistItem.wishlist_id == wishlist.wishlist_id,
                WishlistItem.product_id == product_id,
            )
        ).first()

        if item is None:
            raise HTTPException(
                status_code=404,
                detail="Product is not in your wishlist",
            )

        db.delete(item)
        wishlist.updated_at = datetime.now(timezone.utc)

        result = {
            "message": "Product removed from wishlist",
            "wishlist_id": wishlist.wishlist_id,
            "product_id": product_id,
        }

        db.commit()
        return result

    except Exception:
        db.rollback()
        raise
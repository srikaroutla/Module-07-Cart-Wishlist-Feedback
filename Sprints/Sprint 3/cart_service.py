from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from dependencies import Shopper
from models import Cart, CartItem


def _active_cart_statement(shopper: Shopper):
    """Build a query for active carts owned by this shopper."""
    statement = select(Cart).where(Cart.status == "active")

    if shopper.user_id is not None:
        statement = statement.where(Cart.user_id == shopper.user_id)
    elif shopper.session_id is not None:
        statement = statement.where(
            Cart.user_id.is_(None),
            Cart.session_id == shopper.session_id,
        )
    else:
        raise HTTPException(
            status_code=401,
            detail="Shopper identity required",
        )

    return statement


def get_owned_active_cart(
    db: Session,
    cart_id: int,
    shopper: Shopper,
) -> Cart:
    """Find one active cart only if this shopper owns it."""
    statement = _active_cart_statement(shopper).where(
        Cart.cart_id == cart_id
    )

    cart = db.scalars(statement).first()

    if cart is None:
        raise HTTPException(
            status_code=404,
            detail="Cart not found",
        )

    return cart


def get_active_cart_for_shopper(
    db: Session,
    shopper: Shopper,
    lock: bool = False,
):
    """Find this shopper's active cart."""
    statement = _active_cart_statement(shopper)

    if lock:
        statement = statement.with_for_update()

    return db.scalars(
        statement.order_by(Cart.cart_id)
    ).first()


def create_or_get_cart(db: Session, shopper: Shopper):
    try:
        # For a signed-in shopper, lock their user row to help
        # prevent simultaneous requests from creating duplicate carts.
        if shopper.user_id is not None:
            existing_user = db.execute(
                text(
                    "SELECT user_id FROM public.users "
                    "WHERE user_id = :user_id FOR UPDATE"
                ),
                {"user_id": shopper.user_id},
            ).scalar_one_or_none()

            if existing_user is None:
                raise HTTPException(
                    status_code=404,
                    detail="User not found",
                )

        cart = get_active_cart_for_shopper(
            db,
            shopper,
            lock=True,
        )

        if cart is None:
            cart = Cart(
                user_id=shopper.user_id,
                session_id=shopper.session_id,
                status="active",
            )
            db.add(cart)
            db.flush()

        result = {
            "cart_id": cart.cart_id,
            "user_id": cart.user_id,
            "status": cart.status,
        }

        db.commit()
        return result

    except Exception:
        db.rollback()
        raise


def get_cart(db: Session, shopper: Shopper):
    cart = get_active_cart_for_shopper(db, shopper)

    if cart is None:
        raise HTTPException(
            status_code=404,
            detail="Active cart not found",
        )

    items = db.scalars(
        select(CartItem)
        .where(CartItem.cart_id == cart.cart_id)
        .order_by(CartItem.cart_item_id)
    ).all()

    return {
        "cart_id": cart.cart_id,
        "items": [
            {
                "product_id": item.product_id,
                "quantity": item.quantity,
            }
            for item in items
        ],
    }


def add_cart_item(
    db: Session,
    shopper: Shopper,
    product_id: int,
    quantity: int,
):
    try:
        if quantity <= 0:
            raise HTTPException(
                status_code=422,
                detail="Quantity must be greater than zero",
            )

        cart = get_active_cart_for_shopper(
            db,
            shopper,
            lock=True,
        )

        if cart is None:
            raise HTTPException(
                status_code=404,
                detail="Active cart not found. Create a cart first.",
            )

        product = db.execute(
            text(
                "SELECT product_id FROM public.products "
                "WHERE product_id = :product_id FOR KEY SHARE"
            ),
            {"product_id": product_id},
        ).scalar_one_or_none()

        if product is None:
            raise HTTPException(
                status_code=404,
                detail="Product not found",
            )

        item = db.scalars(
            select(CartItem).where(
                CartItem.cart_id == cart.cart_id,
                CartItem.product_id == product_id,
            )
        ).first()

        total_quantity = quantity

        if item is not None:
            total_quantity += item.quantity

        if total_quantity > 2147483647:
            raise HTTPException(
                status_code=422,
                detail="Resulting quantity is too large",
            )

        if item is None:
            item = CartItem(
                cart_id=cart.cart_id,
                product_id=product_id,
                quantity=total_quantity,
            )
            db.add(item)
        else:
            item.quantity = total_quantity

        cart.updated_at = datetime.now(timezone.utc)

        result = {
            "cart_id": cart.cart_id,
            "product_id": product_id,
            "quantity": total_quantity,
        }

        db.commit()
        return result

    except Exception:
        db.rollback()
        raise


def update_cart_quantity(
    db: Session,
    shopper: Shopper,
    product_id: int,
    quantity: int,
):
    try:
        if quantity <= 0 or quantity > 2147483647:
            raise HTTPException(
                status_code=422,
                detail="Quantity is outside the supported range",
            )

        cart = get_active_cart_for_shopper(
            db,
            shopper,
            lock=True,
        )

        if cart is None:
            raise HTTPException(
                status_code=404,
                detail="Active cart not found",
            )

        item = db.scalars(
            select(CartItem).where(
                CartItem.cart_id == cart.cart_id,
                CartItem.product_id == product_id,
            )
        ).first()

        if item is None:
            raise HTTPException(
                status_code=404,
                detail="Product is not in your cart",
            )

        item.quantity = quantity
        cart.updated_at = datetime.now(timezone.utc)

        result = {
            "cart_id": cart.cart_id,
            "product_id": product_id,
            "quantity": quantity,
        }

        db.commit()
        return result

    except Exception:
        db.rollback()
        raise


def remove_cart_item(
    db: Session,
    shopper: Shopper,
    product_id: int,
):
    try:
        cart = get_active_cart_for_shopper(
            db,
            shopper,
            lock=True,
        )

        if cart is None:
            raise HTTPException(
                status_code=404,
                detail="Active cart not found",
            )

        item = db.scalars(
            select(CartItem).where(
                CartItem.cart_id == cart.cart_id,
                CartItem.product_id == product_id,
            )
        ).first()

        if item is None:
            raise HTTPException(
                status_code=404,
                detail="Product is not in your cart",
            )

        db.delete(item)
        cart.updated_at = datetime.now(timezone.utc)

        result = {
            "message": "Product removed from cart",
            "cart_id": cart.cart_id,
            "product_id": product_id,
        }

        db.commit()
        return result

    except Exception:
        db.rollback()
        raise

def merge_guest_cart_into_user(
    db: Session,
    user_id: int,
    session_id: str,
):
    try:
        # Confirm that the signed-in user exists.
        existing_user = db.execute(
            text(
                "SELECT user_id FROM public.users "
                "WHERE user_id = :user_id FOR UPDATE"
            ),
            {"user_id": user_id},
        ).scalar_one_or_none()

        if existing_user is None:
            raise HTTPException(status_code=404, detail="User not found")

        # Find this guest's active cart using the server-issued session ID.
        guest_cart = db.scalars(
            select(Cart)
            .where(
                Cart.user_id.is_(None),
                Cart.session_id == session_id,
                Cart.status == "active",
            )
            .with_for_update()
        ).first()

        if guest_cart is None:
            return {"message": "No active guest cart to merge"}

        # Find the signed-in user's active cart.
        user_cart = db.scalars(
            select(Cart)
            .where(
                Cart.user_id == user_id,
                Cart.status == "active",
            )
            .order_by(Cart.cart_id)
            .with_for_update()
        ).first()

        # If the user has no cart, transfer the guest cart to them.
        if user_cart is None:
            guest_cart.user_id = user_id
            guest_cart.session_id = None
            guest_cart.updated_at = datetime.now(timezone.utc)

            db.commit()
            return {
                "message": "Guest cart transferred to user",
                "cart_id": guest_cart.cart_id,
            }

        # Merge guest items into the user's existing cart.
        guest_items = db.scalars(
            select(CartItem)
            .where(CartItem.cart_id == guest_cart.cart_id)
            .with_for_update()
        ).all()

        for guest_item in guest_items:
            user_item = db.scalars(
                select(CartItem)
                .where(
                    CartItem.cart_id == user_cart.cart_id,
                    CartItem.product_id == guest_item.product_id,
                )
                .with_for_update()
            ).first()

            if user_item is None:
                # This product is not in the user's cart, so move the line.
                guest_item.cart_id = user_cart.cart_id
            else:
                # This product is already there, so add the quantities.
                new_quantity = user_item.quantity + guest_item.quantity

                if new_quantity > 2147483647:
                    raise HTTPException(
                        status_code=409,
                        detail="Merged quantity is too large",
                    )

                user_item.quantity = new_quantity
                db.delete(guest_item)

        # Make the old guest cart inactive after the merge.
        guest_cart.status = "abandoned"
        guest_cart.updated_at = datetime.now(timezone.utc)
        user_cart.updated_at = datetime.now(timezone.utc)

        db.commit()
        return {
            "message": "Guest cart merged into user cart",
            "cart_id": user_cart.cart_id,
        }

    except Exception:
        db.rollback()
        raise
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import text

from cart_service import (
    add_cart_item,
    create_or_get_cart,
    get_cart,
    remove_cart_item,
    update_cart_quantity,
)
from dependencies import Shopper
from schemas import AddCartItem, UpdateCartQuantity


def test_valid_add_request():
    item = AddCartItem(product_id=1, quantity=2)

    assert item.product_id == 1
    assert item.quantity == 2


@pytest.mark.parametrize("quantity", [0, -1, -5])
def test_invalid_add_quantity(quantity):
    with pytest.raises(ValidationError):
        AddCartItem(product_id=1, quantity=quantity)


@pytest.mark.parametrize("quantity", [0, -1, -5])
def test_invalid_update_quantity(quantity):
    with pytest.raises(ValidationError):
        UpdateCartQuantity(quantity=quantity)


def test_valid_update_quantity():
    item = UpdateCartQuantity(quantity=5)

    assert item.quantity == 5


def test_missing_quantity():
    with pytest.raises(ValidationError):
        AddCartItem(product_id=1)


@pytest.mark.parametrize("product_id", [0, -1])
def test_invalid_product_id(product_id):
    with pytest.raises(ValidationError):
        AddCartItem(product_id=product_id, quantity=1)


def test_uses_separate_database(db):
    database_name = db.execute(
        text("SELECT current_database()")
    ).scalar_one()

    assert database_name == "product_recommendation_test"


def test_sample_data_exists(db, test_data):
    for user_id in [
        test_data["user_id"],
        test_data["other_user_id"],
    ]:
        saved_user_id = db.execute(
            text(
                "SELECT user_id FROM public.users "
                "WHERE user_id = :user_id"
            ),
            {"user_id": user_id},
        ).scalar_one()

        assert saved_user_id == user_id

    saved_product_id = db.execute(
        text(
            "SELECT product_id FROM public.products "
            "WHERE product_id = :product_id"
        ),
        {"product_id": test_data["product_id"]},
    ).scalar_one()

    assert saved_product_id == test_data["product_id"]


def test_complete_cart_flow(db, test_data):
    user_id = test_data["user_id"]
    product_id = test_data["product_id"]
    shopper = Shopper(user_id=user_id)

    # 1. Create a cart.
    cart = create_or_get_cart(db, shopper)

    assert cart["user_id"] == user_id
    assert cart["status"] == "active"

    cart_id = cart["cart_id"]

    # 2. Creating again returns the same cart.
    same_cart = create_or_get_cart(db, shopper)

    assert same_cart["cart_id"] == cart_id

    # 3. A new cart is empty.
    assert get_cart(db, shopper) == {
        "cart_id": cart_id,
        "items": [],
    }

    # 4. Add one product.
    added = add_cart_item(db, shopper, product_id, 1)

    assert added["quantity"] == 1

    # 5. Adding the same product again increases its quantity.
    added_again = add_cart_item(db, shopper, product_id, 1)

    assert added_again["quantity"] == 2
    assert get_cart(db, shopper)["items"] == [
        {"product_id": product_id, "quantity": 2}
    ]

    # 6. Replace the quantity with 5.
    updated = update_cart_quantity(db, shopper, product_id, 5)

    assert updated["quantity"] == 5
    assert get_cart(db, shopper)["items"] == [
        {"product_id": product_id, "quantity": 5}
    ]

    # 7. Remove the product.
    remove_cart_item(db, shopper, product_id)

    # 8. The cart still exists, but it is empty.
    assert get_cart(db, shopper) == {
        "cart_id": cart_id,
        "items": [],
    }


def test_missing_product(db, test_data):
    user_id = test_data["user_id"]
    shopper = Shopper(user_id=user_id)

    create_or_get_cart(db, shopper)

    missing_id = db.execute(
        text(
            "SELECT COALESCE(MAX(product_id), 0) + 1 "
            "FROM public.products"
        )
    ).scalar_one()

    with pytest.raises(HTTPException) as error:
        add_cart_item(db, shopper, missing_id, 1)

    assert error.value.status_code == 404
    assert get_cart(db, shopper)["items"] == []


def test_missing_cart_item(db, test_data):
    user_id = test_data["user_id"]
    product_id = test_data["product_id"]
    shopper = Shopper(user_id=user_id)

    create_or_get_cart(db, shopper)

    with pytest.raises(HTTPException) as error:
        update_cart_quantity(db, shopper, product_id, 5)

    assert error.value.status_code == 404

    with pytest.raises(HTTPException) as error:
        remove_cart_item(db, shopper, product_id)

    assert error.value.status_code == 404
    assert get_cart(db, shopper)["items"] == []


def test_cart_ownership(db, test_data):
    user_a = Shopper(user_id=test_data["user_id"])
    user_b = Shopper(user_id=test_data["other_user_id"])
    product_id = test_data["product_id"]

    cart_a = create_or_get_cart(db, user_a)
    cart_b = create_or_get_cart(db, user_b)

    assert cart_a["cart_id"] != cart_b["cart_id"]

    # Add a product to Shopper A's cart.
    add_cart_item(db, user_a, product_id, 2)

    # Shopper B sees only their own empty cart.
    assert get_cart(db, user_b)["items"] == []

    # Shopper B cannot update or remove the product from A's cart.
    with pytest.raises(HTTPException) as error:
        update_cart_quantity(db, user_b, product_id, 5)

    assert error.value.status_code == 404

    with pytest.raises(HTTPException) as error:
        remove_cart_item(db, user_b, product_id)

    assert error.value.status_code == 404

    # Shopper A's item remains unchanged.
    assert get_cart(db, user_a)["items"] == [
        {"product_id": product_id, "quantity": 2}
    ]

def test_guest_can_create_and_view_cart(guest_clients):
    guest_a, _ = guest_clients

    session_response = guest_a.post("/api/v1/guest-session")
    assert session_response.status_code == 200

    create_response = guest_a.post("/api/v1/me/cart")
    assert create_response.status_code == 200

    view_response = guest_a.get("/api/v1/me/cart")
    assert view_response.status_code == 200
    assert view_response.json()["items"] == []


def test_guest_sessions_are_isolated(guest_clients):
    guest_a, guest_b = guest_clients

    # Give each browser its own server-issued guest session.
    assert guest_a.post("/api/v1/guest-session").status_code == 200
    assert guest_b.post("/api/v1/guest-session").status_code == 200

    # Guest A creates a cart. Guest B has a different cookie.
    assert guest_a.post("/api/v1/me/cart").status_code == 200

    # Guest A can view their cart; Guest B has no cart of their own.
    assert guest_a.get("/api/v1/me/cart").status_code == 200
    assert guest_b.get("/api/v1/me/cart").status_code == 404

def test_guest_cart_transfers_to_user(db, test_data):
    from uuid import uuid4

    from fastapi import HTTPException

    from cart_service import (
        add_cart_item,
        create_or_get_cart,
        get_cart,
        merge_guest_cart_into_user,
    )
    from dependencies import Shopper

    user_id = test_data["user_id"]
    product_id = test_data["product_id"]
    session_id = f"test-guest-{uuid4().hex}"

    guest = Shopper(session_id=session_id)
    signed_in_user = Shopper(user_id=user_id)

    # Create the guest's cart and add an item.
    create_or_get_cart(db, guest)
    add_cart_item(db, guest, product_id, 2)

    # Sign in by passing the authenticated user's ID to the service.
    result = merge_guest_cart_into_user(db, user_id, session_id)

    assert result["message"] == "Guest cart transferred to user"
    assert get_cart(db, signed_in_user)["items"] == [
        {"product_id": product_id, "quantity": 2}
    ]

    # The old guest identity can no longer access the transferred cart.
    with pytest.raises(HTTPException) as error:
        get_cart(db, guest)

    assert error.value.status_code == 404

    # Retrying the merge must not add the quantity again.
    merge_guest_cart_into_user(db, user_id, session_id)

    assert get_cart(db, signed_in_user)["items"] == [
        {"product_id": product_id, "quantity": 2}
    ]

def test_merge_combines_same_product_once(db, test_data):
    from uuid import uuid4

    from cart_service import (
        add_cart_item,
        create_or_get_cart,
        get_cart,
        merge_guest_cart_into_user,
    )
    from dependencies import Shopper

    user_id = test_data["user_id"]
    product_id = test_data["product_id"]
    session_id = f"test-guest-{uuid4().hex}"

    signed_in_user = Shopper(user_id=user_id)
    guest = Shopper(session_id=session_id)

    user_cart = create_or_get_cart(db, signed_in_user)
    create_or_get_cart(db, guest)

    add_cart_item(db, signed_in_user, product_id, 2)
    add_cart_item(db, guest, product_id, 3)

    merge_guest_cart_into_user(db, user_id, session_id)

    # The quantities should combine once: 2 + 3 = 5.
    assert get_cart(db, signed_in_user) == {
        "cart_id": user_cart["cart_id"],
        "items": [{"product_id": product_id, "quantity": 5}],
    }

    # Retrying the merge must not increase the quantity again.
    merge_guest_cart_into_user(db, user_id, session_id)

    assert get_cart(db, signed_in_user)["items"] == [
        {"product_id": product_id, "quantity": 5}
    ]

def test_merge_keeps_different_products(db, test_data):
    from uuid import uuid4

    from sqlalchemy import text

    from cart_service import (
        add_cart_item,
        create_or_get_cart,
        get_cart,
        merge_guest_cart_into_user,
    )
    from dependencies import Shopper

    user_id = test_data["user_id"]
    user_product_id = test_data["product_id"]
    session_id = f"test-guest-{uuid4().hex}"

    # Create a second test product for the guest cart.
    guest_product_id = db.execute(
        text(
            """
            INSERT INTO public.products (
                product_name, price, stock_quantity
            )
            VALUES (:name, :price, :stock)
            RETURNING product_id
            """
        ),
        {
            "name": f"Guest test product {uuid4().hex}",
            "price": 200,
            "stock": 10,
        },
    ).scalar_one()

    signed_in_user = Shopper(user_id=user_id)
    guest = Shopper(session_id=session_id)

    create_or_get_cart(db, signed_in_user)
    create_or_get_cart(db, guest)

    add_cart_item(db, signed_in_user, user_product_id, 1)
    add_cart_item(db, guest, guest_product_id, 2)

    merge_guest_cart_into_user(db, user_id, session_id)

    items = get_cart(db, signed_in_user)["items"]
    quantities = {item["product_id"]: item["quantity"] for item in items}

    assert quantities == {
        user_product_id: 1,
        guest_product_id: 2,
    }

def test_merge_quantity_limit_keeps_both_carts_unchanged(db, test_data):
    from uuid import uuid4

    from fastapi import HTTPException

    from cart_service import (
        add_cart_item,
        create_or_get_cart,
        get_cart,
        merge_guest_cart_into_user,
    )
    from dependencies import Shopper

    user_id = test_data["user_id"]
    product_id = test_data["product_id"]
    session_id = f"test-guest-{uuid4().hex}"

    signed_in_user = Shopper(user_id=user_id)
    guest = Shopper(session_id=session_id)

    create_or_get_cart(db, signed_in_user)
    create_or_get_cart(db, guest)

    # Their combined quantity would exceed the database integer limit.
    add_cart_item(db, signed_in_user, product_id, 2147483647)
    add_cart_item(db, guest, product_id, 1)

    with pytest.raises(HTTPException) as error:
        merge_guest_cart_into_user(db, user_id, session_id)

    assert error.value.status_code == 409

    # The failed merge must leave both carts unchanged.
    assert get_cart(db, signed_in_user)["items"] == [
        {"product_id": product_id, "quantity": 2147483647}
    ]
    assert get_cart(db, guest)["items"] == [
        {"product_id": product_id, "quantity": 1}
    ]

def test_guest_without_session_cannot_access_cart(guest_clients):
    _, guest_b = guest_clients

    response = guest_b.get("/api/v1/me/cart")

    assert response.status_code == 401
    assert response.json()["detail"] == (
        "Guest session is missing. Create one first."
    )

def test_old_guest_cookie_cannot_access_cart_after_merge(
    merge_client,
    test_data,
):
    from fastapi.testclient import TestClient

    from main import app

    client, identity = merge_client
    product_id = test_data["product_id"]

    # Start as a guest and create a guest cart.
    assert client.post("/api/v1/guest-session").status_code == 200
    assert client.post("/api/v1/me/cart").status_code == 200
    assert client.post(
        "/api/v1/me/cart/items",
        json={"product_id": product_id, "quantity": 2},
    ).status_code == 200

    # Save the guest cookie to simulate another browser reusing it later.
    old_cookie = client.cookies.get("shopper_session")
    assert old_cookie is not None

    # Switch the dependency override to a signed-in test user and merge.
    identity["user_id"] = test_data["user_id"]
    merge_response = client.post("/api/v1/me/cart/merge-guest")

    assert merge_response.status_code == 200

    # Use the saved guest cookie without the signed-in identity.
    identity["user_id"] = None

    with TestClient(app) as old_guest_client:
        old_guest_client.cookies.set("shopper_session", old_cookie)

        response = old_guest_client.get("/api/v1/me/cart")

    assert response.status_code == 404

def test_expired_guest_cookie_cannot_access_old_cart(guest_clients):
    import json
    import os
    import time
    from base64 import b64decode, b64encode

    from fastapi.testclient import TestClient
    from itsdangerous import TimestampSigner

    from main import app

    guest_a, _ = guest_clients

    # Create a guest session and cart.
    assert guest_a.post("/api/v1/guest-session").status_code == 200
    assert guest_a.post("/api/v1/me/cart").status_code == 200

    # Read the session ID from the signed cookie.
    valid_cookie = guest_a.cookies.get("shopper_session")
    assert valid_cookie is not None

    signer = TimestampSigner(os.environ["SESSION_SECRET"])
    signed_payload = signer.unsign(valid_cookie)
    session_data = json.loads(b64decode(signed_payload))
    session_id = session_data["guest_session_id"]

    # Create a correctly signed cookie with an old timestamp.
    class OldTimestampSigner(TimestampSigner):
        def get_timestamp(self):
            return int(time.time()) - (15 * 24 * 60 * 60)

    old_payload = b64encode(
        json.dumps({"guest_session_id": session_id}).encode("utf-8")
    )
    expired_cookie = OldTimestampSigner(
        os.environ["SESSION_SECRET"]
    ).sign(old_payload).decode("utf-8")

    # The expired cookie must not grant access to the old cart.
    with TestClient(app) as expired_client:
        expired_client.cookies.set("shopper_session", expired_cookie)
        response = expired_client.get("/api/v1/me/cart")

    assert response.status_code == 401
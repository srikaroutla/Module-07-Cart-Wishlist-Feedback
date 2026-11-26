def test_view_empty_wishlist(client):
    response = client.get("/api/v1/me/wishlist")

    assert response.status_code == 200
    assert response.json()["items"] == []


def test_add_product_to_wishlist(client, test_data):
    product_id = test_data["product_id"]

    response = client.post(
        "/api/v1/me/wishlist",
        json={"product_id": product_id},
    )

    assert response.status_code == 200
    assert response.json()["product_id"] == product_id

    wishlist = client.get("/api/v1/me/wishlist")

    assert wishlist.status_code == 200
    assert [
        item["product_id"] for item in wishlist.json()["items"]
    ] == [product_id]


def test_duplicate_product_is_not_added_twice(client, test_data):
    product_id = test_data["product_id"]
    url = "/api/v1/me/wishlist"

    first = client.post(url, json={"product_id": product_id})
    second = client.post(url, json={"product_id": product_id})

    assert first.status_code == 200
    assert first.json()["message"] == "Product added to wishlist"
    assert second.status_code == 200
    assert second.json()["message"] == "Product already in wishlist"

    wishlist = client.get("/api/v1/me/wishlist")
    product_ids = [
        item["product_id"] for item in wishlist.json()["items"]
    ]

    assert product_ids.count(product_id) == 1


def test_remove_product_from_wishlist(client, test_data):
    product_id = test_data["product_id"]

    add_response = client.post(
        "/api/v1/me/wishlist",
        json={"product_id": product_id},
    )
    assert add_response.status_code == 200

    response = client.delete(
        f"/api/v1/me/wishlist/{product_id}"
    )

    assert response.status_code == 200
    assert response.json()["message"] == "Product removed from wishlist"

    wishlist = client.get("/api/v1/me/wishlist")

    assert wishlist.status_code == 200
    assert wishlist.json()["items"] == []


def test_cannot_add_product_that_does_not_exist(client, db):
    from sqlalchemy import text

    missing_product_id = db.execute(
        text(
            "SELECT COALESCE(MAX(product_id), 0) + 1 "
            "FROM public.products"
        )
    ).scalar_one()

    response = client.post(
        "/api/v1/me/wishlist",
        json={"product_id": missing_product_id},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Product not found"


def test_guest_must_sign_in_to_use_wishlist(guest_clients):
    guest, _ = guest_clients

    session_response = guest.post("/api/v1/guest-session")
    assert session_response.status_code == 200

    response = guest.get("/api/v1/me/wishlist")

    assert response.status_code == 401
    assert response.json()["detail"] == (
        "Please sign in to use your wishlist"
    )
def test_remove_product_not_in_wishlist_returns_404(client, test_data):
    product_id = test_data["product_id"]

    response = client.delete(
        f"/api/v1/me/wishlist/{product_id}"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Product is not in your wishlist"
    )

    wishlist = client.get("/api/v1/me/wishlist")
    assert wishlist.status_code == 200
    assert wishlist.json()["items"] == []

def test_user_b_cannot_see_or_remove_user_a_item(
    multi_user_client,
    test_data,
):
    client, identity = multi_user_client
    user_a_id = test_data["user_id"]
    user_b_id = test_data["other_user_id"]
    product_id = test_data["product_id"]

    # User A saves the product.
    identity["user_id"] = user_a_id
    add_response = client.post(
        "/api/v1/me/wishlist",
        json={"product_id": product_id},
    )
    assert add_response.status_code == 200

    # User B sees no items and cannot remove A's product.
    identity["user_id"] = user_b_id
    user_b_wishlist = client.get("/api/v1/me/wishlist")
    assert user_b_wishlist.status_code == 200
    assert user_b_wishlist.json()["items"] == []

    remove_response = client.delete(
        f"/api/v1/me/wishlist/{product_id}"
    )
    assert remove_response.status_code == 404

    # User A's item is still there.
    identity["user_id"] = user_a_id
    user_a_wishlist = client.get("/api/v1/me/wishlist")
    assert user_a_wishlist.status_code == 200
    assert [
        item["product_id"]
        for item in user_a_wishlist.json()["items"]
    ] == [product_id]

def test_simultaneous_adds_leave_one_wishlist_item(db):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from uuid import uuid4

    from sqlalchemy import text

    from database import SessionLocal
    from dependencies import Shopper
    from wishlist_service import add_to_wishlist

    unique_value = uuid4().hex

    # Commit temporary rows so both worker sessions can see them.
    with SessionLocal.begin() as setup_db:
        user_id = setup_db.execute(
            text(
                """
                INSERT INTO public.users (username, email)
                VALUES (:username, :email)
                RETURNING user_id
                """
            ),
            {
                "username": f"Concurrent shopper {unique_value}",
                "email": f"concurrent-{unique_value}@example.com",
            },
        ).scalar_one()

        product_id = setup_db.execute(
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
                "name": f"Concurrent product {unique_value}",
                "price": 100,
                "stock": 10,
            },
        ).scalar_one()

    barrier = Barrier(2)

    def add_product():
        barrier.wait()

        with SessionLocal() as worker_db:
            return add_to_wishlist(
                worker_db,
                Shopper(user_id=user_id),
                product_id,
            )

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(add_product),
                executor.submit(add_product),
            ]
            results = [future.result(timeout=30) for future in futures]

        with SessionLocal() as check_db:
            item_count = check_db.execute(
                text(
                    """
                    SELECT COUNT(*)
                    FROM public.wishlist_items wi
                    JOIN public.wishlists w
                      ON w.wishlist_id = wi.wishlist_id
                    WHERE w.user_id = :user_id
                      AND wi.product_id = :product_id
                    """
                ),
                {"user_id": user_id, "product_id": product_id},
            ).scalar_one()

        assert item_count == 1
        assert sorted(result["message"] for result in results) == sorted(
            [
                "Product added to wishlist",
                "Product already in wishlist",
            ]
        )

    finally:
        # Remove only the temporary rows created by this test.
        with SessionLocal.begin() as cleanup_db:
            cleanup_db.execute(
                text(
                    "DELETE FROM public.wishlists "
                    "WHERE user_id = :user_id"
                ),
                {"user_id": user_id},
            )
            cleanup_db.execute(
                text(
                    "DELETE FROM public.products "
                    "WHERE product_id = :product_id"
                ),
                {"product_id": product_id},
            )
            cleanup_db.execute(
                text(
                    "DELETE FROM public.users "
                    "WHERE user_id = :user_id"
                ),
                {"user_id": user_id},
            )
BASE = "/api/v1/me/cart"


def test_api_complete_flow(client, test_data):
    product_id = test_data["product_id"]

    # Create a cart.
    response = client.post(BASE)
    assert response.status_code == 200
    cart_id = response.json()["cart_id"]

    # Creating again returns the same cart.
    response = client.post(BASE)
    assert response.status_code == 200
    assert response.json()["cart_id"] == cart_id

    # Retrieve the empty cart.
    response = client.get(BASE)
    assert response.status_code == 200
    assert response.json() == {
        "cart_id": cart_id,
        "items": [],
    }

    # Add a product.
    response = client.post(
        f"{BASE}/items",
        json={"product_id": product_id, "quantity": 1},
    )
    assert response.status_code == 200
    assert response.json()["quantity"] == 1

    # Add it again: increase quantity without a duplicate row.
    response = client.post(
        f"{BASE}/items",
        json={"product_id": product_id, "quantity": 1},
    )
    assert response.status_code == 200
    assert response.json()["quantity"] == 2

    response = client.get(BASE)
    assert response.status_code == 200
    assert response.json()["items"] == [
        {"product_id": product_id, "quantity": 2}
    ]

    # Replace quantity with 5.
    response = client.patch(
        f"{BASE}/items/{product_id}",
        json={"quantity": 5},
    )
    assert response.status_code == 200
    assert response.json()["quantity"] == 5

    # Invalid quantity must not change saved data.
    response = client.patch(
        f"{BASE}/items/{product_id}",
        json={"quantity": -1},
    )
    assert response.status_code == 422

    response = client.get(BASE)
    assert response.status_code == 200
    assert response.json()["items"] == [
        {"product_id": product_id, "quantity": 5}
    ]

    # Remove the product.
    response = client.delete(f"{BASE}/items/{product_id}")
    assert response.status_code == 200

    # The cart remains, but is empty.
    response = client.get(BASE)
    assert response.status_code == 200
    assert response.json() == {
        "cart_id": cart_id,
        "items": [],
    }

    # Removing it again returns 404.
    response = client.delete(f"{BASE}/items/{product_id}")
    assert response.status_code == 404


def test_api_missing_cart(client):
    response = client.get(BASE)

    assert response.status_code == 404
    assert response.json()["detail"] == "Active cart not found"
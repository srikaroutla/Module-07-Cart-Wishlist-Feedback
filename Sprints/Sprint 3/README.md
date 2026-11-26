AI Product Recommendation System — Sprint 3 Review

Project module

Module 07: Cart, Wishlist, and Shopper Feedback

This README summarizes the work planned and completed through Sprint 3. The module uses FastAPI and PostgreSQL. Payment processing is outside this module's scope.

Sprint summary

Sprint 1 — Shopper state requirements

Defined the cart and wishlist user journeys for guests and signed-in shoppers.

Identified quantity and feedback rules.

Kept payment processing outside the module scope.

Sprint 2 — Schema and API contracts

Designed the database tables and relationships for carts, cart items, wishlists, wishlist items, and feedback.

Defined API request fields, validation rules, unique constraints, and shopper ownership rules.

The existing users and products tables are referenced by this module.

Sprint 3 — Cart foundation

Implemented cart creation or retrieval.

Implemented adding a product to a cart.

Implemented updating an item's quantity and removing an item.

Included cart API routes, service logic, and cart tests where available.

Cart API endpoints

Method

Endpoint

Purpose

GET

/api/v1/me/cart

View the current shopper's cart

POST

/api/v1/me/cart

Create or retrieve the current shopper's cart

POST

/api/v1/me/cart/items

Add a product to the cart

PATCH

/api/v1/me/cart/items/{product_id}

Change a product's quantity

DELETE

/api/v1/me/cart/items/{product_id}

Remove a product from the cart

Use the endpoint paths in the current cart_routes.py if they differ from this list.

Main files

main.py — creates the FastAPI application and registers routers.

database.py — connects the application to PostgreSQL and provides database sessions.

models.py — maps database tables for use in Python.

schemas.py — validates API request data.

cart_routes.py — defines cart endpoints.

cart_service.py — contains cart operations and business rules.

tests/test_cart.py — cart test cases, if included in this review package.

Other supporting files, such as dependencies.py or auth.py, may be needed by the current cart code and should be included when imported by these files.

Local setup

Install the packages listed in requirements.txt (if included):

pip install -r requirements.txt

Configure the PostgreSQL connection in a local .env file using the variable names expected by database.py. Do not put passwords or the .env file in the review ZIP.

Start the FastAPI application from the folder containing main.py:

python -m uvicorn main:app --reload

Open http://127.0.0.1:8000/docs to view the API in Swagger UI.

If the test file is included, the command to run it is:

python -m pytest tests/test_cart.py

Record the actual test result separately; this README does not claim that tests have been run or passed.

Review note

The review is focused on Sprint 3 cart functionality. If the submitted files are from the current project, they may also contain ownership, authentication, wishlist, or feedback changes added in later sprints. Those later additions should not be described as Sprint 3 work.
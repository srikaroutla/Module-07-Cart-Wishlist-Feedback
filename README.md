# Module 07 — Cart, Wishlist and Shopper Feedback

Module 07 provides three shopper features for the AI-Based Product Recommendation System. A guest can build a cart before registering, a signed-in shopper can keep a wishlist, and either shopper can record feedback on a recommended product. This README covers Sprints 1–6. Payment processing is outside the module scope.

## Sprint coverage

| Sprint | Focus | Work covered |
| --- | --- | --- |
| 1 | Shopper requirements | Defined guest and signed-in journeys, cart merge rules, quantity rules and feedback choices. |
| 2 | Database schema and API contracts | Designed cart, wishlist and feedback tables, their relationships, ownership rules and request validation. |
| 3 | Cart foundation | Created and retrieved active carts, added products, changed quantities and removed items. |
| 4 | Ownership and guest sessions | Identified guests by session and accounts by user ID. Added ownership checks and the guest-to-user cart merge. |
| 5 | Wishlist foundation | Added account-only wishlist operations, catalogue validation and duplicate handling. |
| 6 | Feedback capture | Recorded four feedback actions against a product, with optional recommendation request and impression IDs. Documented the event mapping. |

## Run locally on Windows

1. Open PowerShell in the repository root. For the Module07 layout, the application files are in `Sprints\Sprint 3`. If your Sprint 6 copy is in another folder, use the folder containing `main.py` and all three feature routers.

   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install fastapi uvicorn sqlalchemy "psycopg[binary]" python-dotenv itsdangerous PyJWT "pwdlib[argon2]" python-multipart pytest httpx
   Set-Location ".\Sprints\Sprint 3"
   ```

2. In pgAdmin, create or select the PostgreSQL database `product_recommendation`. For a fresh database, apply the project's Sprint 2 schema and any later schema updates through Sprint 6. SQLAlchemy maps existing tables at startup. Check that the `public` schema contains `users`, `products`, `carts`, `cart_items`, `wishlists`, `wishlist_items` and `feedback`. The sign-in flow requires `users.password_hash`. Feedback requires the context columns `recommendation_request_id` and `impression_id`.

3. Create a local `.env` beside `main.py`. Replace the example settings with your PostgreSQL credentials and two independently generated secrets. Run `python -c "import secrets; print(secrets.token_urlsafe(32))"` twice to generate them. Keep this file out of Git.

   ```dotenv
   DB_HOST=localhost
   DB_PORT=5433
   DB_NAME=product_recommendation
   DB_USER=your_postgres_user
   DB_PASSWORD=your_postgres_password
   SESSION_SECRET=replace_with_first_generated_secret
   JWT_SECRET_KEY=replace_with_second_generated_secret
   ```

4. If your catalogue is empty and your copy includes the sample CSV and importer, run `python import_products.py`. In pgAdmin, run `SELECT product_id FROM public.products ORDER BY product_id LIMIT 5;` and keep one returned ID for the demo.

5. From the folder containing `main.py`, start the server.

   ```powershell
   python -m uvicorn main:app --reload
   ```

   Open [Swagger UI](http://127.0.0.1:8000/docs). To verify database access, execute `GET /db-check` and look for `PostgreSQL connected successfully`.

## API reference

All paths in this table start with `/api/v1`. A guest uses the browser's signed session cookie. A signed-in shopper uses a bearer token.

| Method and path | What it does | Access |
| --- | --- | --- |
| POST `/guest-session` | Starts or reuses the browser's guest session | Public |
| POST `/auth/register` | Creates an account using username, email and password | Public |
| POST `/auth/login` | Exchanges a username and password for a token | Public |
| POST / GET `/me/cart` | Creates or reuses the active cart / reads it | Guest or account |
| POST `/me/cart/items` | Adds a product, increasing its quantity if already present | Guest or account |
| PATCH / DELETE `/me/cart/items/{product_id}` | Sets the quantity / removes the item | Guest or account |
| GET `/me/cart/shopper-check` | Shows which shopper identity the request uses | Guest or account |
| POST `/me/cart/merge-guest` | Merges the current browser's guest cart into the account | Account |
| GET / POST `/me/wishlist` | Lists saved items / saves a product once | Account |
| DELETE `/me/wishlist/{product_id}` | Removes a saved product | Account |
| POST `/me/recommendation-feedback` | Records feedback about a recommended product | Guest or account |

## Review walkthrough in Swagger

Open a private browser window for a fresh guest session. For each operation, expand the endpoint, select **Try it out**, enter the values and select **Execute**. In the examples below, replace product ID `1` with an ID from your database.

1. **Create a guest cart.** Execute `POST /api/v1/guest-session`, then `POST /api/v1/me/cart`. Read it with `GET /api/v1/me/cart`. Seeing a cart ID before login is expected. The session cookie identifies the guest, and refreshing Swagger in the same browser keeps that cookie.
2. **Check quantity handling.** Send `{"product_id":1,"quantity":2}` to the cart's add-item endpoint twice. Read the cart and check for one line with quantity 4. Use PATCH with product ID `1` in the path and `{"quantity":3}` in the body. The new quantity should be 3. Keep this item for the merge.
3. **Check the guest wishlist rule.** Execute `GET /api/v1/me/wishlist` while still a guest. Expect HTTP 401.
4. **Sign in and merge.** Register a new username, email and password of at least eight characters. In Swagger, click **Authorize** and enter that username and password. In the same browser, execute `POST /api/v1/me/cart/merge-guest`, then read the cart. If the account already had the same product, the quantities are added. Use the cart DELETE endpoint to remove the product and read the cart again to confirm.
5. **Test the wishlist.** POST `{"product_id":1}` to the wishlist twice, then GET the wishlist. The product should appear once. DELETE it by product ID and GET again to verify removal.
6. **Capture feedback.** Execute `POST /api/v1/me/recommendation-feedback` with the example below. Omit the two optional references when the recommendation context is unavailable. To test validation, change the feedback value to `maybe` and execute again. Expect HTTP 422.

   ```json
   {
     "product_id": 1,
     "feedback": "like",
     "recommendation_request_id": "demo-request-001",
     "impression_id": "demo-impression-001"
   }
   ```

## Sprint 6 feedback mapping

The request ID identifies the recommendation request. The impression ID identifies the display of that recommendation. Sprint 6 stores these references alongside the shopper action. The event names below document the mapping for downstream integration.

| Stored feedback | Event name |
| --- | --- |
| `like` | `recommendation_liked` |
| `dislike` | `recommendation_disliked` |
| `not_interested` | `recommendation_not_interested` |
| `save_for_later` | `recommendation_saved_for_later` |

## Where the logic lives

| Files | Responsibility |
| --- | --- |
| `main.py`, `database.py`, `models.py` | Register the routers, configure browser sessions, open database sessions and map PostgreSQL tables. |
| `auth.py`, `auth_routes.py`, `dependencies.py` | Register and authenticate accounts, resolve the current shopper and enforce signed-in access. |
| `schemas.py` | Validate positive quantities, product IDs, feedback choices and optional references. |
| `cart_routes.py`, `wishlist_routes.py`, `feedback_routes.py` | Accept HTTP requests and pass validated inputs and shopper identity to the services. |
| `cart_service.py`, `wishlist_service.py`, `feedback_service.py` | Apply ownership and product rules, update cart quantities, prevent duplicate wishlist entries and store feedback. |

## Run the tests

Use a dedicated PostgreSQL test database with the project's schema and test configuration. From the application folder containing `tests`, run:

```powershell
python -m pytest -q
```

For a sprint review, record the pass/fail summary from your run alongside the Swagger walkthrough results.

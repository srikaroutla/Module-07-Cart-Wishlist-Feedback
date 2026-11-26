from auth_routes import router as auth_router
import os
import secrets
from feedback_routes import router as feedback_router
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Request
from sqlalchemy import text
from sqlalchemy.orm import Session
from starlette.middleware.sessions import SessionMiddleware
from cart_routes import router as cart_router
from database import get_db
from schemas import AddCartItem
from wishlist_routes import router as wishlist_router


load_dotenv()

app = FastAPI(title="Cart,Wishlist and Feedback API")
app.include_router(auth_router)
app.include_router(cart_router)
app.include_router(wishlist_router)
app.include_router(feedback_router)


app.add_middleware(
    SessionMiddleware,
    secret_key=os.environ["SESSION_SECRET"],
    session_cookie="shopper_session",
    same_site="lax",
    https_only=False,  # Local development only
)




@app.post("/api/v1/guest-session")
def create_guest_session(request: Request):
    if "guest_session_id" not in request.session:
        request.session["guest_session_id"] = secrets.token_urlsafe(32)

    return {"message": "Guest session is ready"}


@app.get("/")
def home():
    return {"message": "Cart API is running"}


@app.get("/db-check")
def check_database(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"message": "PostgreSQL connected successfully"}


@app.post("/validation-check")
def check_validation(item: AddCartItem):
    return {
        "message": "Request is valid",
        "product_id": item.product_id,
        "quantity": item.quantity,
    }
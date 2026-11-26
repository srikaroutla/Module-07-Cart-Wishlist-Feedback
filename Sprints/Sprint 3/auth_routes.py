from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from auth import create_access_token, hash_password, verify_password
from database import get_db


router = APIRouter(
    prefix="/api/v1/auth",
    tags=["Authentication"],
)


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(
    new_user: RegisterRequest,
    db: Session = Depends(get_db),
):
    username = new_user.username.strip()
    email = new_user.email.strip().lower()

    if "@" not in email:
        raise HTTPException(status_code=422, detail="Enter a valid email")

    existing_user = db.execute(
        text(
            "SELECT user_id FROM public.users "
            "WHERE username = :username OR email = :email"
        ),
        {"username": username, "email": email},
    ).scalar_one_or_none()

    if existing_user is not None:
        raise HTTPException(
            status_code=409,
            detail="Username or email already exists",
        )

    try:
        user_id = db.execute(
            text(
                "INSERT INTO public.users (username, email, password_hash) "
                "VALUES (:username, :email, :password_hash) "
                "RETURNING user_id"
            ),
            {
                "username": username,
                "email": email,
                "password_hash": hash_password(new_user.password),
            },
        ).scalar_one()

        db.commit()
        return {"user_id": user_id, "username": username}

    except Exception:
        db.rollback()
        raise


@router.post("/login")
def login(
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    user = db.execute(
        text(
            "SELECT user_id, password_hash FROM public.users "
            "WHERE username = :username"
        ),
        {"username": form.username},
    ).mappings().first()

    if (
        user is None
        or not user["password_hash"]
        or not verify_password(form.password, user["password_hash"])
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return {
        "access_token": create_access_token(user["user_id"]),
        "token_type": "bearer",
    }
import os
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash
from sqlalchemy import text
from sqlalchemy.orm import Session

from database import get_db


load_dotenv()

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
)

if not JWT_SECRET_KEY:
    raise RuntimeError("JWT_SECRET_KEY is missing from the .env file")


password_hasher = PasswordHash.recommended()

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/v1/auth/login",
    auto_error=False,
)


def hash_password(password: str) -> str:
    """Return a secure hash of the password."""
    return password_hasher.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    """Check a password against its stored hash."""
    return password_hasher.verify(password, stored_hash)


def create_access_token(user_id: int) -> str:
    """Create a signed JWT that expires after the configured time."""
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": str(user_id),
        "exp": expires_at,
    }

    return jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )


def _decode_user_id(token: str, db: Session) -> int:
    """Validate a JWT and confirm its user still exists."""
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM],
        )

        subject = payload.get("sub")
        if subject is None:
            raise credentials_error

        user_id = int(subject)

    except (InvalidTokenError, ValueError, TypeError):
        raise credentials_error

    existing_user = db.execute(
        text(
            "SELECT user_id FROM public.users "
            "WHERE user_id = :user_id"
        ),
        {"user_id": user_id},
    ).scalar_one_or_none()

    if existing_user is None:
        raise credentials_error

    return user_id


def get_optional_current_user_id(
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> int | None:
    """Return the signed-in user's ID, or None if no token was sent."""
    if token is None:
        return None

    return _decode_user_id(token, db)


def get_current_user_id(
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> int:
    """Require a valid token and return the signed-in user's ID."""
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if token is None:
        raise credentials_error

    return _decode_user_id(token, db)
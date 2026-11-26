from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request

from auth import get_optional_current_user_id


@dataclass(frozen=True)
class Shopper:
    user_id: int | None = None
    session_id: str | None = None


def get_guest_shopper(request: Request) -> Shopper:
    session_id = request.session.get("guest_session_id")

    if not session_id:
        raise HTTPException(
            status_code=401,
            detail="Guest session is missing. Create one first.",
        )

    return Shopper(session_id=session_id)


def get_shopper(
    request: Request,
    user_id: int | None = Depends(get_optional_current_user_id),
) -> Shopper:
    if user_id is not None:
        return Shopper(user_id=user_id)

    return get_guest_shopper(request)

def require_wishlist_user(
    shopper: Shopper = Depends(get_shopper),
) -> int:
    if shopper.user_id is None:
        raise HTTPException(
            status_code=401,
            detail="Please sign in to use your wishlist",
        )

    return shopper.user_id
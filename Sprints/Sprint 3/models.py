from sqlalchemy import Table
from sqlalchemy.orm import DeclarativeBase
from database import engine


class Base(DeclarativeBase):
    pass


class Cart(Base):
    __table__ = Table(
        "carts",
        Base.metadata,
        schema="public",
        autoload_with=engine,
    )


class CartItem(Base):
    __table__ = Table(
        "cart_items",
        Base.metadata,
        schema="public",
        autoload_with=engine,
    )


class Wishlist(Base):
    __table__ = Table(
        "wishlists",
        Base.metadata,
        schema="public",
        autoload_with=engine,
        extend_existing=True,
    )


class WishlistItem(Base):
    __table__ = Table(
        "wishlist_items",
        Base.metadata,
        schema="public",
        autoload_with=engine,
        extend_existing=True,
    )


class Product(Base):
    __table__ = Table(
        "products",
        Base.metadata,
        schema="public",
        autoload_with=engine,
        extend_existing=True,
    )


class Feedback(Base):
    __table__ = Table(
        "feedback",
        Base.metadata,
        schema="public",
        autoload_with=engine,
        extend_existing=True,
    )


# Check the mappings when this file is run directly
if __name__ == "__main__":
    print("Cart columns:", list(Cart.__table__.columns.keys()))
    print("CartItem columns:", list(CartItem.__table__.columns.keys()))
    print("Wishlist columns:", list(Wishlist.__table__.columns.keys()))
    print("WishlistItem columns:", list(WishlistItem.__table__.columns.keys()))
    print("Product columns:", list(Product.__table__.columns.keys()))
    print("Feedback columns:", list(Feedback.__table__.columns.keys()))
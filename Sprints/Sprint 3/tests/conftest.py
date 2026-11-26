from uuid import uuid4
import os
import sys
from pathlib import Path

import pytest
from dotenv import dotenv_values
from sqlalchemy import text
from sqlalchemy.orm import Session


# Find Sprint 3/.env.test
project_folder = Path(__file__).resolve().parent.parent
test_env = project_folder / ".env.test"

if not test_env.is_file():
    raise RuntimeError("Missing .env.test in the Sprint 3 folder")

settings = dotenv_values(test_env)

required_settings = [
    "DB_HOST",
    "DB_PORT",
    "DB_NAME",
    "DB_USER",
    "DB_PASSWORD",
]

for name in required_settings:
    if not settings.get(name):
        raise RuntimeError(f"Missing {name} in .env.test")

if settings["DB_NAME"] != "product_recommendation_test":
    raise RuntimeError("Tests must use product_recommendation_test")

# Load test database settings before importing database.py or models.py.
if "database" in sys.modules or "models" in sys.modules:
    raise RuntimeError(
        "Database modules were imported too early. "
        "Run pytest in a fresh terminal process."
    )

for name in required_settings:
    os.environ[name] = settings[name]

from database import engine


if engine.url.database != "product_recommendation_test":
    raise RuntimeError("The engine is not configured for the test database")


@pytest.fixture
def db():
    with engine.connect() as connection:
        transaction = connection.begin()

        actual_database = connection.execute(
            text("SELECT current_database()")
        ).scalar_one()

        if actual_database != "product_recommendation_test":
            transaction.rollback()
            raise RuntimeError("Connected to the wrong database")

        session = Session(
            bind=connection,
            join_transaction_mode="create_savepoint",
        )

        try:
            yield session
        finally:
            session.close()
            transaction.rollback()


@pytest.fixture
def test_data(db):
    unique_value = uuid4().hex
    user_ids = []

    for number in [1, 2]:
        user_id = db.execute(
            text(
                """
                INSERT INTO public.users (username, email)
                VALUES (:username, :email)
                RETURNING user_id
                """
            ),
            {
                "username": f"Test shopper {number}",
                "email": f"shopper{number}_{unique_value}@example.com",
            },
        ).scalar_one()

        user_ids.append(user_id)

    product_id = db.execute(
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
            "name": "Test product",
            "price": 100,
            "stock": 20,
        },
    ).scalar_one()

    # Keep the outer test transaction open. It will be rolled back
    # when the db fixture finishes.
    db.commit()

    return {
        "user_id": user_ids[0],
        "other_user_id": user_ids[1],
        "product_id": product_id,
    }


@pytest.fixture
def client(db, test_data):
    from fastapi.testclient import TestClient
    @pytest.fixture
    def guest_clients(db):
        from fastapi.testclient import TestClient

        from database import get_db
        from main import app

        def override_get_db():
            yield db

        previous_overrides = app.dependency_overrides.copy()
        app.dependency_overrides[get_db] = override_get_db

        try:
            with TestClient(app) as guest_a, TestClient(app) as guest_b:
                yield guest_a, guest_b
        finally:
            app.dependency_overrides.clear()
            app.dependency_overrides.update(previous_overrides)

    from database import get_db
    from dependencies import Shopper, get_shopper
    from main import app

    def override_get_db():
        yield db

    def override_shopper():
        return Shopper(user_id=test_data["user_id"])

    previous_overrides = app.dependency_overrides.copy()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_shopper] = override_shopper

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)

@pytest.fixture
def guest_clients(db):
    from fastapi.testclient import TestClient

    from database import get_db
    from main import app

    def override_get_db():
        yield db

    previous_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as guest_a, TestClient(app) as guest_b:
            yield guest_a, guest_b
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)

@pytest.fixture
def merge_client(db):
    from fastapi import Request
    from fastapi.testclient import TestClient

    from database import get_db
    from dependencies import Shopper, get_guest_shopper, get_shopper
    from main import app

    identity = {"user_id": None}

    def override_get_db():
        yield db

    def override_shopper(request: Request):
        if identity["user_id"] is not None:
            return Shopper(user_id=identity["user_id"])

        return get_guest_shopper(request)

    previous_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_shopper] = override_shopper

    try:
        with TestClient(app) as test_client:
            yield test_client, identity
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)

@pytest.fixture
def multi_user_client(db, test_data):
    from fastapi.testclient import TestClient

    from database import get_db
    from dependencies import Shopper, get_shopper
    from main import app

    identity = {"user_id": test_data["user_id"]}

    def override_get_db():
        yield db

    def override_shopper():
        return Shopper(user_id=identity["user_id"])

    previous_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_shopper] = override_shopper

    try:
        with TestClient(app) as test_client:
            yield test_client, identity
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)
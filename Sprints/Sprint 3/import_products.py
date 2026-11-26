import csv
from decimal import Decimal
from pathlib import Path

from sqlalchemy import text
from database import engine


CSV_PATH = (
    Path(__file__).resolve().parent
    / "data"
    / "ecommerce_products.csv"
)


def import_products():
    products = []

    # Read and validate the CSV before changing the database.
    with CSV_PATH.open(
        mode="r",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        reader = csv.DictReader(file)

        required = {"product_name", "price", "stock_quantity"}

        if not required.issubset(reader.fieldnames or []):
            raise ValueError(
                "CSV must contain product_name, price, "
                "and stock_quantity."
            )

        for line_number, row in enumerate(reader, start=2):
            name = row["product_name"].strip()
            price = Decimal(row["price"])
            stock = int(row["stock_quantity"])

            if not name:
                raise ValueError(
                    f"Line {line_number}: product name is empty."
                )

            if not price.is_finite() or price < 0:
                raise ValueError(
                    f"Line {line_number}: invalid price."
                )

            if stock < 0:
                raise ValueError(
                    f"Line {line_number}: stock cannot be negative."
                )

            products.append({
                "product_name": name,
                "price": price,
                "stock_quantity": stock,
            })

    inserted = 0
    skipped = 0

    # Save all changes together.
    with engine.begin() as connection:
        # Prevent simultaneous imports from inserting duplicates.
        connection.execute(text(
            "LOCK TABLE public.products "
            "IN SHARE ROW EXCLUSIVE MODE"
        ))

        existing_names = set(
            connection.execute(
                text("SELECT product_name FROM public.products")
            ).scalars()
        )

        for product in products:
            name = product["product_name"]

            if name in existing_names:
                skipped += 1
                continue

            connection.execute(
                text("""
                    INSERT INTO public.products (
                        product_name,
                        price,
                        stock_quantity
                    )
                    VALUES (
                        :product_name,
                        :price,
                        :stock_quantity
                    )
                """),
                product,
            )

            existing_names.add(name)
            inserted += 1

    print("Import completed successfully!")
    print(f"Products inserted: {inserted}")
    print(f"Products skipped: {skipped}")


if __name__ == "__main__":
    import_products()
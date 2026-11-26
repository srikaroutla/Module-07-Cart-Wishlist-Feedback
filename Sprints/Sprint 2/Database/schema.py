
from sqlalchemy import create_engine, text

# Database connection
DATABASE_URL = "mysql+pymysql://root:Srikar@localhost/product_recommendation"

engine = create_engine(DATABASE_URL)

# Test connection
try:
    with engine.connect() as connection:
        result = connection.execute(text("SELECT 1"))
        print("MySQL connected successfully using SQLAlchemy!")

except Exception as e:
    print("Connection failed:", e)

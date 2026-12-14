
from sqlalchemy import text
from .database import engine

try:
    with engine.connect() as connection:

        result = connection.execute(
            text("SELECT current_database(), current_user")
        )

        database, user = result.fetchone()

        print("PostgreSQL connection successful!")
        print("Database:", database)
        print("User:", user)

except Exception as error:
    print("Database connection failed!")
    print(error)

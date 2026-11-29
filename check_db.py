
from app import app, db

with app.app_context():
    with db.engine.begin() as connection:
        connection.exec_driver_sql(
            "ALTER TABLE sale ADD COLUMN customer_name VARCHAR(100)"
        )
        connection.exec_driver_sql(
            "ALTER TABLE sale ADD COLUMN customer_phone VARCHAR(15)"
        )

    print("SUCCESS! Both customer columns added.")


import sqlite3
import os

db_path = os.path.join("instance", "shopmate.db")

if not os.path.exists(db_path):
    db_path = "shopmate.db"

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

try:
    cursor.execute("ALTER TABLE product ADD COLUMN barcode VARCHAR(50)")
    print("Barcode column added successfully!")
except sqlite3.OperationalError as e:
    if "duplicate column name" in str(e).lower():
        print("Barcode column already exists.")
    else:
        raise

cursor.execute("""
CREATE UNIQUE INDEX IF NOT EXISTS uq_product_barcode
ON product (barcode)
WHERE barcode IS NOT NULL AND barcode <> ''
""")

conn.commit()
conn.close()

print("Database update completed!")

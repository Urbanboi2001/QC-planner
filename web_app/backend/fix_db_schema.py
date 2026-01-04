import sqlite3
from database import engine
from models import Base

# 1. Update Existing Tables (ALTER TABLE)
try:
    with sqlite3.connect("qc_planner.db") as conn:
        cursor = conn.cursor()
        print("Checking for extra_data column...")
        try:
            # Check if column exists
            cursor.execute("SELECT extra_data FROM samples LIMIT 1")
            print("Column 'extra_data' already exists.")
        except sqlite3.OperationalError:
            print("Adding 'extra_data' column...")
            cursor.execute("ALTER TABLE samples ADD COLUMN extra_data TEXT")
            print("Added 'extra_data' successfully.")
            
        print("Checking for analyst_shifts table...")
        try:
            cursor.execute("SELECT * FROM analyst_shifts LIMIT 1")
            print("Table 'analyst_shifts' already exists.")
            # Check for role column
            try:
                 cursor.execute("SELECT role FROM analyst_shifts LIMIT 1")
                 print("Column 'role' already exists.")
            except sqlite3.OperationalError:
                 print("Adding 'role' column...")
                 cursor.execute("ALTER TABLE analyst_shifts ADD COLUMN role TEXT")
        except sqlite3.OperationalError:
            print("Table 'analyst_shifts' missing. Will be created by create_all.")
            
except Exception as e:
    print(f"Migration Error: {e}")

# 2. Create New Tables (SQLAlchemy)
print("Running create_all for new tables...")
Base.metadata.create_all(bind=engine)
print("Schema update complete.")

import sqlite3
import pandas as pd
import os

db_path = "qc_planner.db"
output_excel = "../../qc_planner_full_export.xlsx"

# Connect to the SQLite database
conn = sqlite3.connect(db_path)

# Get all table names
query = "SELECT name FROM sqlite_master WHERE type='table';"
tables = pd.read_sql(query, conn)['name'].tolist()

# Create a Pandas Excel writer using openpyxl as the engine
with pd.ExcelWriter(output_excel, engine='openpyxl') as writer:
    for table in tables:
        if table == "sqlite_sequence":
            continue
        # Read each table into a DataFrame
        df = pd.read_sql_query(f"SELECT * from {table}", conn)
        # Write each DataFrame to a specific sheet
        # Max sheet name length is 31 chars in Excel
        sheet_name = table[:31] 
        df.to_excel(writer, sheet_name=sheet_name, index=False)

conn.close()
print(f"Exported successfully to {os.path.abspath(output_excel)}")

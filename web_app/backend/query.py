import sqlite3
db = sqlite3.connect('qc_planner.db')
cursor = db.cursor()
cursor.execute("SELECT value FROM app_settings WHERE key='planner_col_widths'")
print(cursor.fetchone())

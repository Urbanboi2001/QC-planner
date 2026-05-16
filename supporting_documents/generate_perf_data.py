import pandas as pd
import random
import sys
from datetime import datetime, timedelta

def generate_data(num_rows):
    data = {
        "Year": [2025] * num_rows,
        "Month": ["January"] * num_rows,
        "Week": ["W1"] * num_rows,
        "Sample key": [f"S{i}" for i in range(num_rows)],
        "Tentative receive date": [
            (datetime(2025, 1, 1) + timedelta(days=random.randint(0, 30))).date()
            for _ in range(num_rows)
        ],
        "Actual received on": [
            (datetime(2025, 1, 1) + timedelta(days=random.randint(0, 30))).date()
            for _ in range(num_rows)
        ],
        "Sample type": [random.choice(["Raw Material", "Finished Product"]) for _ in range(num_rows)],
        "Stability condition": [random.choice(["25C/60%RH", "30C/65%RH", "40C/75%RH"]) for _ in range(num_rows)],
        "AR Number": [f"AR-{i}" for i in range(num_rows)],
        "Material code": [f"MAT-{random.randint(100, 999)}" for _ in range(num_rows)],
        "Product Name": [f"Product {random.choice(['A', 'B', 'C'])}" for _ in range(num_rows)],
        "SFG BATCH NO": [f"BATCH-{i}" for i in range(num_rows)],
    }
    
    # Add Test columns
    for i in range(1, 9):
        data[f"Test{i}"] = [random.choice(["Pending", "Completed", ""]) for _ in range(num_rows)]

    df = pd.DataFrame(data)
    filename = f"perf_data_{num_rows}.xlsx"
    df.to_excel(filename, index=False)
    print(f"Generated {filename} with {num_rows} rows.")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python generate_perf_data.py <num_rows>")
        sys.exit(1)
    
    try:
        num_rows = int(sys.argv[1])
        generate_data(num_rows)
    except ValueError:
        print("Please provide a valid integer for number of rows.")

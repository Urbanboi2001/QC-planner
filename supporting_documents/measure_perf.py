import time
import pandas as pd
import sys
from PyQt6.QtWidgets import QApplication
# Import the model from the app
from qc_alloc_club_productstrength import DataFrameModel

def measure_performance(filename):
    print(f"--- Benchmarking {filename} ---")
    
    # Measure Pandas Read
    start_time = time.time()
    try:
        df = pd.read_excel(filename)
    except FileNotFoundError:
        print(f"File {filename} not found.")
        return
    read_duration = time.time() - start_time
    print(f"Pandas read_excel: {read_duration:.4f} seconds")
    
    # Measure Model Init
    # Need a QApplication for QAbstractTableModel? usually not strictly but good practice if using signals
    app = QApplication.instance()
    if not app:
        app = QApplication(sys.argv)

    start_time = time.time()
    model = DataFrameModel(df)
    init_duration = time.time() - start_time
    print(f"DataFrameModel init: {init_duration:.4f} seconds")
    print(f"Total Rows: {len(df)}")
    print("---------------------------------")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python measure_perf.py <filename>")
        sys.exit(1)
    
    filename = sys.argv[1]
    measure_performance(filename)

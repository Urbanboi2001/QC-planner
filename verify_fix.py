
import pandas as pd
from qc_alloc_club_productstrength import DataFrameModel

def verify():
    # Setup model
    df = pd.DataFrame({
        "Sample No": ["1", "1"],
        "Sample Key": ["Key1", "Key1"],
        "Test": ["TestA", "TestB"],
        "Status": ["Pending", "Pending"]
    })
    
    model = DataFrameModel(df)
    
    # Verify initial state
    print("Initial Statuses:", model._df["Status"].tolist())
    
    # Allocate ONE cell (first row)
    # allocate_cells arg: cells=[(row, col)], analyst, date
    # Test column is index 2.
    print("Allocating Row 0, Col 2...")
    model.allocate_cells([(0, 2)], "Analyst1", "01-Jan-25")
    
    # Check statuses
    statuses = model._df["Status"].tolist()
    print("Statuses after allocation:", statuses)
    
    # EXPECTED: ["Under analysis", "Pending"] (or whatever default status is)
    
    if statuses == ["Under analysis", "Pending"]:
        print("SUCCESS: Only the allocated row changed status.")
    elif statuses == ["Under analysis", "Under analysis"]:
        print("FAILURE: Both rows changed status (Bug still present).")
    else:
        print(f"FAILURE: Unexpected state: {statuses}")

if __name__ == "__main__":
    verify()

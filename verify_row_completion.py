
import pandas as pd
from PyQt6.QtCore import Qt
from qc_alloc_club_productstrength import DataFrameModel

def verify():
    print("--- Checking Row Completion Logic ---")
    
    # Setup DF with 2 tests
    # Row 0: Test1, Test2 (Both present)
    df = pd.DataFrame({
        "Sample": ["S1", "S2"],
        "Test1": ["T1", "T1"],
        "Test2": ["T2", ""], # Row 1 has only Test1 (Test2 is blank)
        "Status": ["Pending", "Pending"]
    })
    
    model = DataFrameModel(df)
    
    # IMPORTANT: The fix relies on model knowing which columns are tests.
    # We must simulate the "detection" that happens in PlannerTab or will happen in Model.
    # If we implemented `detect_test_columns`, we should call it.
    # Since we haven't implemented it yet, this script might fail to detect columns or default to empty.
    # But for the REPRODUCTION of the BUG:
    # The current code DOES NOT check which columns are tests. It ONLY checks `self._alloc`.
    # So even without detecting columns, the bug exists.
    
    # 1. Allocate Test1 for Row 0
    print("\nAllocating Row 0, Col 1 (Test1)...")
    model.allocate_cells([(0, 1)], "Analyst1", "01-Jan")
    
    print("Marking Row 0, Col 1 Completed...")
    model.mark_completed([(0, 1)])
    
    # Row 0 has Test 2 (Col 2) which is UNALLOCATED.
    
    status_0 = model._df.iat[0, 3] # Col 3 is Status
    print(f"Row 0 Status: {status_0}")
    
    failures = []
    
    # BUG EXPECTATION: Current code sees "All allocated items are completed" -> Returns "Completed"
    # CORRECT EXPECTATION: "Under analysis" (because Test2 is blank/unallocated)
    
    if status_0.lower() == "completed":
        print("FAIL: Row 0 is Completed, but Test2 is untouched! (Bug Reproduced)")
        failures.append("Row 0 premature completion")
    elif status_0.lower() == "under analysis":
        print("PASS: Row 0 is Under analysis.")
    else:
        print(f"WARN: Unexpected status {status_0}")

    # 2. Row 1 (Test2 is blank)
    # Allocate Test1
    print("\nAllocating Row 1, Col 1 (Test1)...")
    model.allocate_cells([(1, 1)], "Analyst1", "01-Jan")
    model.mark_completed([(1, 1)])
    
    # Test2 is blank, so we don't need to do anything with it.
    status_1 = model._df.iat[1, 3]
    print(f"Row 1 Status: {status_1}")
    
    if status_1.lower() == "completed":
        print("PASS: Row 1 is Completed (Correct, as Test2 is blank).")
    else:
        print("FAIL: Row 1 should be Completed.")
        failures.append("Row 1 failure")

    # 3. Fix Logic Check (if implemented)
    if hasattr(model, "test_columns") and model.test_columns:
        print(f"\nModel detected test columns: {model.test_columns}")
    else:
        print("\nModel has not detected test columns (Expected before fix).")

    if failures:
        print("\nSUMMARY: Failures detected.")
    else:
        print("\nSUMMARY: All checks passed.")

if __name__ == "__main__":
    verify()

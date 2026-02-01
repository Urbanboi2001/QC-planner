
import pandas as pd
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QBrush
from qc_alloc_club_productstrength import DataFrameModel

def verify():
    print("--- Checking Dashboard Logic (Colors, Status, Flags) ---")
    
    # Setup DF
    df = pd.DataFrame({
        "Sample": ["S1", "S2"],
        "Test1": ["T1", "T1"],
        "Test2": ["T2", ""], 
        "Status": ["Pending", "Pending"]
    })
    
    model = DataFrameModel(df)
    
    # 1. Colors Test
    # Manually set status to check colors
    print("\n[Test 1] Checking Row Highlighting Colors...")
    model._df.iat[0, 3] = "Under analysis"
    bg_under = model.data(model.index(0, 0), Qt.ItemDataRole.BackgroundRole)
    if isinstance(bg_under, QBrush):
        color = bg_under.color().name().upper()
        # Adjusted Light Yellow is #FEF3C7
        if color == "#FEF3C7":
            print("PASS: Under Analysis color is Light Yellow (#FEF3C7)")
        else:
            print(f"FAIL: Under Analysis color is {color}, expected #FEF3C7")
    else:
        print("FAIL: BackgroundRole did not return QBrush")

    model._df.iat[0, 3] = "Completed"
    bg_comp = model.data(model.index(0, 0), Qt.ItemDataRole.BackgroundRole)
    if isinstance(bg_comp, QBrush):
        color = bg_comp.color().name().upper()
        # Adjusted Light Green is #BBF7D0
        if color == "#BBF7D0":
            print("PASS: Completed color is Light Green (#BBF7D0)")
        else:
            print(f"FAIL: Completed color is {color}, expected #BBF7D0")

    # 2. Flag Logic Test
    print("\n[Test 2] Checking 'Events' Column Initialization...")
    
    # Check if Events column exists immediately after init
    if "Events" in model._df.columns:
        print("PASS: Events column exists after initialization.")
    else:
        print("FAIL: Events column missing after initialization.")

    # Allocate S1, T1
    model.allocate_cells([(0, 1)], "Analyst1", "01-Jan")
    
    # Flag it
    print("Flagging Row 0, Col 1 as OOS...")
    model.flag_cells([(0, 1)], "OOS")
    
    # Check Events Column Value
    # Find Events column index
    try:
        if "Events" in model._df.columns:
            evt_col = model._df.columns.get_loc("Events")
            val = model._df.iat[0, evt_col]
            print(f"Events Column Value: '{val}'")
            
            if val == "OOS":
                 print("PASS: Events column updated correctly.")
            else:
                 print(f"FAIL: Events column expected 'OOS', got '{val}'")
        else:
             print("FAIL: Events column missing, cannot verify value.")
             
    except Exception as e:
        print(f"FAIL: Error accessing Events column: {e}")

    # Check cell foreground color (Red)
    fg_brush = model.data(model.index(0, 1), Qt.ItemDataRole.ForegroundRole)
    if isinstance(fg_brush, QBrush):
        fg_color = fg_brush.color().name().upper()
        if fg_color == "#FF0000":
             print("PASS: Flagged cell text is Red (#FF0000)")
        else:
             print(f"FAIL: Flagged cell color is {fg_color}")

    # 3. Font Color Test (Allocated/Completed)
    print("\n[Test 3] Checking Font Colors for Status...")
    # Row 1, Col 1 -> Allocated in prev steps? No, allocate it now.
    model.allocate_cells([(1, 1)], "Analyst2", "02-Jan")
    
    # Check Active/Allocated Color (Blue #0000FF)
    fg_alloc = model.data(model.index(1, 1), Qt.ItemDataRole.ForegroundRole)
    if isinstance(fg_alloc, QBrush):
        c = fg_alloc.color().name().upper()
        if c == "#0000FF":
            print("PASS: Allocated cell text is Blue (#0000FF)")
        else:
            print(f"FAIL: Allocated cell text is {c}, expected #0000FF")

    # Mark Completed
    model.mark_completed([(1, 1)])
    fg_done = model.data(model.index(1, 1), Qt.ItemDataRole.ForegroundRole)
    if isinstance(fg_done, QBrush):
        c = fg_done.color().name().upper()
        if c == "#008000":
            print("PASS: Completed cell text is Green (#008000)")
        else:
            print(f"FAIL: Completed cell text is {c}, expected #008000")

    print("\nDone.")

if __name__ == "__main__":
    verify()

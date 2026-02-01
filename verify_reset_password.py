
from unittest.mock import patch, MagicMock
import sys
from PyQt6.QtWidgets import QApplication, QMessageBox

# Stub QApplication
app = QApplication.instance() or QApplication(sys.argv)

from qc_alloc_club_productstrength import PlannerTab, DataFrameModel

def verify_password_reset():
    print("--- Checking Password Protection for Reset Session ---")
    
    tab = PlannerTab()
    
    # 1. Mock QInputDialog to return Wrong Password
    print("\n[Test 1] Incorrect Password...")
    with patch("qc_alloc_club_productstrength.QInputDialog.getText") as mock_input, \
         patch("qc_alloc_club_productstrength.QMessageBox.warning") as mock_warn, \
         patch("qc_alloc_club_productstrength.QMessageBox.critical") as mock_crit:
        
        # User says YES to "Are you sure?"
        mock_warn.return_value = QMessageBox.StandardButton.Yes
        # User enters "wrong"
        mock_input.return_value = ("wrong", True)
        
        # Load some data to check if it gets cleared
        tab.base_model.setDataFrame(DataFrameModel()) 
        # (It's empty by default, but assumption is logic shouldn't run)
        # We can mock setDataFrame to see if called?
        with patch.object(tab.base_model, 'setDataFrame') as mock_set_df:
            tab.reset_session()
            
            # Should show critical error
            if mock_crit.called:
                print("PASS: Critical error shown for incorrect password.")
            else:
                print("FAIL: Critical error NOT shown.")
            
            # Should NOT call setDataFrame
            if not mock_set_df.called:
                print("PASS: Session NOT reset.")
            else:
                print("FAIL: Session WAS reset despite wrong password.")

    # 2. Mock QInputDialog to return Correct Password
    print("\n[Test 2] Correct Password...")
    with patch("qc_alloc_club_productstrength.QInputDialog.getText") as mock_input, \
         patch("qc_alloc_club_productstrength.QMessageBox.warning") as mock_warn, \
         patch("qc_alloc_club_productstrength.QMessageBox.critical") as mock_crit:
        
        mock_warn.return_value = QMessageBox.StandardButton.Yes
        # User enters "1234"
        mock_input.return_value = ("1234", True)
        
        with patch.object(tab.base_model, 'setDataFrame') as mock_set_df:
            tab.reset_session()
            
            # Should NOT show critical error
            if not mock_crit.called:
                print("PASS: No critical error for correct password.")
            else:
                print("FAIL: Critical error shown for correct password.")
            
            # Should call setDataFrame
            if mock_set_df.called:
                print("PASS: Session reset successfully.")
            else:
                print("FAIL: Session NOT reset.")

if __name__ == "__main__":
    verify_password_reset()

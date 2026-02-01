# qc_alloc_club_productstrength.py
# QC planner — full program with dropdown + text filters, bold font, reduced row height,
# and modern rounded theme.

import sys
import os
import pickle
from pathlib import Path

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QFileDialog, QTableView, QLineEdit, QMessageBox, QDialog,
    QFormLayout, QDialogButtonBox, QTabWidget, QMenu, QHeaderView,
    QDateEdit, QLabel, QComboBox, QToolButton, QCalendarWidget,
    QWidgetAction, QCheckBox, QScrollArea, QTableWidget, QTableWidgetItem,
    QAbstractItemView, QListWidget, QListWidgetItem, QStackedWidget,
    QStyledItemDelegate, QInputDialog
)
from PyQt6.QtCore import (
    Qt, QAbstractTableModel, QModelIndex, QVariant, QSortFilterProxyModel,
    QDate, QRectF, QSize
)
from PyQt6.QtGui import (
    QFont, QTextDocument, QBrush, QColor, QPainter, QAction, QPageLayout,
    QPainterPath
)
from PyQt6.QtPrintSupport import QPrinter, QPrintDialog

import pandas as pd
import configparser

# Config Constants
CONFIG_FILE = "config.ini"
IS_READ_ONLY = False # Default state
STATE_FILE = str(Path.home() / "qc_planner_state.pkl")
SHIFT_STATE_FILE = str(Path.home() / "qc_planner_shift.pkl")

def load_config():
    global STATE_FILE, SHIFT_STATE_FILE, IS_READ_ONLY
    
    config = configparser.ConfigParser()
    # Try multiple locations: CWD, Script Dir
    candidates = [
        CONFIG_FILE,
        os.path.join(os.path.dirname(os.path.abspath(__file__)), CONFIG_FILE)
    ]
    
    loaded = config.read(candidates)
    
    # 1. Path Configuration
    if loaded and "General" in config:
        save_path = config["General"].get("SavePath", "").strip()
        if save_path:
            # If path provided, verify or create? Network paths might need verification.
            # We assume it exists or allow failure later.
            try:
                if not os.path.exists(save_path):
                     # Try to create if it looks like a local relative path?
                     # No, for network path reliability, let's just warn or fallback?
                     # If user explicitly sets it, we use it. But ensure trailing slash handling
                     pass
                
                # Update Globals
                STATE_FILE = os.path.join(save_path, "qc_planner_state.pkl")
                SHIFT_STATE_FILE = os.path.join(save_path, "qc_planner_shift.pkl")
            except Exception as e:
                print(f"Error resolving SavePath: {e}")

        # 2. Access Control
        admin_users_str = config["General"].get("AdminUsers", "").lower()
        admins = [u.strip() for u in admin_users_str.split(",") if u.strip()]
        
        current_user = os.getlogin().lower()
        # If admins list is not empty, check membership. If empty, maybe open to all? 
        # Plan said: Enforce Read-Only if not in list.
        if admins:
            if current_user not in admins:
                IS_READ_ONLY = True
            else:
                IS_READ_ONLY = False
        else:
             # Logic: If no admins defined, assume everyone is admin? Or everyone read-only?
             # Let's assume everyone is Admin (Local Mode default) unless specified.
             IS_READ_ONLY = False

# Initialize Config immediately
load_config()

# ---- global shift store (availability) ---------------------------------
SHIFT_DATA: dict[tuple[str, str], str] = {}
UNAVAILABLE_CODES = {"OFF", "L", "H", "X"}


def save_shift_state():
    if IS_READ_ONLY:
        return
    try:
        with open(SHIFT_STATE_FILE, "wb") as f:
            pickle.dump(SHIFT_DATA, f)
    except Exception as e:
        print("Failed to save shift state:", e)


def load_shift_state():
    global SHIFT_DATA
    if not os.path.exists(SHIFT_STATE_FILE):
        return
    try:
        with open(SHIFT_STATE_FILE, "rb") as f:
            data = pickle.load(f)
        if isinstance(data, dict):
            SHIFT_DATA = data
    except Exception as e:
        print("Failed to load shift state:", e)


def normalize_date_str(val) -> str:
    try:
        dt = pd.to_datetime(val, errors="raise")
        return dt.strftime("%d-%b-%y")
    except Exception:
        return str(val).strip()


def get_available_analysts(date_str: str) -> list[str]:
    names = {
        name
        for (name, d), shift in SHIFT_DATA.items()
        if d == date_str and str(shift).strip() != "" and str(shift).strip().upper() not in UNAVAILABLE_CODES
    }
    return sorted(names)


def is_analyst_available(name: str, date_str: str) -> bool:
    shift = SHIFT_DATA.get((name, date_str))
    if not shift:
        return False
    return str(shift).strip().upper() not in UNAVAILABLE_CODES


def build_shift_matrix_df() -> pd.DataFrame:
    if not SHIFT_DATA:
        return pd.DataFrame()
    analysts = sorted({name for (name, _), _s in SHIFT_DATA.items()})
    dates = sorted(
        {_d for (_name, _d), _s in SHIFT_DATA.items()},
        key=lambda s: pd.to_datetime(s, errors="coerce"),
    )
    data = {
        d: [SHIFT_DATA.get((a, d), "") for a in analysts]
        for d in dates
    }
    return pd.DataFrame(data, index=analysts)


# ---- Helper: Number Formatting ----------------------------------------
def format_display_value(val):
    if pd.isna(val) or val == "":
        return ""
    
    # Check if already a float/int
    if isinstance(val, (int, float)):
        try:
            f = float(val)
            if f.is_integer():
                return str(int(f))
        except:
            pass
        return str(val)
        
    s_val = str(val).strip()
    # Check if string looks like "123.0"
    if s_val.endswith(".0"):
        # Try converting to float and back to int verify
        try:
            f = float(s_val)
            if f.is_integer():
                return str(int(f))
        except:
            pass
            
    return str(val)


# ---- generic DF model (allocation / availability / analytics tables) ---
class SimpleDFModel(QAbstractTableModel):
    def __init__(self, df=pd.DataFrame(), mode="plain", parent=None):
        super().__init__(parent)
        self._df = df.copy()
        self.mode = mode  # "plain" or "shifts"

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._df)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._df.columns)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return QVariant()
        row = index.row()
        col = index.column()

        if role == Qt.ItemDataRole.DisplayRole:
            v = self._df.iat[row, col]
            return format_display_value(v)

        # Color shifts in availability view
        if role == Qt.ItemDataRole.BackgroundRole and self.mode == "shifts":
            v = self._df.iat[row, col]
            code = "" if pd.isna(v) else str(v).strip().upper()
            if code == "":
                return QVariant()
            if code == "A":
                return QBrush(QColor("#bbf7d0"))  # light green
            if code == "B":
                return QBrush(QColor("#bfdbfe"))  # light blue
            if code == "C":
                return QBrush(QColor("#e9d5ff"))  # light purple
            if code == "G":
                return QBrush(QColor("#a5f3fc"))  # light teal
            if code in {"OFF", "X"}:
                return QBrush(QColor("#e5e7eb"))  # light gray
            if code == "L":
                return QBrush(QColor("#fef3c7"))  # light yellow
            if code == "H":
                return QBrush(QColor("#fed7aa"))  # light orange

        if role == Qt.ItemDataRole.ForegroundRole and self.mode == "shifts":
            v = self._df.iat[row, col]
            code = "" if pd.isna(v) else str(v).strip().upper()
            if code in UNAVAILABLE_CODES:
                return QBrush(QColor("#b91c1c"))  # dark red text
            return QBrush(QColor("#111827"))

        return QVariant()

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.TextAlignmentRole and orientation == Qt.Orientation.Horizontal:
            return int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        if role != Qt.ItemDataRole.DisplayRole:
            return QVariant()
        if orientation == Qt.Orientation.Horizontal:
            try:
                return str(self._df.columns[section])
            except IndexError:
                return QVariant()
        else:
            return str(self._df.index[section])

    def setDataFrame(self, df: pd.DataFrame):
        self.beginResetModel()
        self._df = df.copy()
        self.endResetModel()


# ---- main planning DF model -------------------------------------------
class DataFrameModel(QAbstractTableModel):
    STATUS_COL_NAME = "Status"
    STATUS_COL_NAME = "Status"
    # SAMPLE_KEY_COL_INDEX removed, now dynamic

    def __init__(self, df=pd.DataFrame(), parent=None):
        super().__init__(parent)
        self._df = df.copy()
        self._alloc: dict[tuple[int, int], dict] = {}
        self.test_columns: set[int] = set()
        self._ensure_status_column()
        self._ensure_events_column()
        self.detect_test_columns()

    def detect_test_columns(self):
        """
        Identifies columns that represent Tests.
        Stores indices in self.test_columns.
        """
        self.test_columns.clear()
        if self._df is None or self._df.empty:
            return

        for col in range(self.columnCount()):
            header = str(self.headerData(
                col, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole
            ) or "")
            name = header.strip().lower()
            name_compact = name.replace(" ", "")
            if (
                name in {"tests", "test", "test name", "test_name"} or
                name_compact.startswith("test")
            ):
                self.test_columns.add(col)

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._df)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._df.columns)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return QVariant()

        row = index.row()
        col = index.column()

        # Row/group status
        status_val = None
        if self.STATUS_COL_NAME in self._df.columns:
            try:
                status_val = self._df[self.STATUS_COL_NAME].iat[row]
            except Exception:
                status_val = None
        status = ("" if pd.isna(status_val) else str(status_val)).strip().lower()

        if role == Qt.ItemDataRole.DisplayRole:
            value = self._df.iat[row, col]
            if pd.isna(value):
                return ""
            
            # Date formatting (DD-MM-YY)
            # Check column name
            try:
                col_name = str(self._df.columns[col]).strip().lower()
                date_cols = ["tentative receive", "received on", "released on", "completed on", "date"]
                if any(dc in col_name for dc in date_cols) and "batch" not in col_name:
                    # Try parsing
                    dt = pd.to_datetime(value, errors="coerce")
                    if not pd.isna(dt):
                        return dt.strftime("%d-%m-%y")
            except Exception:
                pass

            return format_display_value(value)

        # Row-level background colour - APPLIED TO ENTIRE ROW
        if role == Qt.ItemDataRole.BackgroundRole:
            if status == "under analysis":
                return QBrush(QColor("#fef3c7")) # Light Yellow (Shift L)
            elif status == "completed":
                return QBrush(QColor("#bbf7d0")) # Light Green (Shift A)

        # Per-test foreground colour + fallback to row status
        if role == Qt.ItemDataRole.ForegroundRole:
            key = (row, col)
            info = self._alloc.get(key)

            if info:
                # Flagged (OOS/OOT/DEV) check
                if info.get("flag"):
                    return QBrush(QColor("#FF0000")) # RED for flagged
                
                st = info.get("status", "").lower()
                
                # Blue for Under Analysis / Outside Analysis
                if st in ["allocated", "outside_sent", "outside_under_analysis"]:
                     return QBrush(QColor("#0000FF")) # Blue
                
                # Green for Completed
                if st in ["completed", "outside_completed"]:
                    return QBrush(QColor("#008000")) # Green

            if not info:
                if status == "allocated":
                    return QBrush(QColor("#0000FF"))
                elif status == "completed":
                    return QBrush(QColor("#008000"))



        if role == Qt.ItemDataRole.ToolTipRole:
            key = (row, col)
            info = self._alloc.get(key)
            if info:
                st = info.get("status", "")
                analyst = info.get("analyst", "")
                date = info.get("date", "")
                return f"Status: {st}\nAnalyst: {analyst}\nPlanned date: {date}"

        return QVariant()

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.TextAlignmentRole and orientation == Qt.Orientation.Horizontal:
            return int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        if role != Qt.ItemDataRole.DisplayRole:
            return QVariant()

        if orientation == Qt.Orientation.Horizontal:
            try:
                name = str(self._df.columns[section])
                if name.strip().lower() == "completed status":
                    return "Status"
                return name
            except IndexError:
                return QVariant()
        else:
            return str(section + 1)

    def flags(self, index):
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags
        return Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled

    def setData(self, index, value, role=Qt.ItemDataRole.EditRole):
        if not index.isValid() or role != Qt.ItemDataRole.EditRole:
            return False
        
        self._df.iat[index.row(), index.column()] = value
        self.dataChanged.emit(index, index, [Qt.ItemDataRole.DisplayRole])
        return True

    # ---- status column helpers ----
    def _ensure_status_column(self):
        if self._df is None or self._df.empty:
            return

        cols_lc = {str(c).strip().lower(): c for c in self._df.columns}
        if "status" in cols_lc:
            col_name = cols_lc["status"]
            self._df[col_name] = self._df[col_name].fillna("Pending")
            if col_name != self.STATUS_COL_NAME:
                self._df.rename(columns={col_name: self.STATUS_COL_NAME}, inplace=True)
            return
        if "completed status" in cols_lc:
            old = cols_lc["completed status"]
            self._df.rename(columns={old: self.STATUS_COL_NAME}, inplace=True)
            self._df[self.STATUS_COL_NAME] = self._df[self.STATUS_COL_NAME].fillna("Pending")
            return

        batch_idx = None
        for i, col in enumerate(self._df.columns):
            if "batch" in str(col).lower():
                batch_idx = i
                break
        if batch_idx is None:
            self._df[self.STATUS_COL_NAME] = "Pending"
        else:
            self._df.insert(batch_idx + 1, self.STATUS_COL_NAME, "Pending")

    @staticmethod
    def find_sample_key_column(df: pd.DataFrame) -> str | None:
        """
        Static helper to find the Sample Key column name.
        Priority: "sample key", "key", "sample no", "ar no", "batch no", "batch"
        """
        if df is None or df.empty:
            return None
            
        cols_lc = {str(c).strip().lower(): c for c in df.columns}
        
        # Priority map
        candidates = ["sample key", "sample_key", "sample no", "sample_no", "ar no", "ar_no", "batch no", "batch_no", "batch"]
        
        for cand in candidates:
            if cand in cols_lc:
                return cols_lc[cand]
        
        # Fallback: if we have columns, maybe 2nd column? But risky for static.
        # Prefer strictly returning None if no match, let caller decide fallback.
        return None

    def get_sample_key_index(self) -> int:
        """
        Dynamically find the index of the Sample Key column.
        """
        if self._df is None or self._df.empty:
            return 1

        col_name = DataFrameModel.find_sample_key_column(self._df)
        if col_name:
            return self._df.columns.get_loc(col_name)
        
        # Fallback to 1 if valid
        if len(self._df.columns) > 1:
            return 1
        return 0

    def _get_group_key_for_row(self, row: int) -> str | None:
        if self._df is None or self._df.empty:
            return None
            
        key_idx = self.get_sample_key_index()
        if key_idx >= len(self._df.columns):
            return None
            
        val = self._df.iat[row, key_idx]
        if pd.isna(val):
            return None
        key = str(val).strip()
        return key or None

    def _row_test_state(self, row: int) -> str:
        # New Strict Logic:
        # Check ALL columns identified as tests.
        # If any non-blank test cell is NOT allocated/completed -> Row is "Under analysis" (or Pending).
        # Only if ALL non-blank test cells are "completed" -> Row is "row_completed".
        
        if not self.test_columns:
            # Fallback for when no columns detected (shouldn't happen if setup correct)
            # Use old logic? Or just return no_alloc?
            # Let's try to detect if empty.
            return "no_alloc"

        any_test_found = False
        all_completed = True
        has_allocation = False
        
        for col in self.test_columns:
            # Check cell value
            if row < 0 or row >= len(self._df):
                continue
                
            val = self._df.iat[row, col]
            # treat empty strings/NaN as "no test here"
            if pd.isna(val) or str(val).strip() == "":
                continue
            
            any_test_found = True
            
            # Check status in _alloc
            # Check status in _alloc
            info = self._alloc.get((row, col))
            if not info:
                # Exists but unallocated -> NOT complete
                all_completed = False
            else:
                has_allocation = True
                if info.get("status") not in ["completed", "outside_completed"]:
                    all_completed = False

        if not any_test_found:
            return "no_alloc"
            
        if all_completed:
            return "row_completed"
            
        if has_allocation:
            return "row_under"
            
        return "no_alloc"

    def row_has_flags(self, row: int) -> bool:
        """Check if any test column in this row has a flagged status."""
        if not self.test_columns:
            return False
            
        for col in self.test_columns:
            info = self._alloc.get((row, col))
            if info and info.get("flag"):
                return True
        return False

    def _update_row_status(self, row: int):
        if self._df is None or self._df.empty:
            return
        name = self.STATUS_COL_NAME
        if name not in self._df.columns:
            return

        # Calculate status just for this row
        row_state = self._row_test_state(row)
        if row_state == "no_alloc":
            new_status = "Pending"
        elif row_state == "row_completed":
            new_status = "Completed"
        else:
            new_status = "Under analysis"

        self._df.at[row, name] = new_status

        # Auto-fill "Released on" if status is Completed
        if new_status == "Completed":
            # Find Released on column
            cols_lc = {str(c).strip().lower(): c for c in self._df.columns}
            candidates = ["released on", "released date", "date of release"]
            rel_col = None
            for c in candidates:
                if c in cols_lc:
                    rel_col = cols_lc[c]
                    break
            
            if rel_col:
                # Check if empty
                col_idx = self._df.columns.get_loc(rel_col)
                curr_val = self._df.iat[row, col_idx]
                if pd.isna(curr_val) or str(curr_val).strip() == "":
                    today_str = QDate.currentDate().toString("dd-MMM-yy")
                    self._df.iat[row, col_idx] = today_str
                    # Update view for that cell too
                    idx = self.index(row, col_idx)
                    self.dataChanged.emit(idx, idx, [Qt.ItemDataRole.DisplayRole])

        # Emit change for the whole row so background colour updates
        # (Assuming columns 0 to end)
        col_count = self.columnCount()
        tl = self.index(row, 0)
        br = self.index(row, col_count - 1)
        self.dataChanged.emit(tl, br, [
            Qt.ItemDataRole.DisplayRole,
            Qt.ItemDataRole.BackgroundRole
        ])

    def recompute_all_statuses(self):
        if self._df is None or self._df.empty:
            return
        # Recompute for every row individually
        for row in range(len(self._df)):
            self._update_row_status(row)

    # ---- basic df ops ----
    def setDataFrame(self, df: pd.DataFrame):
        self.beginResetModel()
        self._df = df.copy()
        self._alloc.clear()
        self._ensure_status_column()
        self._ensure_release_column() # Ensure "Released on" exists
        self._ensure_events_column()
        self.detect_test_columns()
        self.endResetModel()

    def _ensure_events_column(self):
        if self._df is None or self._df.empty:
            return
        
        # Check if exists
        cols_lc = {str(c).strip().lower(): c for c in self._df.columns}
        if "events" not in cols_lc:
            # Insert at end?
            self._df["Events"] = ""
        else:
            # Maybe rename to standard case "Events" if needed?
            pass

    def _ensure_release_column(self):
        # Check for Released on / Completed on
        cols_lc = {str(c).strip().lower(): c for c in self._df.columns}
        candidates = ["released on", "completed on", "date of release"]
        found = False
        for c in candidates:
            if c in cols_lc:
                found = True
                break
        
        if not found:
            # Add "Released on" at specific pos
            # Priority: "Actual received on" -> "Received on" -> "Tentative receive date"
            target_col = None
            
            # Helper to find idx
            def get_idx(name_part):
                for k, v in cols_lc.items():
                    if name_part in k:
                        return self._df.columns.get_loc(v)
                return None

            # Try to find reference column
            for ref in ["actual received on", "received on", "tentative receive"]:
                idx = get_idx(ref)
                if idx is not None:
                    target_col = idx
                    break
            

            if target_col is not None:
                self._df.insert(target_col + 1, "Released on", "")
            else:
                self._df["Released on"] = ""

    def allocate_cells(self, cells, analyst, date_str):
        for (row, col) in cells:
            self._alloc[(row, col)] = {
                "analyst": analyst,
                "date": date_str,
                "status": "allocated"
            }
        if not cells:
            return
        rows = [r for r, _ in cells]
        cols = [c for _, c in cells]
        top_left = self.index(min(rows), min(cols))
        bottom_right = self.index(max(rows), max(cols))
        self.dataChanged.emit(top_left, bottom_right, [
            Qt.ItemDataRole.ForegroundRole,
            Qt.ItemDataRole.ToolTipRole
        ])
        for r in set(rows):
            self._update_row_status(r)

    def mark_completed(self, cells):
        for (row, col) in cells:
            info = self._alloc.get((row, col))
            if info:
                info["status"] = "completed"
                self._alloc[(row, col)] = info
        if not cells:
            return
        rows = [r for r, _ in cells]
        cols = [c for _, c in cells]
        top_left = self.index(min(rows), min(cols))
        bottom_right = self.index(max(rows), max(cols))
        self.dataChanged.emit(top_left, bottom_right, [
            Qt.ItemDataRole.ForegroundRole,
            Qt.ItemDataRole.ToolTipRole
        ])
        for r in set(rows):
            self._update_row_status(r)

    def flag_cells(self, cells, flag_type):
        """
        Flag cells as OOS/OOT/DEV.
        This forces the text color to red.
        Initialize stage counters if not present.
        """
        for (row, col) in cells:
            info = self._alloc.get((row, col), {})
            if not info:
                # If not even allocated, allocate as placeholder or just store flag?
                # User workflow usually implies flagging an active test.
                # We'll create an entry if missing with basic "allocated" status
                info = {
                    "status": "allocated",
                    "analyst": "",
                    "date": ""
                }
            
            info["flag"] = flag_type
            info.setdefault("hypo_count", 0)
            info.setdefault("retest_count", 0)
            # Force color update
            self._alloc[(row, col)] = info

        if not cells:
            return

        rows = [r for r, _ in cells]
        cols = [c for _, c in cells]
        
        # Update Events column for these rows
        self._update_events_column_for_rows(rows)

        top_left = self.index(min(rows), min(cols))
        bottom_right = self.index(max(rows), max(cols))
        self.dataChanged.emit(top_left, bottom_right, [
            Qt.ItemDataRole.ForegroundRole,
            Qt.ItemDataRole.ToolTipRole
        ])

    def _update_events_column_for_rows(self, rows):
        """Update the 'Events' column to reflect flags in the row."""
        if self._df is None or "Events" not in self._df.columns:
            return
            
        evt_col_idx = self._df.columns.get_loc("Events")
        
        for r in set(rows):
            flags = set()
            # Scan test columns for this row
            for col in self.test_columns:
                info = self._alloc.get((r, col))
                if info and info.get("flag"):
                    flags.add(info["flag"])
            
            val = ",".join(sorted(flags)) if flags else ""
            self._df.iat[r, evt_col_idx] = val
            
            # Emit change for that cell
            idx = self.index(r, evt_col_idx)
            self.dataChanged.emit(idx, idx, [Qt.ItemDataRole.DisplayRole])

    def allocate_next_stage(self, cells, stage_type, analyst, date_str):
        """
        stage_type: "hypo" or "retest"
        Increments counter and updates label.
        """
        for (row, col) in cells:
            info = self._alloc.get((row, col))
            if not info:
                continue # Should be flagged first
            
            if stage_type == "hypo":
                info["hypo_count"] = info.get("hypo_count", 0) + 1
                count = info["hypo_count"]
                label = f"Hypo-{count}"
            else:
                info["retest_count"] = info.get("retest_count", 0) + 1
                count = info["retest_count"]
                label = f"Retest-{count}"
            
            # Save history
            history_item = {
                "analyst": info.get("analyst"),
                "date": info.get("date"),
                "status": "allocated", # Was allocated at that time
                "stage_label": info.get("stage_label", ""),
                "flag": info.get("flag")
            }
            info.setdefault("history", []).append(history_item)

            info["stage_label"] = label
            info["analyst"] = analyst
            info["date"] = date_str
            info["status"] = "allocated" # Reset to allocated if it was somehow completed
            
            self._alloc[(row, col)] = info

        if not cells:
            return

        rows = [r for r, _ in cells]
        cols = [c for _, c in cells]
        top_left = self.index(min(rows), min(cols))
        bottom_right = self.index(max(rows), max(cols))
        self.dataChanged.emit(top_left, bottom_right, [
            Qt.ItemDataRole.ToolTipRole
        ])
        for r in set(rows):
            self._update_row_status(r)

    def cells_status(self, cells):
        statuses = set()
        for (row, col) in cells:
            info = self._alloc.get((row, col))
            if info is None:
                statuses.add("unallocated")
            else:
                statuses.add(info.get("status", "allocated"))
        if len(statuses) == 1:
            return statuses.pop()
        return "mixed"

    # ---- Outside Lab Logic ----
    def send_to_outside_lab(self, cells, date_str):
        for (row, col) in cells:
            self._alloc[(row, col)] = {
                "analyst": "Outside Lab",
                "date": date_str,
                "status": "outside_sent"
            }
        
        if not cells: return
        self._emit_change_for_cells(cells)

    def mark_outside_under_analysis(self, cells):
        for (row, col) in cells:
            info = self._alloc.get((row, col))
            if info:
                info["status"] = "outside_under_analysis"
                self._alloc[(row, col)] = info
        if not cells: return
        self._emit_change_for_cells(cells)

    def mark_outside_completed(self, cells):
        for (row, col) in cells:
            info = self._alloc.get((row, col))
            if info:
                info["status"] = "outside_completed"
                self._alloc[(row, col)] = info
        if not cells: return
        self._emit_change_for_cells(cells)

    def revert_outside_status(self, cells):
        for (row, col) in cells:
            info = self._alloc.get((row, col))
            if not info: continue
            
            st = info.get("status", "")
            if st == "outside_completed":
                info["status"] = "outside_sent"
                self._alloc[(row, col)] = info
            elif st == "outside_under_analysis":
                 # Fallback: if legacy state, revert to sent
                info["status"] = "outside_sent"
                self._alloc[(row, col)] = info
            elif st == "outside_sent":
                # Revert to unallocated
                del self._alloc[(row, col)]
                
        if not cells: return
        self._emit_change_for_cells(cells)


    def _emit_change_for_cells(self, cells):
        rows = [r for r, _ in cells]
        cols = [c for _, c in cells]
        top_left = self.index(min(rows), min(cols))
        bottom_right = self.index(max(rows), max(cols))
        self.dataChanged.emit(top_left, bottom_right, [
            Qt.ItemDataRole.ForegroundRole,
            Qt.ItemDataRole.ToolTipRole,
            Qt.ItemDataRole.BackgroundRole
        ])
        for r in set(rows):
            self._update_row_status(r)


    def calculate_append_changes(self, new_df: pd.DataFrame, update_columns: list[str]) -> dict:
        """
        Calculates diff between existing data and new_df.
        Returns:
            {
                "new_rows": [row_dict, ...],
                "updates": [ {"key": k, "col": c, "old": v1, "new": v2, "row_idx": r}, ... ]
            }
        """
        if self._df.empty:
            # All new
            return {
                "new_rows": new_df.to_dict('records'),
                "updates": []
            }

        key_idx = self.get_sample_key_index()
        key_col_name = self._df.columns[key_idx]
        
        # Build map of existing keys -> row_index
        existing_keys = {}
        for idx, val in self._df[key_col_name].items():
            if pd.isna(val): continue
            k = str(val).strip()
            if k: existing_keys[k] = idx
            
        new_rows = []
        updates = []
        
        for _, row in new_df.iterrows():
             # Find key in new row (using key_col_name if present)
             if key_col_name not in row:
                 continue # Should stick to aligned DF logic
                 
             val = row[key_col_name]
             k = "" if pd.isna(val) else str(val).strip()
             
             if k and k in existing_keys:
                 # Check for updates
                 row_idx = existing_keys[k]
                 for col in update_columns:
                     if col == key_col_name: continue
                     if col not in row: continue
                     
                     new_val = row[col]
                     if pd.isna(new_val) or str(new_val).strip() == "":
                         continue # Ignore empty updates
                         
                     # Check old value
                     old_val = self._df.at[row_idx, col]
                     
                     # Normalize for comparison
                     s_new = str(new_val).strip()
                     s_old = "" if pd.isna(old_val) else str(old_val).strip()
                     
                     if s_new != s_old:
                         updates.append({
                             "key": k,
                             "col": col,
                             "old": s_old,
                             "new": s_new,
                             "row_idx": row_idx,
                             "new_raw": new_val
                         })
             else:
                 new_rows.append(row)
                 
        return {"new_rows": new_rows, "updates": updates}

    def apply_specific_changes(self, new_rows_dicts, updates_list):
        # 1. Apply Updates
        updated_count = 0
        if updates_list:
            for up in updates_list:
                r = up["row_idx"]
                c_name = up["col"]
                val = up["new_raw"]
                if c_name in self._df.columns:
                     self._df.at[r, c_name] = val
            updated_count = len(updates_list)

        # 2. Append New Rows
        added_count = 0
        if new_rows_dicts:
            new_df = pd.DataFrame(new_rows_dicts)
            # Alignment might be needed if columns differ
            # Assume aligned or rely on concat
            self.beginResetModel()
            self._df = pd.concat([self._df, new_df], ignore_index=True)
            self._ensure_status_column()
            self.detect_test_columns()
            self.endResetModel()
            added_count = len(new_df)
        else:
            # Just refresh if only updates happen
            # Could try to be granular but reset is safer for consistency
            self.beginResetModel()
            self.endResetModel()
            
        self.recompute_all_statuses()
        return {"new": added_count, "updated": updated_count}

    # ---- append/update with Sample key (LEGACY / DIRECT) ----
    def append_or_update_with_sample_key(self, new_df: pd.DataFrame,
                                         update_columns: list[str] | None = None):
        if self._df.empty:
            self.setDataFrame(new_df)
            self._ensure_status_column()
            return {"new": len(new_df), "updated": 0}

        # Determine key index dynamically for strict matching
        key_idx_existing = self.get_sample_key_index()
        
        # Also need to find key in new_df (might be same name)
        # We assume columns match generally, so use same col name
        key_col_name = self._df.columns[key_idx_existing]
        
        if key_col_name not in new_df.columns:
            # Try to resolve mismatching key names? 
            # For now, strict: If primary key column is missing in append, we can't match.
            # But usually append logic aligns columns first.
            if key_col_name not in new_df.columns:
                # Should have been handled by caller or aligned
                combined = pd.concat([self._df, new_df], ignore_index=True)
                self.beginResetModel()
                self._df = combined
                self._ensure_status_column()
                self.endResetModel()
                return {"new": len(new_df), "updated": 0}

        existing = self._df.copy()


        existing_keys: dict[str, int] = {}
        for idx, val in existing[key_col_name].items():
            if pd.isna(val):
                continue
            key_str = str(val).strip()
            if key_str and key_str not in existing_keys:
                existing_keys[key_str] = idx

        rows_to_add = []
        updated_count = 0
        update_columns = update_columns or []

        for _, row in new_df.iterrows():
            key_val = row[key_col_name] # Use valid col name
            key_str = "" if pd.isna(key_val) else str(key_val).strip()

            if key_str and key_str in existing_keys:
                idx = existing_keys[key_str]
                for col_name in update_columns:
                    if col_name in existing.columns and col_name in new_df.columns:
                        # Skip key column (don't update key with itself/empty)
                        if col_name == key_col_name:
                             continue
                        new_val = row[col_name]
                        if pd.notna(new_val):
                            existing.at[idx, col_name] = new_val
                updated_count += 1
            else:
                rows_to_add.append(row)

        if rows_to_add:
            add_df = pd.DataFrame(rows_to_add, columns=new_df.columns)
            combined = pd.concat([existing, add_df], ignore_index=True)
        else:
            combined = existing

        self.beginResetModel()
        self._df = combined
        self._ensure_status_column()
        # Columns might have changed or shifted (unlikely, but safe)
        # Columns might have changed or shifted (unlikely, but safe)
        self.detect_test_columns()     
        self.endResetModel()
        self.recompute_all_statuses()
        return {"new": len(rows_to_add), "updated": updated_count}


# ---- proxy with multi-column filters (supports both substring and exact set) ----
class MultiFilterProxyModel(QSortFilterProxyModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        # substring filters: col -> substring (lowercase) or None
        self.column_text_filters: dict[int, str | None] = {}
        # exact set filters: col -> set(lowercase strings) or None
        self.column_value_sets: dict[int, set | None] = {}

    def setTextFilterForColumn(self, column: int, substring: str | None):
        self.column_text_filters[column] = substring.strip().lower() if substring else None
        self.invalidateFilter()

    def setValueFilterForColumn(self, column: int, allowed_values: set | None):
        if allowed_values is None:
            if column in self.column_value_sets:
                del self.column_value_sets[column]
        else:
            self.column_value_sets[column] = {str(v).strip().lower() for v in allowed_values}
        self.invalidateFilter()

        if allowed_values is None:
            if column in self.column_value_sets:
                del self.column_value_sets[column]
        else:
            self.column_value_sets[column] = {str(v).strip().lower() for v in allowed_values}
        self.invalidateFilter()

    def filterAcceptsRow(self, source_row, source_parent):
        model = self.sourceModel()
        if model is None:
            return True

        # check substring filters
        for col, substr in self.column_text_filters.items():
            if not substr:
                continue
            index = model.index(source_row, col, source_parent)
            data = model.data(index, Qt.ItemDataRole.DisplayRole)
            data_str = "" if data is None else str(data).lower()
            if substr not in data_str:
                return False

        # check exact-set filters
        for col, allowed in self.column_value_sets.items():
            if allowed is None:
                continue
            if not allowed:
                return False
            index = model.index(source_row, col, source_parent)
            data = model.data(index, Qt.ItemDataRole.DisplayRole)
            data_str = "" if data is None else str(data).strip().lower()
            if data_str not in allowed:
                return False

        return True


# ---- FilterDropdown helper (Excel-style multi-select) ------------------
class FilterDropdown(QWidget):
    """
    Header label + small dropdown menu with checkable actions (All + values).
    on_change callback receives set(selected_values).
    """
    def __init__(self, header_text: str, parent=None):
        super().__init__(parent)
        self.header = QLabel(header_text)
        self.header.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.button = QToolButton()
        self.button.setText("▾")
        self.button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.menu = QMenu(self)
        self.button.setMenu(self.menu)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(2, 0, 2, 0)
        lay.setSpacing(1)
        lay.addWidget(self.header)
        lay_h = QHBoxLayout()
        lay_h.setContentsMargins(0, 0, 0, 0)
        lay_h.addWidget(self.button, 0)
        lay.addLayout(lay_h)

        self._values = []
        self._checkboxes: list[QCheckBox] = []
        self.on_change = None  # callback: fn(set_of_selected_values)

    def set_values(self, values: list[str]):
        self.menu.clear()
        self._checkboxes = []
        vals = sorted({"" if v is None else str(v).strip() for v in values})
        self._values = vals

        # "All" action
        self.all_cb = QCheckBox("All")
        self.all_cb.setChecked(True)
        all_act = QWidgetAction(self.menu)
        all_act.setDefaultWidget(self.all_cb)
        self.menu.addAction(all_act)
        self.menu.addSeparator()

        # Item actions
        for v in vals:
            label = v if v != "" else "(blank)"
            cb = QCheckBox(label)
            cb.setChecked(True)
            cb.setProperty("value", v) # store value
            
            act = QWidgetAction(self.menu)
            act.setDefaultWidget(cb)
            
            self.menu.addAction(act)
            self._checkboxes.append(cb)
            
            # Connect individual toggles
            cb.clicked.connect(self._on_item_toggled)

        # Connect "All" toggle
        self.all_cb.clicked.connect(self._on_all_toggled)

    def _on_all_toggled(self):
        checked = self.all_cb.isChecked()
        for cb in self._checkboxes:
            cb.blockSignals(True)
            cb.setChecked(checked)
            cb.blockSignals(False)
        self._emit_change()

    def _on_item_toggled(self):
        all_checked = all(cb.isChecked() for cb in self._checkboxes) if self._checkboxes else True
        self.all_cb.blockSignals(True)
        self.all_cb.setChecked(all_checked)
        self.all_cb.blockSignals(False)
        self._emit_change()

    def _emit_change(self):
        selected = {cb.property("value") for cb in self._checkboxes if cb.isChecked()}
        if self.on_change:
            self.on_change(selected)


# ---- allocation dialog ------------------------------------------------
class AllocationDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Allocate to analyst")
        layout = QFormLayout(self)

        self.analyst_combo = QComboBox(self)
        self.analyst_combo.setEditable(False)

        self.date_edit = QDateEdit(self)
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd-MMM-yy")
        self.date_edit.setDate(QDate.currentDate())
        
        # Explicitly style the calendar popup to fix visibility issues
        # matching the Allocation Matrix tab style (and global theme)
        calendar = QCalendarWidget()
        calendar.setStyleSheet("""
            QCalendarWidget {
                background-color: white; 
                color: #2d3436;
            }
            QCalendarWidget QWidget#qt_calendar_navigationbar {
                background-color: #f8f9fa;
                border-bottom: 1px solid #dfe6e9;
            }
            QCalendarWidget QAbstractItemView {
                background-color: white;
                color: #2d3436;
                selection-background-color: #6c5ce7;
                selection-color: white;
            }
            QCalendarWidget QToolButton {
                color: #2d3436;
                background-color: transparent;
                border: none;
                margin: 2px;
            }
            QCalendarWidget QToolButton:hover {
                background-color: #dfe6e9;
                border-radius: 4px;
            }
            QCalendarWidget QSpinBox {
                background-color: white;
                color: #2d3436;
            }
        """)
        self.date_edit.setCalendarWidget(calendar)

        layout.addRow("Planned date:", self.date_edit)
        layout.addRow("Analyst:", self.analyst_combo)

        self.avail_label = QLabel("")
        self.avail_label.setWordWrap(True)
        layout.addRow("Availability:", self.avail_label)

        self.date_edit.dateChanged.connect(self.update_available)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            Qt.Orientation.Horizontal,
            self
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.update_available()

    def current_date_str(self) -> str:
        return self.date_edit.date().toString("dd-MMM-yy")

    def update_available(self):
        date_str = self.current_date_str()
        names = get_available_analysts(date_str)

        self.analyst_combo.blockSignals(True)
        self.analyst_combo.clear()
        if names:
            self.analyst_combo.addItems(names)
            self.analyst_combo.setEnabled(True)
            self.avail_label.setText("Available analysts:\n" + ", ".join(names))
        else:
            self.analyst_combo.setEnabled(False)
            self.avail_label.setText("No preparator shift available for this date.")
        self.analyst_combo.blockSignals(False)

    def get_values(self):
        analyst = self.analyst_combo.currentText().strip()
        date_str = self.current_date_str()
        return analyst, date_str


# ---- Change Review Dialog ---------------------------------------------
class ChangeReviewDialog(QDialog):
    def __init__(self, changes: list[dict], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Review Updates")
        self.resize(700, 500)
        self.changes = changes
        self.approved_changes = []

        lay = QVBoxLayout(self)
        
        lbl = QLabel(f"The imported file contains updates for {len(changes)} existing fields.\n"
                     "Please review and select the changes you want to apply.")
        lay.addWidget(lbl)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Sample Key", "Field", "Current Value", "New Value", "Approve"])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        lay.addWidget(self.table)
        
        # Populate
        self.table.setRowCount(len(changes))
        self.checkboxes = []
        
        for i, change in enumerate(changes):
            # key, col, old, new
            key_item = QTableWidgetItem(str(change["key"]))
            key_item.setFlags(key_item.flags() ^ Qt.ItemFlag.ItemIsEditable)
            
            col_item = QTableWidgetItem(str(change["col"]))
            col_item.setFlags(col_item.flags() ^ Qt.ItemFlag.ItemIsEditable)
            
            old_item = QTableWidgetItem(str(change["old"]))
            old_item.setFlags(old_item.flags() ^ Qt.ItemFlag.ItemIsEditable)
            old_item.setForeground(QBrush(QColor("red")))
            
            new_item = QTableWidgetItem(str(change["new"]))
            new_item.setFlags(new_item.flags() ^ Qt.ItemFlag.ItemIsEditable)
            new_item.setForeground(QBrush(QColor("green")))
            
            # Checkbox
            chk_widget = QWidget()
            chk_lay = QHBoxLayout(chk_widget)
            chk_lay.setContentsMargins(0,0,0,0)
            chk_box = QCheckBox()
            chk_box.setChecked(True) # Default approved
            chk_lay.addWidget(chk_box)
            chk_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
            self.checkboxes.append(chk_box)
            
            self.table.setItem(i, 0, key_item)
            self.table.setItem(i, 1, col_item)
            self.table.setItem(i, 2, old_item)
            self.table.setItem(i, 3, new_item)
            self.table.setCellWidget(i, 4, chk_widget)
            
        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)

        # Buttons
        btns = QHBoxLayout()
        select_all = QPushButton("Select All")
        select_none = QPushButton("Select None")
        
        select_all.clicked.connect(self.do_select_all)
        select_none.clicked.connect(self.do_select_none)
        
        btns.addWidget(select_all)
        btns.addWidget(select_none)
        btns.addStretch()
        
        btn_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btn_box.accepted.connect(self.accept)
        btn_box.rejected.connect(self.reject)
        btns.addWidget(btn_box)
        
        lay.addLayout(btns)

    def do_select_all(self):
        for cb in self.checkboxes:
            cb.setChecked(True)
            
    def do_select_none(self):
        for cb in self.checkboxes:
            cb.setChecked(False)

    def get_approved_changes(self):
        approved = []
        for i, cb in enumerate(self.checkboxes):
            if cb.isChecked():
                approved.append(self.changes[i])
        return approved




# ---- Planner Tab (main dashboard) -------------------------------------
class PlannerTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("PlannerTab")

        self.filter_widgets: list[QWidget] = []
        self.tests_column_indices: set[int] = set()

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(12)

        # Top buttons
        btn_layout = QHBoxLayout()
        self.import_btn = QPushButton("Import / Update Data")
        self.reset_btn = QPushButton("Reset session")
        self.reload_btn = QPushButton("Reload Data")
        
        for btn in (self.import_btn, self.reset_btn, self.reload_btn):
            btn.setMinimumHeight(34)
            btn.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))

        btn_layout.addWidget(self.import_btn)
        btn_layout.addWidget(self.reset_btn)
        btn_layout.addWidget(self.reload_btn)

        self.count_lbl = QLabel("Showing 0 rows")
        self.count_lbl.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        self.count_lbl.setStyleSheet("color: #2563eb;") # Blue for visibility
        btn_layout.addWidget(self.count_lbl)
        
        btn_layout.addStretch(1)
        main_layout.addLayout(btn_layout)

        # Status Label (User Identity)
        current_user = os.getlogin().upper()
        mode_str = "READ-ONLY (Viewer)" if IS_READ_ONLY else "ADMIN (Editor)"
        color_str = "red" if IS_READ_ONLY else "green"
        
        self.status_lbl = QLabel(f"User: {current_user}  |  Mode: {mode_str}")
        self.status_lbl.setStyleSheet(f"font-weight: bold; color: {color_str}; padding: 4px;")
        self.status_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        
        # Add to button layout instead of new row to save space?
        # Let's add it to the btn_layout (which has a stretch)
        btn_layout.addWidget(self.status_lbl)

        # Read-Only UI Adjustments: Disable buttons
        if IS_READ_ONLY:
             self.import_btn.setEnabled(False)
             self.reset_btn.setEnabled(False)
             self.import_btn.setToolTip("Disabled in Read-Only Mode")
             self.reset_btn.setToolTip("Disabled in Read-Only Mode") 

        # Filter row (compact)
        self.filter_layout = QHBoxLayout()
        self.filter_layout.setContentsMargins(0, 0, 0, 0)
        self.filter_layout.setSpacing(4)
        main_layout.addLayout(self.filter_layout)

        # Table
        self.view = QTableView()
        self.view.setSelectionBehavior(QTableView.SelectionBehavior.SelectItems)
        self.view.setSelectionMode(QTableView.SelectionMode.ExtendedSelection)
        self.view.setAlternatingRowColors(True)
        self.view.setSortingEnabled(True)
        self.view.verticalHeader().setVisible(False)
        # reduced row height
        self.view.verticalHeader().setDefaultSectionSize(20)
        header = self.view.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        main_layout.addWidget(self.view, 1)

        # Models
        self.base_model = DataFrameModel()
        self.proxy_model = MultiFilterProxyModel(self)
        self.proxy_model.setSourceModel(self.base_model)
        self.view.setModel(self.proxy_model)

        # Connections
        # Connections
        self.import_btn.clicked.connect(self.import_file)
        self.reset_btn.clicked.connect(self.reset_session)
        self.reload_btn.clicked.connect(self.reload_data)

        # Count Listener
        def update_count():
            c = self.proxy_model.rowCount()
            self.count_lbl.setText(f"Showing {c} rows")
        
        # Update count when model changes layout or filters
        self.proxy_model.layoutChanged.connect(update_count)
        self.proxy_model.modelReset.connect(update_count)
        self.proxy_model.rowsInserted.connect(lambda *a: update_count())
        self.proxy_model.rowsRemoved.connect(lambda *a: update_count())
        
        # Initial count update (call after load_state usually)
        update_count()

        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.view.customContextMenuRequested.connect(self.open_context_menu)

        # Modern light theme with curves
        self.setStyleSheet("""
            QWidget#PlannerTab {
                background: #f3f4f6;
                color: #0f172a;
                font-family: 'Segoe UI', sans-serif;
                font-size: 9pt;
            }
            QTableView {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #ffffff, stop:1 #fbfdff);
                border: 1px solid #e6edf3;
                border-radius: 12px;
                padding: 8px;
                gridline-color: #e6eef6;
                selection-background-color: #2563eb;
                selection-color: #ffffff;
                alternate-background-color: #fbfbfd;
            }
            QHeaderView::section {
                background-color: #f8fafc;
                color: #0f172a;
                padding: 8px;
                border: 0px;
                border-bottom: 1px solid #e6eef6;
                font-weight: 700;
                border-top-left-radius: 8px;
                border-top-right-radius: 8px;
                border-top-right-radius: 8px;
            }
            QLineEdit {
                border-radius: 8px;
                padding: 4px 8px;
            }
            QLabel {
                font-size: 10pt;
                color: #334155;
            }
            QToolButton {
                background: transparent;
                border: none;
                font-weight: 700;
            }
        """)

        self.load_state()

    # ---- helpers ----
    @staticmethod
    def _format_dates(df: pd.DataFrame) -> pd.DataFrame:
        if df is None or df.empty:
            return df
        date_like_names = {
            "received on", "release date", "sample available on",
            "received_on", "release_date", "sample_available_on"
        }
        for col in df.columns:
            name = str(col).strip().lower()
            if name in date_like_names:
                try:
                    s = pd.to_datetime(df[col], errors="coerce")
                    df[col] = s.dt.strftime("%d-%b-%y")
                except Exception:
                    pass
        return df

    @staticmethod
    def _standardize_column_names(df: pd.DataFrame) -> pd.DataFrame:
        if df is None or df.empty:
            return df
        rename_map = {}
        for col in df.columns:
            lc = str(col).strip().lower()
            if lc in {"completed status", "status"}:
                rename_map[col] = "Status"
            elif "sfg batch" in lc:
                rename_map[col] = "Batch No."
            elif lc == "sfg batch number":
                rename_map[col] = "Batch No."
        if rename_map:
            df = df.rename(columns=rename_map)
        return df

    @staticmethod
    def _reorder_columns(df: pd.DataFrame) -> pd.DataFrame:
        if df is None or df.empty:
            return df
        cols = list(df.columns)
        if all(name in cols for name in ["Year", "Month", "Week"]):
            remaining = [c for c in cols if c not in ("Year", "Month", "Week")]
            new_order = ["Year", "Month", "Week"] + remaining
            return df[new_order]
        return df

    @staticmethod
    def _find_column(df: pd.DataFrame, candidates: list[str]) -> str | None:
        cols_lc = {str(c).strip().lower(): c for c in df.columns}
        for cand in candidates:
            if cand in cols_lc:
                return cols_lc[cand]
        return None

    @staticmethod
    def _is_filterable_header(header_text: str) -> bool:
        name = header_text.strip().lower()
        filterables = {
            "year",
            "month",
            "week",
            "sample type", "sample_type", "sampletype",
            "ar no", "ar number", "ar no.", "ar_no",
            "product", "product name", "product_name",
            "batch no", "batch number", "sfg batch no",
            "status",
            "tests", "test",
            "events"
        }
        return name in filterables

    def _detect_tests_columns(self):
        # Delegate to model
        if hasattr(self.base_model, "detect_test_columns"):
            # Ensure model has detected (it should have on load, but safe to call)
            self.base_model.detect_test_columns() 
            self.tests_column_indices = self.base_model.test_columns
            return

        self.tests_column_indices.clear()
        for col in range(self.base_model.columnCount()):
            header = str(self.base_model.headerData(
                col, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole
            ) or "")
            name = header.strip().lower()
            name_compact = name.replace(" ", "")
            if (
                name in {"tests", "test", "test name", "test_name"} or
                name_compact.startswith("test")
            ):
                self.tests_column_indices.add(col)

    # ---- persistence ----
    def save_state(self):
        if IS_READ_ONLY:
            return
            
        state = {
            "df": self.base_model._df,
            "alloc": self.base_model._alloc,
        }
        try:
            with open(STATE_FILE, "wb") as f:
                pickle.dump(state, f)
        except Exception as e:
            print("Failed to save state:", e)

    def load_state(self):
        if not os.path.exists(STATE_FILE):
            return
        try:
            with open(STATE_FILE, "rb") as f:
                state = pickle.load(f)
        except Exception as e:
            print("Failed to load state:", e)
            return

        df = state.get("df")
        if isinstance(df, pd.DataFrame):
            df = self._standardize_column_names(df)
            df = self._reorder_columns(df)
            self.base_model.setDataFrame(df)
            # setDataFrame calls detect_test_columns internally now, 
            # but we need to update PlannerTab's indices too.
            self._detect_tests_columns()
            self._build_filter_row()
            self.view.resizeColumnsToContents()
            self._apply_default_sort()

        alloc = state.get("alloc")
        if isinstance(alloc, dict):
            self.base_model._alloc = alloc
            if not self.base_model._df.empty:
                self.base_model.recompute_all_statuses()
                tl = self.base_model.index(0, 0)
                br = self.base_model.index(
                    self.base_model.rowCount() - 1,
                    self.base_model.columnCount() - 1
                )
                self.base_model.dataChanged.emit(tl, br, [
                    Qt.ItemDataRole.ForegroundRole,
                    Qt.ItemDataRole.ToolTipRole,
                    Qt.ItemDataRole.DisplayRole
                ])

    def _apply_default_sort(self):
        """
        Sorts the view by Sample Key in Descending order (Latest first).
        """
        key_idx = self.base_model.get_sample_key_index()
        # Ensure we have rows/columns
        if self.base_model.columnCount() > key_idx:
            self.view.sortByColumn(key_idx, Qt.SortOrder.DescendingOrder)

    def _validate_unique_keys(self, df: pd.DataFrame, filename: str = "Imported file") -> bool:
        """
        Checks if the DataFrame has duplicate Sample Keys.
        If found, shows a Critical Message and returns False.
        """
        # Find key col
        key_col = DataFrameModel.find_sample_key_column(df)
        if not key_col:
            # If we can't even find a key column, we probably shouldn't block, 
            # let the logic fall back (or strict block? Let's allow for now as "Logic OK" implies existing logic holds)
            # Actually user said "logic is ok" except duplicates.
            # If we can't find key, we can't check duplicates.
            return True
            
        # Check duplicates
        # Drop NAs from key check? Usually yes.
        keys = df[key_col].dropna().astype(str).str.strip()
        if keys.duplicated().any():
            dupes = keys[keys.duplicated()].unique()
            msg = "\n".join(dupes[:10]) # Show first 10
            if len(dupes) > 10:
                msg += f"\n... and {len(dupes) - 10} more."
            
            QMessageBox.critical(
                self,
                "Duplicate Keys Found",
                f"The file '{filename}' contains duplicate Sample Keys.\n"
                "Import is not allowed to prevent data corruption.\n\n"
                f"Duplicates of column '{key_col}':\n{msg}"
            )
            return False
            
        return True

    # ---- Import / append / reset ----
    def import_file(self):
        # Intelligent Import:
        # If no data -> Import directly (Update mode effectively)
        # If data exists -> ALWAYS Update mode (User validation required for changes)
        
        row_count = self.base_model.rowCount()
        if row_count == 0:
            # Empty session: direct load but treated as "append" logic for consistency?
            # Or just use the fast path replace, since no collision is possible.
            # Using replace path sets up columns better.
            self._perform_replace_import()
        else:
            # Data exists: Perform granular update
            self._perform_append_import()

    def _perform_replace_import(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Import planning sheet",
            "",
            "Excel Files (*.xlsx *.xls)"
        )
        if not path:
            return
        try:
            df = pd.read_excel(path)
            df = self._format_dates(df)
            df = self._standardize_column_names(df)
            df = self._reorder_columns(df)
            
            # Validation
            if not self._validate_unique_keys(df, "Import File"):
                return
                
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to read Excel file:\n{e}")
            return

        self.base_model.setDataFrame(df)
        self._detect_tests_columns()
        self._build_filter_row()
        self.view.resizeColumnsToContents()
        self._apply_default_sort()
        self.save_state()

    def _perform_append_import(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Update / Append planning data",
            "",
            "Excel Files (*.xlsx *.xls)"
        )
        if not path:
            return
        try:
            raw_new_df = pd.read_excel(path)
            raw_new_df = self._format_dates(raw_new_df)
            raw_new_df = self._standardize_column_names(raw_new_df)
            
            # Validation
            if not self._validate_unique_keys(raw_new_df, "Append File"):
                return

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to read Excel file:\n{e}")
            return

        existing_df = self.base_model._df
        existing_cols_check = [c for c in existing_df.columns
                               if c != DataFrameModel.STATUS_COL_NAME and c != "Released on"]
        new_cols = list(raw_new_df.columns)

        missing = [c for c in existing_cols_check if c not in new_cols]
        if missing:
             # RELAXED LOGIC: Warn but allow proceed
            reply = QMessageBox.question(
                self,
                "Column mismatch",
                "The append file is missing these columns:\n\n"
                + "\n".join(str(m) for m in missing)
                + "\n\nThese columns will be filled with empty values. Continue?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        # Prepare aligned DF
        aligned_new_df = pd.DataFrame()
        for col in existing_df.columns:
            if col == DataFrameModel.STATUS_COL_NAME:
                aligned_new_df[col] = "Pending"
            elif col == "Released on":
                 if "Released on" in raw_new_df.columns:
                    aligned_new_df[col] = raw_new_df[col]
                 else:
                    aligned_new_df[col] = "" 
            elif col in raw_new_df.columns:
                aligned_new_df[col] = raw_new_df[col]
            else:
                aligned_new_df[col] = pd.NA

        # Define updateable columns
        update_cols = []
        key_col_idx = self.base_model.get_sample_key_index()
        existing_cols = list(existing_df.columns)
        
        for col in raw_new_df.columns:
            if col == DataFrameModel.STATUS_COL_NAME: continue
            if col in existing_cols:
                if existing_cols.index(col) == key_col_idx:
                    continue
                update_cols.append(col)
        
        if "Released on" in raw_new_df.columns and "Released on" not in update_cols:
             update_cols.append("Released on")

        try:
            # 1. Calculate Changes
            change_report = self.base_model.calculate_append_changes(
                aligned_new_df,
                update_columns=update_cols
            )
            
            new_rows = change_report["new_rows"]
            updates = change_report["updates"]
            
            # 2. Review Updates if any
            final_updates = []
            if updates:
                dlg = ChangeReviewDialog(updates, self)
                if dlg.exec() == QDialog.DialogCode.Accepted:
                    final_updates = dlg.get_approved_changes()
                else:
                    # Cancel entire operation? usually yes.
                    # Or proceed with just new rows? Logic suggests import session aborted.
                    return 
            
            # 3. Apply
            if not new_rows and not final_updates:
                QMessageBox.information(self, "No Changes", "No new rows or updates found.")
                return

            stats = self.base_model.apply_specific_changes(new_rows, final_updates)
            
            self._detect_tests_columns()
            self._build_filter_row()
            self.view.resizeColumnsToContents()
            self._apply_default_sort()
            self.save_state()

            new_count = stats.get("new", 0)
            updated_count = stats.get("updated", 0)
            QMessageBox.information(
                self,
                "Import Complete",
                f"New samples added: {new_count}\nExisting samples updated: {updated_count}"
            )
        except Exception as e:
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "Import Crash", f"Critical error during import:\n{e}")

    def reset_session(self):
        if IS_READ_ONLY: return
        
        reply = QMessageBox.warning(
            self,
            "Reset session",
            "This will clear all loaded data and all allocations/completions from the planner.\n\n"
            "This action cannot be undone.\n\nDo you want to continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            # Password Protection
            pwd, ok = QInputDialog.getText(
                self, "Admin Required", "Enter Admin Password:", 
                QLineEdit.EchoMode.Password
            )
            if not ok:
                return
            if pwd != "1234":
                QMessageBox.critical(self, "Access Denied", "Incorrect password.")
                return

            self.base_model.setDataFrame(pd.DataFrame())
            self.base_model._alloc.clear()
            self._build_filter_row()
            self.view.resizeColumnsToContents()
            self.save_state() # Save empty state
            try:
                if os.path.exists(STATE_FILE):
                    os.remove(STATE_FILE)
            except Exception:
                pass

    def reload_data(self):
        """
        Manually reload data from disk (Sync).
        """
        # Allowed for everyone (Sync)
        self.load_state()
        QMessageBox.information(self, "Reloaded", "Data reloaded from network storage.")

    # ---- Filter row: both type box (line edit) and excel dropdown  -------
    def _build_filter_row(self):
        # clear existing
        while self.filter_layout.count():
            item = self.filter_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self.filter_widgets.clear()
        self.proxy_model.column_text_filters.clear()
        self.proxy_model.column_value_sets.clear()

        model_df = self.base_model._df
        if model_df is None or model_df.empty:
            return

        for col in range(self.base_model.columnCount()):
            header_text = str(self.base_model.headerData(
                col,
                Qt.Orientation.Horizontal,
                Qt.ItemDataRole.DisplayRole
            ) or "")

            if not self._is_filterable_header(header_text):
                continue

            # container: label + text filter + dropdown
            container = QWidget()
            layout_v = QVBoxLayout(container)
            layout_v.setContentsMargins(0, 0, 0, 0)
            layout_v.setSpacing(1)

            font_small = QFont("Segoe UI", 8)

            label = QLabel(header_text)
            label.setFont(font_small)
            label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            layout_v.addWidget(label)

            # horizontal row: line edit + dropdown
            row_layout = QHBoxLayout()
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(2)

            # text filter (type)
            txt = QLineEdit()
            txt.setFont(font_small)
            txt.setPlaceholderText("Filter...")
            txt.setFixedWidth(85)
            txt.textChanged.connect(lambda text, c=col: self.proxy_model.setTextFilterForColumn(c, text))
            row_layout.addWidget(txt)

            # dropdown filter (excel-style multi-select)
            fd = FilterDropdown("", self)
            # populate with unique values from source model
            vals = []
            try:
                for r in range(len(model_df)):
                    v = model_df.iat[r, col]
                    vals.append(v if not pd.isna(v) else "")
            except Exception:
                vals = []
            fd.set_values(vals)

            def make_on_change(c, values_list):
                def on_change(selected_set):
                    unique_set = {str(v).strip().lower() for v in values_list}
                    sel_lc = {str(v).strip().lower() for v in selected_set}
                    if sel_lc == unique_set or not sel_lc:
                        self.proxy_model.setValueFilterForColumn(c, None)
                    else:
                        self.proxy_model.setValueFilterForColumn(c, sel_lc)
                return on_change

            fd.on_change = make_on_change(col, vals)
            fd.setFixedWidth(35)
            row_layout.addWidget(fd)
            layout_v.addLayout(row_layout)

            container.setFixedWidth(125)
            self.filter_layout.addWidget(container)
            self.filter_widgets.append(container)

        self.filter_layout.addStretch(1)

    # ---- Selection & context menu (only Tests col, ignore blanks) ----
    def _get_selected_source_cells(self):
        indexes = self.view.selectionModel().selectedIndexes()
        if not indexes:
            return []
        cells = set()
        for idx in indexes:
            src = self.proxy_model.mapToSource(idx)
            if src.isValid():
                cells.add((src.row(), src.column()))
        return sorted(cells)

    def open_context_menu(self, position):
        if IS_READ_ONLY:
             menu = QMenu(self)
             act = QAction("Read-Only Mode: Actions Disabled", self)
             act.setEnabled(False)
             menu.addAction(act)
             menu.exec(self.view.viewport().mapToGlobal(position))
             return

        all_cells = self._get_selected_source_cells()
        if not all_cells:
            return

        # 1. Check for single-column text editing
        col_indices = {c for _, c in all_cells}
        if len(col_indices) == 1:
            c = list(col_indices)[0]
            header = str(self.base_model.headerData(c, Qt.Orientation.Horizontal)).strip().lower()
            
            # Map fuzzy lower case to Display Name
            editable_map = {
                "tentative receive date": "Tentative Receive date",
                "received on": "Received on", 
                "actual received on": "Actual Received on",
                "batch": "Batch No",
                "released on": "Released on",
                 "product name": "Product Name"
            }
            
            matched_label = None
            for key in editable_map:
                if key in header:
                    matched_label = editable_map[key]
                    break
            
            if matched_label:
                menu = QMenu(self)
                act_edit = QAction(f"Edit {matched_label}...", self)
                act_edit.triggered.connect(lambda: self.edit_cell_value(all_cells))
                menu.addAction(act_edit)
                menu.exec(self.view.viewport().mapToGlobal(position))
                return

        if not self.tests_column_indices:
            QMessageBox.warning(self, "Tests column not detected",
                                "Tests columns (Test1, Test2, ...) could not be detected. Allocation is disabled.")
            return

        non_test_cells = [(r, c) for (r, c) in all_cells if c not in self.tests_column_indices]
        if non_test_cells:
            QMessageBox.warning(self, "Invalid selection",
                                "Please select only cells in Test columns (Test1, Test2, ...) to allocate / complete.")
            return

        cells = []
        for (r, c) in all_cells:
            val = self.base_model._df.iat[r, c]
            if pd.isna(val):
                continue
            if str(val).strip() == "":
                continue
            cells.append((r, c))

        if not cells:
            QMessageBox.warning(self, "No tests",
                                "Selected area contains only blank cells in Test columns. Nothing to allocate.")
            return

        status = self.base_model.cells_status(cells)
        menu = QMenu(self)

        if status == "mixed":
            act_error = QAction(
                "Selection contains multiple statuses. Please select only unallocated OR only allocated tests.",
                self
            )
            act_error.setEnabled(False)
            menu.addAction(act_error)
        elif status == "unallocated":
            act_alloc = QAction("Allocate to analyst…", self)
            act_alloc.triggered.connect(lambda: self.allocate_selected(cells))
            menu.addAction(act_alloc)

            # Outside Lab Action
            act_outside = QAction("Send to outside testing lab...", self)
            act_outside.triggered.connect(lambda: self.send_to_outside_lab_selected(cells))
            menu.addAction(act_outside)

        elif status == "allocated":
            # Check if flagged
            is_flagged = False
            flag_type = ""
            for (r, c) in cells:
                info = self.base_model._alloc.get((r, c), {})
                if info.get("flag"):
                    is_flagged = True
                    flag_type = info["flag"]
                    break
            
            if is_flagged:
                # OOS/OOT mode
                
                # Dynamic labels for next stage
                # We need to peek at one cell to guess the next number (simplification: assume uniform selection)
                first_r, first_c = cells[0]
                first_info = self.base_model._alloc.get((first_r, first_c), {})
                next_hypo = first_info.get("hypo_count", 0) + 1
                next_retest = first_info.get("retest_count", 0) + 1

                act_hypo = QAction(f"Allocate Hypo-{next_hypo}...", self)
                act_hypo.triggered.connect(lambda: self.allocate_next_stage_selected("hypo", cells))
                menu.addAction(act_hypo)

                act_retest = QAction(f"Allocate Retest-{next_retest}...", self)
                act_retest.triggered.connect(lambda: self.allocate_next_stage_selected("retest", cells))
                menu.addAction(act_retest)

                menu.addSeparator()
                act_complete = QAction("Mark completed", self)
                act_complete.triggered.connect(lambda: self.mark_completed_selected(cells))
                menu.addAction(act_complete)

            else:
                # Standard mode
                # Flagging submenu
                flag_menu = menu.addMenu("Flag issue >")
                
                act_oos = QAction("Flag as OOS", self)
                act_oos.triggered.connect(lambda: self.flag_selected("OOS", cells))
                flag_menu.addAction(act_oos)

                act_oot = QAction("Flag as OOT", self)
                act_oot.triggered.connect(lambda: self.flag_selected("OOT", cells))
                flag_menu.addAction(act_oot)

                act_dev = QAction("Flag as DEV", self)
                act_dev.triggered.connect(lambda: self.flag_selected("DEV", cells))
                flag_menu.addAction(act_dev)

                menu.addSeparator()
                
                act_complete = QAction("Mark completed", self)
                act_complete.triggered.connect(lambda: self.mark_completed_selected(cells))
                menu.addAction(act_complete)

                # Re-allocation
                menu.addSeparator()
                act_realloc = QAction("Change allocation...", self)
                act_realloc.triggered.connect(lambda: self.allocate_selected(cells))
                menu.addAction(act_realloc)
        elif status == "outside_sent":
            act_comp = QAction("Mark Completed", self)
            act_comp.triggered.connect(lambda: self.mark_outside_completed_selected(cells))
            menu.addAction(act_comp)
            
            menu.addSeparator()
            act_revert = QAction("Revert to Unallocated", self)
            act_revert.triggered.connect(lambda: self.revert_outside_selected(cells))
            menu.addAction(act_revert)

        elif status == "outside_completed":
            act_revert = QAction("Revert to Sent", self)
            act_revert.triggered.connect(lambda: self.revert_outside_selected(cells))
            menu.addAction(act_revert)


        else:
            act_done = QAction("All selected tests are already completed", self)
            act_done.setEnabled(False)
            menu.addAction(act_done)

        menu.exec(self.view.viewport().mapToGlobal(position))

    def allocate_selected(self, cells):
        dlg = AllocationDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        analyst, date_str = dlg.get_values()
        if not analyst or not date_str:
            QMessageBox.warning(self, "Missing data", "Please choose a date and analyst.")
            return
        if not is_analyst_available(analyst, date_str):
            QMessageBox.warning(
                self,
                "Analyst not available",
                f"{analyst} is not available on {date_str} (OFF/L/H/X or no shift)."
            )
            return
        self.base_model.allocate_cells(cells, analyst, date_str)
        self.save_state()

    def mark_completed_selected(self, cells):
        self.base_model.mark_completed(cells)
        self.save_state()

    def flag_selected(self, flag_type, cells):
        self.base_model.flag_cells(cells, flag_type)
        self.save_state()

    def edit_cell_value(self, cells):
        if not cells: return
        r, c = cells[0] # Use first cell to determine column type
        index = self.base_model.index(r, c)
        
        header = str(self.base_model.headerData(c, Qt.Orientation.Horizontal)).strip().lower()
        is_date = any(x in header for x in ["date", "received", "released", "completed"]) and "batch" not in header
        
        current_val = self.base_model.data(index, Qt.ItemDataRole.DisplayRole)
        
        new_value = None
        ok = False

        if is_date:
            # Calendar Dialog
            dlg = QDialog(self)
            dlg.setWindowTitle("Select Date")
            layout = QVBoxLayout(dlg)
            cal = QCalendarWidget()
            cal.setGridVisible(True)
            cal.setStyleSheet("""
                QCalendarWidget {
                    background-color: white; 
                    color: #2d3436;
                }
                QCalendarWidget QWidget#qt_calendar_navigationbar {
                    background-color: #f8f9fa;
                    border-bottom: 1px solid #dfe6e9;
                }
                QCalendarWidget QAbstractItemView {
                    background-color: white;
                    color: #2d3436;
                    selection-background-color: #6c5ce7;
                    selection-color: white;
                }
                QCalendarWidget QToolButton {
                    color: #2d3436;
                    background-color: transparent;
                    border: none;
                    margin: 2px;
                }
                QCalendarWidget QToolButton:hover {
                    background-color: #dfe6e9;
                    border-radius: 4px;
                }
                QCalendarWidget QSpinBox {
                    background-color: white;
                    color: #2d3436;
                }
            """)
            
            # Try setting current date
            try:
                curr_dt = pd.to_datetime(current_val, dayfirst=True)
                if not pd.isna(curr_dt):
                    cal.setSelectedDate(QDate(curr_dt.year, curr_dt.month, curr_dt.day))
                else:
                    cal.setSelectedDate(QDate.currentDate())
            except:
                cal.setSelectedDate(QDate.currentDate())

            layout.addWidget(cal)
            btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
            btns.accepted.connect(dlg.accept)
            btns.rejected.connect(dlg.reject)
            layout.addWidget(btns)
            
            if dlg.exec() == QDialog.DialogCode.Accepted:
                new_value = cal.selectedDate().toString("yyyy-MM-dd HH:mm:ss") # Store as standard format?
                # User asked to CHANGE FORMAT. But underlying data is usually TS.
                # data() handles display format. 
                # Let's save as standard ISO or TS to allow sorting.
                # Wait, "change it to DD-MM-YY". If I save as string DD-MM-YY, sorting breaks.
                # Better to save as timestamp, display as DD-MM-YY.
                # But Excel import might be string.
                # I will save as datetime object (via pandas) or string.
                # Let's use string-friendly format for pandas: 'YYYY-MM-DD'.
                new_value = cal.selectedDate().toString("yyyy-MM-dd")
                ok = True
        else:
            # Text Input
            from PyQt6.QtWidgets import QInputDialog
            text, ok = QInputDialog.getText(self, "Edit Value", "Enter new value:", text=current_val)
            if ok:
                new_value = text
        
        if ok and new_value is not None:
            # Apply to ALL selected cells
            for (curr_r, curr_c) in cells:
                idx = self.base_model.index(curr_r, curr_c)
                self.base_model.setData(idx, new_value, Qt.ItemDataRole.EditRole)

    def allocate_next_stage_selected(self, stage_type, cells):
        dlg = AllocationDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        analyst, date_str = dlg.get_values()
        if not analyst or not date_str:
            QMessageBox.warning(self, "Missing data", "Please choose a date and analyst.")
            return
        if not is_analyst_available(analyst, date_str):
            QMessageBox.warning(
                self,
                "Analyst not available",
                f"{analyst} is not available on {date_str} (OFF/L/H/X or no shift)."
            )
            return

        self.base_model.allocate_next_stage(cells, stage_type, analyst, date_str)
        self.save_state()

    def send_to_outside_lab_selected(self, cells):
        # Ask for date
        dlg = QDialog(self)
        dlg.setWindowTitle("Send to Outside Lab")
        lay = QVBoxLayout(dlg)
        
        lay.addWidget(QLabel("Date sent:"))
        date_edit = QDateEdit()
        date_edit.setCalendarPopup(True)
        date_edit.setDisplayFormat("dd-MMM-yy")
        date_edit.setDate(QDate.currentDate())
        # Fix dark mode issue in calendar
        date_edit.setStyleSheet("""
            QCalendarWidget QWidget {
                color: black;
                background-color: white;
            }
            QCalendarWidget QToolButton {
                color: black;
                background-color: #e0e0e0;
            }
            QCalendarWidget QMenu {
                color: black;
                background-color: white;
            }
        """)
        lay.addWidget(date_edit)
        
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        lay.addWidget(btns)
        
        if dlg.exec() == QDialog.DialogCode.Accepted:
            date_str = date_edit.date().toString("dd-MMM-yy")
            self.base_model.send_to_outside_lab(cells, date_str)
            self.save_state()

    def mark_outside_under_analysis_selected(self, cells):
        self.base_model.mark_outside_under_analysis(cells)
        self.save_state()

    def mark_outside_completed_selected(self, cells):
        self.base_model.mark_outside_completed(cells)
        self.save_state()

    def revert_outside_selected(self, cells):
        self.base_model.revert_outside_status(cells)
        self.save_state()



# ---- Allocation Matrix Tab --------------------------------------------
class AllocationMatrixTab(QWidget):
    def __init__(self, planner_tab: PlannerTab, kitting_tab: 'KittingTab' = None, parent=None):
        super().__init__(parent)
        self.planner_tab = planner_tab
        self.kitting_tab = kitting_tab
        self.model = SimpleDFModel(mode="plain")

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(12)

        top_layout = QHBoxLayout()
        self.start_date = QDateEdit(self)
        self.end_date = QDateEdit(self)
        for d in (self.start_date, self.end_date):
            d.setCalendarPopup(True)
            d.setDisplayFormat("dd-MMM-yy")
        today = QDate.currentDate()
        self.start_date.setDate(today.addDays(-7))
        self.end_date.setDate(today.addDays(7))

        self.refresh_btn = QPushButton("Show allocation")
        self.export_btn = QPushButton("Export to Excel")
        self.print_date = QDateEdit(self)
        self.print_date.setCalendarPopup(True)
        self.print_date.setDisplayFormat("dd-MMM-yy")
        self.print_date.setDate(today)
        self.print_btn = QPushButton("Print Allocation Report")
        self.print_kitting_btn = QPushButton("Print Kitting Card")

        top_layout.addWidget(QLabel("From"))
        top_layout.addWidget(self.start_date)
        top_layout.addWidget(QLabel("To"))
        top_layout.addWidget(self.end_date)
        top_layout.addWidget(self.refresh_btn)
        top_layout.addStretch(1)
        top_layout.addWidget(QLabel("Report date"))
        top_layout.addWidget(self.print_date)
        top_layout.addWidget(self.print_btn)
        top_layout.addWidget(self.print_kitting_btn)
        top_layout.addWidget(self.export_btn)
        main_layout.addLayout(top_layout)

        self.view = QTableView()
        self.view.setModel(self.model)
        self.view.setWordWrap(True)
        self.view.verticalHeader().setVisible(True)
        header = self.view.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.view.resizeRowsToContents()
        main_layout.addWidget(self.view, 1)

        self.refresh_btn.clicked.connect(self.update_matrix)
        self.export_btn.clicked.connect(self.export_excel)
        self.print_btn.clicked.connect(self.print_report)
        self.print_kitting_btn.clicked.connect(self.print_kitting_card)

    def _build_matrix_df(self, start_qdate: QDate, end_qdate: QDate) -> pd.DataFrame:
        alloc = self.planner_tab.base_model._alloc
        base_df = self.planner_tab.base_model._df
        if not alloc or base_df is None or base_df.empty:
            return pd.DataFrame()

        start_dt = pd.to_datetime(start_qdate.toString("dd-MMM-yy"))
        end_dt = pd.to_datetime(end_qdate.toString("dd-MMM-yy"))

        def find_col(candidates):
            return PlannerTab._find_column(base_df, candidates)

        week_col = find_col(["week"])
        sample_col = find_col(["sample type", "sample_type", "sampletype"])
        product_col = find_col(["product", "product name", "product_name"])
        batch_col = find_col(["batch no", "batch number", "sfg batch no", "batch", "batch_no", "batch no."])

        by_key: dict[tuple[str, str], list[str]] = {}

        for (row, col), info in alloc.items():
            # Gather all items to process: current + history
            items_to_process = [info]
            if "history" in info:
                items_to_process.extend(info["history"])

            for item in items_to_process:
                analyst = item.get("analyst")
                date_str = item.get("date")
                if not analyst or not date_str:
                    continue
                try:
                    dt = pd.to_datetime(date_str, errors="coerce")
                except Exception:
                    continue
                if dt is pd.NaT or not (start_dt <= dt <= end_dt):
                    continue

                if row < 0 or row >= len(base_df) or col < 0 or col >= base_df.shape[1]:
                    continue
                test_val = base_df.iat[row, col]
                if pd.isna(test_val) or str(test_val).strip() == "":
                    continue
    
                def safe(v):
                    return "" if pd.isna(v) else str(v).strip()
    
                week_val = base_df[week_col].iat[row] if week_col else ""
                sample_val = base_df[sample_col].iat[row] if sample_col else ""
                prod_val = base_df[product_col].iat[row] if product_col else ""
                batch_val = base_df[batch_col].iat[row] if batch_col else ""
    
                text = f"{safe(week_val)} - {safe(sample_val)} - {safe(prod_val)} - {safe(batch_val)} - {safe(test_val)}"
                if item.get("stage_label"):
                    text += f" ({item['stage_label']})"
                key = (analyst, dt.strftime("%d-%b-%y"))
                by_key.setdefault(key, []).append(text)

        if not by_key:
            return pd.DataFrame()

        analysts = sorted({k[0] for k in by_key.keys()})
        dates = sorted({k[1] for k in by_key.keys()}, key=lambda s: pd.to_datetime(s, errors="coerce"))
        df = pd.DataFrame("", index=analysts, columns=dates)

        for (analyst, date_str), items in by_key.items():
            df.at[analyst, date_str] = "\n".join(items)

        return df

    def update_matrix(self):
        df = self._build_matrix_df(self.start_date.date(), self.end_date.date())
        self.model.setDataFrame(df)
        self.view.resizeColumnsToContents()
        self.view.resizeRowsToContents()

    def export_excel(self):
        df = self.model._df
        if df.empty:
            QMessageBox.information(self, "No data", "No allocation data to export.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export allocation to Excel",
            "",
            "Excel Files (*.xlsx)"
        )
        if not path:
            return
        if not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        try:
            df.to_excel(path, index=True)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to export:\n{e}")
        else:
            QMessageBox.information(self, "Export complete", f"Saved to:\n{path}")

    def print_report(self):
        try:
            alloc = self.planner_tab.base_model._alloc
            base_df = self.planner_tab.base_model._df
            if not alloc or base_df is None or base_df.empty:
                QMessageBox.information(self, "No data", "No allocation data to print.")
                return
            
            # Get selected date string
            target_date = self.print_date.date().toString("dd-MMM-yy")

            # Helper to safely get cell text
            def safe_txt(r, c):
                val = base_df.iat[r, c]
                return "" if pd.isna(val) else str(val).strip()

            # Find column indices (integers)
            def find_col_idx(candidates):
                col_name = PlannerTab._find_column(base_df, candidates)
                if col_name is not None and col_name in base_df.columns:
                    return base_df.columns.get_loc(col_name)
                return None

            col_w = find_col_idx(["week"])
            col_s = find_col_idx(["sample type", "sample_type", "sampletype"])
            col_p = find_col_idx(["product", "product name", "product_name"])
            col_b = find_col_idx(["batch no", "batch number", "sfg batch no", "batch", "batch_no", "batch no."])

            # Group data by analyst
            # Structure: analyst -> { "texts": [list of strings], "statuses": set() }
            by_analyst = {}

            # Iterate over all allocations
            for (row, col), info in alloc.items():
                items_to_process = [info]
                if "history" in info:
                    items_to_process.extend(info.get("history", []))

                # For this cell, check all its history stages + current stage
                for item in items_to_process:
                    analyst = item.get("analyst")
                    date_str = item.get("date")
                    status = item.get("status", "allocated")
                    
                    # Filter by date and validity
                    if not analyst or date_str != target_date:
                        continue
                        
                    # Validate row/col bounds
                    if row < 0 or row >= len(base_df) or col < 0 or col >= base_df.shape[1]:
                        continue
                        
                    # Get test name
                    test_name = safe_txt(row, col)
                    if not test_name:
                        continue

                    # Build sample description
                    parts = []
                    if col_w is not None: parts.append(safe_txt(row, col_w))
                    if col_s is not None: parts.append(safe_txt(row, col_s))
                    if col_p is not None: parts.append(safe_txt(row, col_p))
                    if col_b is not None: parts.append(safe_txt(row, col_b))
                    parts.append(test_name)
                    
                    # Remove empty parts and join
                    full_text = " - ".join([p for p in parts if p])
                    
                    # Append stage label (Hypo/Retest)
                    if item.get("stage_label"):
                        full_text += f" ({item['stage_label']})"

                    # Add to group
                    if analyst not in by_analyst:
                        by_analyst[analyst] = {"texts": [], "statuses": set()}
                    
                    by_analyst[analyst]["texts"].append(full_text)
                    by_analyst[analyst]["statuses"].add(status)

            if not by_analyst:
                QMessageBox.information(self, "No data", f"No allocations found for date: {target_date}")
                return

            # Build HTML
            html_parts = [
                "<html><head><style>",
                "body { font-family: 'Segoe UI', sans-serif; }",
                "table { border-collapse: collapse; width: 100%; font-size: 10pt; }",
                "th { border: 1px solid #000; padding: 4px; background-color: #f0f0f0; text-align: left; }",
                "td { border: 1px solid #000; padding: 4px; vertical-align: top; }",
                ".sample-list { font-size: 9pt; }",
                "</style></head><body>",
                f"<h2>Allocation Report - {target_date}</h2>",
                "<table>",
                "<thead><tr>",
                "<th width='15%'>Analyst</th>",
                "<th width='10%'>Shift</th>",
                "<th width='10%'>Status</th>",
                "<th width='40%'>Allocated samples</th>",
                "<th width='15%'>Section In-Charge Remark</th>",
                "<th width='10%'>Handover</th>",
                "</tr></thead><tbody>"
            ]

            sorted_analysts = sorted(by_analyst.keys())
            for analyst in sorted_analysts:
                data = by_analyst[analyst]
                
                # Determine overall status
                st_set = data["statuses"]
                if st_set == {"completed"}:
                    status_str = "Completed"
                elif st_set == {"allocated"}:
                    status_str = "Allocated"
                else:
                    status_str = "Under analysis"
                
                # Get shift code (default empty)
                shift_code = SHIFT_DATA.get((analyst, target_date), "")
                
                # Format samples list
                samples_html = "<br/>".join(data["texts"])
                
                row_html = (
                    f"<tr>"
                    f"<td><b>{analyst}</b></td>"
                    f"<td>{shift_code}</td>"
                    f"<td>{status_str}</td>"
                    f"<td class='sample-list'>{samples_html}</td>"
                    f"<td>&nbsp;</td>" # Remark
                    f"<td>&nbsp;</td>" # Handover
                    f"</tr>"
                )
                html_parts.append(row_html)

            html_parts.append("</tbody></table></body></html>")
            full_html = "\n".join(html_parts)

            # Print Dialog
            printer = QPrinter(QPrinter.PrinterMode.HighResolution)
            printer.setPageOrientation(QPageLayout.Orientation.Landscape)
            
            dlg = QPrintDialog(printer, self)
            if dlg.exec() == QDialog.DialogCode.Accepted:
                doc = QTextDocument()
                doc.setDefaultStyleSheet("body { font-family: Segoe UI; }")
                doc.setHtml(full_html)
                doc.print(printer)

        except Exception as e:
            QMessageBox.critical(self, "Print Error", f"An error occurred while printing:\n{str(e)}")
            import traceback
            traceback.print_exc()

    def print_kitting_card(self):
        try:
            alloc = self.planner_tab.base_model._alloc
            base_df = self.planner_tab.base_model._df
            kitting_df = self.kitting_tab.model._df if self.kitting_tab else None

            if not alloc or base_df is None or base_df.empty:
                QMessageBox.information(self, "No data", "No allocation data to print.")
                return

            if kitting_df is None or kitting_df.empty:
                rows = len(kitting_df) if kitting_df is not None else "None"
                has_tab = self.kitting_tab is not None
                QMessageBox.warning(self, "No Kitting Data", 
                    f"Kitting data is not loaded.\n(Debug: Tab={has_tab}, Rows={rows})\n\nPlease go to the 'Kitting' tab and click 'Update' to upload/load your Kitting Card file.")
                return

            # --- Target Date ---
            target_date = self.print_date.date().toString("dd-MMM-yy")

            # --- Identify Columns in Planner ---
            def find_col_idx(candidates):
                col_name = PlannerTab._find_column(base_df, candidates)
                if col_name is not None and col_name in base_df.columns:
                    return base_df.columns.get_loc(col_name)
                return None

            col_prod = find_col_idx(["product", "product name", "product_name"])
            col_code = find_col_idx(["code", "material code", "item code", "material_code", "product code"])
            
            kitting_cols = kitting_df.columns.tolist()
            if len(kitting_cols) < 4:
                 QMessageBox.warning(self, "Invalid Kitting Data", "Kitting data does not have enough columns.")
                 return

            # --- Identify Columns in Kitting ---
            k_col_code = None
            k_col_val = None
            k_col_vol = None
            
            for i, c in enumerate(kitting_cols):
                cl = str(c).strip().lower()
                if cl == "code": k_col_code = c
                if cl == "value": k_col_val = c
                if "volumtric type" in cl or "volumetric type" in cl:
                     k_col_vol = c
            
            # Fallback for Volumetric Type if not found by name
            if not k_col_vol and len(kitting_cols) > 4:
                 # Assumes standard structure: Code, Name, Attr, Value, Volumetric Type...
                 k_col_vol = kitting_cols[4]

            if not k_col_code or not k_col_val:
                 QMessageBox.warning(self, "Invalid Kitting Data", "Could not find 'Code' or 'Value' columns in Kitting file.")
                 return

            # Build map
            kitting_map = {}
            
            def normalize_key(val):
                s = str(val).strip().lower()
                if s.endswith(".0"):
                    s = s[:-2]
                return s

            for idx, row in kitting_df.iterrows():
                c_val = normalize_key(row[k_col_code])
                t_val = str(row[k_col_val]).strip().lower()
                if c_val and t_val:
                    kitting_map[(c_val, t_val)] = row

            # --- Collect Allocated Rows (Raw) ---
            # We will group by (Product Name, Test Name, Analyst) to aggregate batches
            # Key: (Product Name, Test Name, Analyst)
            # Value: item count
            grouped_data = {}
            
            # Helper to extract numeric volumetric value
            def parse_volumetric(val_str):
                import re
                if not val_str: return 0.0
                # Extract first float number found
                match = re.search(r"(\d+(\.\d+)?)", val_str)
                if match:
                    return float(match.group(1))
                return 0.0

            for (row, col), info in alloc.items():
                items_to_process = [info]
                if "history" in info:
                    items_to_process.extend(info.get("history", []))

                for item in items_to_process:
                    analyst = item.get("analyst")
                    date_str = item.get("date")
                    if not analyst or date_str != target_date:
                        continue
                        
                    if row < 0 or row >= len(base_df) or col < 0 or col >= base_df.shape[1]:
                        continue

                    # Basic Info
                    test_name_raw = str(base_df.iat[row, col]).strip()
                    if not test_name_raw: 
                        continue
                    
                    analyst_name = analyst
                    prod_name = str(base_df.iat[row, col_prod]).strip() if col_prod is not None else ""
                    mat_code = str(base_df.iat[row, col_code]).strip() if col_code is not None else ""
                    
                    # Group Key
                    # We group by Product + Test + Analyst (so if multiple analysts do same test, they are separate)
                    # User asked to "display only one row", likely per product-test combination.
                    # Assuming same analyst for simplicity or if different analysts do same batch it splits.
                    # Let's group by (Analyst, Product Name, Test Name) to be safe for assignment sheet.
                    group_key = (analyst_name, prod_name, test_name_raw)
                    
                    if group_key not in grouped_data:
                        # Initialize group
                        grouped_data[group_key] = {
                            "count": 0,
                            "mat_code": mat_code,
                            "k_row": None,
                            "missing_kitting": False
                        }
                    
                    grouped_data[group_key]["count"] += 1
                    
                    # Store Kitting info (only need to do once per group really, but refreshing is fine)
                    # Store Kitting info (only need to look up once)
                    if grouped_data[group_key]["count"] == 1:
                        norm_code = normalize_key(mat_code)
                        test_lower = test_name_raw.lower()
                        k_row = kitting_map.get((norm_code, test_lower))
                        grouped_data[group_key]["k_row"] = k_row
                        grouped_data[group_key]["missing_kitting"] = (k_row is None)

            if not grouped_data:
                QMessageBox.information(self, "No data", f"No matching allocations found for Kitting Card on {target_date}.")
                return

            # --- Generate Final Rows ---
            report_rows = []
            import re
            
            for (analyst, prod, test), data in grouped_data.items():
                count = data["count"]
                k_row = data.get("k_row")
                
                vol_val = ""
                req_lines = []
                
                if k_row is not None:
                    # Volumetric Type
                    if k_col_vol:
                        val = k_row[k_col_vol]
                        vol_val = "" if pd.isna(val) else str(val).strip()
                    
                    # Requirements
                    for c_name in kitting_cols:
                        if c_name in [k_col_code, k_col_val, k_col_vol, "Attribute", "Product Name"]:
                            continue
                        
                        val = k_row[c_name]
                        if pd.isna(val) or str(val).strip() == "":
                            continue
                        
                        val_str = str(val).strip()
                        
                        # Apply Multiplication for specific columns
                        c_lower = c_name.lower()
                        should_multiply = False
                        if "sample volumetric" in c_lower: should_multiply = True
                        if "syringe filter" in c_lower: should_multiply = True
                        if "syringe (nos)" in c_lower: should_multiply = True
                        
                        if should_multiply and count > 1:
                            try:
                                # Try parsing as direct float first
                                f_val = float(val)
                                new_val = f_val * count
                                if new_val.is_integer():
                                    val_str = str(int(new_val))
                                else:
                                    val_str = str(new_val)
                            except ValueError:
                                # Try extracting first number from string
                                match = re.search(r"(\d+(\.\d+)?)", val_str)
                                if match:
                                    num_txt = match.group(1)
                                    num_part = float(num_txt)
                                    new_num = num_part * count
                                    if new_num.is_integer():
                                        new_num_str = str(int(new_num))
                                    else:
                                        new_num_str = str(new_num)
                                    # Replace the first occurrence of the number
                                    val_str = val_str.replace(num_txt, new_num_str, 1)

                        req_lines.append(f"<b>{c_name}</b>: {val_str}")

                row_data = {
                    "_meta_missing": data["missing_kitting"],
                    "Analyst": analyst,
                    "Product Name": prod,
                    "Test": test,
                    "Volumetric Type": vol_val,
                    "No. of Batches": str(count),
                    "Requirement": "<br>".join(req_lines)
                }
                report_rows.append(row_data)

            # --- Generate HTML ---
            # Enforce specific column order
            all_keys = ["Analyst", "Product Name", "Test", "Volumetric Type", "No. of Batches", "Requirement"]
            
            html_parts = [
                "<html><head><style>",
                "body { font-family: 'Segoe UI', sans-serif; font-size: 8pt; }",
                "table { border-collapse: collapse; width: 100%; }",
                "th { border: 1px solid #000; padding: 4px; background-color: #f0f0f0; text-align: left; font-size: 8pt; }",
                "td { border: 1px solid #000; padding: 4px; vertical-align: top; font-size: 8pt; }",
                ".missing { color: red; background-color: #fff1f2; }", 
                "</style></head><body>",
                f"<h2>Kitting Card Report - {target_date}</h2>",
                "<table>",
                "<thead><tr>"
            ]
            
            for k in all_keys:
                html_parts.append(f"<th>{k}</th>")
            html_parts.append("</tr></thead><tbody>")
            
            for r in report_rows:
                missing = r.get("_meta_missing", False)
                row_class = "class='missing'" if missing else ""
                
                html_parts.append(f"<tr {row_class}>")
                for k in all_keys:
                    val = r.get(k, "")
                    html_parts.append(f"<td>{val}</td>")
                html_parts.append("</tr>")
                
            html_parts.append("</tbody></table></body></html>")
            full_html = "\n".join(html_parts)
            
            # Print Dialog (Landscape preferred for many columns)
            printer = QPrinter(QPrinter.PrinterMode.HighResolution)
            printer.setPageOrientation(QPageLayout.Orientation.Landscape)
            
            dlg = QPrintDialog(printer, self)
            if dlg.exec() == QDialog.DialogCode.Accepted:
                doc = QTextDocument()
                doc.setDefaultStyleSheet("body { font-family: Segoe UI; }")
                doc.setHtml(full_html)
                doc.print(printer)

        except Exception as e:
            QMessageBox.critical(self, "Kitting Print Error", f"An error occurred:\n{str(e)}")
            import traceback
            traceback.print_exc()


# ---- Other Tabs (unchanged) ...




# ---- Simple bar chart widget (Qt painter) ------------------------------



# ---- Analytics Tab -----------------------------------------------------
class AnalyticsTab(QWidget):
    def __init__(self, planner_tab: PlannerTab, parent=None):
        super().__init__(parent)
        self.planner_tab = planner_tab

        self.model_type_status = SimpleDFModel()
        self.model_week_status = SimpleDFModel()

        # Layouts
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(10)

        # Filters: Year & Month
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("Year:"))
        self.year_combo = QComboBox()
        filter_layout.addWidget(self.year_combo)
        filter_layout.addWidget(QLabel("Month:"))
        self.month_combo = QComboBox()
        filter_layout.addWidget(self.month_combo)
        self.refresh_btn = QPushButton("Refresh analytics")
        filter_layout.addWidget(self.refresh_btn)
        filter_layout.addStretch(1)
        main_layout.addLayout(filter_layout)

        # Tabs for different analytics views
        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)

        # Tab 1: Project Overview (Existing)
        self.tab_overview = QWidget()
        self._init_overview_ui()
        self.tabs.addTab(self.tab_overview, "Project Overview")

        # Tab 2: Analyst Performance (New)
        self.tab_performance = QWidget()
        self._init_performance_ui()
        self.tabs.addTab(self.tab_performance, "Analyst Performance")

        # Connect signals
        self.refresh_btn.clicked.connect(self.refresh_all)
        self.year_combo.currentIndexChanged.connect(self.refresh_all)
        self.month_combo.currentIndexChanged.connect(self.refresh_all)

        self.populate_year_month()
        self.refresh_all()

    def _init_overview_ui(self):
        layout = QVBoxLayout(self.tab_overview)
        
        # 1. Plan Progress Section
        progress_group = QWidget()
        pg_layout = QHBoxLayout(progress_group)
        pg_layout.setContentsMargins(0,0,0,0)
        
        self.lbl_progress = QLabel("Plan Progress: 0 / 0 (0%)")
        self.lbl_progress.setStyleSheet("font-weight: bold; font-size: 14px;")
        pg_layout.addWidget(self.lbl_progress)
        
        pg_layout.addStretch(1)
        
        self.lbl_tat_summary = QLabel("Avg TAT: N/A")
        self.lbl_tat_summary.setStyleSheet("font-weight: bold; color: #2563eb;")
        pg_layout.addWidget(self.lbl_tat_summary)
        
        layout.addWidget(progress_group)

        # 2. Main Tables Area (Status & TAT)
        tables_layout = QHBoxLayout()

        # Status by Sample Type
        type_layout = QVBoxLayout()
        type_layout.addWidget(QLabel("Samples by Status"))
        self.view_type = QTableView()
        self.view_type.setModel(self.model_type_status)
        self.view_type.verticalHeader().setVisible(False)
        self.view_type.horizontalHeader().setStretchLastSection(True)
        type_layout.addWidget(self.view_type)
        tables_layout.addLayout(type_layout, 1)

        # TAT Table
        tat_layout = QVBoxLayout()
        tat_layout.addWidget(QLabel("Turnaround Time (Days)"))
        self.table_tat = QTableWidget()
        self.table_tat.setColumnCount(2)
        self.table_tat.setHorizontalHeaderLabels(["Sample Type", "Avg Days"])
        self.table_tat.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        tat_layout.addWidget(self.table_tat)
        tables_layout.addLayout(tat_layout, 1)

        layout.addLayout(tables_layout, 2)

        # 3. Bottom: Status Summary Dashboard
        summary_group = QWidget()
        summary_group.setStyleSheet("background-color: #f1f5f9; border-radius: 8px;")
        sg_layout = QHBoxLayout(summary_group)
        sg_layout.setContentsMargins(16, 16, 16, 16)
        
        # Helper to create metric card
        def create_card(title, value_lbl_ref):
            card = QVBoxLayout()
            t = QLabel(title)
            t.setStyleSheet("color: #64748b; font-size: 14px; font-weight: bold;")
            v = QLabel("0")
            v.setStyleSheet("color: #0f172a; font-size: 24px; font-weight: bold;")
            card.addWidget(t, 0, Qt.AlignmentFlag.AlignCenter)
            card.addWidget(v, 0, Qt.AlignmentFlag.AlignCenter)
            value_lbl_ref.append(v)
            return card

        self.lbl_summary_vals = []
        
        # 1- Pending
        sg_layout.addLayout(create_card("TOTAL PENDING", self.lbl_summary_vals))
        # 2- Allocated
        sg_layout.addLayout(create_card("IN PROGRESS", self.lbl_summary_vals))
        # 3- Completed
        sg_layout.addLayout(create_card("COMPLETED", self.lbl_summary_vals))
        # 4- Total Flags
        sg_layout.addLayout(create_card("TOTAL FLAGS", self.lbl_summary_vals))
        
        layout.addWidget(summary_group, 1)

    def _init_performance_ui(self):
        layout = QVBoxLayout(self.tab_performance)
        layout.setSpacing(12)

        # Table 1: Tests & Batches
        layout.addWidget(QLabel("<b>Analyst Productivity & Availability</b>"))
        self.table_prod = QTableWidget()
        self.table_prod.setColumnCount(4) # Added Days Avail
        self.table_prod.setHorizontalHeaderLabels(["Analyst", "Tests (Cells)", "Batches (Unique)", "Days Avail"])
        self.table_prod.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table_prod)

        # Table 2: Quality Flags
        layout.addWidget(QLabel("<b>Quality Flags (OOS / OOT / DEV)</b>"))
        self.table_quality = QTableWidget()
        self.table_quality.setColumnCount(4)
        self.table_quality.setHorizontalHeaderLabels(["Analyst", "OOS", "OOT", "DEV"])
        self.table_quality.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table_quality)

    def _get_filtered_df(self):
        df = self.planner_tab.base_model._df
        if df is None or df.empty:
            return df

        year = self.year_combo.currentText()
        month = self.month_combo.currentText()

        f = df.copy()
        mask = pd.Series(True, index=f.index)
        
        # We need to filter based on date columns if Year/Month cols don't exist?
        # The original code assumed "Year" and "Month" columns existed in the DF. 
        # If they don't, the filter does nothing. Assuming they are derived columns or exist.
        if "Year" in f.columns and year and year != "All":
            mask &= (f["Year"].astype(str) == year)
        if "Month" in f.columns and month and month != "All":
            mask &= (f["Month"].astype(str) == month)
            
        return f[mask]

    def populate_year_month(self):
        df = self.planner_tab.base_model._df
        years = ["All"]
        months = ["All"]
        if df is not None and not df.empty:
            if "Year" in df.columns:
                years += sorted({str(v) for v in df["Year"].dropna().unique()})
            if "Month" in df.columns:
                months += sorted({str(v) for v in df["Month"].dropna().unique()})
        self.year_combo.clear()
        self.year_combo.addItems(years)
        self.month_combo.clear()
        self.month_combo.addItems(months)

    def refresh_all(self):
        self.refresh_plan_progress()
        self.refresh_status_by_type()
        self.refresh_tat_stats()
        self.refresh_summary_counters()
        self.refresh_performance_stats()

    def _find_col(self, df: pd.DataFrame, candidates: list[str]) -> str | None:
        cols_lc = {str(c).strip().lower(): c for c in df.columns}
        for cand in candidates:
            if cand in cols_lc:
                return cols_lc[cand]
        return None

    def refresh_plan_progress(self):
        df = self._get_filtered_df()
        if df is None or df.empty:
            self.lbl_progress.setText("Plan Progress: No Data")
            return
            
        status_col = DataFrameModel.STATUS_COL_NAME
        if status_col not in df.columns:
            self.lbl_progress.setText("Plan Progress: N/A")
            return
            
        total = len(df)
        completed = len(df[df[status_col].astype(str).str.lower() == "completed"])
        pct = (completed / total * 100) if total > 0 else 0
        
        self.lbl_progress.setText(f"Plan Progress: {completed} / {total} ({int(pct)}%)")

    def refresh_tat_stats(self):
        df = self._get_filtered_df()
        if df is None or df.empty:
            self.table_tat.setRowCount(0)
            self.lbl_tat_summary.setText("Avg TAT: N/A")
            return

        # Identify columns
        rec_col = self._find_col(df, ["received on", "received date", "date received", "actual received on"])
        rel_col = self._find_col(df, ["released on", "released date", "date released", "completed on"])
        sample_col = self._find_col(df, ["sample type", "sample_type"])

        if not rec_col or not rel_col:
            self.table_tat.setRowCount(0)
            self.lbl_tat_summary.setText("Avg TAT: N/A")
            return

        # Calculate TAT
        try:
            rec_dt = pd.to_datetime(df[rec_col], errors="coerce")
            rel_dt = pd.to_datetime(df[rel_col], errors="coerce")
            
            # TAT in days
            valid = rec_dt.notna() & rel_dt.notna()
            tat_days = (rel_dt[valid] - rec_dt[valid]).dt.days
            
            if len(tat_days) == 0:
                self.table_tat.setRowCount(0)
                self.lbl_tat_summary.setText("Avg TAT: 0 days")
                return

            overall_avg = tat_days.mean()
            self.lbl_tat_summary.setText(f"Avg TAT: {overall_avg:.1f} days")

            # Group by sample type if possible
            if sample_col:
                tmp = pd.DataFrame({
                    "type": df.loc[valid, sample_col], 
                    "tat": tat_days
                })
                tmp["type"] = tmp["type"].astype(str).replace("nan", "Unknown")
                
                grp = tmp.groupby("type")["tat"].mean()
                
                self.table_tat.setRowCount(len(grp))
                for r, (stype, avg) in enumerate(grp.items()):
                    self.table_tat.setItem(r, 0, QTableWidgetItem(str(stype)))
                    self.table_tat.setItem(r, 1, QTableWidgetItem(f"{avg:.1f}"))
            else:
                self.table_tat.setRowCount(1)
                self.table_tat.setItem(0, 0, QTableWidgetItem("All Samples"))
                self.table_tat.setItem(0, 1, QTableWidgetItem(f"{overall_avg:.1f}"))

        except Exception as e:
            print("TAT Calc error:", e)
            self.table_tat.setRowCount(0)

    def refresh_summary_counters(self):
        df = self._get_filtered_df()
        alloc = self.planner_tab.base_model._alloc
        
        # Defaults
        pending = 0
        allocated = 0
        completed = 0
        total_flags = 0
        
        if df is not None and not df.empty:
            status_col = DataFrameModel.STATUS_COL_NAME if DataFrameModel.STATUS_COL_NAME in df.columns else None
            if status_col:
                s_lc = df[status_col].astype(str).str.lower().fillna("")
                pending = len(df[~s_lc.isin(["allocated", "completed", "released"])]) # Heuristic
                # A better way for Pending: Total - (Allocated + Completed)
                # But "Allocated" status in DF might not be updated until saved?
                # Let's rely on 'status' column values mostly.
                # Common statuses: "Pending", "Allocated", "Completed", "Released"
                
                completed = len(df[s_lc.isin(["completed", "released"])])
                allocated = len(df[s_lc == "allocated"])
                
                # 'Pending' might be empty string or 'Pending'
                pending = len(df) - completed - allocated
                if pending < 0: pending = 0
        
        # Count Flags (OOS/OOT/DEV) in the filtered period
        # Alloc dictionary has flags.
        if alloc:
            # We need to filter alloc items by date again
            for (row, col), info in alloc.items():
                date_str = info.get("date")
                if not self._is_date_in_filter(date_str):
                    continue
                
                # Check history too?
                # If we want "Total Flag EVENTS", we should check history.
                # If we want "Current Flags in system", we check current state.
                # "Total Flags... per month" implies events.
                items = [info]
                if "history" in info:
                    items.extend(info["history"])
                    
                for item in items:
                    d_str = item.get("date")
                    if not self._is_date_in_filter(d_str):
                        continue
                    flag = item.get("flag")
                    if flag in ["OOS", "OOT", "DEV"]:
                        total_flags += 1

        # Update labels
        # 0: Pending, 1: In Progress, 2: Completed, 3: Flags
        if len(self.lbl_summary_vals) >= 4:
            self.lbl_summary_vals[0].setText(str(pending))
            self.lbl_summary_vals[1].setText(str(allocated))
            self.lbl_summary_vals[2].setText(str(completed))
            self.lbl_summary_vals[3].setText(str(total_flags))

    def refresh_status_by_type(self):
        df = self._get_filtered_df()
        if df is None or df.empty:
            self.model_type_status.setDataFrame(pd.DataFrame())
            return
        status_col = DataFrameModel.STATUS_COL_NAME if DataFrameModel.STATUS_COL_NAME in df.columns else None
        if not status_col:
            self.model_type_status.setDataFrame(pd.DataFrame())
            return
        sample_col = self._find_col(df, ["sample type", "sample_type", "sampletype"])
        if not sample_col:
            self.model_type_status.setDataFrame(pd.DataFrame())
            return
        try:
            g = df.groupby([sample_col, status_col]).size().unstack(fill_value=0).reset_index()
            g = g.rename(columns={sample_col: "Sample type"})
            self.model_type_status.setDataFrame(g)
            self.view_type.resizeColumnsToContents()
        except:
             self.model_type_status.setDataFrame(pd.DataFrame())

    def refresh_status_by_week(self):
        df = self._get_filtered_df()
        if df is None or df.empty:
            self.model_week_status.setDataFrame(pd.DataFrame())
            return
        status_col = DataFrameModel.STATUS_COL_NAME if DataFrameModel.STATUS_COL_NAME in df.columns else None
        if not status_col:
            self.model_week_status.setDataFrame(pd.DataFrame())
            return
        week_col = self._find_col(df, ["week"])
        if not week_col:
            self.model_week_status.setDataFrame(pd.DataFrame())
            return
        try:
            g = df.groupby([week_col, status_col]).size().unstack(fill_value=0).reset_index()
            g = g.rename(columns={week_col: "Week"})
            self.model_week_status.setDataFrame(g)
            self.view_week.resizeColumnsToContents()
        except:
            self.model_week_status.setDataFrame(pd.DataFrame())


    def refresh_analysts_available(self):
        year = self.year_combo.currentText()
        month = self.month_combo.currentText()

        available = set()
        for (name, d), shift in SHIFT_DATA.items():
            if not shift: continue
            code = str(shift).strip().upper()
            if code in UNAVAILABLE_CODES: continue
            
            if not self._is_date_in_filter(d, use_month_year=(year, month)):
                continue
                
            available.add(name)

        self.label_analysts_avail.setText(f"Analysts available: {len(available)}")

    def refresh_performance_stats(self):
        # New KPIs: Tests (Cells), Batches, Quality Flags
        base_df = self.planner_tab.base_model._df
        alloc = self.planner_tab.base_model._alloc
        if base_df is None or base_df.empty or not alloc:
            self.table_prod.setRowCount(0)
            self.table_quality.setRowCount(0)
            return

        perf_data = {} # {analyst: {tests: 0, batches: set()}}
        flag_data = {} # {analyst: {OOS: 0, OOT: 0, DEV: 0}}
        
        batch_col_idx = -1
        # Find batch column
        candidates = ["batch no", "batch", "batch_no", "batch number", "sfg batch no", "batch no.", "lot no", "lot number", "ar no", "ar number"]
        cols_lc = {str(c).strip().lower(): i for i, c in enumerate(base_df.columns)}
        for c in candidates:
            if c in cols_lc:
                batch_col_idx = cols_lc[c]
                break

        for (row, col), info in alloc.items():
            # Process current + history
            items = [info]
            if "history" in info:
                # History is list of dicts
                items.extend(info["history"])
                
            for item in items:
                analyst = item.get("analyst")
                date_str = item.get("date")
                if not analyst or not date_str:
                    continue
                
                # Check filter
                if not self._is_date_in_filter(date_str):
                    continue
                    
                # Init
                if analyst not in perf_data: 
                    perf_data[analyst] = {"tests": 0, "batches": set()}
                if analyst not in flag_data:
                    flag_data[analyst] = {"OOS": 0, "OOT": 0, "DEV": 0}
                    
                perf_data[analyst]["tests"] += 1
                if batch_col_idx != -1 and 0 <= row < len(base_df):
                    val = base_df.iat[row, batch_col_idx]
                    if not pd.isna(val):
                        perf_data[analyst]["batches"].add(str(val).strip())
                        
                # Flags
                flag = item.get("flag")
                if flag in ["OOS", "OOT", "DEV"]:
                    flag_data[analyst][flag] += 1
        
        # Calculate Days Available
        days_avail_map = self._calculate_days_available()

        # Fill Tables
        self._fill_table(self.table_prod, perf_data, "prod", days_avail_map)
        self._fill_table(self.table_quality, flag_data, "qual")

    def _calculate_days_available(self) -> dict[str, int]:
        year = self.year_combo.currentText()
        month = self.month_combo.currentText()
        
        counts = {}
        
        for (name, d), shift in SHIFT_DATA.items():
            if not shift: continue
            code = str(shift).strip().upper()
            if code in UNAVAILABLE_CODES: continue
            
            # Check filter
            if not self._is_date_in_filter(d, use_month_year=(year, month)):
                continue
                
            counts[name] = counts.get(name, 0) + 1
            
        return counts

    def _is_date_in_filter(self, date_str, use_month_year=None):
        if not date_str: return False
        
        if use_month_year:
            year_filter, month_filter = use_month_year
        else:
            year_filter = self.year_combo.currentText()
            month_filter = self.month_combo.currentText()

        if year_filter == "All" and month_filter == "All":
            return True

        try:
            # parsing can be slow, but volume usually low
            dt = pd.to_datetime(date_str, errors="coerce")
            if pd.isna(dt): return False
            
            if year_filter != "All":
                if str(dt.year) != year_filter:
                    return False
            if month_filter != "All":
                # Check Name (Dec, December) or Number (12)
                m_str = str(dt.month)
                m_name = dt.strftime("%b") # Dec
                m_full = dt.strftime("%B") # December
                if month_filter not in [m_str, m_name, m_full]:
                    return False
            return True
        except:
            return False

    def _fill_table(self, table, data, mode, extra_map=None):
        table.setRowCount(0)
        analysts = sorted(data.keys())
        table.setRowCount(len(analysts))
        for r, name in enumerate(analysts):
            table.setItem(r, 0, QTableWidgetItem(str(name)))
            
            if mode == "prod":
                tests = data[name]["tests"]
                batches = len(data[name]["batches"])
                days = extra_map.get(name, 0) if extra_map else 0
                
                table.setItem(r, 1, QTableWidgetItem(str(tests)))
                table.setItem(r, 2, QTableWidgetItem(str(batches)))
                table.setItem(r, 3, QTableWidgetItem(str(days)))
            else:
                oos = data[name]["OOS"]
                oot = data[name]["OOT"]
                dev = data[name]["DEV"]
                
                item_oos = QTableWidgetItem(str(oos))
                if oos > 0: item_oos.setForeground(QBrush(QColor("#ef4444"))) # Red
                table.setItem(r, 1, item_oos)
                
                item_oot = QTableWidgetItem(str(oot))
                if oot > 0: item_oot.setForeground(QBrush(QColor("#f97316"))) # Orange
                table.setItem(r, 2, item_oot)
                
                item_dev = QTableWidgetItem(str(dev))
                if dev > 0: item_dev.setForeground(QBrush(QColor("#eab308"))) # Yellow
                table.setItem(r, 3, item_dev)


# ---- Analyst Availability Tab -----------------------------------------
class AvailabilityTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.model = SimpleDFModel(mode="shifts")

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(12)

        top_layout = QHBoxLayout()
        self.upload_btn = QPushButton("Upload shift schedule (Preparators)")
        if IS_READ_ONLY:
            self.upload_btn.setEnabled(False)
            self.upload_btn.setToolTip("Disabled in Read-Only Mode")
        top_layout.addWidget(self.upload_btn)
        top_layout.addStretch(1)
        main_layout.addLayout(top_layout)

        self.view = QTableView()
        self.view.setModel(self.model)
        self.view.verticalHeader().setVisible(True)
        header = self.view.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        main_layout.addWidget(self.view, 1)

        self.upload_btn.clicked.connect(self.upload_shift)

        self.refresh_matrix()

    def upload_shift(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Upload shift schedule",
            "",
            "Excel Files (*.xlsx *.xls)"
        )
        if not path:
            return
        try:
            df = pd.read_excel(path, header=2)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to read shift Excel:\n{e}")
            return

        if df.shape[1] <= 7:
            QMessageBox.warning(
                self,
                "Invalid format",
                "Shift file should have: name in column B, role in D, and shifts from column H onwards."
            )
            return

        name_idx = 1  # B
        role_idx = 3  # D
        date_start_idx = 7  # H onwards
        date_columns = list(range(date_start_idx, df.shape[1]))

        added = 0
        for _, row in df.iterrows():
            name_val = row.iloc[name_idx]
            role_val = row.iloc[role_idx]

            name = "" if pd.isna(name_val) else str(name_val).strip()
            role = "" if pd.isna(role_val) else str(role_val).strip().lower()

            if not name or "prep" not in role:
                continue

            for col_idx in date_columns:
                header_val = df.columns[col_idx]
                date_label = normalize_date_str(header_val)

                shift_val = row.iloc[col_idx]
                if pd.isna(shift_val):
                    continue
                shift_code = str(shift_val).strip().upper()
                if not shift_code:
                    continue

                SHIFT_DATA[(name, date_label)] = shift_code
                added += 1

        if added == 0:
            QMessageBox.information(self, "No data", "No preparator shift data found.")
        else:
            QMessageBox.information(self, "Shift data updated",
                                    f"Imported/updated {added} shift cells.")

        save_shift_state()
        self.refresh_matrix()

    def refresh_matrix(self):
        load_shift_state()
        df = build_shift_matrix_df()
        self.model.setDataFrame(df)
        self.view.resizeColumnsToContents()
        self.view.resizeRowsToContents()




# ---- Vertical Header View ---------------------------------------------
class VerticalHeaderView(QHeaderView):
    def __init__(self, orientation, parent=None):
        super().__init__(orientation, parent)
        self.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)

    def sizeHint(self):
        # We need more height for vertical text
        return QSize(0, 200)  # Increased from 120 to 200

    def paintSection(self, painter, rect, logicalIndex):
        painter.save()
        # Draw background (standard gray)
        painter.fillRect(rect, QColor("#e0e0e0"))
        # Draw border
        painter.setPen(QColor("#a0a0a0"))
        painter.drawRect(rect)

        # Draw text
        data = self.model().headerData(logicalIndex, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole)
        if data:
            painter.translate(rect.left(), rect.bottom())
            painter.rotate(-90)
            
            # Draw text in the rotated coordinate system
            # Text starts at (0, 0) which is now (left, bottom) of original rect
            # We want it centered vertically in the band (which is now horizontal height)
            # and left-aligned (which is now bottom-up)
            
            # Available width for text is the original header height (approx 120 -> 200)
            # Available height for text is the column width (rect.width())
            
            text_rect = QRectF(5, 0, 190, rect.width()) 
            # 5px padding from bottom
            
            painter.setPen(Qt.GlobalColor.black)
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, str(data))
            
        painter.restore()


# ---- Status Delegate (Pills) ------------------------------------------
class StatusDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index):
        # Data is the text
        text = index.data(Qt.ItemDataRole.DisplayRole)
        if not text:
            return
        
        text = str(text)
        
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # Determine color based on text (Subtle Pastel Theme)
        bg_color = QColor("#f9fafb") # gray-50
        txt_color = QColor("#111827") # gray-900
        
        t_lower = text.lower()
        if "alloc" in t_lower:
            bg_color = QColor("#f0f9ff") # Sky-50
            txt_color = QColor("#0c4a6e")
        elif "under" in t_lower:
            bg_color = QColor("#fffff0") # Ivory
            txt_color = QColor("#713f12")
        elif "comp" in t_lower:
            bg_color = QColor("#f0fdf4") # Green-50
            txt_color = QColor("#14532d")
        elif "sent" in t_lower or "outside" in t_lower:
            bg_color = QColor("#fff7ed") # Orange-50
            txt_color = QColor("#7c2d12")
        elif "oos" in t_lower or "oot" in t_lower or "dev" in t_lower:
             bg_color = QColor("#fff1f2") # Rose-50
             txt_color = QColor("#881337")

        # Draw background (pill)
        rect = option.rect
        # add padding
        pill_rect = rect.adjusted(4, 4, -4, -4)
        
        path = QPainterPath()
        path.addRoundedRect(QRectF(pill_rect), 10, 10)
        
        painter.fillPath(path, bg_color)
        
        # Draw text centered
        painter.setPen(txt_color)
        painter.drawText(pill_rect, Qt.AlignmentFlag.AlignCenter, text)
        
        painter.restore()



# ---- Kitting Tab ------------------------------------------------------
class KittingTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.base_model = SimpleDFModel(mode="plain")
        self.proxy_model = MultiFilterProxyModel(self)
        self.proxy_model.setSourceModel(self.base_model)
        
        # New: List to track filter widgets so we can clear them on update
        self.filter_widgets = []
        
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(12)

        # Top bar
        top_layout = QHBoxLayout()
        self.update_btn = QPushButton("Update (Reload from Excel)")
        # Make button distinct/primary style - BLUE
        if IS_READ_ONLY:
            self.update_btn.setEnabled(False)
            self.update_btn.setToolTip("Disabled in Read-Only Mode")
            
        top_layout.addWidget(self.update_btn)
        
        # Filter Layout (added next to or below buttons?)
        # Let's put it below buttons to mimic PlannerTab style, or inline if few?
        # PlannerTab puts it below. Let's add a separate layout for filters.
        top_layout.addStretch(1)
        main_layout.addLayout(top_layout)

        # Filter Container
        self.filter_layout = QHBoxLayout()
        self.filter_layout.setContentsMargins(0, 0, 0, 0)
        self.filter_layout.setSpacing(10)
        main_layout.addLayout(self.filter_layout)

        # Table
        self.view = QTableView()
        self.view.setModel(self.proxy_model) # Use proxy
        self.view.setAlternatingRowColors(True)
        # Standard styling is inherited from global stylesheet or application style, 
        # but let's ensure it looks consistent
        self.view.verticalHeader().setVisible(False)
        self.view.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.view.horizontalHeader().setStretchLastSection(True)
        main_layout.addWidget(self.view, 1)

        self.update_btn.clicked.connect(self.choose_and_load_file)

        # Initial load (try default file silently)
        self.load_default_file()
    
    # Expose model property for compatibility with other tabs trying to access .model._df
    @property
    def model(self):
        return self.base_model

    def load_default_file(self):
        filename = "Copy of Kitting card.xlsx"
        paths_to_try = [
            Path(filename),
            Path(__file__).parent / filename,
            Path(os.getcwd()) / filename
        ]
        found_path = None
        for p in paths_to_try:
            if p.exists():
                found_path = p
                break
        
        if found_path:
            self._read_and_display(found_path)

    def choose_and_load_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Kitting Excel File",
            "",
            "Excel Files (*.xlsx *.xls)"
        )
        if not path:
            return
        
        self._read_and_display(Path(path), show_success=True)

    def _read_and_display(self, path: Path, show_success=False):
        try:
            df = pd.read_excel(path)
            # Basic cleanup if needed (e.g. fill na)
            df = df.fillna("")
            self.base_model.setDataFrame(df)
            
            # Apply Vertical Header
            v_header = VerticalHeaderView(Qt.Orientation.Horizontal, self.view)
            self.view.setHorizontalHeader(v_header)
            
            # Identify "Volumetric Type" column index
            vol_idx = -1
            for i, col in enumerate(df.columns):
                c_str = str(col).strip().lower()
                if "volumetric type" in c_str or "volumtric type" in c_str:
                    vol_idx = i
                    break
            
            # If not found, maybe default to index 4 (Code, Prod, Attr, Value, Vol...)
            if vol_idx == -1 and len(df.columns) >= 5:
                vol_idx = 4
            
            # Resize Columns
            for i in range(len(df.columns)):
                if vol_idx != -1 and i > vol_idx:
                    self.view.setColumnWidth(i, 35) # Narrow width for attributes
                else:
                    self.view.resizeColumnToContents(i)
                    # Ensure minimum width for readability
                    if self.view.columnWidth(i) < 50:
                         self.view.setColumnWidth(i, 50)

            # Build Filters
            self._build_filters(df)
            
            if show_success:
                 QMessageBox.information(self, "Success", "Kitting data updated successfully.")

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load Kitting Excel:\n{e}")

    def _build_filters(self, df: pd.DataFrame):
        # Clear existing
        for w in self.filter_widgets:
            w.deleteLater()
        self.filter_widgets.clear()
        
        while self.filter_layout.count():
            item = self.filter_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        self.proxy_model.column_text_filters.clear()
        self.proxy_model.column_value_sets.clear()
        self.proxy_model.invalidateFilter()
        
        # We only want filters for "Code" and "Product Name"
        # Let's find their indices
        target_cols = {}
        for i, col in enumerate(df.columns):
            c_str = str(col).strip().lower()
            if "code" in c_str or "material code" in c_str:
                if "code" not in target_cols: target_cols["code"] = i
            if "product" in c_str or "product name" in c_str:
                if "product" not in target_cols: target_cols["product"] = i
        
        # Build widgets
        for key, col_idx in target_cols.items():
            col_name = df.columns[col_idx]
            
            # Container
            container = QWidget()
            layout_v = QVBoxLayout(container)
            layout_v.setContentsMargins(0, 0, 0, 0)
            layout_v.setSpacing(2)
            
            # Label
            lbl = QLabel(f"Filter {col_name}:")
            lbl.setStyleSheet("font-weight: bold; color: #555;")
            layout_v.addWidget(lbl)
            
            # Text Input (QLineEdit)
            txt = QLineEdit()
            txt.setPlaceholderText(f"Type to filter {col_name}...")
            txt.setClearButtonEnabled(True) # Adds a small 'x' to clear
            
            # Connect
            # Need to capture col_idx in a closure
            txt.textChanged.connect(lambda text, c=col_idx: self.proxy_model.setTextFilterForColumn(c, text))
            
            layout_v.addWidget(txt)
            
            container.setFixedWidth(200) # Slightly wider for typing
            self.filter_layout.addWidget(container)
            self.filter_widgets.append(container) # store to delete later

        self.filter_layout.addStretch(1)

# ---- Outside Lab Tab --------------------------------------------------
class OutsideLabTab(QWidget):
    def __init__(self, planner_tab: PlannerTab, parent=None):
        super().__init__(parent)
        self.planner_tab = planner_tab
        self.model = SimpleDFModel(mode="plain")

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(12)

        top_layout = QHBoxLayout()
        self.refresh_btn = QPushButton("Refresh List")
        self.export_btn = QPushButton("Export to Excel")
        
        top_layout.addWidget(self.refresh_btn)
        top_layout.addWidget(self.export_btn)
        top_layout.addStretch(1)
        main_layout.addLayout(top_layout)

        self.view = QTableView()
        self.view.setModel(self.model)
        self.view.verticalHeader().setVisible(True)
        header = self.view.horizontalHeader()
        header.setStretchLastSection(True)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        main_layout.addWidget(self.view, 1)

        self.refresh_btn.clicked.connect(self.update_view)
        self.export_btn.clicked.connect(self.export_excel)

    def _build_outside_df(self) -> pd.DataFrame:
        alloc = self.planner_tab.base_model._alloc
        base_df = self.planner_tab.base_model._df
        if not alloc or base_df is None or base_df.empty:
            return pd.DataFrame()

        def find_col(candidates):
            return PlannerTab._find_column(base_df, candidates)

        week_col = find_col(["week"])
        sample_col = find_col(["sample type", "sample_type", "sampletype"])
        product_col = find_col(["product", "product name", "product_name"])
        batch_col = find_col(["batch no", "batch number", "sfg batch no", "batch", "batch_no", "batch no."])

        rows = []
        
        # Iterate all allocations
        for (row, col), info in alloc.items():
            if info.get("analyst") != "Outside Lab":
                continue
            
            # Validate row/col
            if row < 0 or row >= len(base_df) or col < 0 or col >= base_df.shape[1]:
                continue
            
            date_sent = info.get("date", "")
            status_code = info.get("status", "")
            
            # Map status code to readable
            status_map = {
                "outside_sent": "Sent",
                "outside_under_analysis": "Under Analysis",
                "outside_completed": "Completed"
            }
            readable_status = status_map.get(status_code, status_code)
            
            # Get cell values
            test_val = base_df.iat[row, col]
            if pd.isna(test_val) or str(test_val).strip() == "":
                continue
                
            def safe(v): return "" if pd.isna(v) else str(v).strip()

            week_val = base_df[week_col].iat[row] if week_col else ""
            sample_val = base_df[sample_col].iat[row] if sample_col else ""
            prod_val = base_df[product_col].iat[row] if product_col else ""
            batch_val = base_df[batch_col].iat[row] if batch_col else ""
            
            rows.append({
                "Date Sent": date_sent,
                "Week": safe(week_val),
                "Sample Type": safe(sample_val),
                "Product": safe(prod_val),
                "Batch No": safe(batch_val),
                "Test": safe(test_val),
                "Status": readable_status
            })

        if not rows:
            return pd.DataFrame(columns=["Date Sent", "Week", "Sample Type", "Product", "Batch No", "Test", "Status"])
            
        df = pd.DataFrame(rows)
        
        # Group by common fields to aggregate Tests
        # We aggregate Test and Status with comma separation
        group_keys = ["Date Sent", "Week", "Sample Type", "Product", "Batch No"]
        
        # Helper to join unique values
        def join_unique(series):
            unique_vals = sorted({str(s) for s in series if s})
            return ", ".join(unique_vals)

        try:
            df = df.groupby(group_keys, as_index=False).agg({
                "Test": join_unique,
                "Status": join_unique
            })
        except Exception as e:
            print(f"Grouping failed: {e}")
            # Fallback to original if grouping fails (unlikely)
            pass

        # Sort by Date Sent desc
        try:
             df["_dt"] = pd.to_datetime(df["Date Sent"], errors='coerce')
             df = df.sort_values(by="_dt", ascending=False).drop(columns=["_dt"])
        except:
             pass
             
        return df

    def update_view(self):
        df = self._build_outside_df()
        self.model.setDataFrame(df)
        self.view.resizeColumnsToContents()
        
        # Apply Delegate to "Status" column
        # Find index of "Status"
        cols = df.columns.tolist()
        if "Status" in cols:
            idx = cols.index("Status")
            self.view.setItemDelegateForColumn(idx, StatusDelegate(self.view))


    def export_excel(self):
        df = self.model._df
        if df.empty:
            QMessageBox.information(self, "No data", "No outside lab data to export.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Outside Lab List",
            "",
            "Excel Files (*.xlsx)"
        )
        if not path:
            return
        if not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        try:
            df.to_excel(path, index=False)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to export:\n{e}")
        else:
            QMessageBox.information(self, "Export complete", f"Saved to:\n{path}")


# ---- Main window ------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        title_suffix = " (Read-Only)" if IS_READ_ONLY else ""
        self.setWindowTitle("QC Alloc Planner v3" + title_suffix)
        self.resize(1400, 880)

        load_shift_state()

        central_widget = QWidget()

        self.setCentralWidget(central_widget)
        
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Sidebar
        self.sidebar = QListWidget()
        self.sidebar.setFixedWidth(240)
        self.sidebar.setFrameShape(QListWidget.Shape.NoFrame)
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.viewport().setAutoFillBackground(False)
        
        # Add Navigation Items
        nav_items = [
            ("  📊  ", "Planning Dashboard"),
            ("  📦  ", "Kitting"),
            ("  🔢  ", "Allocation Matrix"),
            ("  🔬  ", "Outside Lab"),
            ("  📅  ", "Analyst Availability"),
            ("  📈  ", "Analytics")
        ]
        
        for icon, text in nav_items:
            item = QListWidgetItem(f"{icon}{text}")
            item.setSizeHint(QSize(0, 50)) # Taller comfortable rows
            self.sidebar.addItem(item)
            
        main_layout.addWidget(self.sidebar)

        # Content Area
        self.content_stack = QStackedWidget()
        self.content_stack.setObjectName("ContentStack")
        main_layout.addWidget(self.content_stack)

        # Initialize Tabs (Pages)
        self.planner_tab = PlannerTab()
        self.kitting_tab = KittingTab()
        self.alloc_matrix_tab = AllocationMatrixTab(self.planner_tab, self.kitting_tab)
        self.outside_lab_tab = OutsideLabTab(self.planner_tab)
        self.availability_tab = AvailabilityTab()
        self.analytics_tab = AnalyticsTab(self.planner_tab)

        self.content_stack.addWidget(self.planner_tab)
        self.content_stack.addWidget(self.kitting_tab)
        self.content_stack.addWidget(self.alloc_matrix_tab)
        self.content_stack.addWidget(self.outside_lab_tab)
        self.content_stack.addWidget(self.availability_tab)
        self.content_stack.addWidget(self.analytics_tab)
        
        # Connect Sidebar
        self.sidebar.currentRowChanged.connect(self.content_stack.setCurrentIndex)
        
        # Set default
        self.sidebar.setCurrentRow(0)

    def closeEvent(self, event):
        self.planner_tab.save_state()
        save_shift_state()
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    # Modern clean font (standard weight)
    font = QFont("Segoe UI", 10)
    # font.setWeight(QFont.Weight.Bold) # Disabled for cleaner look
    app.setFont(font)
    
    app.setStyleSheet("""
        /* Global Reset */
        QWidget {
            font-family: "Segoe UI", sans-serif;
            color: #334155; /* Slate-700 */
        }
        
        QMainWindow {
            background-color: #f1f5f9; /* Slate-100 */
        }

        /* Sidebar Styling */
        QListWidget#Sidebar {
            background-color: #1e293b; /* Slate-800 */
            border: none;
            outline: none;
            padding-top: 20px;
        }
        QListWidget#Sidebar::item {
            color: #e2e8f0; /* Slate-200 */
            border-radius: 8px;
            margin: 4px 12px;
            padding: 12px;
            font-size: 14px;
            font-weight: 600;
        }
        QListWidget#Sidebar::item:hover {
            background-color: #334155; /* Slate-700 */
        }
        QListWidget#Sidebar::item:selected {
            background-color: #6366f1; /* Indigo-500 */
            color: white;
        }
        QListWidget#Sidebar:focus {
            outline: none;
        }

        /* Content Area */
        QStackedWidget#ContentStack {
            background-color: #f1f5f9;
        }

        /* Cards / Containers (White Box with Shadow feel) */
        /* Note: We can't apply shadow via CSS easily in Qt, using border/bg instead */
        QTabWidget::pane {
            border: 1px solid #e2e8f0;
            background: white;
            border-radius: 8px;
            top: -1px;
        }
        
        /* Modern Buttons (Indigo/Purple Theme) */
        QPushButton {
            background-color: #6366f1; /* Indigo-500 */
            color: white;
            border: none;
            border-radius: 6px;
            padding: 6px 12px; /* Reduced horizontal padding */
            min-height: 24px;
            font-weight: 600;
            font-size: 13px;
        }
        QPushButton:hover {
            background-color: #4f46e5; /* Indigo-600 */
        }
        QPushButton:pressed {
            background-color: #4338ca; /* Indigo-700 */
        }
        QPushButton:disabled {
            background-color: #cbd5e1;
            color: #94a3b8;
        }

        /* Form Inputs */
        QLineEdit, QComboBox, QDateEdit, QSpinBox {
            background-color: white;
            border: 1px solid #cbd5e1; /* Slate-300 */
            border-radius: 6px;
            padding: 6px 10px;
            color: #1e293b;
            selection-background-color: #6366f1;
        }
        QLineEdit:focus, QComboBox:focus {
            border: 1px solid #6366f1;
        }

        /* Tables (Clean & Spacious) */
        QTableView {
            background-color: white;
            border: 1px solid #e2e8f0;
            border-radius: 8px;
            gridline-color: #f1f5f9;
            selection-background-color: #e0e7ff; /* Indigo-100 */
            selection-color: #1e293b; /* Text keeps dark */
            outline: none;
        }
        QHeaderView::section {
            background-color: #f8fafc; /* Slate-50 */
            border: none;
            border-bottom: 2px solid #e2e8f0;
            padding: 8px;
            color: #64748b; /* Slate-500 */
            font-weight: 700;
            text-transform: uppercase;
            font-size: 11px;
            letter-spacing: 0.5px;
        }
        QTableView::item {
            padding: 4px;
        }
        
        /* Scrollbars (Subtle) */
        QScrollBar:vertical {
            border: none;
            background: #f1f5f9;
            width: 8px;
            border-radius: 4px;
        }
        QScrollBar::handle:vertical {
            background: #cbd5e1;
            border-radius: 4px;
        }
        QScrollBar::handle:vertical:hover {
            background: #94a3b8;
        }
        QScrollBar:horizontal {
            border: none;
            background: #f1f5f9;
            height: 8px;
            border-radius: 4px;
        }
        QScrollBar::handle:horizontal {
            background: #cbd5e1;
            border-radius: 4px;
        }

        /* Calendar */
        QCalendarWidget QWidget {
             alternate-background-color: #f8fafc;
        }
    """)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

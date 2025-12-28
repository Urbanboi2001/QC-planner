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
    QDateEdit, QLabel, QComboBox, QToolButton
)
from PyQt6.QtCore import (
    Qt, QAbstractTableModel, QModelIndex, QVariant, QSortFilterProxyModel,
    QDate, QRectF
)
from PyQt6.QtGui import (
    QFont, QTextDocument, QBrush, QColor, QPainter, QAction
)
from PyQt6.QtPrintSupport import QPrinter, QPrintDialog

import pandas as pd

STATE_FILE = str(Path.home() / "qc_planner_state.pkl")
SHIFT_STATE_FILE = str(Path.home() / "qc_planner_shift.pkl")

# ---- global shift store (availability) ---------------------------------
SHIFT_DATA: dict[tuple[str, str], str] = {}
UNAVAILABLE_CODES = {"OFF", "L", "H", "X"}


def save_shift_state():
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
            return "" if pd.isna(v) else str(v)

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
    SAMPLE_KEY_COL_INDEX = 1  # column B (Sample key)

    def __init__(self, df=pd.DataFrame(), parent=None):
        super().__init__(parent)
        self._df = df.copy()
        self._alloc: dict[tuple[int, int], dict] = {}
        self._ensure_status_column()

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
            return "" if pd.isna(value) else str(value)

        # Row-level background colour
        if role == Qt.ItemDataRole.BackgroundRole:
            if status == "under analysis":
                return QBrush(QColor("#FFFF00"))
            elif status == "completed":
                return QBrush(QColor("#18E840"))

        # Per-test foreground colour + fallback to row status
        if role == Qt.ItemDataRole.ForegroundRole:
            key = (row, col)
            info = self._alloc.get(key)

            if info:
                st = info.get("status", "").lower()
                if st == "allocated":
                    return QBrush(QColor("#00B0F0"))
                if st == "completed":
                    return QBrush(QColor("#3D20D0"))

            if not info:
                if status == "allocated":
                    return QBrush(QColor("#00B0F0"))
                elif status == "completed":
                    return QBrush(QColor("#3D20D0"))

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

    def _get_group_key_for_row(self, row: int) -> str | None:
        if self._df is None or self._df.empty:
            return None
        if self.SAMPLE_KEY_COL_INDEX >= len(self._df.columns):
            return None
        val = self._df.iat[row, self.SAMPLE_KEY_COL_INDEX]
        if pd.isna(val):
            return None
        key = str(val).strip()
        return key or None

    def _row_test_state(self, row: int) -> str:
        statuses = [info.get("status")
                    for (r, _), info in self._alloc.items()
                    if r == row]
        if not statuses:
            return "no_alloc"
        if all(s == "completed" for s in statuses):
            return "row_completed"
        return "row_under"

    def _update_group_status(self, group_key: str | None):
        if self._df is None or self._df.empty:
            return
        name = self.STATUS_COL_NAME
        if name not in self._df.columns:
            return
        if not group_key:
            return

        rows = [r for r in range(len(self._df))
                if self._get_group_key_for_row(r) == group_key]
        if not rows:
            return

        row_states = [self._row_test_state(r) for r in rows]

        if all(s == "no_alloc" for s in row_states):
            group_status = "Pending"
        elif all(s == "row_completed" for s in row_states):
            group_status = "Completed"
        else:
            group_status = "Under analysis"

        col_idx = self._df.columns.get_loc(name)
        for r in rows:
            self._df.at[r, name] = group_status
            idx = self.index(r, col_idx)
            self.dataChanged.emit(idx, idx, [Qt.ItemDataRole.DisplayRole])

    def _update_row_status(self, row: int):
        key = self._get_group_key_for_row(row)
        self._update_group_status(key)

    def recompute_all_statuses(self):
        if self._df is None or self._df.empty:
            return
        seen_keys = set()
        for row in range(len(self._df)):
            key = self._get_group_key_for_row(row)
            if key and key not in seen_keys:
                seen_keys.add(key)
                self._update_group_status(key)

    # ---- basic df ops ----
    def setDataFrame(self, df: pd.DataFrame):
        self.beginResetModel()
        self._df = df.copy()
        self._alloc.clear()
        self._ensure_status_column()
        self.endResetModel()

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

    # ---- append/update with Sample key ----
    def append_or_update_with_sample_key(self, new_df: pd.DataFrame,
                                         update_columns: list[str] | None = None):
        if self._df.empty:
            self.setDataFrame(new_df)
            self._ensure_status_column()
            return {"new": len(new_df), "updated": 0}

        existing = self._df.copy()
        if self.SAMPLE_KEY_COL_INDEX >= len(existing.columns) or \
                self.SAMPLE_KEY_COL_INDEX >= len(new_df.columns):
            combined = pd.concat([existing, new_df], ignore_index=True)
            self.beginResetModel()
            self._df = combined
            self._ensure_status_column()
            self.endResetModel()
            return {"new": len(new_df), "updated": 0}

        key_col_name = existing.columns[self.SAMPLE_KEY_COL_INDEX]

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
            key_val = row.iloc[self.SAMPLE_KEY_COL_INDEX]
            key_str = "" if pd.isna(key_val) else str(key_val).strip()

            if key_str and key_str in existing_keys:
                idx = existing_keys[key_str]
                for col_name in update_columns:
                    if col_name in existing.columns and col_name in new_df.columns:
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
        self._actions: list[QAction] = []
        self.on_change = None  # callback: fn(set_of_selected_values)

    def set_values(self, values: list[str]):
        self.menu.clear()
        self._actions = []
        vals = sorted({"" if v is None else str(v).strip() for v in values})
        self._values = vals

        act_all = QAction("All", self.menu)
        act_all.setCheckable(True)
        act_all.setChecked(True)
        act_all.triggered.connect(self._on_all_toggled)
        self.menu.addAction(act_all)
        self.menu.addSeparator()

        for v in vals:
            label = v if v != "" else "(blank)"
            act = QAction(label, self.menu)
            act.setCheckable(True)
            act.setChecked(True)
            act.triggered.connect(self._on_item_toggled)
            act.setData(v)
            self.menu.addAction(act)
            self._actions.append(act)

    def _on_all_toggled(self, checked):
        for act in self._actions:
            act.blockSignals(True)
            act.setChecked(checked)
            act.blockSignals(False)
        self._emit_change()

    def _on_item_toggled(self):
        all_checked = all(a.isChecked() for a in self._actions) if self._actions else True
        first = self.menu.actions()[0] if self.menu.actions() else None
        if isinstance(first, QAction):
            first.blockSignals(True)
            first.setChecked(all_checked)
            first.blockSignals(False)
        self._emit_change()

    def _emit_change(self):
        selected = {a.data() for a in self._actions if a.isChecked()}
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


# ---- Planner Tab (main dashboard) -------------------------------------
class PlannerTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.filter_widgets: list[QWidget] = []
        self.tests_column_indices: set[int] = set()

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(12)

        # Top buttons
        btn_layout = QHBoxLayout()
        self.import_btn = QPushButton("Import planning sheet")
        self.append_btn = QPushButton("Append data")
        self.reset_btn = QPushButton("Reset session")

        for btn in (self.import_btn, self.append_btn, self.reset_btn):
            btn.setMinimumHeight(34)
            btn.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))

        btn_layout.addWidget(self.import_btn)
        btn_layout.addWidget(self.append_btn)
        btn_layout.addWidget(self.reset_btn)
        btn_layout.addStretch(1)
        main_layout.addLayout(btn_layout)

        # Filter row
        self.filter_layout = QHBoxLayout()
        self.filter_layout.setContentsMargins(0, 0, 0, 0)
        self.filter_layout.setSpacing(8)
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
        self.import_btn.clicked.connect(self.import_file)
        self.append_btn.clicked.connect(self.append_file)
        self.reset_btn.clicked.connect(self.reset_session)

        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.view.customContextMenuRequested.connect(self.open_context_menu)

        # Modern light theme with curves
        self.setStyleSheet("""
            QWidget {
                background: #f3f4f6;
                color: #0f172a;
                font-family: 'Segoe UI', sans-serif;
                font-size: 10pt;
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
            }
            QLineEdit {
                background: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
                padding: 4px 8px;
            }
            QLabel {
                font-size: 10pt;
                color: #374151;
            }
            QPushButton {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #3b82f6, stop:1 #2563eb);
                color: #ffffff;
                border-radius: 8px;
                padding: 6px 12px;
                border: none;
                font-weight: 700;
            }
            QPushButton:hover {
                background: #1e40af;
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
            "tests", "test"
        }
        return name in filterables

    def _detect_tests_columns(self):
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

    # ---- state persistence ----
    def save_state(self):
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
            self._detect_tests_columns()
            self._build_filter_row()
            self.view.resizeColumnsToContents()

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

    # ---- Import / append / reset ----
    def import_file(self):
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
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to read Excel file:\n{e}")
            return

        self.base_model.setDataFrame(df)
        self._detect_tests_columns()
        self._build_filter_row()
        self.view.resizeColumnsToContents()
        self.save_state()

    def append_file(self):
        if self.base_model.columnCount() == 0:
            QMessageBox.warning(self, "No data", "Please import a planning sheet first.")
            return

        path, _ = QFileDialog.getOpenFileName(
            self,
            "Append planning data",
            "",
            "Excel Files (*.xlsx *.xls)"
        )
        if not path:
            return
        try:
            raw_new_df = pd.read_excel(path)
            raw_new_df = self._format_dates(raw_new_df)
            raw_new_df = self._standardize_column_names(raw_new_df)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to read Excel file:\n{e}")
            return

        existing_df = self.base_model._df
        existing_cols_no_status = [c for c in existing_df.columns
                                   if c != DataFrameModel.STATUS_COL_NAME]
        new_cols = list(raw_new_df.columns)

        missing = [c for c in existing_cols_no_status if c not in new_cols]
        if missing:
            QMessageBox.warning(
                self,
                "Column mismatch",
                "The append file is missing these columns:\n\n"
                + "\n".join(str(m) for m in missing)
            )
            return

        aligned_new_df = pd.DataFrame()
        for col in existing_df.columns:
            if col == DataFrameModel.STATUS_COL_NAME:
                aligned_new_df[col] = "Pending"
            elif col in raw_new_df.columns:
                aligned_new_df[col] = raw_new_df[col]
            else:
                aligned_new_df[col] = pd.NA

        recv_col = self._find_column(existing_df, [
            "received on", "received_on"
        ])
        batch_col = self._find_column(existing_df, [
            "batch no", "batch number", "sfg batch no", "batch", "batch_no"
        ])

        update_cols = []
        if recv_col:
            update_cols.append(recv_col)
        if batch_col:
            update_cols.append(batch_col)

        stats = self.base_model.append_or_update_with_sample_key(
            aligned_new_df,
            update_columns=update_cols
        )
        self._detect_tests_columns()
        self._build_filter_row()
        self.view.resizeColumnsToContents()
        self.save_state()

        new_count = stats.get("new", 0)
        updated_count = stats.get("updated", 0)
        QMessageBox.information(
            self,
            "Append complete",
            f"New samples added: {new_count}\nExisting samples updated (by Sample Key): {updated_count}"
        )

    def reset_session(self):
        reply = QMessageBox.warning(
            self,
            "Reset session",
            "This will clear all loaded data and all allocations/completions from the planner.\n\n"
            "This action cannot be undone.\n\nDo you want to continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        self.base_model.setDataFrame(pd.DataFrame())
        self.base_model._alloc.clear()
        self._build_filter_row()
        self.view.resizeColumnsToContents()
        try:
            if os.path.exists(STATE_FILE):
                os.remove(STATE_FILE)
        except Exception:
            pass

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
            layout_v.setContentsMargins(2, 0, 2, 0)
            layout_v.setSpacing(2)

            label = QLabel(header_text)
            label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            layout_v.addWidget(label)

            # horizontal row: line edit + dropdown
            row_layout = QHBoxLayout()
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(6)

            # text filter (type)
            txt = QLineEdit()
            txt.setPlaceholderText("Type filter (substring)")
            txt.setFixedWidth(180)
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
            fd.setFixedWidth(150)
            row_layout.addWidget(fd)
            layout_v.addLayout(row_layout)

            container.setFixedWidth(360)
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
        all_cells = self._get_selected_source_cells()
        if not all_cells:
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
        elif status == "allocated":
            act_complete = QAction("Mark completed", self)
            act_complete.triggered.connect(lambda: self.mark_completed_selected(cells))
            menu.addAction(act_complete)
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


# ---- Allocation Matrix Tab --------------------------------------------
class AllocationMatrixTab(QWidget):
    def __init__(self, planner_tab: PlannerTab, parent=None):
        super().__init__(parent)
        self.planner_tab = planner_tab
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
        self.print_btn = QPushButton("Print report")

        top_layout.addWidget(QLabel("From"))
        top_layout.addWidget(self.start_date)
        top_layout.addWidget(QLabel("To"))
        top_layout.addWidget(self.end_date)
        top_layout.addWidget(self.refresh_btn)
        top_layout.addStretch(1)
        top_layout.addWidget(QLabel("Report date"))
        top_layout.addWidget(self.print_date)
        top_layout.addWidget(self.print_btn)
        top_layout.addWidget(self.export_btn)
        main_layout.addLayout(top_layout)

        self.view = QTableView()
        self.view.setModel(self.model)
        self.view.verticalHeader().setVisible(True)
        header = self.view.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.view.resizeRowsToContents()
        main_layout.addWidget(self.view, 1)

        self.refresh_btn.clicked.connect(self.update_matrix)
        self.export_btn.clicked.connect(self.export_excel)
        self.print_btn.clicked.connect(self.print_report)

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
            analyst = info.get("analyst")
            date_str = info.get("date")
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
        alloc = self.planner_tab.base_model._alloc
        base_df = self.planner_tab.base_model._df
        if not alloc or base_df is None or base_df.empty:
            QMessageBox.information(self, "No data", "No allocation data to print.")
            return
        date_str = self.print_date.date().toString("dd-MMM-yy")

        def find_col(candidates):
            return PlannerTab._find_column(base_df, candidates)

        week_col = find_col(["week"])
        sample_col = find_col(["sample type", "sample_type", "sampletype"])
        product_col = find_col(["product", "product name", "product_name"])
        batch_col = find_col(["batch no", "batch number", "sfg batch no", "batch", "batch_no", "batch no."])

        by_analyst: dict[str, dict] = {}

        for (row, col), info in alloc.items():
            analyst = info.get("analyst")
            d = info.get("date")
            status = info.get("status", "allocated")
            if d != date_str or not analyst:
                continue
            if row < 0 or row >= len(base_df) or col < 0 or col >= base_df.shape[1]:
                continue
            test_val = base_df.iat[row, col]
            if pd.isna(test_val) or str(test_val).strip() == "":
                continue

            def safe(v):
                return "" if pd.isna(v) else str(v).strip()

            week_val = safe(base_df[week_col].iat[row]) if week_col else ""
            sample_val = safe(base_df[sample_col].iat[row]) if sample_col else ""
            prod_val = safe(base_df[product_col].iat[row]) if product_col else ""
            batch_val = safe(base_df[batch_col].iat[row]) if batch_col else ""
            test_name = safe(test_val)

            text = f"{week_val} - {sample_val} - {prod_val} - {batch_val} - {test_name}"

            entry = by_analyst.setdefault(analyst, {
                "texts": [],
                "statuses": set(),
            })
            entry["texts"].append(text)
            entry["statuses"].add(status)

        if not by_analyst:
            QMessageBox.information(self, "No data", f"No allocations on {date_str}.")
            return

        # HTML with small font + nowrap to keep each sample line
        html = [
            "<html><head><style>",
            "table { border-collapse: collapse; font-size: 8pt; }",
            "th, td { border: 1px solid #000; padding: 2px 4px; font-size: 8pt; white-space: nowrap; }",
            "</style></head><body>",
            f"<h3>Allocation report for {date_str}</h3>",
            "<table>",
            "<tr>"
            "<th>Analyst</th>"
            "<th>Shift</th>"
            "<th>Status</th>"
            "<th>Allocated samples</th>"
            "<th>Section in charge remark</th>"
            "<th>Completion status / handover</th>"
            "</tr>"
        ]

        for analyst in sorted(by_analyst.keys()):
            entry = by_analyst[analyst]
            texts = entry["texts"]
            status_set = entry["statuses"]

            if status_set == {"completed"}:
                overall_status = "Completed"
            elif status_set == {"allocated"}:
                overall_status = "Allocated"
            else:
                overall_status = "Under analysis"

            shift_code = SHIFT_DATA.get((analyst, date_str), "")

            row_style = ""
            cell_text = "<br/>".join(texts)

            html.append(
                f"<tr style='{row_style}'>"
                f"<td>{analyst}</td>"
                f"<td>{shift_code}</td>"
                f"<td>{overall_status}</td>"
                f"<td>{cell_text}</td>"
                f"<td>&nbsp;</td>"
                f"<td>&nbsp;</td>"
                "</tr>"
            )

        html.append("</table></body></html>")
        html_str = "\n".join(html)

        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setPageOrientation(QPrinter.PageOrientation.Landscape)

        dlg = QPrintDialog(printer, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        doc = QTextDocument()
        doc.setDefaultFont(QFont("Segoe UI", 8))
        doc.setHtml(html_str)
        doc.print(printer)


# ---- Simple bar chart widget (Qt painter) ------------------------------
class BarChartWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = []  # list of (label, value)

    def setData(self, mapping: dict[str, int]):
        self.data = sorted(mapping.items(), key=lambda x: -x[1])
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.data:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect()

        left_margin = 60
        bottom_margin = 30
        top_margin = 10
        right_margin = 10

        width = rect.width() - left_margin - right_margin
        height = rect.height() - top_margin - bottom_margin
        if width <= 0 or height <= 0:
            return

        n = len(self.data)
        max_val = max(v for _, v in self.data) or 1
        bar_width = width / max(n, 1) * 0.6
        step = width / max(n, 1)

        for i, (label, value) in enumerate(self.data):
            x_center = left_margin + i * step + step / 2
            bar_h = height * (value / max_val)
            x = x_center - bar_width / 2
            y = top_margin + (height - bar_h)
            bar_rect = QRectF(x, y, bar_width, bar_h)

            painter.setBrush(QColor("#2563eb"))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRect(bar_rect)

            painter.setPen(QColor("#ffffff"))
            painter.drawText(
                QRectF(x, rect.height() - bottom_margin + 2, bar_width, bottom_margin),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                label
            )
            painter.drawText(
                QRectF(x, y - 16, bar_width, 14),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom,
                str(value)
            )


# ---- Analytics Tab -----------------------------------------------------
class AnalyticsTab(QWidget):
    def __init__(self, planner_tab: PlannerTab, parent=None):
        super().__init__(parent)
        self.planner_tab = planner_tab

        self.model_type_status = SimpleDFModel()
        self.model_week_status = SimpleDFModel()
        self.bar_chart = BarChartWidget()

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

        # Top: status by sample type & week
        top_layout = QHBoxLayout()

        type_layout = QVBoxLayout()
        type_layout.addWidget(QLabel("Samples by Status & Sample type"))
        self.view_type = QTableView()
        self.view_type.setModel(self.model_type_status)
        self.view_type.verticalHeader().setVisible(False)
        self.view_type.horizontalHeader().setStretchLastSection(True)
        type_layout.addWidget(self.view_type)
        top_layout.addLayout(type_layout, 1)

        week_layout = QVBoxLayout()
        week_layout.addWidget(QLabel("Samples by Status & Week"))
        self.view_week = QTableView()
        self.view_week.setModel(self.model_week_status)
        self.view_week.verticalHeader().setVisible(False)
        self.view_week.horizontalHeader().setStretchLastSection(True)
        week_layout.addWidget(self.view_week)
        top_layout.addLayout(week_layout, 1)

        main_layout.addLayout(top_layout, 2)

        # Bottom: bar chart + analysts available
        chart_layout = QVBoxLayout()
        chart_layout.addWidget(QLabel("Allocation bar chart (samples per analyst)"))
        chart_layout.addWidget(self.bar_chart, 1)
        self.label_analysts_avail = QLabel("Analysts available: 0")
        chart_layout.addWidget(self.label_analysts_avail)
        main_layout.addLayout(chart_layout, 2)

        self.refresh_btn.clicked.connect(self.refresh_all)
        self.year_combo.currentIndexChanged.connect(self.refresh_all)
        self.month_combo.currentIndexChanged.connect(self.refresh_all)

        self.populate_year_month()
        self.refresh_all()

    def _get_filtered_df(self):
        df = self.planner_tab.base_model._df
        if df is None or df.empty:
            return df

        year = self.year_combo.currentText()
        month = self.month_combo.currentText()

        f = df.copy()
        if "Year" in f.columns and year and year != "All":
            f = f[f["Year"].astype(str) == year]
        if "Month" in f.columns and month and month != "All":
            f = f[f["Month"].astype(str) == month]
        return f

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
        self.refresh_status_by_type()
        self.refresh_status_by_week()
        self.refresh_allocations()
        self.refresh_analysts_available()

    def _find_col(self, df: pd.DataFrame, candidates: list[str]) -> str | None:
        cols_lc = {str(c).strip().lower(): c for c in df.columns}
        for cand in candidates:
            if cand in cols_lc:
                return cols_lc[cand]
        return None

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
        g = df.groupby([sample_col, status_col]).size().unstack(fill_value=0).reset_index()
        g = g.rename(columns={sample_col: "Sample type"})
        self.model_type_status.setDataFrame(g)
        self.view_type.resizeColumnsToContents()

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
        g = df.groupby([week_col, status_col]).size().unstack(fill_value=0).reset_index()
        g = g.rename(columns={week_col: "Week"})
        self.model_week_status.setDataFrame(g)
        self.view_week.resizeColumnsToContents()

    def refresh_allocations(self):
        df = self._get_filtered_df()
        base_df = self.planner_tab.base_model._df
        alloc = self.planner_tab.base_model._alloc
        if df is None or df.empty or not alloc or base_df is None or base_df.empty:
            self.bar_chart.setData({})
            return

        # valid rows (by index) in filtered df
        valid_rows = set(df.index.tolist())

        # count samples per analyst (by sample key)
        sample_key_idx = DataFrameModel.SAMPLE_KEY_COL_INDEX
        samples_by_analyst: dict[str, set[str]] = {}

        for (r, _c), info in alloc.items():
            if r not in valid_rows:
                continue
            analyst = info.get("analyst")
            if not analyst:
                continue
            if sample_key_idx < 0 or sample_key_idx >= base_df.shape[1]:
                sample_key = f"row_{r}"
            else:
                val = base_df.iat[r, sample_key_idx]
                sample_key = "" if pd.isna(val) else str(val).strip()
                if not sample_key:
                    sample_key = f"row_{r}"
            samples_by_analyst.setdefault(analyst, set()).add(sample_key)

        if not samples_by_analyst:
            self.bar_chart.setData({})
            return

        mapping = {a: len(s) for a, s in samples_by_analyst.items()}
        self.bar_chart.setData(mapping)

    def refresh_analysts_available(self):
        year = self.year_combo.currentText()
        month = self.month_combo.currentText()

        available = set()
        for (name, d), shift in SHIFT_DATA.items():
            if not shift:
                continue
            code = str(shift).strip().upper()
            if code in UNAVAILABLE_CODES:
                continue
            try:
                dt = pd.to_datetime(d, format="%d-%b-%y", errors="coerce")
            except Exception:
                dt = pd.to_datetime(d, errors="coerce")
            if dt is None or dt is pd.NaT:
                continue
            if year and year != "All":
                if str(dt.year) != str(year):
                    continue
            if month and month != "All":
                if str(dt.month) != str(month) and dt.strftime("%b") != str(month) and dt.strftime("%B") != str(month):
                    continue
            available.add(name)

        self.label_analysts_avail.setText(f"Analysts available: {len(available)}")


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


# ---- Main window ------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("QC Sample Planning")
        self.resize(1400, 880)

        load_shift_state()

        tabs = QTabWidget()
        self.planner_tab = PlannerTab()
        self.alloc_matrix_tab = AllocationMatrixTab(self.planner_tab)
        self.availability_tab = AvailabilityTab()
        self.analytics_tab = AnalyticsTab(self.planner_tab)

        tabs.addTab(self.planner_tab, "Planning dashboard")
        tabs.addTab(self.alloc_matrix_tab, "Allocation matrix")
        tabs.addTab(self.availability_tab, "Analyst availability")
        tabs.addTab(self.analytics_tab, "Analytics")

        self.setCentralWidget(tabs)

        self.setStyleSheet("""
            QMainWindow {
                background-color: #eef2ff;
            }
            QTabBar::tab {
                padding: 8px 16px;
                font-weight: 700;
            }
        """)

    def closeEvent(self, event):
        self.planner_tab.save_state()
        save_shift_state()
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    # set bold global font
    font = QFont("Segoe UI", 10)
    font.setWeight(QFont.Weight.Bold)
    app.setFont(font)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

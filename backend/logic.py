
import pandas as pd
import pickle
import os
from pathlib import Path

# Constants
STATE_FILE = "server_state.pkl"
SHIFT_STATE_FILE = "server_shift.pkl"

class PlannerLogic:
    STATUS_COL_NAME = "Status"
    SAMPLE_KEY_COL_INDEX = 1  # column B (Sample key)

    def __init__(self):
        self._df = pd.DataFrame()
        # Alloc dict: (row, col) -> {analyst, date, status}
        self._alloc: dict[tuple[int, int], dict] = {}
        self.test_columns: set[int] = set()
        
        # We need to preserve column order/standardization helpers
        
    def load_df(self, df: pd.DataFrame):
        self._df = df.copy()
        self._alloc.clear()
        self._ensure_status_column()
        self.detect_test_columns()
        self._editable_mask = pd.DataFrame(False, index=self._df.index, columns=self._df.columns)

    def get_df_json(self):
        if self._df.empty:
            return "[]"
        # Convert to JSON compatible format (split orient + custom processing for NaNs?)
        # Pandas to_json handles NaNs nicely (null)
        return self._df.to_json(orient="split", date_format="iso")

    def get_allocations(self):
        # Convert tuple keys to string "r,c" for JSON
        return {f"{r},{c}": v for (r, c), v in self._alloc.items()}
    
    def set_allocations_from_json(self, data: dict):
        self._alloc = {}
        for k, v in data.items():
            try:
                r, c = map(int, k.split(","))
                self._alloc[(r, c)] = v
            except:
                pass
    
    def row_count(self):
        return len(self._df) if not self._df.empty else 0

    def col_count(self):
        return len(self._df.columns) if not self._df.empty else 0

    # --- Helpers from original ---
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

    def detect_test_columns(self):
        self.test_columns.clear()
        if self._df is None or self._df.empty:
            return

        for col, name in enumerate(self._df.columns):
            name_str = str(name).strip().lower()
            name_compact = name_str.replace(" ", "")
            if (
                name_str in {"tests", "test", "test name", "test_name"} or
                name_compact.startswith("test")
            ):
                self.test_columns.add(col)

    def _row_test_state(self, row: int) -> str:
        if not self.test_columns:
            return "no_alloc"

        any_test_found = False
        all_completed = True
        has_allocation = False
        
        for col in self.test_columns:
            if row < 0 or row >= len(self._df):
                continue
                
            val = self._df.iat[row, col]
            if pd.isna(val) or str(val).strip() == "":
                continue
            
            any_test_found = True
            
            info = self._alloc.get((row, col))
            if not info:
                all_completed = False
            else:
                has_allocation = True
                if info.get("status") != "completed":
                    all_completed = False
        
        if not any_test_found:
            return "no_alloc"
        if all_completed:
            return "row_completed"
        if has_allocation:
            return "row_under"
        return "no_alloc"

    def _update_row_status(self, row: int):
        if self._df is None or self._df.empty:
            return
        name = self.STATUS_COL_NAME
        if name not in self._df.columns:
            return

        row_state = self._row_test_state(row)
        if row_state == "no_alloc":
            new_status = "Pending"
        elif row_state == "row_completed":
            new_status = "Completed"
        else:
            new_status = "Under analysis"

        self._df.at[row, name] = new_status

    def recompute_all_statuses(self):
        if self._df is None or self._df.empty:
            return
        for row in range(len(self._df)):
            self._update_row_status(row)

    def allocate_cells(self, cells, analyst, date_str):
        # cells: list of [row, col]
        for (row, col) in cells:
            self._alloc[(row, col)] = {
                "analyst": analyst,
                "date": date_str,
                "status": "allocated"
            }
        # Update statuses for affected rows
        rows_to_update = {r for r, c in cells}
        for r in rows_to_update:
            self._update_row_status(r)

    def mark_completed(self, cells):
        for (row, col) in cells:
            info = self._alloc.get((row, col))
            if info:
                info["status"] = "completed"
                self._alloc[(row, col)] = info
        
        rows_to_update = {r for r, c in cells}
        for r in rows_to_update:
            self._update_row_status(r)

    # --- Append Logic ---
    def append_or_update_with_sample_key(self, new_df: pd.DataFrame, update_columns: list[str] = None):
        if self._df.empty:
            self.load_df(new_df)
            return {"new": len(new_df), "updated": 0}

        # Simplified Logic for non-qt usage
        existing = self._df.copy()
        
        # Ensure Key Col Index valid
        if self.SAMPLE_KEY_COL_INDEX >= len(existing.columns) or self.SAMPLE_KEY_COL_INDEX >= len(new_df.columns):
            # fallback append
            combined = pd.concat([existing, new_df], ignore_index=True)
            self.load_df(combined)
            return {"new": len(new_df), "updated": 0}

        key_col_name = existing.columns[self.SAMPLE_KEY_COL_INDEX]
        existing_keys = {}
        
        # Build index of existing keys
        for idx in range(len(existing)):
            val = existing.iat[idx, self.SAMPLE_KEY_COL_INDEX]
            if pd.isna(val): continue
            k = str(val).strip()
            if k and k not in existing_keys:
                existing_keys[k] = idx
        
        rows_to_add = []
        updated_count = 0
        update_columns = update_columns or []

        for _, row in new_df.iterrows():
            key_val = row.iloc[self.SAMPLE_KEY_COL_INDEX]
            key_str = "" if pd.isna(key_val) else str(key_val).strip()

            if key_str and key_str in existing_keys:
                idx = existing_keys[key_str]
                # Update existing row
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

        # Reload
        self._df = combined
        self._ensure_status_column()
        # Keep existing allocations
        # (Allocations keys are row contents based? No, row indices! 
        # WARNING: If we inserted rows or reordered, indices break. 
        # Append is fine if we only add to end.
        
        # Check if rows_to_add were appended to end. Yes, concat does that.
        # But wait, did we sort? The original app had reorder_columns but not sort_values in append logic specifically.
        # However, the view was sortable. The MODEL maintained order.
        
        self.detect_test_columns()
        self.recompute_all_statuses()
        
        return {"new": len(rows_to_add), "updated": updated_count}

    # --- Static utilities ---
    @staticmethod
    def format_dates(df: pd.DataFrame) -> pd.DataFrame:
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
    def standardize_column_names(df: pd.DataFrame) -> pd.DataFrame:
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

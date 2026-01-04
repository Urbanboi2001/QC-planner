import pandas as pd
import math
from datetime import datetime
from sqlalchemy.orm import Session
from database import SessionLocal
import models

def clean_column_name(col):
    return str(col).strip().lower()

def parse_date(value):
    if pd.isna(value) or str(value).strip() == "":
        return None
    try:
        # Pandas handles most formats
        dt = pd.to_datetime(value, dayfirst=True)
        if pd.isna(dt): return None
        return dt.date()
    except:
        return None

def import_data(file_path: str):
    db: Session = SessionLocal()
    try:
        df = pd.read_excel(file_path)
        
        # 1. Standardize columns (Match Desktop App logic)
        rename_map = {}
        for col in df.columns:
            lc = clean_column_name(col)
            if lc in {"completed status", "status"}:
                rename_map[col] = "Status"
            elif "sfg batch" in lc or lc == "sfg batch number":
                rename_map[col] = "Batch No."
        df = df.rename(columns=rename_map)
        
        # 2. Identify Test Columns
        test_cols = []
        for col in df.columns:
            name = clean_column_name(col)
            name_compact = name.replace(" ", "")
            if name in {"tests", "test", "test name", "test_name"} or name_compact.startswith("test"):
                test_cols.append(col)
        
        # 3. Process Rows
        count_new = 0
        count_updated = 0
        
        for idx, row in df.iterrows():
            # Extract Core Fields
            # Robust extraction by looking for probable column names
            def get_val(candidates):
                for c in candidates:
                    # check if c is in df.columns case-insensitive
                    # Actually we can loop actual columns
                    for actual in df.columns:
                        if clean_column_name(actual) == clean_column_name(c):
                            return row[actual]
                return None

            ar_no = get_val(["ar no", "ar no.", "ar number", "ar_no"])
            if pd.isna(ar_no): continue # Skip empty rows
            
            # Uniqueness Key: AR Number (or Sample Key)
            sample_key = str(ar_no).strip()
            
            # Check existing
            sample = db.query(models.Sample).filter(models.Sample.sample_key == sample_key).first()
            if not sample:
                sample = models.Sample(sample_key=sample_key)
                db.add(sample)
                count_new += 1
            else:
                count_updated += 1
                
            # Update Fields
            sample.ar_number = str(ar_no)
            sample.product_name = str(get_val(["product", "product name", "product_name"]) or "")
            sample.batch_no = str(get_val(["batch no", "batch no.", "batch number"]) or "")
            
            sample.tentative_receive_date = parse_date(get_val(["tentative receive date", "tentative receive"]))
            sample.received_on = parse_date(get_val(["received on", "received_on", "actual received on"]))
            sample.released_on = parse_date(get_val(["released on", "release date", "completed on"]))
            
            sample.status = str(get_val(["status"]) or "Pending")
            sample.sample_type = str(get_val(["sample type", "sample_type"]) or "")
            
            # Capture Extra Data
            # Mapped columns (lowercase for comparison) to exclude
            mapped_cols_lc = {
                "ar no", "ar no.", "ar number", "ar_no",
                "product", "product name", "product_name",
                "batch no", "batch no.", "batch number",
                "tentative receive date", "tentative receive",
                "received on", "received_on", "actual received on",
                "released on", "release date", "completed on",
                "status", "completed status",
                "sample type", "sample_type"
            }
            # Also exclude test columns from extra_data? 
            # User wants "Test should be separate columns". 
            # If I put them in extra_data, they appear as "Test 1", "Test 2". 
            # This is GOOD. It preserves the "Excel View". 
            # But I ALSO store them in TestAllocation for logic.
            # So I will NOT exclude test_cols from extra_data if I want them shown in the grid.
            
            extra = {}
            for col in df.columns:
                lc = clean_column_name(col)
                if lc not in mapped_cols_lc:
                    val = row[col]
                    # Handle NaNs and dates in JSON
                    if pd.isna(val): 
                        val = ""
                    elif isinstance(val, (datetime, pd.Timestamp)):
                        val = val.strftime("%Y-%m-%d")
                    extra[col] = val
                    
            sample.extra_data = extra
            
            db.commit() # Commit sample to get ID
            
            # Process Tests (Allocations)
            # Strategy: Delete old allocations? Or simple sync?
            # For robustness: Check if specific test exists for this sample.
            
            for t_col in test_cols:
                test_val = row[t_col]
                if pd.isna(test_val) or str(test_val).strip() == "":
                    continue
                
                test_name = str(test_val).strip()
                
                # Check if this test is already tracked for this sample
                # (Simple dedupe by test name)
                alloc = db.query(models.TestAllocation).filter(
                    models.TestAllocation.sample_id == sample.id,
                    models.TestAllocation.test_name == test_name
                ).first()
                
                if not alloc:
                    alloc = models.TestAllocation(
                        sample_id=sample.id,
                        test_name=test_name,
                        status="unallocated"
                    )
                    db.add(alloc)
            
            db.commit()

        print(f"Import Complete! New: {count_new}, Updated: {count_updated}")
        return {"new": count_new, "updated": count_updated}
        
    except Exception as e:
        print(f"Import Error: {e}")
        raise e
    finally:
        db.close()

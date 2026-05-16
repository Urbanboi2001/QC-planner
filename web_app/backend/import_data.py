import pandas as pd
import math
from datetime import datetime, timedelta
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

def import_data(file_path: str, mode: str = "append"):
    db: Session = SessionLocal()
    try:
        if mode == "replace":
            # Clear existing allocations and samples to start fresh
            db.query(models.TestAllocation).delete(synchronize_session=False)
            db.query(models.Sample).delete(synchronize_session=False)
            db.commit()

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
        
        # 3. Validate Uniqueness
        def get_val_for_row(row, candidates):
            for c in candidates:
                for actual in df.columns:
                    if clean_column_name(actual) == clean_column_name(c):
                        return row[actual]
            return None

        # Check for duplicates in the Excel file
        seen_keys = set()
        duplicates_found = set()
        
        for idx, row in df.iterrows():
            sk = get_val_for_row(row, ["sample key", "sample_key", "ar no", "ar no.", "ar number", "ar_no"])
            if pd.isna(sk) or str(sk).strip() == "": continue
            
            clean_sk = str(sk).strip()
            if clean_sk in seen_keys:
                duplicates_found.add(clean_sk)
            seen_keys.add(clean_sk)
            
        if duplicates_found:
            raise Exception(f"Import aborted: Found duplicate Sample Keys in the file - {', '.join(duplicates_found)}")

        # 4. Process Rows
        count_new = 0
        count_updated = 0
        
        for idx, row in df.iterrows():
            # Extract Core Fields
            sk = get_val_for_row(row, ["sample key", "sample_key", "ar no", "ar no.", "ar number", "ar_no"])
            if pd.isna(sk): continue # Skip empty rows
            
            sample_key = str(sk).strip()
            
            # Check existing
            sample = db.query(models.Sample).filter(models.Sample.sample_key == sample_key).first()
            if not sample:
                sample = models.Sample(sample_key=sample_key)
                db.add(sample)
                count_new += 1
            else:
                count_updated += 1
                
            # Update Fields
            # Also fetch AR number explicitly if they have both Sample Key and AR No
            ar_no_val = get_val_for_row(row, ["ar no", "ar no.", "ar number", "ar_no"])
            sample.ar_number = str(ar_no_val) if not pd.isna(ar_no_val) else sample_key
            sample.product_name = str(get_val_for_row(row, ["product", "product name", "product_name"]) or "")
            sample.batch_no = str(get_val_for_row(row, ["batch no", "batch no.", "batch number"]) or "")
            
            sample.tentative_receive_date = parse_date(get_val_for_row(row, ["tentative receive date", "tentative receive"]))
            sample.received_on = parse_date(get_val_for_row(row, ["received on", "received_on", "actual received on"]))
            sample.released_on = parse_date(get_val_for_row(row, ["released on", "release date", "completed on"]))
            
            sample.status = str(get_val_for_row(row, ["status"]) or "Pending")
            sample.sample_type = str(get_val_for_row(row, ["sample type", "sample_type"]) or "")
            
            # Capture Extra Data
            # Mapped columns (lowercase for comparison) to exclude
            mapped_cols_lc = {
                "sample key", "sample_key",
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
                    
            
            # Calculate OTIF
            sample_type = sample.sample_type or ""
            due_date = None
            if "SFG" in sample_type and sample.received_on:
                due_date = sample.received_on + timedelta(days=15)
            elif "STB" in sample_type and sample.tentative_receive_date:
                due_date = sample.tentative_receive_date + timedelta(days=21)
                
            if due_date:
                extra["OTIF / Due date"] = due_date.strftime("%Y-%m-%d")
                if sample.released_on:
                    if sample.released_on <= due_date:
                        extra["OTIF Status"] = "HIT"
                    else:
                        extra["OTIF Status"] = "MISS"
                else:
                    extra["OTIF Status"] = ""
                    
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

def import_kitting_data_excel(file_path: str, mode: str = "replace"):
    db: Session = SessionLocal()
    try:
        if mode == "replace":
            db.query(models.KittingMaster).delete(synchronize_session=False)
            db.commit()

        df = pd.read_excel(file_path)
        count = 0
        for idx, row in df.iterrows():
            mat_code = ""
            prod_name = ""
            test_name = ""
            
            for col in df.columns:
                lc = str(col).strip().lower()
                if lc in ["code", "material code", "material_code", "item code"]:
                    mat_code = str(row[col]).strip()
                elif lc in ["product", "product name", "product_name"]:
                    prod_name = str(row[col]).strip()
                elif lc in ["test", "test name", "test_name", "value"]:
                    test_name = str(row[col]).strip()
                    
            if not mat_code and not prod_name:
                continue
                
            requirements = {}
            for col in df.columns:
                lc = str(col).strip().lower()
                if lc not in ["code", "material code", "material_code", "item code", "product", "product name", "product_name", "test", "test name", "test_name", "value", "attribute"]:
                    val = row[col]
                    if pd.notna(val):
                        try:
                            val_float = float(val)
                            if math.isnan(val_float): continue
                            if val_float.is_integer(): val = int(val_float)
                        except:
                            val = str(val).strip()
                            if val == "": continue
                        requirements[str(col).strip()] = val
            
            existing = None
            query = db.query(models.KittingMaster)
            if mat_code:
                query = query.filter(models.KittingMaster.material_code == mat_code)
            elif prod_name:
                query = query.filter(models.KittingMaster.product_name == prod_name)
                
            if test_name:
                query = query.filter(models.KittingMaster.test_name == test_name)
            else:
                query = query.filter((models.KittingMaster.test_name == None) | (models.KittingMaster.test_name == ""))
                
            existing = query.first()
                
            if existing:
                if mat_code: existing.material_code = mat_code
                if prod_name: existing.product_name = prod_name
                if test_name: existing.test_name = test_name
                existing.requirements = requirements
            else:
                db.add(models.KittingMaster(
                    material_code=mat_code,
                    product_name=prod_name,
                    test_name=test_name,
                    requirements=requirements
                ))
            count += 1
            
        db.commit()
        return {"imported": count}
    except Exception as e:
        db.rollback()
        raise e
    finally:
        db.close()

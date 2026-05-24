import pandas as pd
import math
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from database import SessionLocal
import models
import calendar

def get_sfg_due_date(year_str, month_str, week_str):
    try:
        if not year_str or not month_str or not week_str:
            return None
            
        year = int(float(year_str))
        month_str = str(month_str).strip().upper()[:3]
        months = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
        if month_str not in months:
            return None
        month_idx = months.index(month_str) + 1
        
        week_str = str(week_str).strip().upper()
        if "W1" in week_str:
            day = 7
        elif "W2" in week_str:
            day = 14
        elif "W3" in week_str:
            day = 21
        else: # W4, W5, etc.
            day = calendar.monthrange(year, month_idx)[1]
            
        return datetime(year, month_idx, day).date()
    except:
        return None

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
            import uuid
            
            # Extract AR Number
            ar_no_val = get_val_for_row(row, ["ar no", "ar no.", "ar number", "ar_no"])
            ar_number = str(ar_no_val).strip() if not pd.isna(ar_no_val) else ""
            
            # Check if row is entirely empty (No AR No, No Product, No Batch)
            product_val = get_val_for_row(row, ["product", "product name", "product_name"])
            batch_val = get_val_for_row(row, ["batch no", "batch no.", "batch number"])
            if not ar_number and pd.isna(product_val) and pd.isna(batch_val):
                continue
                
            # ALWAYS create a new sample
            sample_key = f"SMP-{uuid.uuid4().hex[:8].upper()}"
            sample = models.Sample(sample_key=sample_key)
            db.add(sample)
            count_new += 1
            
            # Update Fields
            sample.ar_number = ar_number
            sample.product_name = str(get_val_for_row(row, ["product", "product name", "product_name"]) or "")
            sample.batch_no = str(get_val_for_row(row, ["batch no", "batch no.", "batch number"]) or "")
            
            sample.tentative_receive_date = parse_date(get_val_for_row(row, ["tentative receive date", "tentative receive"]))
            sample.received_on = parse_date(get_val_for_row(row, ["received on", "received_on", "actual received on"]))
            sample.released_on = parse_date(get_val_for_row(row, ["released on", "release date", "completed on"]))
            
            sample.status = str(get_val_for_row(row, ["status"]) or "Pending")
            sample.sample_type = str(get_val_for_row(row, ["sample type", "sample_type"]) or "")
            
            # Capture Extra Data
            mapped_cols_lc = {
                "sample key", "sample_key",
                "ar no", "ar no.", "ar number", "ar_no",
                "product", "product name", "product_name",
                "batch no", "batch no.", "batch number",
                "tentative receive date", "tentative receive",
                "received on", "received_on", "actual received on",
                "released on", "release date", "completed on",
                "status", "completed status",
                "sample type", "sample_type",
                "product code", "product_code", "item code", "material code"
            }
            
            extra = {}
            for col in df.columns:
                lc = clean_column_name(col)
                if lc not in mapped_cols_lc:
                    val = row[col]
                    if pd.isna(val): 
                        val = ""
                    elif isinstance(val, (datetime, pd.Timestamp)):
                        val = val.strftime("%Y-%m-%d")
                    extra[col] = val
                    
            raw_pc = get_val_for_row(row, ["product code", "product_code", "item code", "material code"])
            product_code = ""
            if not pd.isna(raw_pc):
                if isinstance(raw_pc, (float, int)):
                    product_code = str(int(raw_pc)).strip()
                else:
                    product_code = str(raw_pc).strip()
            
            if product_code:
                extra["Material code"] = product_code
                    
            # Calculate Completion Due / OTIF
            sample_type = sample.sample_type or ""
            otif_due = None
            completion_due = None
            
            # Old OTIF Logic
            if "SFG" in sample_type and sample.received_on:
                otif_due = sample.received_on + timedelta(days=15)
            elif "STB" in sample_type and sample.tentative_receive_date:
                otif_due = sample.tentative_receive_date + timedelta(days=21)
                
            # New Completion Due Logic
            if "SFG" in sample_type:
                calc_date = get_sfg_due_date(extra.get("Year"), extra.get("Month"), extra.get("Week"))
                if calc_date:
                    completion_due = calc_date
                elif sample.received_on:
                    completion_due = sample.received_on + timedelta(days=15)
            elif "STB" in sample_type and sample.tentative_receive_date:
                completion_due = sample.tentative_receive_date + timedelta(days=21)
                
            if completion_due:
                extra["Completion Due"] = completion_due.strftime("%Y-%m-%d")
                
            if otif_due:
                extra["OTIF / Due date"] = otif_due.strftime("%Y-%m-%d")
                if sample.released_on:
                    if sample.released_on <= otif_due:
                        extra["OTIF Status"] = "HIT"
                    else:
                        extra["OTIF Status"] = "MISS"
                else:
                    extra["OTIF Status"] = ""
                    
            sample.extra_data = extra
            
            db.commit() # Commit sample to get ID
            
            # Process Tests (Allocations)
            test_names_to_add = []
            if product_code:
                prep_tests = db.query(models.PrepGroupMaster).filter(
                    models.PrepGroupMaster.product_code == product_code,
                    models.PrepGroupMaster.active_status == True
                ).all()
                test_names_to_add = [pt.test_name for pt in prep_tests if pt.test_name]
            
            for test_name in test_names_to_add:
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

def import_prep_group_master_excel(file_path: str, mode: str = "replace"):
    db: Session = SessionLocal()
    try:
        if mode == "replace":
            db.query(models.PrepGroupMaster).delete(synchronize_session=False)
            db.commit()

        df = pd.read_excel(file_path)
        count = 0
        for idx, row in df.iterrows():
            prep_group_id = str(row.get("Prep Group ID", "")).strip() if "Prep Group ID" in df.columns and pd.notna(row.get("Prep Group ID")) else ""
            product_code = str(row.get("Product Code", "")).strip() if "Product Code" in df.columns and pd.notna(row.get("Product Code")) else ""
            product_name = str(row.get("Product Name", "")).strip() if "Product Name" in df.columns and pd.notna(row.get("Product Name")) else ""
            test_name = str(row.get("Test Name", "")).strip() if "Test Name" in df.columns and pd.notna(row.get("Test Name")) else ""
            
            if "Active Status" in df.columns and pd.notna(row.get("Active Status")):
                active_status = str(row.get("Active Status")).strip().lower() in ['true', 'yes', '1', 'y']
            else:
                active_status = True

            if not prep_group_id or prep_group_id == "nan":
                continue

            existing = db.query(models.PrepGroupMaster).filter(models.PrepGroupMaster.prep_group_id == prep_group_id).first()
            if existing:
                existing.product_code = product_code
                existing.product_name = product_name
                existing.test_name = test_name
                existing.active_status = active_status
            else:
                db.add(models.PrepGroupMaster(
                    prep_group_id=prep_group_id,
                    product_code=product_code,
                    product_name=product_name,
                    test_name=test_name,
                    active_status=active_status
                ))
            count += 1
            
        db.commit()
        return {"imported": count}
    except Exception as e:
        db.rollback()
        raise e
    finally:
        db.close()

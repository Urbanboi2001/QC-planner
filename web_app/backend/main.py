from fastapi import FastAPI, Depends, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
import shutil
import os
import models, database, schemas
from import_data import import_data
from typing import List

# Create DB Tables
models.Base.metadata.create_all(bind=database.engine)

app = FastAPI(title="QC Planner API")

# Allow CORS (for React frontend)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # Allow all for dev
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def read_root():
    return {"message": "QC Planner API is running"}

@app.post("/import")
async def upload_import_file(file: UploadFile = File(...)):
    temp_file = f"temp_{file.filename}"
    try:
        with open(temp_file, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        result = import_data(temp_file)
        return {"status": "success", "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if os.path.exists(temp_file):
            os.remove(temp_file)

@app.get("/samples", response_model=List[schemas.SampleBase])
def get_samples(db: Session = Depends(database.get_db)):
    # Eager load tests
    samples = db.query(models.Sample).all()
    return samples

@app.patch("/samples/{sample_id}")
def update_sample(sample_id: int, payload: dict, db: Session = Depends(database.get_db)):
    sample = db.query(models.Sample).filter(models.Sample.id == sample_id).first()
    if not sample:
        raise HTTPException(status_code=404, detail="Sample not found")
    
    for key, value in payload.items():
        if hasattr(sample, key):
            setattr(sample, key, value)
    
    db.commit()
    db.refresh(sample)
    return sample

@app.post("/allocate")
def allocate_tests(payload: schemas.AllocateRequest, db: Session = Depends(database.get_db)):
    tests = db.query(models.TestAllocation).filter(models.TestAllocation.id.in_(payload.test_ids)).all()
    count = 0
    for t in tests:
        t.analyst = payload.analyst
        t.planned_date = payload.date
        t.status = "allocated"
        # Update parent sample status if needed? (Skipping complex logic for speed, can add later)
        count += 1
    
    db.commit()
    return {"status": "success", "updated": count}

@app.post("/flag")
def flag_tests(payload: schemas.FlagRequest, db: Session = Depends(database.get_db)):
    tests = db.query(models.TestAllocation).filter(models.TestAllocation.id.in_(payload.test_ids)).all()
    count = 0
    for t in tests:
        t.flag = payload.flag_type
        # Add history logic if needed
        # t.history.append(...) # Needs mutable JSON handling
        count += 1
    
    db.commit()
    return {"status": "success", "updated": count}

@app.get("/matrix")
def get_matrix(db: Session = Depends(database.get_db)):
    allocs = db.query(models.TestAllocation).filter(models.TestAllocation.status == "allocated").all()
    
    matrix = {}
    
    for a in allocs:
        if not a.analyst: continue
        if a.analyst not in matrix:
            matrix[a.analyst] = {}
        
        s_id = a.sample_id
        if s_id not in matrix[a.analyst]:
             s = db.query(models.Sample).filter(models.Sample.id == s_id).first()
             if not s: continue
             label = f"{s.ar_number} - {s.product_name}"
             matrix[a.analyst][s_id] = {"label": label, "tests": []}
        
        matrix[a.analyst][s_id]["tests"].append(a.test_name)
    
    response = []
    for analyst, samples_dict in matrix.items():
        items = []
        for _, data in samples_dict.items():
            items.append({
                "sample_label": data["label"],
                "tests": data["tests"]
            })
        response.append({"analyst": analyst, "allocations": items})
        
    return response

@app.get("/grid-data", response_model=schemas.GridResponse)
def get_grid_data(db: Session = Depends(database.get_db)):
    samples = db.query(models.Sample).all()
    
    # 1. Collect all columns
    standard_cols = ["AR No.", "Product", "Batch No", "Received", "Status"]
    extra_keys = set()
    for s in samples:
        if s.extra_data:
            extra_keys.update(s.extra_data.keys())
            
    sorted_extra = sorted(list(extra_keys))
    all_columns = standard_cols + sorted_extra
    
    rows = []
    for s in samples:
        # Build Data Dict
        row_data = {
            "AR No.": s.ar_number,
            "Product": s.product_name,
            "Batch No": s.batch_no,
            "Received": str(s.received_on) if s.received_on else "",
            "Status": s.status
        }
        
        # Merge Extra
        if s.extra_data:
            test_map = {t.test_name: t for t in s.tests}
            
            for k, v in s.extra_data.items():
                str_val = str(v)
                row_data[k] = {"value": str_val} 
                
                # If this value matches a test name, attach metadata
                if str_val in test_map:
                    t = test_map[str_val]
                    row_data[k]["meta"] = {
                        "id": t.id,
                        "status": t.status,
                        "flag": t.flag,
                        "analyst": t.analyst
                    }
        
        # Ensure all columns exist
        for col in all_columns:
            if col not in row_data:
                 row_data[col] = {"value": ""}
            elif not isinstance(row_data[col], dict):
                 row_data[col] = {"value": row_data[col]} 
                 
        rows.append(schemas.GridRow(id=s.id, data=row_data, tests=s.tests))
        
    return schemas.GridResponse(columns=all_columns, rows=rows)

@app.post("/upload-shifts")
async def upload_shifts(file: UploadFile = File(...), db: Session = Depends(database.get_db)):
    import pandas as pd
    from datetime import datetime
    
    temp_file = f"shift_{file.filename}"
    try:
        with open(temp_file, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        df = pd.read_excel(temp_file, header=2)
        # Desktop logic: Name in Col 1 (B), Shifts from Col 7 (H)
        
        name_idx = 1
        date_start_idx = 7
        
        # Try to find Role column
        role_idx = -1
        for i, col in enumerate(df.columns):
            c = str(col).lower()
            if "role" in c or "designation" in c or "category" in c:
                role_idx = i
                break
        
        # Fallback: Check Column 4 (Index 4, 'E') or 2 (Index 2, 'C') if not found
        if role_idx == -1:
             # Heuristic: Column with few unique values might be role?
             # For now, default to Index 4 (Column E) as it is common in Client's format
             role_idx = 4 

        records = []
        count = 0
        
        for _, row in df.iterrows():
            name = row.iloc[name_idx]
            if pd.isna(name): continue
            name = str(name).strip()
            if not name: continue
            
            # Extract Role
            role = None
            if role_idx >= 0 and role_idx < df.shape[1]:
                val = row.iloc[role_idx]
                if not pd.isna(val):
                    role = str(val).strip()

            for col_idx in range(date_start_idx, df.shape[1]):
                raw_date = df.columns[col_idx]
                shift_val = row.iloc[col_idx]
                
                if pd.isna(shift_val): continue
                shift_code = str(shift_val).strip().upper()
                if not shift_code: continue
                
                # Parse date (Header)
                try:
                    if isinstance(raw_date, datetime):
                        dt = raw_date.date()
                    else:
                        dt = pd.to_datetime(raw_date).date()
                except:
                    continue
                    
                # Upsert logic: Delete existing for this analyst/date
                db.query(models.AnalystShift).filter(
                    models.AnalystShift.analyst_name == name,
                    models.AnalystShift.date == dt
                ).delete()
                
                db.add(models.AnalystShift(
                    analyst_name=name,
                    role=role,
                    date=dt,
                    shift_code=shift_code
                ))
                count += 1
                
        db.commit()
        return {"status": "success", "imported": count}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if os.path.exists(temp_file):
            os.remove(temp_file)

@app.get("/shifts")
def get_shifts(db: Session = Depends(database.get_db)):
    shifts = db.query(models.AnalystShift).all()
    # Return list of { analyst_name, date, shift_code }
    return shifts


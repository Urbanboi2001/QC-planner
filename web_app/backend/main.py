from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form, status
# hot reload trigger
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from sqlalchemy import text as sa_text
import shutil
import os
import auth
import datetime
import models, database, schemas
from import_data import import_data
from typing import List

# Create DB Tables
models.Base.metadata.create_all(bind=database.engine)

# Add skip_hplc column if missing (migration for existing DBs)
try:
    with database.engine.connect() as conn:
        conn.execute(sa_text('ALTER TABLE test_allocations ADD COLUMN skip_hplc BOOLEAN DEFAULT 0'))
        conn.commit()
    print("[Migration] Added skip_hplc column to test_allocations")
except Exception:
    pass

app = FastAPI(title="QC Planner API")

# Allow CORS (for React frontend)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # Allow all for dev
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(database.get_db)):
    payload = auth.decode_access_token(token)
    if not payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    username = payload.get("sub")
    user = db.query(models.User).filter(models.User.username == username).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user

def admin_required(current_user: models.User = Depends(get_current_user)):
    if current_user.role != "Admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin permissions required")
    return current_user

@app.on_event("startup")
def create_default_admin():
    db = database.SessionLocal()
    admin_user = db.query(models.User).filter(models.User.username == "admin").first()
    hashed = auth.get_password_hash("admin")
    if not admin_user:
        db.add(models.User(username="admin", hashed_password=hashed, role="Admin"))
    else:
        if not auth.verify_password("admin", admin_user.hashed_password):
            admin_user.hashed_password = hashed
    
    hplc_ids = [
        'SK/QC/IN/064', 'SK/QC/IN/065', 'SK/QC/IN/066', 'SK/QC/IN/067',
        'SK/QC/IN/068', 'SK/QC/IN/069', 'SK/QC/IN/072', 'SK/QC/IN/161',
        'SK/QC/IN/162', 'SK/QC/IN/163', 'SK/QC/IN/164', 'SK/QC/IN/165',
        'SK/QC/IN/167', 'SK/QC/IN/198', 'SK/QC/IN/199', 'SK/QC/IN/209',
        'SK/QC/IN/210', 'SK/QC/IN/277', 'SK/QC/IN/278', 'SK/QC/IN/208',
        'SK/QC/IN/249'
    ]
    for name in hplc_ids:
        if not db.query(models.HPLCInstrument).filter(models.HPLCInstrument.name == name).first():
            db.add(models.HPLCInstrument(name=name, status="Idle"))
            
    db.commit()
    db.close()

@app.get("/health")
def health_check():
    return {"status": "ok", "db_path": _get_db_path_display()}

def _get_db_path_display():
    try:
        return database._get_db_path()
    except Exception as e:
        return f"error: {e}"

@app.post("/token", response_model=schemas.Token)
def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(database.get_db)):
    user = db.query(models.User).filter(models.User.username == form_data.username).first()
    if not user:
        print(f"[LOGIN FAIL] User '{form_data.username}' not found")
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    if not auth.verify_password(form_data.password, user.hashed_password):
        print(f"[LOGIN FAIL] Password mismatch for user '{form_data.username}'")
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    
    access_token = auth.create_access_token(data={"sub": user.username, "role": user.role})
    return {"access_token": access_token, "token_type": "bearer", "role": user.role, "username": user.username}

@app.get("/users", response_model=List[schemas.UserResponse])
def get_users(db: Session = Depends(database.get_db), current_user: models.User = Depends(admin_required)):
    return db.query(models.User).all()

@app.post("/users", response_model=schemas.UserResponse)
def create_user(user: schemas.UserCreate, db: Session = Depends(database.get_db), current_user: models.User = Depends(admin_required)):
    existing = db.query(models.User).filter(models.User.username == user.username).first()
    if existing:
        raise HTTPException(status_code=400, detail="Username already registered")
        
    if user.email:
        existing_email = db.query(models.User).filter(models.User.email == user.email).first()
        if existing_email:
            raise HTTPException(status_code=400, detail="Email already registered")

    hashed = auth.get_password_hash(user.password)
    new_user = models.User(username=user.username, email=user.email, hashed_password=hashed, role=user.role)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user

@app.delete("/users/{user_id}")
def delete_user(user_id: int, db: Session = Depends(database.get_db), current_user: models.User = Depends(admin_required)):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.username == "admin":
        raise HTTPException(status_code=400, detail="Cannot delete default admin")
    db.delete(user)
    db.commit()
    return {"status": "deleted"}

@app.post("/admin/reset-password")
def admin_reset_password(payload: schemas.AdminResetPasswordRequest, db: Session = Depends(database.get_db), current_user: models.User = Depends(admin_required)):
    user = db.query(models.User).filter(models.User.id == payload.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.hashed_password = auth.get_password_hash(payload.new_password)
    db.commit()
    return {"status": "success", "message": f"Password for {user.username} updated"}

@app.post("/forgot-password")
def forgot_password(payload: schemas.ForgotPasswordRequest, db: Session = Depends(database.get_db)):
    user = db.query(models.User).filter(models.User.email == payload.email).first()
    if not user:
        return {"status": "success", "message": "If the email is registered, a reset link was sent."}
    
    token = auth.create_password_reset_token(user.email)
    reset_url = f"http://localhost:5173/?reset_token={token}"
    print("\\n" + "="*50)
    print("PASSWORD RESET LINK GENERATED:")
    print(f"For User: {user.username} ({user.email})")
    print(f"Link: {reset_url}")
    print("="*50 + "\\n")
    
    return {"status": "success", "message": "If the email is registered, a reset link was sent."}

@app.post("/reset-password")
def reset_password(payload: schemas.ResetPasswordRequest, db: Session = Depends(database.get_db)):
    email = auth.verify_password_reset_token(payload.token)
    if not email:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token")
        
    user = db.query(models.User).filter(models.User.email == email).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
        
    user.hashed_password = auth.get_password_hash(payload.new_password)
    db.commit()
    return {"status": "success", "message": "Password updated successfully"}


@app.post("/import")
async def upload_import_file(file: UploadFile = File(...), mode: str = Form("append")):
    temp_file = f"temp_{file.filename}"
    try:
        with open(temp_file, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        result = import_data(temp_file, mode)
        return {"status": "success", "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if os.path.exists(temp_file):
            os.remove(temp_file)

@app.post("/import/kitting")
async def upload_kitting_file(file: UploadFile = File(...), mode: str = Form("replace")):
    temp_file = f"temp_kitting_{file.filename}"
    try:
        with open(temp_file, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        from import_data import import_kitting_data_excel
        result = import_kitting_data_excel(temp_file, mode)
        return {"status": "success", "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if os.path.exists(temp_file):
            os.remove(temp_file)

@app.post("/import/prep-group")
async def upload_prep_group_file(file: UploadFile = File(...), mode: str = Form("replace")):
    temp_file = f"temp_prep_{file.filename}"
    try:
        with open(temp_file, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        from import_data import import_prep_group_master_excel
        result = import_prep_group_master_excel(temp_file, mode)
        return {"status": "success", "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if os.path.exists(temp_file):
            os.remove(temp_file)

@app.get("/export/prep-group-template")
def export_prep_group_template():
    import pandas as pd
    from fastapi.responses import FileResponse
    df = pd.DataFrame({
        "Prep Group ID": ["GRP-101", "GRP-102"],
        "Product Code": ["PRD-A-10mg", "PRD-B-20mg"],
        "Product Name": ["Aspirin 10mg", "Ibuprofen 20mg"],
        "Test Name": ["Assay", "Dissolution"],
        "Active Status": ["True", "True"]
    })
    temp_file = "Prep_Group_Template.xlsx"
    df.to_excel(temp_file, index=False)
    return FileResponse(temp_file, filename="Prep_Group_Template.xlsx", media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

@app.get("/export/sample-template")
def export_sample_template():
    import pandas as pd
    from fastapi.responses import FileResponse
    df = pd.DataFrame({
        "Year": ["2026", "2026"],
        "Week": ["W1", "W2"],
        "Month": ["May", "May"],
        "Sample Type": ["SFG", "STB"],
        "AR No.": ["AR-1001", "AR-1002"],
        "Product Name": ["GLuconorm SR", "ACOTIAMIDE ER 300mg"],
        "Material code": ["315745", "321212"],
        "Batch No": ["B123", "B124"],
        "Tentative Receive Date": ["2026-05-18", ""],
        "Received On": ["", "2026-05-18"],
        "Released On": ["", ""],
        "Status": ["Pending", "Pending"]
    })
    temp_file = "Sample_Template.xlsx"
    df.to_excel(temp_file, index=False)
    return FileResponse(temp_file, filename="Sample_Template.xlsx", media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

@app.get("/kitting/daily")
def get_daily_kitting(date: str = None, db: Session = Depends(database.get_db), current_user: models.User = Depends(get_current_user)):
    from datetime import datetime
    if not date:
        date = datetime.utcnow().strftime("%Y-%m-%d")
        
    allocs = db.query(models.TestAllocation).filter(
        models.TestAllocation.planned_date == date
    ).all()
    
    aggregated = {}
    breakdown = []
    grouped_allocs = {}
    
    for a in allocs:
        if not a.analyst or not a.sample_id: continue
        
        sample = db.query(models.Sample).filter(models.Sample.id == a.sample_id).first()
        if not sample: continue
        
        mat_code = None
        for k, v in sample.extra_data.items():
            if str(k).strip().lower() in ["material code", "material_code", "item code"]:
                mat_code = str(v).strip()
                break
                
        if not mat_code:
            continue
            
        # Try to find a specific match for this test
        kitting_master = db.query(models.KittingMaster).filter(
            models.KittingMaster.material_code == mat_code,
            models.KittingMaster.test_name == a.test_name
        ).first()
        
        # Fallback to general material requirements
        if not kitting_master:
            kitting_master = db.query(models.KittingMaster).filter(
                models.KittingMaster.material_code == mat_code,
                (models.KittingMaster.test_name == None) | (models.KittingMaster.test_name == "")
            ).first()
        
        if not kitting_master:
            continue
            
        reqs = kitting_master.requirements or {}
        
        key = (a.analyst, sample.product_name, a.test_name)
        if key not in grouped_allocs:
            grouped_allocs[key] = {
                "analyst": a.analyst,
                "product_name": sample.product_name,
                "test_name": a.test_name,
                "batches": set(),
                "items": {}
            }
            
        if sample.id not in grouped_allocs[key]["batches"]:
            is_first_batch = len(grouped_allocs[key]["batches"]) == 0
            grouped_allocs[key]["batches"].add(sample.id)
            for item, qty in reqs.items():
                try:
                    qty_int = int(qty)
                    
                    if not is_first_batch and "sample volumetric" not in str(item).lower():
                        continue
                        
                    # Add to breakdown
                    if item not in grouped_allocs[key]["items"]:
                        grouped_allocs[key]["items"][item] = 0
                    grouped_allocs[key]["items"][item] += qty_int
                    
                    # Add to totals
                    if item not in aggregated:
                        aggregated[item] = 0
                    aggregated[item] += qty_int
                except:
                    pass
                    
    for v in grouped_allocs.values():
        v["batch_count"] = len(v["batches"])
        del v["batches"]
        breakdown.append(v)
        
    breakdown.sort(key=lambda x: (x["analyst"], x["product_name"] or ""))
                
    return {
        "date": date,
        "totals": aggregated,
        "breakdown": breakdown
    }

@app.get("/kitting/master")
def get_kitting_master(db: Session = Depends(database.get_db), current_user: models.User = Depends(get_current_user)):
    return db.query(models.KittingMaster).all()

@app.get("/samples", response_model=List[schemas.SampleBase])
def get_samples(db: Session = Depends(database.get_db)):
    # Eager load tests
    samples = db.query(models.Sample).all()
    return samples

def update_sample_statuses(db: Session, sample_ids: set):
    from datetime import date, datetime
    if not sample_ids: return
    samples = db.query(models.Sample).filter(models.Sample.id.in_(sample_ids)).all()
    for s in samples:
        tests = s.tests
        if not tests:
            s.status = "Pending"
            continue
            
        all_completed = True
        any_allocated = False
        any_completed = False
        
        for t in tests:
            if t.status == "completed":
                any_completed = True
            elif t.status in ("allocated", "in_progress", "paused"):
                any_allocated = True
                all_completed = False
            else:
                all_completed = False
                
        if all_completed and len(tests) > 0:
            s.status = "Completed"
            if not s.released_on:
                s.released_on = date.today()
            
            extra = s.extra_data or {}
            due_str = extra.get("OTIF / Due date")
            if due_str:
                try:
                    due_date = datetime.strptime(due_str, "%Y-%m-%d").date()
                    extra["OTIF Status"] = "HIT" if s.released_on <= due_date else "MISS"
                except Exception:
                    pass
            s.extra_data = extra
            from sqlalchemy.orm.attributes import flag_modified
            flag_modified(s, "extra_data")

        else:
            if s.released_on:
                s.released_on = None
                extra = s.extra_data or {}
                if "OTIF Status" in extra:
                    extra["OTIF Status"] = ""
                s.extra_data = extra
                from sqlalchemy.orm.attributes import flag_modified
                flag_modified(s, "extra_data")

            if any_allocated or any_completed:
                s.status = "Under analysis"
            else:
                s.status = "Pending"
    db.commit()

@app.patch("/samples/{sample_id}")
def update_sample(sample_id: int, payload: dict, db: Session = Depends(database.get_db)):
    sample = db.query(models.Sample).filter(models.Sample.id == sample_id).first()
    if not sample:
        raise HTTPException(status_code=404, detail="Sample not found")
    
    from datetime import datetime
    for key, value in payload.items():
        if hasattr(sample, key):
            # Parse date strings to date objects if the column is a Date type
            if key in ['received_on', 'tentative_receive_date', 'released_on'] and isinstance(value, str):
                if value.strip() == "":
                    value = None
                else:
                    try:
                        value = datetime.strptime(value.split("T")[0], "%Y-%m-%d").date()
                    except ValueError:
                        pass # Ignore parsing errors if format doesn't match
            setattr(sample, key, value)
    
    db.commit()
    db.refresh(sample)
    return sample

@app.post("/allocate")
def allocate_tests(payload: schemas.AllocateRequest, db: Session = Depends(database.get_db)):
    tests = db.query(models.TestAllocation).filter(models.TestAllocation.id.in_(payload.test_ids)).all()
    count = 0
    sample_ids = set()
    for t in tests:
        t.analyst = payload.analyst
        t.planned_date = payload.date
        t.status = "allocated"
        sample_ids.add(t.sample_id)
        count += 1
    
    db.commit()
    update_sample_statuses(db, sample_ids)
    return {"status": "success", "updated": count}

@app.post("/stage")
def stage_tests(payload: schemas.StageRequest, db: Session = Depends(database.get_db)):
    tests = db.query(models.TestAllocation).filter(models.TestAllocation.id.in_(payload.test_ids)).all()
    count = 0
    sample_ids = set()
    for t in tests:
        if payload.stage_type == "hypo":
            t.hypo_count += 1
            suffix = f"(Hypothesis {t.hypo_count})"
        else:
            t.retest_count += 1
            suffix = f"(Retest {t.retest_count})"
            
        new_test = models.TestAllocation(
            sample_id=t.sample_id,
            test_name=f"{t.test_name} {suffix}",
            column_index=t.column_index,
            status="allocated",
            analyst=payload.analyst,
            planned_date=payload.date,
            flag=None,
            history=[],
            hypo_count=0,
            retest_count=0
        )
        db.add(new_test)
        sample_ids.add(t.sample_id)
        count += 1
        
    db.commit()
    update_sample_statuses(db, sample_ids)
    return {"status": "success", "created": count}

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
def get_matrix(start_date: str = None, end_date: str = None, fixed_analyst: str = None, db: Session = Depends(database.get_db), current_user: models.User = Depends(get_current_user)):
    alloc_query = db.query(models.TestAllocation).filter(models.TestAllocation.status.in_(["allocated", "in_progress", "paused", "completed"]))
    if current_user.role == "Analyst":
        alloc_query = alloc_query.filter(models.TestAllocation.analyst == current_user.username)
    allocs = alloc_query.all()
    
    from datetime import datetime
    try:
        sd = datetime.fromisoformat(start_date).date() if start_date else None
    except: sd = None
    try:
        ed = datetime.fromisoformat(end_date).date() if end_date else None
    except: ed = None

    by_key = {}
    for a in allocs:
        if not a.analyst or not a.planned_date: continue
        if fixed_analyst and a.analyst != fixed_analyst: continue
        
        try:
            if isinstance(a.planned_date, str):
                pd_dt = datetime.strptime(a.planned_date, "%Y-%m-%d").date()
            elif hasattr(a.planned_date, "date"):
                pd_dt = a.planned_date.date()
            else:
                pd_dt = a.planned_date # assume it's already a date
        except:
            continue
            
        if sd and pd_dt < sd: continue
        if ed and pd_dt > ed: continue
        
        s = db.query(models.Sample).filter(models.Sample.id == a.sample_id).first()
        if not s: continue
        
        batch = s.batch_no or ""
        prod = s.product_name or ""
        stype = s.sample_type or ""
        
        d_str = pd_dt.strftime("%d-%b-%y")
        key = (a.analyst, d_str)
        if key not in by_key: by_key[key] = {}
        
        group_key = (prod, stype, a.test_name, a.hypo_count, a.retest_count, a.status)
        if group_key not in by_key[key]:
            by_key[key][group_key] = []
        if batch:
            by_key[key][group_key].append(batch)
            
    # Format the grouped items
    formatted_by_key = {}
    for key, grouped_items in by_key.items():
        formatted_by_key[key] = []
        for g_key, batches in grouped_items.items():
            prod, stype, test_name, hypo, retest, status = g_key
            b_count = len(batches)
            b_str = f" ({b_count} batches)" if b_count > 1 else " (1 batch)"
            
            status_str = ""
            if status == "in_progress": status_str = " [RUNNING]"
            elif status == "paused": status_str = " [PAUSED]"
            elif status == "completed": status_str = " [COMPLETED]"
            
            text = f"{prod} - {stype} - {test_name}{b_str}{status_str}".strip(" -")
            if hypo > 0: text += f" (Hypothesis {hypo})"
            elif retest > 0: text += f" (Retest {retest})"
            formatted_by_key[key].append(text)

    analysts = sorted(list(set([k[0] for k in formatted_by_key.keys()])))
    try:
        dates = sorted(list(set([k[1] for k in formatted_by_key.keys()])), key=lambda d: datetime.strptime(d, "%d-%b-%y"))
    except:
        dates = sorted(list(set([k[1] for k in formatted_by_key.keys()])))
        
    rows = []
    for analyst in analysts:
        row_dict = {"analyst": analyst, "dates": {}}
        for d in dates:
            items = formatted_by_key.get((analyst, d), [])
            row_dict["dates"][d] = "\n".join(items) if items else ""
        rows.append(row_dict)
        
    return {"columns": dates, "rows": rows}

@app.get("/grid-data", response_model=schemas.GridResponse)
def get_grid_data(db: Session = Depends(database.get_db), current_user: models.User = Depends(get_current_user)):
    if current_user.role == "Analyst":
        allocs = db.query(models.TestAllocation).filter(models.TestAllocation.analyst == current_user.username).all()
        sample_ids = {a.sample_id for a in allocs}
        samples = db.query(models.Sample).filter(models.Sample.id.in_(sample_ids)).all() if sample_ids else []
        for s in samples:
            s.tests = [t for t in s.tests if t.analyst == current_user.username]
    else:
        samples = db.query(models.Sample).all()
    
    # 1. Collect all columns
    standard_cols = ["Sample Key", "Sample Type", "AR No.", "Product", "Batch No", "Tentative Receive Date", "Received", "Released On", "Status"]
    extra_keys = set()
    for s in samples:
        if s.extra_data:
            extra_keys.update(s.extra_data.keys())
            
    import re
    def natural_sort_key(s):
        return [int(text) if text.isdigit() else text.lower() for text in re.split(r'(\d+)', s)]
        
    sorted_extra = sorted(list(extra_keys), key=natural_sort_key)
    all_columns = standard_cols + sorted_extra
    
    rows = []
    for s in samples:
        # Build Data Dict
        row_data = {
            "Sample Key": s.sample_key,
            "Sample Type": s.sample_type or "",
            "AR No.": s.ar_number,
            "Product": s.product_name,
            "Batch No": s.batch_no,
            "Tentative Receive Date": str(s.tentative_receive_date) if s.tentative_receive_date else "",
            "Received": str(s.received_on) if s.received_on else "",
            "Released On": str(s.released_on) if s.released_on else "",
            "Status": s.status
        }
        
        # Merge Extra
        test_map = {t.test_name: t for t in s.tests}
        
        if s.extra_data:
            for k, v in s.extra_data.items():
                str_val = str(v)
                row_data[k] = {"value": str_val} 
                
                # If this value matches a test name, attach metadata
                if str_val in test_map:
                    t = test_map.pop(str_val)
                    row_data[k]["meta"] = {
                        "id": t.id,
                        "status": t.status,
                        "flag": t.flag,
                        "analyst": t.analyst,
                        "hypo_count": t.hypo_count,
                        "retest_count": t.retest_count
                    }
            
        # For any tests that were allocated but not explicitly in extra_data,
        # add them as dynamic TestN columns
        idx = 1
        for t_name, t in test_map.items():
            while f"Test{idx}" in row_data:
                idx += 1
            col_name = f"Test{idx}"
            if col_name not in all_columns:
                all_columns.append(col_name)
            row_data[col_name] = {
                "value": t_name,
                "meta": {
                    "id": t.id,
                    "status": t.status,
                    "flag": t.flag,
                    "analyst": t.analyst,
                    "hypo_count": t.hypo_count,
                    "retest_count": t.retest_count
                }
            }
            idx += 1
        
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
        section_idx = 3 # Column D
        
        # Clear existing shift data in the database
        db.query(models.AnalystShift).delete()
        db.flush()

        count = 0
        
        for _, row in df.iterrows():
            name = row.iloc[name_idx]
            if pd.isna(name): continue
            name = str(name).strip()
            if not name: continue
            
            # Extract Section (Role) from Column D
            section = None
            if section_idx < df.shape[1]:
                val = row.iloc[section_idx]
                if not pd.isna(val):
                    section = str(val).strip()

            if not section:
                continue
            sec_lower = section.lower()
            # Import shifts for both Preparators and Chromatographers (used by different dashboards).
            if ("preparator" not in sec_lower) and ("chromatographer" not in sec_lower) and ("chromatography" not in sec_lower):
                continue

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
                    
                db.add(models.AnalystShift(
                    analyst_name=name,
                    role=section,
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
def get_shifts(db: Session = Depends(database.get_db), current_user: models.User = Depends(get_current_user)):
    query = db.query(models.AnalystShift)
    # Removing Analyst filter so analysts can see everyone's shift to handover tasks
    shifts = query.all()
    # Return list of { analyst_name, date, shift_code }
    return shifts

# Standalone HPLC board helper (no auth): shift codes are not sensitive and are displayed on shopfloor boards.
@app.get("/hplc/shifts")
def get_hplc_shifts(db: Session = Depends(database.get_db)):
    shifts = db.query(models.AnalystShift).all()
    return [
        {
            "analyst_name": s.analyst_name,
            "date": str(s.date) if s.date else None,
            "shift_code": s.shift_code,
            "role": s.role,
        }
        for s in shifts
    ]

@app.delete("/shifts")
def clear_all_shifts(db: Session = Depends(database.get_db), current_user: models.User = Depends(get_current_user)):
    db.query(models.AnalystShift).delete()
    db.commit()
    return {"status": "success", "message": "All shifts cleared"}

@app.post("/complete")
def complete_tests(payload: schemas.CompleteRequest, db: Session = Depends(database.get_db)):
    tests = db.query(models.TestAllocation).filter(models.TestAllocation.id.in_(payload.test_ids)).all()
    count = 0
    sample_ids = set()
    from datetime import datetime
    now = datetime.utcnow()
    for t in tests:
        if t.status == "in_progress" and t.active_timer_start:
            dur = int((now - t.active_timer_start).total_seconds())
            t.total_time_seconds = (t.total_time_seconds or 0) + dur
            t.active_timer_start = None
            db.add(models.TestSessionLog(test_allocation_id=t.id, analyst_username=t.analyst, action_type="complete", timestamp=now, duration_seconds=dur))
        
        t.status = "completed"
        sample_ids.add(t.sample_id)
        count += 1
    db.commit()
    update_sample_statuses(db, sample_ids)
    return {"status": "success", "updated": count}

@app.post("/tests/{test_id}/action")
def perform_test_action(test_id: int, payload: dict, db: Session = Depends(database.get_db), current_user: models.User = Depends(get_current_user)):
    from datetime import datetime
    action = payload.get("action")
    t = db.query(models.TestAllocation).filter(models.TestAllocation.id == test_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Test not found")
        
    now = datetime.utcnow()
    duration_seconds = 0
    
    if action == "start":
        if t.status == "in_progress": return {"status": "success", "message": "Already started"}
        t.status = "in_progress"
        t.active_timer_start = now
        db.add(models.TestSessionLog(test_allocation_id=t.id, analyst_username=current_user.username, action_type="start", timestamp=now))
        
    elif action in ("pause", "handover"):
        if action == "pause" and t.status != "in_progress":
            return {"status": "success", "message": f"Cannot pause - not in progress"}
        
        if t.active_timer_start:
            duration_seconds = int((now - t.active_timer_start).total_seconds())
            t.total_time_seconds = (t.total_time_seconds or 0) + duration_seconds
            t.active_timer_start = None
            
        t.status = "paused"
        if action == "handover":
            new_analyst = payload.get("new_analyst")
            new_date = payload.get("new_date")
            note = payload.get("handover_note")
            
            if note:
                note_entry = f"[{current_user.username}]: {note}"
                if t.handover_notes:
                    t.handover_notes = t.handover_notes + "\n" + note_entry
                else:
                    t.handover_notes = note_entry

            if new_analyst:
                t.status = "allocated"
                t.analyst = new_analyst
                if new_date:
                    try:
                        t.planned_date = datetime.strptime(new_date, "%Y-%m-%d").date()
                    except:
                        pass
            else:
                t.status = "unallocated"
                t.analyst = None
            
        db.add(models.TestSessionLog(test_allocation_id=t.id, analyst_username=current_user.username, action_type=action, timestamp=now, duration_seconds=duration_seconds))
        
    db.commit()
    update_sample_statuses(db, {t.sample_id})
    return {"status": "success", "action": action}

@app.post("/outside-lab")
def outside_lab(payload: schemas.OutsideLabRequest, db: Session = Depends(database.get_db)):
    from datetime import timedelta
    tests = db.query(models.TestAllocation).filter(models.TestAllocation.id.in_(payload.test_ids)).all()
    count = 0
    sample_ids = set()
    for t in tests:
        t.analyst = "Outside Lab"
        t.status = "allocated"
        sample_ids.add(t.sample_id)
        
        # update the sample OTIF logic (+45 days)
        s = db.query(models.Sample).filter(models.Sample.id == t.sample_id).first()
        if s and s.tentative_receive_date:
            extra = s.extra_data or {}
            due = s.tentative_receive_date + timedelta(days=45)
            extra["OTIF / Due date"] = due.strftime("%Y-%m-%d")
            # We don't overwrite Completion Due here, it remains based on W1-W4 logic.
            if s.released_on:
                extra["OTIF Status"] = "HIT" if s.released_on <= due else "MISS"
            else:
                extra["OTIF Status"] = ""
            s.extra_data = extra
            
            from sqlalchemy.orm.attributes import flag_modified
            flag_modified(s, "extra_data")
        count += 1
    db.commit()
    update_sample_statuses(db, sample_ids)
    return {"status": "success", "updated": count}

@app.get("/analytics")
def get_analytics(
    fixed_analyst: str = None, 
    month: str = None, 
    sample_type: str = None,
    db: Session = Depends(database.get_db), 
    current_user: models.User = Depends(get_current_user)
):
    from sqlalchemy import extract, and_
    
    # 1. Query Samples first as they are the base
    sample_query = db.query(models.Sample)
    
    if sample_type:
        sample_query = sample_query.filter(models.Sample.sample_type == sample_type)
    
    if month:
        try:
            year, m = map(int, month.split("-"))
            sample_query = sample_query.filter(
                and_(
                    extract('year', models.Sample.received_on) == year,
                    extract('month', models.Sample.received_on) == m
                )
            )
        except:
            pass # Ignore invalid month format
            
    samples = sample_query.all()
    sample_ids = [s.id for s in samples]
    
    # 2. Query Allocations restricted by Samples
    alloc_query = db.query(models.TestAllocation).filter(models.TestAllocation.sample_id.in_(sample_ids))
    
    if current_user.role == "Analyst":
        alloc_query = alloc_query.filter(models.TestAllocation.analyst == current_user.username)
    elif fixed_analyst:
        alloc_query = alloc_query.filter(models.TestAllocation.analyst == fixed_analyst)
        
    allocs = alloc_query.all()
    
    # If filtered by analyst, we might want to re-filter samples to only those the analyst is working on
    if current_user.role == "Analyst" or fixed_analyst:
        filtered_sample_ids = {a.sample_id for a in allocs}
        samples = [s for s in samples if s.id in filtered_sample_ids]
    
    status_counts = {"Pending": 0, "Under analysis": 0, "Completed": 0}
    product_counts = {}
    for s in samples:
        st = s.status or "Pending"
        if st in status_counts: status_counts[st] += 1
        else: status_counts[st] = 1
        
        prod = s.product_name or "Unknown"
        product_counts[prod] = product_counts.get(prod, 0) + 1
        
    workload = {}
    event_counts = {"OOS": 0, "OOT": 0, "DEV": 0}
    test_times = {} # test_name -> [times]
    analyst_times = {} # analyst -> [times]

    for a in allocs:
        if a.analyst and a.status == "allocated":
            workload[a.analyst] = workload.get(a.analyst, 0) + 1
        
        if a.flag in event_counts:
            event_counts[a.flag] += 1
            
        if a.status == "completed" and a.total_time_seconds:
            # Average analysis time by test
            t_name = a.test_name or "Unknown"
            if t_name not in test_times: test_times[t_name] = []
            test_times[t_name].append(a.total_time_seconds)
            
            # Average analysis time by analyst
            if a.analyst:
                if a.analyst not in analyst_times: analyst_times[a.analyst] = []
                analyst_times[a.analyst].append(a.total_time_seconds)
            
    # Calculate averages (in hours for better readability in charts)
    avg_time_by_test = {k: sum(v)/len(v)/3600 for k, v in test_times.items() if v}
    avg_time_by_analyst = {k: sum(v)/len(v)/3600 for k, v in analyst_times.items() if v}

    # Simple OTIF metrics
    otif_hits = 0
    otif_misses = 0
    for s in samples:
        st = (s.extra_data or {}).get("OTIF Status", "")
        if st == "HIT": otif_hits += 1
        elif st == "MISS": otif_misses += 1
        
    safe_allocs = []
    for a in allocs:
        pd_str = ""
        if a.planned_date:
            if isinstance(a.planned_date, str):
                pd_str = a.planned_date
            elif hasattr(a.planned_date, "strftime"):
                pd_str = a.planned_date.strftime("%Y-%m-%d")
            else:
                pd_str = str(a.planned_date)

        safe_allocs.append({
            "id": a.id, "sample_id": a.sample_id, "test_name": a.test_name, "analyst": a.analyst,
            "status": a.status, "planned_date": pd_str,
            "total_time_seconds": a.total_time_seconds or 0,
            "handover_notes": a.handover_notes or "",
            "flag": a.flag
        })

    safe_samples = [{"id": s.id, "sample_id": s.sample_key, "product_name": s.product_name, "batch_no": s.batch_no, "ar_number": s.ar_number, "sample_type": s.sample_type, "status": s.status} for s in samples]
    
    return {
        "status_counts": status_counts,
        "workload": workload,
        "otif": {"HIT": otif_hits, "MISS": otif_misses},
        "total_samples": len(samples),
        "event_counts": event_counts,
        "product_counts": product_counts,
        "avg_time_by_test": avg_time_by_test,
        "avg_time_by_analyst": avg_time_by_analyst,
        "allocations": safe_allocs,
        "samples": safe_samples
    }



@app.get("/export")
def export_grid(db: Session = Depends(database.get_db), current_user: models.User = Depends(get_current_user)):
    import pandas as pd
    from io import BytesIO
    from fastapi.responses import StreamingResponse
    
    grid = get_grid_data(db=db, current_user=current_user)
    
    rows_list = []
    for r in grid.rows:
        row_dict = {}
        for col in grid.columns:
            val = r.data[col]["value"] if col in r.data else ""
            if isinstance(val, str) and len(val) >= 10:
                import re
                if re.match(r'^\d{4}-\d{2}-\d{2}$', val.split('T')[0]):
                    d_part = val.split('T')[0]
                    y, m, d = d_part.split('-')
                    val = f"{d}-{m}-{y[2:]}"
            row_dict[col] = val
        rows_list.append(row_dict)
        
    df = pd.DataFrame(rows_list)
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='QC_Planner_Export')
    output.seek(0)
    
    headers = {
        'Content-Disposition': 'attachment; filename="QC_Planner_Export.xlsx"',
        'Access-Control-Expose-Headers': 'Content-Disposition'
    }
    return StreamingResponse(output, headers=headers, media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

@app.get("/settings/{key}")
def get_setting(key: str, db: Session = Depends(database.get_db)):
    setting = db.query(models.AppSetting).filter(models.AppSetting.key == key).first()
    if not setting:
        return {"key": key, "value": {}}
    return {"key": setting.key, "value": setting.value}

@app.post("/settings/")
def update_setting(payload: schemas.SettingRequest, db: Session = Depends(database.get_db), current_user: models.User = Depends(get_current_user)):
    setting = db.query(models.AppSetting).filter(models.AppSetting.key == payload.key).first()
    if setting:
        setting.value = payload.value
    else:
        setting = models.AppSetting(key=payload.key, value=payload.value)
        db.add(setting)
    db.commit()
    db.refresh(setting)
    return {"key": setting.key, "value": setting.value}


# --- HPLC Endpoints ---

@app.get("/hplc/instruments", response_model=List[schemas.HPLCInstrumentBase])
def get_hplc_instruments(db: Session = Depends(database.get_db)):
    return db.query(models.HPLCInstrument).order_by(models.HPLCInstrument.id).all()

# Chromatographer assignment helpers (stored in AppSetting to avoid DB migrations)
# Key format: hplc.chromatographer.<instrument_id> -> { name: string, date: 'YYYY-MM-DD' }
@app.get("/hplc/chromatographer-assignments")
def get_hplc_chromatographer_assignments(db: Session = Depends(database.get_db)):
    prefix = "hplc.chromatographer."
    rows = db.query(models.AppSetting).filter(models.AppSetting.key.like(f"{prefix}%")).all()
    out = {}
    for r in rows:
        try:
            inst_id = int(r.key[len(prefix):])
        except Exception:
            continue
        out[inst_id] = r.value or {}
    return out

@app.post("/hplc/instruments/{inst_id}/chromatographer")
def set_hplc_chromatographer(inst_id: int, payload: dict, db: Session = Depends(database.get_db)):
    """
    payload: { name: string }
    """
    name = str(payload.get("name") or payload.get("chromatographer") or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="name is required")

    inst = db.query(models.HPLCInstrument).filter(models.HPLCInstrument.id == inst_id).first()
    if not inst:
        raise HTTPException(status_code=404, detail="HPLC not found")

    key = f"hplc.chromatographer.{inst_id}"
    value = {"name": name}

    setting = db.query(models.AppSetting).filter(models.AppSetting.key == key).first()
    if setting:
        setting.value = value
    else:
        db.add(models.AppSetting(key=key, value=value))
    db.commit()
    return {"status": "success", "instrument_id": inst_id, "value": value}

@app.get("/hplc/chromatographers")
def get_available_chromatographers(date: str, db: Session = Depends(database.get_db)):
    """
    Returns chromatographers available on a given date based on imported shifts.
    """
    date = (date or "").strip()
    if not date:
        raise HTTPException(status_code=400, detail="date query param is required (YYYY-MM-DD)")

    rows = db.query(models.AnalystShift).filter(models.AnalystShift.date == date).all()

    def is_available(code: str) -> bool:
        c = (code or "").strip().upper()
        return bool(c) and c not in {"L", "OFF", "WO", "PL", "SL", "CL", "X"}

    names = set()
    for r in rows:
        role = (r.role or "").strip().lower()
        if ("chromatographer" not in role) and ("chromatography" not in role):
            continue
        if not is_available(r.shift_code):
            continue
        if r.analyst_name:
            names.add(r.analyst_name.strip())

    return sorted(names)

@app.post("/hplc/instruments/{inst_id}/flush")
def refresh_hplc_flush(inst_id: int, db: Session = Depends(database.get_db)):
    import datetime
    inst = db.query(models.HPLCInstrument).filter(models.HPLCInstrument.id == inst_id).first()
    if not inst:
        raise HTTPException(status_code=404, detail="HPLC not found")
    
    today = datetime.date.today()
    days_ahead = 0 - today.weekday()
    if days_ahead <= 0:
        days_ahead += 7
    next_monday = today + datetime.timedelta(days=days_ahead)
    
    inst.flushing_due_date = next_monday
    db.commit()
    db.refresh(inst)
    return {"status": "success", "new_date": str(inst.flushing_due_date)}

@app.get("/hplc/active_allocations")
def get_active_hplc_allocations(db: Session = Depends(database.get_db)):
    allocs = db.query(models.HPLCAllocation).filter(models.HPLCAllocation.status.in_(["Allocated", "Running", "Reporting Parked"])).all()
    res = []
    for a in allocs:
        test = db.query(models.TestAllocation).filter(models.TestAllocation.id == a.test_allocation_id).first()
        sample = db.query(models.Sample).filter(models.Sample.id == test.sample_id).first() if test else None
        res.append({
            "id": a.id,
            "hplc_id": a.hplc_id,
            "status": a.status,
            "test_name": test.test_name if test else "Unknown",
            "sample_key": sample.sample_key if sample else "Unknown",
            "product_name": sample.product_name if sample else "",
            "analyst": test.analyst if test else "",
            "planned_date": str(test.planned_date) if test and test.planned_date else "",
            "test_allocation_id": test.id if test else None,
            "flag": test.flag if test else None
        })
    return res
    pass

@app.get("/hplc/queue")
def get_hplc_queue(db: Session = Depends(database.get_db)):
    # Fetch tests that don't have an active HPLC allocation and aren't marked completed natively.
    active_allocs = db.query(models.HPLCAllocation).filter(models.HPLCAllocation.status.in_(["Allocated", "Running", "Reporting Parked"])).all()
    active_test_ids = [a.test_allocation_id for a in active_allocs]
    
    queue = db.query(models.TestAllocation).filter(
        models.TestAllocation.analyst != None,
        models.TestAllocation.status != "completed",
        models.TestAllocation.skip_hplc != True,
        ~models.TestAllocation.id.in_(active_test_ids)
    ).all()
    res = []
    for test in queue:
        sample = db.query(models.Sample).filter(models.Sample.id == test.sample_id).first()
        res.append({
            "id": test.id,
            "test_name": test.test_name,
            "status": test.status,
            "sample_key": sample.sample_key if sample else "Unknown",
            "product_name": sample.product_name if sample else "",
            "ar_number": sample.ar_number if sample else "",
            "analyst": test.analyst,
            "planned_date": str(test.planned_date) if test.planned_date else "",
            "flag": test.flag,
            "skip_hplc": test.skip_hplc
        })
    return res

@app.post("/hplc/allocate")
def allocate_hplc(req: schemas.HPLCAllocateGroupRequest, db: Session = Depends(database.get_db)):
    instrument = db.query(models.HPLCInstrument).filter(models.HPLCInstrument.id == req.hplc_id).first()
    if not instrument:
        raise HTTPException(status_code=404, detail="HPLC not found")
    # Allow adding more tests to an instrument that is already allocated/running.
    # The status flow is controlled by /hplc/allocation/{id}/status; allocation should be additive.
    if instrument.status not in ["Idle", "Allocated", "Running"]:
        raise HTTPException(status_code=400, detail=f"HPLC is not available for allocation (status={instrument.status})")
        
    for tid in req.test_ids:
        test = db.query(models.TestAllocation).filter(models.TestAllocation.id == tid).first()
        if test:
            allocation = models.HPLCAllocation(
                test_allocation_id=test.id,
                hplc_id=instrument.id,
                status="Allocated",
                allocated_on=datetime.datetime.utcnow()
            )
            db.add(allocation)
    
    if instrument.status == "Idle":
        instrument.status = "Allocated"
    db.commit()
    return {"message": "Allocated"}

@app.post("/hplc/allocation/{alloc_id}/status", response_model=schemas.HPLCAllocationBase)
def update_hplc_allocation_status(alloc_id: int, req: schemas.HPLCStatusRequest, db: Session = Depends(database.get_db)):
    alloc = db.query(models.HPLCAllocation).filter(models.HPLCAllocation.id == alloc_id).first()
    if not alloc:
        raise HTTPException(status_code=404, detail="Allocation not found")
        
    alloc.status = req.status
    instrument = db.query(models.HPLCInstrument).filter(models.HPLCInstrument.id == alloc.hplc_id).first()
    
    if req.status in ["OOS", "OOT", "DEV", "COMPLETION"]:
        if req.status == "COMPLETION":
            alloc.status = "Reporting Parked"
            
        alloc.completed_on = datetime.datetime.utcnow()
            
        if instrument:
            instrument.status = "Idle"
            
    elif req.status == "Release Parked":
        alloc.status = "Completed"
        test = db.query(models.TestAllocation).filter(models.TestAllocation.id == alloc.test_allocation_id).first()
        if test and test.status != "completed":
            test.status = "completed"
        if instrument:
            db.flush()
            remaining = db.query(models.HPLCAllocation).filter(
                models.HPLCAllocation.hplc_id == instrument.id,
                models.HPLCAllocation.id != alloc.id,
                models.HPLCAllocation.status.in_(["Allocated", "Running", "Reporting Parked"])
            ).all()
            if not remaining:
                instrument.status = "Idle"
                np_key = f"hplc.next_plan.{instrument.id}"
                np_setting = db.query(models.AppSetting).filter(models.AppSetting.key == np_key).first()
                if np_setting and np_setting.value and np_setting.value.get("test_ids"):
                    np_test_ids = np_setting.value["test_ids"]
                    for tid in np_test_ids:
                        np_test = db.query(models.TestAllocation).filter(models.TestAllocation.id == tid).first()
                        if np_test and np_test.status != "completed":
                            new_alloc = models.HPLCAllocation(
                                test_allocation_id=np_test.id,
                                hplc_id=instrument.id,
                                status="Allocated",
                                allocated_on=datetime.datetime.utcnow()
                            )
                            db.add(new_alloc)
                    instrument.status = "Allocated"
                    np_setting.value = {}
                    from sqlalchemy.orm.attributes import flag_modified
                    flag_modified(np_setting, "value")
            
    elif req.status == "Running":
        if instrument:
            instrument.status = "Running"
            
    db.commit()
    if req.status == "Release Parked" and test:
        update_sample_statuses(db, {test.sample_id})
    db.refresh(alloc)
    return alloc

@app.post("/hplc/unallocate")
def unallocate_hplc(payload: dict, db: Session = Depends(database.get_db)):
    """
    Move allocations back to HPLC queue (undo accidental allocation).
    Only allocations still in 'Allocated' state can be unallocated safely.
    payload: { allocation_ids: [1,2,3] }
    """
    allocation_ids = payload.get("allocation_ids") or payload.get("alloc_ids") or []
    if not isinstance(allocation_ids, list) or not allocation_ids:
        raise HTTPException(status_code=400, detail="allocation_ids must be a non-empty list")

    allocs = db.query(models.HPLCAllocation).filter(models.HPLCAllocation.id.in_(allocation_ids)).all()
    if len(allocs) != len(allocation_ids):
        raise HTTPException(status_code=404, detail="One or more allocations not found")

    # Prevent undo if analysis already started / reporting parked
    bad = [a.id for a in allocs if a.status != "Allocated"]
    if bad:
        raise HTTPException(status_code=400, detail=f"Only 'Allocated' allocations can be moved back to queue. Not allowed: {bad}")

    affected_instrument_ids = {a.hplc_id for a in allocs if a.hplc_id is not None}

    for a in allocs:
        a.status = "Queue"
        a.hplc_id = None
    db.flush()

    # Recompute instrument statuses for affected instruments
    for inst_id in affected_instrument_ids:
        inst = db.query(models.HPLCInstrument).filter(models.HPLCInstrument.id == inst_id).first()
        if not inst:
            continue
        remaining = db.query(models.HPLCAllocation).filter(
            models.HPLCAllocation.hplc_id == inst_id,
            models.HPLCAllocation.status.in_(["Allocated", "Running", "Reporting Parked"])
        ).all()
        if not remaining:
            inst.status = "Idle"
        elif any(r.status == "Running" for r in remaining):
            inst.status = "Running"
        else:
            inst.status = "Allocated"

    db.commit()
    return {"status": "success", "moved_back": len(allocs)}

@app.post("/hplc/queue/remove")
def remove_from_hplc_queue(payload: dict, db: Session = Depends(database.get_db)):
    test_ids = payload.get("test_ids", [])
    if not isinstance(test_ids, list) or not test_ids:
        raise HTTPException(status_code=400, detail="test_ids must be a non-empty list")
    tests = db.query(models.TestAllocation).filter(models.TestAllocation.id.in_(test_ids)).all()
    if len(tests) != len(test_ids):
        raise HTTPException(status_code=404, detail="One or more test allocations not found")
    active_allocs = db.query(models.HPLCAllocation).filter(
        models.HPLCAllocation.test_allocation_id.in_(test_ids),
        models.HPLCAllocation.status.in_(["Allocated", "Running", "Reporting Parked"])
    ).all()
    if active_allocs:
        raise HTTPException(status_code=400, detail="Cannot remove: some tests are actively allocated to an instrument. Unallocate first.")
    for t in tests:
        t.skip_hplc = True
    db.commit()
    return {"status": "success", "removed": len(tests)}

@app.post("/hplc/queue/restore")
def restore_to_hplc_queue(payload: dict, db: Session = Depends(database.get_db)):
    test_ids = payload.get("test_ids", [])
    if not isinstance(test_ids, list) or not test_ids:
        raise HTTPException(status_code=400, detail="test_ids must be a non-empty list")
    tests = db.query(models.TestAllocation).filter(models.TestAllocation.id.in_(test_ids)).all()
    for t in tests:
        t.skip_hplc = False
    db.commit()
    return {"status": "success", "restored": len(tests)}

@app.get("/hplc/next-plan")
def get_hplc_next_plan(db: Session = Depends(database.get_db)):
    prefix = "hplc.next_plan."
    rows = db.query(models.AppSetting).filter(models.AppSetting.key.like(f"{prefix}%")).all()
    out = {}
    for r in rows:
        try:
            inst_id = int(r.key[len(prefix):])
        except Exception:
            continue
        test_ids = (r.value or {}).get("test_ids") or []
        items = []
        for tid in test_ids:
            t = db.query(models.TestAllocation).filter(models.TestAllocation.id == tid).first()
            if not t:
                continue
            s = db.query(models.Sample).filter(models.Sample.id == t.sample_id).first()
            items.append({
                "test_id": t.id,
                "test_name": t.test_name or "",
                "product_name": s.product_name if s else "",
                "analyst": t.analyst or "",
                "planned_date": str(t.planned_date) if t.planned_date else "",
                "sample_key": s.sample_key if s else "",
                "flag": t.flag
            })
        if items:
            out[inst_id] = items
    return out

@app.post("/hplc/next-plan")
def set_hplc_next_plan(payload: dict, db: Session = Depends(database.get_db)):
    hplc_id = payload.get("hplc_id")
    test_ids = payload.get("test_ids") or []
    mode = payload.get("mode") or "append"
    if not hplc_id:
        raise HTTPException(status_code=400, detail="hplc_id is required")
    inst = db.query(models.HPLCInstrument).filter(models.HPLCInstrument.id == int(hplc_id)).first()
    if not inst:
        raise HTTPException(status_code=404, detail="HPLC not found")
    key = f"hplc.next_plan.{hplc_id}"
    setting = db.query(models.AppSetting).filter(models.AppSetting.key == key).first()
    if mode == "replace":
        final_ids = list(dict.fromkeys(test_ids))
    else:
        existing = (setting.value or {}).get("test_ids") or [] if setting else []
        final_ids = list(dict.fromkeys(existing + test_ids))
    value = {"test_ids": final_ids}
    if setting:
        setting.value = value
        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(setting, "value")
    else:
        db.add(models.AppSetting(key=key, value=value))
    db.commit()
    return {"status": "success", "hplc_id": hplc_id, "test_ids": final_ids}

@app.delete("/hplc/next-plan/{hplc_id}")
def clear_hplc_next_plan(hplc_id: int, db: Session = Depends(database.get_db)):
    key = f"hplc.next_plan.{hplc_id}"
    setting = db.query(models.AppSetting).filter(models.AppSetting.key == key).first()
    if setting:
        setting.value = {}
        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(setting, "value")
    db.commit()
    return {"status": "success"}

@app.get("/analytics/completion-prediction", response_model=schemas.PredictionResponse)
def get_completion_prediction(db: Session = Depends(database.get_db), current_user: models.User = Depends(get_current_user)):
    from datetime import datetime, date, timedelta
    import calendar
    from sqlalchemy import func

    today = date.today()

    # 1. Fetch pending samples (status == "pending" or "under analysis" or None/"")
    samples = db.query(models.Sample).filter(
        (models.Sample.status == "pending") | 
        (models.Sample.status == "under analysis") |
        (models.Sample.status == None) |
        (models.Sample.status == "")
    ).all()

    # We need to map Sample ID -> [uncompleted tests]
    sample_ids = [s.id for s in samples]
    if not sample_ids:
        return {"summary": {"total_pending_samples": 0, "total_required_hours": 0.0, "total_available_hours": 0.0}, "predictions_by_category": [], "high_risk_samples": []}

    tests = db.query(models.TestAllocation).filter(
        models.TestAllocation.sample_id.in_(sample_ids),
        models.TestAllocation.status != "completed"
    ).all()

    # Map sample_id -> required_seconds
    required_time_map = {}
    for t in tests:
        time_sec = float(t.total_time_seconds or 0)
        required_time_map[t.sample_id] = required_time_map.get(t.sample_id, 0) + time_sec

    categories = {} # dict of category -> {deadline_date, required_hours, samples: []}
    high_risk = []

    # 2. Categorize samples and set target deadlines
    current_year = today.year
    current_month = today.month
    last_day_of_month = calendar.monthrange(current_year, current_month)[1]

    for s in samples:
        s_time_hours = required_time_map.get(s.id, 0) / 3600.0
        if s_time_hours == 0:
            continue # no pending work

        cat = None
        target_date = None
        s_type = (s.sample_type or "").upper()
        week = str(s.week or "").upper().strip()

        if "STB" in s_type or "STABILITY" in s_type:
            # STB rule: 21 days from tentative_receive_date
            cat = "STB - 21 Days"
            if s.tentative_receive_date:
                try:
                    tr_date = datetime.strptime(s.tentative_receive_date, "%Y-%m-%d").date()
                    target_date = tr_date + timedelta(days=21)
                except ValueError:
                    target_date = today + timedelta(days=21) # fallback
            else:
                target_date = today + timedelta(days=21)
        else:
            # SFG / Default rule
            if week == "W1":
                cat = "SFG - W1"
                target_date = date(current_year, current_month, 7)
            elif week == "W2":
                cat = "SFG - W2"
                target_date = date(current_year, current_month, 14)
            elif week == "W3":
                cat = "SFG - W3"
                target_date = date(current_year, current_month, 21)
            else:
                # W4 or fallback
                cat = "SFG - W4/Other"
                target_date = date(current_year, current_month, last_day_of_month)

        if cat not in categories:
            categories[cat] = {"deadline": target_date, "required_hours": 0.0, "samples": [], "max_date": target_date}
        
        categories[cat]["required_hours"] += s_time_hours
        categories[cat]["samples"].append({
            "ar": s.ar_number or "", 
            "product": s.product_name or "", 
            "type": s_type, 
            "deadline": str(target_date), 
            "req_hours": s_time_hours
        })
        if target_date > categories[cat]["max_date"]:
             categories[cat]["max_date"] = target_date

    # 3. Calculate Available Capacity
    max_target_date = today
    for c in categories.values():
        if c["max_date"] > max_target_date:
            max_target_date = c["max_date"]

    shifts = db.query(models.AnalystShift).filter(
        models.AnalystShift.date >= today,
        models.AnalystShift.date <= max_target_date
    ).all()

    # Pre-calculate available hours per day
    PRODUCTIVE_HOURS_PER_SHIFT = 6.5
    hours_per_day = {}
    for shift in shifts:
        shift_code = (shift.shift_code or "").upper().strip()
        if shift_code not in ["", "L", "OFF", "WO", "PL", "SL", "CL"]:
            hours_per_day[shift.date] = hours_per_day.get(shift.date, 0) + PRODUCTIVE_HOURS_PER_SHIFT

    # 4. Generate Predictions
    total_req_hours = 0.0
    total_avail_hours = sum(hours_per_day.values())
    pred_cats = []

    for cat_name, data in categories.items():
        total_req_hours += data["required_hours"]
        
        # Calculate available hours up to this category's max deadline
        avail = 0.0
        d = today
        while d <= data["max_date"]:
            avail += hours_per_day.get(d, 0.0)
            d += timedelta(days=1)
            
        status = "On Track"
        at_risk_count = 0
        if data["required_hours"] > avail:
            status = "At Risk"
            at_risk_count = len(data["samples"])
            for s in data["samples"]:
                high_risk.append(schemas.HighRiskSample(
                    ar_number=s["ar"],
                    product_name=s["product"],
                    sample_type=s["type"],
                    deadline=s["deadline"],
                    required_hours=round(s["req_hours"], 2)
                ))
                
        pred_cats.append(schemas.CategoryPrediction(
            category=cat_name,
            deadline=str(data["max_date"]) if "STB" not in cat_name else "Rolling",
            required_hours=round(data["required_hours"], 2),
            available_hours_until_deadline=round(avail, 2),
            status=status,
            at_risk_samples=at_risk_count
        ))

    return schemas.PredictionResponse(
        summary=schemas.PredictionSummary(
            total_pending_samples=len(samples),
            total_required_hours=round(total_req_hours, 2),
            total_available_hours=round(total_avail_hours, 2)
        ),
        predictions_by_category=pred_cats,
        high_risk_samples=high_risk
    )

# --- Prep Group Master Endpoints ---
@app.get("/prep-group-master", response_model=List[schemas.PrepGroupMasterBase])
def get_prep_group_master(db: Session = Depends(database.get_db)):
    return db.query(models.PrepGroupMaster).all()

@app.post("/prep-group-master", response_model=schemas.PrepGroupMasterBase)
def create_prep_group_master(payload: schemas.PrepGroupMasterCreate, db: Session = Depends(database.get_db)):
    existing = db.query(models.PrepGroupMaster).filter(models.PrepGroupMaster.prep_group_id == payload.prep_group_id).first()
    if existing:
        raise HTTPException(status_code=400, detail="Prep group ID already exists")
    new_group = models.PrepGroupMaster(**payload.model_dump() if hasattr(payload, "model_dump") else payload.dict())
    db.add(new_group)
    db.commit()
    db.refresh(new_group)
    return new_group

@app.put("/prep-group-master/{id}", response_model=schemas.PrepGroupMasterBase)
def update_prep_group_master(id: int, prep_group: schemas.PrepGroupMasterUpdate, db: Session = Depends(database.get_db)):
    db_group = db.query(models.PrepGroupMaster).filter(models.PrepGroupMaster.id == id).first()
    if db_group is None:
        raise HTTPException(status_code=404, detail="Prep group not found")
    
    update_data = prep_group.dict(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_group, key, value)
    
    db.commit()
    db.refresh(db_group)
    return db_group

@app.delete("/prep-group-master/{id}")
def delete_prep_group_master(id: int, db: Session = Depends(database.get_db)):
    db_group = db.query(models.PrepGroupMaster).filter(models.PrepGroupMaster.id == id).first()
    if db_group is None:
        raise HTTPException(status_code=404, detail="Prep group not found")
    
    db.delete(db_group)
    db.commit()
    return {"detail": "Prep group deleted"}

# --- Frontend Serving (For PyInstaller / Production) ---
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import sys

if hasattr(sys, '_MEIPASS'):
    static_dir = os.path.join(sys._MEIPASS, "dist")
else:
    static_dir = os.path.join(os.path.dirname(__file__), "..", "frontend", "dist")

if os.path.exists(static_dir):
    assets_dir = os.path.join(static_dir, "assets")
    if os.path.exists(assets_dir):
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")
    
    @app.get("/{catchall:path}")
    def serve_react_app(catchall: str):
        if catchall and os.path.exists(os.path.join(static_dir, catchall)):
            return FileResponse(os.path.join(static_dir, catchall))
        return FileResponse(os.path.join(static_dir, "index.html"))

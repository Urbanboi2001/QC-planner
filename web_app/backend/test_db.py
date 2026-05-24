
import sqlite3
import pandas as pd
from sqlalchemy.orm import Session
from database import SessionLocal
import models
from import_data import clean_column_name

db = SessionLocal()
df = pd.read_excel('D:\\Projects\\QC planner software\\QC_PLANNER\\QC_planner_antigravity-2\\supporting_documents\\Sample_Template.xlsx')

def get_val(row, candidates):
    for c in candidates:
        for actual in df.columns:
            if clean_column_name(actual) == clean_column_name(c):
                return row[actual]
    return None

for idx, row in df.iterrows():
    ar = get_val(row, ['ar no', 'ar no.', 'ar number', 'ar_no'])
    if ar not in ['AR-1001', 'AR-1002']: continue
    
    raw_pc = get_val(row, ['product code', 'product_code', 'item code', 'material code'])
    product_code = ''
    if not pd.isna(raw_pc):
        if isinstance(raw_pc, (float, int)):
            product_code = str(int(raw_pc)).strip()
        else:
            product_code = str(raw_pc).strip()
    
    print(f'{ar} -> Extracted product_code: \'{product_code}\'')
    
    prep_tests = db.query(models.PrepGroupMaster).filter(
        models.PrepGroupMaster.product_code == product_code,
        models.PrepGroupMaster.active_status == True
    ).all()
    test_names_to_add = [pt.test_name for pt in prep_tests if pt.test_name]
    print(f'  Found tests: {test_names_to_add}')



from fastapi import FastAPI, UploadFile, File, HTTPException, Body
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import pandas as pd
import io
import json
import uvicorn

from logic import PlannerLogic

app = FastAPI()

# CORS for Frontend development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global State (Single User)
planner = PlannerLogic()

class AllocationRequest(BaseModel):
    cells: List[List[int]] # [[row, col], ...]
    analyst: str
    date: str

class CompletionRequest(BaseModel):
    cells: List[List[int]]

@app.get("/state")
def get_state():
    # Return DataFrame as split JSON and allocations
    return {
        "df": planner.get_df_json(),
        "allocations": planner.get_allocations(),
        "columns": list(planner._df.columns) if not planner._df.empty else [],
        "test_columns": list(planner.test_columns),
        "row_count": planner.row_count()
    }

@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    if not file.filename.endswith((".xlsx", ".xls")):
        raise HTTPException(400, "Invalid file type")
    
    contents = await file.read()
    try:
        df = pd.read_excel(io.BytesIO(contents))
        df = PlannerLogic.format_dates(df)
        df = PlannerLogic.standardize_column_names(df)
        
        # Load into planner
        planner.load_df(df)
        
        return {"message": "Loaded successfully", "rows": len(df)}
    except Exception as e:
        raise HTTPException(500, f"Error processing file: {str(e)}")

@app.post("/allocate")
def allocate(req: AllocationRequest):
    try:
        planner.allocate_cells(req.cells, req.analyst, req.date)
        return {"status": "ok"}
    except Exception as e:
        raise HTTPException(500, str(e))

@app.post("/complete")
def complete(req: CompletionRequest):
    try:
        planner.mark_completed(req.cells)
        return {"status": "ok"}
    except Exception as e:
        raise HTTPException(500, str(e))

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)

from pydantic import BaseModel
from typing import List, Optional
from datetime import date

class TestAllocationBase(BaseModel):
    id: int
    test_name: str
    status: str
    analyst: Optional[str] = None
    planned_date: Optional[date] = None
    flag: Optional[str] = None
    # History skipped for brief summary, can add if needed

    class Config:
        from_attributes = True # for Pydantic v2 (orm_mode for v1)

class SampleBase(BaseModel):
    id: int
    sample_key: str
    ar_number: Optional[str] = None
    product_name: Optional[str] = None
    batch_no: Optional[str] = None
    received_on: Optional[date] = None
    released_on: Optional[date] = None
    status: str
    tests: List[TestAllocationBase] = []

    class Config:
        from_attributes = True

# --- Request Models ---
class AllocateRequest(BaseModel):
    test_ids: List[int]
    analyst: str
    date: date

class FlagRequest(BaseModel):
    test_ids: List[int]
    flag_type: str # OOS, OOT, DEV

# --- Grid Response ---
class GridRow(BaseModel):
    id: int
    data: dict # Flattened key-value pairs
    tests: List[TestAllocationBase] # Keep this for reference/context menu logic

class GridResponse(BaseModel):
    columns: List[str]
    rows: List[GridRow]

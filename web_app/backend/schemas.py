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
    hypo_count: int = 0
    retest_count: int = 0
    # History skipped for brief summary, can add if needed

    class Config:
        from_attributes = True # for Pydantic v2 (orm_mode for v1)

class SampleBase(BaseModel):
    id: int
    sample_key: str
    ar_number: Optional[str] = None
    product_name: Optional[str] = None
    sample_type: Optional[str] = None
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

class StageRequest(BaseModel):
    test_ids: List[int]
    stage_type: str # hypo, retest
    analyst: str
    date: date

class OutsideLabRequest(BaseModel):
    test_ids: List[int]
    action: str # send, under_analysis, completed, revert
    date: Optional[date] = None

class CompleteRequest(BaseModel):
    test_ids: List[int]

# --- Grid Response ---
class GridRow(BaseModel):
    id: int
    data: dict # Flattened key-value pairs
    tests: List[TestAllocationBase] # Keep this for reference/context menu logic

class GridResponse(BaseModel):
    columns: List[str]
    rows: List[GridRow]

class Token(BaseModel):
    access_token: str
    token_type: str
    role: str
    username: str

class UserCreate(BaseModel):
    username: str
    email: Optional[str] = None
    password: str
    role: str

class UserResponse(BaseModel):
    id: int
    username: str
    email: Optional[str] = None
    role: str

    class Config:
        from_attributes = True

class ForgotPasswordRequest(BaseModel):
    email: str

class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str

class AdminResetPasswordRequest(BaseModel):
    user_id: int
    new_password: str

class SettingRequest(BaseModel):
    key: str
    value: dict

class SettingResponse(BaseModel):
    key: str
    value: dict

    class Config:
        from_attributes = True

# --- HPLC Models ---
class HPLCInstrumentBase(BaseModel):
    id: int
    name: str
    status: str
    flushing_due_date: Optional[date] = None

    class Config:
        from_attributes = True

class HPLCAllocationBase(BaseModel):
    id: int
    test_allocation_id: int
    hplc_id: Optional[int] = None
    status: str
    allocated_on: Optional[str] = None
    completed_on: Optional[str] = None
    
    # Nested for frontend convenience
    test: Optional[TestAllocationBase] = None
    hplc: Optional[HPLCInstrumentBase] = None

    class Config:
        from_attributes = True

class HPLCAllocateRequest(BaseModel):
    test_allocation_id: int
    hplc_id: int

class HPLCAllocateGroupRequest(BaseModel):
    test_ids: List[int]
    hplc_id: int

class HPLCStatusRequest(BaseModel):
    status: str # Running, Completed, OOS, OOT, DEV, Reporting Parked

class PredictionSummary(BaseModel):
    total_pending_samples: int
    total_required_hours: float
    total_available_hours: float

class CategoryPrediction(BaseModel):
    category: str
    deadline: str
    required_hours: float
    available_hours_until_deadline: float
    status: str
    at_risk_samples: int

class HighRiskSample(BaseModel):
    ar_number: str
    product_name: str
    sample_type: str
    deadline: str
    required_hours: float

class PredictionResponse(BaseModel):
    summary: PredictionSummary
    predictions_by_category: List[CategoryPrediction]
    high_risk_samples: List[HighRiskSample]

# --- Prep Group Master Models ---
class PrepGroupMasterBase(BaseModel):
    id: Optional[int] = None
    prep_group_id: str
    product_code: str
    product_name: Optional[str] = None
    test_name: str
    active_status: bool = True

    class Config:
        from_attributes = True

class PrepGroupMasterCreate(BaseModel):
    prep_group_id: str
    product_code: str
    product_name: Optional[str] = None
    test_name: str
    active_status: bool = True

class PrepGroupMasterUpdate(BaseModel):
    product_code: Optional[str] = None
    product_name: Optional[str] = None
    test_name: Optional[str] = None
    active_status: Optional[bool] = None

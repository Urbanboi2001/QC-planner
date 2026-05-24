from sqlalchemy import Column, Integer, String, Date, DateTime, Text, ForeignKey, Boolean, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    email = Column(String, unique=True, index=True, nullable=True)
    hashed_password = Column(String)
    role = Column(String) # Admin, Planner, Analyst

class Sample(Base):
    __tablename__ = "samples"

    id = Column(Integer, primary_key=True, index=True)
    
    # Core Fields
    sample_key = Column(String, unique=True, index=True) # AR No or unique ID
    ar_number = Column(String, index=True)
    product_name = Column(String, index=True)
    batch_no = Column(String, index=True)
    
    # Dates
    tentative_receive_date = Column(Date, nullable=True)
    received_on = Column(Date, nullable=True) # Actual received
    released_on = Column(Date, nullable=True)
    
    # Metadata
    sample_type = Column(String, nullable=True)
    market = Column(String, nullable=True)
    
    # Store all other columns from Excel dynamically
    extra_data = Column(JSON, default={})
    
    # Row Status
    status = Column(String, default="Pending") # Pending, Under Analysis, Completed
    
    # Relationships
    tests = relationship("TestAllocation", back_populates="sample", cascade="all, delete-orphan")

class TestAllocation(Base):
    __tablename__ = "test_allocations"

    id = Column(Integer, primary_key=True, index=True)
    sample_id = Column(Integer, ForeignKey("samples.id"))
    
    test_name = Column(String)
    column_index = Column(Integer) # To maintain grid order if needed
    
    # Allocation Info
    status = Column(String, default="unallocated") # unallocated, allocated, in_progress, paused, completed
    analyst = Column(String, nullable=True)
    planned_date = Column(Date, nullable=True)
    
    # Timing Tracking
    active_timer_start = Column(DateTime, nullable=True)
    total_time_seconds = Column(Integer, default=0)
    
    # OOS/OOT Flags
    flag = Column(String, nullable=True) # OOS, OOT, DEV
    handover_notes = Column(String, nullable=True)
    hypo_count = Column(Integer, default=0)
    retest_count = Column(Integer, default=0)
    skip_hplc = Column(Boolean, default=False)
    
    # History (stored as JSON for simplicity: list of dicts)
    history = Column(JSON, default=list)
    
    sample = relationship("Sample", back_populates="tests")
    sessions = relationship("TestSessionLog", back_populates="test", cascade="all, delete-orphan")

class TestSessionLog(Base):
    __tablename__ = "test_session_logs"

    id = Column(Integer, primary_key=True, index=True)
    test_allocation_id = Column(Integer, ForeignKey("test_allocations.id"))
    analyst_username = Column(String)
    action_type = Column(String) # start, pause, handover, complete
    timestamp = Column(DateTime)
    duration_seconds = Column(Integer, nullable=True) # How much time was contributed specifically in this session (calc on pause)

    test = relationship("TestAllocation", back_populates="sessions")

class AnalystShift(Base):
    __tablename__ = "analyst_shifts"
    id = Column(Integer, primary_key=True, index=True)
    analyst_name = Column(String, index=True)
    role = Column(String, nullable=True) # Preparator / Reviewer
    date = Column(Date)
    shift_code = Column(String) # M, E, N, OFF

class AppSetting(Base):
    __tablename__ = "app_settings"
    key = Column(String, primary_key=True, index=True)
    value = Column(JSON)

class HPLCInstrument(Base):
    __tablename__ = "hplc_instruments"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True) # HPLC 1, HPLC 2 ...
    status = Column(String, default="Idle") # Idle, Running, Maintenance, Error
    flushing_due_date = Column(Date, nullable=True)

class HPLCAllocation(Base):
    __tablename__ = "hplc_allocations"
    
    id = Column(Integer, primary_key=True, index=True)
    test_allocation_id = Column(Integer, ForeignKey("test_allocations.id"))
    hplc_id = Column(Integer, ForeignKey("hplc_instruments.id"), nullable=True)
    
    status = Column(String, default="Queue") # Queue, Allocated, Running, Completed, OOS, OOT, DEV, Reporting Parked
    allocated_on = Column(DateTime, nullable=True)
    completed_on = Column(DateTime, nullable=True)
    
    test = relationship("TestAllocation")
    hplc = relationship("HPLCInstrument")

class KittingMaster(Base):
    __tablename__ = "kitting_master"
    
    id = Column(Integer, primary_key=True, index=True)
    material_code = Column(String, index=True, nullable=True)
    product_name = Column(String, index=True, nullable=True)
    test_name = Column(String, index=True, nullable=True)
    requirements = Column(JSON, default={})

class PrepGroupMaster(Base):
    __tablename__ = "prep_group_master"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    prep_group_id = Column(String, index=True)
    product_code = Column(String, index=True)
    product_name = Column(String, nullable=True)
    test_name = Column(String, index=True)
    active_status = Column(Boolean, default=True)


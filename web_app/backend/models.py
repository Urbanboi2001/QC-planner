from sqlalchemy import Column, Integer, String, Date, Text, ForeignKey, Boolean, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()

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
    status = Column(String, default="unallocated") # unallocated, allocated, completed
    analyst = Column(String, nullable=True)
    planned_date = Column(Date, nullable=True)
    
    # OOS/OOT Flags
    flag = Column(String, nullable=True) # OOS, OOT, DEV
    hypo_count = Column(Integer, default=0)
    retest_count = Column(Integer, default=0)
    
    # History (stored as JSON for simplicity: list of dicts)
    history = Column(JSON, default=list)
    
    sample = relationship("Sample", back_populates="tests")

class AnalystShift(Base):
    __tablename__ = "analyst_shifts"
    id = Column(Integer, primary_key=True, index=True)
    analyst_name = Column(String, index=True)
    role = Column(String, nullable=True) # Preparator / Reviewer
    date = Column(Date)
    shift_code = Column(String) # M, E, N, OFF

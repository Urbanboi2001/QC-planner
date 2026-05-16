import os
import sys
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

def _get_db_path():
    if getattr(sys, 'frozen', False):
        base = os.path.dirname(sys.executable)
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    db_path = os.path.join(base, "qc_planner.db")

    if getattr(sys, 'frozen', False):
        if not os.path.exists(db_path):
            internal_path = os.path.join(base, "_internal", "qc_planner.db")
            if os.path.exists(internal_path):
                import shutil
                shutil.copy2(internal_path, db_path)

        if os.path.exists(db_path):
            try:
                os.chmod(db_path, 0o666)
            except Exception:
                pass
            db_dir = os.path.dirname(db_path)
            try:
                os.chmod(db_dir, 0o777)
            except Exception:
                pass

    return db_path

SQLITE_URL = f"sqlite:///{_get_db_path()}"

engine = create_engine(
    SQLITE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

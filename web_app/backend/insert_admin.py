import auth
import models
import database

def create_superadmin():
    db = database.SessionLocal()
    username = "superadmin"
    password = "password123"
    
    existing = db.query(models.User).filter(models.User.username == username).first()
    hashed = auth.get_password_hash(password)
    
    if not existing:
        db.add(models.User(username=username, hashed_password=hashed, role="Admin"))
        print(f"Created new admin user. Username: '{username}', Password: '{password}'")
    else:
        existing.hashed_password = hashed
        existing.role = "Admin"
        print(f"Reset existing '{username}' password to '{password}'")
        
    db.commit()
    db.close()

if __name__ == "__main__":
    create_superadmin()

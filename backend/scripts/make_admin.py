from sqlmodel import Session, select
from app.db import engine
from app.models import User

EMAIL = "test1@example.com"

with Session(engine) as session:
    user = session.exec(select(User).where(User.email == EMAIL)).first()
    if not user:
        raise SystemExit("User not found")
    user.role = "admin"
    session.add(user)
    session.commit()
    print("OK: promoted to admin:", user.email)
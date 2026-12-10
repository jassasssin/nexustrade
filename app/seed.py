"""Demo accounts and staff directory, created on first start (idempotent)."""
from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from . import models, auth

DEMO_USERS = [
    # email, name, role, password
    ("admin@nexustrade.com", "Alex Morgan", "admin", "Admin@123"),
    ("trader@nexustrade.com", "Priya Shah", "trader", "Trader@123"),
]

# name, position, desk, status, phone, joined
DEMO_EMPLOYEES = [
    ("Aarav Mehta", "Head of Desk", "Equities", "Active", "+91 98200 11001", date(2021, 4, 12)),
    ("Priya Nair", "Senior Trader", "Equities", "Active", "+91 98200 11002", date(2022, 1, 17)),
    ("Rohan Iyer", "Trader", "Derivatives", "Active", "+91 98200 11003", date(2023, 6, 5)),
    ("Sara Thompson", "Risk Analyst", "Risk", "Active", "+44 7700 900123", date(2022, 9, 26)),
    ("Daniel Okafor", "Compliance Officer", "Compliance", "Active", "+234 802 555 0147", date(2021, 11, 8)),
    ("Meera Krishnan", "Quant Developer", "Technology", "Active", "+91 98200 11006", date(2024, 2, 19)),
    ("Liam Chen", "Software Engineer", "Technology", "Active", "+65 8123 4567", date(2024, 7, 1)),
    ("Ananya Reddy", "Market Maker", "Equities", "On Leave", "+91 98200 11008", date(2023, 3, 13)),
    ("Kabir Malhotra", "Operations Analyst", "Operations", "Active", "+91 98200 11009", date(2025, 1, 20)),
    ("Isabella Rossi", "Risk Analyst", "Risk", "Active", "+39 333 123 4567", date(2023, 10, 2)),
    ("Vikram Desai", "Senior Trader", "Derivatives", "Active", "+91 98200 11011", date(2022, 5, 30)),
    ("Noor Hassan", "Compliance Officer", "Compliance", "On Leave", "+971 50 123 4567", date(2024, 4, 15)),
    ("Ethan Walker", "Software Engineer", "Technology", "Active", "+1 415 555 0132", date(2025, 3, 3)),
    ("Tanvi Joshi", "Operations Analyst", "Operations", "Active", "+91 98200 11014", date(2025, 8, 11)),
]


def _email_for(name: str) -> str:
    return name.lower().replace(" ", ".") + "@nexustrade.com"


def ensure_seed_data(db: Session) -> None:
    for email, name, role, password in DEMO_USERS:
        user = db.query(models.User).filter(models.User.email == email).first()
        if user is None:
            user = models.User(email=email, cash_balance=1_000_000.0)
            db.add(user)
        if not user.password_hash:
            user.password_hash = auth.hash_password(password)
        user.name = user.name or name
        user.role = role
        user.is_active = 1
    db.commit()

    if db.query(models.Employee).count() == 0:
        for name, position, desk, status, phone, joined in DEMO_EMPLOYEES:
            db.add(models.Employee(
                name=name, email=_email_for(name), position=position, desk=desk,
                status=status, phone=phone, joined_on=joined,
            ))
        db.commit()

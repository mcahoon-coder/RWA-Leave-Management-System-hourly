from datetime import datetime, date
from flask_login import UserMixin
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy import Integer, String, Date, DateTime, Enum, ForeignKey, Float, Text
import enum

class Base(DeclarativeBase):
    pass

class Role(enum.Enum):
    admin = "admin"
    manager = "manager"
    employee = "employee"

class User(Base, UserMixin):
    __tablename__ = "user"
    id: Mapped[int] = mapped_column("id", Integer, primary_key=True)
    email: Mapped[str] = mapped_column("email", String(120), unique=True, nullable=False)
    name: Mapped[str] = mapped_column("name", String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column("password_hash", String(255), nullable=False)
    role: Mapped[Role] = mapped_column("role", Enum(Role), default=Role.employee, nullable=False)

    balance: Mapped["LeaveBalance"] = relationship(back_populates="user", uselist=False)
    requests: Mapped[list["LeaveRequest"]] = relationship(back_populates="user", cascade="all, delete-orphan")

class LeaveType(enum.Enum):
    annual = "annual"
    sick = "sick"

class LeaveStatus(enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    cancelled = "cancelled"

class LeaveBalance(Base):
    __tablename__ = "leave_balance"
    id: Mapped[int] = mapped_column("id", Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column("user_id", ForeignKey("user.id"), nullable=False, unique=True)
    annual_hours: Mapped[float] = mapped_column("annual_hours", Float, default=0.0)
    sick_hours: Mapped[float] = mapped_column("sick_hours", Float, default=0.0)
    updated_at: Mapped[datetime] = mapped_column("updated_at", DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user: Mapped["User"] = relationship(back_populates="balance")

class LeaveRequest(Base):
    __tablename__ = "leave_request"
    id: Mapped[int] = mapped_column("id", Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column("user_id", ForeignKey("user.id"), nullable=False)
    leave_type: Mapped[LeaveType] = mapped_column("leave_type", Enum(LeaveType), nullable=False)
    start_date: Mapped[date] = mapped_column("start_date", Date, nullable=False)
    end_date: Mapped[date] = mapped_column("end_date", Date, nullable=False)
    hours: Mapped[float] = mapped_column("hours", Float, nullable=False)
    reason: Mapped[str] = mapped_column("reason", Text, default="")
    status: Mapped[LeaveStatus] = mapped_column("status", Enum(LeaveStatus), default=LeaveStatus.pending)
    created_at: Mapped[datetime] = mapped_column("created_at", DateTime, default=datetime.utcnow)
    decided_at: Mapped[datetime | None] = mapped_column("decided_at", DateTime, nullable=True)

    user: Mapped["User"] = relationship(back_populates="requests")

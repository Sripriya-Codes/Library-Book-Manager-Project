from datetime import date, datetime, timezone

from sqlalchemy import (
    Boolean, CheckConstraint, Column, Date, DateTime, ForeignKey,
    Integer, Numeric, String, Text,
)
from sqlalchemy.orm import relationship

from database import Base, engine


def _now():
    return datetime.now(timezone.utc)


class User(Base):
    """Login accounts."""
    __tablename__ = "lib_users"

    id = Column(Integer, primary_key=True)
    full_name = Column(String(100), nullable=False)
    email = Column(String(150), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=_now)


class Book(Base):
    """One row per book TITLE. Copies are tracked with the two copy columns."""
    __tablename__ = "lib_books"
    __table_args__ = (
        CheckConstraint("total_copies >= 0", name="ck_total_copies"),
        CheckConstraint("available_copies >= 0", name="ck_available_min"),
        CheckConstraint("available_copies <= total_copies", name="ck_available_max"),
    )

    id = Column(Integer, primary_key=True)
    isbn = Column(String(20), unique=True, nullable=True)
    title = Column(String(200), nullable=False, index=True)
    author = Column(String(150), nullable=False, index=True)
    publisher = Column(String(150))
    category = Column(String(80), index=True)
    edition = Column(String(40))
    publication_year = Column(Integer)
    language = Column(String(40), default="English")
    total_copies = Column(Integer, nullable=False, default=1)
    available_copies = Column(Integer, nullable=False, default=1)
    shelf_number = Column(String(20))
    description = Column(Text)
    is_active = Column(Boolean, default=True)  # the on/off toggle in the table
    created_at = Column(DateTime(timezone=True), default=_now)

    transactions = relationship("Transaction", back_populates="book")


class Student(Base):
    """Library members."""
    __tablename__ = "lib_students"

    id = Column(Integer, primary_key=True)
    full_name = Column(String(120), nullable=False, index=True)
    roll_number = Column(String(40), unique=True, nullable=False)
    department = Column(String(100))
    email = Column(String(150))
    phone = Column(String(30))
    address = Column(Text)
    registered_on = Column(Date, default=date.today)
    status = Column(String(20), default="active")  # active / inactive

    transactions = relationship("Transaction", back_populates="student")


class Transaction(Base):
    """One issue of a book to a student (quantity can be more than 1)."""
    __tablename__ = "lib_transactions"
    __table_args__ = (CheckConstraint("quantity > 0", name="ck_quantity"),)

    id = Column(Integer, primary_key=True)
    student_id = Column(Integer, ForeignKey("lib_students.id"), nullable=False, index=True)
    book_id = Column(Integer, ForeignKey("lib_books.id"), nullable=False, index=True)
    quantity = Column(Integer, nullable=False, default=1)
    issue_date = Column(Date, nullable=False, default=date.today)
    due_date = Column(Date, nullable=False)
    return_date = Column(Date, nullable=True)
    fine = Column(Numeric(10, 2), default=0)
    status = Column(String(20), default="issued", index=True)  # issued / returned

    student = relationship("Student", back_populates="transactions")
    book = relationship("Book", back_populates="transactions")


class Setting(Base):
    """Simple key/value settings (library name, fine per day, ...)."""
    __tablename__ = "lib_settings"

    key = Column(String(60), primary_key=True)
    value = Column(Text)


def init_db():
    """Creates any MISSING tables. It never deletes or changes existing data."""
    Base.metadata.create_all(bind=engine)
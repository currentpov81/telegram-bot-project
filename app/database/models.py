from sqlalchemy import Column, BigInteger, String, Boolean, DateTime, Integer, Float
from sqlalchemy.orm import declarative_base
from datetime import datetime, timezone

Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(BigInteger, primary_key=True)          # Telegram user_id
    username = Column(String, nullable=True)
    first_name = Column(String, nullable=True)

    # Onboarding
    gender = Column(String, nullable=True)             # male / female
    age_group = Column(String, nullable=True)          # e.g. "18-20"
    country = Column(String, nullable=True)
    city = Column(String, nullable=True)
    latitude = Column(Float, nullable=True)            # for future premium location matching
    longitude = Column(Float, nullable=True)

    # State
    is_onboarded = Column(Boolean, default=False)
    is_banned = Column(Boolean, default=False)

    # Stats
    total_chats = Column(Integer, default=0)
    report_count = Column(Integer, default=0)

    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    last_seen = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, autoincrement=True)
    reporter_id = Column(BigInteger, nullable=False)
    reported_id = Column(BigInteger, nullable=False)
    reason = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class Feedback(Base):
    __tablename__ = "feedback"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, nullable=False)
    partner_id = Column(BigInteger, nullable=False)
    feedback_type = Column(String, nullable=False)     # like / dislike / report
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

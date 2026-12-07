from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from backend.database import Base


def utc_now():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    phone = Column(String(20), unique=True, index=True, nullable=False)
    name = Column(String(120), default="")
    language = Column(String(20), default="en")  # en | hi | hinglish
    age = Column(Integer, nullable=True)
    state = Column(String(80), nullable=True)
    gender = Column(String(30), nullable=True)  # Male | Female | Other
    category = Column(String(30), nullable=True)  # General | OBC | SC | ST | EWS
    annual_income = Column(Integer, nullable=True)  # INR per year
    education = Column(String(50), nullable=True)  # 8th | 10th | 12th | Diploma/ITI | Graduate | Post-Graduate
    occupation = Column(String(50), nullable=True)  # Student | Job Seeker | Farmer | MSME / Business | Homemaker
    land_acres = Column(Float, nullable=True)
    has_msme = Column(Boolean, default=False)
    documents = Column(JSON, default=list)  # List of document keys user already possesses
    dpdp_consent = Column(Boolean, default=True)
    is_admin = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utc_now)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    saved_items = relationship("SavedOpportunity", back_populates="user", cascade="all, delete-orphan")


class Opportunity(Base):
    __tablename__ = "opportunities"

    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String(120), unique=True, index=True, nullable=False)
    title = Column(String(250), nullable=False)
    title_hi = Column(String(250), default="")
    organization = Column(String(180), nullable=False)
    module = Column(String(40), index=True, nullable=False)  # govt_jobs | scholarships | loans_msme | schemes | women
    stage = Column(String(20), default="stage_1")  # stage_1 | stage_2
    summary = Column(Text, nullable=False)
    summary_hi = Column(Text, default="")
    benefits = Column(Text, default="")
    eligibility_summary = Column(Text, default="")
    # Structured eligibility rules:
    # {
    #   "min_age": 18, "max_age": 27, "max_income": 250000,
    #   "allowed_categories": ["All"] | ["OBC", "SC", "ST"],
    #   "allowed_states": ["All"] | ["Uttar Pradesh"],
    #   "min_education": "12th",
    #   "allowed_genders": ["All"] | ["Female"],
    #   "allowed_occupations": ["All"] | ["Student"],
    #   "requires_msme": false, "min_land_acres": null
    # }
    rules = Column(JSON, default=dict)
    required_documents = Column(JSON, default=list)
    how_to_apply = Column(JSON, default=list)
    deadline = Column(String(20), nullable=False)  # YYYY-MM-DD or "Rolling"
    official_url = Column(String(500), nullable=False)
    is_verified = Column(Boolean, default=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    saved_by = relationship("SavedOpportunity", back_populates="opportunity", cascade="all, delete-orphan")


class SavedOpportunity(Base):
    __tablename__ = "saved_opportunities"
    __table_args__ = (UniqueConstraint("user_id", "opportunity_id", name="uq_user_opportunity"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    opportunity_id = Column(Integer, ForeignKey("opportunities.id", ondelete="CASCADE"), nullable=False)
    reminder_days = Column(Integer, default=3)  # 7, 3, 1, or 0 (off)
    application_status = Column(String(40), default="saved")  # saved | preparing_docs | applied
    notes = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utc_now)

    user = relationship("User", back_populates="saved_items")
    opportunity = relationship("Opportunity", back_populates="saved_by")


class OtpSession(Base):
    __tablename__ = "otp_sessions"

    id = Column(Integer, primary_key=True, index=True)
    phone = Column(String(20), index=True, nullable=False)
    otp_code = Column(String(10), nullable=False)
    attempts = Column(Integer, default=0)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    verified = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utc_now)

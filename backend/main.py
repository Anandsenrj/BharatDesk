import os
import re
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from backend.auth import (
    create_access_token,
    get_admin_user,
    get_current_user,
    get_optional_user,
    normalize_phone,
)
from backend.database import Base, SessionLocal, engine, get_db
from backend.matching import compute_profile_completion, days_until_deadline, evaluate_eligibility
from backend.models import Opportunity, OtpSession, SavedOpportunity, User
from backend.otp_providers import (
    get_auth_provider,
    get_public_auth_config,
    is_admin_phone,
    is_demo_otp_mode,
    send_sms_otp,
    verify_firebase_id_token,
)
from backend.schemas import (
    FirebaseLoginRequest,
    OpportunityCreate,
    OpportunityUpdate,
    OtpRequest,
    OtpVerify,
    SaveRequest,
    UserProfileUpdate,
)
from backend.seed import seed_database

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="BharatDesk API",
    description="Eligibility-first opportunity discovery platform for India (Govt Jobs, Scholarships & Schemes).",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _slugify(title: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:80]
    suffix = secrets.token_hex(3)
    return f"{base}-{suffix}" if base else f"opp-{suffix}"


def _serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "phone": user.phone,
        "name": user.name or "",
        "language": user.language or "en",
        "age": user.age,
        "state": user.state,
        "gender": user.gender,
        "category": user.category,
        "annual_income": user.annual_income,
        "education": user.education,
        "occupation": user.occupation,
        "land_acres": user.land_acres,
        "has_msme": bool(user.has_msme),
        "documents": user.documents or [],
        "dpdp_consent": bool(user.dpdp_consent),
        "is_admin": bool(user.is_admin),
        "profile_completion": compute_profile_completion(user),
    }


def _serialize_opportunity(
    opp: Opportunity,
    user: Optional[User] = None,
    saved_map: Optional[dict] = None,
    lang: str = "en",
) -> dict:
    match_info = evaluate_eligibility(user, opp, lang=lang)
    saved_entry = saved_map.get(opp.id) if saved_map else None
    days_left = days_until_deadline(opp.deadline)
    return {
        "id": opp.id,
        "slug": opp.slug,
        "title": opp.title,
        "title_hi": opp.title_hi or opp.title,
        "organization": opp.organization,
        "module": opp.module,
        "stage": opp.stage,
        "summary": opp.summary,
        "summary_hi": opp.summary_hi or opp.summary,
        "benefits": opp.benefits or "",
        "eligibility_summary": opp.eligibility_summary or "",
        "rules": opp.rules or {},
        "required_documents": opp.required_documents or [],
        "how_to_apply": opp.how_to_apply or [],
        "deadline": opp.deadline,
        "days_left": days_left,
        "official_url": opp.official_url,
        "is_verified": bool(opp.is_verified),
        "is_active": bool(opp.is_active),
        "eligibility": match_info,
        "is_saved": saved_entry is not None,
        "saved_meta": {
            "reminder_days": saved_entry.reminder_days,
            "application_status": saved_entry.application_status,
            "notes": saved_entry.notes or "",
        }
        if saved_entry
        else None,
    }


def _get_saved_map(db: Session, user: Optional[User]) -> dict:
    if not user:
        return {}
    rows = db.query(SavedOpportunity).filter(SavedOpportunity.user_id == user.id).all()
    return {row.opportunity_id: row for row in rows}


@app.get("/api/health")
def health_check():
    return {"status": "ok", "service": "BharatDesk", "stage": "Stage 1 MVP"}


# --- AUTHENTICATION (REAL PHONE OTP + FIREBASE + DEMO) ---


def _upsert_user_by_phone(db: Session, phone: str) -> tuple[User, bool]:
    user = db.query(User).filter(User.phone == phone).first()
    is_new_user = False
    if not user:
        is_new_user = True
        user = User(
            phone=phone,
            language="en",
            documents=[],
            is_admin=is_admin_phone(phone),
        )
        db.add(user)
    elif is_admin_phone(phone) and not user.is_admin:
        user.is_admin = True
    db.commit()
    db.refresh(user)
    return user, is_new_user


@app.get("/api/auth/config")
def auth_config():
    return get_public_auth_config()


@app.post("/api/auth/request-otp")
def request_otp(payload: OtpRequest, db: Session = Depends(get_db)):
    phone = normalize_phone(payload.phone)
    provider = get_auth_provider()
    demo_mode = is_demo_otp_mode() and provider == "demo"

    # Prevent SMS flooding with a 45-second cooldown for real SMS providers
    if provider in {"twilio", "msg91"}:
        recent = (
            db.query(OtpSession)
            .filter(OtpSession.phone == phone)
            .order_by(OtpSession.id.desc())
            .first()
        )
        if recent and recent.created_at:
            created = recent.created_at
            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
            if (datetime.now(timezone.utc) - created).total_seconds() < 45:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Please wait 45 seconds before requesting another OTP.",
                )

    otp_code = f"{secrets.randbelow(900000) + 100000}" if provider in {"twilio", "msg91"} else f"{secrets.randbelow(9000) + 1000}"
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)

    session = OtpSession(phone=phone, otp_code=otp_code, attempts=0, expires_at=expires_at)
    db.add(session)
    db.commit()

    if provider in {"twilio", "msg91"}:
        send_sms_otp(phone, otp_code)

    response = {
        "message": "OTP sent successfully.",
        "phone": phone,
        "provider": provider,
        "expires_in_seconds": 600,
    }
    if demo_mode:
        response["demo_otp"] = otp_code
    return response


@app.post("/api/auth/verify-otp")
def verify_otp(payload: OtpVerify, db: Session = Depends(get_db)):
    phone = normalize_phone(payload.phone)
    provider = get_auth_provider()
    demo_mode = is_demo_otp_mode() and provider == "demo"

    otp_session = (
        db.query(OtpSession)
        .filter(OtpSession.phone == phone, OtpSession.verified == False)  # noqa: E712
        .order_by(OtpSession.id.desc())
        .first()
    )

    valid = False
    if otp_session:
        if (otp_session.attempts or 0) >= 5:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many wrong OTP attempts. Please request a new OTP.",
            )
        exp = otp_session.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp >= datetime.now(timezone.utc) and otp_session.otp_code == payload.otp.strip():
            otp_session.verified = True
            valid = True
        else:
            otp_session.attempts = (otp_session.attempts or 0) + 1
            db.commit()
    elif demo_mode and payload.otp.strip() == "1234":
        valid = True

    if not valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired OTP. Please try again.",
        )

    user, is_new_user = _upsert_user_by_phone(db, phone)
    token = create_access_token(user.id, user.phone, bool(user.is_admin))
    return {
        "access_token": token,
        "token_type": "bearer",
        "is_new_user": is_new_user,
        "user": _serialize_user(user),
    }


@app.post("/api/auth/firebase-login")
def firebase_login(payload: FirebaseLoginRequest, db: Session = Depends(get_db)):
    raw_phone = verify_firebase_id_token(payload.id_token)
    phone = normalize_phone(raw_phone)
    user, is_new_user = _upsert_user_by_phone(db, phone)
    token = create_access_token(user.id, user.phone, bool(user.is_admin))
    return {
        "access_token": token,
        "token_type": "bearer",
        "is_new_user": is_new_user,
        "user": _serialize_user(user),
    }


@app.post("/api/auth/demo-login")
def demo_login(role: str = Query("student", pattern="^(student|admin)$"), db: Session = Depends(get_db)):
    if not (is_demo_otp_mode() and get_auth_provider() == "demo"):
        raise HTTPException(status_code=403, detail="Demo login is disabled in production mode.")
    target_phone = "+919000000001" if role == "admin" else "+919876543210"
    user = db.query(User).filter(User.phone == target_phone).first()
    if not user:
        raise HTTPException(status_code=404, detail="Demo user not seeded.")
    token = create_access_token(user.id, user.phone, bool(user.is_admin))
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _serialize_user(user),
    }


# --- USER PROFILE ---


@app.get("/api/profile")
def get_profile(current_user: User = Depends(get_current_user)):
    return _serialize_user(current_user)


@app.put("/api/profile")
def update_profile(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(current_user, field, value)
    db.commit()
    db.refresh(current_user)
    return _serialize_user(current_user)


@app.delete("/api/profile")
def delete_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """India DPDP Act right to erasure: permanently delete user profile and saved items."""
    db.delete(current_user)
    db.commit()
    return {"status": "deleted"}


# --- OPPORTUNITIES & MATCHING ---


@app.get("/api/opportunities")
def list_opportunities(
    module: Optional[str] = None,
    stage: Optional[str] = None,
    search: Optional[str] = None,
    state: Optional[str] = None,
    qualification: Optional[str] = None,
    urgent_only: bool = False,
    eligible_only: bool = False,
    lang: str = Query("en"),
    include_inactive: bool = False,
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    query = db.query(Opportunity)
    if not (include_inactive and current_user and current_user.is_admin):
        query = query.filter(Opportunity.is_active == True)  # noqa: E712

    if module and module != "all":
        query = query.filter(Opportunity.module == module)
    if stage and stage != "all":
        query = query.filter(Opportunity.stage == stage)

    items = query.order_by(Opportunity.id.desc()).all()
    saved_map = _get_saved_map(db, current_user)
    effective_lang = lang or (current_user.language if current_user else "en")

    results = []
    search_lower = search.strip().lower() if search else ""
    for opp in items:
        if search_lower:
            haystack = f"{opp.title} {opp.title_hi} {opp.organization} {opp.summary} {opp.eligibility_summary}".lower()
            if search_lower not in haystack:
                continue

        rules = opp.rules or {}
        if state and state != "All":
            allowed_states = rules.get("allowed_states") or ["All"]
            if "All" not in allowed_states and state not in allowed_states:
                continue

        if qualification and qualification != "All":
            min_edu = rules.get("min_education")
            if min_edu and min_edu != qualification:
                continue

        serialized = _serialize_opportunity(opp, current_user, saved_map, lang=effective_lang)

        if urgent_only:
            dl = serialized["days_left"]
            if dl is None or dl < 0 or dl > 15:
                continue

        if eligible_only and serialized["eligibility"]["status"] != "eligible":
            continue

        results.append(serialized)

    return {"count": len(results), "items": results}


@app.get("/api/matches")
def get_personalized_matches(
    module: Optional[str] = None,
    lang: str = Query("en"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Opportunity).filter(Opportunity.is_active == True)  # noqa: E712
    if module and module != "all":
        query = query.filter(Opportunity.module == module)
    items = query.all()
    saved_map = _get_saved_map(db, current_user)
    effective_lang = lang or current_user.language or "en"

    eligible = []
    almost_eligible = []
    not_eligible = []

    for opp in items:
        item = _serialize_opportunity(opp, current_user, saved_map, lang=effective_lang)
        st = item["eligibility"]["status"]
        if st == "eligible":
            eligible.append(item)
        elif st in ("almost_eligible", "profile_needed"):
            almost_eligible.append(item)
        else:
            not_eligible.append(item)

    # Sort eligible by ready_to_apply first, then soonest deadline
    eligible.sort(
        key=lambda x: (
            0 if x["eligibility"]["ready_to_apply"] else 1,
            x["days_left"] if x["days_left"] is not None else 9999,
        )
    )

    return {
        "profile_completion": compute_profile_completion(current_user),
        "eligible_count": len(eligible),
        "almost_eligible_count": len(almost_eligible),
        "eligible": eligible,
        "almost_eligible": almost_eligible,
        "not_eligible": not_eligible,
    }


@app.get("/api/opportunities/{opp_id}")
def get_opportunity_detail(
    opp_id: int,
    lang: str = Query("en"),
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    opp = db.query(Opportunity).filter(Opportunity.id == opp_id).first()
    if not opp:
        raise HTTPException(status_code=404, detail="Opportunity not found.")
    saved_map = _get_saved_map(db, current_user)
    effective_lang = lang or (current_user.language if current_user else "en")
    return _serialize_opportunity(opp, current_user, saved_map, lang=effective_lang)


# --- SAVED & DEADLINE REMINDERS ---


@app.get("/api/saved")
def list_saved_opportunities(
    lang: str = Query("en"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(SavedOpportunity)
        .filter(SavedOpportunity.user_id == current_user.id)
        .order_by(SavedOpportunity.created_at.desc())
        .all()
    )
    saved_map = {r.opportunity_id: r for r in rows}
    effective_lang = lang or current_user.language or "en"
    items = []
    for row in rows:
        if row.opportunity and row.opportunity.is_active:
            items.append(_serialize_opportunity(row.opportunity, current_user, saved_map, lang=effective_lang))
    return {"count": len(items), "items": items}


@app.post("/api/saved/{opp_id}")
def save_or_update_reminder(
    opp_id: int,
    payload: SaveRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    opp = db.query(Opportunity).filter(Opportunity.id == opp_id).first()
    if not opp:
        raise HTTPException(status_code=404, detail="Opportunity not found.")

    existing = (
        db.query(SavedOpportunity)
        .filter(SavedOpportunity.user_id == current_user.id, SavedOpportunity.opportunity_id == opp_id)
        .first()
    )
    if existing:
        existing.reminder_days = payload.reminder_days
        existing.application_status = payload.application_status
        existing.notes = payload.notes
    else:
        existing = SavedOpportunity(
            user_id=current_user.id,
            opportunity_id=opp_id,
            reminder_days=payload.reminder_days,
            application_status=payload.application_status,
            notes=payload.notes,
        )
        db.add(existing)
    db.commit()
    return {"status": "saved", "opportunity_id": opp_id, "reminder_days": existing.reminder_days}


@app.delete("/api/saved/{opp_id}")
def remove_saved(
    opp_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(SavedOpportunity)
        .filter(SavedOpportunity.user_id == current_user.id, SavedOpportunity.opportunity_id == opp_id)
        .first()
    )
    if not existing:
        raise HTTPException(status_code=404, detail="Saved item not found.")
    db.delete(existing)
    db.commit()
    return {"status": "removed", "opportunity_id": opp_id}


# --- ADMIN PANEL CRUD ---


@app.post("/api/admin/opportunities", status_code=status.HTTP_201_CREATED)
def admin_create_opportunity(
    payload: OpportunityCreate,
    admin_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    opp = Opportunity(slug=_slugify(payload.title), **payload.model_dump())
    db.add(opp)
    db.commit()
    db.refresh(opp)
    return _serialize_opportunity(opp, admin_user)


@app.put("/api/admin/opportunities/{opp_id}")
def admin_update_opportunity(
    opp_id: int,
    payload: OpportunityUpdate,
    admin_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    opp = db.query(Opportunity).filter(Opportunity.id == opp_id).first()
    if not opp:
        raise HTTPException(status_code=404, detail="Opportunity not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(opp, field, value)
    db.commit()
    db.refresh(opp)
    return _serialize_opportunity(opp, admin_user)


@app.delete("/api/admin/opportunities/{opp_id}")
def admin_delete_opportunity(
    opp_id: int,
    admin_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    opp = db.query(Opportunity).filter(Opportunity.id == opp_id).first()
    if not opp:
        raise HTTPException(status_code=404, detail="Opportunity not found.")
    db.delete(opp)
    db.commit()
    return {"status": "deleted", "id": opp_id}


# --- SERVE FRONTEND PWA ---
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/{full_path:path}")
def serve_spa(full_path: str):
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API endpoint not found.")
    candidate = FRONTEND_DIR / full_path
    if full_path and candidate.exists() and candidate.is_file():
        return FileResponse(candidate)
    index_file = FRONTEND_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {"message": "BharatDesk API is running. Frontend files not found."}

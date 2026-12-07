from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class OtpRequest(BaseModel):
    phone: str = Field(..., min_length=10, max_length=15)


class OtpVerify(BaseModel):
    phone: str = Field(..., min_length=10, max_length=15)
    otp: str = Field(..., min_length=4, max_length=8)


class FirebaseLoginRequest(BaseModel):
    id_token: str = Field(..., min_length=20)


class UserProfileUpdate(BaseModel):
    name: Optional[str] = None
    language: Optional[str] = None
    age: Optional[int] = Field(None, ge=10, le=100)
    state: Optional[str] = None
    gender: Optional[str] = None
    category: Optional[str] = None
    annual_income: Optional[int] = Field(None, ge=0)
    education: Optional[str] = None
    occupation: Optional[str] = None
    land_acres: Optional[float] = Field(None, ge=0)
    has_msme: Optional[bool] = None
    documents: Optional[List[str]] = None
    dpdp_consent: Optional[bool] = None


class UserOut(BaseModel):
    id: int
    phone: str
    name: str
    language: str
    age: Optional[int]
    state: Optional[str]
    gender: Optional[str]
    category: Optional[str]
    annual_income: Optional[int]
    education: Optional[str]
    occupation: Optional[str]
    land_acres: Optional[float]
    has_msme: bool
    documents: List[str]
    dpdp_consent: bool
    is_admin: bool
    profile_completion: int

    model_config = ConfigDict(from_attributes=True)


class OpportunityRules(BaseModel):
    min_age: Optional[int] = None
    max_age: Optional[int] = None
    max_income: Optional[int] = None
    allowed_categories: List[str] = ["All"]
    allowed_states: List[str] = ["All"]
    min_education: Optional[str] = None
    allowed_genders: List[str] = ["All"]
    allowed_occupations: List[str] = ["All"]
    requires_msme: bool = False
    min_land_acres: Optional[float] = None


class OpportunityCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=250)
    title_hi: str = ""
    organization: str = Field(..., min_length=2, max_length=180)
    module: str = Field(..., pattern="^(govt_jobs|scholarships|loans_msme|schemes|women)$")
    stage: str = Field("stage_1", pattern="^(stage_1|stage_2)$")
    summary: str = Field(..., min_length=5)
    summary_hi: str = ""
    benefits: str = ""
    eligibility_summary: str = ""
    rules: Dict[str, Any] = Field(default_factory=dict)
    required_documents: List[str] = Field(default_factory=list)
    how_to_apply: List[str] = Field(default_factory=list)
    deadline: str = Field(..., min_length=4, max_length=20)
    official_url: str = Field(..., min_length=5, max_length=500)
    is_verified: bool = True
    is_active: bool = True


class OpportunityUpdate(BaseModel):
    title: Optional[str] = None
    title_hi: Optional[str] = None
    organization: Optional[str] = None
    module: Optional[str] = None
    stage: Optional[str] = None
    summary: Optional[str] = None
    summary_hi: Optional[str] = None
    benefits: Optional[str] = None
    eligibility_summary: Optional[str] = None
    rules: Optional[Dict[str, Any]] = None
    required_documents: Optional[List[str]] = None
    how_to_apply: Optional[List[str]] = None
    deadline: Optional[str] = None
    official_url: Optional[str] = None
    is_verified: Optional[bool] = None
    is_active: Optional[bool] = None


class SaveRequest(BaseModel):
    reminder_days: int = Field(3, ge=0, le=30)
    application_status: str = "saved"
    notes: str = ""

from datetime import date, datetime
from typing import Any, Dict, List, Optional

EDUCATION_LEVELS = [
    "8th",
    "10th",
    "12th",
    "Diploma/ITI",
    "Graduate",
    "Post-Graduate",
]

EDUCATION_RANK = {level: idx for idx, level in enumerate(EDUCATION_LEVELS)}


def compute_profile_completion(user: Any) -> int:
    """Compute completion percentage across key matching fields."""
    if not user:
        return 0
    fields = [
        user.age is not None,
        bool(user.state),
        bool(user.gender),
        bool(user.category),
        user.annual_income is not None,
        bool(user.education),
        bool(user.occupation),
    ]
    filled = sum(1 for f in fields if f)
    return int(round((filled / len(fields)) * 100))


def days_until_deadline(deadline_str: str) -> Optional[int]:
    """Return number of days remaining until YYYY-MM-DD deadline, or None if Rolling."""
    if not deadline_str or deadline_str.lower() == "rolling":
        return None
    try:
        target = datetime.strptime(deadline_str, "%Y-%m-%d").date()
        return (target - date.today()).days
    except ValueError:
        return None


def _tr(lang: str, en: str, hi: str, hinglish: str) -> str:
    if lang == "hi":
        return hi
    if lang == "hinglish":
        return hinglish
    return en


def evaluate_eligibility(user: Optional[Any], opportunity: Any, lang: str = "en") -> Dict[str, Any]:
    """
    Core Phase-1 rule-based eligibility matching engine.
    Evaluates structured opportunity rules against a user's profile and document locker.
    """
    rules: Dict[str, Any] = opportunity.rules or {}
    req_docs: List[str] = opportunity.required_documents or []
    user_docs: List[str] = (user.documents or []) if user else []

    missing_documents = [doc for doc in req_docs if doc not in user_docs]

    if not user or compute_profile_completion(user) == 0:
        return {
            "status": "profile_needed",
            "match_score": 0,
            "reasons": [],
            "failed_reasons": [],
            "missing_profile_fields": ["Age", "State", "Category", "Annual Income", "Education"],
            "missing_documents": req_docs,
            "ready_to_apply": False,
        }

    reasons: List[str] = []
    failed_reasons: List[str] = []
    missing_fields: List[str] = []
    checks_total = 0
    checks_passed = 0

    # 1. Age check
    min_age = rules.get("min_age")
    max_age = rules.get("max_age")
    if min_age is not None or max_age is not None:
        checks_total += 1
        if user.age is None:
            missing_fields.append("Age")
        else:
            age_ok = True
            if min_age is not None and user.age < min_age:
                age_ok = False
            if max_age is not None and user.age > max_age:
                age_ok = False
            lo = min_age if min_age is not None else 0
            hi = max_age if max_age is not None else "any"
            if age_ok:
                checks_passed += 1
                reasons.append(
                    _tr(
                        lang,
                        f"Age {user.age} fits {lo}–{hi} yrs limit",
                        f"आयु {user.age} वर्ष ({lo}–{hi} सीमा) के अनुरूप है",
                        f"Age {user.age} yrs ({lo}–{hi} limit) ke andar hai",
                    )
                )
            else:
                failed_reasons.append(
                    _tr(
                        lang,
                        f"Age {user.age} is outside required {lo}–{hi} yrs range",
                        f"आयु {user.age} वर्ष आवश्यक सीमा ({lo}–{hi}) से बाहर है",
                        f"Age {user.age} required {lo}–{hi} yrs range se bahar hai",
                    )
                )

    # 2. Income check
    max_income = rules.get("max_income")
    if max_income is not None:
        checks_total += 1
        if user.annual_income is None:
            missing_fields.append("Annual Income")
        else:
            lakh_limit = max_income / 100000
            lakh_user = user.annual_income / 100000
            if user.annual_income <= max_income:
                checks_passed += 1
                reasons.append(
                    _tr(
                        lang,
                        f"Family income ₹{lakh_user:.1f}L is within ₹{lakh_limit:.1f}L ceiling",
                        f"पारिवारिक आय ₹{lakh_user:.1f} लाख, ₹{lakh_limit:.1f} लाख की सीमा के अंदर है",
                        f"Family income ₹{lakh_user:.1f}L, ₹{lakh_limit:.1f}L limit ke andar hai",
                    )
                )
            else:
                failed_reasons.append(
                    _tr(
                        lang,
                        f"Family income ₹{lakh_user:.1f}L exceeds ₹{lakh_limit:.1f}L limit",
                        f"पारिवारिक आय ₹{lakh_user:.1f} लाख, ₹{lakh_limit:.1f} लाख सीमा से अधिक है",
                        f"Family income ₹{lakh_user:.1f}L, ₹{lakh_limit:.1f}L limit se zyada hai",
                    )
                )

    # 3. Category check
    allowed_cats = rules.get("allowed_categories") or ["All"]
    if "All" not in allowed_cats:
        checks_total += 1
        if not user.category:
            missing_fields.append("Category")
        elif user.category in allowed_cats:
            checks_passed += 1
            reasons.append(
                _tr(
                    lang,
                    f"Category {user.category} is eligible",
                    f"श्रेणी {user.category} पात्र है",
                    f"{user.category} category eligible hai",
                )
            )
        else:
            joined = "/".join(allowed_cats)
            failed_reasons.append(
                _tr(
                    lang,
                    f"Open only for {joined} (your profile: {user.category})",
                    f"केवल {joined} के लिए (आपकी श्रेणी: {user.category})",
                    f"Sirf {joined} ke liye hai (aapki category: {user.category})",
                )
            )

    # 4. State check
    allowed_states = rules.get("allowed_states") or ["All"]
    if "All" not in allowed_states:
        checks_total += 1
        if not user.state:
            missing_fields.append("State")
        elif user.state in allowed_states:
            checks_passed += 1
            reasons.append(
                _tr(
                    lang,
                    f"Resident of {user.state} matches state rule",
                    f"निवास राज्य {user.state} पात्रता से मेल खाता है",
                    f"State {user.state} eligibility se match karta hai",
                )
            )
        else:
            joined = ", ".join(allowed_states)
            failed_reasons.append(
                _tr(
                    lang,
                    f"Restricted to {joined} residents",
                    f"केवल {joined} के निवासियों के लिए",
                    f"Sirf {joined} residents ke liye valid hai",
                )
            )

    # 5. Education check
    min_edu = rules.get("min_education")
    if min_edu:
        checks_total += 1
        if not user.education:
            missing_fields.append("Education")
        else:
            user_rank = EDUCATION_RANK.get(user.education, -1)
            req_rank = EDUCATION_RANK.get(min_edu, 0)
            if user_rank >= req_rank:
                checks_passed += 1
                reasons.append(
                    _tr(
                        lang,
                        f"Qualification ({user.education}) meets min {min_edu}",
                        f"योग्यता ({user.education}) न्यूनतम {min_edu} को पूरा करती है",
                        f"Qualification ({user.education}) min {min_edu} requirement poori karti hai",
                    )
                )
            else:
                failed_reasons.append(
                    _tr(
                        lang,
                        f"Requires at least {min_edu} (you selected {user.education})",
                        f"न्यूनतम {min_edu} आवश्यक है (आपकी योग्यता: {user.education})",
                        f"Minimum {min_edu} chahiye (aapki education: {user.education})",
                    )
                )

    # 6. Gender check
    allowed_genders = rules.get("allowed_genders") or ["All"]
    if "All" not in allowed_genders:
        checks_total += 1
        if not user.gender:
            missing_fields.append("Gender")
        elif user.gender in allowed_genders:
            checks_passed += 1
            reasons.append(
                _tr(
                    lang,
                    f"Gender ({user.gender}) matches scheme criteria",
                    f"लिंग ({user.gender}) योजना मानदंड से मेल खाता है",
                    f"Gender ({user.gender}) scheme ke rule se match hai",
                )
            )
        else:
            joined = "/".join(allowed_genders)
            failed_reasons.append(
                _tr(
                    lang,
                    f"Specifically reserved for {joined} applicants",
                    f"विशेष रूप से {joined} आवेदकों के लिए आरक्षित",
                    f"Sirf {joined} applicants ke liye reserved hai",
                )
            )

    # 7. Occupation check
    allowed_occ = rules.get("allowed_occupations") or ["All"]
    if "All" not in allowed_occ:
        checks_total += 1
        if not user.occupation:
            missing_fields.append("Occupation")
        elif user.occupation in allowed_occ:
            checks_passed += 1
            reasons.append(
                _tr(
                    lang,
                    f"Occupation ({user.occupation}) qualifies",
                    f"व्यवसाय ({user.occupation}) पात्र है",
                    f"Occupation ({user.occupation}) qualify karta hai",
                )
            )
        else:
            joined = "/".join(allowed_occ)
            failed_reasons.append(
                _tr(
                    lang,
                    f"Targeted at {joined} applicants",
                    f"मुख्य रूप से {joined} आवेदकों के लिए",
                    f"Ye {joined} applicants ke liye targeted hai",
                )
            )

    # 8. Land / MSME checks (for Stage 2 schemes)
    min_land = rules.get("min_land_acres")
    if min_land is not None:
        checks_total += 1
        if user.land_acres is None:
            missing_fields.append("Land Acres")
        elif user.land_acres >= min_land:
            checks_passed += 1
            reasons.append(
                _tr(
                    lang,
                    f"Cultivable land ({user.land_acres} acres) qualifies",
                    f"कृषि भूमि ({user.land_acres} एकड़) पात्र है",
                    f"Land ({user.land_acres} acres) eligible hai",
                )
            )
        else:
            failed_reasons.append(
                _tr(
                    lang,
                    f"Requires at least {min_land} acres of agricultural land",
                    f"कम से कम {min_land} एकड़ कृषि भूमि आवश्यक है",
                    f"Kam se kam {min_land} acre zameen zaroori hai",
                )
            )

    if rules.get("requires_msme"):
        checks_total += 1
        if user.has_msme or user.occupation == "MSME / Business":
            checks_passed += 1
            reasons.append(
                _tr(
                    lang,
                    "Small business / MSME interest matches",
                    "लघु व्यवसाय / MSME प्रोफ़ाइल मेल खाती है",
                    "Small business / MSME profile match karti hai",
                )
            )
        else:
            failed_reasons.append(
                _tr(
                    lang,
                    "Requires active or planned micro/small business",
                    "सक्रिय या प्रस्तावित लघु व्यवसाय आवश्यक है",
                    "Active ya planned small business hona chahiye",
                )
            )

    if checks_total == 0:
        score = 100
    else:
        score = int(round((checks_passed / checks_total) * 100))

    if failed_reasons:
        status = "not_eligible"
    elif missing_fields:
        status = "almost_eligible"
    else:
        status = "eligible"

    return {
        "status": status,
        "match_score": score,
        "reasons": reasons,
        "failed_reasons": failed_reasons,
        "missing_profile_fields": missing_fields,
        "missing_documents": missing_documents,
        "ready_to_apply": status == "eligible" and len(missing_documents) == 0,
    }

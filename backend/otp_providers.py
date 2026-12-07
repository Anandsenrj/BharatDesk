import json
import os
import re
from typing import Any, Dict, Optional

import httpx
from fastapi import HTTPException, status

_firebase_app = None


def is_demo_otp_mode() -> bool:
    return os.getenv("DEMO_OTP_MODE", "true").lower() == "true"


def get_auth_provider() -> str:
    """
    Determine active phone authentication provider:
    - 'firebase': Client verifies SMS via Firebase Phone Auth + backend verifies ID token
    - 'twilio': Backend sends real SMS OTP via Twilio REST API
    - 'msg91': Backend sends real SMS OTP via MSG91 India DLT API
    - 'demo': Local/staging mode returning demo_otp in API response
    """
    explicit = os.getenv("AUTH_PROVIDER", "").strip().lower()
    if explicit in {"firebase", "twilio", "msg91", "demo"}:
        return explicit

    if os.getenv("FIREBASE_WEB_API_KEY") and os.getenv("FIREBASE_PROJECT_ID"):
        return "firebase"
    if os.getenv("TWILIO_ACCOUNT_SID") and os.getenv("TWILIO_AUTH_TOKEN") and os.getenv("TWILIO_FROM_NUMBER"):
        return "twilio"
    if os.getenv("MSG91_AUTH_KEY") and os.getenv("MSG91_TEMPLATE_ID"):
        return "msg91"
    return "demo"


def get_public_auth_config() -> Dict[str, Any]:
    provider = get_auth_provider()
    firebase_config = None
    if provider == "firebase":
        firebase_config = {
            "apiKey": os.getenv("FIREBASE_WEB_API_KEY", ""),
            "authDomain": os.getenv("FIREBASE_AUTH_DOMAIN", f"{os.getenv('FIREBASE_PROJECT_ID', '')}.firebaseapp.com"),
            "projectId": os.getenv("FIREBASE_PROJECT_ID", ""),
            "appId": os.getenv("FIREBASE_APP_ID", ""),
        }
    return {
        "auth_provider": provider,
        "demo_otp_mode": is_demo_otp_mode() and provider == "demo",
        "firebase_config": firebase_config,
    }


def is_admin_phone(normalized_phone: str) -> bool:
    """Check if a verified phone number is listed in ADMIN_PHONES env var."""
    raw = os.getenv("ADMIN_PHONES", "")
    if not raw.strip():
        return False
    for entry in raw.split(","):
        digits = re.sub(r"\D", "", entry.strip())
        if len(digits) == 12 and digits.startswith("91"):
            digits = digits[2:]
        if len(digits) == 10 and f"+91{digits}" == normalized_phone:
            return True
    return False


def send_sms_otp(phone: str, otp_code: str) -> None:
    """Dispatch real SMS OTP via Twilio or MSG91."""
    provider = get_auth_provider()

    if provider == "twilio":
        sid = os.getenv("TWILIO_ACCOUNT_SID", "").strip()
        token = os.getenv("TWILIO_AUTH_TOKEN", "").strip()
        sender = os.getenv("TWILIO_FROM_NUMBER", "").strip()
        if not (sid and token and sender):
            raise HTTPException(status_code=500, detail="Twilio credentials are not configured.")

        url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
        body = f"Your BharatDesk verification OTP is {otp_code}. Valid for 10 minutes. Do not share."
        resp = httpx.post(
            url,
            data={"To": phone, "From": sender, "Body": body},
            auth=(sid, token),
            timeout=10.0,
        )
        if resp.status_code >= 400:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Failed to send SMS via Twilio. Check phone number and Twilio config.",
            )
        return

    if provider == "msg91":
        auth_key = os.getenv("MSG91_AUTH_KEY", "").strip()
        template_id = os.getenv("MSG91_TEMPLATE_ID", "").strip()
        if not (auth_key and template_id):
            raise HTTPException(status_code=500, detail="MSG91 credentials are not configured.")

        mobile_digits = phone.lstrip("+")  # e.g. 919876543210
        resp = httpx.post(
            "https://control.msg91.com/api/v5/otp",
            params={"template_id": template_id, "mobile": mobile_digits, "otp": otp_code},
            headers={"authkey": auth_key, "Content-Type": "application/json"},
            json={},
            timeout=10.0,
        )
        if resp.status_code >= 400:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Failed to send SMS via MSG91. Check DLT template and auth key.",
            )
        return

    if provider == "firebase":
        raise HTTPException(
            status_code=400,
            detail="Firebase Phone Auth is active. Complete SMS verification in the browser and send id_token.",
        )

    # Demo mode does not call external SMS gateways
    return


def _ensure_firebase_app():
    global _firebase_app
    if _firebase_app is not None:
        return _firebase_app

    import firebase_admin
    from firebase_admin import credentials

    if firebase_admin._apps:
        _firebase_app = firebase_admin.get_app()
        return _firebase_app

    sa_json = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON", "").strip()
    if sa_json:
        cred_dict = json.loads(sa_json)
        cred = credentials.Certificate(cred_dict)
        _firebase_app = firebase_admin.initialize_app(cred)
        return _firebase_app

    project_id = os.getenv("FIREBASE_PROJECT_ID", "").strip()
    options = {"projectId": project_id} if project_id else None
    _firebase_app = firebase_admin.initialize_app(options=options)
    return _firebase_app


def verify_firebase_id_token(id_token: str) -> str:
    """Verify Firebase ID token server-side and return normalized phone number."""
    try:
        from firebase_admin import auth as fb_auth

        _ensure_firebase_app()
        decoded = fb_auth.verify_id_token(id_token)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired Firebase verification token: {exc}",
        )

    phone_number: Optional[str] = decoded.get("phone_number")
    if not phone_number:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Firebase token does not contain a verified phone number.",
        )
    return phone_number

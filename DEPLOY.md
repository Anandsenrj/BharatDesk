# BharatDesk — Deploy with Real Phone Number Logins & Saved Profiles

BharatDesk stores every user's verified mobile number, profile attributes, document locker checklist, and saved reminders in **PostgreSQL** (`DATABASE_URL`), and supports **real SMS OTP login** via **Firebase Phone Auth** (recommended—no Indian DLT paperwork needed to start), **Twilio**, or **MSG91**.

---

## Step 1: Set Up Real Phone Number Login (Choose One)

### Option A — Firebase Phone Auth (Fastest & Free Tier)
1. Go to [Firebase Console](https://console.firebase.google.com/) -> **Create Project** (`bharatdesk-prod`).
2. Open **Authentication** -> **Sign-in method** -> enable **Phone**.
3. Go to **Project Settings (gear icon)** -> **Your apps** -> **Add Web App (`</>`)** -> copy:
   - `FIREBASE_PROJECT_ID` (`projectId`)
   - `FIREBASE_WEB_API_KEY` (`apiKey`)
   - `FIREBASE_AUTH_DOMAIN` (`authDomain`)
   - `FIREBASE_APP_ID` (`appId`)
4. In **Project Settings -> Service accounts**, click **Generate new private key** and copy the JSON content as a single-line string for `FIREBASE_SERVICE_ACCOUNT_JSON`.
5. **Important after deploying**: Under **Authentication -> Settings -> Authorized domains**, add your deployed domain (e.g. `bharatdesk.onrender.com`) so reCAPTCHA & SMS OTP work on your live URL.

### Option B — MSG91 (India DLT SMS) or Twilio
- **MSG91**: Set `AUTH_PROVIDER=msg91`, `DEMO_OTP_MODE=false`, `MSG91_AUTH_KEY`, `MSG91_TEMPLATE_ID`.
- **Twilio**: Set `AUTH_PROVIDER=twilio`, `DEMO_OTP_MODE=false`, `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER`.

---

## Step 2: Push Code to GitHub
Run inside `c:\Users\anand\Downloads\BharatDesk`:
```powershell
git init
git add .
git commit -m "BharatDesk MVP with real phone OTP auth and PostgreSQL profile storage"
git branch -M main
git remote add origin https://github.com/<your-username>/bharatdesk.git
git push -u origin main
```

---

## Step 3: Deploy Live on Render (Web + PostgreSQL)
1. Sign in to [Render](https://render.com) -> **New +** -> **Blueprint**.
2. Connect your `bharatdesk` GitHub repository (`render.yaml` is detected automatically).
3. Render provisions:
   - `bharatdesk` Python web service
   - `bharatdesk-db` PostgreSQL database (auto-linked to `DATABASE_URL`)
4. When Render prompts for environment variables (`sync: false`), paste:
   - `ADMIN_PHONES`: `+91<your-10-digit-mobile>` (grants you Admin Panel access when you sign in with your real phone)
   - `FIREBASE_PROJECT_ID`, `FIREBASE_WEB_API_KEY`, `FIREBASE_AUTH_DOMAIN`, `FIREBASE_APP_ID`, `FIREBASE_SERVICE_ACCOUNT_JSON`
5. Click **Apply** and wait ~2 minutes.
6. Add `<your-app>.onrender.com` to **Firebase -> Authentication -> Settings -> Authorized domains**.

---

## Step 4: Verify Real Login & Profile Persistence
1. Open `https://<your-app>.onrender.com`.
2. Click **Phone Login**, enter your real 10-digit Indian mobile number, and verify the SMS OTP received on your phone.
3. Complete your **Profile & Document Locker** (Age, State, Category, Annual Income, Education, Documents) and click **Save Profile & Refresh Matches**.
4. Log out or refresh the page, then log back in with the same phone number — all saved profile fields, document checklist items, and saved deadline reminders load directly from PostgreSQL.
5. Check `https://<your-app>.onrender.com/api/health` to confirm `200 OK`.

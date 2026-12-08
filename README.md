# HEMOLINK

**Connecting Lives, One Donation at a Time.**

HEMOLINK is a human-centered blood donor discovery, emergency request coordination, planned donation booking, and post-donation recovery platform built with **FastAPI**, **React 18 (Vite)**, **SQLite**, and **Leaflet (OpenStreetMap)**.

---

## Core Experience & Features

- **Unified Phone-First Onboarding:** Visitors enter through a calm single entry screen, verify their mobile number (`+91` default with 10-digit Indian validation) with a **6-box OTP screen**, and then choose **I Need Blood** or **I Want to Donate Blood**.
- **One Account, Both Journeys:** Each verified phone number maps to a single unified account in SQLite—users can switch between Requester and Donor views seamlessly without creating duplicate accounts.
- **Sequential 6-Step Core Workflows:**
  - **Create Blood Request (`/create-request`):** Blood group & component → required units → hospital/location → urgency & contact → review & submit → live matching donors & map with radius expansion.
  - **Donate Blood (`/donate-blood`):** Find donation centre → select centre (List/Map) → choose date → view hours, time windows & WHO/NBTC eligibility checklist → submit request → `Pending confirmation` status.
- **Hyperlocal Donor Discovery (`/discover`):** Haversine distance calculation across `1, 3, 5, 10, 15 km`, component compatibility (`Whole Blood / RBC`, `Plasma`, `Platelets`), automatic/manual radius expansion, and privacy-obfuscated donor map zones (~125–280 m offset).
- **Donation History & Aftercare (`/my-donations`, `/aftercare`):** Planned appointment rescheduling and cancellation, verified donation logs, WHO & Indian NBTC interval estimates (`90` days male / `120` days female whole blood, `14` days platelets, `28` days plasma), recovery checklist, hydration/rest reminders, and urgent `112` symptom triage.
- **HemoPoints (HP) & QR Certificates (`/community`, `/verify`):** Non-monetary community appreciation credits (`+5 HP` donor registration, `+5 HP` accepting a blood request, `+25 HP` verified donation), achievement tiers, printable PDF/HTML Certificates of Appreciation, and scannable SVG QR verification links.
- **Dual Alerts & Modular SMS:** In-App donor notifications alongside pluggable SMS dispatch (**Twilio**, **MSG91**, or local **Mock** mode with retry handling).

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Frontend** | React 18, React Router v6, Vite 6, Lucide Icons, Leaflet + OpenStreetMap |
| **Backend API** | FastAPI, Pydantic, Uvicorn, Python 3.10+ |
| **Database** | SQLite (WAL mode enabled, transactional `db_session`, additive schema migrations) |
| **Auth & Security** | Phone + 6-digit SHA-256 OTP (`otp_sessions`), HMAC-SHA256 Bearer tokens, PBKDF2-SHA256 fallback passwords |
| **Testing** | Pytest + FastAPI `TestClient` (`httpx`) |

---

## Project Structure

```text
LIFELINK/
├── backend/
│   ├── main.py                # FastAPI REST endpoints + static SPA serving (frontend/dist)
│   └── auth_tokens.py         # Stateless HMAC-SHA256 bearer token generator & verifier
├── frontend/
│   ├── index.html             # HTML shell & Inter font
│   ├── package.json           # React, Vite, React Router, Leaflet, Lucide dependencies
│   ├── vite.config.js         # Dev server (port 5173) & /api proxy to backend (port 8000)
│   └── src/
│       ├── api/client.js      # Fetch client (supports same-origin /api and VITE_API_BASE_URL)
│       ├── components/        # Layout, HemolinkLogo, LeafletMap, AftercareSection, CommonUI
│       ├── context/           # AuthContext & I18nContext (English / Hindi)
│       └── pages/             # Landing, Auth, Role Homes, 6-step flows, Care, Verify, More
├── services/
│   ├── auth_service.py        # Phone registration, profile updates, unified journey switching
│   ├── otp_service.py         # OTP generation, resend cooldowns, attempt & rate limits
│   ├── matching_service.py    # Hyperlocal donor filtering, compatibility & proximity ranking
│   ├── escalation_service.py  # Stepwise radius expansion (1-15 km) & nearby blood centres
│   ├── request_service.py     # Request lifecycle, donor acceptance (+5 HP), expiry handling
│   ├── appointment_service.py # Donation centre visit booking, rescheduling & cancellation
│   ├── aftercare_service.py   # Recovery checklist, reminder prefs, intervals & symptom guidance
│   ├── notification_service.py# In-App + Mock/Twilio/MSG91 SMS dispatch & retries
│   ├── lifepoints_service.py  # HemoPoints ledger, tiers, badges & verifiable QR certificates
│   ├── blood_bank_service.py  # Donation centre search & verified inventory freshness rules
│   └── medical_guidance_service.py # Structured WHO & NBTC reference loader
├── database/
│   ├── db.py                  # SQLite schema initialization & non-destructive migrations
│   └── seed.py                # Idempotent [DEMO] Bengaluru data seeder
├── utils/
│   ├── geo.py                 # Haversine formula, coordinate privacy obfuscation, presets
│   ├── compatibility.py       # Preliminary component compatibility tables
│   ├── security.py            # PBKDF2 hashing, phone/email validation, phone masking
│   └── qr.py                  # Pure-Python ISO/IEC 18004 SVG QR code generator
├── data/
│   └── medical_guidance.json  # WHO & NBTC donor safety & interval dataset
├── tests/
│   ├── test_core.py           # Service-level unit & integration tests
│   └── test_hemolink.py       # End-to-end API, OTP, appointment, QR & HemoPoints tests
├── config.py                  # Domain rules, HemoPoints values & environment config
├── requirements.txt           # Production Python dependencies
├── Dockerfile                 # Two-stage production container (Node build + Python FastAPI)
├── render.yaml                # Render Blueprint single-service deployment manifest
├── Procfile                   # Start command for Railway / Heroku / Nixpacks
└── .env.example               # Environment variable template
```

---

## Run Locally

### 1. Install Dependencies & Build Frontend
```bash
pip install -r requirements.txt
cd frontend
npm install
npm run build
cd ..
```

### 2. Run Automated Tests
```bash
python -m pytest -v
```

### 3. Start the Application
- **Single-Server Mode** (serves both API and compiled React UI):
  ```bash
  python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
  ```
  Open **http://127.0.0.1:8000**

- **Development Mode** (hot-reloading Vite UI + FastAPI API):
  - Terminal 1: `python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000`
  - Terminal 2: `cd frontend && npm run dev` *(Windows PowerShell: `npm.cmd run dev`)*
  Open **http://localhost:5173**

### Demo Credentials (Optional Quick Sign-In)
On the sign-in screen under **Demo / Email Sign-In** (Password: `Lifelink@2026`):
- **Blood Requester:** `requester@lifelink.demo`
- **Voluntary Blood Donor (B+):** `donor@lifelink.demo`

Or enter any valid mobile number—when `HEMOLINK_SMS_PROVIDER=Mock` (default), the 6-digit verification code is shown clearly on screen in **Development / Demo OTP Mode**.

---

## Deploying to Production

HEMOLINK ships ready for single-service deployment using the included [`render.yaml`](render.yaml), [`Dockerfile`](Dockerfile), and [`Procfile`](Procfile). FastAPI automatically serves `/api/*` and the compiled React SPA (`frontend/dist`), and resolves HTTPS verification QR URLs cleanly behind reverse proxies.

### Option A: Render (Recommended — using `render.yaml`)
1. Push this repository to GitHub.
2. In Render, click **New → Blueprint** and select your repository.
3. Render reads [`render.yaml`](render.yaml) automatically:
   - **Build:** `pip install -r requirements.txt && cd frontend && npm install && npm run build`
   - **Start:** `uvicorn backend.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips=*`
   - **Health Check:** `/api/health`
4. *(Recommended for persistent data)* Attach a Render Persistent Disk and set `HEMOLINK_DB_PATH=/var/data/hemolink.db`.

### Option B: Docker (Any Cloud / VPS)
```bash
docker build -t hemolink .
docker run -p 8000:8000 -e HEMOLINK_SECRET_KEY="your-random-secret" hemolink
```

### Environment Variables Reference
See [`.env.example`](.env.example):
- `HEMOLINK_SECRET_KEY`: Random secret string for signing bearer tokens.
- `HEMOLINK_PUBLIC_URL`: Public HTTPS origin (e.g., `https://hemolink.onrender.com`) for certificate QR links (auto-detected from proxy headers if omitted).
- `HEMOLINK_DB_PATH`: Persistent file path for SQLite database (defaults to `data/lifelink.db`).
- `HEMOLINK_CORS_ORIGINS`: Optional comma-separated allowed origins if hosting frontend separately (with `VITE_API_BASE_URL` on frontend).
- `HEMOLINK_SMS_PROVIDER`: `Mock` (default), `Twilio`, or `MSG91` with corresponding gateway credentials.
#   H e m o l i n k  
 
# StegoIdentity

**Verifiable identity credentials hidden in plain sight.**

A steganographic identity system that embeds W3C Verifiable Credentials invisibly inside images using LSB steganography. Supports selfie-based and avatar-based credential issuance with optional biometric face matching and selective disclosure proof requests.

## Screenshots

### Landing Page
<p>
  <img src="docs/01-landing-hero.png" width="800" alt="Landing page with floating avatars" />
</p>
<p>
  <img src="docs/02-landing-cards.png" width="800" alt="Action cards - Issue, Scan, Verify, Request" />
</p>

### Issue Credential
<p float="left">
  <img src="docs/03-issue-avatar-select.png" width="400" alt="Avatar selection mode" />
  <img src="docs/04-issue-avatar-chosen.png" width="400" alt="Avatar chosen with form" />
</p>
<p float="left">
  <img src="docs/05-issue-form-filled.png" width="400" alt="Identity form filled" />
  <img src="docs/06-issue-selfie-mode.png" width="400" alt="Selfie capture mode" />
</p>

### Scan & Verify
<p float="left">
  <img src="docs/07-scan-verified.png" width="400" alt="Credential verified after scan" />
  <img src="docs/08-verify-face-match.png" width="400" alt="Face match verification" />
</p>

---

## How It Works

```
ISSUE                             VERIFY

Selfie or Avatar image            Upload credential PNG
        |                                |
FaceNet embedding (selfie)        LSB decode from pixels
        |                                |
Build W3C VC                      AES-256-GCM decrypt
        |                                |
Ed25519 sign                      Ed25519 signature verify
        |                                |
AES-256-GCM encrypt               Check expiry
        |                                |
LSB embed into image              Extract identity fields
        |                                |
Download PNG                      Display verified credential
```

The credential is **invisibly embedded** in the image pixels using LSB steganography. The image looks completely normal but contains an encrypted, signed W3C Verifiable Credential.

## Features

- **W3C Verifiable Credentials** -- JSON-LD compliant with Ed25519Signature2020
- **LSB Steganography** -- credential hidden in image pixel LSBs (PSNR > 45dB, visually identical)
- **FaceNet biometric** -- 512-dim face embedding for live face matching (cosine similarity >= 0.65)
- **Dual issuance mode** -- capture selfie (with biometric) or choose a 3D avatar image
- **Selective disclosure** -- proof request flow with preset scenarios (Airport, Bar, Hotel, KYC, Border Control)
- **Ed25519 + AES-256-GCM** -- digital signatures + authenticated encryption
- **Stateless architecture** -- no database, all credential data is self-contained in the image

## Tech Stack

| Layer | Technology |
|-------|-----------|
| **Frontend** | Next.js 16, React 19, TypeScript, Tailwind CSS 4, Lucide Icons |
| **Issuer API** | Python, FastAPI, Uvicorn (port 8001) |
| **Verifier API** | Python, FastAPI, Uvicorn (port 8002) |
| **Face Recognition** | FaceNet (InceptionResnetV1, vggface2), MTCNN |
| **Cryptography** | Ed25519 (signing), AES-256-GCM (encryption), zlib (compression) |
| **Steganography** | LSB embedding (Least Significant Bit) |
| **Deployment** | Docker, Docker Compose |

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 20+
- pip / npm

### 1. Clone and setup

```bash
git clone https://github.com/your-username/stego-identity-system.git
cd stego-identity-system
```

### 2. Generate cryptographic keys

```bash
python scripts/generate_keys.py
```

Copy the output into a `.env` file in the project root:

```env
ISSUER_DID=did:key:z6Mk...
ISSUER_PRIVATE_KEY_HEX=<64-char hex from script>
ISSUER_PUBLIC_KEY_HEX=<64-char hex from script>
AES_KEY_HEX=<64-char hex from script>
FACE_THRESHOLD=0.65
MAX_IMAGE_MB=10
FRONTEND_URL=http://localhost:3000
SENTRY_DSN=
```

### 3. Install Python dependencies

```bash
python -m venv .venv
source .venv/bin/activate    # macOS/Linux
# .venv\Scripts\activate     # Windows

pip install -r requirements.txt
```

### 4. Start the backend services

Open two terminal tabs:

```bash
# Terminal 1 -- Issuer (port 8001)
source .venv/bin/activate
uvicorn issuer.main:app --host 0.0.0.0 --port 8001 --reload
```

```bash
# Terminal 2 -- Verifier (port 8002)
source .venv/bin/activate
uvicorn verifier.main:app --host 0.0.0.0 --port 8002 --reload
```

### 5. Start the frontend

```bash
cd frontend
npm install
```

Create `frontend/.env.local`:

```env
NEXT_PUBLIC_ISSUER_URL=http://localhost:8001
NEXT_PUBLIC_VERIFIER_URL=http://localhost:8002
```

```bash
npm run dev
```

Open **http://localhost:3000** in your browser.

### Alternative: Docker Compose

```bash
docker-compose up --build
```

This starts all three services (issuer:8001, verifier:8002, frontend:3000).

## Usage

### Issue a Credential

1. Go to **http://localhost:3000/issue**
2. Choose mode: **Capture selfie** or **Choose avatar**
3. Fill in identity details (name, DOB, ID number, nationality, etc.)
4. Click **Issue credential**
5. A PNG image downloads -- this IS your verifiable credential

### Scan a Credential

1. Go to **http://localhost:3000/scan**
2. Select **Upload file**
3. Upload the credential PNG
4. Full LSB extraction with cryptographic verification
5. Identity details + verification checks displayed

### Verify with Face Match

1. Go to **http://localhost:3000/verify**
2. Upload the credential PNG + a live face photo
3. System matches the face against the stored FaceNet embedding
4. Shows face similarity score + all verification checks

### Request Proof (Selective Disclosure)

1. Go to **http://localhost:3000/request**
2. Pick a scenario (Airport, Bar, Hotel, KYC, Border Control, Custom)
3. Upload credential image (+ live face if scenario requires biometric)
4. Only the requested fields are disclosed -- verifier never sees the rest

## Project Structure

```
stego_identity_system/
├── frontend/                  # Next.js 16 + React 19 + Tailwind 4
│   ├── app/
│   │   ├── page.tsx          # Home -- hero + floating avatars + action cards
│   │   ├── issue/page.tsx    # Issue -- selfie/avatar mode + identity form
│   │   ├── scan/page.tsx     # Scan -- file upload + LSB verification
│   │   ├── verify/page.tsx   # Verify -- credential + live face matching
│   │   ├── request/page.tsx  # Request -- selective disclosure with scenarios
│   │   ├── layout.tsx        # Root layout + nav
│   │   └── globals.css       # Design system (white + blue theme)
│   ├── public/
│   │   └── avatars/          # 3D avatar images for credential issuance
│   └── package.json
│
├── issuer/                    # FastAPI issuer service (port 8001)
│   └── main.py               # POST /issue, GET /health
│
├── verifier/                  # FastAPI verifier service (port 8002)
│   └── main.py               # POST /verify, /check, /prove, /verify-qr
│
├── shared/                    # Shared Python modules
│   ├── lsb.py               # LSB steganography (embed/decode)
│   ├── crypto.py             # Ed25519 signing + AES-256-GCM encryption
│   ├── face.py               # FaceNet embedding + face matching
│   ├── vc_builder.py         # W3C Verifiable Credential builder
│   └── config.py             # Pydantic settings from .env
│
├── tests/                     # pytest test suite
│   ├── test_lsb.py           # Steganography tests
│   ├── test_crypto.py        # Signing + encryption tests
│   ├── test_avatar.py        # Avatar backend tests
│   └── test_e2e.py           # End-to-end integration tests
│
├── scripts/
│   └── generate_keys.py      # One-time Ed25519 + AES key generation
│
├── docs/                      # Screenshots
├── docker-compose.yml         # Multi-container setup
├── requirements.txt           # Python dependencies
├── .env.example              # Environment variable template
└── .gitignore
```

## API Endpoints

### Issuer (port 8001)

| Method | Path | Description |
|--------|------|-------------|
| POST | `/issue` | Issue a credential (selfie/avatar image + identity data) |
| GET | `/health` | Health check |

### Verifier (port 8002)

| Method | Path | Description |
|--------|------|-------------|
| POST | `/check` | Extract + verify credential from PNG (no face match) |
| POST | `/verify` | Full verification with face matching |
| POST | `/prove` | Selective disclosure proof request |
| POST | `/verify-qr` | Verify a scanned QR code payload |
| GET | `/health` | Health check |

## Running Tests

```bash
source .venv/bin/activate

# Unit tests (no services needed)
pytest tests/test_lsb.py tests/test_crypto.py tests/test_avatar.py -v

# Integration tests (requires issuer + verifier running)
pytest tests/test_e2e.py -v
```

## Credential Structure (W3C VC)

```json
{
  "@context": ["https://www.w3.org/2018/credentials/v1"],
  "type": ["VerifiableCredential", "PhotoIdentityCredential"],
  "issuer": "did:key:z6Mk...",
  "issuanceDate": "2026-04-16T...",
  "expirationDate": "2027-04-16T...",
  "credentialSubject": {
    "id": "did:selfie:...",
    "name": "John Doe",
    "dateOfBirth": "1990-11-04",
    "idNumber": "494535354687",
    "nationality": "IN",
    "gender": "M",
    "address": "96 Hook Rise North",
    "phone": "07384081066",
    "email": "user@example.com",
    "faceEmbedding": {
      "model": "facenet-vggface2-512d",
      "dimension": 512,
      "vector": [0.012, -0.045, ...]
    }
  },
  "proof": {
    "type": "Ed25519Signature2020",
    "proofValue": "base64url(...)"
  }
}
```

## Security

- **Ed25519** -- 128-bit security signatures
- **AES-256-GCM** -- authenticated encryption (detects tampering)
- **LSB PSNR > 45dB** -- steganographic payload is visually undetectable
- **Face threshold 0.65** -- cosine similarity for FaceNet matching
- **Rate limiting** -- 5/min (issue), 20-30/min (verify endpoints)
- **PNG only** -- JPEG re-encoding destroys LSB data

## License

MIT

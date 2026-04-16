# Steganographic Biometric Identity System — Complete Implementation Guide

> **Purpose**: This document is the complete technical specification and implementation guide for building a system where a normal-looking selfie (PNG image) secretly carries a signed W3C Verifiable Credential containing the holder's identity data and a FaceNet face embedding. A verifier scans the image, extracts the hidden credential, verifies the cryptographic signature, and matches the face — all without any QR code visible on the image.

---

## Table of Contents

1. [System Overview](#1-system-overview)
2. [Architecture](#2-architecture)
3. [Project Structure](#3-project-structure)
4. [Phase 0 — Environment Setup](#4-phase-0--environment-setup)
5. [Phase 1 — LSB Steganography Engine](#5-phase-1--lsb-steganography-engine)
6. [Phase 2 — FaceNet Embedding Engine](#6-phase-2--facenet-embedding-engine)
7. [Phase 3 — W3C VC Builder + Crypto Layer](#7-phase-3--w3c-vc-builder--crypto-layer)
8. [Phase 4 — Issuer FastAPI Service](#8-phase-4--issuer-fastapi-service)
9. [Phase 5 — Verifier FastAPI Service](#9-phase-5--verifier-fastapi-service)
10. [Phase 6 — Next.js Frontend](#10-phase-6--nextjs-frontend)
11. [Phase 7 — Docker + Deployment](#11-phase-7--docker--deployment)
12. [Phase 8 — Testing](#12-phase-8--testing)
13. [Security Hardening](#13-security-hardening)
14. [Key Decisions & Constraints](#14-key-decisions--constraints)
15. [Environment Variables Reference](#15-environment-variables-reference)
16. [API Reference](#16-api-reference)
17. [Troubleshooting](#17-troubleshooting)

---

## 1. System Overview

### What this system does

A user takes a selfie. The issuer service:
1. Detects the face and extracts a 512-dimensional FaceNet embedding
2. Builds a W3C Verifiable Credential containing identity data + face embedding
3. Signs it with Ed25519
4. Compresses (zlib) and encrypts (AES-256-GCM) the payload
5. Hides the encrypted payload in the Least Significant Bits of the image pixels
6. Returns a PNG that looks visually identical to the original selfie

The verifier service, when given the same image:
1. Decodes the LSB layer to extract the hidden payload
2. Decrypts and decompresses the VC
3. Verifies the Ed25519 signature
4. Extracts the stored face embedding from the VC
5. Compares it against a live face photo using cosine similarity
6. Returns VERIFIED or REJECTED with a reason

### Four verification checks (all must pass)

| Check | What it proves |
|-------|----------------|
| LSB decode succeeds with magic header | The image contains a credential |
| AES-GCM decryption succeeds | Correct key used; payload not tampered |
| Ed25519 signature valid | Credential issued by trusted authority |
| FaceNet cosine similarity ≥ 0.65 | Presenter is the credential holder |

### Critical constraint

**The image MUST always remain as PNG.** JPEG re-encoding destroys the LSBs and corrupts the hidden payload. Enforce PNG-only at every upload endpoint.

---

## 2. Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         ISSUE FLOW                              │
│                                                                 │
│  Selfie PNG                                                     │
│      │                                                          │
│      ▼                                                          │
│  FaceNet / MTCNN  ──► 512-dim float16 embedding                 │
│      │                                                          │
│      ▼                                                          │
│  W3C VC Builder   ──► {name, DOB, ID, face_embedding, DID}     │
│      │                                                          │
│      ▼                                                          │
│  Ed25519 Sign     ──► proof block added to VC JSON             │
│      │                                                          │
│      ▼                                                          │
│  zlib compress    ──► ~40% size reduction                       │
│      │                                                          │
│      ▼                                                          │
│  AES-256-GCM      ──► nonce(12B) + ciphertext (~2.9KB total)   │
│      │                                                          │
│      ▼                                                          │
│  LSB embed        ──► Stego PNG (visually identical)           │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│                        VERIFY FLOW                              │
│                                                                 │
│  Stego PNG + Live face photo                                    │
│      │                                                          │
│      ▼                                                          │
│  LSB decode       ──► raw bytes or None (no credential)        │
│      │                                                          │
│      ▼                                                          │
│  AES-256-GCM      ──► decompress ──► VC JSON dict              │
│      │                                                          │
│      ▼                                                          │
│  Ed25519 verify   ──► valid / invalid                          │
│      │                                                          │
│      ▼                                                          │
│  Expiry check     ──► expired / valid                          │
│      │                                                          │
│      ▼                                                          │
│  FaceNet cosine   ──► score ≥ 0.65 = MATCH                     │
│      │                                                          │
│      ▼                                                          │
│  {verified, identity, checks, reason}                          │
└─────────────────────────────────────────────────────────────────┘
```

---

## 3. Project Structure

```
stego-identity/
│
├── shared/                    # Common utilities (imported by issuer + verifier)
│   ├── __init__.py
│   ├── lsb.py                 # embed_lsb(), decode_lsb()
│   ├── face.py                # extract_embedding(), match_faces()
│   ├── crypto.py              # sign_vc(), verify_sig(), pack_payload(), unpack_payload()
│   ├── vc_builder.py          # build_vc()
│   └── config.py              # Settings from environment variables
│
├── issuer/                    # FastAPI service — issues credentials
│   ├── main.py
│   ├── Dockerfile
│   ├── Procfile
│   └── requirements.txt
│
├── verifier/                  # FastAPI service — verifies credentials
│   ├── main.py
│   ├── Dockerfile
│   ├── Procfile
│   └── requirements.txt
│
├── frontend/                  # Next.js app — issuer portal + verifier UI
│   ├── app/
│   │   ├── issue/page.tsx
│   │   └── verify/page.tsx
│   ├── package.json
│   └── next.config.js
│
├── tests/
│   ├── fixtures/
│   │   ├── test_face.png      # Test selfie (synthetic, not a real person)
│   │   └── wrong_face.png     # Different person for negative test
│   ├── test_lsb.py
│   ├── test_face.py
│   ├── test_crypto.py
│   └── test_e2e.py
│
├── scripts/
│   └── generate_keys.py       # One-time key generation script
│
├── docker-compose.yml
├── .env.example
└── requirements.txt           # Shared base requirements
```

---

## 4. Phase 0 — Environment Setup

### Timeline: Day 1

### 4.1 Python environment

```bash
# Python 3.11 required (3.12 has facenet-pytorch issues)
python3.11 -m venv .venv
source .venv/bin/activate   # Linux/Mac
# .venv\Scripts\activate    # Windows

pip install --upgrade pip
```

### 4.2 requirements.txt (shared base)

```txt
fastapi==0.111.0
uvicorn[standard]==0.29.0
pillow==10.3.0
facenet-pytorch==2.5.3
torch==2.3.0
torchvision==0.18.0
cryptography==42.0.7
numpy==1.26.4
python-multipart==0.0.9
pydantic==2.7.1
pydantic-settings==2.2.1
python-dotenv==1.0.1
opencv-python-headless==4.9.0.80
httpx==0.27.0
pytest==8.2.0
pytest-asyncio==0.23.7
slowapi==0.1.9
sentry-sdk[fastapi]==2.3.1
```

### 4.3 Generate keypair (run once)

```python
# scripts/generate_keys.py
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import (
    Encoding, PrivateFormat, PublicFormat, NoEncryption
)
import os

private_key = Ed25519PrivateKey.generate()
public_key  = private_key.public_key()

priv_bytes = private_key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
pub_bytes  = public_key.public_bytes(Encoding.Raw, PublicFormat.Raw)
aes_key    = os.urandom(32)

print("# Add these to your .env files\n")
print(f"ISSUER_PRIVATE_KEY_HEX={priv_bytes.hex()}   # issuer .env ONLY — keep secret")
print(f"ISSUER_PUBLIC_KEY_HEX={pub_bytes.hex()}    # verifier .env — safe to share")
print(f"AES_KEY_HEX={aes_key.hex()}               # BOTH .env files — keep secret")
print(f"ISSUER_DID=did:key:z6Mk{pub_bytes.hex()[:20]}...")
```

```bash
python scripts/generate_keys.py
# Copy output into .env files — never commit .env to git
```

### 4.4 .env.example

```bash
# Issuer service environment (.env in issuer/)
ISSUER_DID=did:key:z6Mk...
ISSUER_PRIVATE_KEY_HEX=<64-char hex>
AES_KEY_HEX=<64-char hex>
FACE_THRESHOLD=0.65
MAX_IMAGE_MB=10
FRONTEND_URL=http://localhost:3000

# Verifier service environment (.env in verifier/)
ISSUER_DID=did:key:z6Mk...
ISSUER_PUBLIC_KEY_HEX=<64-char hex>
AES_KEY_HEX=<64-char hex>
FACE_THRESHOLD=0.65
MAX_IMAGE_MB=10
FRONTEND_URL=http://localhost:3000
```

### 4.5 shared/config.py

```python
# shared/config.py
from pydantic_settings import BaseSettings
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey, Ed25519PublicKey
)
from cryptography.hazmat.primitives.serialization import (
    Encoding, PrivateFormat, PublicFormat, NoEncryption
)


class Settings(BaseSettings):
    issuer_did: str = "did:key:z6Mk..."
    issuer_private_key_hex: str = ""   # issuer only
    issuer_public_key_hex: str = ""    # verifier only
    aes_key_hex: str = ""
    face_threshold: float = 0.65
    max_image_mb: int = 10
    frontend_url: str = "http://localhost:3000"
    sentry_dsn: str = ""

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()


def get_aes_key() -> bytes:
    return bytes.fromhex(settings.aes_key_hex)


def get_issuer_private_key() -> Ed25519PrivateKey:
    raw = bytes.fromhex(settings.issuer_private_key_hex)
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey as K
    return K.from_private_bytes(raw)


def get_issuer_public_key() -> Ed25519PublicKey:
    raw = bytes.fromhex(settings.issuer_public_key_hex)
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey as K
    from cryptography.hazmat.backends import default_backend
    from cryptography.hazmat.primitives.serialization import load_raw_public_key
    # Use cryptography library to load raw public key
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    import cryptography.hazmat.primitives.serialization as ser
    private_key = Ed25519PrivateKey.from_private_bytes(bytes(32))  # dummy
    # Correct approach:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    pub = default_backend().ed25519_load_public_bytes(raw)
    return pub
```

---

## 5. Phase 1 — LSB Steganography Engine

### Timeline: Days 2–3

### 5.1 shared/lsb.py — Complete implementation

```python
# shared/lsb.py
"""
LSB (Least Significant Bit) steganography engine.

How it works:
  Each pixel has 3 colour channels: R, G, B (each 0-255, 1 byte).
  The LSB of each channel contributes only 1/255 to the colour — invisible.
  We overwrite LSBs with payload bits.

  Capacity: (width * height * 3) // 8 bytes per image.
  A 600x600 PNG → 135,000 bytes capacity.
  Our typical payload: ~3,000 bytes. Fits easily.

Payload format in image:
  [MAGIC 4B][VERSION 1B][LENGTH 4B][PAYLOAD NB]
  MAGIC   = b'VCID'
  VERSION = b'\x01'
  LENGTH  = big-endian uint32 (payload length in bytes)
  PAYLOAD = AES-encrypted, zlib-compressed W3C VC JSON

CRITICAL: Always save output as PNG. JPEG re-encoding corrupts LSBs.
"""

import numpy as np
from PIL import Image

MAGIC   = b'VCID'    # 4-byte magic signature
VERSION = b'\x01'    # 1-byte format version


def capacity_bytes(img: Image.Image) -> int:
    """Return maximum payload capacity in bytes for this image."""
    w, h = img.size
    return (w * h * 3) // 8


def embed_lsb(img: Image.Image, payload: bytes) -> Image.Image:
    """
    Embed payload bytes into image LSBs.
    
    Args:
        img:     PIL Image (any mode, converted to RGB internally)
        payload: Raw bytes to hide (the encrypted VC payload)
    
    Returns:
        New PIL Image with payload hidden in LSBs.
        Visually identical to input.
    
    Raises:
        ValueError: If image is too small to hold the payload.
    """
    arr = np.array(img.convert('RGB'), dtype=np.uint8)
    h, w, _ = arr.shape

    # Build full encoded payload with header
    header = MAGIC + VERSION + len(payload).to_bytes(4, 'big')
    full   = header + payload

    # Capacity check
    max_bytes = (h * w * 3) // 8
    if len(full) > max_bytes:
        min_dim = int((len(full) * 8 / 3) ** 0.5) + 1
        raise ValueError(
            f"Image too small: need {len(full)} bytes, "
            f"have {max_bytes} bytes capacity. "
            f"Use image >= {min_dim}x{min_dim}px."
        )

    # Convert payload to individual bits
    bits = np.unpackbits(np.frombuffer(full, dtype=np.uint8))

    # Embed into flat pixel array (vectorised — fast)
    flat = arr.flatten().astype(np.uint8)
    flat[:len(bits)] = (flat[:len(bits)] & np.uint8(0xFE)) | bits.astype(np.uint8)

    # Reshape and return
    out_arr = flat.reshape(h, w, 3)
    return Image.fromarray(out_arr, 'RGB')


def decode_lsb(img: Image.Image) -> bytes | None:
    """
    Extract hidden payload from image.
    
    Args:
        img: PIL Image to decode
    
    Returns:
        Raw payload bytes if a valid VCID credential is found.
        None if no credential is hidden in this image.
    
    Raises:
        ValueError: If magic found but version is unsupported.
    """
    flat = np.array(img.convert('RGB'), dtype=np.uint8).flatten()

    # Extract first 9 bytes = MAGIC(4) + VERSION(1) + LENGTH(4)
    header_bits  = (flat[:72] & np.uint8(1)).astype(np.uint8)
    header_bytes = np.packbits(header_bits).tobytes()

    # Validate magic
    if header_bytes[:4] != MAGIC:
        return None  # Not a credential image

    # Validate version
    version = header_bytes[4]
    if version != 1:
        raise ValueError(f"Unsupported credential version: {version}")

    # Read declared payload length
    payload_len = int.from_bytes(header_bytes[5:9], 'big')

    # Sanity check (max 500KB)
    if payload_len == 0 or payload_len > 500_000:
        return None

    # Check we have enough pixels
    bits_needed = 72 + payload_len * 8
    if bits_needed > len(flat):
        return None  # Image too small for declared length (corrupted)

    # Extract all bits and decode
    all_bits  = (flat[:bits_needed] & np.uint8(1)).astype(np.uint8)
    all_bytes = np.packbits(all_bits).tobytes()

    return all_bytes[9:9 + payload_len]


def measure_psnr(original: Image.Image, stego: Image.Image) -> float:
    """
    Measure Peak Signal-to-Noise Ratio between original and stego image.
    PSNR > 45 dB means visually indistinguishable.
    """
    orig = np.array(original.convert('RGB'), dtype=np.float64)
    steg = np.array(stego.convert('RGB'),    dtype=np.float64)
    mse  = np.mean((orig - steg) ** 2)
    if mse == 0:
        return float('inf')
    return float(10 * np.log10(255.0 ** 2 / mse))
```

---

## 6. Phase 2 — FaceNet Embedding Engine

### Timeline: Days 4–5

### 6.1 shared/face.py — Complete implementation

```python
# shared/face.py
"""
FaceNet face embedding extraction and matching.

Models used:
  - MTCNN:           Multi-task CNN for face detection + alignment
  - InceptionResnetV1: FaceNet (vggface2 weights) for embedding extraction

Output:
  512-dimensional float16 vector (unit normalised).
  Two photos of the same person: cosine similarity > 0.65.
  Two different people:          cosine similarity < 0.40.

First run downloads ~90MB model weights. Cached after that.
"""

import numpy as np
import torch
import cv2
from PIL import Image
from functools import lru_cache
from facenet_pytorch import MTCNN, InceptionResnetV1


@lru_cache(maxsize=1)
def _get_models() -> tuple:
    """
    Load FaceNet models once at startup. Cached singleton.
    First call downloads weights from internet (~90MB).
    """
    device = 'cuda' if torch.cuda.is_available() else 'cpu'

    mtcnn = MTCNN(
        image_size=160,
        margin=20,
        min_face_size=40,
        thresholds=[0.6, 0.7, 0.7],
        factor=0.709,
        keep_all=False,    # Return only largest/most confident face
        device=device,
        post_process=True  # Normalise output tensor
    )

    facenet = InceptionResnetV1(
        pretrained='vggface2'
    ).eval().to(device)

    print(f"FaceNet loaded on {device}")
    return mtcnn, facenet, device


def check_face_quality(img: Image.Image) -> dict:
    """
    Run quality checks before attempting embedding.
    Returns dict with 'ok' bool and list of 'issues'.
    """
    issues = []
    img_np = np.array(img.convert('RGB'))
    gray   = cv2.cvtColor(img_np, cv2.COLOR_RGB2GRAY)

    # 1. Blur check (Laplacian variance — higher = sharper)
    blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    if blur_score < 80:
        issues.append(
            f"Image too blurry (score {blur_score:.0f}, need >80). "
            "Hold the camera steady and ensure good lighting."
        )

    # 2. Image size check
    w, h = img.size
    if w < 200 or h < 200:
        issues.append(f"Image too small ({w}x{h}px). Minimum 200x200px.")

    # 3. Face detection check
    mtcnn, _, _ = _get_models()
    boxes, probs = mtcnn.detect(img.convert('RGB'))

    if boxes is None or len(boxes) == 0:
        issues.append(
            "No face detected. Ensure face is clearly visible, "
            "well-lit, and facing camera."
        )
    else:
        # Face size check
        box      = boxes[0]
        face_w   = float(box[2] - box[0])
        face_h   = float(box[3] - box[1])
        face_prob = float(probs[0])

        if face_w < 80 or face_h < 80:
            issues.append(
                f"Face too small in image ({face_w:.0f}x{face_h:.0f}px). "
                "Move closer to camera."
            )

        if face_prob < 0.95:
            issues.append(
                f"Face detection confidence low ({face_prob:.2f}). "
                "Ensure face is fully visible and well-lit."
            )

        if len(boxes) > 1:
            issues.append("Multiple faces detected. Use a photo with only one person.")

    return {
        "ok": len(issues) == 0,
        "issues": issues,
        "blur_score": round(blur_score, 1)
    }


def extract_embedding(img: Image.Image) -> list[float]:
    """
    Extract normalised 512-dimensional face embedding.
    
    Args:
        img: PIL Image containing a face
    
    Returns:
        List of 512 float16 values (unit normalised).
        Stored size: 512 * 2 = 1024 bytes.
    
    Raises:
        ValueError: If no face is detected in the image.
    """
    mtcnn, facenet, device = _get_models()

    face_tensor = mtcnn(img.convert('RGB'))

    if face_tensor is None:
        raise ValueError(
            "No face detected. Ensure the face is clearly visible, "
            "well-lit, and at least 80x80 pixels in the image."
        )

    # Extract embedding
    with torch.no_grad():
        embedding = facenet(face_tensor.unsqueeze(0).to(device))

    emb_np = embedding[0].cpu().numpy()

    # Normalise to unit vector (required for cosine similarity)
    norm = np.linalg.norm(emb_np)
    if norm > 0:
        emb_np = emb_np / norm

    # Quantise to float16 to save payload space
    # 512 * float32 = 2048 bytes → 512 * float16 = 1024 bytes
    # Accuracy impact is negligible (< 0.5% similarity difference)
    return [float(np.float16(x)) for x in emb_np]


def cosine_similarity(emb1: list[float], emb2: list[float]) -> float:
    """
    Compute cosine similarity between two face embeddings.
    Both embeddings should be unit-normalised (from extract_embedding).
    Returns value in range [-1, 1]. Higher = more similar.
    """
    a = np.array(emb1, dtype=np.float32)
    b = np.array(emb2, dtype=np.float32)

    # Re-normalise to handle float16 quantisation drift
    a = a / (np.linalg.norm(a) + 1e-10)
    b = b / (np.linalg.norm(b) + 1e-10)

    return float(np.dot(a, b))


def match_faces(
    stored_embedding: list[float],
    live_img: Image.Image,
    threshold: float = 0.65
) -> tuple[bool, float]:
    """
    Compare a stored face embedding against a live face photo.
    
    Args:
        stored_embedding: 512-dim embedding extracted at issuance (from VC)
        live_img:         PIL Image of person currently presenting the credential
        threshold:        Cosine similarity threshold (default 0.65)
    
    Returns:
        Tuple of (is_match: bool, similarity_score: float)
    
    Threshold guidance:
        > 0.80  Very confident match
        > 0.65  Match (recommended production threshold)
        > 0.55  Lenient match (higher false accept rate)
        < 0.40  Definitely different people
    """
    live_embedding = extract_embedding(live_img)
    score          = cosine_similarity(stored_embedding, live_embedding)
    return score >= threshold, round(score, 4)
```

---

## 7. Phase 3 — W3C VC Builder + Crypto Layer

### Timeline: Days 6–8

### 7.1 shared/vc_builder.py

```python
# shared/vc_builder.py
"""
W3C Verifiable Credential builder.

Output: A JSON-LD document conforming to W3C VC Data Model 1.1.
The credentialSubject includes identity claims AND the FaceNet embedding.
A proof block is added by the crypto layer (sign_vc).
"""

from uuid import uuid4
from datetime import datetime, timedelta, timezone


CONTEXT = [
    "https://www.w3.org/2018/credentials/v1",
    "https://schema.stegoidentity.dev/v1"   # Host this JSON-LD context
]


def build_vc(
    holder_did:      str,
    issuer_did:      str,
    name:            str,
    dob:             str,             # ISO date: "1995-06-15"
    id_number:       str,
    nationality:     str = "IN",
    face_embedding:  list[float] = None,
    validity_days:   int = 365
) -> dict:
    """
    Build a W3C Verifiable Credential payload (unsigned).
    
    The face_embedding is stored in credentialSubject.faceEmbedding.vector.
    It is a list of 512 float16 values (~1KB).
    
    Returns:
        VC dict ready to be signed by sign_vc().
    """
    now    = datetime.now(timezone.utc)
    expiry = now + timedelta(days=validity_days)

    vc = {
        "@context": CONTEXT,
        "type": ["VerifiableCredential", "PhotoIdentityCredential"],
        "id": f"urn:uuid:{uuid4()}",
        "issuer": issuer_did,
        "issuanceDate": now.isoformat(),
        "expirationDate": expiry.isoformat(),
        "credentialSubject": {
            "id": holder_did or f"did:selfie:{id_number}",
            "name": name,
            "dateOfBirth": dob,
            "idNumber": id_number,
            "nationality": nationality,
        }
    }

    if face_embedding:
        vc["credentialSubject"]["faceEmbedding"] = {
            "model":     "facenet-vggface2-512d",
            "encoding":  "float16",
            "dimension": 512,
            "vector":    face_embedding   # 512 float16 values
        }

    return vc
```

### 7.2 shared/crypto.py

```python
# shared/crypto.py
"""
Cryptographic operations for the stego identity system.

Pipeline:
  Issue:   build_vc() → sign_vc() → pack_payload() → embed_lsb()
  Verify:  decode_lsb() → unpack_payload() → verify_vc_signature() → check_validity()

Algorithms:
  Signing:     Ed25519 (64-byte signature, fast, compact)
  Compression: zlib level 9 (~40% reduction on JSON)
  Encryption:  AES-256-GCM (authenticated encryption — detects tampering)
"""

import json
import zlib
import os
import base64
from datetime import datetime, timezone

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidSignature


# ─────────────────────────────────────────────────────────────────────────────
# SIGNING
# ─────────────────────────────────────────────────────────────────────────────

def _canonical_json(vc_without_proof: dict) -> bytes:
    """
    Canonical JSON for signing: sorted keys, no whitespace.
    This MUST produce identical bytes on both sign and verify sides.
    """
    return json.dumps(
        vc_without_proof,
        sort_keys=True,
        separators=(',', ':'),
        ensure_ascii=True
    ).encode('utf-8')


def sign_vc(
    vc:          dict,
    private_key: Ed25519PrivateKey,
    issuer_did:  str
) -> dict:
    """
    Add an Ed25519Signature2020 proof block to the VC.
    
    The signature covers the canonical JSON of the VC WITHOUT the proof block.
    Modifying any field in the VC will invalidate the signature.
    
    Returns:
        VC dict with proof block added.
    """
    # Remove existing proof if re-signing
    vc_to_sign = {k: v for k, v in vc.items() if k != 'proof'}

    # Sign canonical form
    payload_bytes = _canonical_json(vc_to_sign)
    signature     = private_key.sign(payload_bytes)

    # Add proof block
    vc['proof'] = {
        "type":               "Ed25519Signature2020",
        "created":            datetime.now(timezone.utc).isoformat(),
        "verificationMethod": f"{issuer_did}#key-1",
        "proofPurpose":       "assertionMethod",
        "proofValue":         base64.urlsafe_b64encode(signature).decode('ascii')
    }

    return vc


def verify_vc_signature(vc: dict, public_key: Ed25519PublicKey) -> bool:
    """
    Verify the Ed25519 proof on a VC.
    
    Returns:
        True if signature is valid. False if invalid or proof missing.
    """
    proof = vc.get('proof')
    if not proof:
        return False

    vc_without_proof = {k: v for k, v in vc.items() if k != 'proof'}
    payload_bytes    = _canonical_json(vc_without_proof)

    try:
        sig = base64.urlsafe_b64decode(proof['proofValue'])
        public_key.verify(sig, payload_bytes)
        return True
    except (InvalidSignature, Exception):
        return False


# ─────────────────────────────────────────────────────────────────────────────
# PACK / UNPACK
# ─────────────────────────────────────────────────────────────────────────────

def pack_payload(vc_signed: dict, aes_key: bytes) -> bytes:
    """
    Serialise → compress → encrypt a signed VC for embedding.
    
    Args:
        vc_signed: VC dict with proof block
        aes_key:   32-byte AES-256 key
    
    Returns:
        nonce(12B) + ciphertext (typically ~2.9KB total)
    
    Raises:
        ValueError: If aes_key is not 32 bytes.
    """
    if len(aes_key) != 32:
        raise ValueError(f"AES key must be 32 bytes, got {len(aes_key)}")

    # 1. Serialise to compact JSON
    raw = json.dumps(
        vc_signed,
        separators=(',', ':'),
        ensure_ascii=True
    ).encode('utf-8')

    # 2. Compress with zlib (best compression)
    compressed = zlib.compress(raw, level=9)

    # 3. AES-256-GCM encrypt (authenticated — any tampering fails decryption)
    nonce      = os.urandom(12)  # 96-bit random nonce
    ciphertext = AESGCM(aes_key).encrypt(nonce, compressed, None)

    return nonce + ciphertext


def unpack_payload(payload: bytes, aes_key: bytes) -> dict:
    """
    Decrypt → decompress → parse a payload extracted from LSBs.
    
    Args:
        payload: Raw bytes from decode_lsb()
        aes_key: 32-byte AES-256 key
    
    Returns:
        VC dict (with proof block).
    
    Raises:
        ValueError: If decryption fails (wrong key or tampered data).
        json.JSONDecodeError: If decompressed data is not valid JSON.
    """
    if len(payload) < 12:
        raise ValueError("Payload too short — corrupted or wrong format")

    nonce, ciphertext = payload[:12], payload[12:]

    try:
        compressed = AESGCM(aes_key).decrypt(nonce, ciphertext, None)
    except Exception:
        raise ValueError(
            "Decryption failed. Either the AES key is wrong "
            "or the payload has been tampered with."
        )

    raw = zlib.decompress(compressed)
    return json.loads(raw.decode('utf-8'))


# ─────────────────────────────────────────────────────────────────────────────
# VALIDITY CHECK
# ─────────────────────────────────────────────────────────────────────────────

async def check_credential_validity(vc: dict) -> dict:
    """
    Check expiry and optionally revocation status.
    
    Returns:
        {"valid": bool, "reason": str}
    """
    now = datetime.now(timezone.utc)

    # Expiry check
    exp_str = vc.get('expirationDate')
    if exp_str:
        try:
            exp = datetime.fromisoformat(exp_str)
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if now > exp:
                days = (now - exp).days
                return {
                    "valid": False,
                    "reason": f"Credential expired {days} day(s) ago"
                }
        except ValueError:
            return {"valid": False, "reason": "Invalid expiration date format"}

    # Issuance date sanity check
    iss_str = vc.get('issuanceDate')
    if iss_str:
        try:
            iss = datetime.fromisoformat(iss_str)
            if iss.tzinfo is None:
                iss = iss.replace(tzinfo=timezone.utc)
            if iss > now + timedelta(minutes=5):  # 5 min tolerance for clock skew
                return {
                    "valid": False,
                    "reason": "Credential issuance date is in the future"
                }
        except ValueError:
            pass

    return {"valid": True, "reason": "ok"}
```

---

## 8. Phase 4 — Issuer FastAPI Service

### Timeline: Days 9–10

### 8.1 issuer/main.py

```python
# issuer/main.py
"""
Issuer Service — issues steganographic identity credentials.

POST /issue   — accepts selfie + identity form data, returns stego-PNG
GET  /health  — health check
GET  /docs    — auto-generated API documentation
"""

import io
import hashlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, UploadFile, Form, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from PIL import Image
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shared.config import settings, get_aes_key, get_issuer_private_key
from shared.face import extract_embedding, check_face_quality
from shared.vc_builder import build_vc
from shared.crypto import sign_vc, pack_payload
from shared.lsb import embed_lsb, capacity_bytes

# ─── Logging ─────────────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("issuer")

# ─── Rate limiter ────────────────────────────────────────────────────────────
limiter = Limiter(key_func=get_remote_address)

# ─── App lifecycle ───────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Warm up FaceNet models at startup (downloads ~90MB first time)."""
    logger.info("Warming up FaceNet models...")
    from shared.face import _get_models
    _get_models()  # Trigger singleton load
    logger.info("FaceNet ready.")
    yield

# ─── App ─────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="StegoIdentity Issuer",
    description="Issues steganographic biometric identity credentials",
    version="1.0.0",
    lifespan=lifespan
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],
    allow_methods=["POST", "GET"],
    allow_headers=["*"],
)

# Pre-load keys
_private_key = get_issuer_private_key()
_aes_key     = get_aes_key()


# ─── Endpoints ───────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok", "service": "issuer"}


@app.post(
    "/issue",
    summary="Issue a steganographic identity credential",
    response_description="PNG image with W3C VC hidden in pixel LSBs"
)
@limiter.limit("5/minute")
async def issue_credential(
    request:     Request,              # Required by slowapi
    selfie:      UploadFile = File(..., description="PNG selfie, min 400x400"),
    name:        str        = Form(..., description="Full legal name"),
    dob:         str        = Form(..., description="Date of birth (YYYY-MM-DD)"),
    id_number:   str        = Form(..., description="Government ID number"),
    nationality: str        = Form(default="IN"),
    holder_did:  str        = Form(default="", description="W3C DID (optional)"),
    validity_days: int      = Form(default=365, ge=1, le=3650)
):
    # ── 1. Validate upload ────────────────────────────────────────────────────
    if selfie.content_type not in ('image/png', 'application/octet-stream'):
        raise HTTPException(
            status_code=400,
            detail="Only PNG images are accepted. JPEG is not supported."
        )

    raw_bytes = await selfie.read()

    if len(raw_bytes) > settings.max_image_mb * 1024 * 1024:
        raise HTTPException(
            status_code=400,
            detail=f"Image must be smaller than {settings.max_image_mb}MB"
        )

    try:
        img = Image.open(io.BytesIO(raw_bytes))
    except Exception:
        raise HTTPException(status_code=400, detail="Cannot open image file")

    if img.format != 'PNG':
        raise HTTPException(
            status_code=400,
            detail=f"Image must be PNG format, got {img.format}"
        )

    if img.width < 400 or img.height < 400:
        raise HTTPException(
            status_code=422,
            detail=f"Image too small ({img.width}x{img.height}px). Minimum 400x400."
        )

    # ── 2. Face quality check ─────────────────────────────────────────────────
    quality = check_face_quality(img)
    if not quality['ok']:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Face quality check failed",
                "issues": quality['issues']
            }
        )

    # ── 3. Extract face embedding ─────────────────────────────────────────────
    try:
        embedding = extract_embedding(img)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    # ── 4. Build W3C VC ───────────────────────────────────────────────────────
    vc = build_vc(
        holder_did=holder_did or f"did:selfie:{hashlib.sha256(id_number.encode()).hexdigest()[:16]}",
        issuer_did=settings.issuer_did,
        name=name.strip(),
        dob=dob,
        id_number=id_number.strip().upper(),
        nationality=nationality.upper(),
        face_embedding=embedding,
        validity_days=validity_days
    )

    # ── 5. Sign VC ────────────────────────────────────────────────────────────
    signed_vc = sign_vc(vc, _private_key, settings.issuer_did)

    # ── 6. Pack payload ───────────────────────────────────────────────────────
    try:
        payload = pack_payload(signed_vc, _aes_key)
    except Exception as e:
        logger.error(f"Pack payload failed: {e}")
        raise HTTPException(status_code=500, detail="Internal error packing credential")

    # ── 7. Capacity check ─────────────────────────────────────────────────────
    cap = capacity_bytes(img)
    if len(payload) + 9 > cap:
        raise HTTPException(
            status_code=422,
            detail=f"Image too small for payload. Use image >= 600x600px."
        )

    # ── 8. Embed into image ───────────────────────────────────────────────────
    try:
        stego_img = embed_lsb(img, payload)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    # ── 9. Return PNG ─────────────────────────────────────────────────────────
    buf = io.BytesIO()
    stego_img.save(buf, format='PNG', optimize=False)
    buf.seek(0)

    safe_name = "".join(c for c in id_number if c.isalnum())
    filename  = f"credential_{safe_name}.png"

    logger.info(
        f"Credential issued: name={name!r} id={id_number!r} "
        f"payload={len(payload)}B img={img.width}x{img.height}"
    )

    return StreamingResponse(
        buf,
        media_type='image/png',
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )
```

---

## 9. Phase 5 — Verifier FastAPI Service

### Timeline: Day 11

### 9.1 verifier/main.py

```python
# verifier/main.py
"""
Verifier Service — verifies steganographic identity credentials.

POST /verify  — accepts stego-PNG + live face photo, returns verification result
POST /check   — decode and inspect credential without face matching
GET  /health  — health check
"""

import io
import hashlib
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, File, UploadFile, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from PIL import Image

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shared.config import settings, get_aes_key, get_issuer_public_key
from shared.lsb import decode_lsb
from shared.crypto import unpack_payload, verify_vc_signature, check_credential_validity
from shared.face import match_faces

logging.basicConfig(level=logging.INFO)
logger      = logging.getLogger("verifier")
audit_log   = logging.getLogger("audit")
limiter     = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Warming up FaceNet models...")
    from shared.face import _get_models
    _get_models()
    logger.info("FaceNet ready.")
    yield


app = FastAPI(
    title="StegoIdentity Verifier",
    version="1.0.0",
    lifespan=lifespan
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],
    allow_methods=["POST", "GET"],
    allow_headers=["*"]
)

_public_key = get_issuer_public_key()
_aes_key    = get_aes_key()


@app.get("/health")
def health():
    return {"status": "ok", "service": "verifier"}


@app.post("/verify", summary="Verify a steganographic identity credential")
@limiter.limit("20/minute")
async def verify_credential(
    request:          Request,
    credential_image: UploadFile = File(..., description="PNG stego-image"),
    live_face:        UploadFile = File(..., description="Live face photo of presenter")
):
    """
    Run all 4 verification checks on a stego-image credential.
    
    Returns a structured result:
    {
        "verified": bool,
        "checks": {
            "lsb_decode": bool,
            "decrypt": bool,
            "signature": bool,
            "expiry": bool,
            "face_match": bool,
            "face_score": float
        },
        "identity": {name, dob, id, nationality, face_score, issued_by, expires} | null,
        "reason": str | null
    }
    """
    result = {
        "verified": False,
        "checks":   {},
        "identity": None,
        "reason":   None
    }

    # Load images
    try:
        cred_img = Image.open(io.BytesIO(await credential_image.read())).convert('RGB')
        live_img = Image.open(io.BytesIO(await live_face.read())).convert('RGB')
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Cannot open image: {e}")

    # Image hash for audit log (not the image itself)
    img_hash = hashlib.sha256(await credential_image.read()).hexdigest()[:16] \
               if False else "n/a"  # Already read above

    # ── CHECK 1: LSB decode ───────────────────────────────────────────────────
    try:
        raw = decode_lsb(cred_img)
    except ValueError as e:
        result["reason"] = f"LSB decode error: {e}"
        result["checks"]["lsb_decode"] = False
        return result

    if raw is None:
        result["reason"] = "No credential found in this image"
        result["checks"]["lsb_decode"] = False
        _audit(result, request)
        return result

    result["checks"]["lsb_decode"] = True

    # ── CHECK 2: Decrypt ──────────────────────────────────────────────────────
    try:
        vc = unpack_payload(raw, _aes_key)
        result["checks"]["decrypt"] = True
    except (ValueError, Exception) as e:
        result["reason"] = f"Decryption failed — {e}"
        result["checks"]["decrypt"] = False
        _audit(result, request)
        return result

    # ── CHECK 3: Ed25519 signature ────────────────────────────────────────────
    sig_valid = verify_vc_signature(vc, _public_key)
    result["checks"]["signature"] = sig_valid

    if not sig_valid:
        result["reason"] = "Credential signature invalid — possible forgery or wrong issuer"
        _audit(result, request)
        return result

    # ── CHECK 3b: Expiry ──────────────────────────────────────────────────────
    validity = await check_credential_validity(vc)
    result["checks"]["expiry"] = validity["valid"]

    if not validity["valid"]:
        result["reason"] = validity["reason"]
        _audit(result, request)
        return result

    # ── CHECK 4: Face match ───────────────────────────────────────────────────
    subj = vc.get("credentialSubject", {})
    face_data = subj.get("faceEmbedding")

    if not face_data or not face_data.get("vector"):
        result["reason"] = "Credential does not contain a face embedding"
        result["checks"]["face_match"] = False
        _audit(result, request)
        return result

    try:
        is_match, score = match_faces(
            stored_embedding=face_data["vector"],
            live_img=live_img,
            threshold=settings.face_threshold
        )
    except ValueError as e:
        result["reason"] = f"Face detection failed on live photo: {e}"
        result["checks"]["face_match"] = False
        _audit(result, request)
        return result

    result["checks"]["face_match"] = is_match
    result["checks"]["face_score"] = score

    if not is_match:
        result["reason"] = (
            f"Face does not match credential holder "
            f"(score: {score}, threshold: {settings.face_threshold})"
        )
        _audit(result, request)
        return result

    # ── ALL CHECKS PASSED ─────────────────────────────────────────────────────
    result["verified"] = True
    result["identity"] = {
        "name":        subj.get("name"),
        "dob":         subj.get("dateOfBirth"),
        "id":          subj.get("idNumber"),
        "nationality": subj.get("nationality"),
        "face_score":  score,
        "issued_by":   vc.get("issuer"),
        "expires":     vc.get("expirationDate", "")[:10]
    }

    _audit(result, request)
    return result


@app.post("/check", summary="Decode credential without face matching")
async def check_credential(
    credential_image: UploadFile = File(...)
):
    """Decode and inspect a credential without requiring a live face photo."""
    img = Image.open(io.BytesIO(await credential_image.read())).convert('RGB')
    raw = decode_lsb(img)

    if raw is None:
        return {"has_credential": False}

    try:
        vc          = unpack_payload(raw, _aes_key)
        sig_valid   = verify_vc_signature(vc, _public_key)
        validity    = await check_credential_validity(vc)
        subj        = vc.get("credentialSubject", {})
        return {
            "has_credential":   True,
            "signature_valid":  sig_valid,
            "expired":          not validity["valid"],
            "expiry_reason":    validity.get("reason"),
            "name":             subj.get("name"),
            "dob":              subj.get("dateOfBirth"),
            "id_number":        subj.get("idNumber"),
            "issued_by":        vc.get("issuer"),
            "issued_at":        vc.get("issuanceDate", "")[:10],
            "expires":          vc.get("expirationDate", "")[:10],
            "has_face_embed":   bool(subj.get("faceEmbedding"))
        }
    except Exception as e:
        return {"has_credential": True, "error": str(e)}


def _audit(result: dict, request: Request):
    """Log verification attempt without biometric data."""
    audit_log.info({
        "event":      "verification",
        "verified":   result["verified"],
        "reason":     result.get("reason"),
        "face_score": result.get("checks", {}).get("face_score"),
        "client_ip":  request.client.host if request.client else "unknown",
        "timestamp":  datetime.now(timezone.utc).isoformat()
    })
```

---

## 10. Phase 6 — Next.js Frontend

### Timeline: Days 12–15

### 10.1 Setup

```bash
cd frontend
npx create-next-app@latest . --typescript --tailwind --app --no-src-dir
npm install react-webcam
```

### 10.2 frontend/app/issue/page.tsx

```tsx
'use client'
import { useState, useRef } from 'react'
import Webcam from 'react-webcam'

export default function IssuePage() {
  const webcamRef = useRef<Webcam>(null)
  const [selfie, setSelfie] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState(false)

  const capture = () => {
    const img = webcamRef.current?.getScreenshot()
    if (img) setSelfie(img)
  }

  const handleIssue = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    if (!selfie) return

    setLoading(true)
    setError(null)

    try {
      const formEl = e.currentTarget
      const data   = new FormData(formEl)

      // Convert base64 selfie → PNG Blob
      const selfieResp = await fetch(selfie)
      const selfieBlob = await selfieResp.blob()
      data.append('selfie', selfieBlob, 'selfie.png')

      const resp = await fetch(
        `${process.env.NEXT_PUBLIC_ISSUER_URL}/issue`,
        { method: 'POST', body: data }
      )

      if (!resp.ok) {
        const err = await resp.json()
        setError(typeof err.detail === 'string'
          ? err.detail
          : JSON.stringify(err.detail))
        return
      }

      // Download the stego-PNG
      const blob     = await resp.blob()
      const url      = URL.createObjectURL(blob)
      const anchor   = document.createElement('a')
      anchor.href     = url
      anchor.download = 'my-identity-credential.png'
      anchor.click()
      URL.revokeObjectURL(url)

      setSuccess(true)

    } catch (err) {
      setError(`Network error: ${err}`)
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="max-w-lg mx-auto p-6">
      <h1 className="text-xl font-medium mb-2">Issue identity credential</h1>
      <p className="text-sm text-gray-500 mb-6">
        Take a clear selfie and fill in your details. You will receive a PNG
        image that acts as your verifiable identity credential.
      </p>

      {/* Camera / Preview */}
      {!selfie ? (
        <div className="mb-4">
          <Webcam
            ref={webcamRef}
            screenshotFormat="image/png"
            videoConstraints={{ facingMode: 'user', width: 640, height: 640 }}
            className="rounded-xl w-full border"
          />
          <button
            type="button"
            onClick={capture}
            className="mt-3 w-full border rounded-xl py-2.5 text-sm font-medium"
          >
            Take selfie
          </button>
        </div>
      ) : (
        <div className="mb-4">
          <img src={selfie} className="rounded-xl w-full border" alt="Selfie" />
          <button
            type="button"
            onClick={() => setSelfie(null)}
            className="mt-2 w-full border rounded-xl py-2 text-sm text-gray-500"
          >
            Retake
          </button>
        </div>
      )}

      {/* Identity Form */}
      <form onSubmit={handleIssue} className="space-y-3">
        <input
          name="name"
          placeholder="Full legal name"
          required
          className="w-full border rounded-xl px-4 py-2.5 text-sm"
        />
        <input
          name="dob"
          type="date"
          required
          className="w-full border rounded-xl px-4 py-2.5 text-sm"
        />
        <input
          name="id_number"
          placeholder="Government ID number (Aadhaar / Passport / etc.)"
          required
          className="w-full border rounded-xl px-4 py-2.5 text-sm"
        />
        <select
          name="nationality"
          className="w-full border rounded-xl px-4 py-2.5 text-sm"
        >
          <option value="IN">India</option>
          <option value="GB">United Kingdom</option>
          <option value="US">United States</option>
        </select>

        <button
          type="submit"
          disabled={!selfie || loading}
          className="w-full bg-black text-white rounded-xl py-3 text-sm font-medium
                     disabled:opacity-40 disabled:cursor-not-allowed"
        >
          {loading ? 'Issuing credential...' : 'Issue credential'}
        </button>
      </form>

      {error   && <p className="mt-4 text-sm text-red-600 bg-red-50 rounded-xl p-3">{error}</p>}
      {success && (
        <p className="mt-4 text-sm text-green-700 bg-green-50 rounded-xl p-3">
          Credential issued and downloaded. Save the PNG — it is your identity credential.
        </p>
      )}
    </main>
  )
}
```

### 10.3 frontend/app/verify/page.tsx

```tsx
'use client'
import { useState } from 'react'

interface VerifyResult {
  verified:  boolean
  reason?:   string
  identity?: {
    name:        string
    dob:         string
    id:          string
    nationality: string
    face_score:  number
    issued_by:   string
    expires:     string
  }
  checks: {
    lsb_decode?:  boolean
    decrypt?:     boolean
    signature?:   boolean
    expiry?:      boolean
    face_match?:  boolean
    face_score?:  number
  }
}

export default function VerifyPage() {
  const [credFile, setCredFile]   = useState<File | null>(null)
  const [liveFile, setLiveFile]   = useState<File | null>(null)
  const [result,   setResult]     = useState<VerifyResult | null>(null)
  const [loading,  setLoading]    = useState(false)
  const [error,    setError]      = useState<string | null>(null)

  const verify = async () => {
    if (!credFile || !liveFile) return
    setLoading(true)
    setError(null)
    setResult(null)

    try {
      const form = new FormData()
      form.append('credential_image', credFile)
      form.append('live_face', liveFile)

      const resp = await fetch(
        `${process.env.NEXT_PUBLIC_VERIFIER_URL}/verify`,
        { method: 'POST', body: form }
      )

      if (!resp.ok) {
        setError(`Server error: ${resp.status}`)
        return
      }

      setResult(await resp.json())
    } catch (err) {
      setError(`Network error: ${err}`)
    } finally {
      setLoading(false)
    }
  }

  const CheckRow = ({ label, value }: { label: string; value?: boolean }) => (
    <div className="flex justify-between text-xs py-1 border-b border-gray-100 last:border-0">
      <span className="text-gray-500">{label}</span>
      <span className={value ? 'text-green-600' : value === false ? 'text-red-500' : 'text-gray-300'}>
        {value === true ? 'PASS' : value === false ? 'FAIL' : '—'}
      </span>
    </div>
  )

  return (
    <main className="max-w-sm mx-auto p-5">
      <h1 className="text-xl font-medium mb-2">Verify credential</h1>
      <p className="text-sm text-gray-500 mb-5">
        Upload the credential PNG and a live photo of the person presenting it.
      </p>

      <label className="block mb-3">
        <span className="text-xs text-gray-500 block mb-1">
          Credential image (PNG selfie with embedded credential)
        </span>
        <input
          type="file"
          accept="image/png"
          onChange={e => setCredFile(e.target.files?.[0] || null)}
          className="w-full text-sm border rounded-xl p-2.5"
        />
      </label>

      <label className="block mb-5">
        <span className="text-xs text-gray-500 block mb-1">
          Live face photo of the person presenting
        </span>
        <input
          type="file"
          accept="image/*"
          capture="user"           /* Opens front camera on mobile */
          onChange={e => setLiveFile(e.target.files?.[0] || null)}
          className="w-full text-sm border rounded-xl p-2.5"
        />
      </label>

      <button
        onClick={verify}
        disabled={!credFile || !liveFile || loading}
        className="w-full bg-black text-white rounded-xl py-3 text-sm font-medium
                   mb-5 disabled:opacity-40 disabled:cursor-not-allowed"
      >
        {loading ? 'Verifying...' : 'Verify identity'}
      </button>

      {error && (
        <p className="text-sm text-red-600 bg-red-50 rounded-xl p-3 mb-4">{error}</p>
      )}

      {result && (
        <div className={`rounded-xl border p-4 ${
          result.verified
            ? 'border-green-200 bg-green-50'
            : 'border-red-200 bg-red-50'
        }`}>
          <p className={`text-base font-medium mb-3 ${
            result.verified ? 'text-green-800' : 'text-red-700'
          }`}>
            {result.verified ? 'IDENTITY VERIFIED' : 'VERIFICATION FAILED'}
          </p>

          {result.verified && result.identity && (
            <div className="text-xs space-y-1 text-gray-700 mb-3">
              <p><span className="text-gray-400">Name</span>  {result.identity.name}</p>
              <p><span className="text-gray-400">DOB</span>   {result.identity.dob}</p>
              <p><span className="text-gray-400">ID</span>    {result.identity.id}</p>
              <p><span className="text-gray-400">Country</span> {result.identity.nationality}</p>
              <p><span className="text-gray-400">Score</span> {result.identity.face_score}</p>
              <p><span className="text-gray-400">Expires</span> {result.identity.expires}</p>
            </div>
          )}

          {!result.verified && result.reason && (
            <p className="text-xs text-red-700 mb-3">{result.reason}</p>
          )}

          {/* Checks breakdown */}
          <div className="bg-white rounded-lg p-3 border border-gray-100">
            <p className="text-xs font-medium text-gray-500 mb-2">Verification checks</p>
            <CheckRow label="Credential found in image" value={result.checks.lsb_decode} />
            <CheckRow label="Decryption successful"     value={result.checks.decrypt} />
            <CheckRow label="Signature valid"           value={result.checks.signature} />
            <CheckRow label="Not expired"               value={result.checks.expiry} />
            <CheckRow label="Face match"                value={result.checks.face_match} />
            {result.checks.face_score !== undefined && (
              <div className="flex justify-between text-xs py-1">
                <span className="text-gray-400">Face similarity score</span>
                <span className="font-mono">{result.checks.face_score.toFixed(4)}</span>
              </div>
            )}
          </div>
        </div>
      )}
    </main>
  )
}
```

### 10.4 frontend/.env.local

```bash
NEXT_PUBLIC_ISSUER_URL=http://localhost:8001
NEXT_PUBLIC_VERIFIER_URL=http://localhost:8002
```

---

## 11. Phase 7 — Docker + Deployment

### Timeline: Days 16–17

### 11.1 issuer/Dockerfile

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# System dependencies for OpenCV
RUN apt-get update && apt-get install -y \
    libglib2.0-0 libsm6 libxext6 libxrender-dev libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
COPY ../shared ./shared

EXPOSE 8001

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001", "--workers", "2"]
```

### 11.2 docker-compose.yml

```yaml
version: '3.9'

services:
  issuer:
    build:
      context: .
      dockerfile: issuer/Dockerfile
    ports:
      - "8001:8001"
    env_file:
      - issuer/.env
    volumes:
      - ./shared:/app/shared
    restart: on-failure
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8001/health"]
      interval: 30s
      timeout: 10s
      retries: 3

  verifier:
    build:
      context: .
      dockerfile: verifier/Dockerfile
    ports:
      - "8002:8002"
    env_file:
      - verifier/.env
    volumes:
      - ./shared:/app/shared
    restart: on-failure
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8002/health"]
      interval: 30s
      timeout: 10s
      retries: 3

  frontend:
    build:
      context: ./frontend
    ports:
      - "3000:3000"
    environment:
      - NEXT_PUBLIC_ISSUER_URL=http://localhost:8001
      - NEXT_PUBLIC_VERIFIER_URL=http://localhost:8002
    depends_on:
      - issuer
      - verifier
```

```bash
# Start everything
docker-compose up --build

# Rebuild after code changes
docker-compose up --build --force-recreate
```

### 11.3 Railway deployment (production)

```bash
# issuer/Procfile
web: uvicorn main:app --host 0.0.0.0 --port $PORT --workers 2

# Railway environment variables (set in dashboard):
# ISSUER_DID
# ISSUER_PRIVATE_KEY_HEX   (issuer service only)
# AES_KEY_HEX
# FACE_THRESHOLD=0.65
# MAX_IMAGE_MB=10
# FRONTEND_URL=https://your-app.vercel.app

# Railway settings:
# Memory: 512MB minimum (PyTorch needs it)
# Build:  NIXPACKS (auto-detected)
# Health: /health endpoint
```

---

## 12. Phase 8 — Testing

### Timeline: Days 18–19

### 12.1 tests/test_lsb.py

```python
import pytest
import numpy as np
from PIL import Image
from shared.lsb import embed_lsb, decode_lsb, measure_psnr, capacity_bytes


def make_img(w=512, h=512) -> Image.Image:
    arr = np.random.randint(0, 255, (h, w, 3), dtype=np.uint8)
    return Image.fromarray(arr, 'RGB')


def test_round_trip_small():
    img     = make_img()
    payload = b"Hello steganography!"
    stego   = embed_lsb(img, payload)
    assert decode_lsb(stego) == payload


def test_round_trip_large():
    img     = make_img(800, 800)
    payload = bytes(range(256)) * 50   # 12.8KB
    stego   = embed_lsb(img, payload)
    assert decode_lsb(stego) == payload


def test_psnr_above_threshold():
    img   = make_img()
    stego = embed_lsb(img, b"test payload for psnr check")
    psnr  = measure_psnr(img, stego)
    assert psnr > 45.0, f"PSNR too low: {psnr:.1f}dB"


def test_non_credential_returns_none():
    img = make_img()
    assert decode_lsb(img) is None


def test_capacity_check():
    img = make_img(100, 100)    # 100x100 = 3750 bytes capacity
    cap = capacity_bytes(img)
    assert cap == (100 * 100 * 3) // 8

    big_payload = bytes(cap + 1)
    with pytest.raises(ValueError, match="too small"):
        embed_lsb(img, big_payload)


def test_binary_data_preserved():
    img     = make_img()
    payload = bytes(range(256))   # All possible byte values
    stego   = embed_lsb(img, payload)
    assert decode_lsb(stego) == payload
```

### 12.2 tests/test_crypto.py

```python
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import os
from shared.crypto import sign_vc, verify_vc_signature, pack_payload, unpack_payload
from shared.vc_builder import build_vc


def make_keypair():
    priv = Ed25519PrivateKey.generate()
    pub  = priv.public_key()
    return priv, pub


def make_test_vc():
    return build_vc(
        holder_did="did:test:abc",
        issuer_did="did:test:issuer",
        name="Test User",
        dob="1990-01-01",
        id_number="TEST123",
        face_embedding=[0.1] * 512
    )


def test_sign_and_verify():
    priv, pub = make_keypair()
    vc        = make_test_vc()
    signed    = sign_vc(vc, priv, "did:test:issuer")
    assert "proof" in signed
    assert verify_vc_signature(signed, pub) is True


def test_tampered_vc_fails():
    priv, pub = make_keypair()
    vc        = make_test_vc()
    signed    = sign_vc(vc, priv, "did:test:issuer")
    signed["credentialSubject"]["name"] = "Hacker"
    assert verify_vc_signature(signed, pub) is False


def test_pack_unpack_roundtrip():
    priv, pub = make_keypair()
    aes_key   = os.urandom(32)
    vc        = sign_vc(make_test_vc(), priv, "did:test:issuer")
    payload   = pack_payload(vc, aes_key)
    recovered = unpack_payload(payload, aes_key)
    assert recovered["credentialSubject"]["name"] == "Test User"


def test_wrong_key_fails():
    priv, _   = make_keypair()
    aes_key   = os.urandom(32)
    wrong_key = os.urandom(32)
    vc        = sign_vc(make_test_vc(), priv, "did:test:issuer")
    payload   = pack_payload(vc, aes_key)
    with pytest.raises(ValueError, match="Decryption failed"):
        unpack_payload(payload, wrong_key)


def test_payload_size_is_reasonable():
    priv, _  = make_keypair()
    aes_key  = os.urandom(32)
    vc       = sign_vc(make_test_vc(), priv, "did:test:issuer")
    payload  = pack_payload(vc, aes_key)
    # Payload should be less than 8KB for any reasonable VC
    assert len(payload) < 8192, f"Payload too large: {len(payload)} bytes"
```

### 12.3 tests/test_e2e.py

```python
"""
End-to-end test: issue a credential → verify with correct face → verify with wrong face.
Requires both services running (docker-compose up or locally).
"""

import pytest
import httpx
from pathlib import Path

ISSUER_URL   = "http://localhost:8001"
VERIFIER_URL = "http://localhost:8002"
TEST_FACE    = Path("tests/fixtures/test_face.png")
WRONG_FACE   = Path("tests/fixtures/wrong_face.png")

pytestmark = pytest.mark.skipif(
    not TEST_FACE.exists(),
    reason="Test fixture images not found"
)


@pytest.mark.asyncio
async def test_full_pipeline_pass():
    """Issue a credential then verify with matching face — should PASS."""
    async with httpx.AsyncClient(timeout=60.0) as client:

        # Issue
        with open(TEST_FACE, 'rb') as f:
            resp = await client.post(
                f"{ISSUER_URL}/issue",
                data={
                    "name":        "Test User",
                    "dob":         "1990-06-15",
                    "id_number":   "E2E123456",
                    "nationality": "IN"
                },
                files={"selfie": ("selfie.png", f, "image/png")}
            )

        assert resp.status_code == 200, f"Issue failed: {resp.text}"
        assert resp.headers['content-type'] == 'image/png'

        stego_bytes = resp.content
        print(f"Stego image size: {len(stego_bytes):,} bytes")

        # Verify with same face
        resp2 = await client.post(
            f"{VERIFIER_URL}/verify",
            files={
                "credential_image": ("cred.png",  stego_bytes,        "image/png"),
                "live_face":        ("live.png",  open(TEST_FACE,'rb'), "image/png")
            }
        )

        assert resp2.status_code == 200
        r = resp2.json()
        assert r["verified"]                          is True,    f"Should be verified: {r}"
        assert r["identity"]["name"]                  == "Test User"
        assert r["checks"]["lsb_decode"]              is True
        assert r["checks"]["decrypt"]                 is True
        assert r["checks"]["signature"]               is True
        assert r["checks"]["expiry"]                  is True
        assert r["checks"]["face_match"]              is True
        assert r["checks"]["face_score"]              >= 0.65
        print(f"Face score (same person): {r['checks']['face_score']}")


@pytest.mark.asyncio
async def test_wrong_face_rejected():
    """Issue a credential then verify with wrong face — should FAIL."""
    async with httpx.AsyncClient(timeout=60.0) as client:

        # Issue
        with open(TEST_FACE, 'rb') as f:
            resp = await client.post(
                f"{ISSUER_URL}/issue",
                data={"name": "Test User", "dob": "1990-06-15",
                      "id_number": "E2E654321"},
                files={"selfie": ("selfie.png", f, "image/png")}
            )

        stego_bytes = resp.content

        # Verify with WRONG face
        resp2 = await client.post(
            f"{VERIFIER_URL}/verify",
            files={
                "credential_image": ("cred.png",  stego_bytes,          "image/png"),
                "live_face":        ("wrong.png", open(WRONG_FACE,'rb'), "image/png")
            }
        )

        r = resp2.json()
        assert r["verified"] is False
        assert r["checks"]["face_match"] is False
        print(f"Face score (wrong person): {r['checks']['face_score']}")


@pytest.mark.asyncio
async def test_plain_image_rejected():
    """A plain image with no credential should be rejected cleanly."""
    import io, numpy as np
    from PIL import Image

    arr   = np.random.randint(0, 255, (400, 400, 3), dtype=np.uint8)
    img   = Image.fromarray(arr, 'RGB')
    buf   = io.BytesIO()
    img.save(buf, 'PNG')
    buf.seek(0)

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            f"{VERIFIER_URL}/check",
            files={"credential_image": ("noise.png", buf, "image/png")}
        )

    assert resp.json()["has_credential"] is False


# Run: pytest tests/test_e2e.py -v -s
```

---

## 13. Security Hardening

### 13.1 FastAPI security additions

```python
# Add to both issuer/main.py and verifier/main.py

import sentry_sdk
from fastapi import Request
from fastapi.responses import JSONResponse

# Error tracking
if settings.sentry_dsn:
    sentry_sdk.init(dsn=settings.sentry_dsn, traces_sample_rate=0.1)

# Global exception handler
@app.exception_handler(Exception)
async def global_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled error: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"}
    )

# File type validation helper
def validate_png(upload: UploadFile) -> None:
    if upload.content_type not in ('image/png', 'application/octet-stream'):
        raise HTTPException(400, "Only PNG images accepted")
    # Read first 8 bytes to check PNG signature
    # PNG magic bytes: 89 50 4E 47 0D 0A 1A 0A
    # (Do this after reading the full file)
```

### 13.2 Security checklist

```
[ ] Never commit .env files to git
[ ] Add .env and .env.* to .gitignore
[ ] AES key and private key backed up securely (not just in .env)
[ ] Rate limiting on /issue (5/minute) and /verify (20/minute)
[ ] CORS restricted to your frontend URL only
[ ] PNG format validated (magic bytes check, not just content-type)
[ ] File size limit enforced (default 10MB)
[ ] Face threshold configurable via environment (default 0.65)
[ ] All verification attempts logged to audit log (no biometric data)
[ ] Sentry configured for production error alerting
[ ] HTTPS enforced (provided by Railway/Vercel)
[ ] Credential expiry enforced on every verification
[ ] No sensitive data in HTTP responses (no private keys, no raw embeddings)
[ ] Test with diverse face photos to check for bias in threshold
```

### 13.3 Legal & compliance note

```
This system handles biometric data (face embeddings).

India:  Digital Personal Data Protection Act 2023 (DPDP)
        — Face embeddings are "personal data"
        — Consent required before collection
        — Data Principal rights must be supported

EU/UK:  GDPR Article 9 — biometric data is "special category"
        — Explicit consent required
        — Data Protection Impact Assessment (DPIA) recommended
        — Right to erasure must be supported

Before production launch:
  1. Consult a data protection lawyer
  2. Write a clear privacy policy
  3. Implement consent flows in the frontend
  4. Implement credential revocation
  5. Implement right-to-erasure (delete all issued credentials for a person)
```

---

## 14. Key Decisions & Constraints

| Decision | Choice | Reason |
|----------|--------|--------|
| Steganography method | LSB (Least Significant Bit) | Simple, sufficient capacity, proven |
| Image format | PNG only | JPEG lossy compression destroys LSBs |
| Face model | FaceNet vggface2 | Well-tested, good accuracy, open weights |
| Embedding size | 512 × float16 = 1KB | Balance of accuracy vs payload size |
| Signature | Ed25519 | Fast, small (64B sig), widely supported |
| Encryption | AES-256-GCM | Authenticated — detects tampering |
| Compression | zlib level 9 | ~40% size reduction on VC JSON |
| Face threshold | 0.65 | Starting point — calibrate with real users |
| VC standard | W3C VC Data Model 1.1 | Interoperable, auditable, standardised |
| Backend framework | FastAPI | Async, auto-docs, Python ecosystem |
| Frontend | Next.js 14 (App Router) | Your existing stack |

---

## 15. Environment Variables Reference

### issuer/.env

```bash
ISSUER_DID=did:key:z6Mk...                # Your issuer DID
ISSUER_PRIVATE_KEY_HEX=<64-char-hex>       # Ed25519 private key — KEEP SECRET
AES_KEY_HEX=<64-char-hex>                  # AES-256 key — KEEP SECRET
FACE_THRESHOLD=0.65                         # Cosine similarity threshold
MAX_IMAGE_MB=10                             # Max upload size
FRONTEND_URL=http://localhost:3000          # CORS allowed origin
SENTRY_DSN=https://...                      # Optional error tracking
```

### verifier/.env

```bash
ISSUER_DID=did:key:z6Mk...                # Same issuer DID as above
ISSUER_PUBLIC_KEY_HEX=<64-char-hex>        # Ed25519 public key — safe to share
AES_KEY_HEX=<64-char-hex>                  # Same AES key as issuer — KEEP SECRET
FACE_THRESHOLD=0.65
MAX_IMAGE_MB=10
FRONTEND_URL=http://localhost:3000
SENTRY_DSN=https://...
```

### frontend/.env.local

```bash
NEXT_PUBLIC_ISSUER_URL=http://localhost:8001
NEXT_PUBLIC_VERIFIER_URL=http://localhost:8002
```

---

## 16. API Reference

### Issuer Service (port 8001)

#### POST /issue

Issue a steganographic identity credential.

**Request:** `multipart/form-data`

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| selfie | file (PNG) | Yes | Selfie photo, min 400×400px |
| name | string | Yes | Full legal name |
| dob | string | Yes | Date of birth (YYYY-MM-DD) |
| id_number | string | Yes | Government ID number |
| nationality | string | No | ISO 2-letter country code (default: IN) |
| holder_did | string | No | W3C DID for the holder |
| validity_days | int | No | Credential validity in days (default: 365) |

**Response:** `image/png` — The stego-image as a file download

**Error responses:**
- `400` — Not PNG, file too large, image too small
- `422` — Face quality check failed, no face detected
- `429` — Rate limit exceeded (5/minute)
- `500` — Internal error

#### GET /health

```json
{"status": "ok", "service": "issuer"}
```

---

### Verifier Service (port 8002)

#### POST /verify

Verify a steganographic identity credential.

**Request:** `multipart/form-data`

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| credential_image | file (PNG) | Yes | The stego-image credential |
| live_face | file (image) | Yes | Live photo of person presenting |

**Response:** `application/json`

```json
{
  "verified": true,
  "checks": {
    "lsb_decode": true,
    "decrypt": true,
    "signature": true,
    "expiry": true,
    "face_match": true,
    "face_score": 0.8342
  },
  "identity": {
    "name": "Pranav Gupta",
    "dob": "1995-06-15",
    "id": "AB1234567",
    "nationality": "IN",
    "face_score": 0.8342,
    "issued_by": "did:key:z6Mk...",
    "expires": "2026-04-08"
  },
  "reason": null
}
```

#### POST /check

Decode credential without face matching (for admin/preview).

**Response:** `application/json`

```json
{
  "has_credential": true,
  "signature_valid": true,
  "expired": false,
  "name": "Pranav Gupta",
  "id_number": "AB1234567",
  "issued_by": "did:key:z6Mk...",
  "expires": "2026-04-08",
  "has_face_embed": true
}
```

---

## 17. Troubleshooting

### FaceNet download fails on first run
```bash
# Pre-download models manually
python -c "from facenet_pytorch import InceptionResnetV1; InceptionResnetV1(pretrained='vggface2')"
# Models cached in ~/.cache/torch/
```

### "No face detected" error
- Ensure face is at least 80×80 pixels in the image
- Ensure good lighting (avoid backlighting)
- Face must be looking roughly toward camera
- Avoid extreme angles (>45° rotation)

### Stego image looks different from original
- You are likely saving as JPEG somewhere. Always use `image.save(path, 'PNG')`
- Check file extension — `.jpg` extension will cause some tools to re-encode

### Decryption fails on verify
- Confirm AES_KEY_HEX is identical in both issuer and verifier .env
- Confirm the image was never re-encoded as JPEG between issue and verify
- Check that the image was not resized, cropped, or filtered

### Face score too low for matching
- Ensure live face photo has similar conditions (lighting, angle) to the selfie
- Consider adjusting FACE_THRESHOLD to 0.60 for more lenient matching
- Use higher resolution images (800×800+) for better embedding quality

### PyTorch memory error on Railway
- Set Railway service memory to minimum 512MB
- Consider GPU instance for production (10× faster inference)

### CORS error in browser
- Confirm FRONTEND_URL in .env matches exactly (including http/https and port)
- Confirm the frontend is making requests to the correct backend port

---

## Build Order Summary

```
Day  1  — Phase 0: Project setup, keygen, shared/config.py
Day  2  — Phase 1: shared/lsb.py embed
Day  3  — Phase 1: shared/lsb.py decode + tests
Day  4  — Phase 2: shared/face.py model loading + extract_embedding
Day  5  — Phase 2: shared/face.py match_faces + quality checks + tests
Day  6  — Phase 3: shared/vc_builder.py + shared/crypto.py signing
Day  7  — Phase 3: shared/crypto.py pack/unpack + expiry check + tests
Day  8  — Phase 3: Integration test of full issue pipeline (no API yet)
Day  9  — Phase 4: issuer/main.py FastAPI service
Day 10  — Phase 4: issuer test with curl / Postman
Day 11  — Phase 5: verifier/main.py FastAPI service + all 4 checks
Day 12  — Phase 6: Next.js /issue page
Day 13  — Phase 6: Next.js /verify page
Day 14  — Phase 6: Frontend polish + mobile testing
Day 15  — Phase 6: Connect frontend to backend, full manual test
Day 16  — Phase 7: Dockerfiles + docker-compose
Day 17  — Phase 7: Deploy to Railway + Vercel
Day 18  — Phase 8: Unit tests (lsb, face, crypto)
Day 19  — Phase 8: End-to-end tests (full pipeline)
Day 20  — Security hardening, CORS, rate limiting, audit logging
```

---

*Document version 1.0 — Steganographic Biometric Identity System*
*Stack: Python 3.11 / FastAPI / FaceNet-PyTorch / Pillow / cryptography / Next.js 14*

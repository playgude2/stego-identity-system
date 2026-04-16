"""
Issuer Service - issues steganographic identity credentials.

POST /issue   - accepts selfie + identity form data, returns stego-PNG
GET  /health  - health check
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

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("issuer")

limiter = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Warm up FaceNet models at startup."""
    logger.info("Warming up FaceNet models...")
    from shared.face import _get_models
    _get_models()
    logger.info("FaceNet ready.")
    yield


app = FastAPI(
    title="StegoIdentity Issuer",
    description="Issues steganographic biometric identity credentials",
    version="1.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3002", "http://127.0.0.1:3000", "http://127.0.0.1:3002", settings.frontend_url],
    allow_methods=["POST", "GET", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

_private_key = get_issuer_private_key()
_aes_key = get_aes_key()


@app.get("/health")
def health():
    return {"status": "ok", "service": "issuer"}


@app.post(
    "/issue",
    summary="Issue a steganographic identity credential",
    response_description="PNG image with W3C VC hidden in pixel LSBs",
)
@limiter.limit("5/minute")
async def issue_credential(request: Request):
    # Parse multipart form manually to make selfie truly optional
    form = await request.form()

    name = form.get("name")
    dob = form.get("dob")
    id_number = form.get("id_number")
    if not name or not dob or not id_number:
        raise HTTPException(status_code=422, detail="name, dob, and id_number are required")

    nationality = form.get("nationality", "IN")
    gender = form.get("gender", "")
    address = form.get("address", "")
    phone = form.get("phone", "")
    email = form.get("email", "")
    holder_did = form.get("holder_did", "")
    validity_days = int(form.get("validity_days", "365"))
    mode = form.get("mode", "selfie")
    avatar_style = form.get("avatar_style", "")
    avatar_backend = form.get("avatar_backend", "dicebear")

    # Extract selfie file (truly optional — absent from form is fine)
    selfie_field = form.get("selfie")
    selfie = selfie_field if selfie_field and hasattr(selfie_field, "read") and getattr(selfie_field, "filename", "") else None

    if selfie is None:
        raise HTTPException(status_code=400, detail="An image (selfie or avatar) is required.")

    raw_bytes = await selfie.read()
    if len(raw_bytes) > settings.max_image_mb * 1024 * 1024:
        raise HTTPException(status_code=400, detail=f"Image must be smaller than {settings.max_image_mb}MB")

    try:
        img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
    except Exception:
        raise HTTPException(status_code=400, detail="Cannot open image file")

    if img.width < 400 or img.height < 400:
        raise HTTPException(status_code=422, detail=f"Image too small ({img.width}x{img.height}px). Minimum 400x400.")

    # Extract face embedding if the image contains a face (selfie mode)
    embedding = None
    if mode == "selfie":
        quality = check_face_quality(img)
        if not quality['ok']:
            raise HTTPException(status_code=422, detail={"message": "Face quality check failed", "issues": quality['issues']})
        try:
            embedding = extract_embedding(img)
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e))

    # Use the uploaded image directly as the carrier (no avatar generation, no QR)
    carrier_img = img

    # Build, sign, embed
    vc = build_vc(
        holder_did=holder_did or f"did:selfie:{hashlib.sha256(id_number.encode()).hexdigest()[:16]}",
        issuer_did=settings.issuer_did,
        name=name.strip(),
        dob=dob,
        id_number=id_number.strip().upper(),
        nationality=nationality.upper(),
        gender=gender.strip().upper(),
        address=address.strip(),
        phone=phone.strip(),
        email=email.strip().lower(),
        face_embedding=embedding,
        validity_days=validity_days,
    )

    signed_vc = sign_vc(vc, _private_key, settings.issuer_did)

    try:
        payload = pack_payload(signed_vc, _aes_key)
    except Exception as e:
        logger.error(f"Pack payload failed: {e}")
        raise HTTPException(status_code=500, detail="Internal error packing credential")

    cap = capacity_bytes(carrier_img)
    if len(payload) + 9 > cap:
        raise HTTPException(status_code=422, detail="Image too small for payload. Use image >= 600x600px.")

    try:
        stego_img = embed_lsb(carrier_img, payload)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    buf = io.BytesIO()
    stego_img.save(buf, format='PNG', optimize=False)
    buf.seek(0)

    safe_name = "".join(c for c in id_number if c.isalnum())
    filename = f"credential_{safe_name}.png"

    logger.info(
        f"Credential issued: mode={mode} name={name!r} id={id_number!r} "
        f"biometric={'yes' if embedding else 'no'} "
        f"payload={len(payload)}B img={carrier_img.width}x{carrier_img.height}"
    )

    return StreamingResponse(
        buf,
        media_type='image/png',
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

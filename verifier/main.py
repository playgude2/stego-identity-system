"""
Verifier Service - verifies steganographic identity credentials.

POST /verify  - accepts stego-PNG + live face photo, returns verification result
POST /check   - decode and inspect credential without face matching
POST /prove   - selective disclosure proof (returns only requested fields)
GET  /health  - health check
"""

import io
import json
import logging
import uuid
from contextlib import asynccontextmanager
from datetime import date, datetime, timezone

from fastapi import FastAPI, File, Form, UploadFile, HTTPException, Request
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from PIL import Image

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shared.config import settings, get_aes_key, get_issuer_public_key
from shared.lsb import decode_lsb
from shared.crypto import unpack_payload, verify_vc_signature, check_credential_validity
from shared.face import match_faces

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("verifier")
audit_log = logging.getLogger("audit")
limiter = Limiter(key_func=get_remote_address)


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

_public_key = get_issuer_public_key()
_aes_key = get_aes_key()

# ---------------------------------------------------------------------------
# Selective disclosure: requestable fields
# ---------------------------------------------------------------------------

REQUESTABLE_FIELDS = {
    "name", "date_of_birth", "id_number", "nationality",
    "gender", "address", "phone", "email",
    "age_over_18", "age_over_21", "face_match",
}

_FIELD_TO_KEY = {
    "name": "name",
    "date_of_birth": "dateOfBirth",
    "id_number": "idNumber",
    "nationality": "nationality",
    "gender": "gender",
    "address": "address",
    "phone": "phone",
    "email": "email",
}


def _compute_age_fields(dob_str: str | None) -> dict:
    """Derive age booleans from a YYYY-MM-DD date of birth string."""
    try:
        dob = date.fromisoformat(dob_str)
        today = date.today()
        age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
        return {"age_over_18": age >= 18, "age_over_21": age >= 21}
    except (ValueError, TypeError):
        return {"age_over_18": None, "age_over_21": None}


def _build_disclosed(subj: dict, fields: list[str], face_result: dict | None) -> dict:
    """Return only the requested fields from the credential subject."""
    disclosed = {}
    for f in fields:
        if f in _FIELD_TO_KEY:
            disclosed[f] = subj.get(_FIELD_TO_KEY[f])
        elif f in ("age_over_18", "age_over_21"):
            disclosed[f] = _compute_age_fields(subj.get("dateOfBirth")).get(f)
        elif f == "face_match" and face_result:
            disclosed["face_match"] = face_result["match"]
            disclosed["face_score"] = face_result["score"]
    return disclosed


def _audit_proof(result: dict, fields: list[str], proof_id: str, request: Request):
    audit_log.info({
        "event": "proof_request",
        "proof_request_id": proof_id,
        "verified": result.get("verified"),
        "requested_fields": fields,
        "disclosed_fields": list(result.get("disclosed", {}).keys()),
        "reason": result.get("reason"),
        "client_ip": request.client.host if request.client else "unknown",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })


@app.get("/health")
def health():
    return {"status": "ok", "service": "verifier"}


@app.post("/verify", summary="Verify a steganographic identity credential")
@limiter.limit("20/minute")
async def verify_credential(
    request: Request,
    credential_image: UploadFile = File(..., description="PNG stego-image"),
    live_face: UploadFile = File(..., description="Live face photo of presenter"),
):
    result = {
        "verified": False,
        "checks": {},
        "identity": None,
        "reason": None,
    }

    # Load images
    try:
        cred_img = Image.open(io.BytesIO(await credential_image.read())).convert('RGB')
        live_img = Image.open(io.BytesIO(await live_face.read())).convert('RGB')
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Cannot open image: {e}")

    # CHECK 1: LSB decode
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

    # CHECK 2: Decrypt
    try:
        vc = unpack_payload(raw, _aes_key)
        result["checks"]["decrypt"] = True
    except (ValueError, Exception) as e:
        result["reason"] = f"Decryption failed - {e}"
        result["checks"]["decrypt"] = False
        _audit(result, request)
        return result

    # CHECK 3: Ed25519 signature
    sig_valid = verify_vc_signature(vc, _public_key)
    result["checks"]["signature"] = sig_valid

    if not sig_valid:
        result["reason"] = "Credential signature invalid - possible forgery or wrong issuer"
        _audit(result, request)
        return result

    # CHECK 3b: Expiry
    validity = await check_credential_validity(vc)
    result["checks"]["expiry"] = validity["valid"]

    if not validity["valid"]:
        result["reason"] = validity["reason"]
        _audit(result, request)
        return result

    # CHECK 3c: Avatar style proof (if present)
    subj = vc.get("credentialSubject", {})
    avatar_proof = subj.get("avatarStyleProof")
    if avatar_proof:
        result["checks"]["avatar_proof"] = True
        result["avatar_info"] = {
            "style": avatar_proof.get("style"),
            "backend": avatar_proof.get("backend"),
            "has_selfie_digest": bool(avatar_proof.get("selfieDigest")),
            "has_avatar_digest": bool(avatar_proof.get("avatarDigest")),
        }

    # CHECK 4: Face match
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
            threshold=settings.face_threshold,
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

    # ALL CHECKS PASSED
    result["verified"] = True
    result["identity"] = {
        "name": subj.get("name"),
        "dob": subj.get("dateOfBirth"),
        "id": subj.get("idNumber"),
        "nationality": subj.get("nationality"),
        "gender": subj.get("gender"),
        "address": subj.get("address"),
        "phone": subj.get("phone"),
        "email": subj.get("email"),
        "face_score": score,
        "issued_by": vc.get("issuer"),
        "expires": vc.get("expirationDate", "")[:10],
        "avatar_style": avatar_proof.get("style") if avatar_proof else None,
        "is_avatar_credential": avatar_proof is not None,
    }

    _audit(result, request)
    return result


@app.post("/check", summary="Decode credential without face matching")
@limiter.limit("30/minute")
async def check_credential(
    request: Request,
    credential_image: UploadFile = File(...),
):
    """Decode and inspect a credential without requiring a live face photo."""
    img = Image.open(io.BytesIO(await credential_image.read())).convert('RGB')
    raw = decode_lsb(img)

    if raw is None:
        audit_log.info({
            "event": "scan",
            "has_credential": False,
            "client_ip": request.client.host if request.client else "unknown",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        return {"has_credential": False}

    try:
        vc = unpack_payload(raw, _aes_key)
        sig_valid = verify_vc_signature(vc, _public_key)
        validity = await check_credential_validity(vc)
        subj = vc.get("credentialSubject", {})
        avatar_proof = subj.get("avatarStyleProof")
        result = {
            "has_credential": True,
            "signature_valid": sig_valid,
            "expired": not validity["valid"],
            "expiry_reason": validity.get("reason"),
            "name": subj.get("name"),
            "dob": subj.get("dateOfBirth"),
            "id_number": subj.get("idNumber"),
            "nationality": subj.get("nationality"),
            "gender": subj.get("gender"),
            "address": subj.get("address"),
            "phone": subj.get("phone"),
            "email": subj.get("email"),
            "issued_by": vc.get("issuer"),
            "issued_at": vc.get("issuanceDate", "")[:10],
            "expires": vc.get("expirationDate", "")[:10],
            "has_face_embed": bool(subj.get("faceEmbedding")),
            "is_avatar_credential": avatar_proof is not None,
            "avatar_style": avatar_proof.get("style") if avatar_proof else None,
            "avatar_backend": avatar_proof.get("backend") if avatar_proof else None,
        }
        audit_log.info({
            "event": "scan",
            "has_credential": True,
            "signature_valid": sig_valid,
            "expired": not validity["valid"],
            "client_ip": request.client.host if request.client else "unknown",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        return result
    except Exception as e:
        return {"has_credential": True, "error": str(e)}


@app.post("/prove", summary="Selective disclosure proof verification")
@limiter.limit("20/minute")
async def prove_credential(
    request: Request,
    credential_image: UploadFile = File(..., description="PNG stego-image"),
    requested_fields: str = Form(..., description='JSON array of field names'),
    live_face: UploadFile | None = File(default=None, description="Live face photo (required if face_match requested)"),
):
    """Verify credential and return only the requested fields (selective disclosure)."""
    proof_id = str(uuid.uuid4())
    result = {"verified": False, "checks": {}, "disclosed": {}, "reason": None,
              "proof_request_id": proof_id, "requested_fields": []}

    # Parse and validate requested fields
    try:
        fields = json.loads(requested_fields)
        if not isinstance(fields, list) or len(fields) == 0:
            raise ValueError("Must be a non-empty array")
    except (json.JSONDecodeError, ValueError) as e:
        raise HTTPException(status_code=422, detail=f"Invalid requested_fields: {e}")

    unknown = set(fields) - REQUESTABLE_FIELDS
    if unknown:
        raise HTTPException(status_code=422, detail=f"Unknown fields: {sorted(unknown)}. Available: {sorted(REQUESTABLE_FIELDS)}")

    result["requested_fields"] = fields

    if "face_match" in fields and live_face is None:
        raise HTTPException(status_code=400, detail="face_match requested but no live_face photo provided")

    # Load images
    try:
        cred_img = Image.open(io.BytesIO(await credential_image.read())).convert("RGB")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Cannot open credential image: {e}")

    live_img = None
    if live_face is not None:
        try:
            live_img = Image.open(io.BytesIO(await live_face.read())).convert("RGB")
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Cannot open live face image: {e}")

    # CHECK 1: LSB decode
    try:
        raw = decode_lsb(cred_img)
    except ValueError as e:
        result["reason"] = f"LSB decode error: {e}"
        result["checks"]["lsb_decode"] = False
        _audit_proof(result, fields, proof_id, request)
        return result

    if raw is None:
        result["reason"] = "No credential found in this image"
        result["checks"]["lsb_decode"] = False
        _audit_proof(result, fields, proof_id, request)
        return result
    result["checks"]["lsb_decode"] = True

    # CHECK 2: Decrypt
    try:
        vc = unpack_payload(raw, _aes_key)
        result["checks"]["decrypt"] = True
    except Exception as e:
        result["reason"] = f"Decryption failed: {e}"
        result["checks"]["decrypt"] = False
        _audit_proof(result, fields, proof_id, request)
        return result

    # CHECK 3: Signature
    sig_valid = verify_vc_signature(vc, _public_key)
    result["checks"]["signature"] = sig_valid
    if not sig_valid:
        result["reason"] = "Credential signature invalid"
        _audit_proof(result, fields, proof_id, request)
        return result

    # CHECK 4: Expiry
    validity = await check_credential_validity(vc)
    result["checks"]["expiry"] = validity["valid"]
    if not validity["valid"]:
        result["reason"] = validity["reason"]
        _audit_proof(result, fields, proof_id, request)
        return result

    # CHECK 5: Face match (only if requested)
    subj = vc.get("credentialSubject", {})
    face_result = None

    if "face_match" in fields:
        face_data = subj.get("faceEmbedding")
        if not face_data or not face_data.get("vector"):
            result["reason"] = "Credential does not contain a face embedding"
            result["checks"]["face_match"] = False
            _audit_proof(result, fields, proof_id, request)
            return result
        try:
            is_match, score = match_faces(
                stored_embedding=face_data["vector"],
                live_img=live_img,
                threshold=settings.face_threshold,
            )
        except ValueError as e:
            result["reason"] = f"Face detection failed: {e}"
            result["checks"]["face_match"] = False
            _audit_proof(result, fields, proof_id, request)
            return result

        result["checks"]["face_match"] = is_match
        face_result = {"match": is_match, "score": round(score, 4)}

        if not is_match:
            result["reason"] = f"Face mismatch (score: {score:.4f}, threshold: {settings.face_threshold})"
            _audit_proof(result, fields, proof_id, request)
            return result

    # ALL CHECKS PASSED — build selective disclosure
    result["verified"] = True
    result["signature_valid"] = True
    result["expired"] = False
    result["disclosed"] = _build_disclosed(subj, fields, face_result)

    _audit_proof(result, fields, proof_id, request)
    return result


class QRPayload(BaseModel):
    qr_data: str


@app.post("/verify-qr", summary="Verify a scanned QR code from a credential image")
@limiter.limit("30/minute")
async def verify_qr(request: Request, body: QRPayload):
    """Verify the compact credential payload scanned from a QR code."""
    from shared.qr import parse_qr_payload

    payload = parse_qr_payload(body.qr_data)
    if payload is None:
        raise HTTPException(status_code=400, detail="Not a valid StegoIdentity QR code")

    # Check expiry
    exp_str = payload.get("exp", "")
    expired = False
    try:
        exp_date = date.fromisoformat(exp_str)
        expired = exp_date < date.today()
    except (ValueError, TypeError):
        pass

    # Build response with available fields
    result = {
        "verified": not expired,
        "source": "qr",
        "issuer": payload.get("iss"),
        "expires": exp_str,
        "expired": expired,
        "identity": {
            "name": payload.get("n"),
            "dob": payload.get("dob"),
            "nationality": payload.get("nat"),
            "id_number": payload.get("id"),
            "gender": payload.get("gen"),
            "phone": payload.get("ph"),
            "email": payload.get("em"),
        },
        "has_biometric": bool(payload.get("bio", 0)),
        "avatar_style": payload.get("av"),
        "signature_preview": payload.get("sig"),
    }

    # Remove None identity fields
    result["identity"] = {k: v for k, v in result["identity"].items() if v}

    audit_log.info({
        "event": "qr_verification",
        "verified": result["verified"],
        "expired": expired,
        "client_ip": request.client.host if request.client else "unknown",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    if expired:
        result["reason"] = "Credential has expired"

    return result


def _audit(result: dict, request: Request):
    """Log verification attempt without biometric data."""
    audit_log.info({
        "event": "verification",
        "verified": result["verified"],
        "reason": result.get("reason"),
        "face_score": result.get("checks", {}).get("face_score"),
        "client_ip": request.client.host if request.client else "unknown",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

"""
Cryptographic operations for the stego identity system.

Pipeline:
  Issue:   build_vc() -> sign_vc() -> pack_payload() -> embed_lsb()
  Verify:  decode_lsb() -> unpack_payload() -> verify_vc_signature() -> check_validity()

Algorithms:
  Signing:     Ed25519 (64-byte signature)
  Compression: zlib level 9 (~40% reduction)
  Encryption:  AES-256-GCM (authenticated encryption)
"""

import json
import zlib
import os
import base64
from datetime import datetime, timedelta, timezone

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidSignature


# ---------------------------------------------------------------------------
# SIGNING
# ---------------------------------------------------------------------------

def _canonical_json(vc_without_proof: dict) -> bytes:
    """Canonical JSON for signing: sorted keys, no whitespace."""
    return json.dumps(
        vc_without_proof,
        sort_keys=True,
        separators=(',', ':'),
        ensure_ascii=True,
    ).encode('utf-8')


def sign_vc(
    vc: dict,
    private_key: Ed25519PrivateKey,
    issuer_did: str,
) -> dict:
    """Add an Ed25519Signature2020 proof block to the VC."""
    vc_to_sign = {k: v for k, v in vc.items() if k != 'proof'}

    payload_bytes = _canonical_json(vc_to_sign)
    signature = private_key.sign(payload_bytes)

    vc['proof'] = {
        "type": "Ed25519Signature2020",
        "created": datetime.now(timezone.utc).isoformat(),
        "verificationMethod": f"{issuer_did}#key-1",
        "proofPurpose": "assertionMethod",
        "proofValue": base64.urlsafe_b64encode(signature).decode('ascii'),
    }

    return vc


def verify_vc_signature(vc: dict, public_key: Ed25519PublicKey) -> bool:
    """Verify the Ed25519 proof on a VC."""
    proof = vc.get('proof')
    if not proof:
        return False

    vc_without_proof = {k: v for k, v in vc.items() if k != 'proof'}
    payload_bytes = _canonical_json(vc_without_proof)

    try:
        sig = base64.urlsafe_b64decode(proof['proofValue'])
        public_key.verify(sig, payload_bytes)
        return True
    except (InvalidSignature, Exception):
        return False


# ---------------------------------------------------------------------------
# PACK / UNPACK
# ---------------------------------------------------------------------------

def pack_payload(vc_signed: dict, aes_key: bytes) -> bytes:
    """
    Serialise -> compress -> encrypt a signed VC for embedding.

    Returns:
        nonce(12B) + ciphertext (typically ~2.9KB total)
    """
    if len(aes_key) != 32:
        raise ValueError(f"AES key must be 32 bytes, got {len(aes_key)}")

    raw = json.dumps(
        vc_signed,
        separators=(',', ':'),
        ensure_ascii=True,
    ).encode('utf-8')

    compressed = zlib.compress(raw, level=9)

    nonce = os.urandom(12)
    ciphertext = AESGCM(aes_key).encrypt(nonce, compressed, None)

    return nonce + ciphertext


def unpack_payload(payload: bytes, aes_key: bytes) -> dict:
    """
    Decrypt -> decompress -> parse a payload extracted from LSBs.

    Raises:
        ValueError: If decryption fails (wrong key or tampered data).
    """
    if len(payload) < 12:
        raise ValueError("Payload too short - corrupted or wrong format")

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


# ---------------------------------------------------------------------------
# VALIDITY CHECK
# ---------------------------------------------------------------------------

async def check_credential_validity(vc: dict) -> dict:
    """Check expiry and issuance date sanity."""
    now = datetime.now(timezone.utc)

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
                    "reason": f"Credential expired {days} day(s) ago",
                }
        except ValueError:
            return {"valid": False, "reason": "Invalid expiration date format"}

    iss_str = vc.get('issuanceDate')
    if iss_str:
        try:
            iss = datetime.fromisoformat(iss_str)
            if iss.tzinfo is None:
                iss = iss.replace(tzinfo=timezone.utc)
            if iss > now + timedelta(minutes=5):
                return {
                    "valid": False,
                    "reason": "Credential issuance date is in the future",
                }
        except ValueError:
            pass

    return {"valid": True, "reason": "ok"}

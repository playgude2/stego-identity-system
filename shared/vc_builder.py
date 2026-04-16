"""
W3C Verifiable Credential builder.

Output: A JSON-LD document conforming to W3C VC Data Model 1.1.
The credentialSubject includes identity claims AND the FaceNet embedding.
"""

from uuid import uuid4
from datetime import datetime, timedelta, timezone


CONTEXT = [
    "https://www.w3.org/2018/credentials/v1",
    "https://schema.stegoidentity.dev/v1",
]


def build_vc(
    holder_did: str,
    issuer_did: str,
    name: str,
    dob: str,
    id_number: str,
    nationality: str = "IN",
    gender: str = "",
    address: str = "",
    phone: str = "",
    email: str = "",
    face_embedding: list[float] = None,
    validity_days: int = 365,
    avatar_style_proof: dict | None = None,
) -> dict:
    """
    Build a W3C Verifiable Credential payload (unsigned).

    Returns:
        VC dict ready to be signed by sign_vc().
    """
    now = datetime.now(timezone.utc)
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
            "gender": gender or None,
            "address": address or None,
            "phone": phone or None,
            "email": email or None,
        },
    }

    if face_embedding:
        vc["credentialSubject"]["faceEmbedding"] = {
            "model": "facenet-vggface2-512d",
            "encoding": "float16",
            "dimension": 512,
            "vector": face_embedding,
        }

    if avatar_style_proof:
        vc["credentialSubject"]["avatarStyleProof"] = avatar_style_proof

    return vc

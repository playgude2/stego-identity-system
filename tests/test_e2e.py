"""
End-to-end test: issue a credential -> verify with correct face -> verify with wrong face.
Requires both services running (docker-compose up or locally).
"""

import pytest
import httpx
from pathlib import Path

ISSUER_URL = "http://localhost:8001"
VERIFIER_URL = "http://localhost:8002"
TEST_FACE = Path("tests/fixtures/test_face.png")
WRONG_FACE = Path("tests/fixtures/wrong_face.png")

pytestmark = pytest.mark.skipif(
    not TEST_FACE.exists(),
    reason="Test fixture images not found",
)


@pytest.mark.asyncio
async def test_full_pipeline_pass():
    """Issue a credential then verify with matching face - should PASS."""
    async with httpx.AsyncClient(timeout=60.0) as client:
        with open(TEST_FACE, 'rb') as f:
            resp = await client.post(
                f"{ISSUER_URL}/issue",
                data={
                    "name": "Test User",
                    "dob": "1990-06-15",
                    "id_number": "E2E123456",
                    "nationality": "IN",
                },
                files={"selfie": ("selfie.png", f, "image/png")},
            )

        assert resp.status_code == 200, f"Issue failed: {resp.text}"
        assert resp.headers['content-type'] == 'image/png'

        stego_bytes = resp.content
        print(f"Stego image size: {len(stego_bytes):,} bytes")

        resp2 = await client.post(
            f"{VERIFIER_URL}/verify",
            files={
                "credential_image": ("cred.png", stego_bytes, "image/png"),
                "live_face": ("live.png", open(TEST_FACE, 'rb'), "image/png"),
            },
        )

        assert resp2.status_code == 200
        r = resp2.json()
        assert r["verified"] is True, f"Should be verified: {r}"
        assert r["identity"]["name"] == "Test User"
        assert r["checks"]["lsb_decode"] is True
        assert r["checks"]["decrypt"] is True
        assert r["checks"]["signature"] is True
        assert r["checks"]["expiry"] is True
        assert r["checks"]["face_match"] is True
        assert r["checks"]["face_score"] >= 0.65
        print(f"Face score (same person): {r['checks']['face_score']}")


@pytest.mark.asyncio
async def test_wrong_face_rejected():
    """Issue a credential then verify with wrong face - should FAIL."""
    async with httpx.AsyncClient(timeout=60.0) as client:
        with open(TEST_FACE, 'rb') as f:
            resp = await client.post(
                f"{ISSUER_URL}/issue",
                data={
                    "name": "Test User",
                    "dob": "1990-06-15",
                    "id_number": "E2E654321",
                },
                files={"selfie": ("selfie.png", f, "image/png")},
            )

        stego_bytes = resp.content

        resp2 = await client.post(
            f"{VERIFIER_URL}/verify",
            files={
                "credential_image": ("cred.png", stego_bytes, "image/png"),
                "live_face": ("wrong.png", open(WRONG_FACE, 'rb'), "image/png"),
            },
        )

        r = resp2.json()
        assert r["verified"] is False
        assert r["checks"]["face_match"] is False
        print(f"Face score (wrong person): {r['checks']['face_score']}")


@pytest.mark.asyncio
async def test_check_returns_full_identity():
    """Check endpoint should return all identity fields including nationality."""
    async with httpx.AsyncClient(timeout=60.0) as client:
        with open(TEST_FACE, 'rb') as f:
            resp = await client.post(
                f"{ISSUER_URL}/issue",
                data={
                    "name": "Scan Test",
                    "dob": "1985-03-20",
                    "id_number": "SCAN999",
                    "nationality": "GB",
                },
                files={"selfie": ("selfie.png", f, "image/png")},
            )

        assert resp.status_code == 200
        stego_bytes = resp.content

        resp2 = await client.post(
            f"{VERIFIER_URL}/check",
            files={"credential_image": ("cred.png", stego_bytes, "image/png")},
        )

        assert resp2.status_code == 200
        r = resp2.json()
        assert r["has_credential"] is True
        assert r["name"] == "Scan Test"
        assert r["dob"] == "1985-03-20"
        assert r["id_number"] == "SCAN999"
        assert r["nationality"] == "GB"
        assert r["signature_valid"] is True
        assert r["expired"] is False
        assert r["has_face_embed"] is True
        print(f"Check response: {r}")


@pytest.mark.asyncio
async def test_avatar_credential_issue_and_check():
    """Issue an avatar credential (cartoon backend) and verify via /check."""
    async with httpx.AsyncClient(timeout=60.0) as client:
        with open(TEST_FACE, 'rb') as f:
            resp = await client.post(
                f"{ISSUER_URL}/issue",
                data={
                    "name": "Avatar Test",
                    "dob": "1992-11-05",
                    "id_number": "AVT001",
                    "nationality": "US",
                    "avatar_style": "cartoon",
                    "avatar_backend": "cartoon",
                },
                files={"selfie": ("selfie.png", f, "image/png")},
            )

        assert resp.status_code == 200, f"Avatar issue failed: {resp.text}"
        stego_bytes = resp.content
        print(f"Avatar credential size: {len(stego_bytes):,} bytes")

        # Check via /check endpoint
        resp2 = await client.post(
            f"{VERIFIER_URL}/check",
            files={"credential_image": ("avatar.png", stego_bytes, "image/png")},
        )

        assert resp2.status_code == 200
        r = resp2.json()
        assert r["has_credential"] is True
        assert r["name"] == "Avatar Test"
        assert r["nationality"] == "US"
        assert r["signature_valid"] is True
        assert r["expired"] is False
        assert r["is_avatar_credential"] is True
        assert r["avatar_style"] == "cartoon"
        assert r["avatar_backend"] == "cartoon"
        print(f"Avatar check response: {r}")


@pytest.mark.asyncio
async def test_no_avatar_backward_compat():
    """Issue without avatar_style should produce a non-avatar credential."""
    async with httpx.AsyncClient(timeout=60.0) as client:
        with open(TEST_FACE, 'rb') as f:
            resp = await client.post(
                f"{ISSUER_URL}/issue",
                data={
                    "name": "Compat Test",
                    "dob": "1990-01-01",
                    "id_number": "COMPAT001",
                    "nationality": "IN",
                },
                files={"selfie": ("selfie.png", f, "image/png")},
            )

        assert resp.status_code == 200
        stego_bytes = resp.content

        resp2 = await client.post(
            f"{VERIFIER_URL}/check",
            files={"credential_image": ("cred.png", stego_bytes, "image/png")},
        )

        r = resp2.json()
        assert r["has_credential"] is True
        assert r["is_avatar_credential"] is False
        assert r["avatar_style"] is None
        print(f"Non-avatar check response: {r}")


@pytest.mark.asyncio
async def test_styles_endpoint():
    """GET /styles should return available backends and their styles."""
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(f"{ISSUER_URL}/styles")

    assert resp.status_code == 200
    styles = resp.json()
    assert "dicebear" in styles
    assert "cartoon" in styles
    assert "avataaars" in styles["dicebear"]
    assert "cartoon" in styles["cartoon"]
    assert "sketch" in styles["cartoon"]


@pytest.mark.asyncio
async def test_plain_image_rejected():
    """A plain image with no credential should be rejected cleanly."""
    import io
    import numpy as np
    from PIL import Image

    arr = np.random.randint(0, 255, (400, 400, 3), dtype=np.uint8)
    img = Image.fromarray(arr, 'RGB')
    buf = io.BytesIO()
    img.save(buf, 'PNG')
    buf.seek(0)

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            f"{VERIFIER_URL}/check",
            files={"credential_image": ("noise.png", buf, "image/png")},
        )

    assert resp.json()["has_credential"] is False


# ---------------------------------------------------------------------------
# Proof request / selective disclosure tests
# ---------------------------------------------------------------------------

async def _issue_credential(client, name="Proof Test", dob="1990-06-15",
                            id_number="PRF001", nationality="IN"):
    """Helper: issue a credential and return stego bytes."""
    with open(TEST_FACE, 'rb') as f:
        resp = await client.post(
            f"{ISSUER_URL}/issue",
            data={"name": name, "dob": dob, "id_number": id_number, "nationality": nationality},
            files={"selfie": ("selfie.png", f, "image/png")},
        )
    assert resp.status_code == 200
    return resp.content


@pytest.mark.asyncio
async def test_prove_nationality_only():
    """Selective disclosure: request only nationality."""
    async with httpx.AsyncClient(timeout=60.0) as client:
        stego = await _issue_credential(client, nationality="GB")
        resp = await client.post(
            f"{VERIFIER_URL}/prove",
            data={"requested_fields": '["nationality"]'},
            files={"credential_image": ("cred.png", stego, "image/png")},
        )
        assert resp.status_code == 200
        r = resp.json()
        assert r["verified"] is True
        assert r["disclosed"]["nationality"] == "GB"
        assert "name" not in r["disclosed"]
        assert "date_of_birth" not in r["disclosed"]
        assert "id_number" not in r["disclosed"]
        assert r["proof_request_id"]
        print(f"Selective disclosure: {r['disclosed']}")


@pytest.mark.asyncio
async def test_prove_age_derived():
    """Derived age fields from DOB."""
    async with httpx.AsyncClient(timeout=60.0) as client:
        stego = await _issue_credential(client, dob="1990-06-15")
        resp = await client.post(
            f"{VERIFIER_URL}/prove",
            data={"requested_fields": '["age_over_18", "age_over_21"]'},
            files={"credential_image": ("cred.png", stego, "image/png")},
        )
        r = resp.json()
        assert r["verified"] is True
        assert r["disclosed"]["age_over_18"] is True
        assert r["disclosed"]["age_over_21"] is True
        assert "name" not in r["disclosed"]


@pytest.mark.asyncio
async def test_prove_with_face_match():
    """Proof request with face matching."""
    async with httpx.AsyncClient(timeout=60.0) as client:
        stego = await _issue_credential(client)
        resp = await client.post(
            f"{VERIFIER_URL}/prove",
            data={"requested_fields": '["name", "face_match"]'},
            files={
                "credential_image": ("cred.png", stego, "image/png"),
                "live_face": ("live.png", open(TEST_FACE, 'rb'), "image/png"),
            },
        )
        r = resp.json()
        assert r["verified"] is True
        assert r["disclosed"]["name"] == "Proof Test"
        assert r["disclosed"]["face_match"] is True
        assert r["disclosed"]["face_score"] >= 0.65
        assert r["checks"]["face_match"] is True


@pytest.mark.asyncio
async def test_prove_face_without_photo_400():
    """face_match without live_face should return 400."""
    async with httpx.AsyncClient(timeout=60.0) as client:
        stego = await _issue_credential(client)
        resp = await client.post(
            f"{VERIFIER_URL}/prove",
            data={"requested_fields": '["face_match"]'},
            files={"credential_image": ("cred.png", stego, "image/png")},
        )
        assert resp.status_code == 400


@pytest.mark.asyncio
async def test_prove_invalid_field_422():
    """Unknown field should return 422."""
    async with httpx.AsyncClient(timeout=60.0) as client:
        stego = await _issue_credential(client)
        resp = await client.post(
            f"{VERIFIER_URL}/prove",
            data={"requested_fields": '["nonexistent_field"]'},
            files={"credential_image": ("cred.png", stego, "image/png")},
        )
        assert resp.status_code == 422


@pytest.mark.asyncio
async def test_prove_airport_scenario():
    """Airport scenario: name + nationality + id_number."""
    async with httpx.AsyncClient(timeout=60.0) as client:
        stego = await _issue_credential(client, name="Airport User", nationality="US", id_number="PASS123")
        resp = await client.post(
            f"{VERIFIER_URL}/prove",
            data={"requested_fields": '["name", "nationality", "id_number"]'},
            files={"credential_image": ("cred.png", stego, "image/png")},
        )
        r = resp.json()
        assert r["verified"] is True
        assert r["disclosed"] == {"name": "Airport User", "nationality": "US", "id_number": "PASS123"}
        assert "date_of_birth" not in r["disclosed"]
        assert "face_match" not in r["checks"]

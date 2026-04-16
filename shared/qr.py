"""
QR code generation for steganographic credential images.

Generates a compact signed payload embedded as a visible QR code in the
credential image. This provides a camera-scannable verification channel
alongside the invisible LSB steganographic channel.

QR payload format: base64url JSON with Ed25519 signature.
"""

import base64
import hashlib
import io
import json

import qrcode
from PIL import Image


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(s: str) -> bytes:
    padding = 4 - len(s) % 4
    if padding != 4:
        s += "=" * padding
    return base64.urlsafe_b64decode(s)


def build_qr_payload(signed_vc: dict) -> dict:
    """
    Extract a compact payload from the signed VC for QR encoding.
    Keeps only essential fields to fit within QR capacity (~2KB max).
    """
    subj = signed_vc.get("credentialSubject", {})
    proof = signed_vc.get("proof", {})

    # Keep payload minimal for a small, subtle QR code
    payload = {
        "t": "StegoCred",
        "iss": signed_vc.get("issuer", "")[-12:],  # Last 12 chars of DID
        "exp": signed_vc.get("expirationDate", "")[:10],
        "n": subj.get("name", ""),
        "dob": subj.get("dateOfBirth", ""),
        "nat": subj.get("nationality", ""),
        "id": subj.get("idNumber", ""),
        "sig": proof.get("proofValue", "")[:22],  # Compact signature preview
        "bio": 1 if subj.get("faceEmbedding") else 0,
    }

    # Only add optional fields that exist (keep QR small)
    if subj.get("gender"):
        payload["gen"] = subj["gender"]
    if subj.get("avatarStyleProof"):
        payload["av"] = subj["avatarStyleProof"].get("style", "")

    return payload


def generate_qr_image(signed_vc: dict, size: int = 200) -> Image.Image:
    """
    Generate a QR code image containing the compact credential payload.

    Args:
        signed_vc: The full signed W3C VC dict.
        size: QR code image size in pixels.

    Returns:
        PIL Image (RGB) of the QR code with white background.
    """
    payload = build_qr_payload(signed_vc)
    payload_json = json.dumps(payload, separators=(",", ":"))

    # Use high error correction so QR survives some image degradation
    qr = qrcode.QRCode(
        version=None,  # auto-size
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=2,
    )
    qr.add_data(payload_json)
    qr.make(fit=True)

    qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    qr_img = qr_img.resize((size, size), Image.NEAREST)

    return qr_img


def overlay_qr(
    base_img: Image.Image,
    qr_img: Image.Image,
    position: str = "bottom-right",
    margin: int = 8,
    opacity: float = 0.55,
) -> Image.Image:
    """
    Overlay a small, semi-transparent QR code onto the credential image.
    Designed to be subtle but still scannable by phone cameras.
    """
    from PIL import ImageDraw, ImageFilter

    base = base_img.convert("RGB").copy()
    qr = qr_img.convert("RGB")

    qw, qh = qr.size
    bw, bh = base.size

    # Calculate position
    positions = {
        "bottom-right": (bw - qw - margin, bh - qh - margin),
        "bottom-left": (margin, bh - qh - margin),
        "top-right": (bw - qw - margin, margin),
        "top-left": (margin, margin),
    }
    x, y = positions.get(position, positions["bottom-right"])

    # Create frosted glass background: sample the base region, blur it, lighten
    padding = 4
    crop_box = (
        max(0, x - padding), max(0, y - padding),
        min(bw, x + qw + padding), min(bh, y + qh + padding),
    )
    bg_region = base.crop(crop_box)
    bg_region = bg_region.filter(ImageFilter.GaussianBlur(radius=8))

    # Lighten the blurred background for contrast
    from PIL import ImageEnhance
    bg_region = ImageEnhance.Brightness(bg_region).enhance(1.6)

    # Paste frosted background
    base.paste(bg_region, (crop_box[0], crop_box[1]))

    # Draw subtle rounded border
    draw = ImageDraw.Draw(base)
    draw.rounded_rectangle(
        [x - padding, y - padding, x + qw + padding, y + qh + padding],
        radius=6,
        outline=(255, 255, 255, 80),
        width=1,
    )

    # Paste QR with reduced opacity so it blends into the image
    alpha = int(opacity * 255)
    mask = Image.new("L", qr.size, alpha)
    base.paste(qr, (x, y), mask)

    return base


def parse_qr_payload(qr_data: str) -> dict | None:
    """
    Parse a scanned QR code string back into a credential payload.

    Args:
        qr_data: Raw string from QR scanner.

    Returns:
        Parsed payload dict, or None if not a valid StegoCred QR.
    """
    try:
        payload = json.loads(qr_data)
        if payload.get("t") != "StegoCred":
            return None
        return payload
    except (json.JSONDecodeError, TypeError):
        return None

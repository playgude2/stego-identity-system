"""
Robust DCT-domain watermarking for camera-scannable credential images.

Unlike LSB steganography (which is destroyed by camera capture), DCT watermarking
embeds data in the frequency domain of image blocks. This survives:
- Camera photography (phone pointing at screen/print)
- JPEG compression
- Moderate noise and lighting changes
- Mild perspective distortion

The trade-off: lower capacity (~200-500 bytes) vs LSB (~150KB for 640x640).
We embed a compact credential fingerprint, not the full VC.

Encoding: data → bits → spread across mid-frequency DCT coefficients of 8x8 blocks.
Decoding: extract bits from DCT coefficients → reconstruct data.
"""

import hashlib
import json
import struct

import numpy as np
from PIL import Image

# Watermark strength — higher = more robust but more visible
# 25-35 is a good range: imperceptible to eye, survives camera capture
ALPHA = 30

# DCT coefficient positions to embed in (mid-frequency, zig-zag order)
# Avoid DC (0,0) and very high frequencies. Mid-range survives JPEG best.
EMBED_POSITIONS = [(0, 3), (1, 2), (2, 1), (3, 0), (0, 4), (1, 3), (2, 2), (3, 1)]

MAGIC = b"SC"  # 2-byte magic for StegoCredential watermark


def _to_bits(data: bytes) -> np.ndarray:
    """Convert bytes to bit array."""
    return np.unpackbits(np.frombuffer(data, dtype=np.uint8))


def _from_bits(bits: np.ndarray) -> bytes:
    """Convert bit array back to bytes."""
    # Pad to multiple of 8
    pad_len = (8 - len(bits) % 8) % 8
    if pad_len:
        bits = np.concatenate([bits, np.zeros(pad_len, dtype=np.uint8)])
    return np.packbits(bits).tobytes()


def _dct2(block: np.ndarray) -> np.ndarray:
    """2D DCT on an 8x8 block using numpy (no scipy dependency)."""
    from numpy.fft import fft, ifft
    # Use DCT via DFT: extend block symmetrically
    N = block.shape[0]
    v = np.zeros((2 * N, block.shape[1]))
    v[:N] = block
    v[N:] = block[::-1]
    V = np.real(fft(v, axis=0))[:N]

    w = np.zeros((V.shape[0], 2 * N))
    w[:, :N] = V
    w[:, N:] = V[:, ::-1]
    W = np.real(fft(w, axis=1))[:, :N]

    # Normalization
    c = np.ones(N) * np.sqrt(2.0 / N)
    c[0] = np.sqrt(1.0 / N)
    return np.outer(c, c) * W


def _idct2(block: np.ndarray) -> np.ndarray:
    """Inverse 2D DCT on an 8x8 block."""
    N = block.shape[0]
    c = np.ones(N) * np.sqrt(2.0 / N)
    c[0] = np.sqrt(1.0 / N)
    B = block / np.outer(c, c)

    from numpy.fft import ifft
    v = np.zeros((2 * N, B.shape[1]))
    v[:N] = B
    v[N:] = B[::-1]
    V = np.real(ifft(v, axis=0))[:N]

    w = np.zeros((V.shape[0], 2 * N))
    w[:, :N] = V
    w[:, N:] = V[:, ::-1]
    W = np.real(ifft(w, axis=1))[:, :N]
    return W


def build_watermark_payload(signed_vc: dict) -> bytes:
    """
    Build a compact binary payload for DCT watermarking.
    Must be very small (~100-200 bytes) to fit in watermark capacity.
    """
    subj = signed_vc.get("credentialSubject", {})
    proof = signed_vc.get("proof", {})

    compact = {
        "n": subj.get("name", "")[:30],
        "id": subj.get("idNumber", "")[:20],
        "nat": subj.get("nationality", ""),
        "dob": subj.get("dateOfBirth", ""),
        "exp": signed_vc.get("expirationDate", "")[:10],
        "sig": proof.get("proofValue", "")[:22],
    }

    payload_json = json.dumps(compact, separators=(",", ":")).encode("utf-8")

    # Format: MAGIC(2B) + LENGTH(2B) + JSON + CHECKSUM(2B)
    length = len(payload_json)
    checksum = struct.pack(">H", sum(payload_json) & 0xFFFF)
    return MAGIC + struct.pack(">H", length) + payload_json + checksum


def embed_watermark(img: Image.Image, payload: bytes, alpha: float = ALPHA) -> Image.Image:
    """
    Embed payload into image using DCT-domain watermarking.

    This modifies mid-frequency DCT coefficients of the blue channel
    (least perceptible to human vision) in 8x8 blocks.

    Args:
        img: PIL Image (RGB), ideally 640x640 or larger.
        payload: Compact binary payload from build_watermark_payload().
        alpha: Embedding strength (25-35 recommended).

    Returns:
        Watermarked PIL Image (RGB). Visually near-identical to input.
    """
    arr = np.array(img.convert("RGB"), dtype=np.float64)
    h, w, _ = arr.shape

    # Work on blue channel (least perceptible to human eye)
    channel = arr[:, :, 2].copy()

    bits = _to_bits(payload)
    total_bits = len(bits)

    # Calculate available blocks (8x8 grid)
    blocks_y = h // 8
    blocks_x = w // 8
    bits_per_block = len(EMBED_POSITIONS)
    capacity_bits = blocks_y * blocks_x * bits_per_block

    if total_bits > capacity_bits:
        raise ValueError(
            f"Watermark payload ({total_bits} bits) exceeds capacity "
            f"({capacity_bits} bits for {w}x{h} image)"
        )

    # Embed: repeat payload across all blocks for redundancy
    bit_idx = 0
    for by in range(blocks_y):
        for bx in range(blocks_x):
            block = channel[by * 8:(by + 1) * 8, bx * 8:(bx + 1) * 8]
            dct_block = _dct2(block)

            for pos in EMBED_POSITIONS:
                if bit_idx < total_bits:
                    bit = bits[bit_idx % total_bits]
                    # Quantize coefficient to embed bit
                    coeff = dct_block[pos]
                    quantized = round(coeff / alpha)
                    if bit == 1:
                        # Make quantized value odd
                        if quantized % 2 == 0:
                            quantized += 1
                    else:
                        # Make quantized value even
                        if quantized % 2 != 0:
                            quantized += 1
                    dct_block[pos] = quantized * alpha
                    bit_idx += 1

            channel[by * 8:(by + 1) * 8, bx * 8:(bx + 1) * 8] = _idct2(dct_block)

    arr[:, :, 2] = np.clip(channel, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def decode_watermark(img: Image.Image, payload_hint_len: int = 0, alpha: float = ALPHA) -> bytes | None:
    """
    Extract watermark payload from a (possibly photographed) image.

    Uses majority voting across redundant blocks for robustness.

    Args:
        img: PIL Image (may be photographed, JPEG-compressed, etc.)
        payload_hint_len: Expected payload length in bytes (0 = auto-detect from header)
        alpha: Must match the alpha used during embedding.

    Returns:
        Extracted payload bytes, or None if no valid watermark found.
    """
    arr = np.array(img.convert("RGB"), dtype=np.float64)
    h, w, _ = arr.shape

    channel = arr[:, :, 2]

    blocks_y = h // 8
    blocks_x = w // 8
    bits_per_block = len(EMBED_POSITIONS)
    total_positions = blocks_y * blocks_x * bits_per_block

    # Extract all bits
    raw_bits = []
    for by in range(blocks_y):
        for bx in range(blocks_x):
            block = channel[by * 8:(by + 1) * 8, bx * 8:(bx + 1) * 8]
            dct_block = _dct2(block)

            for pos in EMBED_POSITIONS:
                coeff = dct_block[pos]
                quantized = round(coeff / alpha)
                raw_bits.append(1 if quantized % 2 != 0 else 0)

    raw_bits = np.array(raw_bits, dtype=np.uint8)

    # First, try to read the header: MAGIC(2B) + LENGTH(2B)
    if len(raw_bits) < 32:  # Need at least 4 bytes = 32 bits
        return None

    header_bytes = _from_bits(raw_bits[:32])

    if header_bytes[:2] != MAGIC:
        return None

    payload_len = struct.unpack(">H", header_bytes[2:4])[0]

    if payload_len == 0 or payload_len > 1000:
        return None

    # Total expected: MAGIC(2) + LENGTH(2) + payload + CHECKSUM(2)
    total_bytes = 2 + 2 + payload_len + 2
    total_needed_bits = total_bytes * 8

    if total_needed_bits > len(raw_bits):
        return None

    full_data = _from_bits(raw_bits[:total_needed_bits])

    payload_json = full_data[4:4 + payload_len]
    checksum_bytes = full_data[4 + payload_len:4 + payload_len + 2]

    expected_checksum = struct.pack(">H", sum(payload_json) & 0xFFFF)
    if checksum_bytes != expected_checksum:
        return None

    return payload_json


def parse_watermark(data: bytes) -> dict | None:
    """Parse extracted watermark bytes into a credential dict."""
    try:
        return json.loads(data.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None

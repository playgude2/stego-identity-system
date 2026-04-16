"""
LSB (Least Significant Bit) steganography engine.

Each pixel has 3 colour channels (R, G, B), each 0-255.
The LSB of each channel contributes only 1/255 to the colour — invisible.
We overwrite LSBs with payload bits.

Capacity: (width * height * 3) // 8 bytes per image.
A 600x600 PNG -> 135,000 bytes capacity.

Payload format in image:
  [MAGIC 4B][VERSION 1B][LENGTH 4B][PAYLOAD NB]
  MAGIC   = b'VCID'
  VERSION = b'\x01'
  LENGTH  = big-endian uint32

CRITICAL: Always save output as PNG. JPEG re-encoding corrupts LSBs.
"""

import numpy as np
from PIL import Image

MAGIC = b'VCID'
VERSION = b'\x01'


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

    Raises:
        ValueError: If image is too small to hold the payload.
    """
    arr = np.array(img.convert('RGB'), dtype=np.uint8)
    h, w, _ = arr.shape

    header = MAGIC + VERSION + len(payload).to_bytes(4, 'big')
    full = header + payload

    max_bytes = (h * w * 3) // 8
    if len(full) > max_bytes:
        min_dim = int((len(full) * 8 / 3) ** 0.5) + 1
        raise ValueError(
            f"Image too small: need {len(full)} bytes, "
            f"have {max_bytes} bytes capacity. "
            f"Use image >= {min_dim}x{min_dim}px."
        )

    bits = np.unpackbits(np.frombuffer(full, dtype=np.uint8))

    flat = arr.flatten().astype(np.uint8)
    flat[:len(bits)] = (flat[:len(bits)] & np.uint8(0xFE)) | bits.astype(np.uint8)

    out_arr = flat.reshape(h, w, 3)
    return Image.fromarray(out_arr, 'RGB')


def decode_lsb(img: Image.Image) -> bytes | None:
    """
    Extract hidden payload from image.

    Returns:
        Raw payload bytes if a valid VCID credential is found, else None.

    Raises:
        ValueError: If magic found but version is unsupported.
    """
    flat = np.array(img.convert('RGB'), dtype=np.uint8).flatten()

    # Extract first 9 bytes = MAGIC(4) + VERSION(1) + LENGTH(4)
    header_bits = (flat[:72] & np.uint8(1)).astype(np.uint8)
    header_bytes = np.packbits(header_bits).tobytes()

    if header_bytes[:4] != MAGIC:
        return None

    version = header_bytes[4]
    if version != 1:
        raise ValueError(f"Unsupported credential version: {version}")

    payload_len = int.from_bytes(header_bytes[5:9], 'big')

    if payload_len == 0 or payload_len > 500_000:
        return None

    bits_needed = 72 + payload_len * 8
    if bits_needed > len(flat):
        return None

    all_bits = (flat[:bits_needed] & np.uint8(1)).astype(np.uint8)
    all_bytes = np.packbits(all_bits).tobytes()

    return all_bytes[9:9 + payload_len]


def measure_psnr(original: Image.Image, stego: Image.Image) -> float:
    """
    Measure Peak Signal-to-Noise Ratio between original and stego image.
    PSNR > 45 dB means visually indistinguishable.
    """
    orig = np.array(original.convert('RGB'), dtype=np.float64)
    steg = np.array(stego.convert('RGB'), dtype=np.float64)
    mse = np.mean((orig - steg) ** 2)
    if mse == 0:
        return float('inf')
    return float(10 * np.log10(255.0 ** 2 / mse))

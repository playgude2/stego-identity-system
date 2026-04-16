import pytest
import numpy as np
from PIL import Image

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shared.lsb import embed_lsb, decode_lsb, measure_psnr, capacity_bytes


def make_img(w=512, h=512) -> Image.Image:
    arr = np.random.randint(0, 255, (h, w, 3), dtype=np.uint8)
    return Image.fromarray(arr, 'RGB')


def test_round_trip_small():
    img = make_img()
    payload = b"Hello steganography!"
    stego = embed_lsb(img, payload)
    assert decode_lsb(stego) == payload


def test_round_trip_large():
    img = make_img(800, 800)
    payload = bytes(range(256)) * 50  # 12.8KB
    stego = embed_lsb(img, payload)
    assert decode_lsb(stego) == payload


def test_psnr_above_threshold():
    img = make_img()
    stego = embed_lsb(img, b"test payload for psnr check")
    psnr = measure_psnr(img, stego)
    assert psnr > 45.0, f"PSNR too low: {psnr:.1f}dB"


def test_non_credential_returns_none():
    img = make_img()
    assert decode_lsb(img) is None


def test_capacity_check():
    img = make_img(100, 100)
    cap = capacity_bytes(img)
    assert cap == (100 * 100 * 3) // 8

    big_payload = bytes(cap + 1)
    with pytest.raises(ValueError, match="too small"):
        embed_lsb(img, big_payload)


def test_binary_data_preserved():
    img = make_img()
    payload = bytes(range(256))
    stego = embed_lsb(img, payload)
    assert decode_lsb(stego) == payload

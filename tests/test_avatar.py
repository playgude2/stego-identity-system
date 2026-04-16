"""
Unit tests for the avatar generation module.
Tests backend registry, proof building, and cartoon filter (offline).
DiceBear tests are network-gated.
"""

import io
import sys
import os
import pytest
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shared.avatar import (
    get_backend,
    available_backends,
    build_avatar_style_proof,
    DiceBearBackend,
    CartoonBackend,
    MultiavatarBackend,
    RoboHashBackend,
    BoringAvatarsBackend,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_test_png(width=640, height=640) -> bytes:
    """Create a random PNG image as bytes."""
    arr = np.random.randint(0, 255, (height, width, 3), dtype=np.uint8)
    img = Image.fromarray(arr, "RGB")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Registry tests
# ---------------------------------------------------------------------------

def test_available_backends():
    backends = available_backends()
    assert "dicebear" in backends
    assert "cartoon" in backends


def test_get_backend_dicebear():
    backend = get_backend("dicebear")
    assert isinstance(backend, DiceBearBackend)


def test_get_backend_cartoon():
    backend = get_backend("cartoon")
    assert isinstance(backend, CartoonBackend)


def test_get_backend_unknown_raises():
    with pytest.raises(ValueError, match="Unknown avatar backend"):
        get_backend("nonexistent")


# ---------------------------------------------------------------------------
# Supported styles
# ---------------------------------------------------------------------------

def test_dicebear_supported_styles():
    backend = DiceBearBackend()
    styles = backend.supported_styles()
    assert "avataaars" in styles
    assert "pixel-art" in styles
    assert len(styles) == 7


def test_cartoon_supported_styles():
    backend = CartoonBackend()
    styles = backend.supported_styles()
    assert "cartoon" in styles
    assert "sketch" in styles
    assert "oil-paint" in styles
    assert len(styles) == 3


# ---------------------------------------------------------------------------
# Cartoon backend (offline, no network needed)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_cartoon_filter_produces_640x640():
    selfie_bytes = _make_test_png(400, 400)
    backend = CartoonBackend()
    result = await backend.generate(selfie_bytes, style="cartoon", size=640)
    assert result.size == (640, 640)
    assert result.mode == "RGB"


@pytest.mark.asyncio
async def test_sketch_filter_produces_640x640():
    selfie_bytes = _make_test_png(400, 400)
    backend = CartoonBackend()
    result = await backend.generate(selfie_bytes, style="sketch", size=640)
    assert result.size == (640, 640)
    assert result.mode == "RGB"


@pytest.mark.asyncio
async def test_oil_paint_filter_produces_640x640():
    selfie_bytes = _make_test_png(400, 400)
    backend = CartoonBackend()
    result = await backend.generate(selfie_bytes, style="oil-paint", size=640)
    assert result.size == (640, 640)
    assert result.mode == "RGB"


@pytest.mark.asyncio
async def test_cartoon_unsupported_style_raises():
    selfie_bytes = _make_test_png()
    backend = CartoonBackend()
    with pytest.raises(ValueError, match="not supported"):
        await backend.generate(selfie_bytes, style="watercolor")


@pytest.mark.asyncio
async def test_cartoon_invalid_image_raises():
    backend = CartoonBackend()
    with pytest.raises(ValueError, match="Cannot decode"):
        await backend.generate(b"not-an-image", style="cartoon")


# ---------------------------------------------------------------------------
# Avatar style proof
# ---------------------------------------------------------------------------

def test_build_proof_structure():
    selfie_bytes = _make_test_png()
    avatar_img = Image.fromarray(
        np.random.randint(0, 255, (640, 640, 3), dtype=np.uint8), "RGB"
    )

    proof = build_avatar_style_proof(
        style="avataaars",
        backend="dicebear",
        selfie_bytes=selfie_bytes,
        avatar_img=avatar_img,
    )

    assert proof["style"] == "avataaars"
    assert proof["backend"] == "dicebear"
    assert proof["selfieDigest"].startswith("sha256:")
    assert proof["avatarDigest"].startswith("sha256:")
    assert len(proof["selfieDigest"]) == 7 + 64  # "sha256:" + 64 hex chars
    assert len(proof["avatarDigest"]) == 7 + 64


def test_proof_selfie_digest_deterministic():
    selfie_bytes = _make_test_png()
    avatar_img = Image.fromarray(
        np.random.randint(0, 255, (640, 640, 3), dtype=np.uint8), "RGB"
    )

    proof1 = build_avatar_style_proof("a", "b", selfie_bytes, avatar_img)
    proof2 = build_avatar_style_proof("a", "b", selfie_bytes, avatar_img)

    assert proof1["selfieDigest"] == proof2["selfieDigest"]


def test_proof_avatar_digest_deterministic():
    selfie_bytes = _make_test_png()
    avatar_img = Image.fromarray(
        np.zeros((640, 640, 3), dtype=np.uint8), "RGB"
    )

    proof1 = build_avatar_style_proof("a", "b", selfie_bytes, avatar_img)
    proof2 = build_avatar_style_proof("a", "b", selfie_bytes, avatar_img)

    assert proof1["avatarDigest"] == proof2["avatarDigest"]


def test_different_selfies_different_digests():
    selfie1 = _make_test_png()
    selfie2 = _make_test_png()
    avatar_img = Image.fromarray(
        np.zeros((640, 640, 3), dtype=np.uint8), "RGB"
    )

    proof1 = build_avatar_style_proof("a", "b", selfie1, avatar_img)
    proof2 = build_avatar_style_proof("a", "b", selfie2, avatar_img)

    assert proof1["selfieDigest"] != proof2["selfieDigest"]


# ---------------------------------------------------------------------------
# New backends: registry tests
# ---------------------------------------------------------------------------

def test_all_backends_registered():
    backends = available_backends()
    assert "dicebear" in backends
    assert "cartoon" in backends
    assert "multiavatar" in backends
    assert "robohash" in backends
    assert "boringavatars" in backends


def test_get_multiavatar_backend():
    backend = get_backend("multiavatar")
    assert isinstance(backend, MultiavatarBackend)
    assert "default" in backend.supported_styles()


def test_get_robohash_backend():
    backend = get_backend("robohash")
    assert isinstance(backend, RoboHashBackend)
    styles = backend.supported_styles()
    assert "robots" in styles
    assert "monsters" in styles
    assert "cats" in styles
    assert len(styles) == 5


def test_get_boringavatars_backend():
    backend = get_backend("boringavatars")
    assert isinstance(backend, BoringAvatarsBackend)
    styles = backend.supported_styles()
    assert "beam" in styles
    assert "marble" in styles
    assert len(styles) == 5


def test_robohash_unsupported_style():
    backend = RoboHashBackend()
    with pytest.raises(ValueError, match="not supported"):
        import asyncio
        asyncio.get_event_loop().run_until_complete(
            backend.generate(b"test", style="invalid")
        )


def test_boringavatars_unsupported_style():
    backend = BoringAvatarsBackend()
    with pytest.raises(ValueError, match="not supported"):
        import asyncio
        asyncio.get_event_loop().run_until_complete(
            backend.generate(b"test", style="invalid")
        )


def test_boringavatars_svg_fallback():
    """Test the SVG fallback produces a valid image when cairosvg is unavailable."""
    img = BoringAvatarsBackend._svg_fallback("abc123def456", 640)
    assert img.size == (640, 640)
    assert img.mode == "RGB"

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import os

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shared.crypto import sign_vc, verify_vc_signature, pack_payload, unpack_payload
from shared.vc_builder import build_vc


def make_keypair():
    priv = Ed25519PrivateKey.generate()
    pub = priv.public_key()
    return priv, pub


def make_test_vc():
    return build_vc(
        holder_did="did:test:abc",
        issuer_did="did:test:issuer",
        name="Test User",
        dob="1990-01-01",
        id_number="TEST123",
        face_embedding=[0.1] * 512,
    )


def test_sign_and_verify():
    priv, pub = make_keypair()
    vc = make_test_vc()
    signed = sign_vc(vc, priv, "did:test:issuer")
    assert "proof" in signed
    assert verify_vc_signature(signed, pub) is True


def test_tampered_vc_fails():
    priv, pub = make_keypair()
    vc = make_test_vc()
    signed = sign_vc(vc, priv, "did:test:issuer")
    signed["credentialSubject"]["name"] = "Hacker"
    assert verify_vc_signature(signed, pub) is False


def test_pack_unpack_roundtrip():
    priv, pub = make_keypair()
    aes_key = os.urandom(32)
    vc = sign_vc(make_test_vc(), priv, "did:test:issuer")
    payload = pack_payload(vc, aes_key)
    recovered = unpack_payload(payload, aes_key)
    assert recovered["credentialSubject"]["name"] == "Test User"


def test_wrong_key_fails():
    priv, _ = make_keypair()
    aes_key = os.urandom(32)
    wrong_key = os.urandom(32)
    vc = sign_vc(make_test_vc(), priv, "did:test:issuer")
    payload = pack_payload(vc, aes_key)
    with pytest.raises(ValueError, match="Decryption failed"):
        unpack_payload(payload, wrong_key)


def test_payload_size_is_reasonable():
    priv, _ = make_keypair()
    aes_key = os.urandom(32)
    vc = sign_vc(make_test_vc(), priv, "did:test:issuer")
    payload = pack_payload(vc, aes_key)
    assert len(payload) < 8192, f"Payload too large: {len(payload)} bytes"

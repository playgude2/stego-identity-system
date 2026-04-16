"""One-time key generation script for the Stego Identity System."""

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import (
    Encoding, PrivateFormat, PublicFormat, NoEncryption
)
import os

private_key = Ed25519PrivateKey.generate()
public_key = private_key.public_key()

priv_bytes = private_key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
pub_bytes = public_key.public_bytes(Encoding.Raw, PublicFormat.Raw)
aes_key = os.urandom(32)

print("# Add these to your .env files\n")
print(f"ISSUER_PRIVATE_KEY_HEX={priv_bytes.hex()}")
print(f"ISSUER_PUBLIC_KEY_HEX={pub_bytes.hex()}")
print(f"AES_KEY_HEX={aes_key.hex()}")
print(f"ISSUER_DID=did:key:z6Mk{pub_bytes.hex()[:20]}")

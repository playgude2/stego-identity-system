from pathlib import Path
from pydantic_settings import BaseSettings
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

# Resolve .env from project root (parent of shared/)
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_ENV_FILE = _PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    issuer_did: str = "did:key:z6Mk..."
    issuer_private_key_hex: str = ""
    issuer_public_key_hex: str = ""
    aes_key_hex: str = ""
    face_threshold: float = 0.65
    max_image_mb: int = 10
    frontend_url: str = "http://localhost:3000"
    sentry_dsn: str = ""

    class Config:
        env_file = str(_ENV_FILE)
        extra = "ignore"


settings = Settings()


def get_aes_key() -> bytes:
    return bytes.fromhex(settings.aes_key_hex)


def get_issuer_private_key() -> Ed25519PrivateKey:
    raw = bytes.fromhex(settings.issuer_private_key_hex)
    return Ed25519PrivateKey.from_private_bytes(raw)


def get_issuer_public_key() -> Ed25519PublicKey:
    raw = bytes.fromhex(settings.issuer_public_key_hex)
    return Ed25519PublicKey.from_public_bytes(raw)

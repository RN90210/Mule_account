"""
Security utilities — Fernet symmetric encryption & SHA256 hashing.
"""

import hashlib
import os

from cryptography.fernet import Fernet
from dotenv import load_dotenv

load_dotenv()

_KEY: str | None = os.getenv("MULE_ENCRYPTION_KEY")


def generate_key() -> str:
    """Generate a new Fernet key and print it. Run once to populate .env."""
    key = Fernet.generate_key().decode()
    print(f"MULE_ENCRYPTION_KEY={key}")
    return key


def _get_fernet() -> Fernet:
    if not _KEY:
        raise RuntimeError(
            "MULE_ENCRYPTION_KEY not set. Run `python -c "
            "\"from services.security import generate_key; generate_key()\"` "
            "and add the key to .env"
        )
    return Fernet(_KEY.encode())


def encrypt_file(filepath: str) -> str:
    """Encrypt *filepath* in-place → saves ``<filepath>.enc``, deletes original.

    Returns the path of the encrypted file.
    """
    fernet = _get_fernet()
    with open(filepath, "rb") as f:
        data = f.read()
    encrypted = fernet.encrypt(data)
    enc_path = filepath + ".enc"
    with open(enc_path, "wb") as f:
        f.write(encrypted)
    os.remove(filepath)
    return enc_path


def decrypt_to_memory(enc_filepath: str) -> bytes:
    """Decrypt an ``.enc`` file and return the raw bytes (never touches disk)."""
    fernet = _get_fernet()
    with open(enc_filepath, "rb") as f:
        encrypted = f.read()
    return fernet.decrypt(encrypted)


def hash_file(filepath: str) -> str:
    """Return the SHA-256 hex digest of *filepath*."""
    sha = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha.update(chunk)
    return sha.hexdigest()


def verify_hash(filepath: str, expected_hash: str) -> bool:
    """Return ``True`` if the SHA-256 of *filepath* matches *expected_hash*."""
    return hash_file(filepath) == expected_hash


if __name__ == "__main__":
    generate_key()

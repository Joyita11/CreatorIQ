"""Small Fernet wrapper for OAuth tokens stored in the application database."""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.config import SECRET_KEY


def _fernet() -> Fernet:
    # Derive a dedicated Fernet key so the application's signing key is never
    # used directly as an encryption key.
    material = hashlib.sha256((SECRET_KEY + ":creatoriq-oauth-v1").encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(material))


def encrypt_token(value: str) -> str:
    return _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_token(value: str) -> str:
    try:
        return _fernet().decrypt(value.encode("ascii")).decode("utf-8")
    except (InvalidToken, UnicodeError) as exc:
        raise ValueError("The saved platform token cannot be decrypted. Reconnect the account.") from exc

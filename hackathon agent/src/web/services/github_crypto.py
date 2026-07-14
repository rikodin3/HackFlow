import hmac
import hashlib
from src.web.auth.service import encrypt_secret, decrypt_secret

def encrypt_token(token: str) -> str:
    """Encrypts a token using the configured 2FA symmetric key."""
    return encrypt_secret(token)

def decrypt_token(encrypted_token: str) -> str:
    """Decrypts an encrypted token."""
    return decrypt_secret(encrypted_token)

def verify_github_signature(payload_body: bytes, signature_header: str, secret: str) -> bool:
    """Verifies that the signature in the webhook header matches the expected HMAC of the payload."""
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(
        secret.encode("utf-8"),
        payload_body,
        hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature_header)

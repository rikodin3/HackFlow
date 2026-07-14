"""Authentication and cryptography helper services."""

from datetime import datetime, timedelta, timezone
import logging
from typing import Optional
import uuid
import bcrypt
from cryptography.fernet import Fernet
import jwt
import pyotp

from src.web.config import settings

logger = logging.getLogger(__name__)


def hash_password(password: str) -> str:
    """Generate a bcrypt hash of the password."""
    pwd_bytes = password.encode('utf-8')
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(pwd_bytes, salt)
    return hashed.decode('utf-8')


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against the stored bcrypt hash."""
    if not hashed_password:
        return False
    try:
        return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))
    except Exception as e:
        logger.error(f"Password verification failed: {e}")
        return False


# --- JWT Token Helpers ---

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create a short-lived JWT access token."""
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update({
        "jti": str(uuid.uuid4()),
        "exp": expire,
        "iat": now,
        "nbf": now,
        "type": "access"
    })
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_refresh_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create a long-lived JWT refresh token."""
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

    to_encode.update({
        "jti": str(uuid.uuid4()),
        "exp": expire,
        "iat": now,
        "nbf": now,
        "type": "refresh"
    })
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_token(token: str) -> Optional[dict]:
    """Decode and validate a JWT token. Returns claims if valid, otherwise None."""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return payload
    except jwt.PyJWTError as e:
        logger.debug(f"JWT decode failed: {e}")
        return None


# --- 2FA / TOTP Helpers ---

def _get_fernet() -> Fernet:
    """Initialize a Fernet cipher with the validated configured key."""
    return Fernet(settings.SECURITY_2FA_KEY.encode())


def generate_totp_secret() -> str:
    """Generate a random base32 seed for TOTP."""
    return pyotp.random_base32()


def get_totp_uri(secret: str, email: str) -> str:
    """Generate a standard provisioning URI for QR code integration."""
    return pyotp.totp.TOTP(secret).provisioning_uri(
        name=email,
        issuer_name="HackFlow"
    )


def verify_totp(secret: str, code: str) -> bool:
    """Verify a 6-digit TOTP code against the secret key (handles 30s drift)."""
    if not secret or not code:
        return False
    totp = pyotp.totp.TOTP(secret)
    return totp.verify(code, valid_window=1)


def encrypt_secret(secret: str) -> str:
    """Encrypt a secret string (e.g. TOTP seed) before database persistence."""
    if not secret:
        return ""
    fernet = _get_fernet()
    return fernet.encrypt(secret.encode()).decode()


def decrypt_secret(encrypted_secret: str) -> str:
    """Decrypt an encrypted secret string (e.g. TOTP seed) from database."""
    if not encrypted_secret:
        return ""
    try:
        fernet = _get_fernet()
        return fernet.decrypt(encrypted_secret.encode()).decode()
    except Exception as e:
        logger.error(f"Symmetric decryption failed: {e}")
        return ""

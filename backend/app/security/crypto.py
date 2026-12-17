import hashlib
import hmac
import json
import secrets
from typing import Any
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError
from cryptography.fernet import Fernet, InvalidToken
from app.core.config import get_settings


_ph = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2)


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _ph.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    return _ph.check_needs_rehash(password_hash)


def hash_token(token: str) -> str:
    settings = get_settings()
    return hmac.new(
        settings.SESSION_SECRET.encode("utf-8"),
        token.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def generate_secure_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def generate_short_handover_code() -> str:
    # 8-character unambiguous uppercase alphanumeric code (e.g., FB-XXXX-XXXX)
    alphabet = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
    part1 = "".join(secrets.choice(alphabet) for _ in range(4))
    part2 = "".join(secrets.choice(alphabet) for _ in range(4))
    return f"FB-{part1}-{part2}"


def sha256_hex(data: bytes | str) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def _get_fernet() -> Fernet:
    key = get_settings().EVIDENCE_ENCRYPTION_KEY.encode("utf-8")
    return Fernet(key)


def encrypt_json_payload(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return _get_fernet().encrypt(raw).decode("utf-8")


def decrypt_json_payload(token: str) -> dict[str, Any]:
    try:
        raw = _get_fernet().decrypt(token.encode("utf-8"))
        return json.loads(raw.decode("utf-8"))
    except (InvalidToken, json.JSONDecodeError) as exc:
        raise ValueError("Unable to decrypt private payload") from exc


def sign_file_access(file_id: str, expires_ts: int) -> str:
    secret = get_settings().FILE_SIGNING_SECRET.encode("utf-8")
    msg = f"{file_id}:{expires_ts}".encode("utf-8")
    return hmac.new(secret, msg, hashlib.sha256).hexdigest()


def verify_file_signature(file_id: str, expires_ts: int, signature: str, now_ts: int) -> bool:
    if expires_ts < now_ts:
        return False
    expected = sign_file_access(file_id, expires_ts)
    return hmac.compare_digest(expected, signature)

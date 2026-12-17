from pathlib import Path
import time
import uuid
from app.core.config import get_settings
from app.security.crypto import sign_file_access


def _ensure_local_dir() -> Path:
    root = Path(get_settings().STORAGE_LOCAL_DIR).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def save_private_object(data: bytes, extension: str, prefix: str = "items") -> str:
    root = _ensure_local_dir()
    sub = root / prefix
    sub.mkdir(parents=True, exist_ok=True)
    object_name = f"{uuid.uuid4().hex}.{extension}"
    storage_key = f"{prefix}/{object_name}"
    target = (root / storage_key).resolve()
    if not str(target).startswith(str(root)):
        raise ValueError("Invalid storage path")
    target.write_bytes(data)
    return storage_key


def read_private_object(storage_key: str) -> bytes:
    root = _ensure_local_dir()
    target = (root / storage_key).resolve()
    if not str(target).startswith(str(root)) or not target.exists():
        raise FileNotFoundError("Stored file not found")
    return target.read_bytes()


def delete_private_object(storage_key: str) -> None:
    root = _ensure_local_dir()
    target = (root / storage_key).resolve()
    if str(target).startswith(str(root)) and target.exists():
        target.unlink()


def build_expiring_file_url(file_id: str, ttl_seconds: int = 300) -> str:
    expires_ts = int(time.time()) + ttl_seconds
    sig = sign_file_access(file_id, expires_ts)
    prefix = get_settings().API_PREFIX
    return f"{prefix}/files/{file_id}?expires={expires_ts}&sig={sig}"

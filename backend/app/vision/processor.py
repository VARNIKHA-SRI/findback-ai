import io
from dataclasses import dataclass
import cv2
import imagehash
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError
from app.core.config import get_settings
from app.security.crypto import sha256_hex


ALLOWED_IMAGE_FORMATS = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}


@dataclass
class ProcessedImageResult:
    sanitized_bytes: bytes
    mime_type: str
    extension: str
    width: int
    height: int
    phash: str
    dhash: str
    histogram: list[float]
    sha256_digest: str


def validate_and_process_image(raw_bytes: bytes) -> ProcessedImageResult:
    settings = get_settings()
    if not raw_bytes:
        raise ValueError("Uploaded image file is empty.")
    if len(raw_bytes) > settings.MAX_UPLOAD_BYTES:
        raise ValueError(f"Image exceeds maximum allowed size of {settings.MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")

    # Guard against decompression bombs
    Image.MAX_IMAGE_PIXELS = settings.MAX_IMAGE_PIXELS

    try:
        with Image.open(io.BytesIO(raw_bytes)) as verify_img:
            verify_img.verify()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        raise ValueError("Invalid or potentially unsafe image file.") from exc

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            fmt = (img.format or "").upper()
            if fmt not in ALLOWED_IMAGE_FORMATS:
                raise ValueError("Unsupported image format. Only JPEG, PNG, and WEBP are allowed.")

            # Apply EXIF orientation safely then strip all EXIF/metadata by re-encoding
            img = ImageOps.exif_transpose(img)
            w, h = img.size
            if w <= 0 or h <= 0:
                raise ValueError("Image has invalid dimensions.")
            if w > settings.MAX_IMAGE_DIMENSION or h > settings.MAX_IMAGE_DIMENSION:
                img.thumbnail((settings.MAX_IMAGE_DIMENSION, settings.MAX_IMAGE_DIMENSION), Image.Resampling.LANCZOS)

            # Resize a working copy to <= 1200px for sanitized storage
            storage_img = img.convert("RGB")
            storage_img.thumbnail((1200, 1200), Image.Resampling.LANCZOS)
            out_buf = io.BytesIO()
            if fmt == "PNG":
                storage_img.save(out_buf, format="PNG", optimize=True)
                ext = "png"
                mime = "image/png"
            elif fmt == "WEBP":
                storage_img.save(out_buf, format="WEBP", quality=88, method=4)
                ext = "webp"
                mime = "image/webp"
            else:
                storage_img.save(out_buf, format="JPEG", quality=88, optimize=True)
                ext = "jpg"
                mime = "image/jpeg"

            sanitized_bytes = out_buf.getvalue()
            final_w, final_h = storage_img.size

            # Perceptual hashes (64-bit)
            phash_val = str(imagehash.phash(storage_img))
            dhash_val = str(imagehash.dhash(storage_img))

            # HSV colour histogram via OpenCV (H: 16 bins, S: 8 bins -> 128-dim L1-normalized)
            rgb_arr = np.array(storage_img)
            hsv_arr = cv2.cvtColor(rgb_arr, cv2.COLOR_RGB2HSV)
            hist = cv2.calcHist([hsv_arr], [0, 1], None, [16, 8], [0, 180, 0, 256])
            cv2.normalize(hist, hist, alpha=1.0, norm_type=cv2.NORM_L1)
            hist_list = [round(float(x), 6) for x in hist.flatten().tolist()]

            return ProcessedImageResult(
                sanitized_bytes=sanitized_bytes,
                mime_type=mime,
                extension=ext,
                width=final_w,
                height=final_h,
                phash=phash_val,
                dhash=dhash_val,
                histogram=hist_list,
                sha256_digest=sha256_hex(sanitized_bytes),
            )
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Failed to process uploaded image.") from exc


def compute_image_similarity(
    phash_a: str,
    dhash_a: str,
    hist_a: list[float],
    phash_b: str,
    dhash_b: str,
    hist_b: list[float],
) -> tuple[float, dict]:
    """
    Compute visual similarity between two processed item images in [0, 1].
    Combines 60% perceptual hash similarity (avg of pHash & dHash normalized Hamming)
    and 40% HSV colour histogram similarity (Bhattacharyya coefficient).
    Note: Perceptual hashing identifies visually similar or near-duplicate photos;
    it does not prove ownership or reliably identify objects across extreme angle changes.
    """
    ha = imagehash.hex_to_hash(phash_a)
    hb = imagehash.hex_to_hash(phash_b)
    phash_dist = int(ha - hb)
    phash_sim = max(0.0, 1.0 - (phash_dist / 64.0))

    da = imagehash.hex_to_hash(dhash_a)
    db = imagehash.hex_to_hash(dhash_b)
    dhash_dist = int(da - db)
    dhash_sim = max(0.0, 1.0 - (dhash_dist / 64.0))

    combined_hash_sim = 0.70 * phash_sim + 0.30 * dhash_sim

    arr_a = np.array(hist_a, dtype=np.float32)
    arr_b = np.array(hist_b, dtype=np.float32)
    if arr_a.sum() <= 0 or arr_b.sum() <= 0 or arr_a.shape != arr_b.shape:
        hist_sim = 0.0
    else:
        # OpenCV Bhattacharyya distance in [0, 1], where 0 is identical
        bhat_dist = float(cv2.compareHist(arr_a, arr_b, cv2.HISTCMP_BHATTACHARYYA))
        hist_sim = max(0.0, min(1.0, 1.0 - bhat_dist))

    overall = max(0.0, min(1.0, 0.60 * combined_hash_sim + 0.40 * hist_sim))
    details = {
        "phash_hamming_distance": phash_dist,
        "phash_similarity": round(phash_sim, 4),
        "dhash_hamming_distance": dhash_dist,
        "dhash_similarity": round(dhash_sim, 4),
        "hsv_histogram_similarity": round(hist_sim, 4),
        "caveat": "Perceptual hashing detects visual similarity/near-duplicates, not proof of ownership.",
    }
    return round(overall, 4), details

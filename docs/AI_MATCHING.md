# AI Matching & Computer Vision Engine

Implemented in `backend/app/matching/engine.py` and `backend/app/vision/processor.py` (`MODEL_VERSION = "findback-ml-v1.0"`).

## 1. Signal Components

| Component | Default Weight | Algorithm & Implementation |
| --- | --- | --- |
| **Text Similarity** | 30% | Unicode NFKC normalization (preserving Tamil `\u0B80-\u0BFF` & English), `TfidfVectorizer` word n-grams `(1,2)` + char_wb n-grams `(3,5)` cosine similarity, plus `RapidFuzz` `token_set_ratio` & `WRatio` for item name and brand. |
| **Category Compatibility** | 20% | Exact match (`1.0`), documented related pairs e.g. `mobile_phones`/`electronics` (`0.45`), incompatible (`0.0` with overall score capped at `<= 35.0`). |
| **Image Similarity** | 20% | Validated JPEG/PNG/WEBP decoded via Pillow (`MAX_IMAGE_PIXELS=16M`, EXIF stripped). Computes 64-bit `pHash` & `dHash` Hamming similarity (60%) + OpenCV HSV 2D histogram `(16x8)` Bhattacharyya similarity (40%). |
| **Location Similarity** | 15% | Campus isolation check (`0.05` across campuses), same zone (`1.0`), adjacent zone graph (`0.78`), or smooth Haversine distance decay `exp(-d / 450m)`. |
| **Time Similarity** | 10% | Compatible found-after-lost window (`1.0` within 24h, smooth decay to 30 days) with `-12h` uncertainty tolerance (`0.75`) so slightly misremembered times are not dropped blindly. |
| **Colour Similarity** | 5% | Normalized synonym & Tamil/English colour mapping (`கருப்பு`/`charcoal` → `black`, `navy blue` → `blue`) + related-tone partial credit. |

## 2. Proportional Missing-Signal Redistribution

When an optional signal (such as `image`) is absent on either report:
- `image` is recorded in `missing_signals` (no placeholder score is fabricated).
- Remaining available weights sum to `0.80` and are scaled proportionally by `1 / 0.80` so `sum(weight_effective) == 1.0`.

## 3. Ranking Bands & Caveats

- `85.0 – 100.0`: `strong_candidate`
- `65.0 – 84.99`: `potential_candidate`
- `< 65.0`: `low_relevance`

> **Important:** Scores are ranking heuristics for candidate discovery, not calibrated ownership probabilities. Perceptual hashing detects visually similar or near-duplicate photos and cannot verify ownership across arbitrary angles.

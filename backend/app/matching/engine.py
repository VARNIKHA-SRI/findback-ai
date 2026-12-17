from dataclasses import dataclass
from datetime import datetime, timezone
import math
import re
import unicodedata
import uuid
from rapidfuzz import fuzz
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.models.auth_models import LocationZone
from app.models.domain_models import FoundReport, ItemImage, LostReport, Match, MatchComponent
from app.vision.processor import compute_image_similarity


MODEL_VERSION = "findback-ml-v1.0"

ITEM_CATEGORIES = [
    "mobile_phones",
    "laptops",
    "wallets",
    "bags",
    "keys",
    "books",
    "electronics",
    "accessories",
    "identity_documents",
    "other_items",
]

CATEGORY_COMPATIBILITY: dict[tuple[str, str], float] = {
    ("mobile_phones", "electronics"): 0.45,
    ("laptops", "electronics"): 0.45,
    ("accessories", "electronics"): 0.35,
    ("wallets", "bags"): 0.25,
    ("wallets", "accessories"): 0.30,
    ("wallets", "identity_documents"): 0.35,
    ("bags", "accessories"): 0.25,
    ("keys", "accessories"): 0.30,
    ("books", "other_items"): 0.25,
    ("accessories", "other_items"): 0.25,
    ("electronics", "other_items"): 0.20,
}

COLOUR_GROUPS: dict[str, str] = {
    "black": "black",
    "charcoal": "black",
    "matte black": "black",
    "jet black": "black",
    "obsidian": "black",
    "dark": "black",
    "karuppu": "black",
    "கருப்பு": "black",
    "white": "white",
    "ivory": "white",
    "cream": "white",
    "off white": "white",
    "vellai": "white",
    "வெள்ளை": "white",
    "grey": "grey",
    "gray": "grey",
    "silver": "grey",
    "ash": "grey",
    "space grey": "grey",
    "slate": "grey",
    "blue": "blue",
    "navy": "blue",
    "navy blue": "blue",
    "sky blue": "blue",
    "cobalt": "blue",
    "neelam": "blue",
    "நீலம்": "blue",
    "red": "red",
    "maroon": "red",
    "crimson": "red",
    "burgundy": "red",
    "sivappu": "red",
    "சிவப்பு": "red",
    "green": "green",
    "olive": "green",
    "emerald": "green",
    "pachai": "green",
    "பச்சை": "green",
    "yellow": "yellow",
    "gold": "yellow",
    "golden": "yellow",
    "manjal": "yellow",
    "மஞ்சள்": "yellow",
    "orange": "orange",
    "brown": "brown",
    "tan": "brown",
    "khaki": "brown",
    "leather": "brown",
    "purple": "purple",
    "violet": "purple",
    "pink": "pink",
    "rose": "pink",
    "rose gold": "pink",
    "multicolour": "multi",
    "multicolor": "multi",
}

RELATED_COLOUR_GROUPS: dict[tuple[str, str], float] = {
    ("black", "grey"): 0.45,
    ("black", "blue"): 0.25,
    ("grey", "white"): 0.35,
    ("red", "pink"): 0.40,
    ("red", "brown"): 0.30,
    ("yellow", "orange"): 0.40,
    ("yellow", "brown"): 0.30,
    ("blue", "green"): 0.25,
}


def normalize_text(text: str) -> str:
    """
    Normalize English and Tamil Unicode text cleanly while preserving Tamil script (\u0B80-\u0BFF).
    """
    if not text:
        return ""
    norm = unicodedata.normalize("NFKC", text).lower()
    # Keep word chars, spaces, and Tamil unicode block
    norm = re.sub(r"[^\w\s\u0B80-\u0BFF-]", " ", norm)
    norm = re.sub(r"\s+", " ", norm).strip()
    return norm


def normalize_colour(colour: str) -> str:
    cleaned = normalize_text(colour)
    if cleaned in COLOUR_GROUPS:
        return COLOUR_GROUPS[cleaned]
    for token in cleaned.split():
        if token in COLOUR_GROUPS:
            return COLOUR_GROUPS[token]
    return cleaned


def compute_text_similarity(
    lost_name: str,
    lost_desc: str,
    lost_brand: str | None,
    found_name: str,
    found_desc: str,
    found_brand: str | None,
) -> tuple[float, dict]:
    text_a = normalize_text(f"{lost_name} {lost_brand or ''} {lost_desc}")
    text_b = normalize_text(f"{found_name} {found_brand or ''} {found_desc}")
    if not text_a or not text_b:
        return 0.0, {"tfidf_word": 0.0, "tfidf_char": 0.0, "fuzzy_name": 0.0, "brand_similarity": None}

    # Word n-gram TF-IDF cosine similarity
    try:
        word_vec = TfidfVectorizer(ngram_range=(1, 2), token_pattern=r"(?u)[\w\u0B80-\u0BFF]+")
        w_mat = word_vec.fit_transform([text_a, text_b])
        word_cos = float(cosine_similarity(w_mat[0:1], w_mat[1:2])[0][0])
    except ValueError:
        word_cos = 0.0

    # Character n-gram TF-IDF cosine similarity (handles morphology & Tamil/English variations)
    try:
        char_vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))
        c_mat = char_vec.fit_transform([text_a, text_b])
        char_cos = float(cosine_similarity(c_mat[0:1], c_mat[1:2])[0][0])
    except ValueError:
        char_cos = 0.0

    # Fuzzy name similarity via RapidFuzz
    name_a = normalize_text(lost_name)
    name_b = normalize_text(found_name)
    fuzzy_name = float(fuzz.token_set_ratio(name_a, name_b)) / 100.0

    brand_sim: float | None = None
    if lost_brand and found_brand:
        brand_sim = float(fuzz.WRatio(normalize_text(lost_brand), normalize_text(found_brand))) / 100.0
        combined = 0.40 * word_cos + 0.25 * char_cos + 0.20 * fuzzy_name + 0.15 * brand_sim
    else:
        combined = 0.45 * word_cos + 0.30 * char_cos + 0.25 * fuzzy_name

    combined = max(0.0, min(1.0, combined))
    return round(combined, 4), {
        "tfidf_word_cosine": round(word_cos, 4),
        "tfidf_char_cosine": round(char_cos, 4),
        "fuzzy_name_ratio": round(fuzzy_name, 4),
        "brand_similarity": round(brand_sim, 4) if brand_sim is not None else None,
        "multilingual_note": "Supports Unicode-normalized English and Tamil within same-script text matching.",
    }


def compute_category_similarity(cat_a: str, cat_b: str) -> tuple[float, dict]:
    a = normalize_text(cat_a).replace(" ", "_")
    b = normalize_text(cat_b).replace(" ", "_")
    if a == b:
        return 1.0, {"relation": "exact_match", "lost_category": a, "found_category": b}
    pair = (a, b) if (a, b) in CATEGORY_COMPATIBILITY else (b, a)
    if pair in CATEGORY_COMPATIBILITY:
        return CATEGORY_COMPATIBILITY[pair], {"relation": "related_category", "lost_category": a, "found_category": b}
    return 0.0, {"relation": "incompatible_category", "lost_category": a, "found_category": b}


def compute_colour_similarity(col_a: str, col_b: str) -> tuple[float, dict]:
    norm_a = normalize_colour(col_a)
    norm_b = normalize_colour(col_b)
    if not norm_a or not norm_b:
        return 0.0, {"normalized_lost": norm_a, "normalized_found": norm_b, "relation": "missing"}
    if norm_a == norm_b:
        return 1.0, {"normalized_lost": norm_a, "normalized_found": norm_b, "relation": "exact"}
    if "multi" in (norm_a, norm_b):
        return 0.45, {"normalized_lost": norm_a, "normalized_found": norm_b, "relation": "multicolour_overlap"}
    pair = (norm_a, norm_b) if (norm_a, norm_b) in RELATED_COLOUR_GROUPS else (norm_b, norm_a)
    if pair in RELATED_COLOUR_GROUPS:
        return RELATED_COLOUR_GROUPS[pair], {"normalized_lost": norm_a, "normalized_found": norm_b, "relation": "similar_tone"}
    fuzzy = float(fuzz.ratio(norm_a, norm_b)) / 100.0
    score = round(fuzzy * 0.4, 4) if fuzzy >= 0.7 else 0.0
    return score, {"normalized_lost": norm_a, "normalized_found": norm_b, "relation": "distinct"}


def _haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6_371_000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlmb / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def compute_location_similarity(
    lost_campus_id: uuid.UUID,
    lost_zone: LocationZone | None,
    lost_lat: float | None,
    lost_lng: float | None,
    found_campus_id: uuid.UUID,
    found_zone: LocationZone | None,
    found_lat: float | None,
    found_lng: float | None,
) -> tuple[float, dict]:
    if lost_campus_id != found_campus_id:
        return 0.05, {"relation": "different_campus"}
    if lost_zone and found_zone:
        if lost_zone.id == found_zone.id:
            return 1.0, {"relation": "same_zone", "zone": lost_zone.name}
        adj_a = set(lost_zone.adjacent_zone_codes or [])
        adj_b = set(found_zone.adjacent_zone_codes or [])
        if found_zone.code in adj_a or lost_zone.code in adj_b:
            return 0.78, {"relation": "adjacent_zone", "lost_zone": lost_zone.name, "found_zone": found_zone.name}

    lat_a = lost_lat if lost_lat is not None else (lost_zone.approx_lat if lost_zone else None)
    lng_a = lost_lng if lost_lng is not None else (lost_zone.approx_lng if lost_zone else None)
    lat_b = found_lat if found_lat is not None else (found_zone.approx_lat if found_zone else None)
    lng_b = found_lng if found_lng is not None else (found_zone.approx_lng if found_zone else None)
    if None not in (lat_a, lng_a, lat_b, lng_b):
        dist_m = _haversine_meters(lat_a, lng_a, lat_b, lng_b)  # type: ignore[arg-type]
        # Smooth decay over 1.2 km campus radius
        geo_score = max(0.25, min(0.95, math.exp(-dist_m / 450.0)))
        return round(geo_score, 4), {"relation": "same_campus_distance", "approx_distance_band_m": int(round(dist_m, -1))}

    return 0.45, {"relation": "same_campus_different_zone"}


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def compute_time_similarity(lost_at: datetime, found_at: datetime) -> tuple[float, dict]:
    l_dt = _ensure_utc(lost_at)
    f_dt = _ensure_utc(found_at)
    delta_hours = (f_dt - l_dt).total_seconds() / 3600.0

    if 0 <= delta_hours <= 24:
        score = 1.0
        relation = "found_within_24h_after_loss"
    elif 24 < delta_hours <= 72:
        score = 0.85
        relation = "found_within_3_days_after_loss"
    elif 72 < delta_hours <= 168:
        score = 0.70
        relation = "found_within_7_days_after_loss"
    elif 168 < delta_hours <= 720:
        score = max(0.35, 0.70 - ((delta_hours - 168) / 552.0) * 0.35)
        relation = "found_within_30_days_after_loss"
    elif delta_hours > 720:
        score = 0.20
        relation = "found_over_30_days_later"
    elif -12 <= delta_hours < 0:
        # Tolerance for approximate / slightly misremembered timestamps
        score = 0.75
        relation = "within_12h_estimate_uncertainty"
    elif -48 <= delta_hours < -12:
        score = 0.35
        relation = "timeline_uncertainty_warning"
    else:
        score = 0.10
        relation = "found_significantly_before_reported_loss"

    return round(score, 4), {"delta_hours": round(delta_hours, 2), "relation": relation}


@dataclass
class ComponentEval:
    name: str
    raw_score: float | None
    weight_configured: float
    is_available: bool
    details: dict


def classify_band(score_0_100: float) -> str:
    settings = get_settings()
    if score_0_100 >= settings.BAND_STRONG_THRESHOLD:
        return "strong_candidate"
    if score_0_100 >= settings.BAND_POTENTIAL_THRESHOLD:
        return "potential_candidate"
    return "low_relevance"


def evaluate_pair(
    lost: LostReport,
    found: FoundReport,
    lost_zone: LocationZone | None,
    found_zone: LocationZone | None,
    lost_image: ItemImage | None,
    found_image: ItemImage | None,
) -> dict:
    settings = get_settings()

    text_score, text_details = compute_text_similarity(
        lost.item_name,
        lost.public_description,
        lost.brand,
        found.item_name,
        found.public_description,
        found.brand,
    )
    cat_score, cat_details = compute_category_similarity(lost.category, found.category)
    col_score, col_details = compute_colour_similarity(lost.colour, found.colour)
    loc_score, loc_details = compute_location_similarity(
        lost.campus_id,
        lost_zone,
        lost.approx_lat,
        lost.approx_lng,
        found.campus_id,
        found_zone,
        found.approx_lat,
        found.approx_lng,
    )
    time_score, time_details = compute_time_similarity(lost.approx_lost_at, found.approx_found_at)

    if lost_image is not None and found_image is not None:
        img_score, img_details = compute_image_similarity(
            lost_image.phash,
            lost_image.dhash,
            lost_image.histogram_json,
            found_image.phash,
            found_image.dhash,
            found_image.histogram_json,
        )
        img_available = True
    else:
        img_score = None
        img_available = False
        img_details = {
            "reason": "One or both reports have no uploaded public-safe image; weight redistributed proportionally."
        }

    components = [
        ComponentEval("text", text_score, settings.MATCH_WEIGHT_TEXT, True, text_details),
        ComponentEval("category", cat_score, settings.MATCH_WEIGHT_CATEGORY, True, cat_details),
        ComponentEval("image", img_score, settings.MATCH_WEIGHT_IMAGE, img_available, img_details),
        ComponentEval("location", loc_score, settings.MATCH_WEIGHT_LOCATION, True, loc_details),
        ComponentEval("time", time_score, settings.MATCH_WEIGHT_TIME, True, time_details),
        ComponentEval("colour", col_score, settings.MATCH_WEIGHT_COLOUR, True, col_details),
    ]

    available_weight_sum = sum(c.weight_configured for c in components if c.is_available)
    if available_weight_sum <= 0:
        available_weight_sum = 1.0

    # Category incompatibility cap: incompatible categories should never be ranked high
    overall_0_1 = 0.0
    component_rows = []
    available_signals = []
    missing_signals = []

    for c in components:
        if c.is_available and c.raw_score is not None:
            eff_weight = c.weight_configured / available_weight_sum
            contrib = c.raw_score * eff_weight
            overall_0_1 += contrib
            available_signals.append(c.name)
        else:
            eff_weight = 0.0
            contrib = 0.0
            missing_signals.append(c.name)

        component_rows.append(
            {
                "component_name": c.name,
                "raw_score": c.raw_score,
                "weight_configured": round(c.weight_configured, 4),
                "weight_effective": round(eff_weight, 4),
                "weighted_contribution": round(contrib * 100.0, 2),
                "is_available": c.is_available,
                "details_json": c.details,
            }
        )

    if cat_score == 0.0:
        overall_0_1 = min(overall_0_1, 0.35)

    overall_score = round(max(0.0, min(100.0, overall_0_1 * 100.0)), 2)
    band = classify_band(overall_score)

    explanation_parts = [
        f"Overall relevance {overall_score:.1f}/100 ({band.replace('_', ' ')}).",
        f"Description/name text similarity: {text_score * 100:.0f}%.",
        f"Category compatibility: {cat_details['relation'].replace('_', ' ')} ({cat_score * 100:.0f}%).",
        f"Location compatibility: {loc_details['relation'].replace('_', ' ')} ({loc_score * 100:.0f}%).",
        f"Time compatibility: {time_details['relation'].replace('_', ' ')} ({time_score * 100:.0f}%).",
    ]
    if img_available and img_score is not None:
        explanation_parts.append(f"Visual image similarity: {img_score * 100:.0f}%.")
    else:
        explanation_parts.append("Visual image signal unavailable (weight redistributed across available signals).")
    explanation_parts.append("Heuristic ranking only — ownership requires private verification and custodian approval.")

    return {
        "overall_score": overall_score,
        "band": band,
        "available_signals": available_signals,
        "missing_signals": missing_signals,
        "explanation_text": " ".join(explanation_parts),
        "model_version": MODEL_VERSION,
        "components": component_rows,
    }


def recompute_matches_for_lost_report(db: Session, lost_id: uuid.UUID) -> list[Match]:
    lost = db.get(LostReport, lost_id)
    if not lost or lost.status in ("withdrawn", "recovered"):
        return []

    lost_zone = db.get(LocationZone, lost.zone_id)
    lost_img = db.scalar(
        select(ItemImage).where(ItemImage.lost_report_id == lost.id, ItemImage.is_private.is_(False))
    )

    eligible_statuses = ["reported", "awaiting_custody", "in_custodian_possession", "claim_under_review"]
    found_items = db.scalars(
        select(FoundReport).where(
            FoundReport.custody_status.in_(eligible_statuses),
            FoundReport.is_demo == lost.is_demo,
        )
    ).all()

    zones_cache: dict[uuid.UUID, LocationZone] = {}
    results: list[Match] = []
    for found in found_items:
        if found.zone_id not in zones_cache:
            z = db.get(LocationZone, found.zone_id)
            if z:
                zones_cache[found.zone_id] = z
        found_zone = zones_cache.get(found.zone_id)
        found_img = db.scalar(
            select(ItemImage).where(ItemImage.found_report_id == found.id, ItemImage.is_private.is_(False))
        )

        evaluated = evaluate_pair(lost, found, lost_zone, found_zone, lost_img, found_img)
        existing = db.scalar(
            select(Match).where(Match.lost_report_id == lost.id, Match.found_report_id == found.id)
        )
        if existing:
            existing.overall_score = evaluated["overall_score"]
            existing.band = evaluated["band"]
            existing.available_signals = evaluated["available_signals"]
            existing.missing_signals = evaluated["missing_signals"]
            existing.explanation_text = evaluated["explanation_text"]
            existing.model_version = evaluated["model_version"]
            existing.is_stale = False
            existing.is_active = True
            existing.components.clear()
            db.flush()
            match_obj = existing
        else:
            match_obj = Match(
                lost_report_id=lost.id,
                found_report_id=found.id,
                overall_score=evaluated["overall_score"],
                band=evaluated["band"],
                available_signals=evaluated["available_signals"],
                missing_signals=evaluated["missing_signals"] ,
                explanation_text=evaluated["explanation_text"],
                model_version=evaluated["model_version"],
                is_stale=False,
                is_active=True,
                is_demo=lost.is_demo,
            )
            db.add(match_obj)
            db.flush()

        for comp in evaluated["components"]:
            db.add(MatchComponent(match_id=match_obj.id, **comp))
        results.append(match_obj)

    results.sort(key=lambda m: m.overall_score, reverse=True)
    return results


def recompute_matches_for_found_report(db: Session, found_id: uuid.UUID) -> list[Match]:
    found = db.get(FoundReport, found_id)
    if not found or found.custody_status in ("returned", "withdrawn"):
        return []

    found_zone = db.get(LocationZone, found.zone_id)
    found_img = db.scalar(
        select(ItemImage).where(ItemImage.found_report_id == found.id, ItemImage.is_private.is_(False))
    )

    lost_items = db.scalars(
        select(LostReport).where(
            LostReport.status.in_(["active", "matched"]),
            LostReport.is_demo == found.is_demo,
        )
    ).all()

    zones_cache: dict[uuid.UUID, LocationZone] = {}
    results: list[Match] = []
    for lost in lost_items:
        if lost.zone_id not in zones_cache:
            z = db.get(LocationZone, lost.zone_id)
            if z:
                zones_cache[lost.zone_id] = z
        lost_zone = zones_cache.get(lost.zone_id)
        lost_img = db.scalar(
            select(ItemImage).where(ItemImage.lost_report_id == lost.id, ItemImage.is_private.is_(False))
        )

        evaluated = evaluate_pair(lost, found, lost_zone, found_zone, lost_img, found_img)
        existing = db.scalar(
            select(Match).where(Match.lost_report_id == lost.id, Match.found_report_id == found.id)
        )
        if existing:
            existing.overall_score = evaluated["overall_score"]
            existing.band = evaluated["band"]
            existing.available_signals = evaluated["available_signals"]
            existing.missing_signals = evaluated["missing_signals"]
            existing.explanation_text = evaluated["explanation_text"]
            existing.model_version = evaluated["model_version"]
            existing.is_stale = False
            existing.is_active = True
            existing.components.clear()
            db.flush()
            match_obj = existing
        else:
            match_obj = Match(
                lost_report_id=lost.id,
                found_report_id=found.id,
                overall_score=evaluated["overall_score"] ,
                band=evaluated["band"],
                available_signals=evaluated["available_signals"],
                missing_signals=evaluated["missing_signals"],
                explanation_text=evaluated["explanation_text"],
                model_version=evaluated["model_version"],
                is_stale=False,
                is_active=True,
                is_demo=found.is_demo,
            )
            db.add(match_obj)
            db.flush()

        for comp in evaluated["components"]:
            db.add(MatchComponent(match_id=match_obj.id, **comp))
        results.append(match_obj)

    results.sort(key=lambda m: m.overall_score, reverse=True)
    return results

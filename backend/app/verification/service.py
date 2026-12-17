from rapidfuzz import fuzz
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from app.matching.engine import normalize_text
from app.security.crypto import decrypt_json_payload, encrypt_json_payload, sha256_hex


# Generic prompts that NEVER reveal hidden answers or distinguishing characteristics
GENERIC_VERIFICATION_PROMPTS = [
    {
        "key": "unique_characteristic",
        "prompt": "Describe a unique identifying characteristic of the item (e.g., sticker, engraving, tag, or wear pattern).",
    },
    {
        "key": "internal_feature",
        "prompt": "Describe any distinctive internal feature, compartment contents, or accessory kept inside.",
    },
    {
        "key": "visible_marking",
        "prompt": "Describe a visible marking, scratch, repair, or modification not visible in public summaries.",
    },
    {
        "key": "additional_proof",
        "prompt": "Provide any additional proof of ownership you can safely share (e.g., partial serial suffix, lock-screen description, or purchase context).",
    },
]


def encrypt_private_evidence(payload: dict) -> tuple[str, str]:
    cleaned = {k: str(v).strip() for k, v in payload.items() if v is not None and str(v).strip()}
    encrypted = encrypt_json_payload(cleaned)
    summary_hash = sha256_hex("|".join(f"{k}:{v}" for k, v in sorted(cleaned.items())))
    return encrypted, summary_hash


def decrypt_private_evidence(encrypted_payload: str) -> dict:
    return decrypt_json_payload(encrypted_payload)


def compare_claimant_answers_against_hidden_evidence(
    claimant_answers: dict[str, str],
    hidden_found_evidence: dict[str, str],
) -> tuple[float, str]:
    """
    Decision-support comparison for authorized custodians ONLY.
    Compares claimant-submitted private answers against encrypted found-item characteristics.
    Never expose this score or expected answers to claimants.
    """
    found_text = normalize_text(" ".join(str(v) for v in hidden_found_evidence.values() if v))
    claim_text = normalize_text(" ".join(str(v) for v in claimant_answers.values() if v))
    if not found_text or not claim_text:
        return 0.0, "Insufficient private text to compute automated comparison."

    try:
        vec = TfidfVectorizer(ngram_range=(1, 2), analyzer="char_wb")
        mat = vec.fit_transform([found_text, claim_text])
        char_cos = float(cosine_similarity(mat[0:1], mat[1:2])[0][0])
    except ValueError:
        char_cos = 0.0

    token_set = float(fuzz.token_set_ratio(found_text, claim_text)) / 100.0
    partial = float(fuzz.partial_ratio(found_text, claim_text)) / 100.0

    score = round(max(0.0, min(1.0, 0.40 * token_set + 0.35 * char_cos + 0.25 * partial)) * 100.0, 2)
    notes = (
        f"Decision-support private comparison: {score:.1f}/100 "
        f"(token-set {token_set * 100:.0f}%, char-ngram {char_cos * 100:.0f}%, partial {partial * 100:.0f}%). "
        "Custodian human verification is mandatory."
    )
    return score, notes

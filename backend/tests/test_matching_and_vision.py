from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import uuid
from app.matching.engine import (
    compute_category_similarity,
    compute_colour_similarity,
    compute_text_similarity,
    evaluate_pair,
)
from app.vision.processor import validate_and_process_image
from tests.conftest import csrf_headers, make_test_png, register_and_login


def test_text_similarity_english_and_tamil():
    score_en, _ = compute_text_similarity(
        "Black Wildcraft Laptop Backpack",
        "Matte black backpack with dual side mesh pockets lost in library",
        "Wildcraft",
        "Matte Black Wildcraft Laptop Backpack",
        "Black 28L laptop backpack found near library reading hall",
        "Wildcraft",
    )
    assert score_en > 0.55

    # Tamil text matching
    score_ta, _ = compute_text_similarity(
        "இருசக்கர வாகன சாவி",
        "கருப்பு சாவிக்கொத்து நூலகம் அருகே தொலைந்தது",
        "Honda",
        "இருசக்கர வாகன சாவி",
        "ஹோண்டா சாவிக்கொத்து நூலகம் அருகே கிடைத்தது",
        "Honda",
    )
    assert score_ta > 0.40


def test_category_and_colour_normalization():
    exact, _ = compute_category_similarity("bags", "bags")
    assert exact == 1.0
    incompat, _ = compute_category_similarity("laptops", "keys")
    assert incompat == 0.0

    col_exact, _ = compute_colour_similarity("Navy Blue", "blue")
    assert col_exact == 1.0
    col_tamil, _ = compute_colour_similarity("கருப்பு", "Charcoal")
    assert col_tamil == 1.0


def test_missing_image_weight_redistribution_and_image_similarity():
    campus_id = uuid.uuid4()
    zone_id = uuid.uuid4()
    now = datetime.now(timezone.utc)
    zone = SimpleNamespace(id=zone_id, name="Library", code="LIB", adjacent_zone_codes=[], approx_lat=13.03, approx_lng=80.18)

    lost = SimpleNamespace(
        campus_id=campus_id, zone_id=zone_id, category="bags", item_name="Black Wildcraft Backpack",
        public_description="Black 28L backpack left in library", colour="Black", brand="Wildcraft",
        approx_lost_at=now - timedelta(hours=2), approx_lat=None, approx_lng=None,
    )
    found = SimpleNamespace(
        campus_id=campus_id, zone_id=zone_id, category="bags", item_name="Black Wildcraft Backpack",
        public_description="Black 28L backpack found in library", colour="Black", brand="Wildcraft",
        approx_found_at=now, approx_lat=None, approx_lng=None,
    )

    # Without images: 'image' missing, weights redistributed across remaining 5 signals (sum = 1.0)
    res_no_img = evaluate_pair(lost, found, zone, zone, None, None)
    assert "image" in res_no_img["missing_signals"]
    eff_sum = sum(c["weight_effective"] for c in res_no_img["components"])
    assert abs(eff_sum - 1.0) < 1e-3
    assert 0.0 <= res_no_img["overall_score"] <= 100.0
    assert res_no_img["overall_score"] >= 85.0

    # With matching images: 'image' signal present
    proc_a = validate_and_process_image(make_test_png((20, 25, 35), (40, 180, 220)))
    proc_b = validate_and_process_image(make_test_png((20, 25, 35), (40, 180, 220)))
    img_a = SimpleNamespace(phash=proc_a.phash, dhash=proc_a.dhash, histogram_json=proc_a.histogram)
    img_b = SimpleNamespace(phash=proc_b.phash, dhash=proc_b.dhash, histogram_json=proc_b.histogram)

    res_with_img = evaluate_pair(lost, found, zone, zone, img_a, img_b)
    assert "image" in res_with_img["available_signals"]
    img_comp = next(c for c in res_with_img["components"] if c["component_name"] == "image")
    assert img_comp["raw_score"] >= 0.95


def test_stale_match_recalculation_on_report_edit(client):
    register_and_login(client, "recalc_finder@eec.example.com", "Recalc Finder")
    campuses = client.get("/api/v1/campuses").json()
    campus = campuses[0]
    zone = campus["zones"][0]

    f_res = client.post(
        "/api/v1/found-reports",
        headers=csrf_headers(client),
        json={
            "campus_id": campus["id"],
            "zone_id": zone["id"],
            "category": "wallets",
            "item_name": "Brown Woodland Leather Wallet",
            "public_description": "Brown leather wallet found near auditorium row",
            "colour": "Brown",
            "brand": "Woodland",
            "approx_found_at": datetime.now(timezone.utc).isoformat(),
            "desk_location": "Main Security Desk",
        },
    )
    assert f_res.status_code == 201
    found_id = f_res.json()["id"]

    register_and_login(client, "recalc_owner@eec.example.com", "Recalc Owner")
    l_res = client.post(
        "/api/v1/lost-reports",
        headers=csrf_headers(client),
        json={
            "campus_id": campus["id"],
            "zone_id": zone["id"],
            "category": "wallets",
            "item_name": "Blue Pouch",
            "public_description": "Blue fabric coin pouch lost somewhere",
            "colour": "Blue",
            "approx_lost_at": datetime.now(timezone.utc).isoformat(),
            "consent_given": True,
        },
    )
    assert l_res.status_code == 201
    lost_id = l_res.json()["id"]

    m_before = client.get(f"/api/v1/matches?lost_report_id={lost_id}").json()
    score_before = next(m["overall_score"] for m in m_before if m["found_report_id"] == found_id)

    # Edit lost report to accurate details -> triggers match recomputation
    upd = client.patch(
        f"/api/v1/lost-reports/{lost_id}",
        headers=csrf_headers(client),
        json={
            "item_name": "Brown Woodland Leather Wallet",
            "public_description": "Brown leather wallet lost near auditorium row",
            "colour": "Brown",
            "brand": "Woodland",
        },
    )
    assert upd.status_code == 200
    m_after = client.get(f"/api/v1/matches?lost_report_id={lost_id}").json()
    score_after = next(m["overall_score"] for m in m_after if m["found_report_id"] == found_id)
    assert score_after > score_before

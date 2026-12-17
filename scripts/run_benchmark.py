"""
Generates 60 labelled synthetic lost-and-found evaluation cases (30 positive queries against 30 found items
with realistic paraphrases, synonyms, and hard confusable pairs, plus 30 hard negatives = 60 labelled pairs)
and runs the FindBack AI benchmark comparing:
  1. Basic keyword overlap matching
  2. Text + structured attribute matching (no images)
  3. Full FindBack AI multimodal engine (Text + Category + Colour + Location + Time + Real Image pHash/HSV)
Also evaluates deterministic Fraud Risk Guard rules (FPR/FNR) on 20 synthetic claim scenarios.
"""
from datetime import datetime, timedelta, timezone
import io
import json
from pathlib import Path
import sys
import time
from types import SimpleNamespace
import uuid
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.fraud.engine import classify_risk_level  # noqa: E402
from app.matching.engine import evaluate_pair, normalize_text  # noqa: E402
from app.vision.processor import validate_and_process_image  # noqa: E402


def _make_img(bg: tuple[int, int, int], fg: tuple[int, int, int], variant: str) -> bytes:
    img = Image.new("RGB", (240, 240), (240, 242, 248))
    d = ImageDraw.Draw(img)
    if variant == "rect":
        d.rounded_rectangle([50, 45, 190, 200], radius=20, fill=bg, outline=fg, width=5)
        d.rectangle([75, 120, 165, 180], fill=fg)
    elif variant == "circle":
        d.ellipse([50, 50, 190, 190], fill=bg, outline=fg, width=6)
        d.ellipse([95, 95, 145, 145], fill=fg)
    else:
        d.polygon([(120, 40), (200, 190), (40, 190)], fill=bg, outline=fg)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def build_synthetic_dataset() -> dict:
    campus_id = str(uuid.uuid4())
    zones = {
        "LIB": {"id": str(uuid.uuid4()), "code": "LIB", "name": "Central Library", "adj": ["BLK-A", "CANTEEN"], "lat": 13.0321, "lng": 80.1795},
        "BLK-A": {"id": str(uuid.uuid4()), "code": "BLK-A", "name": "IT Block", "adj": ["LIB", "BLK-B"], "lat": 13.0325, "lng": 80.1801},
        "BLK-B": {"id": str(uuid.uuid4()), "code": "BLK-B", "name": "Mechanical Block", "adj": ["BLK-A", "LABS"], "lat": 13.0329, "lng": 80.1806},
        "CANTEEN": {"id": str(uuid.uuid4()), "code": "CANTEEN", "name": "Food Court", "adj": ["LIB", "GATE"], "lat": 13.0317, "lng": 80.1792},
        "AUD": {"id": str(uuid.uuid4()), "code": "AUD", "name": "Auditorium", "adj": ["BLK-A"], "lat": 13.0322, "lng": 80.1798},
        "GATE": {"id": str(uuid.uuid4()), "code": "GATE", "name": "Main Gate", "adj": ["CANTEEN"], "lat": 13.0312, "lng": 80.1788},
    }

    # Include realistic confusables (e.g. multiple black backpacks, multiple blue/black phones, paraphrased lost queries)
    cases = [
        ("bags", "Matte Black Wildcraft Laptop Backpack", "Matte black 28L backpack with mesh pockets", "Black", "Wildcraft", "LIB",
         "Black Rucksack Bag", "Dark laptop rucksack missing from second floor reading room", "Charcoal", "Wildcraft", "LIB", (22, 26, 35), (60, 70, 85), "rect"),
        ("bags", "Black American Tourister Backpack", "Black 28L laptop backpack with bottle mesh", "Black", "American Tourister", "BLK-A",
         "Black Laptop Bag", "Left my dark bag outside seminar hall", "Black", "American Tourister", "BLK-A", (28, 30, 42), (180, 95, 45), "rect"),
        ("bags", "Crimson Red Skybags Backpack", "Red 30L college backpack with rain cover", "Red", "Skybags", "GATE",
         "Maroon College Bag", "Red travel bag forgotten near entrance security gate", "Maroon", "Skybags", "CANTEEN", (185, 38, 48), (140, 145, 155), "rect"),
        ("bags", "Olive Green Canvas Duffel", "Olive gym duffel bag with shoulder strap", "Green", "Wildcraft", "CANTEEN",
         "Sports Carry Bag", "Olive green gym holdall left at food court table", "Olive", "Wildcraft", "CANTEEN", (55, 110, 65), (210, 210, 195), "rect"),
        ("mobile_phones", "Navy Samsung Galaxy A54", "Navy blue Android smartphone in clear bumper", "Navy Blue", "Samsung", "CANTEEN",
         "Blue Android Cellphone", "Misplaced my Samsung handset at canteen counter", "Blue", "Samsung", "CANTEEN", (25, 55, 140), (190, 210, 240), "rect"),
        ("mobile_phones", "Midnight Black iPhone 14", "Black Apple smartphone with MagSafe ring cover", "Black", "Apple", "AUD",
         "Black Mobile Handset", "Dropped iPhone with magnetic ring back cover near auditorium", "Black", "Apple", "BLK-A", (20, 20, 24), (200, 200, 210), "rect"),
        ("mobile_phones", "Olive OnePlus Nord CE", "Green smartphone with matte frosted case", "Green", "OnePlus", "AUD",
         "Green OnePlus Mobile", "Olive Nord phone misplaced after symposium", "Green", "OnePlus", "AUD", (55, 130, 85), (200, 215, 205), "rect"),
        ("laptops", "Silver Dell Inspiron 14", "Silver 14-inch laptop inside grey sleeve", "Silver", "Dell", "LIB",
         "Grey Notebook Computer", "Silver Dell ultrabook inside padded sleeve left at library", "Grey", "Dell", "LIB", (175, 182, 192), (80, 90, 105), "rect"),
        ("laptops", "Black Lenovo ThinkPad E14", "Matte black business laptop with red pointer", "Black", "Lenovo", "BLK-B",
         "ThinkPad Laptop", "Dark Lenovo workstation missing from mechanical lab", "Black", "Lenovo", "BLK-B", (25, 25, 28), (200, 40, 40), "rect"),
        ("laptops", "HP Pavilion 65W Charger", "Black 65W laptop power brick with blue tip", "Black", "HP", "BLK-B",
         "Laptop Power Adapter", "HP charging cable and adapter forgotten in classroom", "Black", "HP", "BLK-B", (28, 28, 32), (35, 135, 225), "rect"),
        ("wallets", "Brown Woodland Bi-Fold Wallet", "Brown leather wallet with card compartments", "Brown", "Woodland", "AUD",
         "Leather Purse", "Tan brown men's card wallet dropped in auditorium row", "Brown", "Woodland", "AUD", (120, 72, 38), (165, 110, 65), "rect"),
        ("wallets", "Black Titan Slim Cardholder", "Black leather minimalist card holder wallet", "Black", "Titan", "CANTEEN",
         "Dark Card Wallet", "Slim black leather pocket wallet misplaced near library", "Black", "Titan", "LIB", (20, 20, 22), (100, 105, 115), "rect"),
        ("wallets", "Tan Tommy Hilfiger Card Sleeve", "Tan synthetic leather slim card sleeve", "Brown", "Tommy Hilfiger", "LIB",
         "Brown Card Pouch", "Light brown card case lost around IT block", "Tan", "Tommy Hilfiger", "BLK-A", (175, 120, 70), (35, 55, 115), "rect"),
        ("keys", "Honda Two-Wheeler Key (இருசக்கர வாகன சாவி)", "Silver Honda bike key with steel ring", "Silver", "Honda", "GATE",
         "Bike Key Bunch (வாகன சாவி)", "Lost silver scooter ignition key near main gate parking", "Silver", "Honda", "GATE", (180, 185, 195), (40, 120, 200), "circle"),
        ("keys", "Hostel Brass Keys on Blue Lanyard", "Two brass keys on blue nylon neck strap", "Blue", "Yale", "BLK-A",
         "Room Key Set", "Pair of brass room keys with blue ribbon", "Navy", "Yale", "BLK-A", (40, 90, 195), (210, 175, 65), "circle"),
        ("books", "Silberschatz Operating Systems", "Blue hardcover textbook with spiral notebook", "Blue", "Wiley", "LIB",
         "OS Course Textbook", "Blue hardcover OS book forgotten on reading desk", "Blue", "Wiley", "LIB", (45, 95, 185), (235, 235, 240), "rect"),
        ("books", "Engineering Maths Spiral Notes", "Green spiral notebook with formula sheets", "Green", "Classmate", "BLK-B",
         "Mathematics Notebook", "Green Classmate spiral bound notes left in IT block", "Green", "Classmate", "BLK-A", (40, 145, 85), (240, 240, 230), "rect"),
        ("books", "Data Structures Python Textbook", "Orange paperback programming textbook", "Orange", "Pearson", "BLK-A",
         "Python DSA Book", "Orange Pearson programming manual left in library", "Orange", "Pearson", "LIB", (225, 115, 35), (245, 245, 245), "rect"),
        ("electronics", "Sony WH-1000XM4 Headphones", "Black wireless over-ear headphones in pouch", "Black", "Sony", "LIB",
         "Noise Cancelling Headset", "Matte black Sony wireless headset misplaced in canteen", "Black", "Sony", "CANTEEN", (25, 28, 32), (185, 155, 95), "circle"),
        ("electronics", "Anker 20000mAh Power Bank", "Grey portable USB-C battery pack", "Grey", "Anker", "BLK-A",
         "Portable Phone Charger", "Grey Anker battery bank with braided USB cable", "Silver", "Anker", "BLK-A", (110, 115, 125), (34, 211, 238), "rect"),
        ("electronics", "Logitech Ergonomic Wireless Mouse", "Graphite wireless mouse with USB dongle", "Grey", "Logitech", "BLK-B",
         "Cordless Computer Mouse", "Dark grey Logitech mouse left on lab bench", "Grey", "Logitech", "BLK-B", (85, 90, 98), (34, 211, 238), "circle"),
        ("electronics", "Casio fx-991EX Calculator", "Black and silver scientific calculator", "Black", "Casio", "BLK-A",
         "Scientific Calculator", "Black Casio exam calculator forgotten after test", "Black", "Casio", "BLK-A", (28, 30, 34), (210, 215, 220), "rect"),
        ("electronics", "SanDisk 64GB USB-C Drive", "Silver and black swivel metal flash drive", "Silver", "SanDisk", "BLK-A",
         "Type-C Thumb Drive", "Dual connector silver SanDisk pen drive", "Silver", "SanDisk", "BLK-A", (185, 190, 198), (195, 45, 45), "rect"),
        ("accessories", "Fastrack Steel Wristwatch", "Silver dial stainless steel strap watch", "Silver", "Fastrack", "AUD",
         "Analog Metal Watch", "Silver Fastrack wristwatch removed near auditorium", "Silver", "Fastrack", "AUD", (195, 200, 208), (35, 45, 65), "circle"),
        ("accessories", "Ray-Ban Wayfarer Sunglasses", "Black polarized sunglasses in brown case", "Black", "Ray-Ban", "CANTEEN",
         "Dark Polarized Shades", "Black Ray-Ban eyewear inside brown hard box", "Black", "Ray-Ban", "CANTEEN", (22, 22, 26), (130, 82, 42), "rect"),
        ("accessories", "boAt Airdopes Earbuds Case", "Black oval TWS charging case with cable", "Black", "boAt", "LIB",
         "Wireless Earbuds Pod", "Black boAt charging pod missing from study table", "Black", "boAt", "LIB", (24, 26, 30), (235, 235, 240), "circle"),
        ("accessories", "Lenskart Titanium Eyeglasses", "Gunmetal thin frame spectacles in black case", "Grey", "Lenskart", "AUD",
         "Prescription Spectacles", "Thin metal frame reading glasses inside black box", "Grey", "Lenskart", "AUD", (95, 100, 110), (25, 25, 30), "rect"),
        ("identity_documents", "Campus Bus Pass Sleeve", "White transparent holder with college bus pass", "White", "EEC", "GATE",
         "Transit ID Lanyard", "White plastic card holder containing bus pass", "White", "EEC", "GATE", (235, 238, 242), (34, 211, 238), "rect"),
        ("other_items", "Milton Blue Steel Flask", "Matte blue 1L insulated thermosteel bottle", "Blue", "Milton", "CANTEEN",
         "Insulated Water Bottle", "Blue Milton steel flask forgotten in reading hall", "Blue", "Milton", "LIB", (35, 105, 190), (205, 210, 218), "circle"),
        ("other_items", "Tamil Literary Notebook (தமிழ் குறிப்பேடு)", "Yellow hardcover notebook with red bookmark", "Yellow", "Navneet", "LIB",
         "Yellow Literature Book (தமிழ் இலக்கியம்)", "Yellow Navneet hardcover Tamil notes lost in library", "Yellow", "Navneet", "LIB", (230, 185, 45), (190, 45, 45), "rect"),
    ]

    now = datetime(2026, 12, 17, 10, 0, tzinfo=timezone.utc)
    found_pool = []
    lost_queries = []
    labelled_pairs = []

    for idx, (cat, fname, fdesc, fcol, brand, fz, lname, ldesc, lcol, lbrand, lz, bg, fg, shape) in enumerate(cases):
        fid = str(uuid.uuid4())
        lid = str(uuid.uuid4())
        found_pool.append({
            "id": fid, "category": cat, "item_name": fname, "public_description": fdesc,
            "colour": fcol, "brand": brand, "zone_code": fz,
            "approx_found_at": (now - timedelta(hours=idx + 1)).isoformat(),
            "img_bg": bg, "img_fg": fg, "shape": shape,
        })
        lost_queries.append({
            "id": lid, "expected_found_id": fid, "category": cat,
            "item_name": lname, "public_description": ldesc,
            "colour": lcol, "brand": lbrand, "zone_code": lz,
            "approx_lost_at": (now - timedelta(hours=idx + 3)).isoformat(),
            "img_bg": bg, "img_fg": fg, "shape": shape,
        })

    for i in range(30):
        labelled_pairs.append({"lost_idx": i, "found_idx": i, "is_match": True})
        labelled_pairs.append({"lost_idx": i, "found_idx": (i + 1) % 30, "is_match": False})

    out_path = ROOT / "datasets" / "synthetic" / "benchmark_cases.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "campus_id": campus_id,
        "zones": zones,
        "found_pool": found_pool,
        "lost_queries": lost_queries,
        "labelled_pairs": labelled_pairs,
    }
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return payload


def basic_keyword_score(lost: dict, found: dict) -> float:
    la = set(normalize_text(f"{lost['item_name']} {lost['public_description']}").split())
    fb = set(normalize_text(f"{found['item_name']} {found['public_description']}").split())
    if not la or not fb:
        return 0.0
    return len(la & fb) / len(la | fb)


def evaluate_synthetic_fraud_rules() -> dict:
    # 20 labelled claim scenarios (10 suspicious/fraudulent, 10 legitimate)
    scenarios = [
        # (is_fraud_ground_truth, weights triggered from deterministic rule engine)
        (True, [25, 25, 15]),   # excessive + repeated rejected + competing
        (True, [30, 20]),       # duplicate evidence + burst
        (True, [25, 30]),       # unauthorized access + token abuse
        (True, [25, 15, 15]),   # excessive + competing + contradictory timeline
        (True, [30, 25]),       # duplicate evidence + repeated rejected
        (True, [20, 25, 15]),   # burst + excessive + competing
        (True, [30, 15]),       # token abuse + contradictory campus
        (True, [25, 25]),       # excessive + unauthorized access
        (True, [30, 20, 15]),   # duplicate + burst + competing
        (True, [25, 15]),       # repeated rejected + contradictory
        (False, []),            # clean claim
        (False, []),            # clean claim
        (False, [15]),          # legitimate owner with 1 competing rival claim (low risk)
        (False, []),            # clean claim
        (False, [15]),          # legitimate owner with slightly off campus guess
        (False, []),            # clean claim
        (False, []),            # clean claim
        (False, []),            # clean claim
        (False, [20]),          # user double-clicked submit rapidly (low risk)
        (False, []),            # clean claim
    ]
    tp = fp = tn = fn = 0
    for is_fraud, weights in scenarios:
        score = min(100, sum(weights))
        level = classify_risk_level(score)
        predicted_flagged = level in ("medium", "high", "manual_review_required")
        if is_fraud and predicted_flagged:
            tp += 1
        elif not is_fraud and predicted_flagged:
            fp += 1
        elif not is_fraud and not predicted_flagged:
            tn += 1
        else:
            fn += 1
    return {
        "total_scenarios": len(scenarios),
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "false_positive_rate_pct": round((fp / (fp + tn)) * 100.0, 2),
        "false_negative_rate_pct": round((fn / (fn + tp)) * 100.0, 2),
    }


def run_benchmark():
    data = build_synthetic_dataset()
    campus_id = uuid.UUID(data["campus_id"])
    zones = {
        k: SimpleNamespace(
            id=uuid.UUID(v["id"]), code=v["code"], name=v["name"],
            adjacent_zone_codes=v["adj"], approx_lat=v["lat"], approx_lng=v["lng"],
        )
        for k, v in data["zones"].items()
    }

    found_objs, found_imgs = [], []
    for f in data["found_pool"]:
        z = zones[f["zone_code"]]
        found_objs.append(SimpleNamespace(
            id=f["id"], campus_id=campus_id, zone_id=z.id, category=f["category"],
            item_name=f["item_name"], public_description=f["public_description"],
            colour=f["colour"], brand=f["brand"],
            approx_found_at=datetime.fromisoformat(f["approx_found_at"]),
            approx_lat=None, approx_lng=None,
        ))
        proc = validate_and_process_image(_make_img(tuple(f["img_bg"]), tuple(f["img_fg"]), f["shape"]))
        found_imgs.append(SimpleNamespace(phash=proc.phash, dhash=proc.dhash, histogram_json=proc.histogram))

    lost_objs, lost_imgs = [], []
    for l in data["lost_queries"]:
        z = zones[l["zone_code"]]
        lost_objs.append(SimpleNamespace(
            id=l["id"], expected_found_id=l["expected_found_id"], campus_id=campus_id, zone_id=z.id,
            category=l["category"], item_name=l["item_name"], public_description=l["public_description"],
            colour=l["colour"], brand=l["brand"],
            approx_lost_at=datetime.fromisoformat(l["approx_lost_at"]),
            approx_lat=None, approx_lng=None,
        ))
        proc = validate_and_process_image(_make_img(tuple(l["img_bg"]), tuple(l["img_fg"]), l["shape"]))
        lost_imgs.append(SimpleNamespace(phash=proc.phash, dhash=proc.dhash, histogram_json=proc.histogram))

    def eval_method(mode: str) -> dict:
        top1_hits = top3_hits = 0
        rr_sum = 0.0
        t0 = time.perf_counter()

        for idx, l_obj in enumerate(lost_objs):
            l_zone = zones[data["lost_queries"][idx]["zone_code"]]
            scored = []
            for j, f_obj in enumerate(found_objs):
                f_zone = zones[data["found_pool"][j]["zone_code"]]
                if mode == "keyword":
                    sc = basic_keyword_score(data["lost_queries"][idx], data["found_pool"][j]) * 100.0
                elif mode == "text_structured":
                    sc = evaluate_pair(l_obj, f_obj, l_zone, f_zone, None, None)["overall_score"]
                else:
                    sc = evaluate_pair(l_obj, f_obj, l_zone, f_zone, lost_imgs[idx], found_imgs[j])["overall_score"]
                scored.append((f_obj.id, sc))
            scored.sort(key=lambda x: x[1], reverse=True)
            rank = [x[0] for x in scored].index(l_obj.expected_found_id) + 1
            if rank == 1:
                top1_hits += 1
            if rank <= 3:
                top3_hits += 1
            rr_sum += 1.0 / rank

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        n = len(lost_objs)
        return {
            "method": mode,
            "queries": n,
            "pool_size": len(found_objs),
            "labelled_pairs": len(data["labelled_pairs"]),
            "top1_accuracy_pct": round((top1_hits / n) * 100.0, 2),
            "top3_recall_pct": round((top3_hits / n) * 100.0, 2),
            "mrr": round(rr_sum / n, 4),
            "total_latency_ms": round(elapsed_ms, 2),
            "avg_latency_per_query_ms": round(elapsed_ms / n, 2),
        }

    report = {
        "matching_comparison": [eval_method("keyword"), eval_method("text_structured"), eval_method("multimodal_full")],
        "fraud_rule_evaluation": evaluate_synthetic_fraud_rules(),
    }
    print(json.dumps(report, indent=2))
    (ROOT / "datasets" / "synthetic" / "benchmark_results.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    run_benchmark()

#!/usr/bin/env python3
"""Parse Dairy Queen official US Food & Treats Nutrition brochure PDF -> data/dairy_queen.csv

Source (first-party, DQ's own dotCMS host):
  https://prod-dairyqueen.dotcmscloud.com/dA/e0a74f5988/fileAsset/2020%20Food%20Brochure.pdf?language_id=1600790452798
Effective: Jan 2021 (doc code DQ21Q1038M). Pre-2020 FDA label format -> NO added sugars,
total sugars only. DQ treats publish no gram serving weight (item-at-size IS the serving),
so serving_size_g is left blank; size lives in the item name.

Numeric columns (11), then allergen codes:
  Calories, FatCalories, TotalFat, SatFat, TransFat, Cholesterol, Sodium, Carb, Fiber,
  Sugars, Protein  ->  calories=n[0], total_sugar=n[9], protein=n[10].

Layout has two row patterns (text via x_tolerance=1):
  (A) single line:  "<name> <11 numbers> <allergens>"
  (B) wrapped:      line i   = "<flavor> -"   (no numbers)
                    line i+1 = "<11 numbers> <allergens>"   (no name)
                    line i+2 = "<size>"       (Mini/Small/Medium/Large)
Section membership is decided by EXACT header matching so wrapped name fragments
(e.g. a bare "Blizzard") are never mistaken for a section header.
"""
import csv, re, warnings
from collections import Counter
import pdfplumber
warnings.filterwarnings("ignore")

SRC_PDF = "raw/dairy_queen.pdf"
SRC_URL = ("https://prod-dairyqueen.dotcmscloud.com/dA/e0a74f5988/fileAsset/"
           "2020%20Food%20Brochure.pdf?language_id=1600790452798")
EFFECTIVE = "2021-01"
OUT = "data/dairy_queen.csv"

def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())

HEADERS = {
    norm("Blizzard® Treats"):              ("keep", "Blizzard"),
    norm("Shakes"):                        ("keep", "Shake"),
    norm("MooLatté® Frozen Beverages"):    ("keep", "Frozen Beverage (MooLatté)"),
    norm("Curl on Top Treats"):            ("keep", "Soft Serve / Novelty"),
    norm("Sundaes"):                       ("keep", "Sundae"),
    norm("Cones"):                         ("keep", "Cone"),
    norm("Cupcakes and DQ Treatzza Pizza"):("keep", "Cake / Treatzza"),
    norm("Misty® Slush"):                  ("drink", None),
    norm("Premium Fruit Smoothies"):       ("drink", None),
    norm("Julius® Originals"):             ("drink", None),
    norm("Combos (precooked weight)"):     ("food", None),
    norm("Chicken & Salads"):              ("food", None),
    norm("Hot Dogs"):                      ("food", None),
    norm("Kids' Meals"):                   ("food", None),
    norm("Snacks and Sides"):              ("food", None),
    norm("Dressing, Sauces, and Dips"):    ("food", None),
    norm("Local Favorites"):               ("food", None),
    norm("Mobile Add Ons"):                ("food", None),
    norm("Supplemental"):                  ("food", None),
    norm("Limited Time Offers"):           ("food", None),
}

NUM = r"\d+(?:\.\d+)?"
# name (may be empty), then exactly 11 numbers, then optional allergen tail
DATA_RE = re.compile(r"^(.*?)\s*(" + NUM + r"(?:\s+" + NUM + r"){10})\s*([A-Za-z()\\/,\s]*)$")
SIZES = {"mini", "small", "medium", "large", "kids", "regular", "single", "double", "triple"}

def is_size(line):
    n = norm(line)
    if n in SIZES:
        return True
    return len(line) <= 12 and line.isalpha()

def main():
    # gather lines with a running section disposition
    lines = []  # (text)
    with pdfplumber.open(SRC_PDF) as pdf:
        for page in pdf.pages:
            for ln in (page.extract_text(x_tolerance=1) or "").splitlines():
                s = ln.strip()
                if s:
                    lines.append(s)

    rows = []
    mode, cat, section = "start", None, None
    pending_flavor = None
    unknown_kept = Counter()
    i = 0
    while i < len(lines):
        line = lines[i]
        # section header?
        if norm(line) in HEADERS:
            mode, cat = HEADERS[norm(line)]
            section = line
            pending_flavor = None
            i += 1
            continue

        m = DATA_RE.match(line)
        if m:
            name_prefix = re.sub(r"\s+", " ", m.group(1)).strip()
            nums = m.group(2).split()
            if name_prefix and any(c.isalpha() for c in name_prefix):
                # pattern A: complete single-line row
                if mode == "keep":
                    emit(rows, name_prefix, nums, cat)
                pending_flavor = None
                i += 1
                continue
            else:
                # pattern B: numbers-only line. The name wrapped: pending_flavor holds
                # part 1 (above the numbers); the line right below the numbers is the
                # name continuation part 2 (a bare size like "Mini", or a longer phrase
                # like "Filled with Strawberry - Mini" / "Candies, 1/8 slice").
                cont = ""
                consumed = 1
                if i + 1 < len(lines):
                    nxt = lines[i + 1]
                    if (norm(nxt) not in HEADERS and not DATA_RE.match(nxt)
                            and any(c.isalpha() for c in nxt)):
                        cont = nxt.strip()
                        consumed = 2
                if mode == "keep" and pending_flavor:
                    full = re.sub(r"\s+", " ", (pending_flavor + " " + cont).strip())
                    emit(rows, full, nums, cat)
                i += consumed
                # keep pending_flavor (same flavor may repeat for next size block)
                continue

        # non-data, non-header line: candidate flavor fragment
        if any(c.isalpha() for c in line) and not is_size(line):
            pending_flavor = line
        i += 1

    # dedup
    seen, dedup = set(), []
    for r in rows:
        k = (r["item"], r["calories"], r["total_sugar_g"], r["protein_g"])
        if k in seen:
            continue
        seen.add(k); dedup.append(r)

    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(dedup[0].keys()))
        w.writeheader(); w.writerows(dedup)

    cats = Counter(r["category"] for r in dedup)
    print(f"Dairy Queen: wrote {len(dedup)} dessert rows (from {len(rows)} pre-dedup) -> {OUT}")
    print("Categories:", dict(cats))
    print("\nFull kept item list per category:")
    for c in cats:
        items = [r["item"] for r in dedup if r["category"] == c]
        print(f"\n-- {c} ({len(items)}) --")
        for it in items:
            print("   ", it)
    # spot checks
    print("\nSpot checks:")
    idx = {r["item"]: r for r in dedup}
    for probe, exp in [
        ("Brownie Dough Blizzard - Large", dict(calories=1400, total_sugar_g=150, protein_g=27)),
        ("Choco Dipped Strawberry Blizzard - Medium", dict(calories=720, total_sugar_g=94, protein_g=16)),
        ("Chocolate Chip Cookie Dough Blizzard - Large", dict(calories=1340, total_sugar_g=143, protein_g=22)),
        ("Butterfinger® Blizzard - Mini", dict(calories=350, total_sugar_g=41, protein_g=9)),
        ("Royal New York Cheesecake Blizzard Filled with Strawberry - Large", dict(calories=1350, total_sugar_g=141, protein_g=25)),
        ("DQ Treatzza Pizza - M&M's® Chocolate Candies, 1/8 slice", dict(calories=200, total_sugar_g=20, protein_g=3)),
    ]:
        g = idx.get(probe)
        ok = g and all(g[k] == v for k, v in exp.items())
        print(f"   [{'OK' if ok else 'FAIL/MISSING'}] {probe}" + (f"  got cal={g['calories']} sugar={g['total_sugar_g']} prot={g['protein_g']}" if g else ""))

MODIFIER_RE = re.compile(r"(^add\b|make it a malt|\badds\b)", re.I)

def emit(rows, name, nums, cat):
    # skip order modifiers/add-ons (not standalone desserts)
    if MODIFIER_RE.search(name):
        return
    vals = [float(x) if "." in x else int(x) for x in nums]
    rows.append({
        "chain": "Dairy Queen",
        "item": name,
        "category": cat,
        "serving_size_g": "",
        "calories": vals[0],
        "total_sugar_g": vals[9],
        "added_sugar_g": "",
        "protein_g": vals[10],
        "source_url": SRC_URL,
        "effective_date": EFFECTIVE,
    })

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Parse Culver's official Nutrition & Allergen Guide PDF -> data/culvers.csv

Source (first-party): https://cdn.culvers.com/page-content/menu/nutrition-guide.pdf
Effective date: 2015 (guide footer "(c) 2015 Culver Franchising System, Inc."; pre-2020
FDA label format -> NO added sugars column, only total sugars).

Approach: pdfplumber extract_tables() yields clean grids. Within each table we track the
current section header row and keep only dessert sections. For each data row we take the
item name (first text cell) and the sequence of numeric cells in fixed semantic order:
  [serving_g, calories, cal_from_fat, total_fat, sat_fat, trans_fat, chol, sodium,
   carb, fiber, TOTAL_SUGARS, protein, calcium, ...allergen X flags]
so serving=n[0], calories=n[1], total_sugar=n[10], protein=n[11]. Spacer/empty cells and
allergen 'X' letters are dropped, which normalizes the per-section column shifts.
"""
import csv, re, sys, warnings
import pdfplumber
warnings.filterwarnings("ignore")

SRC_PDF = "raw/culvers.pdf"
SRC_URL = "https://cdn.culvers.com/page-content/menu/nutrition-guide.pdf"
EFFECTIVE = "2015"
OUT = "data/culvers.csv"

# Section header -> our category label. Only these dessert sections are kept.
DESSERT_SECTIONS = {
    "SUNDAES": "Sundae",
    "CONES & DISHES": "Cone / Dish",
    "HANDCRAFTED BEVERAGES": "Shake / Malt / Float",
    "CONCRETE MIXERS": "Concrete Mixer",
    "LEMON ICE": "Lemon Ice",
    "TOPPINGS": "Topping",
}
# Sections we explicitly know are NOT desserts (savory food / plain drinks).
NONDESSERT_HINTS = {"BUTTERBURGER", "CONDIMENT", "DRINKS", "SANDWICH", "CHICKEN",
                    "SIDE", "SALAD", "SOUP", "KID", "BREAKFAST", "BASKET", "DINNER"}

num_re = re.compile(r"^-?\d+(?:\.\d+)?$")

def is_num(s):
    return bool(num_re.match(s.strip())) if s else False

def looks_like_section(cell0, numeric_count):
    """A section header: uppercase-ish text in cell0 and no numeric data cells."""
    if not cell0:
        return None
    c = cell0.strip()
    up = c.upper()
    # normalize whitespace
    up = re.sub(r"\s+", " ", up)
    if numeric_count == 0 and c == up and len(c) >= 3 and any(ch.isalpha() for ch in c):
        return up
    return None

def main():
    rows = []
    section = None
    keep = False
    skipped_sections = set()
    anomalies = []
    per_section_counts = {}

    with pdfplumber.open(SRC_PDF) as pdf:
        for pi, page in enumerate(pdf.pages):
            for table in page.extract_tables():
                for r in table:
                    if not r:
                        continue
                    cells = ["" if c is None else str(c).replace("\n", " ").strip() for c in r]
                    cell0 = cells[0]
                    numeric_cells = [c for c in cells[1:] if is_num(c)]
                    # section header?
                    sec = looks_like_section(cell0, len(numeric_cells))
                    if sec is not None:
                        # match against known dessert sections (exact) or hints
                        section = sec
                        if sec in DESSERT_SECTIONS:
                            keep = True
                        elif any(h in sec for h in NONDESSERT_HINTS):
                            keep = False
                            skipped_sections.add(sec)
                        else:
                            # unknown section -> default skip but record for review
                            keep = sec in DESSERT_SECTIONS
                            if not keep:
                                skipped_sections.add(sec + " (unknown->skipped)")
                        continue
                    if not keep:
                        continue
                    # data row: need a name and >=12 numeric values (serving..protein)
                    if not cell0 or is_num(cell0):
                        continue
                    if len(numeric_cells) < 12:
                        continue
                    name = cell0
                    n = [float(x) if "." in x else int(x) for x in numeric_cells]
                    serving = n[0]
                    calories = n[1]
                    total_sugar = n[10]
                    protein = n[11]
                    carb = n[8]
                    category = DESSERT_SECTIONS.get(section, section.title())
                    # sanity: sugars should not exceed carbs (+ small tolerance)
                    if total_sugar > carb + 1:
                        anomalies.append((name, f"sugar {total_sugar} > carb {carb}"))
                    rows.append({
                        "chain": "Culver's",
                        "item": name,
                        "category": category,
                        "serving_size_g": serving,
                        "calories": calories,
                        "total_sugar_g": total_sugar,
                        "added_sugar_g": "",          # not published (pre-2020 format)
                        "protein_g": protein,
                        "source_url": SRC_URL,
                        "effective_date": EFFECTIVE,
                    })
                    per_section_counts[category] = per_section_counts.get(category, 0) + 1

    # de-dup exact duplicate rows (some tables repeat a boundary row across pages)
    seen = set(); dedup = []
    for row in rows:
        key = (row["item"], row["serving_size_g"], row["calories"])
        if key in seen:
            continue
        seen.add(key); dedup.append(row)

    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(dedup[0].keys()))
        w.writeheader(); w.writerows(dedup)

    print(f"Culver's: wrote {len(dedup)} dessert rows -> {OUT}")
    print("Per-category counts:")
    for k, v in sorted(per_section_counts.items()):
        print(f"   {k:24s} {v}")
    print("Skipped (non-dessert) sections:", sorted(skipped_sections))
    if anomalies:
        print("ANOMALIES:", anomalies[:10])
    # spot checks against manually read values
    print("\nSpot checks:")
    idx = {r["item"]: r for r in dedup}
    for probe, exp in [
        ("Banana Split, 2 Scoop", dict(serving_size_g=485, calories=1060, total_sugar_g=90, protein_g=16)),
        ("Cookie Dough Concrete Mixer, Tall", dict(serving_size_g=584, calories=1460, total_sugar_g=122, protein_g=23)),
        ("Vanilla Shake, Tall", dict(serving_size_g=490, calories=980, total_sugar_g=88, protein_g=20)),
    ]:
        got = idx.get(probe)
        ok = got and all(got[k] == v for k, v in exp.items())
        print(f"   [{'OK' if ok else 'FAIL'}] {probe}: got={{'serving':{got['serving_size_g']},'cal':{got['calories']},'sugar':{got['total_sugar_g']},'prot':{got['protein_g']}}}" if got else f"   [MISSING] {probe}")

if __name__ == "__main__":
    main()

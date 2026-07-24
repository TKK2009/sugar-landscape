#!/usr/bin/env python3
"""Parse the 25 official Häagen-Dazs SHOP per-flavor Nutrition PDFs -> data/haagen_dazs.csv

Source (first-party, HD's own CDN on icecream.com / Dreyer's Grand Ice Cream):
  https://www.icecream.com/content/dam/dreyersgrandicecreaminc/us/en/foodservice/productpdf/bulk_2025/HD <Flavor> Nutrition.pdf
These are the Häagen-Dazs Shops foodservice line. FDA panel per 2/3 cup serving, and each
panel breaks out "Incl. Added Sugars" separately from Total Sugars. Most say
"Information accurate as of March 2021".

Coverage note (from CDN enumeration): 22 ice creams + 3 sorbets exist as PDFs. No frozen
yogurt / shakes / cakes / toppings PDFs exist on the CDN, and several retail flavors
(e.g. Green Tea, Chocolate Peanut Butter, additional sorbets) have no shop PDF -> omitted
rather than sourced elsewhere.
"""
import csv, glob, os, re, urllib.parse, warnings
import pdfplumber
warnings.filterwarnings("ignore")

SRC_DIR = "raw/hd"
BASE_URL = ("https://www.icecream.com/content/dam/dreyersgrandicecreaminc/us/en/"
            "foodservice/productpdf/bulk_2025/")
OUT = "data/haagen_dazs.csv"

MONTHS = {m: f"{i:02d}" for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July", "August",
     "September", "October", "November", "December"], 1)}

def grab(pat, text, cast=str):
    m = re.search(pat, text)
    return cast(m.group(1).strip()) if m else ""

def main():
    rows, problems = [], []
    for path in sorted(glob.glob(f"{SRC_DIR}/*.pdf")):
        fname = os.path.basename(path)
        flavor = fname[3:].rsplit(" Nutrition.pdf", 1)[0].strip()   # "HD X Nutrition.pdf" -> "X"
        category = "Sorbet" if "Sorbet" in flavor else "Ice Cream"
        with pdfplumber.open(path) as pdf:
            text = pdf.pages[0].extract_text() or ""

        serving = grab(r"Serving Size\s*[-–]\s*2/3 cup\s*\((\d+)\s*g\)", text, int)
        calories = grab(r"Calories\s*[-–]\s*(\d+)", text, int)
        total_sugar = grab(r"Total Sugars\s*[-–]\s*(\d+)\s*g", text, int)
        added_sugar = grab(r"Incl\.?\s*Added Sugars\s*[-–]\s*(\d+)\s*g", text, int)
        protein = grab(r"Protein\s*[-–]\s*(\d+)\s*g", text, int)
        asof = grab(r"accurate as of ([A-Za-z]+ \d{4})", text)
        eff = ""
        if asof:
            mon, yr = asof.split()
            eff = f"{yr}-{MONTHS.get(mon, '01')}"

        # every field except added_sugar must be present; flag anything missing
        for label, val in [("serving", serving), ("calories", calories),
                           ("total_sugar", total_sugar), ("protein", protein)]:
            if val == "":
                problems.append(f"{flavor}: missing {label}")

        rows.append({
            "chain": "Häagen-Dazs",
            "item": flavor,
            "category": category,
            "serving_size_g": serving,
            "calories": calories,
            "total_sugar_g": total_sugar,
            "added_sugar_g": added_sugar,
            "protein_g": protein,
            "source_url": BASE_URL + urllib.parse.quote(fname),
            "effective_date": eff,
        })

    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)

    ic = sum(1 for r in rows if r["category"] == "Ice Cream")
    sb = sum(1 for r in rows if r["category"] == "Sorbet")
    print(f"Häagen-Dazs: wrote {len(rows)} rows ({ic} ice cream + {sb} sorbet) -> {OUT}")
    print("Problems:", problems if problems else "none")
    v = next(r for r in rows if r["item"] == "Vanilla")
    print(f"Spot check Vanilla: serving={v['serving_size_g']} cal={v['calories']} "
          f"total_sugar={v['total_sugar_g']} added_sugar={v['added_sugar_g']} protein={v['protein_g']} "
          f"[{'OK' if (v['serving_size_g'],v['calories'],v['total_sugar_g'],v['added_sugar_g'],v['protein_g'])==(135,320,26,19,5) else 'FAIL'}]")
    print("All flavors:", ", ".join(r["item"] for r in rows))

if __name__ == "__main__":
    main()

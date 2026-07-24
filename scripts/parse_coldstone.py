#!/usr/bin/env python3
"""Reconcile the pre-cleaned Cold Stone source CSVs into the unified schema -> data/coldstone.csv

Inputs (provided by the user, already cleaned from Cold Stone's official nutrition data):
  data/coldstone_bases.csv  - ice creams/sorbets, per flavor x size; HAS added_sugars_g
  data/coldstone_mixins.csv - candy/fruit/nuts/toppings/etc; total sugars only (no added)

Bases carry Added Sugars; mix-ins do not -> added_sugar_g left blank for mix-ins.
No source_url / effective_date are recorded: these files were handed over pre-cleaned
without provenance metadata (the numbers originate from Cold Stone's published nutrition).
"""
import csv

CHAIN = "Cold Stone Creamery"
OUT = "data/coldstone.csv"
FIELDS = ["chain", "item", "category", "serving_size_g", "calories",
          "total_sugar_g", "added_sugar_g", "protein_g", "source_url", "effective_date"]

def main():
    rows = []
    # bases: one row per flavor x size, size folded into the item name
    with open("data/coldstone_bases.csv") as f:
        for r in csv.DictReader(f):
            rows.append({
                "chain": CHAIN,
                "item": f"{r['flavor']} ({r['size']})",
                "category": r["type"],                       # Ice Cream / Sorbet
                "serving_size_g": r["serving_weight_g"],
                "calories": r["calories"],
                "total_sugar_g": r["sugars_g"],
                "added_sugar_g": r["added_sugars_g"],        # published for bases
                "protein_g": r["protein_g"],
                "source_url": "",
                "effective_date": "",
            })
    # mix-ins: no added sugars column
    with open("data/coldstone_mixins.csv") as f:
        for r in csv.DictReader(f):
            rows.append({
                "chain": CHAIN,
                "item": r["item"],
                "category": r["category"],                   # Candy / Fruit / Nuts / Toppings / ...
                "serving_size_g": r["serving_weight_g"],
                "calories": r["calories"],
                "total_sugar_g": r["sugars_g"],
                "added_sugar_g": "",                         # not published for mix-ins
                "protein_g": r["protein_g"],
                "source_url": "",
                "effective_date": "",
            })

    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader(); w.writerows(rows)

    nb = sum(1 for r in rows if r["added_sugar_g"] != "")
    print(f"Cold Stone: wrote {len(rows)} rows -> {OUT} "
          f"({nb} bases with added sugar, {len(rows)-nb} mix-ins without)")

if __name__ == "__main__":
    main()

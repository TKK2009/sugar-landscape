#!/usr/bin/env python3
"""Combine all per-chain unified CSVs into data/all_chains.csv and print a coverage report."""
import csv
from collections import Counter, defaultdict

FIELDS = ["chain", "item", "category", "serving_size_g", "calories",
          "total_sugar_g", "added_sugar_g", "protein_g", "source_url", "effective_date"]
# chain order (Cold Stone first, then acquired chains)
PARTS = ["data/coldstone.csv", "data/baskin_robbins.csv", "data/haagen_dazs.csv",
         "data/dairy_queen.csv", "data/culvers.csv"]
OUT = "data/all_chains.csv"

def main():
    all_rows = []
    for path in PARTS:
        with open(path) as f:
            for r in csv.DictReader(f):
                all_rows.append({k: r.get(k, "") for k in FIELDS})

    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader(); w.writerows(all_rows)

    # ---- coverage report ----
    print(f"UNIFIED DATASET -> {OUT}: {len(all_rows)} total rows\n")
    fields_report = ["serving_size_g", "calories", "total_sugar_g", "added_sugar_g", "protein_g"]
    counts = Counter(r["chain"] for r in all_rows)
    filled = defaultdict(lambda: defaultdict(int))
    for r in all_rows:
        for fld in fields_report:
            if str(r[fld]).strip() != "":
                filled[r["chain"]][fld] += 1

    order = ["Cold Stone Creamery", "Baskin-Robbins", "Häagen-Dazs", "Dairy Queen", "Culver's"]
    hdr = f"{'chain':<22}{'rows':>6}   " + "".join(f"{f.replace('_g','').replace('_size',''):>13}" for f in fields_report)
    print(hdr); print("-" * len(hdr))
    for ch in order:
        n = counts[ch]
        cells = ""
        for fld in fields_report:
            fc = filled[ch][fld]
            pct = f"{fc}/{n}"
            cells += f"{pct:>13}"
        print(f"{ch:<22}{n:>6}   {cells}")
    print("-" * len(hdr))
    print(f"{'TOTAL':<22}{len(all_rows):>6}")

    print("\nEffective dates & sources per chain:")
    seen = set()
    for r in all_rows:
        if r["chain"] not in seen:
            seen.add(r["chain"])
            src = r["source_url"][:60] + ("…" if len(r["source_url"]) > 60 else "") if r["source_url"] else "(provided pre-cleaned)"
            print(f"  {r['chain']:<22} eff={r['effective_date'] or '(n/a)':<12} src={src}")

    print("\nCategories per chain:")
    bychain = defaultdict(Counter)
    for r in all_rows:
        bychain[r["chain"]][r["category"]] += 1
    for ch in order:
        print(f"  {ch}: {dict(bychain[ch])}")

if __name__ == "__main__":
    main()

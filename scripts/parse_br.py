#!/usr/bin/env python3
"""Parse Baskin-Robbins official Nutrition Guide PDF -> data/baskin_robbins.csv

Source (first-party): https://www.baskinrobbins.com/en/nutrition  (16-page text PDF)
Effective: printed 2026-06-21. New FDA label format -> Added Sugars ARE published.

Table has reliable COLUMN rules (18 cols) but weak ROW rules (names/servings wrap across
lines). Strategy is coordinate based:
  * Column x-boundaries come from the ruled vertical edges. Column meaning:
      0=name 1=ServingSize 2=Calories 3=TotFat 4=SatFat 5=Trans 6=Chol 7=Sodium
      8=Carb 9=Fiber 10=TotalSugars 11=AddedSugars 12=SugarAlcohol 13=Protein
      14=VitD 15=Calcium 16=Iron 17=Potassium
    -> calories=col2, total_sugar=col10, added_sugar=col11, protein=col13, serving grams
       from col1's parenthetical.
  * Section names + repeated column labels live in tall SHADED header bands (filled rects
    >40px tall starting at col0). Words inside a band are headers, not data; the band's
    col0 text is the section name for the rows beneath it.
  * A data row is anchored by a "value line" (>=12 numeric cells in cols 2-17). Wrapped
    name (col0) and serving (col1) fragments on neighbouring lines attach to the nearest
    value line.
"""
import csv, re, warnings
from collections import defaultdict
import pdfplumber
warnings.filterwarnings("ignore")

SRC_PDF = "raw/baskin_robbins.pdf"
SRC_URL = "https://www.baskinrobbins.com/en/nutrition"
OUT = "data/baskin_robbins.csv"

# fixed column separators (verified from vertical edges; identical on every page)
SEP = [32.6, 135.5, 161.9, 188.2, 214.6, 241.0, 267.3, 293.7, 320.1, 346.4,
       372.8, 399.2, 425.5, 451.9, 478.3, 504.6, 531.0, 557.4, 583.7]
NUMTOK = re.compile(r"^-?\d+(?:\.\d+)?$")
# reversed column-label fragments render ONLY inside header bands (rotated text),
# never in data rows -> a reliable marker of a section-header band.
HDR_MARKERS = ("gnivreS", "seirolaC", "eziS", "loretselohC", "nietorP", "muidoS")
CHROME = re.compile(r"(Nutrition Guide|Printed on|Before placing|Trans fat quantities|"
                    r"file:///|https?://|\d{1,2}:\d{2}\s*(AM|PM)|choosemyplate|"
                    r"most current information|food allergy|artificial trans fat|"
                    r"Allergy sufferers|prepare and serve|product assembly|advised to visit|"
                    r"formulation|all restaurants|should always)", re.I)

def map_category(raw):
    """Map a (possibly word-scrambled) section header to a clean category. None = drop."""
    t = raw.lower()
    if "bottled" in t:
        return None                        # sodas/water -> not dessert
    if "layered" in t and "sundae" in t:
        return "Layered Sundae"
    if "sundae" in t:
        return "Sundae"
    if "milkshake" in t or "shake" in t:
        return "Milkshake"
    if "freeze" in t or "float" in t:
        return "Freeze / Float"
    if "cappy" in t or ("frozen" in t and "beverage" in t):
        return "Frozen Beverage"
    if "polar" in t or "pizza" in t:
        return "Polar Pizza"
    if "handmade" in t and "novelt" in t:
        return "Handmade Novelty"
    if "novelty" in t:                      # Boxed Novelty Bars
        return "Novelty Bar"
    if "creature" in t:
        return "Creature Creation"
    if "cone" in t:
        return "Cone"
    if "quart" in t or "pre-packed" in t or "prepacked" in t:
        return "Pre-Packed Quart"
    if "cake" in t:
        return "Cake"
    if "bakery" in t:
        return "Bakery Treat"
    if "flavor" in t:                       # Permanent / Seasonal Flavors -> scoops
        return "Ice Cream (Scoop)"
    return raw.strip() or "Other"

def colof(x):
    for i in range(len(SEP) - 1):
        if SEP[i] - 1 <= x < SEP[i + 1]:
            return i
    return None

def cluster_lines(words):
    """group words into visual lines by top (tol 3px)"""
    out = []
    for w in sorted(words, key=lambda w: w["top"]):
        if out and abs(w["top"] - out[-1]["top"]) <= 3:
            out[-1]["ws"].append(w)
        else:
            out.append({"top": w["top"], "ws": [w]})
    return out

def line_cols(line):
    d = defaultdict(list)
    for w in sorted(line["ws"], key=lambda w: w["x0"]):
        c = colof((w["x0"] + w["x1"]) / 2)
        if c is not None:
            d[c].append(w["text"])
    return d

def effective_date(pdf):
    t = pdf.pages[0].extract_text() or ""
    m = re.search(r"Printed on (\d{2})-(\d{2})-(\d{4})", t)
    return f"{m.group(3)}-{m.group(1)}-{m.group(2)}" if m else ""

def main():
    rows = []
    with pdfplumber.open(SRC_PDF) as pdf:
        eff = effective_date(pdf)
        current_section = "Ice Cream (Scoop)"
        for page in pdf.pages:
            words = [w for w in page.extract_words(x_tolerance=1.5)
                     if colof((w["x0"] + w["x1"]) / 2) is not None]
            lines = cluster_lines(words)

            # A header band = a tall filled col0 rect whose y-range contains a rotated
            # column-label marker (e.g. reversed "Serving"/"Calories"). Flavor-name cells
            # are also tall col0 rects but contain numbers, not markers -> excluded.
            marker_tops = [w["top"] for w in words if any(m in w["text"] for m in HDR_MARKERS)]
            bands = []
            for r in page.rects:
                if r.get("non_stroking_color") in (None, (1, 1, 1), [1, 1, 1]):
                    continue
                if r["x0"] < 40 and (r["bottom"] - r["top"]) > 40:
                    if any(r["top"] - 2 <= mt <= r["bottom"] + 2 for mt in marker_tops):
                        bands.append((r["top"], r["bottom"]))
            bands = merge_spans(bands)

            # section name per band (col0 text inside the band, sorted by y then x)
            band_section = []
            for (bt, bb) in bands:
                names = []
                for ln in lines:
                    if bt - 1 <= ln["top"] <= bb + 1:
                        c = line_cols(ln)
                        if c.get(0):
                            names.append((ln["top"], " ".join(c[0])))
                sec = " ".join(t for _, t in sorted(names)).strip()
                band_section.append((bt, bb, sec))

            def section_for(top):
                sec = current_section
                for (bt, bb, s) in band_section:
                    if bb <= top and s:
                        sec = s
                return sec

            def in_band(top):
                return any(bt - 1 <= top <= bb + 1 for (bt, bb) in bands)

            # ignore page chrome above the first header band (timestamps, preamble)
            floor = bands[0][0] if bands else 0
            # classify lines: value lines vs fragment lines (skip header-band lines)
            value_lines, frag_lines = [], []
            for ln in lines:
                if in_band(ln["top"]) or ln["top"] < floor:
                    continue
                c = line_cols(ln)
                full_text = " ".join(" ".join(v) for v in c.values())
                if CHROME.search(full_text):
                    continue
                numcnt = sum(1 for k in range(2, 18) for tok in c.get(k, []) if NUMTOK.match(tok))
                if 2 in c and any(NUMTOK.match(t) for t in c[2]) and numcnt >= 12:
                    value_lines.append((ln["top"], c))
                else:
                    frag_lines.append((ln["top"], c))

            vtops = [t for t, _ in value_lines]
            # attach each fragment's col0/col1 to nearest value line
            name_frag = defaultdict(list)
            serv_frag = defaultdict(list)
            for ftop, c in frag_lines:
                if not vtops:
                    continue
                nearest = min(vtops, key=lambda vt: abs(vt - ftop))
                if c.get(0):
                    name_frag[nearest].append((ftop, " ".join(c[0])))
                if c.get(1):
                    serv_frag[nearest].append((ftop, " ".join(c[1])))

            for vtop, c in value_lines:
                # name = own col0 + attached fragments, ordered by y
                parts = []
                if c.get(0):
                    parts.append((vtop, " ".join(c[0])))
                parts += name_frag.get(vtop, [])
                name = re.sub(r"\s+", " ", " ".join(t for _, t in sorted(parts)).strip())
                # serving text similarly
                sparts = []
                if c.get(1):
                    sparts.append((vtop, " ".join(c[1])))
                sparts += serv_frag.get(vtop, [])
                serv_txt = " ".join(t for _, t in sorted(sparts))
                mg = re.search(r"\((\d+)\s*(?:g|gram)", serv_txt)
                # left blank rather than inferred when the parenthetical could not be
                # unambiguously attached to this value line (a small number of scoop rows)
                serving_g = int(mg.group(1)) if mg else ""

                def val(col):
                    for tok in c.get(col, []):
                        if NUMTOK.match(tok):
                            return float(tok) if "." in tok else int(tok)
                    return ""

                cat = map_category(section_for(vtop))
                if not name or cat is None:
                    continue
                # scoop flavors come in two sizes with identical names; disambiguate by
                # appending the printed oz size so item names are unique (matches how the
                # other chains fold size into the name)
                if cat == "Ice Cream (Scoop)":
                    moz = re.search(r"([\d.]+)\s*oz", serv_txt)
                    if moz:
                        name = f"{name} ({moz.group(1)} oz)"
                rows.append({
                    "chain": "Baskin-Robbins",
                    "item": name,
                    "category": cat,
                    "serving_size_g": serving_g,
                    "calories": val(2),
                    "total_sugar_g": val(10),
                    "added_sugar_g": val(11),
                    "protein_g": val(13),
                    "source_url": SRC_URL,
                    "effective_date": eff,
                })
            # update running section to last band on page
            if band_section and band_section[-1][2]:
                current_section = band_section[-1][2]

    # dedup (guide repeats some rows across page renders)
    seen, dedup = set(), []
    for r in rows:
        k = (r["item"], r["serving_size_g"], r["calories"], r["total_sugar_g"])
        if k in seen:
            continue
        seen.add(k); dedup.append(r)

    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(dedup[0].keys()))
        w.writeheader(); w.writerows(dedup)

    from collections import Counter
    print(f"Baskin-Robbins: wrote {len(dedup)} rows (from {len(rows)} pre-dedup) -> {OUT}  effective={dedup[0]['effective_date']}")
    print("Categories:", dict(Counter(r["category"] for r in dedup)))
    print("\nSpot checks:")
    idx = {r["item"]: r for r in dedup}
    for probe, exp in [
        ("Baseball Nut® Pre-Packed Quart", dict(serving_size_g=102, calories=250, total_sugar_g=21, added_sugar_g=16, protein_g=4)),
        ("Chocolate Chip Boxed Novelty Bars", dict(serving_size_g=60, calories=210, total_sugar_g=16, added_sugar_g=13, protein_g=3)),
        ("Love Potion #31® Pre-Packed Quart", dict(serving_size_g=102, calories=250, total_sugar_g=25, added_sugar_g=20, protein_g=4)),
        ("Creature Creations™ Dinosaur", dict(serving_size_g=130, calories=350, total_sugar_g=30, added_sugar_g=24, protein_g=4)),
    ]:
        g = idx.get(probe)
        ok = g and all(g[k] == v for k, v in exp.items())
        print(f"   [{'OK' if ok else 'FAIL/MISSING'}] {probe}" + (f"  {{'serv':{g['serving_size_g']},'cal':{g['calories']},'tsug':{g['total_sugar_g']},'asug':{g['added_sugar_g']},'prot':{g['protein_g']}}}" if g else ""))
    print("\nFirst 12 items:")
    for r in dedup[:12]:
        print(f"   [{r['category']}] {r['item']} | {r['serving_size_g']}g cal{r['calories']} sug{r['total_sugar_g']} add{r['added_sugar_g']} pro{r['protein_g']}")

def merge_spans(spans):
    if not spans:
        return []
    spans = sorted(spans)
    out = [list(spans[0])]
    for t, b in spans[1:]:
        if t <= out[-1][1] + 2:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([t, b])
    return [(t, b) for t, b in out]

if __name__ == "__main__":
    main()

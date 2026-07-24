#!/usr/bin/env python3
"""Sugar-landscape analysis. Numbers only. Every stat prints its sample size (n).
Percentiles use numpy linear interpolation. Sources: data/*.csv."""
import csv, re
import numpy as np

def load(p): return list(csv.DictReader(open(p)))
def fnum(x):
    x=(x or "").strip()
    try: return float(x)
    except: return None

csb = load("data/coldstone_bases.csv")     # type,flavor,size,serving_weight_g,calories,...,sugars_g,added_sugars_g,protein_g
csm = load("data/coldstone_mixins.csv")     # category,item,serving_weight_g,...,sugars_g,protein_g
br  = load("data/baskin_robbins.csv")
hd  = load("data/haagen_dazs.csv")
dq  = load("data/dairy_queen.csv")
cv  = load("data/culvers.csv")
allc= load("data/all_chains.csv")

def pctset(vals):
    a=np.array([v for v in vals if v is not None],dtype=float)
    return a
def summ(a):
    if len(a)==0: return None
    q=np.percentile(a,[0,25,50,75,100])
    return dict(n=len(a),min=q[0],p25=q[1],med=q[2],p75=q[3],max=q[4])

# ---------- core item selections (standard single serving) ----------
# Cold Stone: "Like It" = 5 oz / 142 g standard size
cs_icecream_likeit = [r for r in csb if r['type']=='Ice Cream' and r['size']=='Like It']
cs_frozen_likeit   = [r for r in csb if r['type'] in ('Ice Cream','Frozen Dessert') and r['size']=='Like It']
# Baskin-Robbins: 4 oz single scoop
br_scoop_4oz = [r for r in br if r['category']=='Ice Cream (Scoop)' and r['item'].endswith('(4 oz)')]
# Haagen-Dazs: 2/3 cup (all 22 ice creams)
hd_ic = [r for r in hd if r['category']=='Ice Cream']
# Culver's: plain custard, 1-scoop dish
cv_core = [r for r in cv if 'Dish, 1 Scoop' in r['item']]
# Dairy Queen: plain soft serve, small cone
dq_core = [r for r in dq if r['item'] in ('Vanilla Cone - Small','Chocolate Cone - Small')]

print("="*78)
print("DEFINITIONS (standard single serving per chain):")
print("  Cold Stone = 'Like It' size (5 oz / 142 g) | Baskin-Robbins = 4 oz single scoop")
print("  Haagen-Dazs = 2/3 cup (~135 g) | Culver's = 1-scoop dish plain custard")
print("  Dairy Queen = small plain soft-serve cone (no gram weight published)")
print("  'core ice cream' = plain ice cream/custard only; sorbet/sherbet & composed")
print("  items (sundaes, concretes, blizzards, shakes, cakes, toppings) EXCLUDED.")
print("="*78)

# ================= TASK 1 : ADDED SUGAR vs DAILY LIMITS (CS, BR, HD) =================
print("\n\n########## TASK 1 — ADDED SUGAR vs DAILY LIMITS (core ice cream, std serving) ##########")
print("Refs: FDA Daily Value=50 g | AHA men=36 g | AHA women=25 g")
def added_vals(rows,key): return [fnum(r[key]) for r in rows]
t1 = [
 ("Cold Stone", added_vals(cs_icecream_likeit,'added_sugars_g')),
 ("Baskin-Robbins", added_vals(br_scoop_4oz,'added_sugar_g')),
 ("Haagen-Dazs", added_vals(hd_ic,'added_sugar_g')),
]
for name,vals in t1:
    a=pctset(vals); n=len(a)
    med,p75,mx=np.percentile(a,[50,75,100])
    print(f"\n-- {name}  (n={n}) --")
    print(f"   added sugar g:      median={med:.0f}   p75={p75:.0f}   max={mx:.0f}")
    for ref,lbl in [(50,'FDA DV 50g'),(36,'AHA men 36g'),(25,'AHA women 25g')]:
        pm,pp,px = med/ref*100, p75/ref*100, mx/ref*100
        exc=int((a>ref).sum())
        print(f"   % of {lbl:<13}: median={pm:5.0f}%  p75={pp:5.0f}%  max={px:5.0f}%   |  items >100% ( >{ref}g ): {exc}/{n}")

# ================= TASK 2 : CROSS-CHAIN TOTAL SUGAR (all 5) =================
print("\n\n########## TASK 2 — CROSS-CHAIN TOTAL SUGAR (core ice cream/frozen dessert, std serving) ##########")
print("*** TOTAL sugar, not added sugar ***")
def tot_and_cal(rows,skey,ckey): return [fnum(r[skey]) for r in rows],[fnum(r[ckey]) for r in rows]
t2 = [
 ("Cold Stone",    *tot_and_cal(cs_frozen_likeit,'sugars_g','calories')),
 ("Baskin-Robbins",*tot_and_cal(br_scoop_4oz,'total_sugar_g','calories')),
 ("Haagen-Dazs",   *tot_and_cal(hd_ic,'total_sugar_g','calories')),
 ("Culver's",      *tot_and_cal(cv_core,'total_sugar_g','calories')),
 ("Dairy Queen",   *tot_and_cal(dq_core,'total_sugar_g','calories')),
]
print(f"\n{'chain':<16}{'n':>4}{'min':>7}{'p25':>7}{'med':>7}{'p75':>7}{'max':>7}   {'med_cal':>8}")
for name,sug,cal in t2:
    a=pctset(sug); s=summ(a); mc=np.percentile(pctset(cal),50)
    flag='  <-- n=2, percentiles degenerate' if s['n']<5 else ''
    print(f"{name:<16}{s['n']:>4}{s['min']:>7.0f}{s['p25']:>7.0f}{s['med']:>7.0f}{s['p75']:>7.0f}{s['max']:>7.0f}   {mc:>8.0f}{flag}")

# ================= TASK 3 : SERVING-SIZE CONFOUND (per 100 g) =================
print("\n\n########## TASK 3 — SERVING-SIZE CONFOUND: TOTAL SUGAR PER 100 g ##########")
print("Dairy Queen EXCLUDED: publishes no gram serving weights, so density cannot be computed.")
def per100(rows,skey,gkey):
    out=[]
    for r in rows:
        s=fnum(r[skey]); g=fnum(r[gkey])
        if s is not None and g: out.append(s/g*100)
    return out
t3=[
 ("Cold Stone",     per100(cs_icecream_likeit,'sugars_g','serving_weight_g'), [fnum(r['sugars_g']) for r in cs_icecream_likeit]),
 ("Baskin-Robbins", per100(br_scoop_4oz,'total_sugar_g','serving_size_g'),    [fnum(r['total_sugar_g']) for r in br_scoop_4oz]),
 ("Haagen-Dazs",    per100(hd_ic,'total_sugar_g','serving_size_g'),           [fnum(r['total_sugar_g']) for r in hd_ic]),
 ("Culver's",       per100(cv_core,'total_sugar_g','serving_size_g'),         [fnum(r['total_sugar_g']) for r in cv_core]),
]
rows_out=[]
for name,d,perserv in t3:
    a=pctset(d); ps=pctset(perserv)
    rows_out.append((name, np.percentile(ps,50), np.percentile(a,50), len(a)))
    print(f"   {name:<16} n={len(a):<3} median sugar/serving={np.percentile(ps,50):5.1f} g   median sugar/100g={np.percentile(a,50):5.1f} g")
per_serving_rank=[x[0] for x in sorted(rows_out,key=lambda x:-x[1])]
per_100g_rank   =[x[0] for x in sorted(rows_out,key=lambda x:-x[2])]
print(f"\n   Per-SERVING ranking (high->low total sugar): {per_serving_rank}")
print(f"   Per-100g   ranking (high->low density)     : {per_100g_rank}")
print(f"   ORDER DIFFERS? {'YES' if per_serving_rank!=per_100g_rank else 'NO'}")

# ================= TASK 4 : SIZE ESCALATION =================
print("\n\n########## TASK 4 — SIZE ESCALATION (smallest -> largest, same item) ##########")
def escalation(pairs):  # pairs = list of (small_sugar,large_sugar,small_cal,large_cal)
    ds=[L-S for S,L,_,_ in pairs]; ms=[L/S for S,L,_,_ in pairs if S>0]
    dc=[Lc-Sc for _,_,Sc,Lc in pairs]; mc=[Lc/Sc for _,_,Sc,Lc in pairs if Sc>0]
    return ds,ms,dc,mc
# Cold Stone Kids(85g)->Gotta Have It(340g)
byfl={}
for r in csb:
    if r['type']!='Ice Cream': continue
    byfl.setdefault(r['flavor'],{})[r['size']]=r
csp=[]
for fl,d in byfl.items():
    if 'Kids' in d and 'Gotta Have It' in d:
        k,g=d['Kids'],d['Gotta Have It']
        csp.append((fnum(k['sugars_g']),fnum(g['sugars_g']),fnum(k['calories']),fnum(g['calories'])))
ds,ms,dc,mc=escalation(csp)
print(f"\nCold Stone  Kids(85g) -> Gotta Have It(340g)   [n={len(csp)} flavors]  (portion weight x4.0)")
print(f"   total sugar: median +{np.median(ds):.0f} g  (median x{np.median(ms):.2f})   range +{min(ds):.0f}..+{max(ds):.0f} g")
print(f"   calories:    median +{np.median(dc):.0f} cal (median x{np.median(mc):.2f})")
# Baskin-Robbins 2.5oz -> 4oz
byb={}
for r in br:
    if r['category']!='Ice Cream (Scoop)': continue
    m=re.search(r'^(.*) \(([\d.]+ oz)\)$',r['item'])
    if m: byb.setdefault(m.group(1),{})[m.group(2)]=r
brp=[(fnum(d['2.5 oz']['total_sugar_g']),fnum(d['4 oz']['total_sugar_g']),fnum(d['2.5 oz']['calories']),fnum(d['4 oz']['calories']))
     for d in byb.values() if '2.5 oz' in d and '4 oz' in d]
ds,ms,dc,mc=escalation(brp)
print(f"\nBaskin-Robbins  2.5 oz -> 4 oz scoop   [n={len(brp)} flavors]  (portion weight x1.59)")
print(f"   total sugar: median +{np.median(ds):.0f} g  (median x{np.median(ms):.2f})")
print(f"   calories:    median +{np.median(dc):.0f} cal (median x{np.median(mc):.2f})")
# Culver's Concrete Mixer Mini -> Tall
byc={}
for r in cv:
    m=re.match(r'^(.*Concrete Mixer), (Mini|Short|Medium|Tall)$',r['item']) or re.match(r'^(.*Concrete Mix\w*), (Mini|Short|Medium|Tall)$',r['item'])
    if m: byc.setdefault(m.group(1),{})[m.group(2)]=r
cvp=[(fnum(d['Mini']['total_sugar_g']),fnum(d['Tall']['total_sugar_g']),fnum(d['Mini']['calories']),fnum(d['Tall']['calories']))
     for d in byc.values() if 'Mini' in d and 'Tall' in d]
ds,ms,dc,mc=escalation(cvp)
print(f"\nCulver's Concrete Mixer  Mini -> Tall   [n={len(cvp)} flavors]")
print(f"   total sugar: median +{np.median(ds):.0f} g  (median x{np.median(ms):.2f})")
print(f"   calories:    median +{np.median(dc):.0f} cal (median x{np.median(mc):.2f})")
# DQ Blizzard Mini -> Large
byd={}
for r in dq:
    if r['category']!='Blizzard': continue
    m=re.search(r'^(.*?) ?- ?(Mini|Small|Medium|Large)$',r['item'])
    if m: byd.setdefault(m.group(1).strip(),{})[m.group(2)]=r
dqp=[(fnum(d['Mini']['total_sugar_g']),fnum(d['Large']['total_sugar_g']),fnum(d['Mini']['calories']),fnum(d['Large']['calories']))
     for d in byd.values() if 'Mini' in d and 'Large' in d]
ds,ms,dc,mc=escalation(dqp)
print(f"\nDairy Queen Blizzard  Mini -> Large   [n={len(dqp)} flavors]")
print(f"   total sugar: median +{np.median(ds):.0f} g  (median x{np.median(ms):.2f})")
print(f"   calories:    median +{np.median(dc):.0f} cal (median x{np.median(mc):.2f})")

# ================= TASK 5 : ADD-ONS =================
print("\n\n########## TASK 5 — ADD-ONS (per single add-on, and a 2-add-on order) ##########")
cs_addon_cats={'Candy','Fruit','Nuts','Other Mix-ins','Toppings'}
cs_add=[r for r in csm if r['category'] in cs_addon_cats]
cv_add=[r for r in cv if r['category']=='Topping']
for name,rows,skey,ckey in [("Cold Stone mix-ins (Candy/Fruit/Nuts/Other/Toppings; Waffle excluded)",cs_add,'sugars_g','calories'),
                            ("Culver's toppings",cv_add,'total_sugar_g','calories')]:
    sug=pctset([fnum(r[skey]) for r in rows]); cal=pctset([fnum(r[ckey]) for r in rows])
    ms,mc=np.percentile(sug,50),np.percentile(cal,50)
    print(f"\n{name}  [n={len(rows)}]")
    print(f"   per single add-on : median sugar={ms:.0f} g   median calories={mc:.0f}")
    print(f"   typical 2-add-on order adds: ~{2*ms:.0f} g sugar, ~{2*mc:.0f} calories on top of the base")
print("\nBaskin-Robbins / Haagen-Dazs / Dairy Queen: NOT COMPUTABLE — no standalone")
print("   topping/mix-in items are published in a usable form in their source data.")

# ================= TASK 6 : DISCLOSURE GAP =================
print("\n\n########## TASK 6 — ADDED-SUGAR DISCLOSURE GAP (all 1,143 rows) ##########")
eff={'Cold Stone Creamery':'(none provided; pre-cleaned)','Baskin-Robbins':'2026-06-21',
     'Haagen-Dazs':'~2021-03','Dairy Queen':'2021-01',"Culver's":'2015 (© date)'}
order=["Cold Stone Creamery","Baskin-Robbins","Häagen-Dazs","Dairy Queen","Culver's"]
tot_pub=tot_blank=0
print(f"\n{'chain':<22}{'rows':>6}{'added_pub':>11}{'added_blank':>13}   effective_date")
for ch in order:
    rows=[r for r in allc if r['chain']==ch]
    pub=sum(1 for r in rows if r['added_sugar_g'].strip()); bl=len(rows)-pub
    tot_pub+=pub; tot_blank+=bl
    print(f"{ch:<22}{len(rows):>6}{pub:>11}{bl:>13}   {eff.get(ch.replace('ä','a'),eff.get(ch,'?'))}")
print(f"{'TOTAL':<22}{len(allc):>6}{tot_pub:>11}{tot_blank:>13}")

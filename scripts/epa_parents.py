"""Total 2023 direct greenhouse gas emissions per parent company from EPA GHGRP data.

Usage: python3 -I epa_parents.py <epa_dir> <out.json>
Keeps direct-emitter sectors only (drops fuel/gas supplier sectors, which count emissions
from products burned by customers) and drops biogenic CO2.
Output: {normalized_parent_name: {"n": display name, "t": tonnes CO2e, "f": facility count}}
"""
import json, glob, os, re, sys, collections

d, out = sys.argv[1], sys.argv[2]
SUPPLIER = {9, 10, 11, 12, 13, 16, 17}
rows = sum((json.load(open(f)) for f in glob.glob(os.path.join(d, "em_*.json"))), [])
tot = collections.Counter()
for r in rows:
    if r["sector_id"] in SUPPLIER or r["gas_id"] in (None, 8):
        continue
    tot[r["facility_id"]] += r["co2e_emission"] or 0
fac = {}
for f in glob.glob(os.path.join(d, "fac_[0-9]*.json")):
    for r in json.load(open(f)):
        fac[r["facility_id"]] = r

SUFFIX = re.compile(r"\b(the|inc|incorporated|corp|corporation|co|company|companies|llc|lp|l p|ltd|limited|plc|holdings?|group|n a|na|sa|nv|ag|se)\b")
def norm(s):
    s = s.lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = SUFFIX.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()

parents = {}
PART = re.compile(r"^(.*?)\s*\((\d+(?:\.\d+)?)%\)\s*$")
for fid, t in tot.items():
    f = fac.get(fid)
    if not f or not f.get("parent_company"):
        continue
    for part in f["parent_company"].split(";"):
        part = part.strip()
        m = PART.match(part)
        name, pct = (m.group(1), float(m.group(2)) / 100) if m else (part, 1.0)
        k = norm(name)
        if not k:
            continue
        p = parents.setdefault(k, {"n": name.strip(), "t": 0.0, "f": 0})
        p["t"] += t * pct
        p["f"] += 1
json.dump(parents, open(out, "w"))
print(len(tot), "facilities,", round(sum(tot.values()) / 1e6), "Mt direct;", len(parents), "parent companies")
top = sorted(parents.values(), key=lambda p: -p["t"])[:8]
for p in top:
    print(round(p["t"] / 1e6, 1), "Mt", p["n"], p["f"])

"""Build auto.json: automatic red-flag checks for every stock from EPA and SEC records.

Usage: python3 -I build_auto.py <data_dir> <stocks.json> <out auto.json>
Per ticker: {"e": [code, tonnes, intensity, epa_name], "g": [restatement_date, late_filings,
             auditor_changes, listing_notices], "sic": "3571 Electronic Computers", "x": "f"}
code: k = no red flag, w = watch, c = concern, n = heavy industry not matched in EPA data
"""
import glob, json, os, re, sys

d, stocks_p, out_p = sys.argv[1:4]
stocks = json.load(open(stocks_p))
subs = {}
for line in open(os.path.join(d, "sec", "submissions.jsonl")):
    try:
        r = json.loads(line)
        subs[r["t"]] = r
    except Exception:
        pass
parents = json.load(open(os.path.join(d, "epa", "parents.json")))
ypath = os.path.join(d, "epa", "year.txt")
epa_year = open(ypath).read().strip() if os.path.exists(ypath) else ""

nospace = {}
for k, v in parents.items():
    ks = k.replace(" ", "")
    if len(ks) >= 5 and (ks not in nospace or v["t"] > nospace[ks]["t"]):
        nospace[ks] = v
rev = {}
for c in ("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "RevenueFromContractWithCustomerIncludingAssessedTax", "RegulatedAndUnregulatedOperatingRevenue"):
    for p in sorted(glob.glob(os.path.join(d, "sec", f"frame_{c}_CY*.json"))):
        if os.path.exists(p):
            for x in json.load(open(p))["data"]:
                rev[x["cik"]] = max(rev.get(x["cik"], 0), x["val"])

SUFFIX = re.compile(r"\b(the|inc|incorporated|corp|corporation|co|company|companies|llc|lp|l p|ltd|limited|plc|holdings?|group|n a|na|sa|nv|ag|se|de|new)\b")
def norm(s):
    s = (s or "").lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = SUFFIX.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()

def sic_flags(sic):
    try:
        n = int(sic)
    except (TypeError, ValueError):
        return ""
    f = ""
    if 2100 <= n <= 2199: f += "t"
    if n in (2082, 2084, 2085, 5181, 5182): f += "a"
    if 3480 <= n <= 3489 or 3760 <= n <= 3769 or n == 3795: f += "w"
    if 1220 <= n <= 1241 or n in (1311, 1321, 1381, 1382, 1389, 2911, 2990, 4922, 4923, 5171, 5172) or 4610 <= n <= 4619: f += "f"
    return f

def heavy(sic):
    try:
        n = int(sic)
    except (TypeError, ValueError):
        return False
    if 2830 <= n <= 2836:  # pharmaceuticals and biotech, not heavy industry
        return False
    return n // 100 in (10, 12, 13, 14, 26, 28, 29, 32, 33, 49)

out, stats = {}, {"k": 0, "w": 0, "c": 0, "n": 0, "matched": 0}
for s in stocks:
    t = s[0]
    r = subs.get(t)
    if not r:
        continue
    # Environmental: EPA direct emissions matched by company name
    p = parents.get(norm(r["name"])) or parents.get(norm(s[1])) or nospace.get(norm(r["name"]).replace(" ", "")) or nospace.get(norm(s[1]).replace(" ", ""))
    rv = rev.get(r["cik"], 0) / 1e6  # $ millions
    if p and p["t"] > 0:
        stats["matched"] += 1
        tn = p["t"]; it = tn / rv if rv > 0 else None
        if (it is not None and it >= 1000) or tn >= 20e6 or (it is None and tn >= 5e6): code = "c"
        elif (it is not None and it >= 200) or tn >= 2e6 or (it is None and tn >= 5e5): code = "w"
        else: code = "k"
        e = [code, round(tn), round(it) if it is not None else None, p["n"]]
    else:
        e = ["n" if heavy(r["sic"]) else "k", 0, None, None]
    stats[e[0]] += 1
    # Governance: SEC filing red flags
    rest = [f[1] for f in r["f"] if f[0].startswith("8-K") and "4.02" in (f[2] or "")]
    late = [f for f in r["f"] if f[0] in ("NT 10-K", "NT 10-Q", "NT 20-F") and f[1] >= "2023-01-01"]
    aud = [f for f in r["f"] if f[0].startswith("8-K") and "4.01" in (f[2] or "") and f[1] >= "2023-01-01"]
    lst = [f for f in r["f"] if f[0].startswith("8-K") and "3.01" in (f[2] or "") and f[1] >= "2024-01-01"]
    g = [max(rest) if rest else 0, len(late), len(aud), len(lst)]
    out[t] = {"c": r["cik"], "e": e, "g": g, "sic": f"{r['sic']} {r['sicd']}" if r.get("sic") else "", "x": sic_flags(r.get("sic"))}

import datetime
today = datetime.date.today().strftime("%m/%d/%Y")
out["_meta"] = {"date": today, "price_date": os.environ.get("PRICE_DATE", today), "epa_year": epa_year}
with open(out_p, "w") as f:
    json.dump(out, f, separators=(",", ":"))
print(len(out), "stocks scored;", stats)
print("AAPL", out.get("AAPL"))

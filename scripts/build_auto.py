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
    if 1000 <= n <= 1099 or 1220 <= n <= 1241 or 1400 <= n <= 1499: f += "m"
    if 1220 <= n <= 1241 or n in (1311, 1321, 1381, 1382, 1389, 2911, 2990, 4922, 4923, 5171, 5172) or 4610 <= n <= 4619: f += "f"
    return f

def exposure(sic):
    """Industry risk, the way ESG raters weigh exposure before company behavior.
    Returns (environmental, labor) levels: c = very high, w = elevated, k = typical."""
    try:
        n = int(sic)
    except (TypeError, ValueError):
        return ["k", "k"]
    m = n // 100
    pharma = 2830 <= n <= 2836
    if (m in (10, 12, 13, 14, 26, 29) or 3240 <= n <= 3299 or 3310 <= n <= 3399 or (m == 28 and not pharma)
            or n in (4512, 4911, 4931, 4991) or 4920 <= n <= 4924):
        e = "c"
    elif (1 <= m <= 9 or 15 <= m <= 17 or 40 <= m <= 47 or n in (5171, 5172)
          or (20 <= m <= 39 and not (pharma or 3570 <= n <= 3579 or 3660 <= n <= 3679 or 3810 <= n <= 3851))):
        e = "w"
    else:
        e = "k"
    lab = (1 <= m <= 17 or 2011 <= n <= 2015 or m in (22, 23, 24, 42) or 52 <= m <= 59
           or n in (4953, 5812, 7011, 7349, 7363, 7381, 8050, 8051, 8052, 8060))
    return [e, "w" if lab else "k"]

def heavy(sic):
    try:
        n = int(sic)
    except (TypeError, ValueError):
        return False
    if 2830 <= n <= 2836:  # pharmaceuticals and biotech, not heavy industry
        return False
    return n // 100 in (10, 12, 13, 14, 26, 28, 29, 32, 33, 49)

# Labor Department: OSHA safety violations and Wage and Hour cases, by employer name
dol_dir = os.path.join(d, "dol")
insp_files = sorted(glob.glob(os.path.join(dol_dir, "osha_insp_*.json")))
have_dol = bool(insp_files)
osha, whd = {}, {}
if have_dol:
    def est_key(name):
        n = (name or "").lower()
        n = re.split(r"\b(dba|d/b/a|aka)\b| - |#|\(", n)[0]
        n = norm(n)
        n = re.sub(r"( no)?( \d+)+$", "", n).strip()
        while True:
            m = re.sub(r" (store|stores|unit|plant|facility|warehouse|location|site|services|service|usa|us|of america|fulfillment|distribution center|dc|t|operations)$", "", n)
            if m == n:
                return n
            n = m
    act = {}
    for f in insp_files:
        for r in json.load(open(f)):
            k = est_key(r.get("estab_name"))
            if k:
                act[r["activity_nr"]] = k
                osha.setdefault(k, [0, 0, 0, 0.0, 0])[4] += 1
    for f in sorted(glob.glob(os.path.join(dol_dir, "osha_viol_*.json"))):
        for r in json.load(open(f)):
            k = act.get(r.get("activity_nr"))
            if not k or (r.get("delete_flag") or "").upper() == "X":
                continue
            o = osha[k]
            vt = (r.get("viol_type") or "").upper()
            if vt == "S": o[0] += 1
            elif vt == "W": o[1] += 1
            elif vt == "R": o[2] += 1
            try:
                o[3] += float(r.get("current_penalty") or 0)
            except ValueError:
                pass
    for f in sorted(glob.glob(os.path.join(dol_dir, "whd_*.json"))):
        for r in json.load(open(f)):
            keys = {est_key(r.get("trade_nm")), est_key(r.get("legal_name"))} - {""}
            for k in keys:
                w = whd.setdefault(k, [0.0, 0, 0.0, 0, 0])
                for i, fld in ((0, "bw_atp_amt"), (1, "ee_atp_cnt"), (2, "cmp_assd")):
                    try:
                        w[i] += float(r.get(fld) or 0)
                    except ValueError:
                        pass
                if str(r.get("flsa_repeat_violator") or "").upper() in ("R", "Y", "1", "TRUE"):
                    w[3] = 1
                w[4] += 1
    print("DOL:", len(osha), "OSHA employers,", len(whd), "WHD employers")
osha_ns = {k.replace(" ", ""): v for k, v in osha.items() if len(k.replace(" ", "")) >= 5}
whd_ns = {k.replace(" ", ""): v for k, v in whd.items() if len(k.replace(" ", "")) >= 5}
def dol_lookup(table, table_ns, *names):
    for nm in names:
        k = norm(nm)
        if k in table:
            return table[k]
        if k.replace(" ", "") in table_ns:
            return table_ns[k.replace(" ", "")]
    return None

out, stats = {}, {"k": 0, "w": 0, "c": 0, "n": 0, "matched": 0, "osha": 0, "whd": 0}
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
    sdata = None
    if have_dol:
        o = dol_lookup(osha, osha_ns, r["name"], s[1])
        w = dol_lookup(whd, whd_ns, r["name"], s[1])
        stats["osha"] += bool(o); stats["whd"] += bool(w)
        sdata = [o[0], o[1], o[2], round(o[3]), o[4]] if o else [0, 0, 0, 0, 0]
        sdata += [round(w[0]), int(w[1]), round(w[2]), w[3], w[4]] if w else [0, 0, 0, 0, 0]
    out[t] = {"c": r["cik"], "e": e, "g": g, "s": sdata, "sic": f"{r['sic']} {r['sicd']}" if r.get("sic") else "", "x": sic_flags(r.get("sic")), "r": exposure(r.get("sic"))}
    k = r.get("k")
    if k:
        try:
            ex = json.load(open(os.path.join(d, "dol", "ex21", k[2] + ".json")))
            if ex.get("ok") and ex.get("c"):
                out[t]["n"] = [ex["c"], k[0], k[1]]
        except Exception:
            pass

import datetime
today = datetime.date.today().strftime("%m/%d/%Y")
out["_meta"] = {"date": today, "price_date": os.environ.get("PRICE_DATE", today), "epa_year": epa_year}
with open(out_p, "w") as f:
    json.dump(out, f, separators=(",", ":"))
print(len(out), "stocks scored;", stats)
print("AAPL", out.get("AAPL"))

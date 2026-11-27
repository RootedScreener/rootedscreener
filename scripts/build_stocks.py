"""Build stocks.json for Ethical Stock Check from the daily US-Stock-Symbols lists.

Usage: python3 -I build_stocks.py <data_dir> <out_file>
Each output line is one record: [ticker, name, sector, industry, price, market_cap_millions, flags, flag_basis]
flags: string of keys t=tobacco a=alcohol g=gambling w=weapons f=fossil fuels m=mining
flag_basis: "i" = flagged from industry classification, "k" = from the starter list of known companies
"""
import json, re, sys, os

data_dir, out = sys.argv[1], sys.argv[2]
rows = []
for ex in ("nasdaq", "nyse", "amex"):
    with open(os.path.join(data_dir, ex + ".json")) as f:
        rows += json.load(f)

SKIP_NAME = re.compile(r"\b(warrants?|units?|rights?|preferred|(?<!american )depositary shares? each|notes? due|subordinated|debentures?|perpetual|%)\b", re.I)
SUFFIX = re.compile(r"\s+(class [a-c] )?(common stock|common shares|ordinary shares|american depositary shares|american depository shares|ads|shares of beneficial interest|common units).*$", re.I)

# Industry classifications that clearly mean a business line
IND_FLAGS = {
    "Tobacco": "t",
    "Coal Mining": "f", "Integrated oil Companies": "f", "Oil & Gas Production": "f",
    "Oil Refining/Marketing": "f", "Oil/Gas Transmission": "f", "Oilfield Services/Equipment": "f",
    "Oil and Gas Field Machinery": "f",
    "Ordnance And Accessories": "w",
    "Metal Mining": "m", "Precious Metals": "m", "Other Metals and Minerals": "m",
    "Mining & Quarrying of Nonmetallic Minerals (No Fuels)": "m",
}
# Starter list of well-known companies whose main business falls in a category
KNOWN = {
    "t": "MO PM BTI TPB UVV VGR",
    "a": "BUD STZ DEO TAP SAM MGPI ABEV BF.A BF.B BF/A BF/B DTC",
    "g": "LVS WYNN MGM CZR PENN DKNG CHDN BYD RRR MCRI GDEN RSI MLCO LNW EVRI FLUT ACEL INSE BALY SGHC",
    "w": "LMT RTX NOC GD LHX HII SWBI RGR AXON AOUT OLN KTOS AVAV BWXT AMMO",
}
known = {}
for k, s in KNOWN.items():
    for t in s.split():
        known.setdefault(t, set()).add(k)

out_rows, seen = [], set()
for r in rows:
    t = r["symbol"].strip().replace("/", ".")
    name = r["name"].strip()
    if not t or "^" in t or SKIP_NAME.search(name) or t in seen:
        continue
    seen.add(t)
    clean = SUFFIX.sub("", name).strip().rstrip(",")
    try:
        price = round(float(r["lastsale"].replace("$", "").replace(",", "")), 2)
    except ValueError:
        price = None
    try:
        cap = round(float(r["marketCap"] or 0) / 1e6, 1)
    except ValueError:
        cap = 0
    flags, basis = set(), ""
    if r["industry"] in IND_FLAGS:
        flags.add(IND_FLAGS[r["industry"]]); basis = "i"
    if r["industry"] == "Coal Mining":
        flags.add("m")
    if t in known:
        flags |= known[t]; basis = "k"
    out_rows.append([t, clean, r["sector"] or "", (r["industry"] or "").strip(), price, cap,
                     "".join(sorted(flags)), basis])

out_rows.sort(key=lambda x: -x[5])
with open(out, "w") as f:
    f.write("[\n" + ",\n".join(json.dumps(x, separators=(",", ":")) for x in out_rows) + "\n]\n")
print(len(out_rows), "stocks;", sum(1 for x in out_rows if x[6]), "flagged")

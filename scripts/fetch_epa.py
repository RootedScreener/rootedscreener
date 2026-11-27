"""Download the latest year of EPA Greenhouse Gas Reporting Program facility data.

Usage: python3 fetch_epa.py <out_dir>
Writes fac_<n>.json (facilities with parent companies), em_<n>.json (emissions rows) and year.txt.
"""
import json, os, sys, time, urllib.request, datetime

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
BASE = "https://data.epa.gov/efservice"

def get(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "EthicalStockCheck"}), timeout=300) as r:
                return json.load(r)
        except Exception as e:
            print("retry", url, e, flush=True)
            time.sleep(10 * (i + 1))
    raise SystemExit("EPA download failed: " + url)

def count(table, year):
    return get(f"{BASE}/{table}/YEAR/{year}/COUNT/JSON")[0]["TOTALQUERYRESULTS"]

year = datetime.date.today().year - 1
while count("PUB_DIM_FACILITY", year) == 0:
    year -= 1
print("EPA year", year, flush=True)
for table, prefix, step in (("PUB_DIM_FACILITY", "fac", 5000), ("PUB_FACTS_SECTOR_GHG_EMISSION", "em", 10000)):
    n = count(table, year)
    for a in range(0, n, step):
        rows = get(f"{BASE}/{table}/YEAR/{year}/ROWS/{a}:{a + step - 1}/JSON")
        json.dump(rows, open(os.path.join(out, f"{prefix}_{a}.json"), "w"))
        print(table, a, len(rows), flush=True)
open(os.path.join(out, "year.txt"), "w").write(str(year))

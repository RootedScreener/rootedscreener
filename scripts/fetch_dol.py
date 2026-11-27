"""Download Labor Department enforcement records month by month: OSHA inspections and violations,
and Wage and Hour Division (WHD) cases since 2021.

Usage: DOL_API_KEY=... python3 fetch_dol.py <out_dir>
Each month is saved to its own file, so a run that stops partway keeps what it got, and a later
run (or a cached copy from the last nightly build) only fetches what's missing. The three most
recent months are always refreshed. The script never exits with an error: if the Labor Department
API is down, the build carries on with whatever data is already on disk.
"""
import datetime, json, os, sys, time, urllib.parse, urllib.request

out = sys.argv[1]
key = os.environ.get("DOL_API_KEY", "").strip()
if not key:
    print("DOL_API_KEY not set; skipping Labor Department data")
    sys.exit(0)
os.makedirs(out, exist_ok=True)
BASE = "https://apiprod.dol.gov/v4/get"
PAGE = 5000
DEADLINE = time.time() + float(os.environ.get("DOL_MAX_MINUTES", "40")) * 60
SETS = [
    ("osha_insp", "OSHA", "inspection", "open_date", ["activity_nr", "estab_name", "open_date"]),
    ("osha_viol", "OSHA", "violation", "issuance_date", ["activity_nr", "viol_type", "current_penalty", "delete_flag"]),
    ("whd", "WHD", "enforcement", "findings_end_date", ["trade_nm", "legal_name", "bw_atp_amt", "ee_atp_cnt", "cmp_assd", "flsa_repeat_violator", "findings_end_date"]),
]

class Down(Exception):
    pass

def get(agency, ep, fields, flt, offset):
    q = urllib.parse.urlencode({"X-API-KEY": key, "limit": PAGE, "offset": offset, "fields": ",".join(fields),
                                "filter_object": json.dumps(flt)})
    url = f"{BASE}/{agency}/{ep}/json?{q}"
    for i in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "EthicalStockCheck"}), timeout=180) as r:
                d = json.load(r)
            if "data" in d:
                return d["data"]
        except Exception as e:
            print("retry", ep, flt["and"][0]["value"], offset, e, flush=True)
        time.sleep(min(60, 10 * (i + 1)))
    raise Down(ep)

def months():
    d = datetime.date(2021, 1, 1)
    today = datetime.date.today()
    while d <= today:
        nxt = (d.replace(day=28) + datetime.timedelta(days=4)).replace(day=1)
        yield d, nxt
        d = nxt

recent = datetime.date.today() - datetime.timedelta(days=95)
done = fetched = 0
try:
    for start, end in months():
        for prefix, agency, ep, field, fields in SETS:
            path = os.path.join(out, f"{prefix}_{start:%Y-%m}.json")
            if os.path.exists(path) and start < recent:
                done += 1
                continue
            if time.time() > DEADLINE:
                raise Down("time limit")
            flt = {"and": [{"field": field, "operator": "gt", "value": (start - datetime.timedelta(days=1)).isoformat()},
                           {"field": field, "operator": "lt", "value": end.isoformat()}]}
            rows, off = [], 0
            while True:
                page = get(agency, ep, fields, flt, off)
                rows += page
                off += PAGE
                if len(page) < PAGE:
                    break
            json.dump(rows, open(path + ".tmp", "w"), separators=(",", ":"))
            os.replace(path + ".tmp", path)
            fetched += 1
            print(prefix, f"{start:%Y-%m}", len(rows), flush=True)
except Down as e:
    print("Labor Department API unavailable or out of time (" + str(e) + "); continuing with data on disk")
print(f"DOL months: {done} cached, {fetched} fetched")

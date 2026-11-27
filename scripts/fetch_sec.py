"""Fetch SEC submissions for every stock in stocks.json and keep only what the scoring needs.

Usage: python3 -I fetch_sec.py <stocks.json> <company_tickers_exchange.json> <out.jsonl>
Output: one JSON object per line: {t, cik, name, sic, sicd, f: [[form, date, items], ...], k: [form, date, accession] of latest annual report}
Resumable: tickers already in out.jsonl are skipped.
"""
import json, sys, time, threading, urllib.request, os
from concurrent.futures import ThreadPoolExecutor

stocks_p, map_p, out_p = sys.argv[1:4]
UA = "EthicalStockCheck admin@ethicalstockcheck.com"
stocks = json.load(open(stocks_p))
m = json.load(open(map_p))
cik_of = {}
for cik, name, tk, ex in m["data"]:
    if tk:
        cik_of.setdefault(tk.upper().replace("-", "."), cik)
done = set()
if os.path.exists(out_p):
    for line in open(out_p):
        try:
            done.add(json.loads(line)["t"])
        except Exception:
            pass
todo = [(s[0], cik_of[s[0]]) for s in stocks if s[0] in cik_of and s[0] not in done]
print(f"{len(stocks)} stocks, {len(cik_of)} SEC tickers, {len(todo)} to fetch", flush=True)

lock = threading.Lock()
rate_lock = threading.Lock()
last = [0.0]
def wait_rate():
    with rate_lock:
        gap = 0.12 - (time.time() - last[0])
        if gap > 0:
            time.sleep(gap)
        last[0] = time.time()

out = open(out_p, "a")
cache = {}
def get(t, cik):
    if cik in cache:
        rec = dict(cache[cik]); rec["t"] = t
        with lock:
            out.write(json.dumps(rec) + "\n")
        return
    url = f"https://data.sec.gov/submissions/CIK{cik:010d}.json"
    for attempt in range(4):
        wait_rate()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
            d = json.load(urllib.request.urlopen(req, timeout=30))
            r = d["filings"]["recent"]
            f = [[fo, dt, it] for fo, dt, it in zip(r["form"], r["filingDate"], r.get("items", [""] * len(r["form"]))) if dt >= "2021-01-01"]
            rec = {"t": t, "cik": cik, "name": d.get("name"), "sic": d.get("sic"), "sicd": d.get("sicDescription"), "f": f}
            for fo, dt, acc in zip(r["form"], r["filingDate"], r["accessionNumber"]):
                if fo in ("10-K", "20-F", "40-F", "10-K405"):
                    rec["k"] = [fo, dt, acc]
                    break
            cache[cik] = rec
            with lock:
                out.write(json.dumps(rec) + "\n")
            return
        except Exception as e:
            time.sleep(2 * (attempt + 1))
    print("failed", t, flush=True)

with ThreadPoolExecutor(12) as ex:
    for i, _ in enumerate(ex.map(lambda a: get(*a), todo)):
        if i % 500 == 0:
            print(i, flush=True); out.flush()
out.close()
print("done", flush=True)

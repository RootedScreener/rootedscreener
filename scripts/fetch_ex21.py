"""Find the countries where each company lists subsidiaries, from Exhibit 21 of its latest annual report.

Usage: python3 -I fetch_ex21.py <submissions.jsonl> <cache_dir>
Writes <cache_dir>/<accession>.json = {"c": [countries], "ok": bool} for each annual report it reads.
Cached by accession, so each report is read once; new reports are picked up as they are filed.
Stops after EX21_MAX_MINUTES (default 30) and carries on next night.
"""
import json, os, re, sys, time, threading, html, urllib.request
from concurrent.futures import ThreadPoolExecutor

sub_p, cache = sys.argv[1:3]
os.makedirs(cache, exist_ok=True)
UA = "EthicalStockCheck admin@ethicalstockcheck.com"
DEADLINE = time.time() + 60 * float(os.environ.get("EX21_MAX_MINUTES", "30"))

COUNTRIES = """Afghanistan|Albania|Algeria|Andorra|Angola|Anguilla|Argentina|Armenia|Aruba|Australia|Austria|Azerbaijan|Bahamas|Bahrain|Bangladesh|Barbados|Belarus|Belgium|Belize|Benin|Bermuda|Bhutan|Bolivia|Bosnia and Herzegovina|Botswana|Brazil|British Virgin Islands|Brunei|Bulgaria|Burkina Faso|Burundi|Cambodia|Cameroon|Canada|Cayman Islands|Chile|China|Colombia|Costa Rica|Croatia|Cuba|Curacao|Cyprus|Czech Republic|Denmark|Djibouti|Dominican Republic|Ecuador|Egypt|El Salvador|Estonia|Ethiopia|Fiji|Finland|France|Gabon|Gambia|Ghana|Gibraltar|Greece|Greenland|Guam|Guatemala|Guernsey|Guyana|Haiti|Honduras|Hong Kong|Hungary|Iceland|India|Indonesia|Iran|Iraq|Ireland|Isle of Man|Israel|Italy|Jamaica|Japan|Jersey|Jordan|Kazakhstan|Kenya|Kosovo|Kuwait|Kyrgyzstan|Laos|Latvia|Lebanon|Liberia|Libya|Liechtenstein|Lithuania|Luxembourg|Macau|Madagascar|Malawi|Malaysia|Maldives|Mali|Malta|Marshall Islands|Mauritania|Mauritius|Mexico|Moldova|Monaco|Mongolia|Montenegro|Morocco|Mozambique|Myanmar|Namibia|Nepal|Netherlands|New Zealand|Nicaragua|Niger|Nigeria|North Macedonia|Norway|Oman|Pakistan|Palestine|Panama|Papua New Guinea|Paraguay|Peru|Philippines|Poland|Portugal|Puerto Rico|Qatar|Romania|Russia|Rwanda|Saudi Arabia|Senegal|Serbia|Seychelles|Sierra Leone|Singapore|Slovakia|Slovenia|South Africa|South Korea|South Sudan|Spain|Sri Lanka|Sudan|Suriname|Sweden|Switzerland|Syria|Taiwan|Tajikistan|Tanzania|Thailand|Togo|Trinidad and Tobago|Tunisia|Turkey|Turkmenistan|Uganda|Ukraine|United Arab Emirates|United Kingdom|United States|Uruguay|Uzbekistan|Venezuela|Vietnam|Yemen|Zambia|Zimbabwe""".split("|")
ALIAS = {
    "People's Republic of China": "China", "PRC": "China", "P.R.C.": "China", "Mainland China": "China",
    "England": "United Kingdom", "Scotland": "United Kingdom", "Wales": "United Kingdom", "Northern Ireland": "United Kingdom",
    "U.K.": "United Kingdom", "Great Britain": "United Kingdom",
    "Korea": "South Korea", "Republic of Korea": "South Korea", "U.A.E.": "United Arab Emirates", "UAE": "United Arab Emirates", "Dubai": "United Arab Emirates", "Abu Dhabi": "United Arab Emirates",
    "The Netherlands": "Netherlands", "Holland": "Netherlands", "Czechia": "Czech Republic", "Russian Federation": "Russia",
    "Viet Nam": "Vietnam", "Türkiye": "Turkey", "Turkiye": "Turkey", "Macao": "Macau", "Curaçao": "Curacao",
    "Republic of Georgia": "Georgia", "Ivory Coast": "Cote d'Ivoire", "Côte d'Ivoire": "Cote d'Ivoire", "Cote d'Ivoire": "Cote d'Ivoire",
    "Democratic Republic of the Congo": "DR Congo", "Republic of the Congo": "Congo", "Macedonia": "North Macedonia",
    "New South Wales": "Australia", "Inner Mongolia": "China", "Slovak Republic": "Slovakia", "B.V.I.": "British Virgin Islands", "BVI": "British Virgin Islands",
}
US_STATES = """Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|Florida|Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming|District of Columbia""".split("|")
names = {c: c for c in COUNTRIES}
names.update(ALIAS)
# Longest names first so "Papua New Guinea" wins over "Guinea", "Dominican Republic" over "Dominica".
pat = re.compile(r"(?<![A-Za-z])(?<!New )(?<!South )(" + "|".join(re.escape(k) for k in sorted(names, key=len, reverse=True)) + r")(?![A-Za-z])")
pat_us = re.compile(r"(?<![A-Za-z])(" + "|".join(US_STATES) + r"|U\.S\.A\.|USA)(?![A-Za-z])")
# "South Korea", "South Africa", "South Sudan" are matched before the lookbehind can block them because they are whole keys.
pat_south = re.compile(r"(?<![A-Za-z])(South Africa|South Korea|South Sudan|New Zealand)(?![A-Za-z])")

def countries(text):
    found = set()
    for m in pat.finditer(text):
        k = m.group(1)
        if k == "Jersey" and text[m.end():m.end() + 5] == " City":
            continue
        if k in ("Lebanon", "Peru", "Mexico", "Panama", "Jordan") and re.match(r",? *(" + "|".join(US_STATES) + ")", text[m.end():m.end() + 20]):
            continue  # US towns such as "Lebanon, Ohio"
        found.add(names[k])
    for m in pat_south.finditer(text):
        found.add(names[m.group(1)])
    if pat_us.search(text):
        found.add("United States")
    return sorted(found)

def done(acc):
    # Reports with no subsidiary list are re-checked, in case an earlier read was throttled.
    try:
        return json.load(open(os.path.join(cache, acc + ".json"))).get("ok", False)
    except Exception:
        return False

rate_lock = threading.Lock(); last = [0.0]
def get(url):
    with rate_lock:
        gap = 0.15 - (time.time() - last[0])
        if gap > 0:
            time.sleep(gap)
        last[0] = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
    return urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")

def strip(h):
    h = re.sub(r"(?is)<(script|style).*?</\1>", " ", h)
    h = re.sub(r"<[^>]+>", " ", h)
    return re.sub(r"\s+", " ", html.unescape(h))

def one(cik, acc, form):
    out = os.path.join(cache, acc + ".json")
    if done(acc) or time.time() > DEADLINE:
        return
    base = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/"
    try:
        idx = get(base + acc + "-index.htm")
    except Exception:
        return  # try again another night
    if "Document Format Files" not in idx:
        return  # throttled or error page; try again another night
    docs = []
    for row in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", idx):
        cells = re.findall(r"(?is)<td[^>]*>(.*?)</td>", row)
        if len(cells) >= 4 and re.match(r"\s*EX-(21|8)\b" if form == "20-F" else r"\s*EX-21", strip(cells[3])):
            m = re.search(r'href="([^"]+)"', cells[2])
            if m:
                docs.append(m.group(1))
    if not docs:
        json.dump({"c": [], "ok": False}, open(out, "w"))
        return
    text = ""
    for d in docs[:2]:
        url = d if d.startswith("http") else "https://www.sec.gov" + d if d.startswith("/") else base + d
        try:
            text += " " + strip(get(url))
        except Exception:
            return
    json.dump({"c": countries(text), "ok": True}, open(out, "w"))

todo = {}
for line in open(sub_p):
    try:
        r = json.loads(line)
    except Exception:
        continue
    if r.get("k") and r["k"][0] in ("10-K", "10-K405", "20-F", "40-F"):
        todo[r["k"][2]] = (r["cik"], r["k"][0])
todo = [(c, a, f) for a, (c, f) in todo.items() if not done(a)]
print(f"Exhibit 21: {len(todo)} annual reports to read", flush=True)
with ThreadPoolExecutor(8) as ex:
    for i, _ in enumerate(ex.map(lambda a: one(*a), todo)):
        if i % 500 == 0:
            print(i, flush=True)
print("Exhibit 21 done; cached:", len(os.listdir(cache)), flush=True)

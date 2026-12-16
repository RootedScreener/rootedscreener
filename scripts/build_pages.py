"""Generate one search-friendly page per stock, plus sitemap.xml and robots.txt.

Usage: python3 build_pages.py <site_dir> <base_url>
Reads stocks.json, auto.json and reports.json from site_dir. Writes stock/<ticker>/index.html,
sitemap.xml, robots.txt, and fills the <!--POPULAR--> and <!--HEADEXTRA--> slots in index.html.
"""
import json, os, sys, html, datetime

site, base = sys.argv[1], sys.argv[2].rstrip("/")
stocks = json.load(open(os.path.join(site, "stocks.json")))
auto = json.load(open(os.path.join(site, "auto.json")))
reports = json.load(open(os.path.join(site, "reports.json")))
meta = auto.get("_meta", {})
NOTES = reports.get("_notes", {})
def notes_of(t):
    n = NOTES.get(t)
    if isinstance(n, str):
        n = NOTES.get(n)
    return n if isinstance(n, dict) and isinstance(n.get("notes"), list) else None
ALIAS = {"GOOG": "GOOGL"}
TIES = reports.get("_ties", {})
TSRC = reports.get("_tsrc", {})
def tie_of(t):
    v = TIES.get(t)
    if isinstance(v, str):
        v = TIES.get(v)
    return v if isinstance(v, list) else None
E = html.escape
EXC = [("t", "Tobacco"), ("a", "Alcohol"), ("g", "Gambling"), ("w", "Weapons & firearms"), ("f", "Fossil fuels"), ("m", "Mining"), ("z", "Conflict-zone ties")]
IND = {"E": ["Carbon footprint", "Clean energy", "Waste management", "Resource use"],
       "S": ["Labor standards", "Employee treatment", "Human & consumer rights", "Diversity & community", "Right to repair"],
       "G": ["Board accountability", "Transparency", "Executive pay", "Anti-corruption"]}
PN = {"E": "Environmental", "S": "Social", "G": "Governance"}
FULL = {"g": 92, "w": 50, "c": 20}
AUTOP = {"k": 70, "w": 50, "c": 20}
EXPP = {"k": 70, "w": 50, "c": 25}
EXT = {"E": {"c": "Its industry is among the highest-impact for emissions and pollution, which raises its environmental risk.", "w": "Its industry has an above-average environmental footprint.", "k": "Its industry has a low direct environmental footprint."},
       "S": {"w": "Its industry has higher-than-average worker safety and labor risks.", "k": "Its industry has typical worker safety and labor risks."}}
NOTE_PILLAR = {"Carbon footprint": "E", "Clean energy": "E", "Fossil fuel financing": "E", "Human & consumer rights": "S", "Consumer rights": "S",
               "Community impact": "S", "Employee treatment": "S", "Labor standards": "S", "Right to repair": "S", "Board accountability": "G", "Executive pay": "G",
               "Regulatory record": "G", "Transparency": "G", "Anti-corruption": "G"}
WORD = {"A": "Strong match", "B": "Good match", "C": "Mixed record", "D": "Weak record", "F": "Poor record"}
LABEL = {"g": "Good", "k": "No red flag", "w": "Watch", "c": "Concern", "n": "Not checked"}

def jr(x):
    return int(x + 0.5) if x >= 0 else -int(-x + 0.5)
def sum_txt(v, res):
    return f"({' + '.join(map(str, v))}) ÷ {len(v)} = {res}" if len(v) > 1 else f"{res}"
XW = {"E": {"k": "Low", "w": "Elevated", "c": "Very high"}, "S": {"k": "Typical", "w": "Elevated", "c": "Very high"}}
SWORD = {"g": "Good", "k": "Clear", "w": "Watch", "c": "Concern", "n": "Not checked"}

def grade(o):
    return "A" if o >= 80 else "B" if o >= 68 else "C" if o >= 55 else "D" if o >= 40 else "F"
def tone(v):
    return "g" if v >= 68 else "w" if v >= 50 else "c"
def slug(t):
    return t.lower().replace(".", "-")
def fmt_t(n):
    return f"{n / 1e6:.0f} million" if n >= 1e7 else f"{n / 1e6:.1f} million" if n >= 1e6 else f"{round(n / 1000):,},000"

def full_report(t):
    r = reports.get(t) or reports.get(ALIAS.get(t, ""))
    if not r:
        return None
    sc, calc = {}, {}
    for k in "ESG":
        v = [FULL[i[0]] for i in r[k] if i[0] != "n"]
        sc[k] = jr(sum(v) / len(v)) if v else None
        nn = len(r[k]) - len(v)
        calc[k] = (sum_txt(v, sc[k]) if v else "") + ""
    ps = [v for v in sc.values() if v is not None]
    o = jr(sum(ps) / len(ps))
    rows = {k: [(i[0], IND[k][n], i[1], FULL.get(i[0]), None, None) for n, i in enumerate(r[k]) if i[0] != "n"] for k in "ESG"}
    return {"o": o, "gr": grade(o), "sc": sc, "calc": calc, "rows": rows, "pts_note": "Each indicator is Good (92 points), Watch (50) or Concern (20).", "sum": r.get("sum", ""), "news": r.get("news"),
            "src": r.get("src", []), "kind": "Researched report", "as": r.get("as", "")}

def auto_report(t):
    a = auto.get(t)
    if not a:
        return None
    ec, tn, it = a["e"][0], a["e"][1], a["e"][2]
    yr = meta.get("epa_year", "")
    if ec == "n":
        et = "Runs heavy-industry operations, but we could not match its facilities in EPA emissions data yet."
    elif not tn:
        et = "No US facilities large enough to report emissions to the EPA (25,000+ tonnes a year)."
    else:
        et = f"EPA records about {fmt_t(tn)} tonnes of direct greenhouse gas emissions from its US facilities in {yr}"
        if it is not None:
            et += f", roughly {it:,} tonnes per $1M of revenue"
        et += {"k": ", which is low for its size.", "w": ", a moderately high level.", "c": ", among the highest levels."}[ec]
    rd, late, aud, lst = a["g"]
    g = [("c", f"Restated past financial results in an SEC filing ({rd}).") if rd else ("k", "No restatements of financial results since 2021."),
         ("c", f"Filed {late} notices that its annual or quarterly reports would be late, since 2023.") if late >= 2 else ("w", "Filed 1 notice that a required report would be late, since 2023.") if late == 1 else ("k", "Annual and quarterly reports filed on time since 2023."),
         ("w", f"Changed auditors {aud} times since 2023.") if aud >= 2 else ("k", "No repeated auditor changes since 2023."),
         ("c", f"Received {lst} stock-exchange notices about breaking listing rules since 2024.") if lst >= 2 else ("w", "Received a stock-exchange notice about breaking listing rules since 2024.") if lst == 1 else ("k", "No stock-exchange rule notices since 2024.")]
    names = ["Restatements", "Filing on time", "Auditor changes", "Exchange notices"]
    sd = a.get("s")
    if sd:
        ser, wil, rpt, pen, ins, bw, ee, _cmp, rv, cs = sd
        if wil >= 1 or pen >= 500000:
            s1 = ("c", f"OSHA cited it for {ser} serious, {wil} willful and {rpt} repeat safety violations since 2021, with ${pen:,.0f} in penalties.")
        elif ser >= 5 or pen >= 100000:
            s1 = ("w", f"OSHA cited it for {ser} serious and {rpt} repeat safety violations since 2021, with ${pen:,.0f} in penalties.")
        else:
            s1 = ("k", f"OSHA recorded {ins} inspection{'' if ins == 1 else 's'} under its name since 2021, with no major violations." if ins else "No OSHA safety violations found under its name since 2021.")
        if rv or bw >= 1e6:
            s2 = ("c", f"Labor Department wage cases since 2021 found ${bw:,.0f} in back wages owed to {ee:,} workers" + (", and named it a repeat violator." if rv else "."))
        elif bw >= 1e5:
            s2 = ("w", f"Labor Department wage cases since 2021 found ${bw:,.0f} in back wages owed to {ee:,} workers.")
        else:
            s2 = ("k", f"{cs} wage-and-hour case{'' if cs == 1 else 's'} since 2021, with small amounts owed." if cs else "No wage-and-hour violations found under its name since 2021.")
        srows = [(s1[0], "Workplace safety", s1[1]), (s2[0], "Wages & hours", s2[1])]
    else:
        srows = [("n", "Labor & safety", "Coming soon: OSHA workplace safety and labor case records.")]
    rx = a.get("r") or ["k", "k"]
    checks = {"E": [(ec, "Direct emissions", et)], "S": srows, "G": [(s, names[i], txt) for i, (s, txt) in enumerate(g)]}
    expo = {"E": rx[0], "S": rx[1]}
    nt = notes_of(t)
    NP = {"g": 92, "w": 50, "c": 20}
    nrows = {"E": [], "S": [], "G": []}
    other = []
    if nt:
        for n in nt["notes"]:
            k = NOTE_PILLAR.get(n[1])
            if k and n[0] in NP:
                nrows[k].append((n[0], n[1], n[2], NP[n[0]], None, "Research note"))
            else:
                other.append(n)
    rows, sc, calc = {}, {}, {}
    for k in "ESG":
        cr = [(st, lab, txt, AUTOP.get(st), None, None) for st, lab, txt in checks[k] if st != "n"]
        v = [AUTOP[st] for st, _, _ in checks[k] if st != "n"] + [x[3] for x in nrows[k]]
        b = jr(sum(v) / len(v)) if v else None
        if k == "G":
            sc[k] = b
            calc[k] = sum_txt(v, b)
            rows[k] = cr + nrows[k]
        else:
            ex = EXPP[expo[k]]
            sc[k] = ex if b is None else jr((b + ex) / 2)
            calc[k] = f"Checks: {sum_txt(v, b)}. Then averaged with industry risk: ({b} + {ex}) ÷ 2 = {sc[k]}" if v else f"No records to check, so the score is the industry risk: {ex}"
            lab = "Industry impact" if k == "E" else "Industry labor risk"
            rows[k] = cr + [(expo[k], lab, EXT[k].get(expo[k], EXT[k]["k"]), ex, XW[k][expo[k]], "Industry risk")] + nrows[k]
    ps = [v for v in sc.values() if v is not None]
    o = jr(sum(ps) / len(ps))
    return {"o": o, "gr": grade(o), "sc": sc, "calc": calc, "rows": rows, "other": other, "sum": "",
            "pts_note": "Points for each check are on the right: Clear 70, Watch 50, Concern 20. Industry risk counts for half of the Environmental and Social scores.", "news": None, "src": [], "kind": "Automatic score",
            "as": meta.get("date", ""), "cik": a.get("c"), "x": a.get("x", "")}

LEAF = '<svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 11.2C12.6 15 13.2 18.4 15.6 21.6" stroke="#cdeebf" stroke-width="1.8" fill="none" stroke-linecap="round"/><g fill="#eafbe0"><path d="M12 11.2C8.6 8.7 7.2 6.4 8.4 4.5C9.4 3 11.3 3.2 12 4.7C12.7 3.2 14.6 3 15.6 4.5C16.8 6.4 15.4 8.7 12 11.2Z"/><path d="M12 11.2C8.6 8.7 7.2 6.4 8.4 4.5C9.4 3 11.3 3.2 12 4.7C12.7 3.2 14.6 3 15.6 4.5C16.8 6.4 15.4 8.7 12 11.2Z" transform="rotate(120 12 11.2)"/><path d="M12 11.2C8.6 8.7 7.2 6.4 8.4 4.5C9.4 3 11.3 3.2 12 4.7C12.7 3.2 14.6 3 15.6 4.5C16.8 6.4 15.4 8.7 12 11.2Z" transform="rotate(240 12 11.2)"/></g></svg>'
CSS = """:root{color-scheme:light dark;--bg:light-dark(#fff,#121514);--ink:light-dark(#1d2321,#e4e8e6);--mute:light-dark(#5d6763,#9aa39f);--line:light-dark(#e1e5e3,#2a302e);--brand:#1e5c3f;--g:light-dark(#2a7448,#62b98a);--w:light-dark(#8f640d,#d4a44a);--c:light-dark(#a0412d,#e07d66);--link:light-dark(#1e5c3f,#7cc9a0)}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 Inter,system-ui,sans-serif}
a{color:var(--link);text-underline-offset:2px}
h1,h2{font-family:inherit;font-weight:600;letter-spacing:-.01em;line-height:1.2;margin:0}
.top{background:var(--brand);padding:16px max(4vw,16px)}
.top a{color:#fff;font-weight:600;text-decoration:none;display:inline-flex;align-items:center;gap:8px}
main{max-width:780px;margin:0 auto;padding:28px max(4vw,16px) 56px}
h1{font-size:clamp(24px,3.4vw,32px)}
.sub{color:var(--mute);margin:6px 0 20px}
.small{font-size:13px;color:var(--mute)}
.v{display:flex;gap:14px;align-items:flex-start;margin:0}
.v b{font-size:15px;font-weight:600}
.gb{display:grid;place-items:center;width:44px;height:44px;border-radius:2px;font:600 22px Inter,sans-serif;flex:none;color:light-dark(#fff,#121514)}
.gb.g{background:var(--g)}.gb.w{background:var(--w)}.gb.c{background:var(--c)}
.gb:not(.au){color:light-dark(#fff,#121514)}.gb.au{background:none;border:2px solid currentColor}.gb.au.g{color:var(--g)}.gb.au.w{color:var(--w)}.gb.au.c{color:var(--c)}
.g{color:var(--g)}.w{color:var(--w)}.c{color:var(--c)}
.pstrip{display:grid;grid-template-columns:repeat(3,1fr);margin:18px 0 0;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.pstrip div{padding:10px 0 10px 14px;border-left:1px solid var(--line)}.pstrip div:first-child{padding-left:0;border-left:0}
.pstrip span{display:block;font-size:12.5px;color:var(--mute)}
.pstrip b{font-size:22px;font-weight:600;font-variant-numeric:tabular-nums}
.info,.note{margin:12px 0 0;font-size:14px;color:var(--mute)}
.warn{margin:12px 0 0;font-size:14px;color:var(--c)}
section{margin-top:30px}
.ph{display:flex;align-items:baseline;gap:10px;padding-bottom:6px;border-bottom:1px solid var(--ink)}
.ph h2{font-size:16px}
.num{margin-left:auto;font-weight:600;font-size:16px;font-variant-numeric:tabular-nums}
.num small{font-weight:400;font-size:12px;color:var(--mute)}
.num.sm{font-weight:400;font-size:13px;color:var(--mute)}
.calc{margin:6px 0 0;font-size:13px;color:var(--mute)}
ul{list-style:none;margin:0;padding:0}
section>ul>li{display:grid;grid-template-columns:170px minmax(0,1fr) 34px;gap:14px;padding:10px 0;border-bottom:1px solid var(--line);align-items:start}
section>ul>li:last-child{border-bottom:0}
.il b{display:block;font-weight:500;font-size:14px;line-height:1.35}
.il small{display:block;font-size:12px;color:var(--mute)}
.sw{display:block;font-size:13px}
.sw.g,.pt.g{color:var(--g)}.sw.w,.pt.w{color:var(--w)}.sw.c,.pt.c{color:var(--c)}.sw.n,.pt.n{color:var(--mute)}
li p{margin:0;font-size:14px;color:light-dark(#3a423f,#c2c9c6)}
.pt{text-align:right;font-weight:500;font-size:14px;font-variant-numeric:tabular-nums}
section>p:not([class]){margin:8px 0 0}
.nf{margin:8px 0 0;font-size:14px;color:var(--mute)}.nf .sw{display:inline;margin-right:6px}
.links{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:14px;margin:8px 0 0}
.gsq{display:inline-grid;place-items:center;width:22px;height:22px;border-radius:2px;font:600 12px Inter,sans-serif;color:light-dark(#fff,#121514);flex:none}
.gsq.g{background:var(--g)}.gsq.w{background:var(--w)}.gsq.c{background:var(--c)}
.gsq.au{background:none;border:1.5px solid currentColor}.gsq.au.g{color:var(--g)}.gsq.au.w{color:var(--w)}.gsq.au.c{color:var(--c)}
.gsq.n,.gsq:not(.g):not(.w):not(.c){color:var(--mute);background:none}
ul.peers{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));column-gap:24px}
ul.peers>li{display:block;padding:0;border:0}
ul.peers a{display:grid;grid-template-columns:22px minmax(0,1fr);column-gap:10px;padding:8px 0;border-bottom:1px solid var(--line);text-decoration:none;color:var(--ink)}
ul.peers a .gsq{grid-row:span 2;align-self:center}
ul.peers b{font-size:14px;font-weight:500}ul.peers small{color:var(--mute);font-size:12.5px}
ul.peers a:hover b{color:var(--link)}
details.ms{margin-top:26px}
details.ms>summary{cursor:pointer;list-style:none;display:flex;align-items:baseline;padding-bottom:6px;border-bottom:1px solid var(--ink)}
details.ms>summary::-webkit-details-marker{display:none}
details.ms>summary h2{font-size:16px}
details.ms>summary::after{content:"Show";margin-left:auto;font-size:13px;color:var(--link)}
details.ms[open]>summary::after{content:"Hide"}
details.ms>p{margin:10px 0 0;font-size:14.5px}
details.ms>ul>li{display:grid;grid-template-columns:150px minmax(0,1fr);gap:14px;padding:8px 0;border-bottom:1px solid var(--line)}
details.ms>ul>li:last-child{border-bottom:0}
details.bd p{font-size:14px;font-variant-numeric:tabular-nums}
.chip{font-weight:500;font-size:14px}
.ov{margin:18px 0 0;font-size:14.5px;padding-left:12px;border-left:2px solid var(--g)}
.btn{display:inline-block;margin-top:28px;color:var(--link);font-weight:500;text-decoration:underline}
.az{display:flex;flex-wrap:wrap;gap:4px 12px;font-weight:500;margin:0 0 8px}
.dir h2{margin-top:28px;padding-bottom:6px;border-bottom:1px solid var(--ink);font-size:16px}
.dir ul{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));column-gap:24px}
.dir a{display:grid;grid-template-columns:22px minmax(0,1fr);gap:10px;align-items:center;padding:6px 0;border-bottom:1px solid var(--line);text-decoration:none;color:var(--ink);font-size:14px}
.dir a:hover span{color:var(--link)}.dir small{color:var(--mute)}
@media(max-width:600px){section>ul>li{grid-template-columns:minmax(0,1fr) 34px;grid-template-areas:"l p" "t t";gap:4px 12px}.il{grid-area:l}.pt{grid-area:p}section>ul>li>p{grid-area:t}details.ms>ul>li{grid-template-columns:minmax(0,1fr)}.pstrip b{font-size:19px}}
:root{--tint:light-dark(#edf5f0,#15211b);--tint2:light-dark(#dcebe2,#1b2b23);--rule:light-dark(#1e5c3f,#4f9c74)}
h1{color:var(--rule)}
.gb.au,.gsq.au{border-width:0}
.gb.au.g,.gsq.au.g{background:light-dark(#dcebe2,#1d3a2b)}.gb.au.w,.gsq.au.w{background:light-dark(#f4e9d2,#3a2f19)}.gb.au.c,.gsq.au.c{background:light-dark(#f5e0da,#3d231d)}
.pstrip{border-top:2px solid var(--rule);background:var(--tint);border-bottom:0}
.pstrip div{padding-left:14px;border-left-color:var(--tint2)}.pstrip div:first-child{padding-left:14px}
.ph,details.ms>summary,.dir h2{border-bottom:2px solid var(--rule)}
.ph h2,details.ms>summary h2,.dir h2{color:var(--rule)}
.ov{background:var(--tint);padding:10px 12px;border-left:3px solid var(--rule)}"""

def row(st, lab, txt, pts=None, word=None, sub=None, raw=False):
    cls = {"g": "g", "k": "g", "w": "w", "c": "c"}.get(st, "n")
    return (f'<li class="r{cls}"><div class="il"><b>{E(lab)}</b><span class="sw {cls}">{E(word or SWORD.get(st, ""))}</span>'
            + (f"<small>{E(sub)}</small>" if sub else "") + f'</div><p>{txt if raw else E(txt)}</p><span class="pt {cls}">{"" if pts is None else pts}</span></li>')

def sq(rep):
    return f'<span class="gsq {tone(rep["o"])}{" au" if rep["kind"] == "Automatic score" else ""}">{rep["gr"]}</span>'

def page(s, rep, peers=()):
    t, name, sector, industry, price, cap = s[0], s[1], s[2], s[3], s[4], s[5]
    url = f"{base}/stock/{slug(t)}/"
    nt = notes_of(t)
    tie = tie_of(t)
    flags = sorted(set((s[6] or "") + ((auto.get(t) or {}).get("x") or "") + ((nt or {}).get("x") if isinstance((nt or {}).get("x"), str) else "") + ("z" if tie else "")))
    fl_names = [n for k, n in EXC if k in flags]
    title = f"Is {name} ({t}) an Ethical Stock? Values Rating | Ethical Stock Check"
    if rep:
        desc = f"{name} ({t}) gets a {rep['gr']} ({rep['o']}/100) on Ethical Stock Check. " + (rep["sum"] or "See environmental and governance red flags from EPA and SEC records.")
    else:
        desc = f"Check {name} ({t}) against your values: environmental, social and governance red flags and industry exclusions."
    desc += (" Flagged: " + ", ".join(fl_names) + ".") if fl_names else ""
    parts = [f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
             f"<title>{E(title)}</title><meta name=\"description\" content=\"{E(desc[:300])}\"><link rel=\"canonical\" href=\"{url}\">",
             f'<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc[:300])}"><meta property="og:url" content="{url}"><meta property="og:site_name" content="Ethical Stock Check">',
             '<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@700&family=Inter:wght@400;600&display=swap" rel="stylesheet">',
             '<link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="icon" href="/favicon-96.png" sizes="96x96" type="image/png"><link rel="apple-touch-icon" href="/apple-touch-icon.png"><meta name="theme-color" content="#0f6e3e">',
             '<link rel="stylesheet" href="/assets/stock.css"></head><body>',
             f'<header class="top"><a href="/">{LEAF}Ethical Stock Check</a></header><main>',
             f"<h1>Is {E(name)} an ethical stock?</h1>",
             f'<p class="sub">{E(t)} · {E(industry or sector or "Stock")}' + (f" · ${price:,.2f}" if price is not None else "") + "</p>"]
    if rep:
        au = rep["kind"] == "Automatic score"
        parts.append(f'<div class="v"><span class="gb {tone(rep["o"])}{" au" if au else ""}">{rep["gr"]}</span><div><b>{rep["o"]}/100 · {WORD[rep["gr"]]} · {rep["kind"]}</b><br><span class="small">'
                     + (E(rep["sum"]) if rep["sum"] else "Built from EPA and SEC records. It catches red flags but can't prove good practices, so the top automatic grade is B. Any research notes below are counted in the score.") + "</span></div></div>")
        parts.append('<div class="pstrip">' + "".join(f'<div><span>{PN[k]}</span><b class="{tone(rep["sc"][k])}">{rep["sc"][k]}</b></div>' for k in "ESG" if rep["sc"][k] is not None) + "</div>")
        if rep.get("news"):
            parts.append(f'<p class="info">{E(rep["news"])}</p>')
        ks = [k for k in "ESG" if rep["sc"][k] is not None]
        bd = []
        for k in "ESG":
            v = rep["sc"][k]
            items = "".join(row(*x) for x in rep["rows"][k])
            parts.append(f'<section><div class="ph"><h2>{PN[k]}</h2><span class="num">{v if v is not None else "—"}<small>/100</small></span></div>'
                         f'<ul>{items}</ul></section>')
            if rep["calc"][k]:
                bd.append(f'<p><b>{PN[k]}:</b> {E(rep["calc"][k])}</p>')
        if rep.get("other"):
            parts.append("<section><div class=\"ph\"><h2>Other research notes</h2></div><ul>" + "".join(row(st, lab, txt) for st, lab, txt in rep["other"]) + "</ul></section>")
    if tie:
        parts.append("<section><div class=\"ph\"><h2>Conflict-zone ties</h2></div><p class=\"calc\">From official lists. This doesn't change the score.</p><ul>" + "".join(row("c", TSRC.get(l, [l])[0], txt, word="Listed") for l, txt in tie) + "</ul>"
                     + "<p class=\"small\" style=\"margin-top:10px\">Sources: " + " · ".join(f'<a href="{E(TSRC[l][1])}" rel="nofollow noopener">{E(TSRC[l][2])}</a>' for l in dict.fromkeys(l for l, _ in tie) if l in TSRC) + "</p></section>")
    cn = (auto.get(t) or {}).get("n")
    if isinstance(cn, list) and cn and cn[0]:
        parts.append(f"<section><div class=\"ph\"><h2>Where it operates</h2><span class=\"num sm\">{len(cn[0])} {'country' if len(cn[0]) == 1 else 'countries'}</span></div><p class=\"calc\">Countries named in the subsidiary list (Exhibit 21) of its {E(str(cn[2])[:4])} {E(cn[1])}. Companies only have to list their main subsidiaries, so this can be incomplete.</p><p>"
                     + E(", ".join(cn[0])) + "</p></section>")
    def exc_txt(k):
        if k not in flags:
            return "Not on the official lists we check." if k == "z" else "No match in our industry screen."
        return "On an official list. See Conflict-zone ties above." if k == "z" else "Flagged by its industry classification."
    fl = [(k, n) for k, n in EXC if k in flags]
    nf = [n for k, n in EXC if k not in flags]
    parts.append("<section><div class=\"ph\"><h2>Industry exclusions</h2><span class=\"num sm\">" + (f"{len(fl)} flagged" if fl else "None flagged") + "</span></div>"
                 + ("<ul>" + "".join(row("c", n, exc_txt(k), word="Flagged") for k, n in fl) + "</ul>" if fl else "")
                 + (f'<p class="nf"><span class="sw g">Not flagged</span> {E(" · ".join(nf))}</p>' if nf else "") + "</section>")
    if rep:
        ks = [k for k in "ESG" if rep["sc"][k] is not None]
        parts.append('<details class="ms bd"><summary><h2>Score breakdown</h2></summary>'
                     f'<p>Overall: ({" + ".join(PN[k] + " " + str(rep["sc"][k]) for k in ks)}) ÷ {len(ks)} = <b>{rep["o"]}</b>, which is a {rep["gr"]}. Grade scale: A 80+, B 68+, C 55+, D 40+, F below 40. {E(rep["pts_note"])}</p>'
                     + "".join(bd) + "</details>")
    srcs = list(rep["src"]) if rep else []
    if nt and nt.get("src"):
        srcs += [tuple(x) for x in nt["src"]]
    if srcs:
        parts.append("<section><div class=\"ph\"><h2>Sources</h2></div><p class=\"links\">" + "".join(f'<a href="{E(u)}" rel="nofollow noopener">{E(d)}</a>' for d, u in srcs) + "</p></section>")
    if peers:
        parts.append(f"<section><div class=\"ph\"><h2>Similar companies</h2></div><p class=\"calc\">Other {E(industry or sector or 'companies')} stocks, highest score first.</p><ul class=\"peers\">"
                     + "".join(f'<li><a href="/stock/{slug(ps[0])}/">{sq(pr) if pr else "<span class=gsq>–</span>"}<b>{E(ps[1])}</b><small>{E(ps[0])}{" · " + str(pr["o"]) + "/100" if pr else ""}</small></a></li>' for ps, pr in peers)
                     + "</ul></section>")
    parts.append(f'<a class="btn" href="/#{slug(t)}">Open {E(t)} in the screener</a>')
    parts.append(f'<p class="small" style="margin-top:28px">Updated {E(rep["as"] if rep else meta.get("date", ""))}. Ethical Stock Check is for information only and is not investment advice. <a href="/methodology/">How we rate stocks</a>.</p></main></body></html>')
    return "".join(parts)

METHOD = """
<h1>Methodology &amp; About</h1>
<p class="sub">How Ethical Stock Check rates every US stock, where the data comes from, and what it can and can't tell you.</p>
<p class="ov"><b>The short version:</b> every stock gets a 0–100 score from Environmental, Social and Governance checks, averaged. Industry risk (for example, being a chemical maker) counts in the score. The industries you choose to avoid do not; they only flag stocks for you.</p>
<details class="ms" open><summary><h2>About this project</h2></summary>
<p>Ethical Stock Check is an independent, free tool for people who want their investments to match their values. It covers every common stock and ADR listed on the Nasdaq, NYSE and NYSE American, the same stocks you can buy on apps like SoFi and Robinhood.</p>
<p>No company pays to be listed, rated or left out, and the ratings are never for sale. Every rating links to its sources so you can check them yourself.</p></details>
<details class="ms" open><summary><h2>Two kinds of ratings</h2></summary>
<p><b>Researched reports</b> (solid grade badges) are written by reading company filings, sustainability reports, government records and news. Each pillar (Environmental, Social, Governance) has four indicators, plus right to repair under Social where it applies. Each indicator is rated Good (92 points), Watch (50) or Concern (20). The pillar score is the average of its indicators, and the overall score is the average of the three pillars. Indicators we haven't checked yet are left out of the average.</p>
<p><b>Automatic scores</b> (outlined grade badges) cover every other stock and update every night from public government records. A check with no red flag scores 70, a Watch 50 and a Concern 20, the same Watch and Concern points as researched reports. Industry risk counts for half of the Environmental and Social pillars, the way major ESG raters weigh exposure: high-impact industries such as oil, chemicals, mining, airlines and heavy manufacturing, and high-labor-risk industries such as construction, meatpacking, warehousing and retail, start lower. Where we've added research notes, they count too (Good 92, Watch 50, Concern 20). Because records can show problems more easily than they can prove good practices, an automatic score tops out at B until a full report is written.</p>
<p>Grades: A is 80 and up, B 68 to 79, C 55 to 67, D 40 to 54, F below 40.</p></details>
<details class="ms"><summary><h2>What the automatic checks look at</h2></summary><ul>
<li><span class="chip n">Environmental</span><p>Direct greenhouse gas emissions reported to the EPA by each company's US facilities (Greenhouse Gas Reporting Program), compared with revenue from SEC filings, plus the environmental impact of its industry.</p></li>
<li><span class="chip n">Social</span><p>OSHA workplace safety violations and penalties, and Labor Department wage-and-hour cases since 2021, plus the labor risk of its industry. Right to repair findings come from U.S. PIRG's Failing the Fix report and FTC cases.</p></li>
<li><span class="chip n">Governance</span><p>From SEC filings: restated financial results, late annual or quarterly reports, repeated auditor changes and stock-exchange notices about breaking listing rules.</p></li>
<li><span class="chip n">Where it operates</span><p>Countries named in the subsidiary list (Exhibit 21) of the company's latest annual report. Companies only have to list their main subsidiaries.</p></li>
</ul></details>
<details class="ms"><summary><h2>Industry exclusions</h2></summary>
<p>You can choose to avoid tobacco, alcohol, gambling, weapons and firearms, fossil fuels, mining and conflict-zone ties. These come from each company's industry classification (SEC and exchange codes), a list of well-known companies in each business, and our research. They don't change the score; they only mark stocks you said you want to avoid.</p>
<p><b>Conflict-zone ties</b> come only from official lists: the UN Human Rights Office database of businesses involved in activities in Israeli settlements, and the US Department of Homeland Security's Uyghur Forced Labor Prevention Act Entity List. We report what these lists say and link to them, so you can decide for yourself.</p></details>
<details class="ms"><summary><h2>Limits to know about</h2></summary><ul>
<li><span class="chip w">Name matching</span><p>EPA and Labor Department records are matched to companies by name, so records filed under a subsidiary's different name can be missed.</p></li>
<li><span class="chip w">US records only</span><p>Government records cover US operations. Overseas factories and supply chains mostly aren't in them, which is why researched reports also use company disclosures and news.</p></li>
<li><span class="chip w">Timing</span><p>EPA emissions data is published with about a one-year delay. Researched reports show the date they were last updated.</p></li>
</ul></details>
<details class="ms"><summary><h2>Data sources</h2></summary>
<p>Stock lists and prices: daily Nasdaq, NYSE and NYSE American listings. <a href="https://www.sec.gov/edgar/search/" rel="noopener">SEC EDGAR</a> filings. <a href="https://ghgdata.epa.gov/ghgp/" rel="noopener">EPA Greenhouse Gas Reporting Program</a>. <a href="https://enforcedata.dol.gov/" rel="noopener">Department of Labor</a> OSHA and Wage and Hour enforcement data. <a href="https://www.ohchr.org/en/hr-bodies/hrc/regular-sessions/session31/database-hrc3136" rel="noopener">UN Human Rights Office database</a>. <a href="https://www.dhs.gov/uflpa-entity-list" rel="noopener">DHS UFLPA Entity List</a>. <a href="https://pirg.org/edfund/resources/failing-the-fix-2026/" rel="noopener">U.S. PIRG Failing the Fix</a>.</p></details>
<details class="ms"><summary><h2>Not investment advice</h2></summary>
<p>Ethical Stock Check is for information only. It is not investment, financial, legal or tax advice, and it doesn't recommend buying or selling any security. Ratings reflect public information that may be incomplete or out of date. Do your own research or talk to a licensed financial advisor before investing.</p></details>
<a class="btn" href="/">Search a stock</a>
"""
mtitle = "Methodology & About | Ethical Stock Check"
mdesc = "How Ethical Stock Check rates every US stock on environmental, social and governance practices and industry exclusions, where the data comes from, and its limits."
mdir = os.path.join(site, "methodology")
os.makedirs(mdir, exist_ok=True)
open(os.path.join(mdir, "index.html"), "w").write(
    '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
    f'<title>{E(mtitle)}</title><meta name="description" content="{E(mdesc)}"><link rel="canonical" href="{base}/methodology/">'
    f'<meta property="og:title" content="{E(mtitle)}"><meta property="og:description" content="{E(mdesc)}"><meta property="og:url" content="{base}/methodology/"><meta property="og:site_name" content="Ethical Stock Check">'
    '<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@700&family=Inter:wght@400;600&display=swap" rel="stylesheet">'
    '<link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="icon" href="/favicon-96.png" sizes="96x96" type="image/png"><link rel="apple-touch-icon" href="/apple-touch-icon.png"><meta name="theme-color" content="#0f6e3e">'
    f'<link rel="stylesheet" href="/assets/stock.css"></head><body><header class="top"><a href="/">{LEAF}Ethical Stock Check</a></header><main>{METHOD}</main></body></html>')

os.makedirs(os.path.join(site, "assets"), exist_ok=True)
open(os.path.join(site, "assets", "stock.css"), "w").write(CSS)
urls = [base + "/", base + "/methodology/"]
REPS = {s[0]: (full_report(s[0]) or auto_report(s[0])) for s in stocks}
by_ind, by_sec = {}, {}
for s in stocks:
    by_ind.setdefault(s[3] or "", []).append(s)
    by_sec.setdefault(s[2] or "", []).append(s)
def peers_of(s):
    pool = [x for x in by_ind.get(s[3] or "", []) if x[0] != s[0]] if s[3] else []
    if len(pool) < 4:
        pool = [x for x in by_sec.get(s[2] or "", []) if x[0] != s[0]] if s[2] else pool
    pool = sorted(pool, key=lambda x: -(x[5] or 0))[:30]
    pool.sort(key=lambda x: (-(REPS[x[0]]["o"] if REPS.get(x[0]) else -1), -(x[5] or 0)))
    return [(x, REPS.get(x[0])) for x in pool[:6]]
for s in stocks:
    t = s[0]
    rep = REPS[t]
    d = os.path.join(site, "stock", slug(t))
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "index.html"), "w").write(page(s, rep, peers_of(s)))
    urls.append(f"{base}/stock/{slug(t)}/")
today = datetime.date.today().isoformat()
with open(os.path.join(site, "sitemap.xml"), "w") as f:
    f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
    f.writelines(f"<url><loc>{u}</loc><lastmod>{today}</lastmod></url>\n" for u in urls)
    f.write("</urlset>\n")
open(os.path.join(site, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n")
def head(title, desc, path):
    return ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{E(title)}</title><meta name="description" content="{E(desc)}"><link rel="canonical" href="{base}{path}">'
            f'<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{base}{path}"><meta property="og:site_name" content="Ethical Stock Check">'
            '<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@700&family=Inter:wght@400;600&display=swap" rel="stylesheet">'
            '<link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="icon" href="/favicon-96.png" sizes="96x96" type="image/png"><link rel="apple-touch-icon" href="/apple-touch-icon.png"><meta name="theme-color" content="#0f6e3e">'
            f'<link rel="stylesheet" href="/assets/stock.css"></head><body><header class="top"><a href="/">{LEAF}Ethical Stock Check</a></header><main>')
groups = {}
for x in sorted(stocks, key=lambda x: x[1].lower()):
    c = x[1][:1].upper()
    groups.setdefault(c if c.isalpha() else "#", []).append(x)
keys = sorted(groups, key=lambda c: (c == "#", c))
dirhtml = [head("All Stocks A–Z: Ethical Ratings | Ethical Stock Check", f"Browse all {len(stocks):,} US-listed stocks with their environmental, social and governance grades.", "/stocks/"),
           f'<h1>All stocks A–Z</h1><p class="sub">{len(stocks):,} US-listed stocks with their grades. Solid badges are researched reports; outlined badges are automatic scores. <a href="/methodology/">How we rate stocks</a>.</p>',
           '<p class="az">' + "".join(f'<a href="#l-{c if c != "#" else "num"}">{c}</a>' for c in keys) + "</p><div class=\"dir\">"]
for c in keys:
    dirhtml.append(f'<h2 id="l-{c if c != "#" else "num"}">{c}</h2><ul>' + "".join(
        f'<li><a href="/stock/{slug(x[0])}/">{sq(REPS[x[0]]) if REPS.get(x[0]) else "<span class=gsq>–</span>"}<span>{E(x[1])} <small>{E(x[0])}</small></span></a></li>' for x in groups[c]) + "</ul>")
dirhtml.append('</div><a class="btn" href="/">Search a stock</a></main></body></html>')
os.makedirs(os.path.join(site, "stocks"), exist_ok=True)
open(os.path.join(site, "stocks", "index.html"), "w").write("".join(dirhtml))
urls.insert(2, base + "/stocks/")
with open(os.path.join(site, "sitemap.xml"), "w") as f:
    f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
    f.writelines(f"<url><loc>{u}</loc><lastmod>{today}</lastmod></url>\n" for u in urls)
    f.write("</urlset>\n")
popular, seen = [], set()
for x in sorted(stocks, key=lambda s: -(s[5] or 0)):
    cik = (auto.get(x[0]) or {}).get("c") or x[0]
    if cik in seen:
        continue
    seen.add(cik); popular.append(x)
    if len(popular) == 12:
        break
def pcard(x):
    rp = REPS.get(x[0])
    g = (f'<span class="gsq {tone(rp["o"])}{" au" if rp["kind"] == "Automatic score" else ""}">{rp["gr"]}</span>') if rp else '<span class="gsq n">–</span>'
    return f'<a class="pc" href="#{slug(x[0])}">{g}<span><b>{E(x[1])}</b><small>{E(x[0])}</small></span></a>'
links = "".join(pcard(x) for x in popular)
ip = os.path.join(site, "index.html")
ih = open(ip).read()
ih = ih.replace("<!--POPULAR-->", f'<div class="in pop"><div class="poph"><h3>Popular stocks</h3><a href="/stocks/">Browse all {len(stocks):,} stocks</a></div><div class="pgrid">{links}</div></div>')
ih = ih.replace("<!--HEADEXTRA-->", f'<link rel="canonical" href="{base}/"><meta property="og:title" content="Ethical Stock Check: ethical stock screener"><meta property="og:url" content="{base}/">')
open(ip, "w").write(ih)
print(len(urls) - 1, "stock pages written")

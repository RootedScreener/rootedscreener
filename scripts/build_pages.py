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
FULL = {"g": 92, "w": 58, "c": 20}
AUTOP = {"k": 70, "w": 50, "c": 20}
EXPP = {"k": 70, "w": 50, "c": 25}
EXT = {"E": {"c": "Its industry is among the highest-impact for emissions and pollution, which raises its environmental risk.", "w": "Its industry has an above-average environmental footprint.", "k": "Its industry has a low direct environmental footprint."},
       "S": {"w": "Its industry has higher-than-average worker safety and labor risks.", "k": "Its industry has typical worker safety and labor risks."}}
NOTE_PILLAR = {"Carbon footprint": "E", "Clean energy": "E", "Fossil fuel financing": "E", "Human & consumer rights": "S", "Consumer rights": "S",
               "Community impact": "S", "Employee treatment": "S", "Labor standards": "S", "Right to repair": "S", "Board accountability": "G", "Executive pay": "G",
               "Regulatory record": "G", "Transparency": "G", "Anti-corruption": "G"}
LABEL = {"g": "Good", "k": "No red flag", "w": "Watch", "c": "Concern", "n": "Not checked"}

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
    sc = {}
    for k in "ESG":
        v = [FULL[i[0]] for i in r[k] if i[0] != "n"]
        sc[k] = round(sum(v) / len(v)) if v else None
    ps = [v for v in sc.values() if v is not None]
    o = round(sum(ps) / len(ps))
    rows = {k: [(i[0], IND[k][n], i[1] if i[0] != "n" else "Not yet checked.") for n, i in enumerate(r[k])] for k in "ESG"}
    return {"o": o, "gr": grade(o), "sc": sc, "rows": rows, "sum": r.get("sum", ""), "news": r.get("news"),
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
    rows = {"E": [(ec, "Direct emissions", et), (rx[0], "Industry impact", EXT["E"].get(rx[0], EXT["E"]["k"]))],
            "S": srows + [(rx[1], "Industry labor risk", EXT["S"].get(rx[1], EXT["S"]["k"]))],
            "G": [(s, names[i], txt) for i, (s, txt) in enumerate(g)]}
    extra = {"E": [], "S": [], "G": []}
    nt = notes_of(t)
    NP = {"g": 92, "w": 50, "c": 20}
    if nt:
        for n in nt["notes"]:
            k = NOTE_PILLAR.get(n[1])
            if k and n[0] in NP:
                extra[k].append(NP[n[0]])
    sc = {}
    for k in "ESG":
        body = rows[k] if k == "G" else rows[k][:-1]
        v = [AUTOP[s] for s, _, _ in body if s != "n"] + extra[k]
        b = round(sum(v) / len(v)) if v else None
        if k == "G":
            sc[k] = round(b) if b is not None else None
        else:
            ex = EXPP[rows[k][-1][0]]
            sc[k] = round(ex if b is None else (b + ex) / 2)
    ps = [v for v in sc.values() if v is not None]
    o = round(sum(ps) / len(ps))
    return {"o": o, "gr": grade(o), "sc": sc, "rows": rows, "sum": "", "news": None, "src": [], "kind": "Automatic score",
            "as": meta.get("date", ""), "cik": a.get("c"), "x": a.get("x", "")}

LEAF = '<svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 11.2C12.6 15 13.2 18.4 15.6 21.6" stroke="#cdeebf" stroke-width="1.8" fill="none" stroke-linecap="round"/><g fill="#eafbe0"><path d="M12 11.2C8.6 8.7 7.2 6.4 8.4 4.5C9.4 3 11.3 3.2 12 4.7C12.7 3.2 14.6 3 15.6 4.5C16.8 6.4 15.4 8.7 12 11.2Z"/><path d="M12 11.2C8.6 8.7 7.2 6.4 8.4 4.5C9.4 3 11.3 3.2 12 4.7C12.7 3.2 14.6 3 15.6 4.5C16.8 6.4 15.4 8.7 12 11.2Z" transform="rotate(120 12 11.2)"/><path d="M12 11.2C8.6 8.7 7.2 6.4 8.4 4.5C9.4 3 11.3 3.2 12 4.7C12.7 3.2 14.6 3 15.6 4.5C16.8 6.4 15.4 8.7 12 11.2Z" transform="rotate(240 12 11.2)"/></g></svg>'
CSS = """:root{color-scheme:light dark;--bg:light-dark(#fff,#0b1411);--ink:light-dark(#0f201b,#e7f0ec);--mute:light-dark(#566a63,#9db1aa);--line:light-dark(#dde6e2,#22322d);--panel:light-dark(#f5f9f7,#111c19);--band:#0f6e3e;--g:light-dark(#1a8f4c,#52cc8a);--gb:light-dark(#e2f4e9,#14301f);--w:light-dark(#a86a12,#e5ab4e);--wb:light-dark(#fbefd9,#33281a);--c:light-dark(#cc4330,#ff806b);--cb:light-dark(#fde5df,#3a1d18)}
*{box-sizing:border-box;min-width:0}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 Inter,system-ui,sans-serif}
a{color:light-dark(#0f6e3e,#86dbb8)}h1,h2{font-family:"Inter Tight",Inter,system-ui,sans-serif;letter-spacing:-.02em;line-height:1.1;margin:0}
.top{background:var(--band);color:#fff;padding:18px max(5vw,16px)}.top a{color:#e6f5c8;font-weight:600;text-decoration:none;display:inline-flex;align-items:center;gap:8px}
main{max-width:820px;margin:0 auto;padding:28px max(5vw,16px) 48px}h1{font-size:clamp(28px,4vw,40px)}
.sub{color:var(--mute);margin:8px 0 20px}.v{display:flex;gap:16px;align-items:center;margin:0 0 8px}
.gb{width:68px;height:68px;border-radius:50%;display:grid;place-items:center;font:700 34px "Inter Tight",sans-serif;flex:none}
.gb.g{background:var(--gb);color:var(--g)}.gb.w{background:var(--wb);color:var(--w)}.gb.c{background:var(--cb);color:var(--c)}.gb.au{background:transparent;border:2px solid currentColor}
.note{background:var(--wb);color:var(--w);border-radius:10px;padding:10px 14px;margin:16px 0}
.warn{background:var(--cb);color:var(--c);border-radius:10px;padding:10px 14px;margin:16px 0}
section{border:1px solid var(--line);background:var(--panel);border-radius:14px;padding:16px;margin-top:14px}h2{font-size:20px}
ul{list-style:none;margin:10px 0 0;padding:0;display:grid;gap:8px}li{display:grid;grid-template-columns:200px minmax(0,1fr);gap:10px;align-items:start}
.chip{display:inline-flex;align-items:center;gap:6px;font-size:13px;font-weight:600;padding:4px 10px;border-radius:8px;justify-self:start}
.chip.g,.chip.k{background:var(--gb);color:var(--g)}.chip.w{background:var(--wb);color:var(--w)}.chip.c{background:var(--cb);color:var(--c)}.chip.n{background:var(--bg);color:var(--mute);border:1px solid var(--line)}
li p{margin:0;font-size:15px;color:var(--mute)}.btn{display:inline-block;margin-top:20px;background:var(--band);color:#fff;padding:14px 22px;border-radius:12px;font-weight:600;text-decoration:none}
.small{font-size:14px;color:var(--mute)}@media(max-width:600px){li{grid-template-columns:minmax(0,1fr)}}"""

def page(s, rep):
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
        parts.append(f'<div class="v"><span class="gb {tone(rep["o"])}{" au" if au else ""}">{rep["gr"]}</span><div><b>{rep["o"]}/100 · {rep["kind"]}</b><br><span class="small">'
                     + (E(rep["sum"]) if rep["sum"] else "Built from EPA and SEC records. It catches red flags but can't prove good practices, so the top automatic grade is B. Any research notes below are counted in the score.") + "</span></div></div>")
        if rep.get("news"):
            parts.append(f'<p class="note">{E(rep["news"])}</p>')
        if nt and rep["kind"] == "Automatic score":
            parts.append("<section><h2>Research notes</h2><ul>" + "".join(f'<li><span class="chip {E(st)}">{E(lab)}</span><p>{E(txt)}</p></li>' for st, lab, txt in nt["notes"]) + "</ul>"
                         + ("<p class=\"small\" style=\"margin-top:10px\">Sources: " + " · ".join(f'<a href="{E(u)}" rel="nofollow noopener">{E(dn)}</a>' for dn, u in nt.get("src", [])) + "</p>" if nt.get("src") else "") + "</section>")
        for k in "ESG":
            v = rep["sc"][k]
            head = f"<h2>{PN[k]}" + (f" · {v}/100" if v is not None else " · not checked yet") + "</h2>"
            items = "".join(f'<li><span class="chip {st}">{E(lab)}</span><p>{E(txt)}</p></li>' for st, lab, txt in rep["rows"][k])
            parts.append(f"<section>{head}<ul>{items}</ul></section>")
    if tie:
        parts.append("<section><h2>Conflict-zone ties</h2><ul>" + "".join(f'<li><span class="chip c">{E(TSRC.get(l, [l])[0])}</span><p>{E(txt)}</p></li>' for l, txt in tie) + "</ul>"
                     + "<p class=\"small\" style=\"margin-top:10px\">Sources: " + " · ".join(f'<a href="{E(TSRC[l][1])}" rel="nofollow noopener">{E(TSRC[l][2])}</a>' for l in dict.fromkeys(l for l, _ in tie) if l in TSRC) + "</p></section>")
    cn = (auto.get(t) or {}).get("n")
    if isinstance(cn, list) and cn and cn[0]:
        parts.append(f"<section><h2>Where {E(name)} operates</h2><p class=\"small\">Countries named in the subsidiary list (Exhibit 21) of its {E(str(cn[2])[:4])} {E(cn[1])}. Companies only have to list their main subsidiaries, so this can be incomplete.</p><p>"
                     + E(", ".join(cn[0])) + "</p></section>")
    def exc_txt(k):
        if k not in flags:
            return "Not on the official lists we check." if k == "z" else "No match in our industry screen."
        return "On an official list. See Conflict-zone ties above." if k == "z" else "Flagged by its industry classification."
    parts.append("<section><h2>Industry exclusions</h2><ul>" + "".join(
        f'<li><span class="chip {"c" if k in flags else "n"}">{n}</span><p>{E(exc_txt(k))}</p></li>' for k, n in EXC) + "</ul></section>")
    if rep and rep["src"]:
        parts.append("<section><h2>Sources</h2><ul>" + "".join(f'<li><span class="chip n">Source</span><p><a href="{E(u)}" rel="nofollow noopener">{E(d)}</a></p></li>' for d, u in rep["src"]) + "</ul></section>")
    parts.append(f'<a class="btn" href="/#{slug(t)}">Open {E(t)} in the screener →</a>')
    parts.append(f'<p class="small" style="margin-top:28px">Updated {E(rep["as"] if rep else meta.get("date", ""))}. Ethical Stock Check is for information only and is not investment advice. <a href="/methodology/">How we rate stocks</a>.</p></main></body></html>')
    return "".join(parts)

METHOD = """
<h1>Methodology &amp; About</h1>
<p class="sub">How Ethical Stock Check rates every US stock, where the data comes from, and what it can and can't tell you.</p>
<section><h2>About this project</h2>
<p>Ethical Stock Check is an independent, free tool for people who want their investments to match their values. It covers every common stock and ADR listed on the Nasdaq, NYSE and NYSE American, the same stocks you can buy on apps like SoFi and Robinhood.</p>
<p>No company pays to be listed, rated or left out, and the ratings are never for sale. Every rating links to its sources so you can check them yourself.</p></section>
<section><h2>Two kinds of ratings</h2>
<p><b>Researched reports</b> (solid grade badges) are written by reading company filings, sustainability reports, government records and news. Each pillar (Environmental, Social, Governance) has four indicators, plus right to repair under Social where it applies. Each indicator is rated Good (92 points), Watch (58) or Concern (20). The pillar score is the average of its indicators, and the overall score is the average of the three pillars. Indicators we haven't checked yet are left out, and a report covering fewer than 10 indicators is labeled preliminary.</p>
<p><b>Automatic scores</b> (outlined grade badges) cover every other stock and update every night from public government records. A check with no red flag scores 70, a Watch 50 and a Concern 20. Industry risk counts for half of the Environmental and Social pillars, the way major ESG raters weigh exposure: high-impact industries such as oil, chemicals, mining, airlines and heavy manufacturing, and high-labor-risk industries such as construction, meatpacking, warehousing and retail, start lower. Where we've added research notes, they count too (Good 92, Watch 50, Concern 20). Because records can show problems more easily than they can prove good practices, an automatic score tops out at B until a full report is written.</p>
<p>Grades: A is 80 and up, B 68 to 79, C 55 to 67, D 40 to 54, F below 40.</p></section>
<section><h2>What the automatic checks look at</h2><ul>
<li><span class="chip n">Environmental</span><p>Direct greenhouse gas emissions reported to the EPA by each company's US facilities (Greenhouse Gas Reporting Program), compared with revenue from SEC filings, plus the environmental impact of its industry.</p></li>
<li><span class="chip n">Social</span><p>OSHA workplace safety violations and penalties, and Labor Department wage-and-hour cases since 2021, plus the labor risk of its industry. Right to repair findings come from U.S. PIRG's Failing the Fix report and FTC cases.</p></li>
<li><span class="chip n">Governance</span><p>From SEC filings: restated financial results, late annual or quarterly reports, repeated auditor changes and stock-exchange notices about breaking listing rules.</p></li>
<li><span class="chip n">Where it operates</span><p>Countries named in the subsidiary list (Exhibit 21) of the company's latest annual report. Companies only have to list their main subsidiaries.</p></li>
</ul></section>
<section><h2>Industry exclusions</h2>
<p>You can choose to avoid tobacco, alcohol, gambling, weapons and firearms, fossil fuels, mining and conflict-zone ties. These come from each company's industry classification (SEC and exchange codes), a list of well-known companies in each business, and our research. They don't change the score; they only mark stocks you said you want to avoid.</p>
<p><b>Conflict-zone ties</b> come only from official lists: the UN Human Rights Office database of businesses involved in activities in Israeli settlements, and the US Department of Homeland Security's Uyghur Forced Labor Prevention Act Entity List. We report what these lists say and link to them, so you can decide for yourself.</p></section>
<section><h2>Limits to know about</h2><ul>
<li><span class="chip w">Name matching</span><p>EPA and Labor Department records are matched to companies by name, so records filed under a subsidiary's different name can be missed.</p></li>
<li><span class="chip w">US records only</span><p>Government records cover US operations. Overseas factories and supply chains mostly aren't in them, which is why researched reports also use company disclosures and news.</p></li>
<li><span class="chip w">Timing</span><p>EPA emissions data is published with about a one-year delay. Researched reports show the date they were last updated.</p></li>
</ul></section>
<section><h2>Data sources</h2>
<p>Stock lists and prices: daily Nasdaq, NYSE and NYSE American listings. <a href="https://www.sec.gov/edgar/search/" rel="noopener">SEC EDGAR</a> filings. <a href="https://ghgdata.epa.gov/ghgp/" rel="noopener">EPA Greenhouse Gas Reporting Program</a>. <a href="https://enforcedata.dol.gov/" rel="noopener">Department of Labor</a> OSHA and Wage and Hour enforcement data. <a href="https://www.ohchr.org/en/hr-bodies/hrc/regular-sessions/session31/database-hrc3136" rel="noopener">UN Human Rights Office database</a>. <a href="https://www.dhs.gov/uflpa-entity-list" rel="noopener">DHS UFLPA Entity List</a>. <a href="https://pirg.org/edfund/resources/failing-the-fix-2026/" rel="noopener">U.S. PIRG Failing the Fix</a>.</p></section>
<section><h2>Not investment advice</h2>
<p>Ethical Stock Check is for information only. It is not investment, financial, legal or tax advice, and it doesn't recommend buying or selling any security. Ratings reflect public information that may be incomplete or out of date. Do your own research or talk to a licensed financial advisor before investing.</p></section>
<a class="btn" href="/">Search a stock →</a>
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
for s in stocks:
    t = s[0]
    rep = full_report(t) or auto_report(t)
    d = os.path.join(site, "stock", slug(t))
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "index.html"), "w").write(page(s, rep))
    urls.append(f"{base}/stock/{slug(t)}/")
today = datetime.date.today().isoformat()
with open(os.path.join(site, "sitemap.xml"), "w") as f:
    f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
    f.writelines(f"<url><loc>{u}</loc><lastmod>{today}</lastmod></url>\n" for u in urls)
    f.write("</urlset>\n")
open(os.path.join(site, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n")
popular = sorted(stocks, key=lambda s: -(s[5] or 0))[:120]
links = " · ".join(f'<a href="/stock/{slug(s[0])}/">{E(s[1])}</a>' for s in popular)
ip = os.path.join(site, "index.html")
ih = open(ip).read()
ih = ih.replace("<!--POPULAR-->", f'<div class="in" style="display:block;margin-bottom:24px"><h3>Popular stocks</h3><p style="max-width:none">{links}</p></div>')
ih = ih.replace("<!--HEADEXTRA-->", f'<link rel="canonical" href="{base}/"><meta property="og:title" content="Ethical Stock Check: ethical stock screener"><meta property="og:url" content="{base}/">')
open(ip, "w").write(ih)
print(len(urls) - 1, "stock pages written")

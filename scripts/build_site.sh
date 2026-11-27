#!/usr/bin/env bash
# Builds the whole site into _site/. Run from the repository root.
set -euo pipefail
D=data; O=_site
SITE_DOMAIN="${SITE_DOMAIN:-ethicalstockcheck.com}"
BASE_URL="${BASE_URL:-https://$SITE_DOMAIN}"
UA="EthicalStockCheck admin@ethicalstockcheck.com"
mkdir -p "$D/sec" "$D/epa" "$O"

echo "== Stock list (Nasdaq, NYSE, NYSE American)"
for ex in nasdaq nyse amex; do
  curl -sfL --retry 3 -o "$D/$ex.json" "https://raw.githubusercontent.com/rreichel3/US-Stock-Symbols/main/$ex/${ex}_full_tickers.json"
done
python3 scripts/build_stocks.py "$D" "$O/stocks.json"

echo "== SEC ticker map and revenue"
curl -sfL --retry 3 -A "$UA" -o "$D/sec/company_tickers_exchange.json" https://www.sec.gov/files/company_tickers_exchange.json
Y=$(date +%Y)
for c in Revenues RevenueFromContractWithCustomerExcludingAssessedTax RevenueFromContractWithCustomerIncludingAssessedTax RegulatedAndUnregulatedOperatingRevenue; do
  for y in $((Y-2)) $((Y-1)); do
    curl -sfL --retry 3 -A "$UA" -o "$D/sec/frame_${c}_CY${y}.json" "https://data.sec.gov/api/xbrl/frames/us-gaap/$c/USD/CY${y}.json" || rm -f "$D/sec/frame_${c}_CY${y}.json"
  done
done

echo "== SEC filing histories"
rm -f "$D/sec/submissions.jsonl"
python3 scripts/fetch_sec.py "$O/stocks.json" "$D/sec/company_tickers_exchange.json" "$D/sec/submissions.jsonl"

echo "== EPA greenhouse gas data"
python3 scripts/fetch_epa.py "$D/epa"
python3 scripts/epa_parents.py "$D/epa" "$D/epa/parents.json"

echo "== Labor Department data (OSHA safety, wage and hour)"
python3 scripts/fetch_dol.py "$D/dol" || echo "Labor Department step failed; continuing without it"

echo "== Countries where companies list subsidiaries (SEC Exhibit 21)"
python3 scripts/fetch_ex21.py "$D/sec/submissions.jsonl" "$D/dol/ex21" || echo "Exhibit 21 step failed; continuing without it"

echo "== Scores and pages"
export PRICE_DATE="$(date -d yesterday +%m/%d/%Y)"
python3 scripts/build_auto.py "$D" "$O/stocks.json" "$O/auto.json"
cp site/* "$O/"
python3 scripts/build_pages.py "$O" "$BASE_URL"
echo "$SITE_DOMAIN" > "$O/CNAME"
echo "Done."

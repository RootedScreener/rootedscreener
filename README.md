# Ethical Stock Check

Source for https://ethicalstockcheck.com.

Every night a GitHub Action (`.github/workflows/deploy.yml`) runs `scripts/build_site.sh`, which:

1. Downloads the current Nasdaq, NYSE and NYSE American stock lists.
2. Pulls each company's SEC filing history and revenue, and the latest EPA greenhouse gas data.
3. Scores every stock (`auto.json`), writes one page per stock under `/stock/<ticker>/`, a sitemap and robots.txt.
4. Publishes the result to GitHub Pages.

Hand-researched reports live in `site/reports.json`. Edit that file to add or update a full report; the site rebuilds on every push.

Ethical Stock Check is for information only and is not investment advice.

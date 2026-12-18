# Match predictor

A football match prediction page for 22 European leagues (Premier League, La Liga, Serie A, Serie B, Bundesliga, Ligue 1 and more). Pick a league and two teams to see probabilities for 1X2, both teams to score, over/under and correct score, alongside form, home and away records and head-to-head. Enter bookmaker odds to get fair prices for every market, and log picks with closing line value.

- `index.html` is the whole app. It runs in any browser with no account. Picks are saved in that browser; use "Back up picks" to keep a copy.
- `data/` holds the fitted model and recent results.
- `scripts/update.py` downloads results from [Football-Data.co.uk](https://www.football-data.co.uk/) and refits the model.
- `.github/workflows/update-data.yml` runs the update every Tuesday and commits the new data. Run it by hand from the Actions tab with "Run workflow".

## The model

Each team gets an attack and a defence rating, fitted to the last three years of results with recent matches weighted more (half-life one year), with shots on target and this season's expected goals blended in. Goals follow a Poisson distribution with the Dixon-Coles correction for low scores.

Backtested on 7,600 matches from 2025/26, its probabilities were well calibrated but less accurate than bookmaker odds, even early prices. A blend of model and market fitted on 2024/25 gave the model zero weight, and betting on its disagreements with the market lost money. Use it to understand a match; use the market check to price it.

Run locally: `pip install -r scripts/requirements.txt && python scripts/update.py`, then serve the folder (`python -m http.server`) and open http://localhost:8000. Opening `index.html` straight from disk won't load the data, because browsers block that.

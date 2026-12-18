# Match predictor

A football match prediction page for 22 European leagues (Premier League, La Liga, Serie A, Serie B, Bundesliga, Ligue 1 and more). Pick a league and two teams to see probabilities for 1X2, both teams to score, over/under and correct score, alongside form, home and away records and head-to-head. Enter bookmaker odds to get fair prices for every market, and log picks with closing line value.

- `index.html` is the whole app. It runs in any browser with no account. Picks are saved in that browser; use "Back up picks" to keep a copy.
- `data/` holds the fitted model and recent results.
- `scripts/update.py` downloads results from [Football-Data.co.uk](https://www.football-data.co.uk/) and refits the model.
- `.github/workflows/update-data.yml` runs the update every Tuesday and commits the new data. Run it by hand from the Actions tab with "Run workflow".
- `scripts/fixtures.py` (run twice a day by `.github/workflows/fixtures.yml`) saves Football-Data.co.uk's early prices for upcoming matches to `data/fixtures.json` and closing prices for the last 120 days to `data/closing.json`.

## Market prices and closing line value

- **Prices fill in for you.** When you pick two teams that have an upcoming match in Football-Data.co.uk's fixtures file, "Check a price" fills in the Betfair exchange's 1X2, over/under 2.5 and Asian handicap odds (buttons switch to the market average or Bet365). The best single price is shown too, as a ceiling. The file covers the coming weekend and is usually published midweek and refreshed on Fridays.
- **Asian handicap.** Enter a handicap line and its odds, with or without 1X2 odds, and the tool fits the market's expected goals to them. Handicap and goals odds carry smaller margins than 1X2, so they pin down both teams to score and correct score more tightly.
- **CLV against the fair close.** A few days after each match, the pick log compares your odds with the Betfair exchange's closing price with the margin removed (the market average when Betfair has none) and fills in the result. In a check on 2024/25 and 2025/26 across these 22 leagues, the Betfair close was the most accurate price in the data in 2025/26, after Pinnacle's odds were dropped from it. Positive average CLV against it over a few hundred picks is the best sign of a real edge. Matching is by team names, so it works for picks logged with the model's team names.

## News and price watcher

`scripts/watch.py` runs every 15 minutes (`.github/workflows/watch.yml`) and fills the "This week" table:

- **Price moves**: DraftKings opening and current odds for every fixture, via ESPN's public match data. A price that shortens by 4+ percentage points since it opened is flagged.
- **Line-ups**: about an hour before kick-off it reads the confirmed XIs and compares them with each team's usual starters (players who started at least 3 of the last 6 league games). Two or more missing regulars, or a new goalkeeper, is flagged, along with whether the price has moved since.
- **Injuries**: Premier League doubts from the official Fantasy Premier League feed, for players with at least half the available minutes.
- **Rotation risk**: a cup or European match within 3 days before or 4 days after.

Picks you log after clicking a match in "This week" get their closing odds and result filled in automatically, so the pick log shows your closing line value without extra typing.

**Phone alerts (optional):** create a Telegram bot with @BotFather, send it a message, then add two repository secrets under Settings > Secrets and variables > Actions: `TELEGRAM_BOT_TOKEN` (from BotFather) and `TELEGRAM_CHAT_ID` (your chat id). The watcher then messages you when 3+ regulars are missing, a team changes goalkeeper, or a price shortens by 6+ points.

ESPN's match data is free and unofficial, so it can change without notice; if the table stops updating, check the Actions tab.

## The model

Each team gets an attack and a defence rating, fitted to the last three years of results with recent matches weighted more (half-life one year), with shots on target and this season's expected goals blended in. Goals follow a Poisson distribution with the Dixon-Coles correction for low scores. The 1X2 probabilities are then blended with an Elo rating (25% weight), keeping the expected total goals. In a walk-forward test on 2025/26 with the weight fitted on 2024/25, the blend lowered log loss from 1.0206 to 1.0191; Elo alone scored 1.0232. That closes under a tenth of the gap to bookmaker prices, so the market still comes first.

Backtested on 7,600 matches from 2025/26, its probabilities were well calibrated but less accurate than bookmaker odds, even early prices. A blend of model and market fitted on 2024/25 gave the model zero weight, and betting on its disagreements with the market lost money. Use it to understand a match; use the market check to price it.

Run locally: `pip install -r scripts/requirements.txt && python scripts/update.py`, then serve the folder (`python -m http.server`) and open http://localhost:8000. Opening `index.html` straight from disk won't load the data, because browsers block that.

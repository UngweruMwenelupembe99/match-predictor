# Match predictor

A football match prediction page for 22 European leagues (Premier League, La Liga, Serie A, Serie B, Bundesliga, Ligue 1 and more). Pick a league and two teams to see probabilities for 1X2, both teams to score, over/under and correct score, alongside form, home and away records and head-to-head. Enter bookmaker odds to get fair prices for every market, and log picks with closing line value.

- `index.html` is the whole app. It runs in any browser with no account. Picks are saved in that browser; use "Back up picks" to keep a copy.
- `data/` holds the fitted model and recent results.
- `scripts/update.py` downloads results from [Football-Data.co.uk](https://www.football-data.co.uk/) and refits the model.
- `.github/workflows/update-data.yml` runs the update every Tuesday and commits the new data. Run it by hand from the Actions tab with "Run workflow".

## Withholding tax

Betpawa Malawi withholds 15% of the profit on a winning bet. Edges, value flags, minimum odds and break-even rates all allow for it (`TAX` in `index.html`). For an accumulator the tax comes off the whole slip once, so legs show their edge before tax and the slip shows it after tax. A slip or bet can also store the amount actually paid out, which profit then uses.

## Suggested bets

The "Suggested bets" table lists singles for upcoming matches where the market already rates the team at 50-85% and the other signals all agree: a price shortening since it opened, better form (points per game over the last six), more rest, the opponent's cup or European fixture just before or after, missing regulars in the confirmed line-ups and injury doubts. Anything against the pick, such as the team's own rotation risk or a drifting price, rules it out. Each pick shows the minimum Betpawa odds worth taking (fair odds plus 2%, after tax), and doubles pair the top picks from different matches. These signals haven't been backtested; picks logged from the table are marked so the pick log can measure them.

## Bet log and value flags

The pick log records each bet with your odds, stake, result and profit, and compares it with the market:

- **Edge**: your odds times the market's fair chance, minus 1. Picks at least 2% better than fair are marked **Value**; Check a price also says "Value bet" or "No value" and the lowest odds that would be value.
- **Summary**: hit rate next to the break-even hit rate for the odds you took, average odds, profit, return on stake, average edge, value picks and closing line value.
- **Add a bet by hand** logs a bet placed elsewhere or on a match the page can't analyse. Odds and stakes can be edited in the log.
- **Accumulators**: legs with the same accumulator name form one slip. The log shows its total odds, the fair chance of every leg winning, the slip's edge and its profit, which counts once in the summary.
- **`data/bets.json`** holds bets kept in the repository. They join each browser's log once (deleting one there keeps it deleted), and odds or stakes added to the file later fill in blanks.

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

Each team gets an attack and a defence rating, fitted to the last three years of results with recent matches weighted more (half-life one year), with shots on target and this season's expected goals blended in. Goals follow a Poisson distribution with the Dixon-Coles correction for low scores.

Backtested on 7,600 matches from 2025/26, its probabilities were well calibrated but less accurate than bookmaker odds, even early prices. A blend of model and market fitted on 2024/25 gave the model zero weight, and betting on its disagreements with the market lost money. Use it to understand a match; use the market check to price it.

Run locally: `pip install -r scripts/requirements.txt && python scripts/update.py`, then serve the folder (`python -m http.server`) and open http://localhost:8000. Opening `index.html` straight from disk won't load the data, because browsers block that.

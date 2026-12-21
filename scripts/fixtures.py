"""Save Football-Data.co.uk prices for upcoming fixtures and closing prices for recent results.

Writes:
  data/fixtures.json  upcoming matches with early odds: Bet365, market average, best price and the Betfair
                      exchange, for 1X2, over/under 2.5 and the Asian handicap
  data/closing.json   matches from the last 120 days with closing odds (Betfair exchange and market average)
                      and the score, used by the pick log for closing line value

Run: python scripts/fixtures.py
"""
import io, json, sys, time, datetime as dt
from pathlib import Path
import numpy as np, pandas as pd, requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from update import COUNTRIES, season_codes  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / 'data'
DIVS = [d for ds in COUNTRIES.values() for d in ds]
CLOSING_DAYS = 120
# (name in the output, column prefix for 1X2, column prefix for over/under 2.5, prefix for Asian handicap)
EARLY = [('b365', 'B365', 'B365', 'B365AH'), ('avg', 'Avg', 'Avg', 'AvgAH'), ('max', 'Max', 'Max', 'MaxAH'),
         ('bfe', 'BFE', 'BFE', 'BFEAH')]
CLOSE = [('b365', 'B365C', 'B365C', 'B365CAH'), ('avg', 'AvgC', 'AvgC', 'AvgCAH'), ('bfe', 'BFEC', 'BFEC', 'BFECAH')]


def get_csv(url):
    for attempt in range(3):
        try:
            r = requests.get(url, timeout=30)
            break
        except requests.RequestException:
            time.sleep(5)
    else:
        print('failed', url); return None
    if r.status_code != 200 or not r.content.strip():
        print('missing', url, r.status_code); return None
    return pd.read_csv(io.BytesIO(r.content), encoding='utf-8-sig', on_bad_lines='skip', encoding_errors='replace')


def odds(x, cols):
    v = [x.get(c) for c in cols]
    try:
        v = [float(a) for a in v]
    except (TypeError, ValueError):
        return None
    return [round(a, 2) for a in v] if all(np.isfinite(a) and a > 1 for a in v) else None


def sane(key, v):
    """Drop prices that can't be right, such as rows with shifted columns: the bookmaker margin must be 0-25%."""
    over = sum(1 / a for a in v)
    return 0.97 < over < 1.25 if key == '1x2' else 0.97 < over < 1.15


def prices(x, books):
    """Odds for each bookmaker that has them, as {book: {'1x2': [H, D, A], 'ou': [over, under], 'ah': [home, away]}}."""
    out = {}
    for name, p1, pou, pah in books:
        row = {}
        for key, cols in (('1x2', [p1 + 'H', p1 + 'D', p1 + 'A']), ('ou', [pou + '>2.5', pou + '<2.5']),
                          ('ah', [pah + 'H', pah + 'A'])):
            v = odds(x, cols)
            if v and sane(key, v): row[key] = v
        if row: out[name] = row
    return out


def broken(x):
    """Rows whose columns arrived shifted: impossible shot counts or xG."""
    try:
        return any(float(x.get(c)) > lim for c, lim in (('HxG', 6), ('AxG', 6), ('HST', 25), ('AST', 25))
                   if x.get(c) is not None and x.get(c) == x.get(c))
    except (TypeError, ValueError):
        return True


def tidy(d):
    d = d.dropna(subset=['HomeTeam', 'AwayTeam'])
    d['Date'] = pd.to_datetime(d.Date, dayfirst=True, format='mixed', errors='coerce')
    return d.dropna(subset=['Date'])


def ah_line(x, col):
    v = x.get(col)
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if np.isfinite(v) and abs(v) <= 5 and (v * 4).is_integer() else None


def fixtures():
    d = get_csv('https://www.football-data.co.uk/fixtures.csv')
    if d is None: return None
    d = tidy(d)
    d = d[d.Div.isin(DIVS)]
    rows = []
    for x in d.sort_values(['Date', 'Time'] if 'Time' in d else ['Date']).to_dict('records'):
        p = prices(x, EARLY)
        if not p: continue
        rows.append(dict(div=x['Div'], date=x['Date'].strftime('%Y-%m-%d'), time=str(x.get('Time') or ''),
                         home=x['HomeTeam'], away=x['AwayTeam'], ah=ah_line(x, 'AHh'), odds=p))
    return rows


def closing(today):
    since = pd.Timestamp(today) - pd.Timedelta(days=CLOSING_DAYS)
    rows = []
    for s in season_codes(today, 2):
        for div in DIVS:
            d = get_csv(f'https://www.football-data.co.uk/mmz4281/{s}/{div}.csv')
            if d is None: continue
            d = tidy(d).dropna(subset=['FTHG', 'FTAG'])
            for x in d[d.Date >= since].to_dict('records'):
                if broken(x): continue
                p = prices(x, CLOSE)
                if not p: continue
                rows.append(dict(div=div, date=x['Date'].strftime('%Y-%m-%d'), home=x['HomeTeam'], away=x['AwayTeam'],
                                 score=[int(x['FTHG']), int(x['FTAG'])], ah=ah_line(x, 'AHCh'), odds=p))
    rows.sort(key=lambda r: (r['date'], r['div'], r['home']))
    return rows


def main():
    today = dt.date.today()
    OUT.mkdir(exist_ok=True)
    stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
    fx = fixtures()
    if fx is not None:
        json.dump(dict(updated=stamp, matches=fx), open(OUT / 'fixtures.json', 'w'), separators=(',', ':'))
        print(f'{len(fx)} upcoming fixtures with prices')
    cl = closing(today)
    if len(cl) >= 100:  # a partial download would otherwise wipe out good data
        json.dump(dict(updated=stamp, matches=cl), open(OUT / 'closing.json', 'w'), separators=(',', ':'))
        print(f'{len(cl)} recent results with closing prices')
    else:
        print(f'only {len(cl)} results with closing prices; leaving the old file in place')


if __name__ == '__main__':
    main()

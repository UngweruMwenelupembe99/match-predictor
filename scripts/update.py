"""Download results from Football-Data.co.uk, refit the goal model, and write data/model.json and data/matches.json.

Run: python scripts/update.py
"""
import io, json, sys, time, datetime as dt
from pathlib import Path
import numpy as np, pandas as pd, requests
from scipy.optimize import minimize

COUNTRIES = {'ENG': ['E0', 'E1', 'E2', 'E3', 'EC'], 'SCO': ['SC0', 'SC1', 'SC2', 'SC3'], 'GER': ['D1', 'D2'],
             'ITA': ['I1', 'I2'], 'ESP': ['SP1', 'SP2'], 'FRA': ['F1', 'F2'], 'NED': ['N1'], 'BEL': ['B1'],
             'POR': ['P1'], 'TUR': ['T1'], 'GRE': ['G1']}
NAMES = {'E0': 'Premier League', 'E1': 'Championship', 'E2': 'League One', 'E3': 'League Two', 'EC': 'National League',
         'SC0': 'Scottish Premiership', 'SC1': 'Scottish Championship', 'SC2': 'Scottish League One',
         'SC3': 'Scottish League Two', 'D1': 'Bundesliga', 'D2': '2. Bundesliga', 'I1': 'Serie A', 'I2': 'Serie B',
         'SP1': 'La Liga', 'SP2': 'Segunda Division', 'F1': 'Ligue 1', 'F2': 'Ligue 2', 'N1': 'Eredivisie',
         'B1': 'Belgian Pro League', 'P1': 'Primeira Liga', 'T1': 'Super Lig', 'G1': 'Greek Super League'}
# Settings chosen by backtesting on the 2025/26 season.
HALF_LIFE_DAYS, YEARS, XG_WEIGHT, RIDGE_STRENGTH, RIDGE_OPENNESS = 365, 3, 0.5, 1.0, 60.0
SOT_WEIGHT = 0.5  # share of each match's target taken from shots on target (scaled to goals)
# Elo: K factor, home advantage in Elo points, and an ordered-logit link from rating gap to home/draw/away,
# fitted on 2024/25. POOL is the Elo share in a log-linear pool with the goal model: 0.25 lowered 2025/26
# log loss from 1.0206 to 1.0191 out of sample (Elo alone 1.0232).
ELO_K, ELO_HFA, ELO_NEW_PCT = 30, 80, 0.2
ELO_LINK = dict(b=0.3978, c1=-0.5893, c2=0.5981, pool=0.25)
OUT = Path(__file__).resolve().parent.parent / 'data'


def season_codes(today, n=4):
    start = today.year if today.month >= 7 else today.year - 1
    return [f'{(y % 100):02d}{((y + 1) % 100):02d}' for y in range(start - n + 1, start + 1)]


def download(seasons):
    frames = []
    for s in seasons:
        for div in [d for ds in COUNTRIES.values() for d in ds]:
            url = f'https://www.football-data.co.uk/mmz4281/{s}/{div}.csv'
            for attempt in range(3):
                try:
                    r = requests.get(url, timeout=30)
                    break
                except requests.RequestException:
                    time.sleep(5)
            else:
                print('failed', url); continue
            if r.status_code != 200 or not r.content.strip():
                print('missing', url, r.status_code); continue
            d = pd.read_csv(io.BytesIO(r.content), encoding='utf-8-sig', on_bad_lines='skip', encoding_errors='replace')
            d = d.dropna(subset=['HomeTeam', 'AwayTeam', 'FTHG', 'FTAG'])
            keep = [c for c in ['Date', 'HomeTeam', 'AwayTeam', 'FTHG', 'FTAG', 'HxG', 'AxG', 'HST', 'AST'] if c in d]
            d = d[keep].copy()
            d['Div'], d['Season'] = div, s
            frames.append(d)
    d = pd.concat(frames, ignore_index=True)
    d['Date'] = pd.to_datetime(d.Date, dayfirst=True, format='mixed')
    for c in ['HxG', 'AxG', 'HST', 'AST']:
        if c not in d: d[c] = np.nan
        d[c] = pd.to_numeric(d[c], errors='coerce')
    # A few fresh rows arrive with their columns shifted (xG of 10, more shots on target than shots).
    # Keep the score but drop the stats of any row like that.
    bad = (d.HxG > 6) | (d.AxG > 6) | (d.HST > 25) | (d.AST > 25)
    d.loc[bad, ['HxG', 'AxG', 'HST', 'AST']] = np.nan
    d['Country'] = d.Div.map({v: k for k, vs in COUNTRIES.items() for v in vs})
    return d.sort_values('Date').reset_index(drop=True)


def fit(df, asof):
    d = df[(df.Date < asof) & (df.Date >= asof - pd.Timedelta(days=365 * YEARS))]
    teams = sorted(set(d.HomeTeam) | set(d.AwayTeam)); ix = {t: i for i, t in enumerate(teams)}; n = len(teams)
    divs = sorted(d.Div.unique()); dix = {v: i for i, v in enumerate(divs)}; m = len(divs)
    h = d.HomeTeam.map(ix).values; a = d.AwayTeam.map(ix).values; dv = d.Div.map(dix).values
    yh = d.FTHG.values.astype(float); ya = d.FTAG.values.astype(float)
    hx = d.HxG.values.astype(float); ax = d.AxG.values.astype(float); ok = ~np.isnan(hx) & ~np.isnan(ax)
    yh = np.where(ok, (1 - XG_WEIGHT) * yh + XG_WEIGHT * np.nan_to_num(hx), yh)
    ya = np.where(ok, (1 - XG_WEIGHT) * ya + XG_WEIGHT * np.nan_to_num(ax), ya)
    sh = d.HST.values.astype(float); sa = d.AST.values.astype(float); ok2 = ~np.isnan(sh) & ~np.isnan(sa)
    k = (d.FTHG.values[ok2].sum() + d.FTAG.values[ok2].sum()) / max(1.0, sh[ok2].sum() + sa[ok2].sum())
    yh = np.where(ok2, (1 - SOT_WEIGHT) * yh + SOT_WEIGHT * k * np.nan_to_num(sh), yh)
    ya = np.where(ok2, (1 - SOT_WEIGHT) * ya + SOT_WEIGHT * k * np.nan_to_num(sa), ya)
    w = 0.5 ** ((asof - d.Date).dt.days.values / HALF_LIFE_DAYS)

    def f(p):
        at, de, b, hm = p[:n], p[n:2 * n], p[2 * n:2 * n + m], p[2 * n + m:]
        lh = b[dv] + hm[dv] + at[h] + de[a]; la = b[dv] + at[a] + de[h]
        eh, ea = np.exp(lh), np.exp(la)
        S, O = (at - de) / 2, (at + de) / 2
        obj = np.sum(w * (yh * lh - eh + ya * la - ea)) - RIDGE_STRENGTH * np.sum(S ** 2) - RIDGE_OPENNESS * np.sum(O ** 2)
        rh, ra = w * (yh - eh), w * (ya - ea)
        gat = np.bincount(h, rh, n) + np.bincount(a, ra, n) - (RIDGE_STRENGTH * S + RIDGE_OPENNESS * O)
        gde = np.bincount(a, rh, n) + np.bincount(h, ra, n) - (-RIDGE_STRENGTH * S + RIDGE_OPENNESS * O)
        return -obj, -np.concatenate([gat, gde, np.bincount(dv, rh + ra, m), np.bincount(dv, rh, m)])

    p0 = np.concatenate([np.zeros(2 * n), np.full(m, np.log(1.3)), np.full(m, 0.2)])
    x = minimize(f, p0, jac=True, method='L-BFGS-B').x
    at, de, b, hm = x[:n], x[n:2 * n], x[2 * n:2 * n + m], x[2 * n + m:]
    lh = np.exp(b[dv] + hm[dv] + at[h] + de[a]); la = np.exp(b[dv] + at[a] + de[h])
    gh, ga = d.FTHG.values, d.FTAG.values
    best, rho = -1e18, 0.0
    for r in np.linspace(-0.2, 0.1, 31):  # Dixon-Coles low-score correction
        t = np.ones_like(lh)
        t = np.where((gh == 0) & (ga == 0), 1 - lh * la * r, t); t = np.where((gh == 0) & (ga == 1), 1 + lh * r, t)
        t = np.where((gh == 1) & (ga == 0), 1 + la * r, t); t = np.where((gh == 1) & (ga == 1), 1 - r, t)
        if np.any(t <= 0): continue
        s = np.sum(w * np.log(t))
        if s > best: best, rho = s, r
    return dict(ix=ix, at=at, de=de, dix=dix, base=b, home=hm, rho=float(rho))


def elo(df):
    """Elo ratings after every match in df (one country). A newcomer starts at its division's 20th percentile."""
    R, members = {}, {}
    for x in df.itertuples():
        for t in (x.HomeTeam, x.AwayTeam):
            if t not in R:
                cur = [R[u] for u in members.get(x.Div, ()) if u in R]
                R[t] = float(np.quantile(cur, ELO_NEW_PCT)) if len(cur) >= 8 else 1500.0
            members.setdefault(x.Div, set()).add(t)
        e = 1 / (1 + 10 ** (-(R[x.HomeTeam] + ELO_HFA - R[x.AwayTeam]) / 400))
        s = 1.0 if x.FTHG > x.FTAG else 0.5 if x.FTHG == x.FTAG else 0.0
        n = abs(int(x.FTHG) - int(x.FTAG)); g = 1 if n <= 1 else 1.5 if n == 2 else (11 + n) / 8
        R[x.HomeTeam] += ELO_K * g * (s - e); R[x.AwayTeam] -= ELO_K * g * (s - e)
    return R


def main():
    today = pd.Timestamp(dt.date.today())
    seasons = season_codes(today)
    d = download(seasons)
    cur = seasons[-1]
    if not (d.Season == cur).any():  # summer break before the new season's files appear
        cur = seasons[-2]
    asof = d.Date.max() + pd.Timedelta(days=1)
    leagues = []
    for c, dc in d.groupby('Country'):
        M = fit(dc, asof)
        E = elo(dc)
        cs = dc[dc.Season == cur]
        for div in COUNTRIES[c]:
            if div not in M['dix']: continue
            k = M['dix'][div]
            teams = sorted(set(cs[cs.Div == div].HomeTeam) | set(cs[cs.Div == div].AwayTeam))
            T = {t: [round(float(M['at'][M['ix'][t]]), 4), round(float(M['de'][M['ix'][t]]), 4)] for t in teams if t in M['ix']}
            if len(T) < 4: continue
            leagues.append(dict(code=div, name=NAMES[div], country=c, base=round(float(M['base'][k]), 4),
                                home=round(float(M['home'][k]), 4), rho=round(M['rho'], 3), teams=T,
                                elo={t: round(E[t]) for t in T if t in E}))
    if len(leagues) < 15:
        sys.exit(f'only {len(leagues)} leagues fitted; leaving the old data in place')
    OUT.mkdir(exist_ok=True)
    json.dump(dict(asof=d.Date.max().strftime('%Y-%m-%d'), season=cur, elo=dict(hfa=ELO_HFA, **ELO_LINK),
                   leagues=leagues),
              open(OUT / 'model.json', 'w'), separators=(',', ':'))
    recs = [[x.Div, x.Date.strftime('%Y-%m-%d'), x.HomeTeam, x.AwayTeam, int(x.FTHG), int(x.FTAG),
             None if pd.isna(x.HxG) else round(float(x.HxG), 2), None if pd.isna(x.AxG) else round(float(x.AxG), 2)]
            for x in d.itertuples()]
    with open(OUT / 'matches.json', 'w') as f:
        f.write('[\n' + ',\n'.join(json.dumps(r, separators=(',', ':')) for r in recs) + '\n]')
    print(f'{len(leagues)} leagues, {len(recs)} matches, data up to {d.Date.max().date()}')


if __name__ == '__main__':
    main()

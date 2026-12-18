"""News and price watcher.

Every run:
  - reads fixtures and DraftKings opening/current odds from ESPN for 22 leagues (today - 3 to today + 4 days)
  - records each price change, so the page can show how a price moved
  - fetches confirmed lineups for matches starting within 2 hours and compares them with each team's usual XI
  - learns each team's usual XI from the starting lineups of finished league matches
Once a day:
  - finds cup and European matches, to flag rotation risk
  - reads Premier League injury news from the official Fantasy Premier League feed
Writes data/watch.json (read by the page) and data/watch_state.json (lineup history).
Optional: set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID to get alerts on your phone.

Run: python scripts/watch.py            (normal run)
     python scripts/watch.py --bootstrap (also learns XIs from the last 5 weeks; first run only)
"""
import datetime as dt, difflib, json, os, re, sys, time, unicodedata
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'
API = 'https://site.api.espn.com/apis/site/v2/sports/soccer'
SLUG = {'E0': 'eng.1', 'E1': 'eng.2', 'E2': 'eng.3', 'E3': 'eng.4', 'EC': 'eng.5', 'SC0': 'sco.1', 'SC1': 'sco.2',
        'SC2': 'sco.3', 'SC3': 'sco.4', 'D1': 'ger.1', 'D2': 'ger.2', 'I1': 'ita.1', 'I2': 'ita.2', 'SP1': 'esp.1',
        'SP2': 'esp.2', 'F1': 'fra.1', 'F2': 'fra.2', 'N1': 'ned.1', 'B1': 'bel.1', 'P1': 'por.1', 'T1': 'tur.1',
        'G1': 'gre.1'}
CUPS = ['uefa.champions', 'uefa.europa', 'uefa.europa.conf', 'eng.fa', 'eng.league_cup', 'esp.copa_del_rey',
        'ita.coppa_italia', 'ger.dfb_pokal', 'fra.coupe_de_france', 'ned.cup', 'por.taca.portugal', 'sco.tennents',
        'sco.cis', 'tur.cup', 'gre.cup', 'bel.cup']
# ESPN name -> Football-Data name, where automatic matching gets it wrong
NAME_FIX = {'Athletic Club': 'Ath Bilbao', 'Atlético Madrid': 'Ath Madrid', 'Deportivo': 'La Coruna',
            'Paris Saint-Germain': 'Paris SG', 'Sporting CP': 'Sp Lisbon', 'FC Cologne': 'FC Koln',
            'Istanbul Basaksehir': 'Buyuksehyr', 'Amed SFK': 'Amedspor', 'Airdrieonians': 'Airdrie Utd',
            'Inverness Caledonian Thistle': 'Inverness C', 'RC Celta Fortuna': 'Celta B',
            'Real Sociedad II': 'Sociedad B', 'Sporting Gijón': 'Sp Gijon', 'Union St.-Gilloise': 'St. Gilloise',
            'Braga': 'Sp Braga', 'SC Braga': 'Sp Braga', 'Manchester United': 'Man United', 'Manchester City': 'Man City',
            'Nottingham Forest': "Nott'm Forest", 'Tottenham Hotspur': 'Tottenham', 'Wolverhampton Wanderers': 'Wolves'}
FPL_FIX = {'Man Utd': 'Man United', 'Spurs': 'Tottenham', 'Coventry City': 'Coventry', 'Hull City': 'Hull',
           'Ipswich Town': 'Ipswich', 'Leicester City': 'Leicester', 'Sheffield Utd': 'Sheffield United'}
S = requests.Session()
S.headers['User-Agent'] = 'match-predictor-watch/1.0'
NOW = dt.datetime.now(dt.timezone.utc)


def get(url, tries=3):
    for i in range(tries):
        try:
            r = S.get(url, timeout=25)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (400, 404):
                return None
        except (requests.RequestException, ValueError):
            pass
        time.sleep(2 * (i + 1))
    return None


def load(name, default):
    p = DATA / name
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return default


def norm(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r"\b(fc|cf|afc|sc|ac|as|ss|us|ssc|cd|ud|sd|rc|rcd|ca|club|calcio|de|vfb|vfl|tsg|sv|fk|sk|kv|krc|rsc|bk|the)\b", ' ', s)
    s = s.replace('&', ' and ').replace('-', ' ').replace('.', ' ').replace("'", '')
    return re.sub(r'\s+', ' ', s).strip()


def matcher(model):
    by_div = {l['code']: list(l['teams']) for l in model['leagues']}
    cache = {}

    def match(div, names):
        key = (div, names[0])
        if key in cache:
            return cache[key]
        pool = by_div.get(div, [])
        best = (0, None)
        for c in names:
            if c in NAME_FIX and NAME_FIX[c] in pool:
                best = (3, NAME_FIX[c]); break
            n = norm(c)
            for t in pool:
                k = norm(t)
                sc = 2 if n == k else difflib.SequenceMatcher(None, n, k).ratio()
                if sc < 2 and k and (k in n.split() or n.startswith(k) or k.startswith(n)):
                    sc = max(sc, 0.9)
                if sc > best[0]:
                    best = (sc, t)
        cache[key] = best[1] if best[0] >= 0.8 else None
        return cache[key]
    return match


def dec(american):
    try:
        a = float(str(american).replace('+', ''))
    except (TypeError, ValueError):
        return None
    if a == 0:
        return None
    return round(1 + a / 100, 3) if a > 0 else round(1 + 100 / -a, 3)


def odds_of(comp):
    o = (comp.get('odds') or [None])[0]
    if not o:
        return None, None
    out = {}
    for side, key in (('open', 'open'), ('cur', 'close')):
        ml = o.get('moneyline') or {}
        tot = o.get('total') or {}
        q = {'H': dec(((ml.get('home') or {}).get(key) or {}).get('odds')),
             'D': dec(((ml.get('draw') or {}).get(key) or {}).get('odds')),
             'A': dec(((ml.get('away') or {}).get(key) or {}).get('odds'))}
        line = ((tot.get('over') or {}).get(key) or {}).get('line') or ''
        q['line'] = line[1:] if line[:1] in 'ou' else None
        q['O'] = dec(((tot.get('over') or {}).get(key) or {}).get('odds'))
        q['U'] = dec(((tot.get('under') or {}).get(key) or {}).get('odds'))
        out[side] = q if q['H'] and q['A'] else None
    return out.get('open'), out.get('cur')


def fair3(q):
    x = [1 / q['H'], 1 / q['D'], 1 / q['A']] if q and q.get('D') else None
    if not x:
        return None
    s = sum(x)
    return [v / s for v in x]


def starters(summary):
    out = {}
    for t in (summary or {}).get('rosters') or []:
        tid = str(t['team']['id'])
        xi = [[str(p['athlete']['id']), p['athlete'].get('displayName', ''), (p.get('position') or {}).get('abbreviation', '')]
              for p in t.get('roster') or [] if p.get('starter')]
        if len(xi) >= 11:
            out[tid] = {'xi': xi, 'formation': t.get('formation')}
    return out


def learn(state, slug, eid, date):
    """Store the starting XIs of a finished match."""
    if eid in state['seen']:
        return
    sm = get(f'{API}/{slug}/summary?event={eid}')
    st = starters(sm)
    if st:
        for tid, v in st.items():
            h = state['xi'].setdefault(tid, [])
            h.append([date, [p[0] for p in v['xi']]])
            h.sort()
            del h[:-6]
            for pid, name, pos in v['xi']:
                state['players'][pid] = [name, pos]
    state['seen'][eid] = date[:10]


def compare(state, tid, xi):
    hist = state['xi'].get(tid, [])
    if len(hist) < 3:
        return None
    n = len(hist)
    counts = {}
    for _, ids in hist:
        for pid in ids:
            counts[pid] = counts.get(pid, 0) + 1
    regulars = {pid for pid, c in counts.items() if c >= max(3, round(n * 0.6))}
    now = {p[0] for p in xi}
    last = set(hist[-1][1])
    missing = sorted(regulars - now, key=lambda p: -counts[p])
    gk_last = [pid for pid in hist[-1][1] if state['players'].get(pid, ['', ''])[1] == 'G']
    gk_now = [p[0] for p in xi if p[2] == 'G']
    return {'missing': [[state['players'].get(p, [p])[0], counts[p], n, state['players'].get(p, ['', ''])[1]] for p in missing],
            'changes': len(now - last), 'newKeeper': bool(gk_last and gk_now and gk_last[0] != gk_now[0]),
            'sample': n}


def cup_schedule(state, today):
    """Dates of each team's cup and European matches, refreshed once a day."""
    if state.get('cupsAt') == today.isoformat():
        return
    sched = {}
    for d in range(-10, 11):
        day = (today + dt.timedelta(days=d)).strftime('%Y%m%d')
        for c in CUPS:
            js = get(f'{API}/{c}/scoreboard?dates={day}', tries=1)
            for e in (js or {}).get('events', []):
                comp = e['competitions'][0]
                for x in comp['competitors']:
                    sched.setdefault(str(x['team']['id']), []).append([e['date'], (js.get('leagues') or [{}])[0].get('abbreviation') or c])
    state['cups'] = sched
    state['cupsAt'] = today.isoformat()


def fpl_injuries(state, today):
    if state.get('fplAt') == today.isoformat() and NOW.hour % 6:
        return
    js = get('https://fantasy.premierleague.com/api/bootstrap-static/')
    if not js:
        return
    teams = {t['id']: FPL_FIX.get(t['name'], t['name']) for t in js['teams']}
    games = max((e['minutes'] for e in js['elements']), default=0) / 90 or 1
    out = {}
    for e in js['elements']:
        if e['status'] == 'a' or e['minutes'] < 0.35 * games * 90:
            continue   # only players who have played a real part this season
        out.setdefault(teams[e['team']], []).append(
            {'name': e['web_name'], 'chance': e['chance_of_playing_next_round'], 'news': e['news'],
             'share': round(e['minutes'] / (games * 90), 2), 'status': e['status']})
    for v in out.values():
        v.sort(key=lambda p: -p['share'])
    state['fpl'] = out
    state['fplAt'] = today.isoformat()


def telegram(text):
    tok, chat = os.environ.get('TELEGRAM_BOT_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    if not tok or not chat:
        return
    try:
        S.post(f'https://api.telegram.org/bot{tok}/sendMessage', data={'chat_id': chat, 'text': text}, timeout=20)
    except requests.RequestException:
        pass


def main():
    bootstrap = '--bootstrap' in sys.argv
    model = load('model.json', {'leagues': []})
    match = matcher(model)
    state = load('watch_state.json', {})
    for k, v in (('xi', {}), ('players', {}), ('seen', {}), ('alerted', {})):
        state.setdefault(k, v)
    old = load('watch.json', {}).get('events', {})
    today = NOW.date()
    cup_schedule(state, today)
    fpl_injuries(state, today)
    events = {}
    alerts = []
    days = range(-35 if bootstrap else -3, 5)
    for div, slug in SLUG.items():
        for d in days:
            day = (today + dt.timedelta(days=d)).strftime('%Y%m%d')
            js = get(f'{API}/{slug}/scoreboard?dates={day}')
            for e in (js or {}).get('events', []):
                eid = str(e['id'])
                comp = e['competitions'][0]
                status = e['status']['type']
                side = {x['homeAway']: x for x in comp['competitors']}
                if 'home' not in side or 'away' not in side:
                    continue
                if status.get('completed'):
                    learn(state, slug, eid, e['date'])
                if d < -3:
                    continue
                ko = dt.datetime.fromisoformat(e['date'].replace('Z', '+00:00'))
                ev = old.get(eid, {})
                teams = {}
                for h in ('home', 'away'):
                    t = side[h]['team']
                    teams[h] = {'id': str(t['id']), 'name': t['displayName'],
                                'fd': match(div, [t['displayName'], t.get('shortDisplayName', ''), t.get('name', ''), t.get('location', '')])}
                ev.update({'id': eid, 'div': div, 'ko': e['date'], 'home': teams['home'], 'away': teams['away'],
                           'state': status.get('state'), 'detail': status.get('shortDetail')})
                if status.get('state') != 'pre':
                    ev['score'] = [side['home'].get('score'), side['away'].get('score')]
                op, cur = odds_of(comp)
                if status.get('state') == 'pre':
                    if op and not ev.get('open'):
                        ev['open'] = op
                    if cur:
                        hist = ev.setdefault('hist', [])
                        row = [NOW.strftime('%Y-%m-%dT%H:%MZ'), cur['H'], cur['D'], cur['A'], cur.get('line'), cur.get('O'), cur.get('U')]
                        if not hist or hist[-1][1:] != row[1:]:
                            hist.append(row)
                            del hist[:-40]
                        ev['cur'] = cur
                        ev['close'] = cur   # last price seen before kickoff
                # lineups: from 2 hours before kickoff until the line-ups are in
                mins = (ko - NOW).total_seconds() / 60
                if status.get('state') == 'pre' and mins <= 120 and not ev.get('lineups'):
                    st = starters(get(f'{API}/{slug}/summary?event={eid}'))
                    if len(st) == 2:
                        ev['lineups'] = {}
                        for h in ('home', 'away'):
                            v = st.get(teams[h]['id'])
                            if v:
                                ev['lineups'][h] = {'xi': [p[1] for p in v['xi']], 'formation': v['formation'],
                                                    'vs': compare(state, teams[h]['id'], v['xi'])}
                        ev['lineupAt'] = NOW.strftime('%Y-%m-%dT%H:%MZ')
                        ev['lineupOdds'] = ev.get('cur')
                # rotation risk: a cup or European match within 4 days either side
                rot = {}
                for h in ('home', 'away'):
                    near = []
                    for when, comp_name in state.get('cups', {}).get(teams[h]['id'], []):
                        gap = (dt.datetime.fromisoformat(when.replace('Z', '+00:00')) - ko).total_seconds() / 86400
                        if 0.5 < gap <= 4 or -3.5 <= gap < -0.5:
                            near.append([comp_name, round(gap, 1)])
                    if near:
                        rot[h] = near
                ev['rotation'] = rot
                if div == 'E0':
                    ev['injuries'] = {h: [p for p in state.get('fpl', {}).get(teams[h]['fd'] or '', [])
                                          if (p['chance'] is None or p['chance'] <= 75) and p['share'] >= 0.5][:6]
                                      for h in ('home', 'away')}
                ev['flags'] = flags(ev)
                events[eid] = ev
                for f in ev['flags']:
                    key = f"{eid}:{f['kind']}"
                    if f.get('alert') and key not in state['alerted']:
                        state['alerted'][key] = today.isoformat()
                        alerts.append(f"{ev['home']['name']} v {ev['away']['name']} ({ko:%a %H:%M} UTC): {f['text']}")
    # keep only recent history in the state file
    cutoff = (today - dt.timedelta(days=60)).isoformat()
    state['seen'] = {k: v for k, v in state['seen'].items() if v >= cutoff}
    state['alerted'] = {k: v for k, v in state['alerted'].items() if v >= (today - dt.timedelta(days=14)).isoformat()}
    DATA.mkdir(exist_ok=True)
    (DATA / 'watch.json').write_text(json.dumps({'updated': NOW.strftime('%Y-%m-%dT%H:%MZ'), 'events': events}, separators=(',', ':')))
    (DATA / 'watch_state.json').write_text(json.dumps(state, separators=(',', ':')))
    if alerts:
        telegram('Match watcher\n\n' + '\n\n'.join(alerts[:15]))
    print(f"{len(events)} matches, {sum(1 for e in events.values() if e.get('lineups'))} with lineups, "
          f"{sum(len(e['flags']) for e in events.values())} flags, {len(state['xi'])} teams with XI history")


def flags(ev):
    out = []
    names = {'home': ev['home']['name'], 'away': ev['away']['name']}
    op, cur = fair3(ev.get('open')), fair3(ev.get('cur'))
    if op and cur and ev.get('state') == 'pre':
        for i, lab in enumerate(['home win', 'draw', 'away win']):
            d = cur[i] - op[i]
            if d >= 0.04:
                out.append({'kind': f'steam{i}', 'text': f"Price shortening on the {lab}: {op[i]:.0%} at open, {cur[i]:.0%} now.", 'alert': d >= 0.06})
    lu = ev.get('lineups') or {}
    for h in ('home', 'away'):
        vs = (lu.get(h) or {}).get('vs')
        if not vs:
            continue
        miss = vs['missing']
        if len(miss) >= 2 or vs['newKeeper']:
            txt = f"{names[h]} without {len(miss)} regular{'s' if len(miss) != 1 else ''}"
            if miss:
                txt += ': ' + ', '.join(m[0] for m in miss[:5])
            if vs['newKeeper']:
                txt += '. New goalkeeper'
            moved = None
            lo, cu = fair3(ev.get('lineupOdds')), fair3(ev.get('cur'))
            if lo and cu:
                moved = max(abs(a - b) for a, b in zip(lo, cu))
            since = (NOW - dt.datetime.fromisoformat(ev['lineupAt'].replace('Z', '+00:00'))).total_seconds() / 60 if ev.get('lineupAt') else 0
            if ev.get('state') == 'pre' and moved is not None:
                if moved >= 0.02:
                    txt += f'. Price has moved {moved:.0%} since the line-ups came out'
                elif since >= 15:
                    txt += f'. Price has not moved in the {since:.0f} min since the line-ups came out'
            out.append({'kind': f'lineup{h}', 'text': txt + '.', 'alert': len(miss) >= 3 or vs['newKeeper']})
    for h, near in (ev.get('rotation') or {}).items():
        c = ', '.join(f"{n} match {round(abs(g))} day{'s' if round(abs(g)) != 1 else ''} {'after' if g > 0 else 'before'}" for n, g in near)
        out.append({'kind': f'rot{h}', 'text': f"Rotation risk for {names[h]}: {c}.", 'alert': False})
    for h, ps in (ev.get('injuries') or {}).items():
        if ps:
            out.append({'kind': f'inj{h}', 'text': f"{names[h]} doubts: " + ', '.join(
                f"{p['name']} ({'out' if p['chance'] in (0, None) else str(p['chance']) + '%'})" for p in ps) + '.', 'alert': False})
    return out


if __name__ == '__main__':
    main()

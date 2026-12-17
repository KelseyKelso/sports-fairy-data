"""Sports Fairy data feed. Runs in GitHub Actions (open internet) and commits to data/ so the lab can read it
through raw.githubusercontent.com (the lab workspace cannot reach nba.com or espn.com directly).
Saves:
  data/injuries/latest.json          ESPN league-wide injury list (status, return notes, dates)
  data/injuries/YYYY-MM-DD/HHMM.json  history (who was listed before tip). Since Dec 17 2026: short rows, and only when something changed
                                      (the raw ESPN file is 1 MB for the NBA and several MB for the NFL, too big to keep every 15 minutes)
  data/official/latest.pdf + meta    newest NBA official injury report PDF (published every 15 min on game days)
  data/news/latest.json              ESPN NBA news headlines (trends: returns, minutes limits, lineup changes)
  data/scoreboard/latest.json        ESPN scoreboard for today's ET date from 4 AM on (before that, last night's games)
  data/nfl/{injuries,news,scoreboard}/latest.json   the same three for the NFL (injury designations, news, spreads)
  data/box/{nba,nfl}/YYYY-MM-DD.json  player box scores for every FINAL game of the last 3 days (ESPN summary boxscore), for grading
Read-only, public endpoints, one request each per run. No logins, no betting sites."""
import glob, json, os, time, datetime as dt, urllib.error, urllib.request
from zoneinfo import ZoneInfo
ET = ZoneInfo('America/New_York'); now = dt.datetime.now(ET)
UA = {'User-Agent': 'Mozilla/5.0 (sports-fairy-data research feed)'}
def fetch(url, timeout=30):
    for n in range(3):  # retry timeouts and server errors; a missing file (403/404) is an answer, not an error to retry
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r: return r.read()
        except urllib.error.HTTPError as e:
            if e.code < 500 or n == 2: raise
        except Exception:
            if n == 2: raise
        time.sleep(3 * (n + 1))
def save(path, data, mode='wb'):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, mode) as f: f.write(data)
def slim(raw):
    """One short row per listed player: enough to know who was listed, how, and when ESPN last changed it."""
    rows = []
    for t in json.loads(raw).get('injuries', []):
        for i in t.get('injuries', []):
            d = i.get('details') or {}
            rows.append([t.get('displayName'), (i.get('athlete') or {}).get('displayName'), i.get('status'), d.get('type'), d.get('returnDate'), i.get('date'), i.get('shortComment')])
    return json.dumps({'cols': ['team', 'player', 'status', 'type', 'return_date', 'updated', 'comment'], 'rows': rows}).encode()
def save_if_new(folder, name, data):
    old = sorted(glob.glob(f'{folder}/*.json'))
    if old and open(old[-1], 'rb').read() == data: return
    save(f'{folder}/{name}.json', data)
log = {'run_at': now.isoformat(), 'event': os.environ.get('GITHUB_EVENT_NAME', ''), 'watch_until': os.environ.get('WATCH_UNTIL', '')}
E = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/'
F = 'https://site.api.espn.com/apis/site/v2/sports/football/nfl/'
board = 'scoreboard' + (f'?dates={now:%Y%m%d}' if now.hour >= 4 else '')
for key, url, folder in [('injuries', E + 'injuries', 'injuries'), ('news', E + 'news?limit=50', 'news'), ('scoreboard', E + board, 'scoreboard'),
                         ('nfl_injuries', F + 'injuries', 'nfl/injuries'), ('nfl_news', F + 'news?limit=50', 'nfl/news'), ('nfl_scoreboard', F + 'scoreboard', 'nfl/scoreboard')]:
    try:
        raw = fetch(url); json.loads(raw)
        save(f'data/{folder}/latest.json', raw)
        if key in ('injuries', 'nfl_injuries'): save_if_new(f'data/{folder}/{now:%Y-%m-%d}', f'{now:%H%M}', slim(raw))
        log[key] = 'ok'
    except Exception as e: log[key] = f'error: {e}'
# official report: newest 15-minute slot that exists, looking back up to 3 hours
base = 'https://ak-static.cms.nba.com/referee/injury/Injury-Report_{d}_{t}.pdf'
slot = now.replace(minute=now.minute // 15 * 15, second=0, microsecond=0); found = None
for _ in range(13):
    url = base.format(d=slot.strftime('%Y-%m-%d'), t=slot.strftime('%I_%M%p'))
    try:
        pdf = fetch(url)
        if pdf[:4] == b'%PDF': found = (slot, url, pdf); break
    except Exception: pass
    slot -= dt.timedelta(minutes=15)
if found:
    s, url, pdf = found
    save('data/official/latest.pdf', pdf)
    save(f'data/official/{s:%Y-%m-%d}/{s:%H%M}.pdf', pdf)
    save('data/official/latest_meta.json', json.dumps({'slot': s.isoformat(), 'url': url}).encode())
    log['official'] = f'ok {s:%Y-%m-%d %I:%M %p}'
else: log['official'] = 'no report found in last 3h'
# box scores: last 3 ET dates, finished games only; a day is rewritten until all its games are final
for lg, base in (('nba', E), ('nfl', F)):
    for back in range(1, 4) if lg == 'nba' else range(0, 4):
        day = (now - dt.timedelta(days=back)).date(); path = f'data/box/{lg}/{day}.json'
        if os.path.exists(path):
            try:
                if json.load(open(path)).get('all_final'): continue
            except Exception: pass
        try:
            sb = json.loads(fetch(base + f'scoreboard?dates={day:%Y%m%d}'))
            games, all_final = [], True
            for ev in sb.get('events', []):
                if not ev.get('status', {}).get('type', {}).get('completed'): all_final = False; continue
                summ = json.loads(fetch(base + f'summary?event={ev["id"]}'))
                games.append({'id': ev['id'], 'name': ev.get('shortName'), 'boxscore': summ.get('boxscore', {})})
            if games:
                save(path, json.dumps({'date': str(day), 'all_final': all_final, 'games': games}).encode())
                log[f'box_{lg}_{day}'] = f'ok {len(games)} games'
        except Exception as e: log[f'box_{lg}_{day}'] = f'error: {e}'
save('data/last_run.json', json.dumps(log, indent=1).encode()); print(log)

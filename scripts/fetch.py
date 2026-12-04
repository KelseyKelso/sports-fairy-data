"""Sports Fairy data feed. Runs in GitHub Actions (open internet) and commits to data/ so the lab can read it
through raw.githubusercontent.com (the lab workspace cannot reach nba.com or espn.com directly).
Saves:
  data/injuries/latest.json          ESPN league-wide injury list (status, return notes, dates)
  data/injuries/YYYY-MM-DD/HHMM.json  every fetch, for history (who was listed before tip)
  data/official/latest.pdf + meta    newest NBA official injury report PDF (published every 15 min on game days)
  data/news/latest.json              ESPN NBA news headlines (trends: returns, minutes limits, lineup changes)
  data/scoreboard/latest.json        ESPN scoreboard (games, spreads/odds when listed, game status)
  data/nfl/{injuries,news,scoreboard}/latest.json   the same three for the NFL (injury designations, news, spreads)
  data/box/{nba,nfl}/YYYY-MM-DD.json  player box scores for every FINAL game of the last 3 days (ESPN summary boxscore), for grading
Read-only, public endpoints, one request each per run. No logins, no betting sites."""
import json, os, datetime as dt, urllib.request
from zoneinfo import ZoneInfo
ET = ZoneInfo('America/New_York'); now = dt.datetime.now(ET)
UA = {'User-Agent': 'Mozilla/5.0 (sports-fairy-data research feed)'}
def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r: return r.read()
def save(path, data, mode='wb'):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, mode) as f: f.write(data)
log = {'run_at': now.isoformat()}
E = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/'
F = 'https://site.api.espn.com/apis/site/v2/sports/football/nfl/'
for key, url, folder in [('injuries', E + 'injuries', 'injuries'), ('news', E + 'news?limit=50', 'news'), ('scoreboard', E + 'scoreboard', 'scoreboard'),
                         ('nfl_injuries', F + 'injuries', 'nfl/injuries'), ('nfl_news', F + 'news?limit=50', 'nfl/news'), ('nfl_scoreboard', F + 'scoreboard', 'nfl/scoreboard')]:
    try:
        raw = fetch(url); json.loads(raw)
        save(f'data/{folder}/latest.json', raw)
        if key in ('injuries', 'nfl_injuries'): save(f'data/{folder}/{now:%Y-%m-%d}/{now:%H%M}.json', raw)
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

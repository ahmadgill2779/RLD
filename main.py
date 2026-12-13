import os, sys, json, re, threading, time, smtplib, imaplib, email, datetime, ctypes
from email.message import EmailMessage
import email.header, email.utils, math, string
import requests, webview

BASE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, 'frozen', False) else __file__))
DATA_FILE = os.path.join(BASE, 'rld_data.json')
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36'}
TITLE = 'RLD Dispatch Sidekick Pro'
LOCK = threading.Lock()
today = datetime.date.today

# ---- Broker DB: names seeded; mc/email/min_days/rating are YOURS to fill (not verified) ----
NAMES = """TQL|C.H. Robinson|RXO|Uber Freight|Landstar|Coyote Logistics|Ryan Transportation|GlobalTranz|Schneider|Allen Lund|Arrive Logistics|Echo Global Logistics|J.B. Hunt|Knight-Swift|Pronto Logistics|All American Freight|Transportation Services of America|ADVIK INC|MIK Logistics|Warp|ArcBest|Panther|Lipsey Logistics|Logistic Dynamics|MoLo Solutions|Fifth Wheel Freight|DSV|Werner|Armstrong Transport|Flock Freight|Sureway|Buchanan Logistics|Mode Global|Edge Logistics|TA Services|NTG|Scotlynn|Trinity Logistics|Amazon Relay|Ruan|Ryder|Cowan|BNSF Logistics|PLS Logistics|Nolan Transportation|Hub Group|Forward Air|England Logistics|Beacon Transport|Transplace|Redwood Logistics|Sunteck|Worldwide Express|Unishippers|Freightquote|Roadrunner|Dupre Logistics|Kenco|Radiant Logistics|Priority1|Pilot Freight|Evans Delivery|Prime Inc|Heartland Express|Daseke|Penske Logistics|NFI|Estes|Saia|XPO|GXO|Kuehne+Nagel|DHL Supply Chain|Expeditors|CEVA|Transfix|Loadsmart|TForce Freight|Capstone Logistics|Zipline Logistics|Bay & Bay|Central Transport|Circle Logistics|Total Quality Logistics|Convoy|Emerge|Wise Systems|Sevenfold|Reliable Transportation|GlobalTrans|Bridge Logistics|Cargo Chief|Direct Freight|Tucker Company|Roehl|Covenant|USA Truck|Mercer|Veritas|Quality Carriers|Day & Ross|Estes Logistics""".split('|')
NAMES += ['AFS Logistics', 'Averitt Express', 'Axle Logistics', 'BlueGrace Logistics', 'Burris Logistics', 'Choptank Transport', 'Crowley Logistics', 'Dayton Freight', 'Express-1', 'FreightCenter',
 'Gulf Winds International', 'Jacobson Logistics', 'Logistics Plus', 'Magellan Transport Logistics', 'Mallory Alexander', 'Marten Transport', 'Matson Logistics', 'Old Dominion', 'Pegasus Logistics Group',
 'R+L Carriers', 'RJW Logistics', 'SEKO Logistics', 'Southeastern Freight Lines', 'Transportation Insight', 'ABF Freight', 'Hirschbach', 'CRST', 'Overdrive Logistics', 'Ryan Transportation Service',
 'All American Freight Brokers', 'Transportation Services of America', 'Shipwell', 'AFS', 'Americold', 'Lineage Logistics', 'Landstar Ranger', 'Landstar Express America', 'Schneider Freight Power',
 'CH Robinson Freight', 'Coyote Go', 'Uber Freight Brokerage', 'Echo Logistics', 'Arrive', 'GlobalTranz Enterprises', 'Worldwide Express Freight', 'Total Quality', 'Hub Group Brokerage', 'XPO Logistics Brokerage',
 'RXO Managed Transportation', 'Mode Transportation', 'Allen Lund Company', 'Sunteck Transport', 'Evans Network of Companies', 'Estes Logistics', 'FedEx Freight', 'UPS Supply Chain', 'Ceva Logistics',
 'Mercer Transportation', 'PAM Transport', 'Werner Logistics', 'Knight Logistics', 'Swift Logistics', 'US Xpress Brokerage', 'Celadon Logistics', 'Bay and Bay', 'Panther Premium Logistics',
 'Pilot Freight Services', 'Priority 1 Logistics', 'Ruan Transportation Management', 'Ryder Supply Chain', 'Penske Logistics Brokerage', 'NFI Industries', 'Kenco Logistics', 'Capstone Logistics Group']
NAMES = list(dict.fromkeys(NAMES))
BROKERS = [{'name': n, 'mc': '', 'min_days': 0, 'email': '', 'cs': '', 'dtp': '', 'rts': 'Verify in RTS Pro', 'phone': ''} for n in NAMES]

TRUCKS = [  # starter estimates, all editable in Settings (not live market rates)
 {'type': 'Cargo Van', 'len': 0, 'cap': 3000, 'rpm': 1.60, 'cost': 0.65, 'min_load': 150},
 {'type': 'Sprinter Van', 'len': 0, 'cap': 3500, 'rpm': 1.80, 'cost': 0.75, 'min_load': 175},
 {'type': 'Box Truck', 'len': 16, 'cap': 4500, 'rpm': 1.90, 'cost': 0.90, 'min_load': 200},
 {'type': 'Box Truck', 'len': 18, 'cap': 5500, 'rpm': 1.95, 'cost': 0.95, 'min_load': 225},
 {'type': 'Box Truck', 'len': 20, 'cap': 7000, 'rpm': 2.00, 'cost': 1.00, 'min_load': 250},
 {'type': 'Box Truck', 'len': 22, 'cap': 9000, 'rpm': 2.05, 'cost': 1.05, 'min_load': 275},
 {'type': 'Box Truck', 'len': 24, 'cap': 10000, 'rpm': 2.10, 'cost': 1.08, 'min_load': 300},
 {'type': 'Box Truck', 'len': 26, 'cap': 10000, 'rpm': 2.15, 'cost': 1.10, 'min_load': 300},
 {'type': 'Hotshot', 'len': 40, 'cap': 16500, 'rpm': 2.10, 'cost': 1.20, 'min_load': 300},
 {'type': 'Flatbed', 'len': 48, 'cap': 45000, 'rpm': 2.60, 'cost': 1.60, 'min_load': 400},
 {'type': 'Flatbed', 'len': 53, 'cap': 45000, 'rpm': 2.60, 'cost': 1.65, 'min_load': 400},
 {'type': 'Reefer', 'len': 53, 'cap': 43000, 'rpm': 2.70, 'cost': 1.85, 'min_load': 450},
 {'type': 'Dry Van', 'len': 53, 'cap': 45000, 'rpm': 2.25, 'cost': 1.55, 'min_load': 400}]
def tname(t): return f"{t['type']} {t['len']} ft" if t['len'] else t['type']
def tsig(t): return f"{t['len']} ft {t['type'].lower()}" if t['len'] else t['type'].lower()
def get_truck(name=None):
    name = name or carrier().get('truck') or 'Box Truck 26 ft'
    for t in D['trucks']:
        if tname(t) == name: return t
    return D['trucks'][0]

DEFAULT = {
 'active': 0,
 'carriers': [
  {'name': 'Gallo Elite Transport LLC', 'mc': '48640448', 'dot': '8018868', 'days': 25, 'asof': str(today()), 'use_eta': True, 'note': '', 'truck': 'Box Truck 26 ft'},
  {'name': 'Armaani Ventures Freight LLC', 'mc': '94490983', 'dot': '6598455', 'days': 116, 'asof': str(today()), 'use_eta': True, 'note': 'ALERT: Insurance suspension Dec 18 - renew before then', 'truck': 'Box Truck 26 ft'}],
 'signature': 'we can do this , got a {truck} empty in {city} {eta}\n{name} -DOT {dot}',
 'brokers': BROKERS, 'rejections': [], 'rates': {'stop_fee': 75}, 'ui': {'mode': 'h', 'side': 'b', 'w_h': 1280, 'w_v': 390}, 'trucks': TRUCKS, 'fmcsa_key': '',
 'smtp': {'host': 'smtp.gmail.com', 'port': 587, 'user': '', 'pass': '', 'cc': '', 'imap': 'imap.gmail.com'}}

def load():
    try:
        with open(DATA_FILE, encoding='utf-8') as f:
            d = json.load(f)
        for k, v in DEFAULT.items(): d.setdefault(k, v)
        return d
    except Exception:
        return json.loads(json.dumps(DEFAULT))
D = load()
def save():
    with LOCK:
        with open(DATA_FILE, 'w', encoding='utf-8') as f: json.dump(D, f, indent=1)

def digits(s): return re.sub(r'\D', '', s or '')
def carrier(): return D['carriers'][D['active']]
def age(c): return c['days'] + (today() - datetime.date.fromisoformat(c['asof'])).days

# ---- lookups ----
FREE = {'gmail.com', 'yahoo.com', 'outlook.com', 'hotmail.com', 'aol.com', 'icloud.com'}
NOISE = {'inc', 'llc', 'corp', 'corporation', 'co', 'company', 'ltd', 'the'}
def is_mc(q): return bool(re.fullmatch(r'[\sMCmc#.\-]*\d{5,8}\s*', q or ''))
def norm(t): return ' '.join(w for w in re.sub(r'[^a-z0-9 ]', ' ', (t or '').lower()).split() if w not in NOISE)

def find_broker(q):
    q = (q or '').strip()
    if not q: return None
    if '@' in q:
        ql = q.lower(); dom = ql.split('@')[-1]
        for b in D['brokers']:
            if b.get('email') and b['email'].lower() == ql: return b
        if dom not in FREE:
            for b in D['brokers']:
                if b.get('email') and b['email'].lower().split('@')[-1] == dom: return b
        return None
    if is_mc(q):
        d = digits(q); return next((b for b in D['brokers'] if digits(b.get('mc')) == d), None)
    n = norm(q)
    if not n: return None
    for b in D['brokers']:
        if norm(b['name']) == n: return b
    if len(n) >= 4:
        for b in D['brokers']:
            bn = norm(b['name'])
            if len(n) >= 8 and bn.startswith(n): return b     # truncated names like DAT shows them
            if len(bn) >= 3 and (re.search(r'\b' + re.escape(bn) + r'\b', n) or re.search(r'\b' + re.escape(n) + r'\b', bn)): return b
    return None

def fmcsa_site(mc):
    url = f'https://safer.fmcsa.dot.gov/query.asp?searchtype=ANY&query_type=queryCarrierSnapshot&query_param=MC_MX&query_string={mc}'
    try:
        r = requests.get(url, headers=UA, timeout=20)
        t = re.sub(r'\s+', ' ', re.sub(r'&nbsp;', ' ', re.sub(r'<[^>]+>', ' ', r.text)))
        def g(label, stop):
            m = re.search(label + r'\s*:?\s*(.*?)\s*(?:' + stop + ')', t, re.I); return m.group(1).strip() if m else ''
        legal = g('Legal Name', 'DBA Name'); dba = g('DBA Name', 'Physical Address')
        status = g('Operating Authority Status', r'\*Please Note|Out of Service|Operating Authority Status|MC/MX|Unit Type|$')[:60]
        phone = g('Phone', 'Mailing Address|Fax|DUNS|MCS-150|$')[:20]
        if not legal:
            if re.search('record not found|no records', t, re.I): return {'ok': False, 'err': 'MC not found on FMCSA'}
            return {'ok': False, 'err': f'HTTP {r.status_code}, could not read FMCSA page: {t[:100]}'}
        up = status.upper()
        return {'ok': True, 'legal': legal, 'dba': dba, 'status': status, 'phone': phone, 'active': 'AUTH' in up and 'NOT AUTH' not in up}
    except Exception as e:
        return {'ok': False, 'err': str(e)}

def fmcsa(mc):
    k = D.get('fmcsa_key', '').strip()
    if k:
        try:
            r = requests.get(f'https://mobile.fmcsa.dot.gov/qc/services/carriers/docket-number/{mc}', params={'webKey': k}, timeout=20)
            j = r.json(); c = j.get('content'); c = c[0] if isinstance(c, list) and c else (c or {}); c = c.get('carrier', c)
            if not c or not c.get('legalName'): raise ValueError('MC not found in FMCSA API')
            br, cm, al = c.get('brokerAuthorityStatus'), c.get('commonAuthorityStatus'), c.get('allowedToOperate')
            loc = ', '.join(x for x in (c.get('phyCity'), c.get('phyState')) if x)
            return {'ok': True, 'legal': c['legalName'], 'dba': c.get('dbaName') or '', 'phone': '', 'loc': loc,
                    'status': f'Broker {br or "-"} / Common {cm or "-"} / Allowed {al or "-"}',
                    'active': br == 'A' or cm == 'A' or al == 'Y', 'api': True}
        except Exception as e:
            f = fmcsa_site(mc); f['err'] = f"(API failed: {str(e)[:60]}) " + f.get('err', ''); return f
    return fmcsa_site(mc)

def pretty(n):
    n = string.capwords(n) if n.isupper() else n
    return re.sub(r'\b(Llc|Lp|Usa)\b', lambda m: m.group(1).upper(), n)

def lookup(q):
    b = find_broker(q); c = carrier(); mc = digits(c['mc']); ours = age(c); live = None
    out = {'rating': '', 'ours': ours}
    if is_mc(q) and not b:
        live = fmcsa(digits(q)); out['live'] = live
        if live['ok']:
            b = {'name': pretty(live['legal']), 'mc': digits(q), 'email': '', 'min_days': 0, 'cs': '', 'dtp': '', 'rts': 'Verify in RTS Pro', 'phone': live['phone']}
            D['brokers'].append(b); save()
            out['rating'] = f"FMCSA {live['status'] or '?'} — verify limit in RTS Pro"
        else: out['rating'] = 'FMCSA lookup failed: ' + live.get('err', '')[:90]
    out['broker'] = b
    if b and not out['rating']:
        out['rating'] = (f"{b['cs']} CS / {b['dtp']} DTP — " if b.get('cs') else '') + (b.get('rts') or 'Verify in RTS Pro')
    rejected = b and any(r['carrier'] == mc and (r['broker'] == b['name'] or (r.get('mc') and r['mc'] == digits(b.get('mc')))) for r in D['rejections'])
    mind = int(b.get('min_days') or 0) if b else 0
    if rejected: v, t = 'NO', 'NO — WILL NOT WORK WITH THIS MC (rejection logged)'
    elif live and live['ok'] and not live['active']: v, t = 'NO', 'NO — broker authority not active'
    elif b and mind:
        v, t = ('YES', f'YES — WORKS WITH OUR MC · needs {mind}d, we have {ours}d') if ours >= mind else ('NO', f'NO — needs {mind}+ days authority · we have {ours}d')
    elif b: v, t = 'MAYBE', f'MAYBE — min MC age not saved (we have {ours}d) · call/email for override'
    elif live: v, t = 'MAYBE', 'MAYBE — could not look this MC up online'
    else: v, t = 'MAYBE', 'NOT IN YOUR LIST — type its MC for a live lookup, or Save broker'
    out.update(verdict=v, text=t)
    return out

def load_check(p):
    t = get_truck(p.get('truck')); fee = float(D['rates'].get('stop_fee', 75))
    rate = float(p['rate']); mi = max(float(p['miles']), 1); dh = float(p.get('dh') or 0); tot = mi + dh
    stops = max(int(p.get('stops') or 2), 2); extra = stops - 2; wt = float(p.get('weight') or 0)
    base = max(t['min_load'], t['rpm'] * mi + t['cost'] * dh) + fee * extra; adj = 0; why = []; warn = []
    if extra: why.append(f'{extra} extra stop{"s" if extra > 1 else ""} (+${round(fee * extra)})')
    if p['mkt'] == 2: adj += .15; why.append('Dead-zone destination (+15%): you will probably deadhead out')
    elif p['mkt'] == 0: adj -= .05; why.append('Strong reload market (-5%): easy to find a load out')
    if p['wx'] == 2: adj += .15; why.append('Severe weather on route (+15%): slower, riskier trip')
    elif p['wx'] == 1: adj += .05; why.append('Weather caution on route (+5%)')
    over = False
    if wt:
        ratio = wt / t['cap']
        if ratio > 1: over = True; warn.append(f"Weight {wt:,.0f} lbs is OVER this truck's {t['cap']:,} lb limit")
        elif ratio > .85: adj += .08; why.append('Heavy for this truck (+8%)')
        elif ratio > .6: adj += .04; why.append('Fairly heavy for this truck (+4%)')
    fair = base * (1 + adj); walk = max(fair * .9, t['cost'] * tot * 1.15); profit = rate - t['cost'] * tot
    v = 'BAD' if (over or profit <= 0 or rate < walk) else ('GOOD' if rate >= fair else 'FAIR')
    ask = int(math.ceil(fair / 5.0) * 5)
    if v == 'GOOD' and p['mkt'] == 2: warn.append('Pays well, but the destination is a dead zone: line up a reload before you accept.')
    if p['wx'] == 2: warn.append('Severe weather: confirm the delivery window with the broker.')
    label = {'GOOD': 'GOOD LOAD — worth taking', 'FAIR': f'FAIR LOAD — counter at ${ask}', 'BAD': f'BAD LOAD — pass or push for ${ask}+'}[v]
    if over: label = 'BAD LOAD — over this truck\'s weight limit'
    return {'v': v, 'label': label, 'truck': tname(t), 'rate': round(rate), 'rpm_loaded': round(rate / mi, 2), 'rpm_all': round(rate / tot, 2), 'fair': round(fair),
            'walk': round(walk), 'ask': ask, 'profit': round(profit), 'why': why, 'warn': warn, 'miles': round(mi), 'dh': round(dh), 'stops': stops, 'target': t['rpm']}

NOMI = {'User-Agent': 'RLD-Dispatch-Sidekick/1.0 (dispatch desktop app)', 'Accept': 'application/json'}
def jget(url, **kw):
    r = requests.get(url, timeout=25, **kw)
    try: return r.json()
    except Exception: raise ValueError(f'{url.split("/")[2]} sent a bad reply (HTTP {r.status_code}) - try again in a minute')

def geocode(p):
    err = ''
    try:      # 1) Nominatim (needs an app-style User-Agent, not a browser one)
        r = jget('https://nominatim.openstreetmap.org/search', params={'q': p, 'format': 'json', 'limit': 1}, headers=NOMI)
        if r: return float(r[0]['lat']), float(r[0]['lon']), r[0]['display_name']
    except Exception as e: err = str(e)
    try:      # 2) Photon backup
        f = jget('https://photon.komoot.io/api/', params={'q': p, 'limit': 1}, headers=NOMI)['features']
        if f:
            lo, la = f[0]['geometry']['coordinates']; pr = f[0]['properties']
            return la, lo, ', '.join(str(pr.get(k)) for k in ('name', 'state', 'country') if pr.get(k))
    except Exception as e: err = err or str(e)
    raise ValueError(f'Cannot find "{p}" ({err or "no match"}). Try "City, ST"')

def osrm(pts):
    s = ';'.join(f'{lo},{la}' for la, lo in pts)
    r = jget(f'https://router.project-osrm.org/route/v1/driving/{s}', params={'overview': 'full', 'geometries': 'geojson'}, headers=NOMI)['routes'][0]
    return r['distance'] / 1609.34, r['duration'] / 60, [[y, x] for x, y in r['geometry']['coordinates']]

def fmt_eta(mins):
    h, m = divmod(int(round(mins)), 60)
    return (f'{h} hr{"s" if h != 1 else ""} ' if h else '') + f'{m} mins ETA'

WXN = {56: 'freezing drizzle', 57: 'freezing rain', 66: 'freezing rain', 67: 'freezing rain', 71: 'snow', 73: 'snow', 75: 'heavy snow', 77: 'snow grains',
       85: 'snow showers', 86: 'heavy snow showers', 95: 'thunderstorms', 96: 'thunderstorms with hail', 99: 'severe thunderstorms with hail'}
WINTER = {56, 57, 66, 67, 71, 73, 75, 77, 85, 86}
WXL = ['GOOD ROUTE (Clear)', 'CAUTION (Winter Advisory)', 'BAD ROUTE (Severe Winter Weather)']
WXA = ['No weather problems expected along the route for the next 48 hours.',
       'Check road conditions (511) before dispatch and allow extra transit time.',
       'Dangerous for a 26ft box truck. Consider delaying, rerouting, or passing on this load, and confirm the delivery window with the broker.']
def weather(line):
    n = len(line); idx = [0, (n - 1) // 4, (n - 1) // 2, 3 * (n - 1) // 4, n - 1]
    labels = ['the pickup', 'a quarter of the way', 'the midpoint', 'three quarters of the way', 'the destination']
    pts = [line[k] for k in idx]
    j = jget('https://api.open-meteo.com/v1/forecast', params={'latitude': ','.join(str(p[0]) for p in pts), 'longitude': ','.join(str(p[1]) for p in pts),
             'daily': 'weathercode,windgusts_10m_max,temperature_2m_min', 'forecast_days': 2, 'wind_speed_unit': 'mph', 'temperature_unit': 'fahrenheit'})
    if isinstance(j, dict): j = [j]
    worst, ev = 0, {}
    def add(kind, day, lab, val=0): e = ev.setdefault((kind, day), {'labs': [], 'val': 0}); e['labs'].append(lab); e['val'] = max(e['val'], val)
    for lab, loc in zip(labels, j):
        d = loc['daily']
        for k, day in enumerate(('today', 'tomorrow')):
            c, g, t = d['weathercode'][k], d['windgusts_10m_max'][k], d['temperature_2m_min'][k]
            if c in WINTER: worst = 2; add(WXN[c].capitalize(), day, lab)
            elif c in WXN: worst = max(worst, 1); add(WXN[c].capitalize(), day, lab)
            if g and g >= 45: worst = max(worst, 2 if g >= 55 else 1); add('Wind gusts up to {v} mph', day, lab, round(g))
            if t is not None and t <= 10: worst = max(worst, 1); add('Very cold (as low as {v}F)', day, lab, round(t))
    det = []
    for (kind, day), e in ev.items():
        n = len(e['labs']); where = 'along most of the route' if n >= 4 else 'near ' + ' and '.join(e['labs'])
        det.append(f"{kind.format(v=e['val'])} {where} ({day})")
    det = det[:6]
    return WXL[worst], worst, det, WXA[worst]

DEAD = ['Montana', 'Wyoming', 'North Dakota', 'South Dakota', 'New Mexico', 'Idaho', 'Maine', 'Vermont', 'West Virginia', 'Mississippi', 'Alaska']
STRONG = ['Georgia', 'Texas', 'Illinois', 'Pennsylvania', 'New Jersey', 'Tennessee', 'Ohio', 'California', 'Florida', 'North Carolina', 'Indiana']
def market(addr):   # region-based estimate only, not live load-board data
    if any(x in addr for x in DEAD):
        return 'BAD MARKET (Dead Zone / Low Outbound Rates)', 2, 'Few outbound loads and low rates out of the destination, so expect a long empty trip to your next pickup. Ask for a higher rate or a backhaul before accepting. (Regional estimate - confirm on DAT.)'
    if any(x in addr for x in STRONG):
        return 'GOOD MARKET (Strong Reloads)', 0, 'Strong outbound freight demand at the destination: easy reloads and better rates. A good load to take. (Regional estimate - confirm on DAT.)'
    return 'FAIR MARKET (Verify on DAT)', 1, 'No clear signal for this destination. Check outbound rates on DAT before accepting.'

def route(p):
    stops = [x.strip() for x in p['stops'].splitlines() if x.strip()]
    if len(stops) < 2: return {'err': 'Type the route in Subject like: City, ST to City, ST'}
    pts, names = [], []
    for x in stops:
        la, lo, nm = geocode(x); pts.append((la, lo)); names.append(nm); time.sleep(1.1)
    mi, mn, line = osrm(pts)
    out = {'miles': round(mi), 'time': fmt_eta(mn).replace(' ETA', ''), 'line': line, 'pts': pts, 'stops': stops, 'places': [n[:60] for n in names],
           'gmaps': 'https://www.google.com/maps/dir/' + '/'.join(requests.utils.quote(x) for x in stops)}
    try: out['wx'] = weather(line)
    except Exception as e: out['wx'] = ('Weather unavailable', 1, [str(e)[:80]], 'Check the forecast manually.')
    out['mkt'] = market(names[-1])
    truck, pick = p.get('truck', '').strip(), stops[0]
    if truck:
        if truck.split(',')[0].strip().lower() == pick.split(',')[0].strip().lower(): out['eta'] = '30 mins ETA'; out['dh'] = 0
        else:
            try:
                a = geocode(truck); time.sleep(1.1)
                dm, dn, _ = osrm([(a[0], a[1]), pts[0]]); out['eta'] = fmt_eta(dn); out['dh'] = round(dm)
            except Exception as e: out['eta'] = ''; out['dh_err'] = str(e)[:80]
    return out

def build_sig(city, eta):
    c = carrier()
    sg = D['signature']
    if '{truck}' not in sg: sg = sg.replace('26 ft box truck', '{truck}')
    s = sg.replace('{truck}', tsig(get_truck())).replace('{city}', city).replace('{name}', c['name']).replace('{dot}', c['dot'])
    s = s.replace('{eta}', eta if (c['use_eta'] and eta) else '')
    return re.sub(r'[ ]+\n', '\n', s.replace('  ', ' '))

def send(p):
    s = D['smtp']
    if not (s['user'] and s['pass']): return {'err': 'Set SMTP user/password in Settings first'}
    m = EmailMessage(); m['From'] = s['user']; m['To'] = p['to']
    if s['cc']: m['Cc'] = s['cc']
    m['Subject'] = f"{p['subject']} {('Ref ' + p['ref']) if p['ref'] else ''}".strip()
    m.set_content(build_sig(p['city'], p['eta']))
    ssl465 = int(s['port']) == 465
    with (smtplib.SMTP_SSL if ssl465 else smtplib.SMTP)(s['host'], int(s['port']), timeout=30) as sm:
        if not ssl465: sm.starttls()
        sm.login(s['user'], s['pass'])
        sm.send_message(m, to_addrs=[p['to']] + ([s['cc']] if s['cc'] else []))
    D.setdefault('sent', []).append({'to': p['to'], 'subject': m['Subject'], 'ref': p['ref']}); D['sent'] = D['sent'][-300:]; save()
    try:
        if p.get('bname') or p.get('bmc'): api.save_front({'name': p.get('bname'), 'mc': p.get('bmc'), 'email': p['to']})
    except Exception: pass
    return {'ok': True}

PHR = ['will not work with this mc', 'new authority', 'do not meet requirements', "don't meet requirements", 'not able to work with', 'cannot work with your']
def body_of(msg):
    b = ''
    for part in msg.walk():
        if part.get_content_type() == 'text/plain':
            b += part.get_payload(decode=True).decode(errors='ignore')
    return b

def check_replies():
    s = D['smtp']
    if not (s['user'] and s['pass']): return {'err': 'Set credentials in Settings'}
    M = imaplib.IMAP4_SSL(s['imap']); M.login(s['user'], s['pass']); M.select('INBOX', readonly=True)
    _, ids = M.search(None, '(SINCE "%s")' % (today() - datetime.timedelta(days=7)).strftime('%d-%b-%Y'))
    seen = D.setdefault('seen', []); new = []; mc = digits(carrier()['mc']); sent = D.get('sent', [])
    for i in ids[0].split()[-100:]:
        _, md = M.fetch(i, '(BODY.PEEK[])')
        msg = email.message_from_bytes(md[0][1]); mid = msg['Message-ID'] or i.decode()
        if mid in seen: continue
        seen.append(mid)
        frm = email.utils.parseaddr(msg['From'])[1].lower(); dom = frm.split('@')[-1]
        subj = str(email.header.make_header(email.header.decode_header(msg['Subject'] or '')))
        def is_mine(x):
            t = x['to'].lower()
            return (t == frm) if dom in FREE else (t.split('@')[-1] == dom) or (x['ref'] and x['ref'].lower() in subj.lower())
        if not any(is_mine(x) for x in sent): continue   # only replies to emails we sent
        body = body_of(msg); bad = any(p in body.lower() for p in PHR)
        b = find_broker(frm) or next((x for x in D['brokers'] if x['email'] and x['email'].lower().split('@')[-1] == dom and dom not in FREE), None)
        name = b['name'] if b else frm
        if bad and not any(r['broker'] == name and r['carrier'] == mc for r in D['rejections']):
            D['rejections'].append({'broker': name, 'mc': digits(b['mc']) if b else '', 'carrier': mc, 'how': 'email'})
        new.append({'from': frm, 'broker': name, 'subject': subj, 'snippet': re.sub(r'\s+', ' ', body)[:220], 'rejected': bad, 'time': datetime.datetime.now().strftime('%b %d %H:%M')})
    M.logout()
    D['seen'] = seen[-500:]; D['replies'] = (D.get('replies', []) + new)[-50:]; save()
    return {'new': new}

def inbox_loop():     # background auto-check every 60s
    while True:
        time.sleep(60)
        try:
            if D.get('auto_scan', True) and D['smtp']['user'] and D['smtp']['pass']:
                r = check_replies()
                if r.get('new'):
                    try:
                        import winsound; winsound.MessageBeep()
                    except Exception: pass
                    window.evaluate_js(f'onJob("scan",{json.dumps(r)})')
        except Exception: pass

class Api:
    def __init__(self): self.user_min = False; self.click_until = 0
    def state(self):
        c = carrier(); return {'carriers': [x['name'] for x in D['carriers']], 'active': D['active'], 'c': dict(c, age=age(c)), 'smtp': D['smtp'], 'sig': D['signature'], 'auto': D.get('auto_scan', True), 'rates': D['rates'], 'gkey': D.get('gkey', ''), 'fmcsa': D.get('fmcsa_key', ''),
                'ui': D['ui'], 'trucks': D['trucks'], 'tnames': [tname(t) for t in D['trucks']], 'truck': tname(get_truck())}
    def run(self, job, p):   # every network job runs on a background thread; UI never blocks
        def w():
            try:
                r = {'lookup': lambda: lookup(p['q']), 'route': lambda: route(p), 'send': lambda: send(p), 'scan': check_replies}[job]()
            except Exception as e: r = {'err': str(e)}
            window.evaluate_js(f'onJob({json.dumps(job)},{json.dumps(r, default=str)})')
        threading.Thread(target=w, daemon=True).start(); return True
    def save_front(self, p):
        mc = digits(p.get('mc')); name = (p.get('name') or '').strip()
        b = next((x for x in D['brokers'] if (mc and digits(x.get('mc')) == mc) or (name and norm(x['name']) == norm(name))), None)
        if b is None:
            b = {'name': name or 'MC ' + mc, 'mc': '', 'min_days': 0, 'email': '', 'cs': '', 'dtp': '', 'rts': 'Verify in RTS Pro', 'phone': ''}; D['brokers'].append(b)
        if mc: b['mc'] = mc
        if p.get('email'): b['email'] = p['email'].strip()
        if str(p.get('min_days') or '').isdigit(): b['min_days'] = int(p['min_days'])
        if p.get('phone'): b['phone'] = p['phone'].strip()
        save(); return b
    def set_gkey(self, k): D['gkey'] = (k or '').strip(); save(); return True
    def set_fmcsa(self, k): D['fmcsa_key'] = (k or '').strip(); save(); return True
    def set_truck(self, name): carrier()['truck'] = name; save(); return self.state()
    def save_truck(self, old, t):
        rec = {'type': (t['type'] or 'Truck').strip(), 'len': int(float(t.get('len') or 0)), 'cap': int(float(t['cap'])), 'rpm': float(t['rpm']), 'cost': float(t['cost']), 'min_load': int(float(t['min_load']))}
        i = next((k for k, x in enumerate(D['trucks']) if tname(x) == old), None)
        if i is None: D['trucks'].append(rec)
        else: D['trucks'][i] = rec
        D['rates']['stop_fee'] = float(t.get('stop_fee') or D['rates'].get('stop_fee', 75))
        for c in D['carriers']:
            if c.get('truck') == old: c['truck'] = tname(rec)
        save(); return self.state()
    def delete_truck(self, name):
        if len(D['trucks']) > 1: D['trucks'] = [x for x in D['trucks'] if tname(x) != name]
        save(); return self.state()
    def lc(self, p): return load_check(p)
    def save_rates(self, r):
        D['rates'] = {'rpm': float(r['rpm']), 'cost': float(r['cost']), 'min_load': float(r['min_load'])}; save(); return True
    def fit(self, h, mode):      # fit height to content; keep the width you dragged it to; stay on screen
        u = ctypes.windll.user32; sw, sh = u.GetSystemMetrics(0), u.GetSystemMetrics(1)
        ui = D['ui']; key = 'w_h' if mode == 'h' else 'w_v'
        w = int(min(max(getattr(window, 'width', None) or ui[key], 280), sw))
        if abs(w - ui[key]) > 6: ui[key] = w; save()
        hh = int(min(max(h + 48, 170), sh - 70))
        ox, oy, oh = window.x, window.y, window.height
        y = oy + oh - hh if mode == 'h' and oy + oh >= sh - 120 else oy      # bar stays glued to the bottom
        y = max(0, min(y, sh - hh - 48)); x = max(0, min(ox, sw - w))
        window.resize(w, hh); window.move(x, y)
        return True
    def next_layout(self):       # cycle: bottom bar -> left sidebar -> right sidebar
        seq = [('h', 'b'), ('v', 'l'), ('v', 'r')]; ui = D['ui']; cur = (ui['mode'], ui['side'])
        ui['mode'], ui['side'] = seq[(seq.index(cur) + 1) % 3 if cur in seq else 0]; save()
        u = ctypes.windll.user32; sw, sh = u.GetSystemMetrics(0), u.GetSystemMetrics(1)
        w = ui['w_h' if ui['mode'] == 'h' else 'w_v']; window.resize(w, 400)
        window.move((sw - w) // 2 if ui['mode'] == 'h' else (0 if ui['side'] == 'l' else sw - w), sh - 460 if ui['mode'] == 'h' else 0)
        return {'mode': ui['mode'], 'label': {'b': 'Bottom bar', 'l': 'Left side', 'r': 'Right side'}[ui['side']]}
    def replies(self): return D.get('replies', [])
    def clear_replies(self): D['replies'] = []; save(); return True
    def set_auto(self, v): D['auto_scan'] = bool(v); save(); return True
    def set_carrier(self, i): D['active'] = int(i); save(); return self.state()
    def add_carrier(self, name, mc, dot, days, note):
        D['carriers'].append({'name': name, 'mc': mc, 'dot': dot, 'days': int(days or 0), 'asof': str(today()), 'use_eta': True, 'note': note, 'truck': 'Box Truck 26 ft'}); D['active'] = len(D['carriers']) - 1; save(); return self.state()
    def set_eta_flag(self, v): carrier()['use_eta'] = bool(v); save(); return True
    def save_settings(self, smtp, sig): D['smtp'].update(smtp); D['signature'] = sig; save(); return True
    def log_reject(self, name, mc):
        b = find_broker(name or mc); D['rejections'].append({'broker': b['name'] if b else name, 'mc': digits(mc) or (digits(b['mc']) if b else ''), 'carrier': digits(carrier()['mc']), 'how': 'manual'}); save(); return True
    def save_broker(self, name, mc, email_, days, cs, dtp, rts):
        b = find_broker(name) or {'name': name}
        if b not in D['brokers']: D['brokers'].append(b)
        b.update(mc=mc, email=email_, min_days=int(days or 0), cs=cs, dtp=dtp, rts=rts or 'Verify in RTS Pro'); save(); return True
    def import_brokers(self, text):
        added = updated = 0
        for line in (text or '').splitlines():
            if not line.strip(): continue
            c = [x.strip() for x in (line.split('\t') if '\t' in line else line.split(','))] + [''] * 8
            if c[0].lower() in ('name', 'broker', 'broker name'): continue
            name, mc, em, md, cs, dtp, rts, ph = c[:8]
            b = next((x for x in D['brokers'] if (digits(mc) and digits(x['mc']) == digits(mc)) or x['name'].lower() == name.lower()), None)
            if b is None:
                b = {'name': name, 'mc': '', 'min_days': 0, 'email': '', 'cs': '', 'dtp': '', 'rts': 'Verify in RTS Pro', 'phone': ''}; D['brokers'].append(b); added += 1
            else: updated += 1
            for k, v in (('mc', mc), ('email', em), ('cs', cs), ('dtp', dtp), ('rts', rts), ('phone', ph)):
                if v: b[k] = v
            if md.isdigit(): b['min_days'] = int(md)
            if name: b['name'] = name
        save(); return {'added': added, 'updated': updated}
    def signature(self, city, eta): return build_sig(city, eta)
    def gmaps(self, url): webview.create_window('Google Maps', url, width=1100, height=800, on_top=True); return True
    def minimize(self): self.user_min = True; window.minimize(); return True

api = Api()

def hwnd(): return ctypes.windll.user32.FindWindowW(None, TITLE)
def guard():
    # Always on top. A minimize is allowed ONLY when you click the window's own title-bar buttons;
    # any other minimize (Win+D, another app, etc.) is undone instantly.
    from ctypes import wintypes
    u = ctypes.windll.user32; tick = 0
    while True:
        try:
            h = hwnd()
            if h:
                if u.GetAsyncKeyState(0x01) & 0x8000:      # left mouse button down
                    pt = wintypes.POINT(); rc = wintypes.RECT()
                    u.GetCursorPos(ctypes.byref(pt)); u.GetWindowRect(h, ctypes.byref(rc))
                    if rc.top - 10 <= pt.y <= rc.top + 60 and rc.right - 230 <= pt.x <= rc.right + 10:
                        api.click_until = time.time() + 1.0   # clicked the top-right title-bar buttons
                if u.IsIconic(h):
                    if time.time() < api.click_until: api.user_min = True
                    if not api.user_min: u.ShowWindow(h, 9)  # unintended minimize -> restore
                else:
                    api.user_min = False
                    if tick % 8 == 0: u.SetWindowPos(h, -1, 0, 0, 0, 0, 0x0013)
        except Exception: pass
        tick += 1; time.sleep(0.05)

HTML = r"""<!doctype html><html><head><meta charset=utf-8>
<link rel=stylesheet href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<style>
:root{--bg:#0a0f1e;--card:rgba(255,255,255,.045);--bd:rgba(255,255,255,.1);--tx:#e9eefc;--mu:#8b97b5}
*{box-sizing:border-box}html,body{margin:0}
body{font:13px/1.45 "Segoe UI Variable","Segoe UI",system-ui,sans-serif;color:var(--tx);min-height:100vh;
 background:radial-gradient(900px 420px at 6% -8%,#1c2b63 0,transparent 60%),radial-gradient(700px 380px at 100% 0,#3b1d6e66 0,transparent 55%),var(--bg)}
#app{padding:10px;display:flex;flex-direction:column;gap:8px}
.card{background:var(--card);border:1px solid var(--bd);border-radius:14px;padding:10px}
.top,.pills,.acts,.tb{display:flex;flex-wrap:wrap;gap:6px;align-items:center}.sp{flex:1}.mu{color:var(--mu)}
.logo{font-weight:800;font-size:15px;background:linear-gradient(90deg,#8fb1ff,#c8a9ff);-webkit-background-clip:text;color:transparent}
select,input,textarea{background:rgba(0,0,0,.28);color:#fff;border:1px solid var(--bd);border-radius:9px;padding:7px 9px;font:inherit;min-width:0;width:100%}
select{width:auto;max-width:230px}input:focus,textarea:focus,select:focus{outline:2px solid #5b8cff66;border-color:#5b8cff}
label{display:flex;flex-direction:column;gap:3px;font-size:10px;text-transform:uppercase;letter-spacing:.5px;color:var(--mu)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px}.wide{grid-column:span 2}
button{border:0;border-radius:10px;padding:8px 13px;color:#fff;font:inherit;font-weight:650;cursor:pointer;background:linear-gradient(135deg,#4f7cff,#7b5cff);transition:.15s}
button:hover{filter:brightness(1.15);transform:translateY(-1px)}
button.g{background:linear-gradient(135deg,#15a34a,#22c55e)}button.r{background:linear-gradient(135deg,#dc2626,#f43f5e)}
button.x{background:rgba(255,255,255,.08);border:1px solid var(--bd)}
.pill{display:inline-flex;align-items:center;padding:6px 12px;border-radius:999px;font-weight:650;font-size:12px;border:1px solid transparent}
.pill.big{font-size:13px;padding:8px 14px}
.YES{background:rgba(34,197,94,.16);border-color:rgba(34,197,94,.55);color:#86f0aa}
.MAYBE{background:rgba(245,158,11,.16);border-color:rgba(245,158,11,.55);color:#fcd34d}
.NO{background:rgba(239,68,68,.16);border-color:rgba(239,68,68,.55);color:#fca5a5}
.NA{background:rgba(255,255,255,.07);border-color:var(--bd);color:var(--mu)}
.panel{display:none}.panel.open{display:block}#reps.open{max-height:220px;overflow:auto}
#gmap{height:340px;border-radius:12px;margin-top:8px;background:#121a33;overflow:hidden;display:none}#map{height:340px;border-radius:12px;margin-top:8px;background:#121a33;overflow:hidden}.ph{padding:30px;text-align:center;color:var(--mu)}
h4{margin:10px 0 6px;font-size:12px;color:#aebcf0;text-transform:uppercase;letter-spacing:.6px}
textarea{height:70px;resize:vertical}
#alert{color:#fbbf24;font-weight:600}
.v #app{padding:7px;gap:6px}.v .grid{grid-template-columns:1fr 1fr}.v .logo{display:none}.v .tb{width:100%}.v .tb button{flex:1;padding:7px 4px;font-size:12px}
.v .pill{font-size:11px;padding:5px 9px}.v .pill.big{font-size:12px}.v select{max-width:100%;width:100%}.v #map,.v #gmap{height:230px}@media(max-width:340px){.v .grid{grid-template-columns:1fr}.v .wide{grid-column:span 1}.v .tb button{padding:6px 2px;font-size:11px}}.v .acts button{flex:1}
</style></head><body class=h><div id=app>
 <div class=top><span class=logo>RLD · Dispatch Sidekick</span><select id=car onchange=swc()></select><span id=cinfo class=mu></span><span class=sp></span>
  <div class=tb><button class=x id=repbtn onclick="tg('reps')">📩 0</button><button class=x onclick="gm()">🗺 Google</button><button class=x onclick="tg('drawer')">📍 Map</button><button class=x onclick="tg('set')">⚙ Settings</button><button class=x id=lay onclick="ori()">⇄ Layout</button></div></div>
 <div class=pills><span id=verdict class="pill big NA">Enter broker / MC</span><span id=rating class="pill NA">⭐ Rating</span><span id=dist class="pill NA">📏 Distance</span><span id=wx class="pill NA">🌦 Weather</span><span id=mkt class="pill NA">📊 Market</span><span id=lcp class="pill NA">💰 Load check</span></div>
 <div id=alert></div>
 <div class=card>
  <div class=grid>
   <label>Ref / Load #<input id=ref></label>
   <label class=wide>Subject (route)<input id=subj onchange=autoRt() placeholder="Miami, FL to Atlanta, GA"></label>
   <label class=wide>Broker · name / MC / email<input id=bq oninput=dlook()></label>
   <label class=wide>Broker email (To)<input id=to></label>
   <label>My location<input id=truck placeholder="Miami, FL" onchange=autoRt()></label>
   <label>Empty city<input id=city></label><label>ETA<input id=eta></label>
   <label>Offered rate $<input id=rate type=number onchange=doLC()></label>
   <label>Truck<select id=trk onchange=chTruck()></select></label><label>Weight (lbs)<input id=wt type=number onchange=doLC()></label>
   <label>Min MC age (days)<input id=md type=number></label><label>Broker phone<input id=ph></label></div>
  <div class=acts style="margin-top:9px"><button class=g onclick=snd()>✉ SEND SILENT EMAIL</button><button onclick=callb()>📞 Call</button><button class=x onclick=sv()>💾 Save broker</button><button class=r onclick=rej()>＋ Log reject</button><span id=msg class=mu></span></div></div>
 <div id=detail class=card style="display:none;line-height:1.7"></div>
 <div id=lcout class=card style="display:none;line-height:1.7"></div>
 <div id=reps class="card panel"></div>
 <div id=drawer class="card panel"><textarea id=stops placeholder="One stop per line (pickup first, then drops)"></textarea>
  <div class=acts style="margin-top:6px"><button onclick=rt()>Calculate route</button><button class=x onclick=gm()>Open multi-stop in Google Maps</button><span id=rinfo class=mu></span></div>
  <div class=acts style="margin-top:6px"><button class=x onclick="setMap('g')">🌐 Google map</button><button class=x onclick="setMap('o')">🗺 Route map</button></div>
  <div id=gmap></div><div id=map><div class=ph>🗺 The map appears here after the route is calculated.</div></div></div>
 <div id=set class="card panel">
  <h4>Email (SMTP / IMAP)</h4><div class=grid><label>Host<input id=sh></label><label>Port<input id=sp></label><label>User (full Gmail)<input id=su></label><label>App password<input id=sw type=password></label><label>Owner CC<input id=sc></label><label>IMAP host<input id=si></label></div>
  <h4>API keys</h4><div class=grid><label class=wide>FMCSA WebKey (broker / MC authority check)<input id=fk></label><label class=wide>Google Maps API key (Maps Embed API)<input id=gk></label></div>
  <h4>Signature</h4><textarea id=sg></textarea>
  <div class=acts style="margin-top:6px"><label style="flex-direction:row;gap:6px;text-transform:none;font-size:12px"><input type=checkbox id=useeta style="width:auto" onchange="A().set_eta_flag(this.checked)"> Include ETA for this carrier</label>
   <label style="flex-direction:row;gap:6px;text-transform:none;font-size:12px"><input type=checkbox id=auto style="width:auto" onchange="A().set_auto(this.checked)"> Auto-check inbox every minute</label></div>
  <div class=acts style="margin-top:6px"><button onclick=ss()>Save</button><button class=x onclick="J('scan',{})">Check inbox now</button><button class=x onclick="A().clear_replies().then(()=>{REPS=[];showReps()})">Clear replies</button></div>
  <h4>Trucks &amp; rates (starter estimates, edit to your own)</h4>
  <div class=grid><label class=wide>Edit truck<select id=tsel onchange=tfill()></select></label><label>Type<input id=tt></label><label>Length ft (0 = none)<input id=tl type=number></label><label>Max weight lbs<input id=tc type=number></label>
   <label>Target $ / loaded mile<input id=tr type=number step=0.05></label><label>Your cost $ / mile<input id=tk type=number step=0.05></label><label>Minimum pay $<input id=tm type=number></label><label>Extra stop fee $<input id=sf type=number></label></div>
  <div class=acts style="margin-top:6px"><button onclick=tsave()>Save / add truck</button><button class=x onclick=tnew()>New truck</button><button class=r onclick=tdel()>Delete</button></div>
  <h4>Add carrier</h4><div class=grid><label>Name<input id=an></label><label>MC<input id=am></label><label>DOT<input id=ad></label><label>Days active<input id=aa></label><label>Alert note<input id=ao></label></div><div class=acts style="margin-top:6px"><button onclick=ac()>Add carrier</button></div>
  <h4>Bulk import brokers</h4><div class=mu style="margin-bottom:4px">Name, MC, Email, Min days, Credit score, Days-to-pay, RTS status, Phone (paste from Excel)</div><textarea id=bulk></textarea><div class=acts style="margin-top:6px"><button onclick=bi()>Import list</button></div></div>
</div>
<script>
const $=i=>document.getElementById(i),A=()=>pywebview.api;
let MM='o',mode='h',R=null,M=null,S,REPS=[],CB=null,autoTo='',lastQ='',lastH=0,ft,dt;
const esc=t=>String(t==null?'':t).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const J=(j,p)=>{$('msg').textContent='⏳ '+j+'…';A().run(j,p)};
const pill=(id,t,c)=>{$(id).textContent=t;$(id).className='pill '+(id=='verdict'?'big ':'')+c};
const C=['YES','MAYBE','NO'],H=['#4ade80','#fbbf24','#f87171'];
function fit(){clearTimeout(ft);ft=setTimeout(()=>{try{const h=$('app').offsetHeight;if(Math.abs(h-lastH)>6){lastH=h;A().fit(h,mode)}}catch(e){}},200)}
function tg(i){$(i).classList.toggle('open');if(i=='drawer')setTimeout(()=>M&&M.invalidateSize(),200);fit()}
function showReps(){$('reps').innerHTML=REPS.slice().reverse().map(x=>`<div style="padding:5px 2px;border-bottom:1px solid var(--bd);color:${x.rejected?'#fca5a5':'#e9eefc'}"><b>${esc(x.broker)}</b> · ${esc(x.time)}${x.rejected?' · <b>REJECTED</b>':''}<br>${esc(x.subject)}<br><span class=mu>${esc(x.snippet)}</span></div>`).join('')||'<span class=mu>No replies yet</span>';$('repbtn').textContent='📩 '+REPS.length}
async function init(){S=await A().state();mode=S.ui.mode;document.body.className=mode;$('lay').textContent='⇄ '+{b:'Bottom bar',l:'Left side',r:'Right side'}[S.ui.mode=='h'?'b':S.ui.side];draw();if(S.gkey)setMap('g');REPS=await A().replies();showReps();new ResizeObserver(fit).observe($('app'));fit()}
function draw(){$('car').innerHTML=S.carriers.map((n,i)=>`<option value=${i}>${esc(n)}</option>`).join('');$('car').value=S.active;
 $('cinfo').textContent=`MC-${S.c.mc} · DOT ${S.c.dot} · ${S.c.age} days`;$('alert').textContent=S.c.note?'⚠ '+S.c.note:'';$('useeta').checked=S.c.use_eta;$('auto').checked=S.auto;
 const s=S.smtp;$('sh').value=s.host;$('sp').value=s.port;$('su').value=s.user;$('sw').value=s.pass;$('sc').value=s.cc;$('si').value=s.imap;$('sg').value=S.sig;
 $('gk').value=S.gkey||'';$('fk').value=S.fmcsa||'';drawTrucks()}
async function swc(){S=await A().set_carrier($('car').value);draw();look()}
function dlook(){clearTimeout(dt);dt=setTimeout(look,700)}
function look(){const q=$('bq').value.trim();if(!q)return;if(q!==lastQ){lastQ=q;if($('to').value===autoTo){$('to').value='';autoTo=''}}J('lookup',{q})}
function ori(){A().next_layout().then(u=>{mode=u.mode;document.body.className=mode;$('lay').textContent='⇄ '+u.label;lastH=0;fit()})}
function rej(){A().log_reject(CB?CB.name:$('bq').value,CB?CB.mc:'').then(look)}
function rt(){J('route',{stops:$('stops').value,truck:$('truck').value})}
function autoRt(){const st=$('subj').value.split(/\s+to\s+|→|->/i).map(x=>x.trim()).filter(Boolean);if(st.length>=2)$('stops').value=st.join('\n');if($('stops').value.trim().split('\n').length>=2)rt()}
function gm(){let t=$('stops').value.trim();if(!t){t=$('subj').value.split(/\s+to\s+|→|->/i).join('\n');$('stops').value=t}
 const st=t.split('\n').map(x=>x.trim()).filter(Boolean);if(st.length<2){$('msg').textContent='Type the route like: City, ST to City, ST';return}
 A().gmaps('https://www.google.com/maps/dir/'+st.map(encodeURIComponent).join('/'))}
function snd(){const p={to:$('to').value.trim(),subject:$('subj').value,ref:$('ref').value,city:$('city').value,eta:$('eta').value,bname:CB?CB.name:(/@|^[\s\d]+$/.test($('bq').value)?'':$('bq').value.trim()),bmc:CB?CB.mc:''};if(!p.to){$('msg').textContent='⚠ Need a broker email in the To box';return}J('send',p)}
async function sv(){const q=$('bq').value.trim(),num=/^[\sMCmc#.\-]*\d{5,8}\s*$/.test(q);const name=CB&&CB.name?CB.name:(num?'':q),mc=num?q.replace(/\D/g,''):(CB?CB.mc:'');
 if(!name&&!mc){$('msg').textContent='⚠ Enter the broker name or MC first';return}
 CB=await A().save_front({name,mc,email:$('to').value,min_days:$('md').value,phone:$('ph').value});$('msg').textContent='💾 Saved '+CB.name;look()}
function callb(){const p=$('ph').value.trim()||(CB&&CB.phone)||'';if(!p){$('msg').textContent='📞 No phone saved yet. Look up the broker by MC, or type it in Phone and press Save broker.';return}
 const t=document.createElement('textarea');t.value=p;document.body.appendChild(t);t.select();try{document.execCommand('copy')}catch(e){}t.remove();
 $('msg').innerHTML='📞 <b style="font-size:17px;color:#fff">'+esc(p)+'</b> '+esc(CB?CB.name:'')+' <span class=mu>(copied)</span>'}
async function ss(){await A().save_settings({host:$('sh').value,port:$('sp').value,user:$('su').value,pass:$('sw').value,cc:$('sc').value,imap:$('si').value},$('sg').value);await A().set_gkey($('gk').value);await A().set_fmcsa($('fk').value);S.fmcsa=$('fk').value.trim();S.gkey=$('gk').value.trim();if(S.gkey)setMap('g');$('msg').textContent='✔ Saved'}
const tn=t=>t.len?t.type+' '+t.len+' ft':t.type;
function drawTrucks(){const o=S.tnames.map(n=>`<option>${esc(n)}</option>`).join('');$('trk').innerHTML=o;$('trk').value=S.truck;const cur=$('tsel').value;$('tsel').innerHTML=o;$('tsel').value=S.tnames.includes(cur)?cur:S.truck;tfill()}
function tfill(){const t=S.trucks.find(x=>tn(x)==$('tsel').value);if(!t)return;$('tt').value=t.type;$('tl').value=t.len;$('tc').value=t.cap;$('tr').value=t.rpm;$('tk').value=t.cost;$('tm').value=t.min_load;$('sf').value=S.rates.stop_fee||75}
function tnew(){['tt','tl','tc','tr','tk','tm'].forEach(i=>$(i).value='');$('tsel').selectedIndex=-1;$('tt').focus()}
async function tsave(){if(!$('tt').value.trim()||!$('tc').value||!$('tr').value||!$('tk').value||!$('tm').value){$('msg').textContent='⚠ Fill type, max weight, $/mile, cost and minimum pay';return}
 S=await A().save_truck($('tsel').value||'',{type:$('tt').value,len:$('tl').value||0,cap:$('tc').value,rpm:$('tr').value,cost:$('tk').value,min_load:$('tm').value,stop_fee:$('sf').value});S.rates.stop_fee=+$('sf').value||75;drawTrucks();$('msg').textContent='✔ Truck saved';doLC()}
async function tdel(){if(!$('tsel').value)return;S=await A().delete_truck($('tsel').value);drawTrucks();$('msg').textContent='Truck deleted'}
async function chTruck(){S=await A().set_truck($('trk').value);$('tsel').value=S.truck;tfill();doLC()}
async function ac(){S=await A().add_carrier($('an').value,$('am').value,$('ad').value,$('aa').value,$('ao').value);draw()}
async function bi(){const r=await A().import_brokers($('bulk').value);$('msg').textContent=`Imported: ${r.added} new, ${r.updated} updated`;$('bulk').value=''}
async function doLC(){const rate=parseFloat($('rate').value);if(!rate)return;if(!R){autoRt();return}
 const n=$('stops').value.trim().split('\n').filter(Boolean).length||2;
 const r=await A().lc({rate,miles:R.miles,dh:R.dh||0,wx:R.wx[1],mkt:R.mkt[1],weight:parseFloat($('wt').value)||0,stops:n,truck:$('trk').value});
 const col={GOOD:'#4ade80',FAIR:'#fbbf24',BAD:'#f87171'}[r.v];pill('lcp','💰 '+r.label,{GOOD:'YES',FAIR:'MAYBE',BAD:'NO'}[r.v]);const b=$('lcout');b.style.display='block';
 b.innerHTML=`<div style="font-size:15px;font-weight:700;color:${col}">💰 ${esc(r.label)} <span class=mu style="font-weight:400">· ${esc(r.truck)}</span></div>
  Paying <b>$${r.rate}</b> → <b>$${r.rpm_loaded}/mi</b> loaded · <b>$${r.rpm_all}/mi</b> counting ${r.dh} deadhead miles (${r.miles} loaded, ${r.stops} stops)<br>
  Should pay about <b>$${r.fair}</b> (target $${r.target}/mi base) · walk away below <b>$${r.walk}</b> · est. profit <b style="color:${r.profit>0?'#4ade80':'#f87171'}">$${r.profit}</b>
  ${r.why.length?'<br><span class=mu>Priced in: '+esc(r.why.join(' · '))+'</span>':''}${r.warn.map(w=>'<br><span style="color:#fbbf24">⚠ '+esc(w)+'</span>').join('')}
  <br><span class=mu>Based on your truck numbers in Settings (not live DAT rates).</span>`;fit()}
function setMap(m){MM=m;$('gmap').style.display=m=='g'?'block':'none';$('map').style.display=m=='g'?'none':'block';if(m=='g')drawG();else setTimeout(()=>M&&M.invalidateSize(),200);fit()}
function drawG(){const k=$('gk').value.trim(),el=$('gmap');
 if(!k){el.innerHTML='<div class=ph>Add your Google Maps API key in Settings to show the Google map here.</div>';return}
 const st=R?R.stops:$('stops').value.split('\n').map(x=>x.trim()).filter(Boolean);
 if(st.length<2){el.innerHTML='<div class=ph>Type the route in Subject first (City, ST to City, ST).</div>';return}
 const q=encodeURIComponent;let u='https://www.google.com/maps/embed/v1/directions?key='+q(k)+'&origin='+q(st[0])+'&destination='+q(st[st.length-1])+'&mode=driving';
 if(st.length>2)u+='&waypoints='+st.slice(1,-1).map(q).join('%7C');
 el.innerHTML='<iframe style="width:100%;height:100%;border:0" allowfullscreen src="'+u+'"></iframe>'}
function drawMap(r){const el=$('map');if(typeof L==='undefined'){el.innerHTML='<div class=ph>Map could not load. Check your internet connection.</div>';return}
 if(!M){el.innerHTML='';M=L.map('map');L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png',{subdomains:'abcd',maxZoom:18,attribution:'© OpenStreetMap © CARTO'}).addTo(M)}
 M.eachLayer(l=>{if(!l._url)M.removeLayer(l)});const pl=L.polyline(r.line,{color:'#6d8dff',weight:5,opacity:.95}).addTo(M);
 r.pts.forEach((p,i)=>L.circleMarker(p,{radius:8,color:'#fff',weight:2,fillColor:i?'#f43f5e':'#22c55e',fillOpacity:1}).bindTooltip(r.stops[i]).addTo(M));
 M.fitBounds(pl.getBounds(),{padding:[20,20]});setTimeout(()=>M.invalidateSize(),250)}
function onJob(j,r){$('msg').textContent='';if(r.err){$('msg').textContent='⚠ '+r.err;return}
 if(j=='lookup'){CB=r.broker;pill('verdict',r.text,r.verdict);pill('rating','⭐ '+(r.rating||'Rating unknown'),r.rating?'MAYBE':'NA');const b=r.broker,q=$('bq').value.trim();
  if(b){if(b.email){$('to').value=b.email;autoTo=b.email}$('md').value=b.min_days||'';$('ph').value=b.phone||''}
  if(q.includes('@')&&!$('to').value){$('to').value=q;autoTo=q}}
 if(j=='send')$('msg').textContent='✔ Email sent';
 if(j=='scan'){REPS=REPS.concat(r.new);showReps();const n=r.new.length,b=r.new.filter(x=>x.rejected).length;$('msg').textContent=n?`📩 ${n} new repl${n>1?'ies':'y'}${b?` (${b} rejected)`:''}`:'No new replies';if(n){$('reps').classList.add('open');look()}}
 if(j=='route'){R=r;$('rinfo').textContent=` ${r.miles} mi · ${r.time}`;pill('dist','📏 '+r.miles+' mi · '+r.time,'NA');
  pill('wx','🌦 '+r.wx[0],C[r.wx[1]]);pill('mkt','📊 '+r.mkt[0],C[r.mkt[1]]);const d=$('detail');d.style.display='block';
  d.innerHTML=`📏 <b>${r.miles} mi · ${r.time}</b> <span class=mu>(${esc(r.places[0])} → ${esc(r.places[r.places.length-1])})</span>`
   +(r.dh!==undefined?`<br>🚚 Deadhead to pickup: <b>${r.dh} mi</b> · ${esc(r.eta)}`:'')+(r.dh_err?`<br>🚚 Deadhead not calculated: ${esc(r.dh_err)}`:'')
   +`<br><span style="color:${H[r.wx[1]]}">🌦 <b>${esc(r.wx[0])}</b>: ${r.wx[2].length?esc(r.wx[2].join('; '))+'. ':''}${esc(r.wx[3])}</span>`
   +`<br><span style="color:${H[r.mkt[1]]}">📊 <b>${esc(r.mkt[0])}</b>: ${esc(r.mkt[2])}</span>`;
  if(r.eta)$('eta').value=r.eta;if(!$('city').value)$('city').value=$('truck').value.split(',')[0];
  $('drawer').classList.add('open');drawMap(r);if(MM=='g')drawG();doLC();fit()}}
window.addEventListener('pywebviewready',init);
</script></body></html>
"""

if __name__ == '__main__':
    ui = D['ui']
    try:
        _u = ctypes.windll.user32; _sw, _sh = _u.GetSystemMetrics(0), _u.GetSystemMetrics(1)
    except Exception: _sw, _sh = 1920, 1080
    _w = ui['w_h' if ui['mode'] == 'h' else 'w_v']
    _x = (_sw - _w) // 2 if ui['mode'] == 'h' else (0 if ui['side'] == 'l' else _sw - _w)
    window = webview.create_window(TITLE, html=HTML, js_api=api, width=_w, height=330 if ui['mode'] == 'h' else 700, x=_x, y=_sh - 400 if ui['mode'] == 'h' else 0,
                                   on_top=True, frameless=False, min_size=(280, 150))
    threading.Thread(target=guard, daemon=True).start(); threading.Thread(target=inbox_loop, daemon=True).start()
    webview.start()

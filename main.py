import os, sys, json, re, threading, time, smtplib, imaplib, email, datetime, ctypes
from email.message import EmailMessage
import requests, webview

BASE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, 'frozen', False) else __file__))
DATA_FILE = os.path.join(BASE, 'rld_data.json')
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36'}
TITLE = 'RLD Dispatch Sidekick Pro'
LOCK = threading.Lock()
today = datetime.date.today

# ---- Broker DB: names seeded; mc/email/min_days/rating are YOURS to fill (not verified) ----
NAMES = """TQL|C.H. Robinson|RXO|Uber Freight|Landstar|Coyote Logistics|Ryan Transportation|GlobalTranz|Schneider|Allen Lund|Arrive Logistics|Echo Global Logistics|J.B. Hunt|Knight-Swift|Pronto Logistics|All American Freight|Transportation Services of America|ADVIK INC|MIK Logistics|Warp|ArcBest|Panther|Lipsey Logistics|Logistic Dynamics|MoLo Solutions|Fifth Wheel Freight|DSV|Werner|Armstrong Transport|Flock Freight|Sureway|Buchanan Logistics|Mode Global|Edge Logistics|TA Services|NTG|Scotlynn|Trinity Logistics|Amazon Relay|Ruan|Ryder|Cowan|BNSF Logistics|PLS Logistics|Nolan Transportation|Hub Group|Forward Air|England Logistics|Beacon Transport|Transplace|Redwood Logistics|Sunteck|Worldwide Express|Unishippers|Freightquote|Roadrunner|Dupre Logistics|Kenco|Radiant Logistics|Priority1|Pilot Freight|Evans Delivery|Prime Inc|Heartland Express|Daseke|Penske Logistics|NFI|Estes|Saia|XPO|GXO|Kuehne+Nagel|DHL Supply Chain|Expeditors|CEVA|Transfix|Loadsmart|TForce Freight|Capstone Logistics|Zipline Logistics|Bay & Bay|Central Transport|Circle Logistics|Total Quality Logistics|Convoy|Emerge|Wise Systems|Sevenfold|Reliable Transportation|GlobalTrans|Bridge Logistics|Cargo Chief|Direct Freight|Tucker Company|Roehl|Covenant|USA Truck|Mercer|Veritas|Quality Carriers|Day & Ross|Estes Logistics""".split('|')
BROKERS = [{'name': n, 'mc': '', 'min_days': 0, 'email': '', 'cs': '', 'dtp': '', 'rts': 'Verify in RTS Pro'} for n in NAMES]

DEFAULT = {
 'active': 0,
 'carriers': [
  {'name': 'Gallo Elite Transport LLC', 'mc': '48640448', 'dot': '8018868', 'days': 25, 'asof': str(today()), 'use_eta': True, 'note': ''},
  {'name': 'Armaani Ventures Freight LLC', 'mc': '94490983', 'dot': '6598455', 'days': 116, 'asof': str(today()), 'use_eta': True, 'note': 'ALERT: Insurance suspension Dec 18 - renew before then'}],
 'signature': 'we can do this , got a 26 ft box truck empty in {city} {eta}\n{name} -DOT {dot}',
 'brokers': BROKERS, 'rejections': [],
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
def find_broker(q):
    q = (q or '').strip()
    if not q: return None
    d, ql = digits(q), q.lower()
    for b in D['brokers']:
        if d and len(d) >= 4 and digits(b['mc']) == d: return b
        if '@' in q and b['email'] and b['email'].lower() == ql: return b
    for b in D['brokers']:
        if len(ql) >= 3 and (ql in b['name'].lower() or b['name'].lower() in ql): return b
    return None

def fmcsa(mc):
    url = f'https://safer.fmcsa.dot.gov/query.asp?searchtype=ANY&query_type=queryCarrierSnapshot&query_param=MC_MX&query_string={mc}'
    try:
        h = requests.get(url, headers=UA, timeout=20).text
        t = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', h))
        def g(label, stop):
            m = re.search(label + r':?\s*(.*?)\s*' + stop, t); return m.group(1).strip() if m else ''
        legal = g('Legal Name', 'DBA Name'); dba = g('DBA Name', 'Physical Address')
        status = g('Operating Authority Status', r'(?:\*Please|Out of Service|Operating Authority Status:|$)')[:60]
        phone = g('Phone', 'Mailing Address|Fax|DUNS')
        if not legal: return {'ok': False, 'err': 'Not found on SAFER'}
        return {'ok': True, 'legal': legal, 'dba': dba, 'status': status, 'phone': phone, 'active': 'AUTHORIZED' in status.upper() and 'NOT AUTH' not in status.upper(),
                'grant': 'See L&I (SAFER does not list grant date)', 'bond': '$75K BIPD/Bond: verify on L&I'}
    except Exception as e:
        return {'ok': False, 'err': str(e)}

def lookup(q):
    b = find_broker(q); c = carrier(); mc = digits(c['mc'])
    out = {'broker': None, 'verdict': 'MAYBE', 'text': 'MAYBE — CALL/EMAIL FOR OVERRIDE', 'rating': '', 'live': None}
    if b:
        out['broker'] = b; mcb = digits(b['mc'])
        out['rating'] = (f"{b['cs']} CS / {b['dtp']} DTP — " if b['cs'] else '') + b['rts']
        if any(r['broker'] == b['name'] and r['carrier'] == mc for r in D['rejections']) or (mcb and any(r['mc'] == mcb and r['carrier'] == mc for r in D['rejections'])):
            out.update(verdict='NO', text='NO — WILL NOT WORK WITH THIS MC (rejection logged)')
        elif b['min_days'] and age(c) < b['min_days']:
            out.update(verdict='NO', text=f"NO — needs {b['min_days']}+ days authority (you have {age(c)})")
        elif b['min_days']:
            out.update(verdict='YES', text='YES — WORKS WITH OUR MC')
    d = digits(q)
    if (not b or not b['mc']) and len(d) >= 5:
        f = fmcsa(d); out['live'] = f
        if f['ok']:
            out['rating'] = 'FMCSA ' + (f['status'] or '?') + ' — Verify Limit in RTS Pro'
            if not f['active']: out.update(verdict='NO', text='NO — broker authority not active')
            if not b: out['broker'] = {'name': f['legal'], 'mc': d, 'email': '', 'min_days': 0, 'phone': f['phone']}
    return out

def geocode(p):
    r = requests.get('https://nominatim.openstreetmap.org/search', params={'q': p, 'format': 'json', 'limit': 1}, headers=UA, timeout=20).json()
    if not r: raise ValueError('Cannot geocode: ' + p)
    return float(r[0]['lat']), float(r[0]['lon']), r[0]['display_name']

def osrm(pts):
    s = ';'.join(f'{lo},{la}' for la, lo in pts)
    r = requests.get(f'https://router.project-osrm.org/route/v1/driving/{s}', params={'overview': 'full', 'geometries': 'geojson'}, headers=UA, timeout=30).json()['routes'][0]
    return r['distance'] / 1609.34, r['duration'] / 60, [[y, x] for x, y in r['geometry']['coordinates']]

def fmt_eta(mins):
    h, m = divmod(int(round(mins)), 60)
    return (f'{h} hr{"s" if h != 1 else ""} ' if h else '') + f'{m} mins ETA'

WX_BAD = {56, 57, 66, 67, 71, 73, 75, 77, 85, 86, 95, 96, 99}
def weather(pts):
    worst = 0; why = []
    for la, lo in pts:
        j = requests.get('https://api.open-meteo.com/v1/forecast', params={'latitude': la, 'longitude': lo, 'daily': 'weathercode,windgusts_10m_max,temperature_2m_min', 'forecast_days': 2}, timeout=20).json()['daily']
        for code, g, tmin in zip(j['weathercode'], j['windgusts_10m_max'], j['temperature_2m_min']):
            if code in WX_BAD: worst = max(worst, 2); why.append('snow/ice')
            elif g > 50 or tmin < -5: worst = max(worst, 1); why.append('wind/cold')
    return ['GOOD ROUTE (Clear)', 'CAUTION (Winter Advisory)', 'BAD ROUTE (Severe Winter Weather)'][worst], worst, sorted(set(why))

DEAD = ['MT', 'WY', 'ND', 'SD', 'NM', 'ID', 'NV', 'ME', 'VT', 'WV', 'MS', 'AK', 'Montana', 'Wyoming', 'North Dakota', 'South Dakota', 'New Mexico', 'Idaho', 'Maine', 'Vermont', 'West Virginia', 'Mississippi']
STRONG = ['Georgia', 'Texas', 'Illinois', 'Pennsylvania', 'New Jersey', 'Tennessee', 'Ohio', 'California', 'Florida', 'North Carolina', 'Indiana']
def market(addr):
    if any(s in addr for s in DEAD): return 'BAD MARKET (Dead Zone / Low Outbound Rates)', 2
    if any(s in addr for s in STRONG): return 'GOOD MARKET (Strong Reloads)', 0
    return 'FAIR MARKET (Verify on DAT)', 1   # heuristic only

def route(p):
    stops = [s.strip() for s in p['stops'].splitlines() if s.strip()]
    if len(stops) < 2: return {'err': 'Paste at least 2 stops (one per line)'}
    pts, names = [], []
    for s in stops:
        la, lo, nm = geocode(s); pts.append((la, lo)); names.append(nm); time.sleep(1.1)
    mi, mn, line = osrm(pts)
    out = {'miles': round(mi), 'time': fmt_eta(mn).replace(' ETA', ''), 'line': line, 'pts': pts, 'stops': stops,
           'gmaps': 'https://www.google.com/maps/dir/' + '/'.join(requests.utils.quote(s) for s in stops)}
    mid = pts[len(pts) // 2] if len(pts) > 2 else ((pts[0][0] + pts[-1][0]) / 2, (pts[0][1] + pts[-1][1]) / 2)
    try: out['wx'] = weather([pts[0], mid, pts[-1]])
    except Exception: out['wx'] = ('Weather unavailable', 1, [])
    out['mkt'] = market(names[-1])
    # deadhead ETA
    truck, pick = p.get('truck', '').strip(), stops[0]
    if truck:
        if truck.split(',')[0].strip().lower() == pick.split(',')[0].strip().lower(): out['eta'] = '30 mins ETA'
        else:
            try:
                a = geocode(truck); b = pts[0]; time.sleep(1.1)
                out['eta'] = fmt_eta(osrm([(a[0], a[1]), b])[1])
            except Exception: out['eta'] = ''
    return out

def build_sig(city, eta):
    c = carrier()
    s = D['signature'].replace('{city}', city).replace('{name}', c['name']).replace('{dot}', c['dot'])
    s = s.replace('{eta}', eta if (c['use_eta'] and eta) else '')
    return re.sub(r'[ ]+\n', '\n', s.replace('  ', ' '))

def send(p):
    s = D['smtp']
    if not (s['user'] and s['pass']): return {'err': 'Set SMTP user/password in Settings first'}
    m = EmailMessage(); m['From'] = s['user']; m['To'] = p['to']
    if s['cc']: m['Cc'] = s['cc']
    m['Subject'] = f"{p['subject']} {('Ref ' + p['ref']) if p['ref'] else ''}".strip()
    m.set_content(build_sig(p['city'], p['eta']))
    with smtplib.SMTP(s['host'], int(s['port']), timeout=30) as sm:
        sm.starttls(); sm.login(s['user'], s['pass'])
        sm.send_message(m, to_addrs=[p['to']] + ([s['cc']] if s['cc'] else []))
    return {'ok': True}

PHR = ['will not work with this mc', 'new authority', 'do not meet requirements', "don't meet requirements", 'not able to work with', 'cannot work with your']
def scan():
    s = D['smtp']
    if not (s['user'] and s['pass']): return {'err': 'Set credentials in Settings'}
    M = imaplib.IMAP4_SSL(s['imap']); M.login(s['user'], s['pass']); M.select('INBOX')
    _, ids = M.search(None, '(SINCE "%s")' % (today() - datetime.timedelta(days=14)).strftime('%d-%b-%Y'))
    hits = []; mc = digits(carrier()['mc'])
    for i in ids[0].split()[-80:]:
        _, md = M.fetch(i, '(RFC822)'); msg = email.message_from_bytes(md[0][1])
        body = ''
        for part in msg.walk():
            if part.get_content_type() == 'text/plain':
                body += part.get_payload(decode=True).decode(errors='ignore')
        if any(ph in body.lower() for ph in PHR):
            frm = email.utils.parseaddr(msg['From'])[1]; b = find_broker(frm)
            if not b:
                for x in D['brokers']:
                    if x['email'] and x['email'].split('@')[-1] == frm.split('@')[-1]: b = x
            if b and not any(r['broker'] == b['name'] and r['carrier'] == mc for r in D['rejections']):
                D['rejections'].append({'broker': b['name'], 'mc': digits(b['mc']), 'carrier': mc, 'how': 'email'}); hits.append(b['name'])
    M.logout(); save(); return {'hits': hits}

class Api:
    def __init__(self): self.user_min = False
    def state(self):
        c = carrier(); return {'carriers': [x['name'] for x in D['carriers']], 'active': D['active'], 'c': dict(c, age=age(c)), 'smtp': D['smtp'], 'sig': D['signature']}
    def run(self, job, p):   # every network job runs on a background thread; UI never blocks
        def w():
            try:
                r = {'lookup': lambda: lookup(p['q']), 'route': lambda: route(p), 'send': lambda: send(p), 'scan': scan}[job]()
            except Exception as e: r = {'err': str(e)}
            window.evaluate_js(f'onJob({json.dumps(job)},{json.dumps(r, default=str)})')
        threading.Thread(target=w, daemon=True).start(); return True
    def set_carrier(self, i): D['active'] = int(i); save(); return self.state()
    def add_carrier(self, name, mc, dot, days, note):
        D['carriers'].append({'name': name, 'mc': mc, 'dot': dot, 'days': int(days or 0), 'asof': str(today()), 'use_eta': True, 'note': note}); D['active'] = len(D['carriers']) - 1; save(); return self.state()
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
            c = [x.strip() for x in (line.split('\t') if '\t' in line else line.split(','))] + [''] * 7
            if c[0].lower() in ('name', 'broker', 'broker name'): continue
            name, mc, em, md, cs, dtp, rts = c[:7]
            b = next((x for x in D['brokers'] if (digits(mc) and digits(x['mc']) == digits(mc)) or x['name'].lower() == name.lower()), None)
            if b is None:
                b = {'name': name, 'mc': '', 'min_days': 0, 'email': '', 'cs': '', 'dtp': '', 'rts': 'Verify in RTS Pro'}; D['brokers'].append(b); added += 1
            else: updated += 1
            for k, v in (('mc', mc), ('email', em), ('cs', cs), ('dtp', dtp), ('rts', rts)):
                if v: b[k] = v
            if md.isdigit(): b['min_days'] = int(md)
            if name: b['name'] = name
        save(); return {'added': added, 'updated': updated}
    def signature(self, city, eta): return build_sig(city, eta)
    def gmaps(self, url): webview.create_window('Google Maps', url, width=1100, height=800, on_top=True); return True
    def orient(self, mode):
        u = ctypes.windll.user32; sw, sh = u.GetSystemMetrics(0), u.GetSystemMetrics(1)
        if mode == 'h': window.resize(1280, 175); window.move(max(0, (sw - 1280) // 2), sh - 215)
        else: window.resize(410, 840); window.move(sw - 425, max(0, (sh - 880) // 2))
        return True
    def minimize(self): self.user_min = True; window.minimize(); return True

api = Api()

def hwnd(): return ctypes.windll.user32.FindWindowW(None, TITLE)
def guard():      # keep topmost, undo any unintended minimize
    u = ctypes.windll.user32
    while True:
        try:
            h = hwnd()
            if h:
                if u.IsIconic(h):
                    if not api.user_min: u.ShowWindow(h, 9)
                else: api.user_min = False
                u.SetWindowPos(h, -1, 0, 0, 0, 0, 0x0013)
        except Exception: pass
        time.sleep(0.4)

HTML = r"""<!doctype html><html><head><meta charset=utf-8>
<link rel=stylesheet href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<style>
body{margin:0;font:13px Segoe UI,sans-serif;background:#10151c;color:#e8edf3;overflow-y:auto}
.bar{display:flex;flex-wrap:wrap;gap:6px;padding:6px;align-items:end}
label{display:flex;flex-direction:column;font-size:10px;color:#8a97a8;gap:2px}
input,select,textarea{background:#1b2430;color:#fff;border:1px solid #2f3d4f;border-radius:4px;padding:5px;font:inherit;min-width:0}
button{background:#2b6cb0;color:#fff;border:0;border-radius:4px;padding:6px 10px;cursor:pointer;font:inherit}
button.r{background:#b02b2b}button.g{background:#2b8a4a}button.x{background:#3a4658}
.pill{padding:5px 10px;border-radius:14px;font-weight:600;font-size:12px}
.YES{background:#1f7a3f}.MAYBE{background:#b8860b}.NO{background:#b02b2b}.NA{background:#3a4658}
.top{display:flex;flex-wrap:wrap;gap:6px;padding:6px 6px 0;align-items:center}
.v .bar label{width:100%}.h .bar label{width:150px}
#drawer,#set{display:none;padding:6px}#map{height:300px;border-radius:6px;margin-top:6px}
textarea{width:100%;box-sizing:border-box;height:70px}
</style></head><body class=h>
<div class=top>
 <span id=verdict class="pill NA">Enter broker / MC</span><span id=rating class="pill NA">Rating: —</span>
 <span id=wx class="pill NA">Weather</span><span id=mkt class="pill NA">Market</span>
 <select id=car onchange=swc()></select><span id=cinfo style="color:#8a97a8"></span>
 <span style="flex:1"></span>
 <button class=x onclick=ori()>⇄ Layout</button><button class=x onclick="tg('drawer')">Map &amp; Route</button>
 <button class=x onclick="tg('set')">Settings</button><button class=x onclick="pywebview.api.minimize()">_</button>
</div>
<div id=alert style="color:#ffb454;padding:0 8px"></div>
<div class=bar>
 <label>Ref / Load #<input id=ref></label>
 <label>Subject (Route)<input id=subj></label>
 <label>Broker name / MC / email<input id=bq onchange=look() onblur=look()></label>
 <label>Broker Email (To)<input id=to></label>
 <label>My Location<input id=truck placeholder="Miami, FL"></label>
 <label>Empty City<input id=city></label>
 <label>ETA<input id=eta></label>
 <button class=g onclick=snd()>SEND SILENT EMAIL</button>
 <button class=r onclick=rej()>+ Log Reject</button>
 <span id=msg style="color:#8a97a8"></span>
</div>
<div id=drawer>
 <textarea id=stops placeholder="One stop per line: pickup first, then drops&#10;Miami, FL&#10;Atlanta, GA"></textarea>
 <button onclick=rt()>Calc Route / Miles / Weather</button>
 <button class=x onclick=gm()>Open Full Multi-Stop in Google Maps</button>
 <span id=rinfo></span><div id=map></div>
</div>
<div id=set>
 <b>SMTP / IMAP</b><div class=bar>
 <label>Host<input id=sh></label><label>Port<input id=sp></label><label>User<input id=su></label>
 <label>App password<input id=sw type=password></label><label>Owner CC<input id=sc></label><label>IMAP host<input id=si></label></div>
 <b>Signature</b> ({city} {eta} {name} {dot})<textarea id=sg></textarea>
 <label style="flex-direction:row;gap:6px"><input type=checkbox id=useeta onchange="pywebview.api.set_eta_flag(this.checked)"> Include ETA for this carrier</label>
 <button onclick=ss()>Save</button> <button class=x onclick="J('scan',{})">Scan inbox for rejections</button><br><br>
 <b>Add carrier</b><div class=bar><label>Name<input id=an></label><label>MC<input id=am></label><label>DOT<input id=ad></label><label>Days active<input id=aa></label><label>Alert note<input id=ao></label><button onclick=ac()>Add</button></div>
<b>Bulk import brokers</b> (paste from Excel/CSV: Name, MC, Email, Min days, Credit score, Days-to-pay, RTS status)<textarea id=bulk placeholder="TQL, 123456, carriers@tql.com, 0, 97, 17, RTS Pro Approved"></textarea><button onclick=bi()>Import list</button><br><br>
 <b>Save/edit broker</b><div class=bar><label>Name<input id=bn></label><label>MC<input id=bm></label><label>Email<input id=be></label><label>Min days<input id=bd></label><label>Credit score<input id=bc></label><label>Days-to-pay<input id=bp></label><label>RTS status<input id=br></label><button onclick=sb()>Save</button></div>
</div>
<script>
const $=i=>document.getElementById(i),A=()=>pywebview.api;let mode='h',R=null,M=null,S;
const J=(j,p)=>{$('msg').textContent=j+'…';A().run(j,p)};
const tg=i=>{const e=$(i);e.style.display=e.style.display=='block'?'none':'block';setTimeout(()=>M&&M.invalidateSize(),100)};
const pill=(id,t,c)=>{$(id).textContent=t;$(id).className='pill '+c};
async function init(){S=await A().state();draw()}
function draw(){$('car').innerHTML=S.carriers.map((n,i)=>`<option value=${i}>${n}</option>`).join('');$('car').value=S.active;
 $('cinfo').textContent=`MC-${S.c.mc} DOT ${S.c.dot} · ${S.c.age}d`;$('alert').textContent=S.c.note||'';$('useeta').checked=S.c.use_eta;
 const s=S.smtp;$('sh').value=s.host;$('sp').value=s.port;$('su').value=s.user;$('sw').value=s.pass;$('sc').value=s.cc;$('si').value=s.imap;$('sg').value=S.sig}
async function swc(){S=await A().set_carrier($('car').value);draw();look()}
function look(){const q=$('bq').value.trim();if(q)J('lookup',{q})}
function ori(){mode=mode=='h'?'v':'h';document.body.className=mode;A().orient(mode)}
function rej(){A().log_reject($('bq').value,$('bq').value);look()}
function rt(){J('route',{stops:$('stops').value,truck:$('truck').value})}
function gm(){R&&A().gmaps(R.gmaps)}
async function snd(){const p={to:$('to').value,subject:$('subj').value,ref:$('ref').value,city:$('city').value,eta:$('eta').value};if(!p.to){$('msg').textContent='Need To email';return}J('send',p)}
async function ss(){await A().save_settings({host:$('sh').value,port:$('sp').value,user:$('su').value,pass:$('sw').value,cc:$('sc').value,imap:$('si').value},$('sg').value);$('msg').textContent='saved'}
async function ac(){S=await A().add_carrier($('an').value,$('am').value,$('ad').value,$('aa').value,$('ao').value);draw()}
async function bi(){const r=await A().import_brokers($('bulk').value);$('msg').textContent=`imported: ${r.added} new, ${r.updated} updated`;$('bulk').value=''}
async function sb(){await A().save_broker($('bn').value,$('bm').value,$('be').value,$('bd').value,$('bc').value,$('bp').value,$('br').value);$('msg').textContent='broker saved'}
function onJob(j,r){$('msg').textContent='';if(r.err){$('msg').textContent='⚠ '+r.err;return}
 if(j=='lookup'){pill('verdict',r.text,r.verdict);pill('rating','Rating: '+(r.rating||'unknown'),r.rating?'MAYBE':'NA');
  if(r.broker&&r.broker.email)$('to').value=r.broker.email;if(r.broker){$('bn').value=r.broker.name;$('bm').value=r.broker.mc||''}}
 if(j=='send')$('msg').textContent='✔ sent';
 if(j=='scan')$('msg').textContent='Rejections found: '+(r.hits.join(', ')||'none');
 if(j=='route'){R=r;$('rinfo').textContent=` ${r.miles} mi · ${r.time}`;
  pill('wx',r.wx[0],['YES','MAYBE','NO'][r.wx[1]]);pill('mkt',r.mkt[0],['YES','MAYBE','NO'][r.mkt[1]]);
  if(r.eta)$('eta').value=r.eta;if(!$('subj').value)$('subj').value=r.stops.join(' → ');
  if(!$('city').value)$('city').value=$('truck').value.split(',')[0];
  if(!M){M=L.map('map');L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png').addTo(M)}
  M.eachLayer(l=>{if(!l._url)M.removeLayer(l)});const pl=L.polyline(r.line,{color:'#2b6cb0',weight:5}).addTo(M);
  r.pts.forEach((p,i)=>L.marker(p).addTo(M).bindPopup(r.stops[i]));M.fitBounds(pl.getBounds());M.invalidateSize()}}
window.addEventListener('pywebviewready',init);
</script></body></html>"""

if __name__ == '__main__':
    window = webview.create_window(TITLE, html=HTML, js_api=api, width=1280, height=175, on_top=True, frameless=False, min_size=(380, 150))
    threading.Thread(target=guard, daemon=True).start()
    webview.start()

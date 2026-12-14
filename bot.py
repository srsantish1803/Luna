import os, json, sqlite3, time, threading, hmac, re
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import quote
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

env = os.environ
secret = env['WEBHOOK_SECRET']
assert re.fullmatch('[a-zA-Z0-9_-]{32,128}', secret)
instance = env['EVOLUTION_INSTANCE']
base = env['EVOLUTION_URL'].rstrip('/')
assert base.startswith('https://') or re.fullmatch(r'http://[\w-]+\.railway\.internal:\d+',base)
allowed = set(env['ALLOWED_NUMBERS'].replace(' ','').split(','))
assert all(re.fullmatch('[0-9]{7,15}', n) for n in allowed)
assert instance and env['GEMINI_API_KEY'] and env['EVOLUTION_API_KEY']
model = env.get('GEMINI_MODEL','gemini-3.6-flash')
prompt = Path('personalidad.txt').read_text()
folder = Path(env.get('DATA_DIR','/data'))
folder.mkdir(exist_ok=True, parents=True)

def db():
    return sqlite3.connect(folder/'luna.db',timeout=10)

with db() as con:
    con.executescript("""
    CREATE TABLE IF NOT EXISTS queue(id TEXT PRIMARY KEY, phone TEXT, msg TEXT, tries INTEGER DEFAULT 0, stamp REAL);
    CREATE TABLE IF NOT EXISTS chats(phone TEXT PRIMARY KEY, history TEXT);
    """)

def receive(event):
    if event.get('instance') != instance or event.get('event') not in ('messages.upsert','MESSAGES_UPSERT'):
        return
    d = event['data']
    k = d['key']
    jid = k['remoteJid']
    if k.get('fromMe') is not False or k.get('participant'):
        return
    if jid.endswith('@lid'):
        jid = k.get('remoteJidAlt','')
    phone,_,domain = jid.partition('@')
    if domain != 's.whatsapp.net' or phone not in allowed:
        return
    m = d.get('message') or {}
    msg = (m.get('conversation') or (m.get('extendedTextMessage') or {}).get('text') or '').strip()
    if msg and k['id']:
        with db() as c:
            c.execute('INSERT OR IGNORE INTO queue(id,phone,msg,stamp) VALUES(?,?,?,?)',
                      (phone+'-'+k['id'],phone,msg[:4000],time.time()))

def post(url,headers,payload):
    req = Request(url,json.dumps(payload).encode(),{'Content-Type':'application/json',**headers})
    with urlopen(req,timeout=35) as r:
        return json.loads(r.read() or b'{}')

def turn(role,msg):
    return dict(role=role,parts=[dict(text=msg)])

def process():
    c = db()
    row = c.execute('SELECT id,phone,msg,tries FROM queue WHERE msg IS NOT NULL ORDER BY rowid LIMIT 1').fetchone()
    if not row:
        return False
    mid, phone, msg, tries = row
    try:
        prev = c.execute('SELECT history FROM chats WHERE phone=?',(phone,)).fetchone()
        history = json.loads(prev[0]) if prev else []
        forget = msg.lower() == '/olvidar'
        if forget:
            with c:
                c.execute('DELETE FROM chats WHERE phone=?',(phone,))
            reply = 'Listo, borré nuestra conversación de mi memoria local 💛'
        else:
            history.append(turn('user',msg))
            result = post('https://generativelanguage.googleapis.com/v1beta/models/'+quote(model,safe='')+':generateContent',
                {'x-goog-api-key':env['GEMINI_API_KEY']},
                {'system_instruction':{'parts':[{'text':prompt}]},'contents':history})
            parts = result['candidates'][0]['content']['parts']
            answer = ''.join(p.get('text','') for p in parts if not p.get('thought')).strip()[:3000]
            if not answer:
                raise ValueError()
            history.append(turn('model',answer))
            reply = ('' if prev else 'Holaa, soy Luna, tu amiga virtual con IA 💛\n\n') + answer
        post(base+'/message/sendText/'+quote(instance,safe=''),{'apikey':env['EVOLUTION_API_KEY']},
             {'number':phone,'text':reply})
        with c:
            if not forget:
                c.execute('INSERT OR REPLACE INTO chats VALUES(?,?)',(phone,json.dumps(history[-24:])))
            c.execute('UPDATE queue SET msg=NULL WHERE id=?',(mid,))
            c.execute('DELETE FROM queue WHERE msg IS NULL AND stamp<?',(time.time()-86400,))
    except Exception as err:
        print('Error de entrega',type(err).__name__,getattr(err,'code',''),tries+1)
        with c:
            c.execute('UPDATE queue SET tries=tries+1,msg=? WHERE id=?',(msg if tries<2 else None,mid))
        time.sleep(2**tries)
    return True

def worker():
    while True:
        if not process():
            time.sleep(.4)

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass
    def do_GET(self):
        self.send_response(200 if self.path=='/health' and thread.is_alive() else 404)
        self.end_headers()
    def do_POST(self):
        if not hmac.compare_digest(self.path.encode(),('/webhook/'+secret).encode()):
            return self.send_error(404)
        try:
            size = int(self.headers.get('Content-Length',0))
            if not 0<size<=1048576:
                return self.send_error(413)
            receive(json.loads(self.rfile.read(size)))
        except (KeyError,TypeError,ValueError,AttributeError):
            return self.send_error(400)
        self.send_response(204)
        self.end_headers()

if __name__=='__main__':
    thread = threading.Thread(target=worker,daemon=True)
    thread.start()
    ThreadingHTTPServer(('0.0.0.0',int(env.get('PORT',8080))),Handler).serve_forever()

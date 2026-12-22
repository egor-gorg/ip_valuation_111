"""Local HTTP test bench, not the upstream C++ server."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json, sqlite3, secrets, time, subprocess, hashlib, sys
from datetime import datetime, timezone
from urllib.parse import urlparse, parse_qs
from tests.test_module import run, BIN
ROOT=Path(__file__).resolve().parent
DB=ROOT/'data'/'rest.db'; DB.parent.mkdir(exist_ok=True)
PREFIX='/api/v1.1'
def connect():
    db=sqlite3.connect(DB); db.row_factory=sqlite3.Row; return db
def stamp(): return datetime.now(timezone.utc).isoformat(timespec='seconds')
def hashpw(password,salt): return hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),100000).hex()
with connect() as db:
    db.executescript('''CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE, salt TEXT, hash TEXT, role TEXT);
    CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id INTEGER, expires REAL);
    CREATE TABLE IF NOT EXISTS works(id INTEGER PRIMARY KEY, user_id INTEGER, datetime TEXT, input_json TEXT, result_json TEXT);
    CREATE TABLE IF NOT EXISTS logs(id INTEGER PRIMARY KEY, datetime TEXT, method TEXT, path TEXT, status INTEGER);''')
    for role in ('user','admin','owner'):
        name=role+'1'; salt=secrets.token_hex(16)
        db.execute('INSERT OR IGNORE INTO users(username,salt,hash,role) VALUES(?,?,?,?)',(name,salt,hashpw(name,salt),role))
class Handler(BaseHTTPRequestHandler):
    def respond(self,status,payload):
        with connect() as db: db.execute('INSERT INTO logs(datetime,method,path,status) VALUES(?,?,?,?)',(stamp(),self.command,self.path,status))
        body=json.dumps(payload,ensure_ascii=False).encode(); self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Content-Length',str(len(body))); self.end_headers(); self.wfile.write(body)
    def error(self,status,message): self.respond(status,{'error':message})
    def auth(self):
        token=self.headers.get('Authorization','')
        if not token.startswith('Bearer '): return None
        with connect() as db: return db.execute('SELECT users.* FROM users JOIN sessions ON users.id=sessions.user_id WHERE token=? AND expires>?',(token[7:],time.time())).fetchone()
    def body(self):
        n=int(self.headers.get('Content-Length','0'))
        if not 0<=n<=1000000: raise ValueError('invalid length')
        return self.rfile.read(n).decode('utf-8')
    def do_GET(self):
        path=urlparse(self.path).path
        if path=='/':
            body=(ROOT/'frontend'/'index.html').read_bytes(); self.send_response(200); self.send_header('Content-Type','text/html; charset=utf-8'); self.send_header('Content-Length',str(len(body))); self.end_headers(); self.wfile.write(body); return
        if path=='/health': return self.respond(200,{'status':'ok'})
        routes=[PREFIX+x for x in ('/auth/profile','/auth/users','/works/history-individual','/admin/run-tests-individual','/admin/stats')]
        if path not in routes: return self.error(404,'not found')
        user=self.auth()
        if not user: return self.error(401,'unauthorized')
        if path.endswith('/profile'): return self.respond(200,{'username':user['username'],'role':user['role']})
        if path.endswith('/history-individual'):
            try: limit=max(1,min(100,int(parse_qs(urlparse(self.path).query).get('limit',['100'])[0])))
            except ValueError: return self.error(400,'invalid limit')
            with connect() as db: rows=db.execute('SELECT * FROM works WHERE user_id=? ORDER BY id DESC LIMIT ?',(user['id'],limit)).fetchall()
            return self.respond(200,[dict(id=x['id'],datetime=x['datetime'],input=json.loads(x['input_json']),result=json.loads(x['result_json'])) for x in rows])
        if user['role'] not in ('admin','owner'): return self.error(403,'forbidden')
        if path.endswith('/run-tests-individual'): return self.respond(200,run())
        with connect() as db:
            if path.endswith('/users'): result=[dict(x) for x in db.execute('SELECT id,username,role FROM users ORDER BY id')]
            else: result=dict(works=db.execute('SELECT count(*) FROM works').fetchone()[0],logs=db.execute('SELECT count(*) FROM logs').fetchone()[0])
        return self.respond(200,result)
    def do_POST(self):
        path=urlparse(self.path).path
        if path==PREFIX+'/auth/login':
            try:
                d=json.loads(self.body()); name=d['username']; password=d['password']; assert isinstance(name,str) and isinstance(password,str)
            except Exception: return self.error(400,'invalid credentials format')
            with connect() as db: u=db.execute('SELECT * FROM users WHERE username=?',(name,)).fetchone()
            if not u or not secrets.compare_digest(u['hash'],hashpw(password,u['salt'])): return self.error(401,'invalid credentials')
            token=secrets.token_urlsafe(32)
            with connect() as db: db.execute('INSERT INTO sessions VALUES(?,?,?)',(token,u['id'],time.time()+300))
            return self.respond(200,{'token':token,'role':u['role']})
        if path not in (PREFIX+'/works/calc-individual',PREFIX+'/auth/logout'): return self.error(404,'not found')
        user=self.auth()
        if not user: return self.error(401,'unauthorized')
        if path.endswith('/logout'):
            with connect() as db: db.execute('DELETE FROM sessions WHERE token=?',(self.headers['Authorization'][7:],))
            return self.respond(200,{'status':'ok'})
        try: body=self.body()
        except Exception: return self.error(400,'invalid request body')
        try:
            p=subprocess.run([str(BIN)],input=body,text=True,capture_output=True,timeout=10); result=json.loads(p.stdout)
        except Exception: return self.error(500,'calculation process failed')
        if p.returncode==2: return self.respond(400,result)
        if p.returncode: return self.error(500,'calculation process failed')
        with connect() as db: db.execute('INSERT INTO works(user_id,datetime,input_json,result_json) VALUES(?,?,?,?)',(user['id'],stamp(),body,p.stdout))
        return self.respond(200,result)
if __name__=='__main__':
    print('Local test bench: http://127.0.0.1:18081',flush=True)
    ThreadingHTTPServer(('127.0.0.1',18081),Handler).serve_forever()

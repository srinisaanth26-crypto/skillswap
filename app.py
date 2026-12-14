"""SkillSwap Nexus — offline-ready student exchange platform, Python 3.9+."""
import argparse
import admin_console
import hashlib
import hmac
import json
import mimetypes
import os
import re
import secrets
import sqlite3
import socket
import time
from contextlib import contextmanager
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get('SKILLSWAP_DB', ROOT / 'data' / 'skillswap.db'))
DATABASE_URL = os.environ.get('DATABASE_URL', '')
if DATABASE_URL:
    import psycopg
    from pg_adapter import connect as pg_connect
    DATABASE_ERRORS = (sqlite3.Error, psycopg.Error, OSError)
    INTEGRITY_ERRORS = (sqlite3.IntegrityError, psycopg.errors.UniqueViolation)
else:
    DATABASE_ERRORS = (sqlite3.Error, OSError)
    INTEGRITY_ERRORS = (sqlite3.IntegrityError,)
SESSION_AGE = 7 * 86400
CATEGORIES = ['Technology', 'Design', 'Business', 'Languages', 'Creative', 'Academics', 'Other']

@contextmanager
def database():
    if DATABASE_URL:
        with pg_connect(DATABASE_URL) as conn:
            yield conn
        return
    DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), 240000).hex()
    return salt + ':' + digest


def password_ok(password, stored):
    return hmac.compare_digest(password_hash(password, stored.split(':')[0]), stored)


def init_db():
    with database() as c:
        if DATABASE_URL:
            c.execute('BEGIN IMMEDIATE')
        else:
            c.execute('PRAGMA journal_mode = WAL')
        c.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL, course TEXT NOT NULL, bio TEXT NOT NULL DEFAULT '',
            color TEXT NOT NULL DEFAULT 'mint', created INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS skills (
            id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            kind TEXT NOT NULL CHECK(kind IN ('teach','learn')), title TEXT NOT NULL COLLATE NOCASE,
            category TEXT NOT NULL, UNIQUE(user_id,kind,title));
        CREATE TABLE IF NOT EXISTS sessions (
            token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            expires INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS swaps (
            id INTEGER PRIMARY KEY, sender INTEGER NOT NULL REFERENCES users(id),
            receiver INTEGER NOT NULL REFERENCES users(id), offer TEXT NOT NULL, want TEXT NOT NULL,
            note TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','accepted','declined','cancelled','completed')),
            sender_done INTEGER NOT NULL DEFAULT 0, receiver_done INTEGER NOT NULL DEFAULT 0,
            created INTEGER NOT NULL, CHECK(sender != receiver));
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY, swap_id INTEGER NOT NULL REFERENCES swaps(id),
            sender INTEGER NOT NULL REFERENCES users(id), body TEXT NOT NULL, created INTEGER NOT NULL);
        CREATE INDEX IF NOT EXISTS swap_sender ON swaps(sender);
        CREATE INDEX IF NOT EXISTS swap_receiver ON swaps(receiver);
        CREATE INDEX IF NOT EXISTS message_swap ON messages(swap_id,id);
        ''')
        c.executescript(admin_console.SCHEMA)
        # Seed fictional profiles once, only into a new database.
        if os.environ.get('SKILLSWAP_PUBLIC') != '1' and c.execute('SELECT COUNT(*) FROM users').fetchone()[0] == 0:
            profiles = [
                ('Alex Morgan','demo@skillswap.local','B.Sc. AI & ML','Building intelligent products. I love learning by doing.','mint',['Python','AI & Machine Learning'],['UI/UX Design','Public Speaking']),
                ('Ananya Rao','ananya@skillswap.local','B.Des. · 2nd year','Designing intuitive experiences, one pixel at a time.','violet',['UI/UX Design','Figma'],['Python','Photography']),
                ('Arjun Kumar','arjun@skillswap.local','B.Tech. CSE · 3rd year','Full-stack enthusiast and hackathon regular.','blue',['Web Development','JavaScript'],['AI & Machine Learning','UI/UX Design']),
                ('Meera Shah','meera@skillswap.local','BBA · 2nd year','Helping students speak confidently and pitch clearly.','peach',['Public Speaking','Marketing'],['Python','Video Editing']),
                ('Kavin Raj','kavin@skillswap.local','B.Sc. Media · 2nd year','I make stories move through design and video.','mint',['Video Editing','Photography'],['Web Development','Marketing']),
                ('Diya Thomas','diya@skillswap.local','B.Sc. Maths · 1st year','Turning difficult maths into simple ideas.','violet',['Mathematics','Data Analysis'],['Python','Figma']),
                ('Rohan Patel','rohan@skillswap.local','B.A. English · 2nd year','Language learner, writer and friendly peer mentor.','blue',['English Communication','Content Writing'],['Public Speaking','Data Analysis']),
            ]
            categories = {'Python':'Technology','AI & Machine Learning':'Technology','Web Development':'Technology','JavaScript':'Technology','Data Analysis':'Technology','UI/UX Design':'Design','Figma':'Design','Photography':'Creative','Video Editing':'Creative','Public Speaking':'Business','Marketing':'Business','Mathematics':'Academics','English Communication':'Languages','Content Writing':'Creative'}
            for i,(name,email,course,bio,color,teach,learn) in enumerate(profiles):
                # Two explicit demo accounts allow a two-sided walkthrough; others are locked sample profiles.
                password = 'DemoSwap2026!' if i < 2 else secrets.token_urlsafe(32)
                uid = c.execute('INSERT INTO users(name,email,password,course,bio,color,created) VALUES(?,?,?,?,?,?,?)',(name,email,password_hash(password),course,bio,color,int(time.time()))).lastrowid
                c.executemany('INSERT INTO skills(user_id,kind,title,category) VALUES(?,?,?,?)',[(uid,k,s,categories[s]) for k,ss in [('teach',teach),('learn',learn)] for s in ss])


class APIError(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message


def field(data, key, limit, minimum=1):
    value = data.get(key, '')
    if not isinstance(value, str):
        raise APIError(400, 'Invalid ' + key)
    value = value.strip()
    if not minimum <= len(value) <= limit:
        raise APIError(400, f'{key.capitalize()} must contain {minimum}–{limit} characters.')
    return value


def profile(c, uid):
    row = c.execute('SELECT id,name,course,bio,color FROM users WHERE id=?',(uid,)).fetchone()
    if not row:
        raise APIError(404, 'Student not found.')
    result = dict(row)
    result['skills'] = [dict(s) for s in c.execute('SELECT id,kind,title,category FROM skills WHERE user_id=? ORDER BY id',(uid,))]
    result['completed'] = c.execute("SELECT COUNT(*) FROM swaps WHERE status='completed' AND (sender=? OR receiver=?)",(uid,uid)).fetchone()[0]
    return result


def match_score(me, other):
    """Explainable skill matching: 2 directions, each worth 50 points."""
    def titles(person, kind):
        return {s['title'].casefold() for s in person['skills'] if s['kind']==kind}
    learn = titles(me,'learn') & titles(other,'teach')
    teach = titles(me,'teach') & titles(other,'learn')
    return 50 * bool(learn) + 50 * bool(teach)


class Handler(BaseHTTPRequestHandler):
    server_version = 'SkillSwap/1.0'

    def respond(self, status, payload, cookie=None, content_type='application/json; charset=utf-8'):
        body = json.dumps(payload,ensure_ascii=False).encode() if isinstance(payload,(dict,list)) else payload
        self.send_response(status)
        self.send_header('Content-Type',content_type)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','same-origin')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        self.send_header('Cache-Control','no-store')
        if cookie is not None:
            self.send_header('Set-Cookie',cookie)
        self.end_headers()
        self.wfile.write(body)

    def body(self):
        try:
            length = int(self.headers.get('Content-Length','0'))
            if not 0 <= length <= 16384:
                raise APIError(413,'Request too large.')
            data = json.loads(self.rfile.read(length) or b'{}')
            if not isinstance(data,dict):
                raise ValueError()
            return data
        except (ValueError, UnicodeError):
            raise APIError(400,'Invalid JSON request.')

    def token(self):
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get('Cookie',''))
            return cookie['ss_session'].value if 'ss_session' in cookie else ''
        except Exception:
            return ''

    def uid(self,c):
        token = self.token()
        row = c.execute('SELECT user_id FROM sessions WHERE token=? AND expires>?',(hashlib.sha256(token.encode()).hexdigest(),int(time.time()))).fetchone()
        if not row:
            raise APIError(401,'Please sign in first.')
        if c.execute('SELECT 1 FROM suspended_users WHERE user_id=?',(row['user_id'],)).fetchone():
            raise APIError(403,'Account suspended.')
        return row['user_id']

    def new_session(self,c,uid):
        token = secrets.token_urlsafe(32)
        c.execute('DELETE FROM sessions WHERE expires<=?',(int(time.time()),))
        c.execute('INSERT INTO sessions VALUES(?,?,?)',(hashlib.sha256(token.encode()).hexdigest(),uid,int(time.time())+SESSION_AGE))
        return f'ss_session={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={SESSION_AGE}'

    def do_GET(self):
        self.dispatch('GET')

    def do_POST(self):
        self.dispatch('POST')

    def do_DELETE(self):
        self.dispatch('DELETE')

    def dispatch(self,method):
        path = urlsplit(self.path).path
        try:
            if not path.startswith('/api/'):
                if method != 'GET':
                    raise APIError(405,'Method not allowed.')
                files = {'/':'index.html','/static/app.js':'app.js','/static/style.css':'style.css','/favicon.svg':'favicon.svg','/admin':'admin.html','/admin/':'admin.html','/static/admin.js':'admin.js','/static/admin.css':'admin.css'}
                if path not in files:
                    raise APIError(404,'Not found.')
                file = ROOT / 'static' / files[path]
                self.respond(200,file.read_bytes(),content_type=mimetypes.guess_type(str(file))[0] or 'application/octet-stream')
                return
            if method != 'GET' and self.headers.get('X-SkillSwap') != '1':
                raise APIError(403,'Invalid request origin.')
            data = self.body() if method == 'POST' else {}
            with database() as c:
                if method != 'GET':
                    c.execute('BEGIN IMMEDIATE')
                result,cookie = self.api(c,method,path,data)
            self.respond(200,result,cookie)
        except APIError as e:
            self.respond(e.status,{'error':e.message})
        except DATABASE_ERRORS as e:
            print('Server error:',e)
            self.respond(500,{'error':'Server error. Please try again.'})

    def api(self,c,method,path,data):
        if path.startswith('/api/admin/'):
            return admin_console.api(self,c,method,path,data)
        if method=='GET' and path=='/api/health':
            return {'status':'ok','database':'PostgreSQL' if DATABASE_URL else 'SQLite','app':'SkillSwap Nexus'},None
        if method=='POST' and path in ('/api/login','/api/register','/api/demo'):
            if path=='/api/demo':
                email,password = 'demo@skillswap.local','DemoSwap2026!'
            else:
                email = field(data,'email',120).lower()
                password = data.get('password','')
                if not isinstance(password,str) or not 8<=len(password)<=128:
                    raise APIError(400,'Password must contain 8–128 characters.')
            if path=='/api/register':
                name,course = field(data,'name',60),field(data,'course',80)
                if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email):
                    raise APIError(400,'Enter a valid email address.')
                if c.execute('SELECT 1 FROM users WHERE email=?',(email,)).fetchone():
                    raise APIError(409,'This email is already registered.')
                uid = c.execute('INSERT INTO users(name,email,password,course,created) VALUES(?,?,?,?,?)',(name,email,password_hash(password),course,int(time.time()))).lastrowid
            else:
                user = c.execute('SELECT id,password FROM users WHERE email=?',(email,)).fetchone()
                if not user or not password_ok(password,user['password']):
                    raise APIError(401,'Incorrect email or password.')
                uid = user['id']
            if c.execute('SELECT 1 FROM suspended_users WHERE user_id=?',(uid,)).fetchone():
                raise APIError(403,'Account suspended.')
            return {'me':profile(c,uid)},self.new_session(c,uid)
        if method=='POST' and path=='/api/logout':
            c.execute('DELETE FROM sessions WHERE token=?',(hashlib.sha256(self.token().encode()).hexdigest(),))
            return {'ok':True},'ss_session=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0'
        uid = self.uid(c)
        if method=='GET' and path=='/api/me':
            return {'me':profile(c,uid)},None
        if method=='POST' and path=='/api/profile':
            c.execute('UPDATE users SET name=?,course=?,bio=? WHERE id=?',(field(data,'name',60),field(data,'course',80),field(data,'bio',300,0),uid))
            return {'me':profile(c,uid)},None
        if method=='GET' and path=='/api/discover':
            me = profile(c,uid)
            people = [profile(c,r['id']) for r in c.execute('SELECT id FROM users WHERE id != ? AND id NOT IN (SELECT user_id FROM suspended_users)',(uid,))]
            for p in people:
                p['match'] = match_score(me,p)
            return {'people':sorted(people,key=lambda p:(-p['match'],p['name']))},None
        if method=='POST' and path=='/api/skills':
            kind,title,category = field(data,'kind',5),field(data,'title',50),field(data,'category',20)
            if kind not in ('teach','learn') or category not in CATEGORIES:
                raise APIError(400,'Choose a valid skill type and category.')
            if c.execute('SELECT COUNT(*) FROM skills WHERE user_id=?',(uid,)).fetchone()[0]>=30:
                raise APIError(400,'Maximum 30 skills per profile.')
            try:
                c.execute('INSERT INTO skills(user_id,kind,title,category) VALUES(?,?,?,?)',(uid,kind,title,category))
            except INTEGRITY_ERRORS:
                raise APIError(409,'That skill is already in your list.')
            return {'me':profile(c,uid)},None
        m = re.fullmatch(r'/api/skills/(\d+)',path)
        if method=='DELETE' and m:
            if not c.execute('DELETE FROM skills WHERE id=? AND user_id=?',(int(m[1]),uid)).rowcount:
                raise APIError(404,'Skill not found.')
            return {'me':profile(c,uid)},None
        if method=='GET' and path=='/api/swaps':
            rows = c.execute('''SELECT s.*,a.name AS sender_name,b.name AS receiver_name FROM swaps s
                JOIN users a ON a.id=s.sender JOIN users b ON b.id=s.receiver
                WHERE s.sender=? OR s.receiver=? ORDER BY s.id DESC''',(uid,uid))
            return {'swaps':[dict(r) for r in rows]},None
        if method=='POST' and path=='/api/swaps':
            receiver = data.get('receiver')
            if type(receiver) is not int or receiver==uid:
                raise APIError(400,'Choose another student.')
            profile(c,receiver)
            if c.execute('SELECT 1 FROM suspended_users WHERE user_id=?',(receiver,)).fetchone():
                raise APIError(403,'Student is not available.')
            offer,want,note = field(data,'offer',50),field(data,'want',50),field(data,'note',300,0)
            for who,skill in [(uid,offer),(receiver,want)]:
                if not c.execute("SELECT 1 FROM skills WHERE user_id=? AND kind='teach' AND LOWER(title)=LOWER(?)",(who,skill)).fetchone():
                    raise APIError(400,'Both selected skills must be offered by their owners.')
            if c.execute("SELECT 1 FROM swaps WHERE status IN ('pending','accepted') AND ((sender=? AND receiver=? AND offer=? AND want=?) OR (sender=? AND receiver=? AND offer=? AND want=?))",(uid,receiver,offer,want,receiver,uid,want,offer)).fetchone():
                raise APIError(409,'An active request already exists for this exchange.')
            sid = c.execute('INSERT INTO swaps(sender,receiver,offer,want,note,created) VALUES(?,?,?,?,?,?)',(uid,receiver,offer,want,note,int(time.time()))).lastrowid
            return {'id':sid},None
        m = re.fullmatch(r'/api/swaps/(\d+)/(action|messages)',path)
        if m:
            sid,section = int(m[1]),m[2]
            s = c.execute('SELECT * FROM swaps WHERE id=? AND (sender=? OR receiver=?)',(sid,uid,uid)).fetchone()
            if not s:
                raise APIError(404,'Exchange not found.')
            if section=='action' and method=='POST':
                action = data.get('action')
                if s['status']=='pending' and uid==s['receiver'] and action in ('accept','decline'):
                    c.execute('UPDATE swaps SET status=? WHERE id=?',('accepted' if action=='accept' else 'declined',sid))
                elif s['status']=='pending' and uid==s['sender'] and action=='cancel':
                    c.execute("UPDATE swaps SET status='cancelled' WHERE id=?",(sid,))
                elif s['status']=='accepted' and action=='complete':
                    col = 'sender_done' if uid==s['sender'] else 'receiver_done'
                    c.execute(f'UPDATE swaps SET {col}=1 WHERE id=?',(sid,))
                    c.execute("UPDATE swaps SET status='completed' WHERE id=? AND sender_done=1 AND receiver_done=1",(sid,))
                else:
                    raise APIError(409,'This action is not available for the current exchange.')
                return {'ok':True},None
            if section=='messages' and method=='GET':
                rows = c.execute('SELECT m.*,u.name FROM messages m JOIN users u ON u.id=m.sender WHERE swap_id=? ORDER BY m.id',(sid,))
                return {'messages':[dict(r) for r in rows]},None
            if section=='messages' and method=='POST':
                if s['status']!='accepted':
                    raise APIError(409,'Messages are available during accepted exchanges.')
                c.execute('INSERT INTO messages(swap_id,sender,body,created) VALUES(?,?,?,?)',(sid,uid,field(data,'body',1000),int(time.time())))
                return {'ok':True},None
        raise APIError(404,'API route not found.')


def local_network_ip():
    """Discover the IPv4 address used by the default route; sends no packets."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(('192.0.2.1', 80))
            return sock.getsockname()[0]
    except OSError:
        return None


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host',default='127.0.0.1')
    parser.add_argument('--port',type=int,default=8000)
    parser.add_argument('--lan',action='store_true',help='Allow access on trusted local Wi-Fi')
    args=parser.parse_args()
    if args.lan:
        args.host = '0.0.0.0'
    init_db()
    server=ThreadingHTTPServer((args.host,args.port),Handler)
    port = server.server_port
    print(f'Open on this computer: http://127.0.0.1:{port}',flush=True)
    if args.host == '0.0.0.0':
        ip = local_network_ip()
        if ip:
            print(f'Open on phones and other computers: http://{ip}:{port}',flush=True)
        else:
            print('Find your Wi-Fi IPv4 address in network settings; open http://YOUR_IP:'+str(port),flush=True)
        print('Trusted local Wi-Fi only. Use test accounts; HTTP is not encrypted.',flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nServer stopped.')
    finally:
        server.server_close()

if __name__=='__main__':
    main()

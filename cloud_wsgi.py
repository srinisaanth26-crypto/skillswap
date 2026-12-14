"""WSGI entry point for the SkillSwap Nexus platform (Render)."""
import json
import mimetypes
import os
import sqlite3
import threading
import time
from http import HTTPStatus

os.environ['SKILLSWAP_PUBLIC'] = '1'
if os.environ.get('RENDER') == 'true' and not os.environ.get('DATABASE_URL'):
    raise RuntimeError('DATABASE_URL is required on Render. Connect PostgreSQL first.')
import app

app.init_db()

# Dedicated fictional demonstration profiles, with salted password hashes only.
# Never overwrite an existing account or its skills.
def provision_demo_profiles():
    profiles = [
        ('Alex Morgan (Demo)', 'nexus.demo01@example.com', 'b1eb26c63fce96032768a71fa9b3c384:16eb291d55c2c57bd0c58236e9853ad9a7168da24dd403273ee97d1ee1851941', 'AI & ML', 'Python', 'Technology', 'UI/UX Design', 'Design'),
        ('Ananya Rao (Demo)', 'nexus.demo02@example.com', 'ce9fedec5374e9a7a0f62703f0e9b787:3183385440ffdd1c4cd5abc7170d6a929982557492927917ab8daeef2811fa50', 'Design', 'UI/UX Design', 'Design', 'Python', 'Technology'),
        ('Arjun Kumar (Demo)', 'nexus.demo03@example.com', '08ea9e092407dfdf67dd7da7a419909e:088ac130f583ae2159371ebd3f3ce26416d1ca92cde97318fac20c4d2e6c63c2', 'Computer Science', 'Web Development', 'Technology', 'Video Editing', 'Creative'),
        ('Meera Shah (Demo)', 'nexus.demo04@example.com', 'c9e59235f9dd5d6f1dc42e6b9a92a6e8:66bfe06a9801af970b35a7d57b733ca644611dda42e30369e0b487af94a24bd2', 'Business Administration', 'Public Speaking', 'Business', 'Python', 'Technology'),
        ('Kavin Raj (Demo)', 'nexus.demo05@example.com', '79ab6279def27c1f7377fbac1586b01a:dc9a304b749db11c4cf3f9be2992f12d1a39531ea407b09f671d0104e0574faa', 'Media Studies', 'Video Editing', 'Creative', 'Web Development', 'Technology'),
    ]
    verified = 0
    with app.database() as c:
        c.execute('BEGIN IMMEDIATE')
        for name, email, hashed, course, teach, teach_cat, learn, learn_cat in profiles:
            row = c.execute('SELECT id,password FROM users WHERE email=?', (email,)).fetchone()
            if row is None:
                uid = c.execute('INSERT INTO users(name,email,password,course,bio,created) VALUES(?,?,?,?,?,?)',
                                (name,email,hashed,course,'Fictional demo profile for exploring SkillSwap.',int(time.time()))).lastrowid
                c.executemany('INSERT INTO skills(user_id,kind,title,category) VALUES(?,?,?,?)',
                              [(uid,'teach',teach,teach_cat),(uid,'learn',learn,learn_cat)])
                row = c.execute('SELECT id,password FROM users WHERE email=?', (email,)).fetchone()
            if row is not None and row['password'] == hashed:
                verified += 1
    print(f'SkillSwap demo profiles: {verified}/5 verified in database', flush=True)


if app.DATABASE_URL:
    provision_demo_profiles()

# Per-worker, bounded, basic abuse prevention for authentication endpoints.
_attempts = {}
_lock = threading.Lock()


def allowed(ip):
    now = time.monotonic()
    with _lock:
        for key, (start, _) in list(_attempts.items()):
            if now - start >= 60:
                del _attempts[key]
        if ip not in _attempts and len(_attempts) >= 4096:
            return False
        start, count = _attempts.get(ip, (now, 0))
        if count >= 12:
            return False
        _attempts[ip] = (start, count + 1)
        return True


class Request:
    token = app.Handler.token
    uid = app.Handler.uid
    new_session = app.Handler.new_session
    api = app.Handler.api

    def __init__(self, environ):
        self.headers = {'Cookie': environ.get('HTTP_COOKIE', '')}


def application(environ, start_response):
    def respond(status, payload, cookie=None, content_type='application/json; charset=utf-8'):
        body = json.dumps(payload, ensure_ascii=False).encode() if isinstance(payload, dict) else payload
        headers = [('Content-Type', content_type), ('Content-Length', str(len(body))),
                   ('X-Content-Type-Options', 'nosniff'), ('Referrer-Policy', 'same-origin'),
                   ('X-Frame-Options', 'DENY'), ('Cache-Control', 'no-store'),
                   ('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")]
        if cookie:
            headers.append(('Set-Cookie', cookie + '; Secure'))
        start_response(f'{status} {HTTPStatus(status).phrase}', headers)
        return [body]

    method = environ.get('REQUEST_METHOD', 'GET')
    path = environ.get('PATH_INFO', '/')
    try:
        if not path.startswith('/api/'):
            if method != 'GET':
                raise app.APIError(405, 'Method not allowed.')
            files = {'/': 'index.html', '/static/app.js': 'app.js', '/static/style.css': 'style.css', '/favicon.svg': 'favicon.svg'}
            if path not in files:
                raise app.APIError(404, 'Not found.')
            file = app.ROOT / 'static' / files[path]
            body = file.read_bytes()
            if path == '/static/app.js':
                # Never advertise the shared local-only demonstration login online.
                body = body.replace(b'<button class="btn outline" data-action="demo">Explore demo account \xe2\x86\x97</button><p class="hint">Demo profiles are fictional and included for judging.</p>', b'<p class="hint">Protect your privacy. Avoid sharing sensitive personal information.</p>')
            return respond(200, body, content_type=mimetypes.guess_type(str(file))[0] or 'application/octet-stream')
        if method not in ('GET', 'POST', 'DELETE'):
            raise app.APIError(405, 'Method not allowed.')
        if method != 'GET' and environ.get('HTTP_X_SKILLSWAP') != '1':
            raise app.APIError(403, 'Invalid request origin.')
        if path == '/api/demo':
            raise app.APIError(404, 'Shared demo login is disabled online.')
        data = {}
        if method == 'POST':
            try:
                length = int(environ.get('CONTENT_LENGTH') or '0')
                if not 0 <= length <= 16384:
                    raise app.APIError(413, 'Request too large.')
                data = json.loads(environ['wsgi.input'].read(length) or b'{}')
                if not isinstance(data, dict):
                    raise ValueError()
            except (ValueError, UnicodeError):
                raise app.APIError(400, 'Invalid JSON request.')
        if method == 'POST' and path in ('/api/login', '/api/register'):
            if not allowed(environ.get('REMOTE_ADDR', 'unknown')):
                raise app.APIError(429, 'Too many attempts. Try again shortly.')
            if str(data.get('email', '')).strip().lower().endswith('@skillswap.local'):
                raise app.APIError(403, 'Local demonstration accounts are disabled online.')
        with app.database() as c:
            if method != 'GET':
                c.execute('BEGIN IMMEDIATE')
            result, cookie = Request(environ).api(c, method, path, data)
        return respond(200, result, cookie)
    except app.APIError as error:
        return respond(error.status, {'error': error.message})
    except app.DATABASE_ERRORS as error:
        print('Cloud error:', error, flush=True)
        return respond(500, {'error': 'Server error. Please try again.'})

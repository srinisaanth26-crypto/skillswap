"""WSGI entry point for a small public hackathon pilot (Render)."""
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
            files = {'/': 'index.html', '/static/app.js': 'app.js', '/static/style.css': 'style.css', '/favicon.svg': 'favicon.svg', '/admin': 'admin.html', '/admin/': 'admin.html', '/static/admin.js': 'admin.js', '/static/admin.css': 'admin.css'}
            if path not in files:
                raise app.APIError(404, 'Not found.')
            file = app.ROOT / 'static' / files[path]
            body = file.read_bytes()
            if path == '/static/app.js':
                # Never advertise the shared local-only demonstration login online.
                body = body.replace(b'<button class="btn outline" data-action="demo">Explore demo account \xe2\x86\x97</button><p class="hint">Demo profiles are fictional and included for judging.</p>', b'<p class="hint">Hackathon pilot: use a test account and avoid sharing sensitive information.</p>')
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

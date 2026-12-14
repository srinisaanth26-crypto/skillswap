"""Separate administrator authentication and moderation for SkillSwap."""
import hashlib
import hmac
import os
import secrets
import threading
import time
from http.cookies import SimpleCookie

SCHEMA = """
CREATE TABLE IF NOT EXISTS admin_sessions (
    token TEXT PRIMARY KEY, expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS suspended_users (
    user_id INTEGER NOT NULL PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS admin_audit (
    id INTEGER PRIMARY KEY, action TEXT NOT NULL, target INTEGER NOT NULL,
    created INTEGER NOT NULL);
"""
AGE = 3600
_lock = threading.Lock()
_attempts = []

def configured():
    p = os.environ.get('SKILLSWAP_ADMIN_PASSWORD', '')
    return p if len(p) >= 16 else ''

def key(password, token):
    return hmac.new(password.encode(), token.encode(), hashlib.sha256).hexdigest()

def token_of(request):
    try:
        cookies = SimpleCookie(request.headers.get('Cookie', ''))
        return cookies['ss_admin'].value if 'ss_admin' in cookies else ''
    except Exception:
        return ''

def cookie(token, age):
    return f'ss_admin={token}; Path=/api/admin/; HttpOnly; SameSite=Strict; Max-Age={age}'

def rate_allowed():
    now = time.monotonic()
    with _lock:
        _attempts[:] = [t for t in _attempts if now-t < 60]
        if len(_attempts) >= 8:
            return False
        _attempts.append(now)
        return True

def api(request, c, method, path, data):
    from app import APIError
    password = configured()
    if not password:
        raise APIError(503, 'Admin access is not configured.')
    now = int(time.time())
    if method == 'POST' and path == '/api/admin/login':
        if not rate_allowed():
            raise APIError(429, 'Too many attempts. Try again in one minute.')
        supplied = data.get('password')
        if not isinstance(supplied, str) or len(supplied)>512 or not hmac.compare_digest(supplied.encode(), password.encode()):
            raise APIError(401, 'Incorrect administrator password.')
        token = secrets.token_urlsafe(32)
        c.execute('DELETE FROM admin_sessions WHERE expires<=?', (now,))
        c.execute('INSERT INTO admin_sessions(token,expires) VALUES(?,?)', (key(password,token),now+AGE))
        return {'ok': True}, cookie(token, AGE)
    digest = key(password, token_of(request))
    if not c.execute('SELECT 1 FROM admin_sessions WHERE token=? AND expires>?', (digest,now)).fetchone():
        raise APIError(401, 'Administrator login required.')
    if method == 'POST' and path == '/api/admin/logout':
        c.execute('DELETE FROM admin_sessions WHERE token=?', (digest,))
        return {'ok':True}, cookie('',0)
    if method == 'GET' and path == '/api/admin/dashboard':
        counts = {}
        for table in ('users','skills','swaps','suspended_users'):
            counts[table] = c.execute('SELECT COUNT(*) FROM '+table).fetchone()[0]
        counts['completed'] = c.execute("SELECT COUNT(*) FROM swaps WHERE status='completed'").fetchone()[0]
        counts['pending'] = c.execute("SELECT COUNT(*) FROM swaps WHERE status='pending'").fetchone()[0]
        users = [dict(r) for r in c.execute('SELECT u.id,u.name,u.email,u.course,u.created,CASE WHEN s.user_id IS NULL THEN 0 ELSE 1 END AS suspended FROM users u LEFT JOIN suspended_users s ON u.id=s.user_id ORDER BY u.id DESC LIMIT 200')]
        swaps = [dict(r) for r in c.execute('SELECT s.id,s.offer,s.want,s.status,a.name AS sender,b.name AS receiver FROM swaps s JOIN users a ON a.id=s.sender JOIN users b ON b.id=s.receiver ORDER BY s.id DESC LIMIT 200')]
        audit = [dict(r) for r in c.execute('SELECT action,target,created FROM admin_audit ORDER BY id DESC LIMIT 100')]
        return {'counts':counts,'users':users,'swaps':swaps,'audit':audit},None
    if method == 'POST' and path == '/api/admin/moderate':
        target, action = data.get('id'), data.get('action')
        if type(target) is not int or not 0 < target < 2147483647:
            raise APIError(400,'Invalid target.')
        if action in ('suspend','restore'):
            if not c.execute('SELECT 1 FROM users WHERE id=?',(target,)).fetchone():
                raise APIError(404,'Student not found.')
            if action == 'suspend':
                if not c.execute('SELECT 1 FROM suspended_users WHERE user_id=?',(target,)).fetchone():
                    c.execute('INSERT INTO suspended_users(user_id) VALUES(?)',(target,))
                c.execute('DELETE FROM sessions WHERE user_id=?',(target,))
            else:
                c.execute('DELETE FROM suspended_users WHERE user_id=?',(target,))
        elif action == 'cancel_swap':
            if not c.execute("UPDATE swaps SET status='cancelled' WHERE id=? AND status IN ('pending','accepted')",(target,)).rowcount:
                raise APIError(409,'Exchange is not active.')
        else:
            raise APIError(400,'Invalid moderation action.')
        c.execute('INSERT INTO admin_audit(action,target,created) VALUES(?,?,?)',(action,target,now))
        return {'ok':True},None
    raise APIError(404,'Admin route not found.')

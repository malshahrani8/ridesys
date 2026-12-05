import secrets
from functools import wraps
from flask import session, g, redirect, url_for, request, abort, jsonify
from markupsafe import Markup
from .extensions import db
from .models import User, Setting, Rating, Notification
from .translations import TRANSLATIONS


def t(key):
    lang = getattr(g, 'lang', 'ar')
    return TRANSLATIONS.get(lang, {}).get(key) or TRANSLATIONS['en'].get(key) or key


def tr_lang(lang, key, **fmt):
    s = TRANSLATIONS.get(lang, {}).get(key) or TRANSLATIONS['en'].get(key) or key
    try:
        return s.format(**fmt) if fmt else s
    except (KeyError, IndexError):
        return s


def all_strings():
    d = dict(TRANSLATIONS['en'])
    d.update(TRANSLATIONS.get(getattr(g, 'lang', 'ar'), {}))
    return d


def get_setting(key, default=''):
    if not hasattr(g, '_settings'):
        try:
            g._settings = {s.key: s.value for s in Setting.query.all()}
        except Exception:
            g._settings = {}
    return g._settings.get(key, default)


def get_float(key, default=0.0):
    try:
        return float(get_setting(key, str(default)))
    except (TypeError, ValueError):
        return default


def get_csv(key, default=''):
    out = []
    for part in (get_setting(key, default) or '').split(','):
        try:
            v = float(part.strip())
            if v > 0:
                out.append(int(v) if v == int(v) else v)
        except ValueError:
            pass
    return out


def set_setting(key, value):
    s = db.session.get(Setting, key)
    if s:
        s.value = str(value)
    else:
        db.session.add(Setting(key=key, value=str(value)))
    if hasattr(g, '_settings'):
        del g._settings


def money(v):
    if v is None:
        return '—'
    return f"{float(v):,.2f} {get_setting('currency', 'ر.س')}".strip()


def indicative(distance):
    if not distance:
        return None
    return round(get_float('base_fare') + get_float('per_km') * float(distance), 2)


def driver_rating(driver_id):
    avg, cnt = db.session.query(db.func.avg(Rating.stars), db.func.count(Rating.id)) \
        .filter(Rating.driver_id == driver_id).one()
    return (round(float(avg), 1) if avg else None), int(cnt or 0)


def role_home(u):
    return url_for({'passenger': 'passenger.home', 'driver': 'driver.dashboard',
                    'admin': 'admin.dashboard'}.get(u.role, 'main.index'))


def jerr(msg_key, code=400):
    return jsonify(ok=False, msg=msg_key), code


def login_required(f):
    @wraps(f)
    def w(*a, **k):
        if not g.get('user'):
            if request.path.startswith('/api/'):
                return jerr('forbidden', 401)
            return redirect(url_for('auth.login', next=request.path))
        return f(*a, **k)
    return w


def role_required(*roles):
    def deco(f):
        @wraps(f)
        def w(*a, **k):
            u = g.get('user')
            if not u:
                if request.path.startswith('/api/'):
                    return jerr('forbidden', 401)
                return redirect(url_for('auth.login', next=request.path))
            if u.role not in roles:
                if request.path.startswith('/api/'):
                    return jerr('forbidden', 403)
                abort(403)
            return f(*a, **k)
        return w
    return deco


def csrf_token():
    if 'csrf' not in session:
        session['csrf'] = secrets.token_hex(16)
    return session['csrf']


def csrf_input():
    return Markup(f'<input type="hidden" name="csrf_token" value="{csrf_token()}">')


def notify(user_id, kind, title_key, body_key=None, ride_id=None, url='', **fmt):
    """إشعار داخل النظام بلغة المستلم + Web Push اختياري (best-effort)."""
    u = db.session.get(User, user_id)
    if not u or not u.is_active:
        return
    lang = u.lang or 'ar'
    title = tr_lang(lang, title_key)
    body = tr_lang(lang, body_key, **fmt) if body_key else ''
    n = Notification(user_id=user_id, kind=kind, title=title[:120],
                     body=body[:250], url=url[:200], ride_id=ride_id)
    db.session.add(n)
    try:
        from .push import send_push
        send_push(user_id, title, body, url)
    except Exception:
        pass
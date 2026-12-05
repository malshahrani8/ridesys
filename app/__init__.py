import os
from flask import Flask, session, request, g, abort, render_template
from .extensions import db


def create_app():
    app = Flask(__name__)
    app.config.from_object('config.Config')
    os.makedirs(app.config['INSTANCE_DIR'], exist_ok=True)
    os.environ.setdefault('APP_TZ', app.config['TIMEZONE'])
    db.init_app(app)

    from . import models  # noqa
    from .helpers import (t, all_strings, csrf_token, csrf_input, money,
                          get_setting, get_float, jerr)
    from .utils import fmt_dt
    from .models import User
    from .payments import debt_enabled

    @app.before_request
    def load_ctx():
        g.user = None
        uid = session.get('uid')
        if uid:
            u = db.session.get(User, uid)
            if u and u.is_active:
                g.user = u
            else:
                session.pop('uid', None)
        g.lang = session.get('lang') or (g.user.lang if g.user else 'ar')
        if request.method == 'POST':
            sent = request.form.get('csrf_token') or request.headers.get('X-CSRF-Token')
            if not sent or sent != session.get('csrf'):
                if request.path.startswith('/api/'):
                    return jerr('invalid_input', 400)
                abort(400)

    @app.context_processor
    def inject():
        cfg = app.config
        return dict(
            _=t, lang=g.get('lang', 'ar'), current_user=g.get('user'),
            csrf_token=csrf_token, csrf_input=csrf_input, money=money,
            i18n_dict=all_strings(), currency=get_setting('currency', 'ر.س'),
            app_config={
                'userId': g.user.id if g.get('user') else None,
                'lang': g.get('lang', 'ar'),
                'vapidPublicKey': cfg['PUSH_VAPID_PUBLIC_KEY'],
                'map': {'lat': get_float('map_lat', cfg['MAP_LAT']),
                        'lng': get_float('map_lng', cfg['MAP_LNG']),
                        'zoom': int(get_float('map_zoom', cfg['MAP_ZOOM']))},
                'debtEnabled': debt_enabled(),
            })

    app.add_template_filter(lambda v: fmt_dt(v) or '—', 'dt')

    from .views.main import bp as main_bp
    from .views.auth import bp as auth_bp
    from .views.passenger import bp as passenger_bp
    from .views.driver import bp as driver_bp
    from .views.admin import bp as admin_bp
    from .views.api import bp as api_bp
    for b in (main_bp, auth_bp, passenger_bp, driver_bp, admin_bp, api_bp):
        app.register_blueprint(b)

    for code, key in ((400, 'invalid_input'), (403, 'forbidden'),
                      (404, 'not_found'), (500, 'error')):
        def handler(e, c=code, k=key):
            return render_template('error.html', code=c, msg=k), c
        app.register_error_handler(code, handler)

    return app
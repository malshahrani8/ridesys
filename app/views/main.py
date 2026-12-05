import os
from flask import (Blueprint, render_template, redirect, session, request, g,
                   url_for, send_from_directory, current_app)
from ..extensions import db
from ..models import Notification
from ..helpers import role_home, login_required

bp = Blueprint('main', __name__)


@bp.get('/')
def index():
    if g.get('user'):
        return redirect(role_home(g.user))
    return render_template('index.html')


@bp.get('/lang/<code>')
def set_lang(code):
    if code in ('ar', 'en', 'ur'):
        session['lang'] = code
        if g.get('user'):
            g.user.lang = code
            db.session.commit()
    ref = request.referrer or ''
    return redirect(ref if ref.startswith(request.host_url) else url_for('main.index'))


@bp.get('/notifications')
@login_required
def notifications_page():
    items = Notification.query.filter_by(user_id=g.user.id) \
        .order_by(Notification.id.desc()).limit(100).all()
    return render_template('notifications.html', items=items)


@bp.get('/sw.js')
def sw():
    resp = send_from_directory(os.path.join(current_app.static_folder, 'js'),
                               'sw.js', mimetype='application/javascript')
    resp.headers['Service-Worker-Allowed'] = '/'
    resp.headers['Cache-Control'] = 'no-cache'
    return resp
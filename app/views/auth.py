from flask import (Blueprint, render_template, request, redirect, session,
                   flash, url_for, g)
from ..extensions import db
from ..models import User, Driver
from ..helpers import role_home

bp = Blueprint('auth', __name__)


@bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        phone = request.form.get('phone', '').strip()
        u = User.query.filter_by(phone=phone).first()
        if not u or not u.check_password(request.form.get('password', '')):
            flash('invalid_credentials')
            return render_template('auth/login.html')
        if not u.is_active:
            flash('account_disabled')
            return render_template('auth/login.html')
        session.clear()
        session['uid'] = u.id
        session['lang'] = u.lang
        nxt = request.args.get('next', '')
        if nxt.startswith('/') and not nxt.startswith('//'):
            return redirect(nxt)
        return redirect(role_home(u))
    return render_template('auth/login.html')


@bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()[:80]
        phone = request.form.get('phone', '').strip()[:20]
        pw = request.form.get('password', '')
        role = request.form.get('role', 'passenger')
        if role not in ('passenger', 'driver'):
            role = 'passenger'
        if not name or not phone:
            flash('fill_required')
            return render_template('auth/register.html')
        if len(pw) < 4:
            flash('password_short')
            return render_template('auth/register.html')
        if User.query.filter_by(phone=phone).first():
            flash('phone_exists')
            return render_template('auth/register.html')
        u = User(name=name, phone=phone, role=role, lang=session.get('lang', 'ar'))
        u.set_password(pw)
        db.session.add(u)
        db.session.flush()
        if role == 'driver':
            db.session.add(Driver(
                user_id=u.id,
                car_model=request.form.get('car_model', '').strip()[:60],
                car_color=request.form.get('car_color', '').strip()[:30],
                plate=request.form.get('plate', '').strip()[:20]))
        db.session.commit()
        session.clear()
        session['uid'] = u.id
        session['lang'] = u.lang
        flash('registered_ok')
        if role == 'driver':
            flash('not_approved_msg')
        return redirect(role_home(u))
    return render_template('auth/register.html')


@bp.get('/logout')
def logout():
    session.clear()
    flash('logged_out')
    return redirect(url_for('main.index'))
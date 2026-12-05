from flask import (Blueprint, render_template, request, redirect, flash,
                   url_for, g)
from ..extensions import db
from ..models import User, Driver, Ride
from ..helpers import role_required, get_setting, get_float, set_setting, notify
from .. import payments

bp = Blueprint('admin', __name__, url_prefix='/admin')
FLOAT_KEYS = ('base_fare', 'per_km', 'min_offer', 'max_offer', 'commission_pct',
              'map_lat', 'map_lng', 'map_zoom', 'debt_limit')
TEXT_KEYS = ('currency', 'quick_amounts', 'eta_options',
             'bank_name', 'bank_iban', 'bank_account_name')


@bp.get('/')
@role_required('admin')
def dashboard():
    total = Ride.query.count()
    done = Ride.query.filter_by(status='completed').all()
    gross = sum(r.final_price or 0 for r in done)
    revenue = round(gross * get_float('commission_pct', 10) / 100, 2)
    rate = round(len(done) * 100 / total) if total else 0
    recent = Ride.query.order_by(Ride.id.desc()).limit(15).all()
    return render_template('admin/dashboard.html', total=total, rate=rate,
                           revenue=revenue, debt_total=payments.debt_total(),
                           users=User.query.filter(User.role != 'admin').count(),
                           pending=Driver.query.filter_by(is_approved=False).count(),
                           recent=recent)


@bp.get('/users')
@role_required('admin')
def users():
    return render_template('admin/users.html',
                           users=User.query.order_by(User.id.desc()).all())


@bp.post('/users/<int:uid>/toggle_active')
@role_required('admin')
def toggle_active(uid):
    u = User.query.get_or_404(uid)
    if u.id == g.user.id:
        flash('cannot_disable_self')
    else:
        u.is_active = not u.is_active
        if u.driver and not u.is_active:
            u.driver.is_available = False
        db.session.commit()
        flash('user_updated')
    return redirect(url_for('admin.users'))


@bp.post('/users/<int:uid>/toggle_approve')
@role_required('admin')
def toggle_approve(uid):
    u = User.query.get_or_404(uid)
    if u.driver:
        u.driver.is_approved = not u.driver.is_approved
        if not u.driver.is_approved:
            u.driver.is_available = False
        db.session.commit()
        flash('user_updated')
    return redirect(url_for('admin.users'))


@bp.get('/rides')
@role_required('admin')
def rides():
    return render_template('admin/rides.html',
                           rides=Ride.query.order_by(Ride.id.desc()).limit(200).all())


@bp.post('/rides/<int:rid>/cancel')
@role_required('admin')
def cancel_ride(rid):
    r = Ride.query.get_or_404(rid)
    if r.status not in ('completed', 'cancelled'):
        r.status = 'cancelled'
        for b in r.bids:
            if b.status == 'pending':
                b.status = 'rejected'
        notify(r.passenger_id, 'cancelled', 'n_cancelled', 'n_cancelled_b',
               ride_id=r.id, url=f'/p/ride/{r.id}', pickup=r.pickup, dropoff=r.dropoff)
        if r.driver:
            notify(r.driver.user_id, 'cancelled', 'n_cancelled', 'n_cancelled_b',
                   ride_id=r.id, url='/d/', pickup=r.pickup, dropoff=r.dropoff)
        payments.cancel_payment(r)
        db.session.commit()
        flash('ride_cancelled')
    return redirect(url_for('admin.rides'))


@bp.post('/rides/<int:rid>/confirm_payment')
@role_required('admin')
def confirm_payment(rid):
    r = Ride.query.get_or_404(rid)
    if payments.confirm_payment(r, request.form.get('ref', '')):
        db.session.commit()
        flash('debt_settled' if r.payment_method == 'debt' else 'payment_confirmed')
    else:
        flash('invalid_input')
    return redirect(url_for('admin.rides'))


@bp.get('/debts')
@role_required('admin')
def debts():
    rows = Ride.query.filter(Ride.payment_method == 'debt',
                             Ride.payment_status == 'debt_pending',
                             Ride.status != 'cancelled') \
        .order_by(Ride.passenger_id, Ride.id.desc()).all()
    summary = {}
    for r in rows:
        s = summary.setdefault(r.passenger_id,
                               {'user': r.passenger, 'count': 0, 'total': 0.0})
        s['count'] += 1
        s['total'] = round(s['total'] + (r.final_price or 0), 2)
    return render_template('admin/debts.html', rows=rows,
                           summary=sorted(summary.values(), key=lambda x: -x['total']),
                           total=payments.debt_total(),
                           limit=payments.debt_limit(),
                           enabled=payments.debt_enabled())


@bp.post('/debts/<int:rid>/settle')
@role_required('admin')
def settle_debt(rid):
    r = Ride.query.get_or_404(rid)
    if r.payment_method != 'debt':
        flash('invalid_input')
    elif payments.confirm_payment(r, request.form.get('ref', '')):
        db.session.commit()
        flash('debt_settled')
    else:
        flash('invalid_input')
    return redirect(url_for('admin.debts'))


@bp.route('/settings', methods=['GET', 'POST'])
@role_required('admin')
def settings():
    if request.method == 'POST':
        try:
            for k in FLOAT_KEYS:
                v = float(request.form.get(k, 0))
                if v < 0 and k not in ('map_lat', 'map_lng'):
                    raise ValueError
                if k == 'commission_pct' and v > 100:
                    raise ValueError
                if k == 'map_zoom' and not (1 <= v <= 19):
                    raise ValueError
                set_setting(k, v)
            for k in TEXT_KEYS:
                set_setting(k, request.form.get(k, '').strip()[:100])
            set_setting('debt_enabled', 1 if request.form.get('debt_enabled') == 'on' else 0)
            set_setting('currency', 'ر.س')  # عملة موحدة إلزامية
            db.session.commit()
            flash('settings_saved')
        except ValueError:
            flash('invalid_input')
        return redirect(url_for('admin.settings'))
    s = {k: get_setting(k) for k in FLOAT_KEYS + TEXT_KEYS}
    s['debt_enabled'] = payments.debt_enabled()
    return render_template('admin/settings.html', s=s)
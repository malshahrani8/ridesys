from flask import (Blueprint, render_template, request, redirect, flash,
                   url_for, g, abort)
from ..extensions import db
from ..models import Ride, Rating, Place, Driver, ACTIVE_STATUSES
from ..helpers import (role_required, login_required, get_float, notify,
                       indicative)
from ..utils import app_now, parse_dt, parse_coord
from .. import payments

bp = Blueprint('passenger', __name__, url_prefix='/p')


@bp.get('/')
@role_required('passenger')
def home():
    u = g.user
    active = Ride.query.filter(Ride.passenger_id == u.id,
                               Ride.status.in_(ACTIVE_STATUSES)) \
        .order_by(Ride.id.desc()).first()
    recent = Ride.query.filter(Ride.passenger_id == u.id,
                               ~Ride.status.in_(ACTIVE_STATUSES)) \
        .order_by(Ride.id.desc()).limit(10).all()
    debt_ok, debt_err = payments.can_use_debt(u.id, 0)
    return render_template('passenger/home.html', active=active, recent=recent,
                           places=u.places, base=get_float('base_fare'),
                           perkm=get_float('per_km'),
                           debt_allowed=debt_ok, debt_msg=debt_err,
                           debt_outstanding=payments.debt_outstanding(u.id),
                           debt_limit=payments.debt_limit())


@bp.post('/ride/new')
@role_required('passenger')
def new_ride():
    u = g.user
    back = redirect(url_for('passenger.home'))
    if Ride.query.filter(Ride.passenger_id == u.id,
                         Ride.status.in_(ACTIVE_STATUSES)).first():
        flash('active_exists')
        return back
    pickup = request.form.get('pickup', '').strip()[:200]
    dropoff = request.form.get('dropoff', '').strip()[:200]
    if not pickup or not dropoff:
        flash('fill_required')
        return back
    distance = None
    dv = request.form.get('distance_km', '').strip()
    if dv:
        try:
            distance = float(dv)
            if not (0 < distance <= 2000):
                raise ValueError
        except ValueError:
            flash('invalid_input')
            return back
    tt = request.form.get('trip_type', 'now')
    sched = ret = None
    rt = request.form.get('round_trip') == 'on'
    if tt == 'scheduled':
        sched = parse_dt(request.form.get('scheduled_at', ''))
        if not sched or sched <= app_now():
            flash('scheduled_past')
            return back
        if rt:
            ret = parse_dt(request.form.get('return_at', ''))
            if not ret or ret <= sched:
                flash('return_invalid')
                return back
    else:
        tt, rt = 'now', False

    method = payments.normalize_method(request.form.get('payment_method'))
    if method == 'debt':
        ok, err = payments.can_use_debt(u.id, indicative(distance) or 0)
        if not ok:
            flash(err)
            return back

    r = Ride(passenger_id=u.id, pickup=pickup, dropoff=dropoff,
             distance_km=distance, trip_type=tt, scheduled_at=sched,
             round_trip=rt, return_at=ret,
             pickup_lat=parse_coord(request.form.get('pickup_lat'), -90, 90),
             pickup_lng=parse_coord(request.form.get('pickup_lng'), -180, 180),
             dropoff_lat=parse_coord(request.form.get('dropoff_lat'), -90, 90),
             dropoff_lng=parse_coord(request.form.get('dropoff_lng'), -180, 180),
             payment_method=method,
             debt_note=(request.form.get('debt_note', '').strip()[:200]
                        if method == 'debt' else ''))

    # === الترتيب الصحيح: أضف المشوار وامنحه id قبل تسجيل عملية الدفع ===
    db.session.add(r)
    db.session.flush()          # ← الآن r.id موجود
    payments.init_payment(r)    # ← يسجّل PaymentTxn بـ ride_id صحيح
    db.session.commit()

    dq = Driver.query.filter_by(is_approved=True)
    if tt == 'now':
        dq = dq.filter_by(is_available=True)
    for d in dq.all():
        notify(d.user_id, 'new_ride', 'n_new_ride', 'n_new_ride_b',
               ride_id=r.id, url='/d/', pickup=pickup, dropoff=dropoff)
    db.session.commit()
    flash('ride_created')
    return redirect(url_for('passenger.ride_view', rid=r.id))


@bp.get('/ride/<int:rid>')
@login_required
def ride_view(rid):
    r = Ride.query.get_or_404(rid)
    u = g.user
    is_owner = u.role == 'passenger' and r.passenger_id == u.id
    is_drv = u.role == 'driver' and u.driver and r.driver_id == u.driver.id
    if not (is_owner or is_drv or u.role == 'admin'):
        abort(403)
    allowed, _err = payments.can_use_debt(r.passenger_id, r.final_price or 0)
    return render_template('passenger/ride.html', r=r, is_owner=is_owner,
                           transfer=payments.transfer_details(),
                           debt={'enabled': payments.debt_enabled(),
                                 'limit': payments.debt_limit(),
                                 'allowed': allowed,
                                 'outstanding': payments.debt_outstanding(r.passenger_id)})


@bp.post('/ride/<int:rid>/cancel')
@role_required('passenger')
def cancel_ride(rid):
    r = Ride.query.get_or_404(rid)
    if r.passenger_id != g.user.id:
        abort(403)
    if r.status in ('open', 'accepted', 'arrived'):
        r.status = 'cancelled'
        for b in r.bids:
            if b.status == 'pending':
                b.status = 'rejected'
                notify(b.driver.user_id, 'cancelled', 'n_cancelled', 'n_cancelled_b',
                       ride_id=r.id, url='/d/', pickup=r.pickup, dropoff=r.dropoff)
        if r.driver:
            notify(r.driver.user_id, 'cancelled', 'n_cancelled', 'n_cancelled_b',
                   ride_id=r.id, url='/d/', pickup=r.pickup, dropoff=r.dropoff)
        payments.cancel_payment(r)
        db.session.commit()
        flash('ride_cancelled')
    return redirect(url_for('passenger.ride_view', rid=rid))


@bp.post('/ride/<int:rid>/payment')
@role_required('passenger')
def change_payment(rid):
    r = Ride.query.get_or_404(rid)
    if r.passenger_id != g.user.id:
        abort(403)
    if r.status not in ('open', 'accepted', 'arrived'):
        flash('invalid_status')
        return redirect(url_for('passenger.ride_view', rid=rid))
    ok, err = payments.change_method(r, request.form.get('payment_method'),
                                     note=request.form.get('debt_note', ''))
    if ok:
        db.session.commit()
        flash('method_changed')
    else:
        flash(err or 'invalid_input')
    return redirect(url_for('passenger.ride_view', rid=rid))


@bp.post('/ride/<int:rid>/bank_ref')
@bp.post('/ride/<int:rid>/transfer_ref')
@role_required('passenger')
def bank_ref(rid):
    """إرسال رقم عملية التحويل (مسار قديم محفوظ + مسار جديد مرادف)."""
    r = Ride.query.get_or_404(rid)
    if r.passenger_id != g.user.id:
        abort(403)
    if payments.submit_transfer_ref(r, request.form.get('ref', '')):
        db.session.commit()
        flash('ref_saved')
    else:
        flash('invalid_input')
    return redirect(url_for('passenger.ride_view', rid=rid))


@bp.post('/ride/<int:rid>/rate')
@role_required('passenger')
def rate_ride(rid):
    r = Ride.query.get_or_404(rid)
    if r.passenger_id != g.user.id:
        abort(403)
    if r.status == 'completed' and not r.rating:
        try:
            stars = int(request.form.get('stars', 0))
        except ValueError:
            stars = 0
        if 1 <= stars <= 5:
            db.session.add(Rating(ride_id=r.id, driver_id=r.driver_id,
                                  passenger_id=g.user.id, stars=stars,
                                  comment=request.form.get('comment', '').strip()[:300]))
            db.session.commit()
            flash('rating_saved')
    return redirect(url_for('passenger.ride_view', rid=rid))


@bp.post('/places/add')
@role_required('passenger')
def add_place():
    label = request.form.get('label', '').strip()[:60]
    address = request.form.get('address', '').strip()[:200]
    if label and address:
        db.session.add(Place(user_id=g.user.id, label=label, address=address))
        db.session.commit()
        flash('place_added')
    else:
        flash('fill_required')
    return redirect(url_for('passenger.home'))


@bp.post('/places/<int:pid>/delete')
@role_required('passenger')
def delete_place(pid):
    p = Place.query.get_or_404(pid)
    if p.user_id == g.user.id:
        db.session.delete(p)
        db.session.commit()
        flash('place_deleted')
    return redirect(url_for('passenger.home'))
from flask import Blueprint, jsonify, request, g
from ..extensions import db
from ..models import Ride, Bid, Area, Notification, PushSubscription
from ..helpers import (login_required, role_required, get_float, get_csv,
                       driver_rating, indicative, jerr, notify)
from ..utils import app_now, fmt_dt, parse_coord
from .. import payments

bp = Blueprint('api', __name__, url_prefix='/api')


def _payment(r, is_owner):
    allowed, _err = payments.can_use_debt(r.passenger_id, r.final_price or 0)
    return {'method': r.payment_method, 'status': r.payment_status,
            'ref': r.payment_ref, 'amount': r.final_price,
            'note': r.debt_note or '',
            'can_change': is_owner and r.status in ('open', 'accepted', 'arrived')
                          and r.payment_status != 'paid',
            'transfer': payments.transfer_details(),
            'debt': {'enabled': payments.debt_enabled(),
                     'limit': payments.debt_limit(),
                     'allowed': allowed,
                     'outstanding': payments.debt_outstanding(r.passenger_id) if is_owner else None}}


@bp.get('/areas')
@login_required
def areas():
    lang = g.lang
    return jsonify(ok=True, items=[
        {'id': a.id, 'lat': a.lat, 'lng': a.lng,
         'name': getattr(a, 'name_' + lang) or a.name_ar}
        for a in Area.query.order_by(Area.sort, Area.id).all()])


@bp.get('/ride/<int:rid>/state')
@login_required
def ride_state(rid):
    r = Ride.query.get_or_404(rid)
    u = g.user
    is_owner = u.role == 'passenger' and r.passenger_id == u.id
    is_drv = u.role == 'driver' and u.driver and r.driver_id == u.driver.id
    if not (is_owner or is_drv or u.role == 'admin'):
        return jerr('forbidden', 403)
    d = r.driver
    return jsonify(
        ok=True, status=r.status, final_price=r.final_price,
        rated=bool(r.rating),
        can_cancel=is_owner and r.status in ('open', 'accepted', 'arrived'),
        pickup={'text': r.pickup, 'lat': r.pickup_lat, 'lng': r.pickup_lng},
        dropoff={'text': r.dropoff, 'lat': r.dropoff_lat, 'lng': r.dropoff_lng},
        payment=_payment(r, is_owner),
        driver=None if not d else {
            'name': d.user.name, 'phone': d.user.phone,
            'car': f'{d.car_model} · {d.car_color} · {d.plate}',
            'rating': driver_rating(d.id)[0],
            'lat': r.driver_lat, 'lng': r.driver_lng,
            'loc_at': fmt_dt(r.driver_loc_at)},
        bids=[{'id': b.id, 'price': b.price, 'eta': b.eta_minutes,
               'status': b.status, 'driver_name': b.driver.user.name,
               'car': f'{b.driver.car_model} · {b.driver.plate}',
               'rating': driver_rating(b.driver_id)[0]} for b in r.bids])


@bp.post('/ride/<int:rid>/accept/<int:bid_id>')
@role_required('passenger')
def accept_bid(rid, bid_id):
    r = Ride.query.get_or_404(rid)
    if r.passenger_id != g.user.id:
        return jerr('forbidden', 403)
    if r.status != 'open':
        return jerr('ride_not_open')
    b = Bid.query.get_or_404(bid_id)
    if b.ride_id != r.id or b.status != 'pending':
        return jerr('ride_not_open')
    r.status = 'accepted'
    r.driver_id = b.driver_id
    r.final_price = b.price
    r.accepted_at = app_now()
    for x in r.bids:
        x.status = 'accepted' if x.id == b.id else (
            'rejected' if x.status == 'pending' else x.status)
        if x.status == 'rejected' and x.driver_id != b.driver_id:
            notify(x.driver.user_id, 'cancelled', 'offer_rejected', 'n_cancelled_b',
                   ride_id=r.id, url='/d/', pickup=r.pickup, dropoff=r.dropoff)
    notify(b.driver.user_id, 'accepted', 'n_accepted', 'n_accepted_b',
           ride_id=r.id, url='/d/')
    notify(r.passenger_id, 'accepted', 'n_accepted', 'n_accepted_b',
           ride_id=r.id, url=f'/p/ride/{r.id}')
    payments.log(r, 'accepted')
    db.session.commit()
    return jsonify(ok=True)


@bp.get('/driver/feed')
@role_required('driver')
def driver_feed():
    d = g.user.driver
    if not d or not d.is_approved:
        return jerr('not_approved_msg', 403)
    mybids = {b.ride_id: b for b in Bid.query.filter_by(driver_id=d.id)}

    def brief(r):
        mb = mybids.get(r.id)
        return {'id': r.id, 'pickup': r.pickup, 'dropoff': r.dropoff,
                'distance_km': r.distance_km, 'trip_type': r.trip_type,
                'scheduled_at': fmt_dt(r.scheduled_at),
                'round_trip': r.round_trip, 'return_at': fmt_dt(r.return_at),
                'indicative': indicative(r.distance_km),
                'payment_method': r.payment_method,
                'pickup_lat': r.pickup_lat, 'pickup_lng': r.pickup_lng,
                'dropoff_lat': r.dropoff_lat, 'dropoff_lng': r.dropoff_lng,
                'my_bid': None if not mb else {
                    'price': mb.price, 'eta': mb.eta_minutes, 'status': mb.status}}

    now_r = Ride.query.filter_by(status='open', trip_type='now') \
        .order_by(Ride.id.desc()).limit(50).all()
    sch_r = Ride.query.filter_by(status='open', trip_type='scheduled') \
        .order_by(Ride.scheduled_at.asc()).limit(50).all()
    active = Ride.query.filter(Ride.driver_id == d.id,
                               Ride.status.in_(('accepted', 'arrived', 'in_progress'))).all()
    acts = [{'id': r.id, 'pickup': r.pickup, 'dropoff': r.dropoff,
             'status': r.status, 'final_price': r.final_price,
             'passenger_name': r.passenger.name, 'passenger_phone': r.passenger.phone,
             'trip_type': r.trip_type, 'scheduled_at': fmt_dt(r.scheduled_at),
             'round_trip': r.round_trip, 'return_at': fmt_dt(r.return_at),
             'distance_km': r.distance_km, 'indicative': None,
             'payment_method': r.payment_method, 'payment_status': r.payment_status,
             'pickup_lat': r.pickup_lat, 'pickup_lng': r.pickup_lng} for r in active]
    recent_bids = Bid.query.filter_by(driver_id=d.id).order_by(Bid.id.desc()).limit(20).all()
    offers = [{'ride_id': b.ride_id, 'pickup': b.ride.pickup,
               'dropoff': b.ride.dropoff, 'ride_status': b.ride.status,
               'price': b.price, 'bid_status': b.status,
               'scheduled_at': fmt_dt(b.ride.scheduled_at)} for b in recent_bids]
    done = Ride.query.filter_by(driver_id=d.id, status='completed').all()
    gross = round(sum(x.final_price or 0 for x in done), 2)
    comm = round(gross * get_float('commission_pct', 10) / 100, 2)
    return jsonify(ok=True, available=d.is_available,
                   limits={'min': get_float('min_offer'), 'max': get_float('max_offer')},
                   prefs={'quick_amounts': get_csv('quick_amounts', '10,15,20,25,30,50'),
                          'eta_options': get_csv('eta_options', '5,10,15,20,30,45,60'),
                          'commission_pct': get_float('commission_pct', 10)},
                   now_rides=[brief(r) for r in now_r],
                   scheduled_rides=[brief(r) for r in sch_r],
                   active=acts, my_bids=offers,
                   earnings={'count': len(done), 'gross': gross,
                             'commission': comm, 'net': round(gross - comm, 2)})


@bp.post('/ride/<int:rid>/bid')
@role_required('driver')
def place_bid(rid):
    d = g.user.driver
    if not d or not d.is_approved:
        return jerr('not_approved_msg', 403)
    r = Ride.query.get_or_404(rid)
    if r.status != 'open':
        return jerr('ride_not_open')
    if r.trip_type == 'now' and not d.is_available:
        return jerr('must_be_available')
    data = request.get_json(silent=True) or {}
    try:
        price = round(float(data.get('price')), 2)
        eta = int(data.get('eta'))
    except (TypeError, ValueError):
        return jerr('invalid_input')
    if price <= 0 or not (1 <= eta <= 180):
        return jerr('invalid_input')
    mn, mx = get_float('min_offer'), get_float('max_offer')
    if (mn > 0 and price < mn) or (mx > 0 and price > mx):
        return jerr('price_range_error')
    b = Bid.query.filter_by(ride_id=r.id, driver_id=d.id).first()
    updated = False
    if b:
        if b.status != 'pending':
            return jerr('bid_exists')
        b.price, b.eta_minutes = price, eta
        updated = True
    else:
        b = Bid(ride_id=r.id, driver_id=d.id, price=price, eta_minutes=eta)
        db.session.add(b)
    notify(r.passenger_id, 'bid', 'n_bid', 'n_bid_b', ride_id=r.id,
           url=f'/p/ride/{r.id}', price=f'{price:,.2f}')
    db.session.commit()
    return jsonify(ok=True, updated=updated)


@bp.post('/ride/<int:rid>/advance')
@role_required('driver')
def advance(rid):
    d = g.user.driver
    r = Ride.query.get_or_404(rid)
    if not d or r.driver_id != d.id:
        return jerr('forbidden', 403)
    nxt = {'accepted': 'arrived', 'arrived': 'in_progress',
           'in_progress': 'completed'}.get(r.status)
    if not nxt:
        return jerr('invalid_status')
    r.status = nxt
    key = {'arrived': 'n_arrived', 'in_progress': 'n_started',
           'completed': 'n_completed'}[nxt]
    body_key = {'arrived': 'n_arrived_b', 'in_progress': 'n_started_b',
                'completed': 'n_completed_b'}[nxt]
    if nxt == 'completed':
        r.completed_at = app_now()
        payments.cash_collected(r)
        notify(d.user_id, 'completed', 'n_completed', 'n_completed_b',
               ride_id=r.id, url='/d/', price=f'{r.final_price or 0:,.2f}')
    notify(r.passenger_id, nxt, key, body_key, ride_id=r.id,
           url=f'/p/ride/{r.id}', price=f'{r.final_price or 0:,.2f}')
    db.session.commit()
    return jsonify(ok=True, status=r.status)


@bp.post('/ride/<int:rid>/location')
@role_required('driver')
def driver_location(rid):
    d = g.user.driver
    r = Ride.query.get_or_404(rid)
    if not d or r.driver_id != d.id:
        return jerr('forbidden', 403)
    if r.status not in ('accepted', 'arrived', 'in_progress'):
        return jerr('invalid_status')
    data = request.get_json(silent=True) or {}
    lat = parse_coord(data.get('lat'), -90, 90)
    lng = parse_coord(data.get('lng'), -180, 180)
    if lat is None or lng is None:
        return jerr('invalid_input')
    r.driver_lat, r.driver_lng, r.driver_loc_at = lat, lng, app_now()
    db.session.commit()
    return jsonify(ok=True)


@bp.post('/availability')
@role_required('driver')
def availability():
    d = g.user.driver
    if not d or not d.is_approved:
        return jerr('not_approved_msg', 403)
    d.is_available = not d.is_available
    db.session.commit()
    return jsonify(ok=True, available=d.is_available)


@bp.get('/notifications')
@login_required
def notifications():
    try:
        after = int(request.args.get('after', 0))
        limit = min(int(request.args.get('limit', 20)), 50)
    except ValueError:
        after, limit = 0, 20
    q = Notification.query.filter_by(user_id=g.user.id)
    items = q.filter(Notification.id > after).order_by(Notification.id.asc()).limit(limit).all()
    unread = q.filter_by(is_read=False).count()
    return jsonify(ok=True, unread=unread, items=[
        {'id': n.id, 'kind': n.kind, 'title': n.title, 'body': n.body,
         'url': n.url, 'is_read': n.is_read, 'created_at': fmt_dt(n.created_at)}
        for n in items])


@bp.post('/notifications/read')
@login_required
def notifications_read():
    data = request.get_json(silent=True) or {}
    q = Notification.query.filter_by(user_id=g.user.id, is_read=False)
    if data.get('id'):
        try:
            q = q.filter_by(id=int(data['id']))
        except (TypeError, ValueError):
            return jerr('invalid_input')
    q.update({'is_read': True}, synchronize_session=False)
    db.session.commit()
    return jsonify(ok=True)


@bp.post('/push/subscribe')
@login_required
def push_subscribe():
    data = request.get_json(silent=True) or {}
    ep = (data.get('endpoint') or '')[:500]
    keys = data.get('keys') or {}
    if not ep or not keys.get('p256dh') or not keys.get('auth'):
        return jerr('invalid_input')
    s = PushSubscription.query.filter_by(endpoint=ep).first()
    if not s:
        s = PushSubscription(endpoint=ep)
        db.session.add(s)
    s.user_id = g.user.id
    s.p256dh = keys['p256dh'][:200]
    s.auth = keys['auth'][:100]
    db.session.commit()
    return jsonify(ok=True)


@bp.post('/push/unsubscribe')
@login_required
def push_unsubscribe():
    data = request.get_json(silent=True) or {}
    s = PushSubscription.query.filter_by(endpoint=(data.get('endpoint') or '')[:500]).first()
    if s and s.user_id == g.user.id:
        db.session.delete(s)
        db.session.commit()
    return jsonify(ok=True)